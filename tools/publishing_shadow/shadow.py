"""Read-only integration harness: external dashboard snapshots + pinned offline gates.

No live uploader calls, credentials, or scheduler import from a real DB.
Run synthetic tests, or read the authorized local receipt snapshot to inspect holds.
"""
import argparse,hashlib,json,pathlib,subprocess,sys,time, tempfile
P=pathlib.Path(__file__).resolve().parent
def verify_pins(files=P/"pinned",manifest=P/"pins.json"):
    pins=json.loads(manifest.read_text())
    if set(pins)!={"scheduler.py","audit_receipts.py","portrait_excerpt.py","resumable_transport_guard.js","resumable_transport_guard.test.js"}:
        raise ValueError("wrong pinned module inventory")
    for n,pin in pins.items():
        if hashlib.sha256((files/n).read_bytes()).hexdigest()!=pin["sha256"]:
            raise ValueError("pinned module hash drift: "+n)
    return pins
verify_pins()
sys.path.insert(0,str(P/"pinned"))
from scheduler import Scheduler,Policy,Resources,snapshot,check,hexsha,canonical,digest,validate_spec
from audit_receipts import audit
from portrait_excerpt import route as portrait_route
from heading_slots import HeadingSlots

def receipt(label,**kw):return {"receipt_sha256":digest({"label":label,**kw}),**kw}
def fixture():
    return json.loads(subprocess.check_output(["node",str(P/"transport_fixture.js"),"fixture"],text=True))
def run_fixture(job,case):
    return json.loads(subprocess.check_output(["node",str(P/"transport_fixture.js")],input=canonical({"job":job,"scenario":case}),text=True))

def verify_snapshot(s,now):
    """A dashboard aggregate is not a complete authoritative channel inventory."""
    check(type(s.get("observed_at")) in (int,float) and s["observed_at"]<=now,"snapshot time untrusted")
    check(type(s.get("ordinary_public_count")) is int and s["ordinary_public_count"]>=0,"bad ordinary stock aggregate")
    check(type(s.get("ordinary_ready_count")) is int and s["ordinary_ready_count"]>=0,"bad ready stock aggregate")
    check(type(s.get("inventory_complete")) is bool,"unknown inventory coverage")
    active=s.get("active");retired=s.get("retired")
    check(isinstance(active,list) and isinstance(retired,list),"invalid external state")
    ids=set();keys=set()
    for record in active:
        rid=record.get("remote_id");key=record.get("target")
        check(isinstance(rid,str) and len(rid)==11 and rid not in ids and isinstance(key,str) and key not in keys,
              "active duplicate or malformed transfer")
        ids.add(rid);keys.add(key)
        check(record.get("status") in {"UPLOAD_PENDING_PRIVATE","PROCESSING","RECONCILE_UNKNOWN"} and
              type(record.get("observed_at")) in (int,float) and record["observed_at"]<=s["observed_at"],"invalid external transfer status")
        percent=record.get("percent")
        check(percent is None or type(percent) is int and 0<=percent<=100,"invalid progress")
        if record["status"]=="UPLOAD_PENDING_PRIVATE":
            check(record.get("actual_upload_complete") is False,"pending cannot imply complete")
    for record in retired:
        rid=record.get("remote_id")
        check(isinstance(rid,str) and len(rid)==11 and rid not in ids and record.get("terminal") in ("cancelled","failed")
              and record.get("owner_explicit") is True,"invalid tombstone or active ID reused")
        ids.add(rid)
    qa=s.get("active_qa",[])
    check(isinstance(qa,list),"invalid QA activity")
    qa_keys=set()
    for item in qa:
        key=item.get("target")
        check(isinstance(key,str) and key not in qa_keys and item.get("status")=="DIRECT_VIDEO_IN_PROGRESS",
              "duplicate or malformed QA activity")
        qa_keys.add(key)
    return now-s["observed_at"]<=300
