import concurrent.futures,copy,json,pathlib,tempfile,unittest
from PIL import Image
from opensync.core import *
from opensync.packaging import review
from opensync.analytics import build_report,authorize_report
from urllib.parse import parse_qs,urlsplit
class FakeVault:
    def __init__(self):self.d={}
    def get(self,k):return self.d.get(k)
    def put(self,k,v):self.d[k]=v
    def delete(self,k):self.d.pop(k,None)
class Clock:
    def __init__(self):self.t=1000
    def __call__(self):return self.t
class Fake:
    def __init__(self,meta,total,scenario="normal"):
        self.meta=meta; self.total=total; self.scenario=scenario; self.confirmed=0; self.calls=[]; self.failed=False
    def verified_channel(self):return self.meta["channel"]
    def inventory(self,key):return {"complete":self.scenario!="incomplete","fresh":True,"no_match":self.scenario!="duplicate"}
    def budget_allows(self,op):return self.scenario!="budget"
    def final(self):return {"status":201,"body":{"id":"FakeID_0001","snippet":{"channelId":self.meta["channel"],"title":self.meta["title"]},"status":{"privacyStatus":"private"}}}
    def response(self):
        if self.confirmed==self.total:return self.final()
        return {"status":308,"headers":{"Range":"bytes=0-"+str(self.confirmed-1)} if self.confirmed else {}}
    def request(self,method,url,headers,body):
        self.calls.append((method,url,headers.get("Content-Range")))
        if method=="POST":
            if self.scenario=="lost_begin":raise OSError("ambiguous")
            if self.scenario=="quota":return {"status":403,"reason":"uploadLimitExceeded"}
            assert json.loads(body)["status"]["privacyStatus"]=="private"
            return {"status":200,"headers":{"Location":"https://www.googleapis.com/upload/youtube/v3/videos?upload_id=synthetic"}}
        assert valid_url(url)
        if headers["Content-Range"].startswith("bytes */"):
            if self.scenario=="invalid_range":return {"status":308,"headers":{"Range":"bytes=1-2"}}
            if self.scenario=="retry_after" and not self.failed:
                self.failed=True;return {"status":503,"headers":{"Retry-After":"60"}}
            return self.response()
        match=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",headers["Content-Range"]);s,e,t=map(int,match.groups())
        assert s==self.confirmed and len(body)==e-s+1 and t==self.total
        if self.scenario=="no_progress_retry_after":
            return {"status":308,"headers":{"Retry-After":"1"}}
        if self.scenario=="partial" and not self.failed:
            self.failed=True;self.confirmed+=777;raise OSError("partial")
        self.confirmed=e+1
        if self.scenario=="lost_final" and self.confirmed==self.total and not self.failed:
            self.failed=True;raise OSError("lost final")
        return self.response()
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();d=pathlib.Path(self.t.name);self.db=d/"queue.sqlite"
        self.v=d/"fixture.mp4";self.v.write_bytes(bytes(range(256))*18000)
        self.c=d/"cover.jpg";Image.new("RGB",(1280,720),"navy").save(self.c)
        self.meta={"channel":"SYNTHETIC_CHANNEL","title":"432 Hz local fixture","description":"#meditation #occultkranti","tags":["meditation"],"category":"22","kids":False,"notify":False,"publish_at":1100,"family":"Ascend","mode":"equal-channel","frequency":"432 Hz","duration":8541,"kind":"long"}
        self.q=Queue(self.db);self.k=self.q.draft(self.meta,self.v,self.c);self.vault=FakeVault();self.clock=Clock()
    def tearDown(self):self.q.close();self.t.cleanup()
    def ready(self):
        j=self.q.row(self.k);p={"video_sha256":j["video"]["sha256"],"cover_sha256":j["cover"]["sha256"],**dict.fromkeys(("full_decode_pass","source_verified","cover_visual_review","rights_confirmed","distinct_inventory_verified"),True)}
        self.q.mark_ready(self.k,p);self.q.approve(self.k,j["identity"])
    def fake(self,scenario="normal"):return Fake(self.meta,self.v.stat().st_size,scenario)
    def complete(self,scenario="normal"):
        self.ready();a=self.fake(scenario);state=tick(self.q,self.k,a,self.vault,self.clock)
        for _ in range(10):
            if state=="ACCEPTED_PRIVATE":break
            self.clock.t+=100;state=tick(self.q,self.k,a,self.vault,self.clock)
        self.assertEqual(state,"ACCEPTED_PRIVATE")
        self.assertEqual(sum(m=="POST" for m,_,_ in a.calls),1)
        return a
    def test_draft_replay_and_metadata_collision(self):
        self.assertEqual(self.k,self.q.draft(self.meta,self.v,self.c))
        with self.assertRaises(ValueError):self.q.draft(dict(self.meta,title="other"),self.v,self.c)
    def test_exact_approval_required(self):
        j=self.q.row(self.k)
        with self.assertRaises(ValueError):self.q.approve(self.k,j["identity"])
        self.ready()
        with self.assertRaises(ValueError):self.q.approve(self.k,"wrong")
    def test_qa_mismatch_rejected(self):
        with self.assertRaises(ValueError):self.q.mark_ready(self.k,{})
    def test_partial_resume_exact_offset(self):
        a=self.complete("partial")
        self.assertTrue(any(x[2] and x[2].startswith("bytes 777-") for x in a.calls))
    def test_final_lost_one_insert(self):self.complete("lost_final")
    def test_lost_begin_no_duplicate(self):
        self.ready();a=self.fake("lost_begin")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE")
        self.assertEqual(sum(m=="POST" for m,_,_ in a.calls),1)
    def test_quota_hold_no_retry(self):
        self.ready();a=self.fake("quota")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"QUOTA_HOLD")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"QUOTA_HOLD")
        self.assertEqual(len(a.calls),1)
    def test_inventory_holds_before_insert(self):
        self.ready();a=self.fake("incomplete")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE");self.assertEqual(a.calls,[])
    def test_invalid_ack(self):
        self.ready();a=self.fake("invalid_range")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE")
    def test_retry_after_backoff(self):
        self.ready();a=self.fake("retry_after")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"ACTIVE")
        n=len(a.calls);self.clock.t+=20
        tick(self.q,self.k,a,self.vault,self.clock);self.assertEqual(len(a.calls),n)
        self.clock.t+=45;self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"ACCEPTED_PRIVATE")
    def test_mutated_source_no_insert(self):
        self.ready()
        with self.v.open("r+b") as f:f.write(b"CHANGED!")
        a=self.fake();self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE");self.assertEqual(a.calls,[])
    def test_mutated_cover_no_insert(self):
        self.ready();self.c.write_bytes(b"changed")
        a=self.fake();self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE");self.assertEqual(a.calls,[])
    def test_lease_race_expired_worker_fenced(self):
        self.ready()
        def race(_):
            q=Queue(self.db)
            try:return q.claim(self.k,1000)
            finally:q.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:out=list(pool.map(race,range(64)))
        self.assertEqual(sum(x is not None for x in out),1)
        self.assertIsNone(self.q.claim(self.k,1181))
        with self.assertRaises(ValueError):self.q.save(self.k,next(x for x in out if x),1181,state="ACTIVE")
        self.assertEqual(self.q.row(self.k)["state"],"RECONCILE")
    def evidence(self,upload="processed",processing="succeeded",visibility="private",**extra):
        return {"id":"FakeID_0001","snippet":{"channelId":self.meta["channel"],"title":self.meta["title"]},"status":{"uploadStatus":upload,"privacyStatus":visibility,"license":"creativeCommon","embeddable":True,"publicStatsViewable":True,"selfDeclaredMadeForKids":False,"containsSyntheticMedia":True,**extra},"processingDetails":{"processingStatus":processing}}
    def test_public_evidence_and_schedule(self):
        self.complete(); now=1001
        self.assertEqual(self.q.observe(self.k,self.evidence(processing="processing",visibility="private"),now),"PROCESSING")
        self.assertEqual(self.q.observe(self.k,self.evidence(),now+1),"PROCESSED_PRIVATE")
        with self.assertRaises(ValueError):self.q.schedule_request(self.k,now+1,{})
        c=self.q.row(self.k)["cover"]["sha256"]
        check={"observed_at":now,"remote_id":"FakeID_0001","cover_sha256":c,"studio_checks_clear":True,"actual_hd":True,"cover_saved":True,"never_public_verified":True}
        with self.assertRaises(ValueError):self.q.schedule_request(self.k,now+1,check)
        self.q.record_cover_saved(self.k,{"remote_id":"FakeID_0001","cover_sha256":c,"actual_saved":True,"source":"studio","observed_at":now+1},now+1)
        req=self.q.schedule_request(self.k,now+1,check)
        self.assertEqual(req["json"]["status"]["privacyStatus"],"private")
        self.assertEqual(req["json"]["status"]["license"],"creativeCommon")
        self.assertTrue(req["json"]["status"]["embeddable"]);self.assertTrue(req["json"]["status"]["publicStatsViewable"]);self.assertTrue(req["json"]["status"]["containsSyntheticMedia"])
        ts=req["json"]["status"]["publishAt"]
        self.assertEqual(self.q.observe(self.k,self.evidence(publishAt=ts),now+2),"SCHEDULED")
        self.assertEqual(self.q.observe(self.k,self.evidence(visibility="public"),now+3),"API_PUBLIC_PROCESSED")
        self.assertEqual(self.q.observe(self.k,self.evidence(),now+4),"PROCESSED_PRIVATE")
        with self.assertRaises(ValueError):self.q.schedule_request(self.k,now+4,{"observed_at":now+4,"remote_id":"FakeID_0001","cover_sha256":c,"studio_checks_clear":True,"actual_hd":True,"cover_saved":True,"never_public_verified":True})
    def test_unexpected_schedule_holds(self):
        self.complete();self.assertEqual(self.q.observe(self.k,self.evidence(publishAt="2030-01-01T00:00:00Z"),1001),"RECONCILE")
    def test_public_visibility_alone_is_not_public_processed(self):
        self.complete();self.assertEqual(self.q.observe(self.k,self.evidence(processing="processing",visibility="public"),1001),"PROCESSING")
    def test_thumbnail_request_requires_exact_saved_bytes(self):
        self.complete();self.q.observe(self.k,self.evidence(),1001)
        req=self.q.thumbnail_request(self.k,1002)
        self.assertIn("thumbnails/set",req["url"])
        self.assertEqual(self.c.read_bytes(),self.q.read_cover_for_dispatch(self.k,req,1002))
        self.q.record_cover_saved(self.k,{"remote_id":"FakeID_0001","cover_sha256":self.q.row(self.k)["cover"]["sha256"],"actual_saved":True,"source":"studio","observed_at":1002},1002)
        with self.assertRaises(ValueError):self.q.thumbnail_request(self.k,1003)
    def test_owner_revises_expired_schedule_exactly(self):
        self.complete();self.q.observe(self.k,self.evidence(),1200)
        r=self.q.row(self.k);m=dict(r["meta"],publish_at=1300)
        proposed=approval_identity(m,r["video"],r["cover"])
        with self.assertRaises(ValueError):self.q.approve_schedule_revision(self.k,1300,"wrong",1200)
        self.q.approve_schedule_revision(self.k,1300,proposed,1200)
        self.assertEqual(self.q.row(self.k)["meta"]["publish_at"],1300)
    def test_revocation_purges_even_if_adapter_errors(self):
        self.complete();self.q.observe(self.k,self.evidence(),1001)
        class Revoker:
            def revoke(self,channel):raise OSError("test revoker")
        with self.assertRaises(OSError):self.q.revoke_authorization(self.meta["channel"],Revoker(),self.vault)
        self.assertFalse(self.vault.d);self.assertIsNone(self.q.row(self.k)["remote_id"])
        self.assertEqual(self.q.c.execute("SELECT COUNT(*) FROM api_data").fetchone()[0],0)
    def test_expiration_and_forget(self):
        self.complete();self.q.observe(self.k,self.evidence(),1001)
        raw={"columnHeaders":[{"name":"views"}],"rows":[[41]]}
        self.q.save_raw("r",self.meta["channel"],"FakeID_0001","analytics_raw",raw,1001)
        self.assertEqual(self.q.read_raw("r",1002,self.meta["channel"])["response"],raw)
        self.assertIsNone(self.q.read_raw("r",1001+MAX_AGE,self.meta["channel"]))
        self.assertIsNone(self.q.row(self.k)["remote_id"])
        self.q.forget_channel(self.meta["channel"],self.vault,"revoked")
        self.assertFalse(self.vault.d)
        with self.assertRaises(ValueError):self.q.claim(self.k,1001+MAX_AGE)
    def test_delete_on_exact_remote_removal(self):
        self.complete();self.q.observe(self.k,self.evidence(),1001)
        self.q.remove_video_api_data(self.meta["channel"],"FakeID_0001")
        self.assertEqual(self.q.row(self.k)["state"],"RECONCILE")
        self.assertFalse(self.q.row(self.k)["remote_id"])
    def test_packaging_local_and_preview(self):
        p=self.c.with_name("preview.png")
        result=review(self.meta,self.c,allowed_hashtags=["#meditation","#occultkranti"],preview=p)
        self.assertEqual(result["issues"],[]);self.assertTrue(p.exists())
        m=dict(self.meta,title="432 Hz NO ADS #unrelated")
        self.assertGreaterEqual(len(review(m,self.c,allowed_hashtags=[])["issues"]),3)
    def test_budget_pause_returns_without_insert(self):
        self.ready();a=self.fake("budget")
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"READY");self.assertEqual(a.calls,[])
    def test_entire_asset_proof_before_first_insert(self):
        self.ready()
        with self.v.open("r+b") as f:f.seek(CHUNK+100);f.write(b"late mutation")
        a=self.fake();self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE");self.assertFalse(a.calls)
    def test_channel_lane_serializes_distinct_editions(self):
        self.ready();p=self.v.with_name("other.mp4");p.write_bytes(b"other")
        other=self.q.draft(dict(self.meta,title="432 Hz other"),p,self.c);r=self.q.row(other)
        self.q.mark_ready(other,{"video_sha256":r["video"]["sha256"],"cover_sha256":r["cover"]["sha256"],**dict.fromkeys(("full_decode_pass","source_verified","cover_visual_review","rights_confirmed","distinct_inventory_verified"),True)})
        self.q.approve(other,r["identity"])
        token=self.q.claim(self.k,1000);self.assertIsNotNone(token)
        self.assertIsNone(self.q.claim(other,1000))
        self.q.release(self.k,token)
        self.assertIsNotNone(self.q.claim(other,1001))
    def test_unchanged_308_retry_after_still_bounded(self):
        self.ready();a=self.fake("no_progress_retry_after")
        for _ in range(8):
            result=tick(self.q,self.k,a,self.vault,self.clock);self.clock.t+=200
        self.assertEqual(result,"RECONCILE");self.assertEqual(self.q.row(self.k)["reason"],"retry_budget")
        self.assertEqual(sum(m=="POST" for m,_,_ in a.calls),1)
    def test_accepted_session_secret_removed(self):
        self.complete();self.assertFalse(self.vault.d)
    def test_old_analytics_expiry_preserves_fresh_status(self):
        self.complete();self.q.observe(self.k,self.evidence(),1001)
        self.q.save_raw("r",self.meta["channel"],"FakeID_0001","analytics_raw",{"columnHeaders":[],"rows":[]},1001)
        with self.assertRaises(ValueError):self.q.read_raw("r",1002,"OTHER")
        with self.assertRaises(ValueError):self.q.save_raw("r","OTHER","FakeID_0001","analytics_raw",{"columnHeaders":[]},1002)
        self.q.observe(self.k,self.evidence(),1001+MAX_AGE-1)
        self.assertIsNone(self.q.read_raw("r",1001+MAX_AGE,self.meta["channel"]))
        self.assertEqual(self.q.row(self.k)["remote_id"],"FakeID_0001")
    def test_changed_review_invalidates_approval(self):
        self.ready();r=self.q.row(self.k);p=dict(r["qa"],review_note="new reviewed version")
        self.q.mark_ready(self.k,p)
        with self.assertRaises(ValueError):self.q.claim(self.k,1000)
    def test_unexplained_session_no_insert(self):
        self.ready();self.vault.put(self.k,"https://www.googleapis.com/upload/youtube/v3/videos?upload_id=old")
        a=self.fake();self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE");self.assertFalse(a.calls)
    def test_database_permissions(self):
        self.assertEqual(self.db.stat().st_mode&0o777,0o600)
        p=self.db.parent/"public";p.mkdir(mode=0o755);p.chmod(0o755)  # independent of restrictive umask
        with self.assertRaises(ValueError):Queue(p/"bad.sqlite")
    def test_same_session_reconcile_requires_exact_receipt(self):
        self.ready();a=self.fake("partial");tick(self.q,self.k,a,self.vault,self.clock)
        token=self.q.claim(self.k,1200);self.assertIsNotNone(token)
        self.assertIsNone(self.q.claim(self.k,1381))
        r=self.q.row(self.k);sr={"session_sha256":sha(self.vault.get(self.k).encode()),"job_key":self.k,"identity":r["identity"],"channel":self.meta["channel"],"actual_session_verified":True,"observed_at":1381}
        with self.assertRaises(ValueError):self.q.reconcile_resume(self.k,worker_stopped=True,owner_approved=True,vault=self.vault,session_receipt=dict(sr,channel="wrong"),now=1381)
        self.q.reconcile_resume(self.k,worker_stopped=True,owner_approved=True,vault=self.vault,session_receipt=sr,now=1381)
        self.clock.t=1381;self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"ACCEPTED_PRIVATE")
        self.assertEqual(sum(m=="POST" for m,_,_ in a.calls),1)
    def test_analytics_owner_guard(self):
        req=build_report("retention","2025-01-01","2025-01-02",video_id="FakeID_0001")
        class A:
            def verified_channel(self):return "SYNTHETIC_CHANNEL"
            def owns_video(self,v,c):return False
        with self.assertRaises(ValueError):authorize_report(A(),req,"SYNTHETIC_CHANNEL","FakeID_0001")
        with self.assertRaises(ValueError):authorize_report(A(),req,"OTHER","FakeID_0001")
    def test_cli_smoke(self):
        import subprocess,sys
        root=pathlib.Path(__file__).parent; m=self.v.with_name("metadata.json");m.write_text(json.dumps(self.meta))
        db=self.v.with_name("cli.sqlite")
        def run(*args):return subprocess.check_output([sys.executable,"-m","opensync.core","--db",str(db),*map(str,args)],text=True)
        k=run("draft",m,self.v,self.c).strip()
        self.assertEqual(json.loads(run("show",k))["state"],"DRAFT")
        self.assertEqual(len(json.loads(run("list"))),1)
    def test_native_analytics_only(self):
        r=build_report("retention","2025-01-01","2025-01-02",video_id="FakeID_0001")
        q=parse_qs(urlsplit(r["url"]).query)
        self.assertEqual(q["ids"],["channel==MINE"]);self.assertEqual(q["metrics"],["audienceWatchRatio,relativeRetentionPerformance"])
        terms=build_report("own_search_terms","2025-01-01","2025-01-02",video_id="FakeID_0001")
        qt=parse_qs(urlsplit(terms["url"]).query);self.assertEqual(qt["dimensions"],["insightTrafficSourceDetail"])
        self.assertIn("insightTrafficSourceType==YT_SEARCH",qt["filters"][0])
        with self.assertRaises(ValueError):build_report("trend_score","2025-01-01","2025-01-02")
    def test_session_allowlist(self):
        for u in ("http://www.googleapis.com/upload/youtube/v3/videos?upload_id=x","https://www.googleapis.com.evil/upload/youtube/v3/videos?upload_id=x","https://www.googleapis.com/upload/youtube/v3/videos?upload_id=x#y","https://www.googleapis.com/upload/youtube/v3/videos?upload_id=x&upload_id=y"):
            self.assertFalse(valid_url(u))
if __name__=="__main__":unittest.main()
