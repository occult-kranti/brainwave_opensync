"""Owner-controlled CLI. Dry-run default, actual egress never enabled implicitly."""
import argparse,json,pathlib,time
from creator_ops import Queue,tick,require,HEX
from official_adapter import SecureHTTP,KeyringStore,SessionVault,OAuthProvider,Budget,LiveAdapter
from mutations import Journal
from renderer_qa import probe
def read(path):return json.loads(pathlib.Path(path).read_text())
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True);p.add_argument("--job",required=True)
    mode=p.add_mutually_exclusive_group();mode.add_argument("--dry-run",action="store_true");mode.add_argument("--live",action="store_true")
    p.add_argument("--approval");p.add_argument("--config");p.add_argument("--provenance");p.add_argument("--release-check")
    p.add_argument("--renderer-receipt");p.add_argument("--technical-only",action="store_true");p.add_argument("action",choices=["probe","upload","inspect","cover","schedule","reconcile-schedule","reconcile-cover"])
    a=p.parse_args();q=Queue(a.db)
    try:
        r=q.row(a.job)
        if a.action=="probe":
            require(a.renderer_receipt,"renderer receipt required")
            print(json.dumps(probe(r,read(a.renderer_receipt),release_evidence=not a.technical_only),indent=2));return
        if not a.live:
            print(json.dumps({"mode":"DRY_RUN_NO_NETWORK_OR_SECRETS","action":a.action,"state":r["state"],"job":r["key"],"exact_identity":r["identity"],"approval_present":r["approval"]==r["identity"]},indent=2));return
        require(a.approval and a.config,"explicit live approval and owner config required")
        appr=read(a.approval);cfg=read(a.config);now=time.time()
        # Validate invocation before keyring access; approval and files remain local.
        require(appr.get("approved") is True and appr.get("job_key")==a.job and appr.get("identity")==r["identity"] and appr.get("channel")==r["meta"]["channel"] and appr.get("issued_at",0)<=now<appr.get("expires_at",0) and now-appr["issued_at"]<=300 and appr["expires_at"]<=appr["issued_at"]+600 and appr.get("actual_channel_quota_verified") is True and appr.get("exclusive_channel_owner_verified") is True,"valid exact owner approval required")
        needed={"upload":{"read","upload"},"inspect":{"read"},"cover":{"read","cover"},"schedule":{"read","schedule"},"reconcile-schedule":{"read"},"reconcile-cover":{"read"}}[a.action]
        require(needed<=set(appr.get("operations",[])),"operation approval missing")
        require(cfg.get("channel")==r["meta"]["channel"],"wrong configured account")
        require(a.action!="upload" or a.provenance,"inventory receipt required")
        require(a.action!="schedule" or a.release_check,"release checklist required")
        http=SecureHTTP(enabled=True);store=KeyringStore(enabled=True);vault=SessionVault(q,store)
        secret=store.get("opensync-oauth-client-secret",cfg["channel"])
        require(secret,"owner OAuth client secret not provisioned")
        oauth=OAuthProvider(http,store,cfg["channel"],cfg["client_id"],secret,cfg["scopes"])
        budget=Budget(q,cfg["limits"]);adapter=LiveAdapter(q,a.job,appr,oauth,budget,http,read(a.provenance) if a.provenance else {},vault)
        journal=Journal(q)
        if a.action=="upload":
            print(json.dumps({"state":tick(q,a.job,adapter,vault,max_chunks=1)}))
        elif a.action=="reconcile-schedule":
            require(adapter.verified_channel()==r["meta"]["channel"],"wrong OAuth channel")
            print(json.dumps({"state":journal.reconcile_schedule(a.job,adapter,time.time())}))
        elif a.action=="reconcile-cover":
            require(a.release_check,"independent Studio receipt required")
            require(adapter.verified_channel()==r["meta"]["channel"],"wrong OAuth channel")
            print(json.dumps({"state":journal.reconcile_cover(a.job,read(a.release_check),time.time())}))
        else:
            require(adapter.verified_channel()==r["meta"]["channel"],"wrong OAuth channel")
            actual=adapter.video(r["remote_id"]);q.observe(a.job,actual,time.time())
            if a.action=="inspect":print(json.dumps({"state":q.row(a.job)["state"]}))
            elif a.action=="cover":print(json.dumps({"state":journal.thumbnail(a.job,adapter,time.time())}))
            elif a.action=="schedule":print(json.dumps({"state":journal.schedule(a.job,adapter,time.time(),read(a.release_check))}))
    finally:q.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        # Never emit raw HTTP exceptions/session URIs, OAuth bodies or private paths.
        print(json.dumps({"error":type(e).__name__,"state":"STOPPED_CHECK_LOCAL_RECEIPTS"}))
        raise SystemExit(1)