def plan_shadow(s,proof_rows,resources,portraits,now):
    fresh=verify_snapshot(s,now);policy=Policy()
    blockers=[]
    if not fresh:blockers.append("REFRESH_AUTHORITATIVE_PLATFORM_INVENTORY")
    if s["active"]:blockers.append("EXTERNAL_TRANSFER_OWNS_UPLOAD_LANE")
    if not s["inventory_complete"]:blockers.append("CHANNEL_DUPLICATE_INVENTORY_INCOMPLETE")
    if resources.disk<policy.disk_floor or resources.ram<policy.ram_floor:blockers.append("RESOURCE_FLOOR")
    active_qa={x["target"] for x in s.get("active_qa",[])}
    actions=[]
    for r in sorted(proof_rows,key=lambda x:x["encoded_seconds"],reverse=True):
        stage=r["stage"];n=r.get("logical_bytes")
        holds=list(blockers)
        if stage!="OFFLINE_AV_CERTIFIED":holds.append("COMPLETE_LOGICAL_AUDIO_VIDEO_PROOF")
        else:holds.extend(["VERIFY_ACTUAL_COVER","NO_TRANSFERABLE_FILE_OR_AUTHORIZED_ROUTE"])
        if n and resources.disk<policy.disk_floor+n:holds.append("SINGLE_STAGING_DISK_INSUFFICIENT")
        if n and resources.disk<policy.disk_floor+2*n:holds.append("DOUBLE_STAGING_DISK_INSUFFICIENT")
        if stage=="OFFLINE_AV_CERTIFIED": offline_next="VERIFY_COVER_AND_AUTHORIZED_TRANSFER_ROUTE"
        elif r["target"] in active_qa: offline_next="OBSERVE_EXISTING_QA_DO_NOT_DUPLICATE"
        elif active_qa: offline_next="WAIT_EXISTING_QA_LANE"
        elif not fresh: offline_next="REFRESH_RESOURCE_AND_WORKER_OBSERVATION"
        elif resources.disk<policy.disk_floor or resources.ram<policy.ram_floor: offline_next="HOLD_RESOURCE_FLOOR"
        else: offline_next="PROOF_CANDIDATE_REQUIRES_SCHEDULER_ADMISSION"
        actions.append({"target":r["target"],"stage":stage,"next":"HOLD_UPLOAD","offline_next":offline_next,
                        "holds":holds,"logical_bytes":n})
    return {"mode":"OFFLINE_SHADOW_NO_LIVE_ACTION","snapshot_fresh":fresh,
        "ordinary_public_count":s["ordinary_public_count"],"ordinary_ready_count":s["ordinary_ready_count"],
        "public_count_is_aggregate_not_dedup_inventory":True,
        "active_external":[{"target":a["target"],"status":a["status"],"observed_percent":a.get("percent"),
                            "next":"OBSERVE_ONLY_DO_NOT_RESTART"} for a in s["active"]],
        "retired_transfer_count":len(s["retired"]),"upload_blockers":blockers,
        "external_qa_locks":sorted(active_qa),"verification_capacity":"HELD_BY_EXISTING_QA" if active_qa else "NEEDS_FRESH_RESOURCE_ADMISSION",
        "cutdown_actions":actions,"portrait_decisions":[{"label":label,"decision":portrait_route(plan,r,c if fresh and s["inventory_complete"] else None)} for label,plan,r,c in portraits],
        "resources":resources.__dict__,"next_platform_action":"NONE; CURRENT OWNER PUBLISHER RETAINS EXCLUSIVE CONTROL"}
def transport_finish_shadow(sched,key,token,job,result,now):
    # This bridge deliberately accepts only fixture output; real ingress adapter
    # must be separate, authenticated and independently source-bound.
    row=sched.row(key)
    known=fixture()
    check(job.get("channel")=="SYNTHETIC_CHANNEL" and
          all(job.get(k)==v for k,v in known.items()),"fixture channel and bytes only")
    check(result.get("fixture_only") is True and result.get("job_key")==key and job["key"]==key
        and result.get("asset_sha256")==job["sha256"]==row["asset_sha"]
        and result.get("asset_bytes")==job["size"]==row["asset_bytes"]
        and result.get("certificate_sha256")==job["certificateSha256"],"transport source/identity mismatch")
    r=result["result"]
    if r.get("phase")=="ACCEPTED_PRIVATE":
        check(r["confirmed"]==job["size"] and result["counts"]["begin"]==1 and result["durable_phase"]=="ACCEPTED_PRIVATE",
              "incomplete or duplicate synthetic acceptance")
        return sched.finish(key,token,receipt("syntheticaccept",job_key=key,asset_sha256=job["sha256"],
            asset_bytes=job["size"],observed_platform="official_api",actual_acceptance=True,remote_id=r["videoId"]),now)
    sched.fail(key,token,"synthetic transport holds: "+str(r.get("reason")),now)
    return sched.row(key)
def apply_public_shadow(sched,key,node_result,extra,now):
    """Separate synthetic HD/notice/cover observation is required even if API
    fixture confirms processed+public; API gate itself does not prove these."""
    check(node_result.get("fixture_only") is True and node_result.get("job_key")==key,"wrong synthetic result")
    row=sched.row(key)
    check(row["asset_sha"]==fixture()["sha256"],"fixture asset only")
    rid=row["remote_id"]
    check(node_result["processed_public"]["phase"]=="PUBLIC_VERIFIED" and
          node_result["processed_public"]["videoId"]==rid,"remote publication not independently verified")
    check(extra.get("actual_hd_processed") is True and extra.get("actual_notice_clear") is True and
          extra.get("actual_cover_verified") is True,"independent Studio release QA missing")
    common={"job_key":key,"actual_observation":True,"observed_platform":"studio","remote_id":rid,
            "actual_upload_complete":True,**extra}
    sched.observe(key,receipt("release_ready",state="RELEASE_READY",observed_at=now,**common),now)
    sched.observe(key,receipt("public",state="PUBLIC",actual_visibility="Public",observed_at=now+1,**common),now+1)
    return sched.row(key)
def actual(args):
    s=json.loads(args.snapshot.read_text())
    portraits=[]
    for name in ("crown_ascend","bashar_mandelbrot"):
        p=args.portrait_dir/(name+".json");r=args.portrait_dir/(name+"_receipt.json")
        if p.is_file() and r.is_file():
            # No comparable measured native render with matching workload or
            # complete distinct-published inventory is presented. Do not invent.
            portraits.append((name,json.loads(p.read_text()),json.loads(r.read_text()),None))
    return plan_shadow(s,audit(args.receipt_dir),snapshot(args.receipt_dir),portraits,args.now or time.time())
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--snapshot",required=True,type=pathlib.Path);p.add_argument("--receipt-dir",required=True,type=pathlib.Path)
    p.add_argument("--portrait-dir",required=True,type=pathlib.Path);p.add_argument("--now",type=float)
    print(json.dumps(actual(p.parse_args()),indent=2))
