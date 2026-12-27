import unittest, tempfile, pathlib, concurrent.futures, sqlite3, json
from scheduler import *
H=lambda x:sha256(str(x).encode()).hexdigest()
def R(label="r",**kwargs): return {"receipt_sha256":H(label),**kwargs}
def spec(t=2*3600+22*60+22,visual="v",fmt="16:9",kind="long",**kw):
    return {"source_sha256":H("source"),"source_program_sha256":H("program"),"visual_sha256":H(visual),
        "layout_sha256":H(fmt),"kind":kind,"target_seconds":t,"encoded_seconds":t-1,"audio_mode":"native_original","format":fmt,**kw}
def res(disk=10,ram=10,cpu=1):
    return {k:{"disk":disk,"ram":ram,"cpu":cpu} for k in ACTIVE}
def fullproof(key,s,**kwargs):
    return R("qa",job_key=key,source_sha256=s["source_sha256"],encoded_seconds=s["encoded_seconds"],
        asset_sha256=H(key),asset_bytes=100,full_input_sha=True,full_audio_pass=True,full_video_pass=True,
        cover_verified=True,native_source_bound=True,**kwargs)
def acceptable(key):
    return R("accept",job_key=key,asset_sha256=H(key),asset_bytes=100,observed_platform="studio",actual_acceptance=True,remote_id="video"+key)
def obs(k,state,time=10,rid=None,**kwargs):
    return R(state,job_key=k,observed_platform="studio",actual_observation=True,observed_at=time,state=state,
        remote_id=rid or "video"+k,actual_upload_complete=state!="ACCEPTED",**kwargs)
class TestScheduler(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory(); self.db=pathlib.Path(self.dir.name)/"q.db"
        self.p=Policy(disk_floor=100,ram_floor=100,max_cpu=4,max_render=2,max_verify=1,max_package=1,max_upload=1,
            max_attempts=2,lease_ttl=20)
        self.s=Scheduler(self.db,self.p);self.a=Resources(1000,1000,4)
        self.src=spec();self.s.register_source(self.src,R(source_sha256=self.src["source_sha256"],
                source_program_sha256=self.src["source_program_sha256"],full_original_decode=True))
    def tearDown(self):self.s.close();self.dir.cleanup()
    def add(self,s=None,rr=None):
        return self.s.enqueue(s or spec(),rr or res(),now=0)
    def rendered(self,k):
        r=self.s.claim("PLANNED","r",self.a,now=1);self.assertEqual(r["key"],k)
        self.s.finish(k,r["token"],R(job_key=k,source_sha256=H("source"),actual_output=True),now=2)
    def ready(self,k,s=None,virtual=False):
        s=s or spec();self.rendered(k)
        r=self.s.claim("RENDERED","qa",self.a,now=3);self.assertEqual(r["key"],k)
        p=fullproof(k,s)
        if not virtual: p["transferable"]=R(asset_sha256=H(k),asset_bytes=100,actual_materialized_or_authorized_route=True)
        return self.s.finish(k,r["token"],p,now=4)
    def accepted(self,k):
        self.ready(k);r=self.s.claim("READY","upload",self.a,now=5)
        self.s.finish(k,r["token"],acceptable(k),now=6)
    def test_enqueue_dedupe_across_workers(self):
        def add(i):
            q=Scheduler(self.db,self.p)
            try:return q.enqueue(spec(),res(),now=i)
            finally:q.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as e:
            keys=list(e.map(add,range(64)))
        self.assertEqual(len(set(keys)),1);self.assertEqual(self.s.status(),{"PLANNED":1})
    def test_concurrent_claim_fence_resource_limit(self):
        for i in range(20):self.add(spec(visual=str(i)),res(cpu=2))
        def claim(i):
            q=Scheduler(self.db,self.p)
            try:return q.claim("PLANNED",str(i),self.a,now=1)
            finally:q.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as e:
            claimed=[x for x in e.map(claim,range(32)) if x]
        self.assertEqual(len(claimed),2);self.assertNotEqual(claimed[0]["key"],claimed[1]["key"])
        self.assertEqual(self.s.status(),{"PLANNED":18,"RENDERING":2})
    def test_longest_then_short(self):
        a=self.add(spec(visual="a"));b=self.add(spec(5*3600+55*60+55,visual="b"))
        c=self.add(spec(142,"c","9:16","short"))
        self.assertEqual(self.s.claim("PLANNED","w1",self.a,1)["key"],b)
        self.assertEqual(self.s.claim("PLANNED","w2",self.a,1)["key"],a)
        self.assertIsNone(self.s.claim("PLANNED","w3",self.a,1))
    def test_resource_floor_and_fit(self):
        huge=self.add(spec(5*3600+55*60+55,visual="big"),res(disk=950))
        small=self.add(spec(visual="small"))
        self.assertEqual(self.s.claim("PLANNED","w",self.a,1)["key"],small)
        self.assertIsNone(self.s.claim("PLANNED","w2",self.a,1))
    def test_bad_source_and_durations(self):
        with self.assertRaises(ValueError):self.add(spec(660))
        with self.assertRaises(ValueError):self.add(spec(source_sha256=H("different")))
        with self.assertRaises(ValueError):self.add(spec(audio_mode="new_audio"))
        with self.assertRaises(ValueError):self.add(spec(143,"x","9:16","short"))
    def test_portrait_quality(self):
        s=spec(71,"portrait","9:16","short",derived_from_master=H("parent"))
        with self.assertRaises(ValueError):self.add(s)
        s["portrait_quality"]=R(parent_sha256=s["derived_from_master"],layout_sha256=s["layout_sha256"],
            actual_geometry_ok=True,native_audio_sync_ok=True,distinct_from_existing=True,measured_faster=False)
        with self.assertRaises(ValueError):self.add(s)
        s["portrait_quality"]["measured_faster"]=True
        self.add(s)
    def test_rewrite_source_specific(self):
        s=spec()
        p=R(source_sha256=s["source_sha256"],source_program_sha256=s["source_program_sha256"],
            visual_sha256=s["visual_sha256"],actual_independent_ab=True,exact_native_phase=True,actual_closed_gop=True,
            exact_decoded_frames=True,actual_packet_equality=True,native_continuous_audio=True,target_end_fade_verified=True)
        self.assertEqual(rewrite_mode(s,p),"CERTIFIED_VISUAL_REUSE_CANDIDATE")
        p["source_program_sha256"]=H("wrong")
        self.assertEqual(rewrite_mode(s,p),"NATIVE_RENDER_REQUIRED")
        self.assertEqual(rewrite_mode(s,{}),"NATIVE_RENDER_REQUIRED")
    def test_stale_lease_fence(self):
        k=self.add()
        r1=self.s.claim("PLANNED","w1",self.a,1)
        self.assertIsNone(self.s.claim("PLANNED","w2",self.a,22))
        self.assertEqual(self.s.row(k)["state"],"RECONCILE_LOCAL")
        self.s.recover_local(k,R(job_key=k,worker="w1",expired_token=r1["token"],actual_worker_stopped=True,observed_at=22),22)
        r2=self.s.claim("PLANNED","w2",self.a,22)
        self.assertNotEqual(r1["token"],r2["token"])
        with self.assertRaises(ValueError):self.s.finish(k,r1["token"],R(job_key=k,source_sha256=H("source"),actual_output=True),23)
        self.s.finish(k,r2["token"],R(job_key=k,source_sha256=H("source"),actual_output=True),23)
    def test_bounded_failed_retry(self):
        k=self.add()
        for t in (1,5):
            r=self.s.claim("PLANNED","w",self.a,t)
            self.s.fail(k,r["token"],"render failure",t+1)
        self.assertEqual(self.s.row(k)["state"],"FAILED")
        self.assertIsNone(self.s.claim("PLANNED","w",self.a,10))
    def test_heartbeat_and_actual_floor(self):
        k=self.add();r=self.s.claim("PLANNED","w",self.a,1)
        self.s.heartbeat(k,r["token"],self.a,10)
        self.assertEqual(self.s.row(k)["expires"],30)
        with self.assertRaises(ValueError):self.s.heartbeat(k,r["token"],Resources(99,1000,4),11)
    def test_virtual_not_ready_then_packaging(self):
        k=self.add();r=self.ready(k,virtual=True);self.assertEqual(r["state"],"OFFLINE_CERTIFIED")
        self.assertIsNone(self.s.claim("READY","u",self.a,5))
        lease=self.s.claim("OFFLINE_CERTIFIED","p",self.a,5)
        with self.assertRaises(ValueError):self.s.finish(k,lease["token"],R(job_key=k,asset_sha256=H("wrong"),asset_bytes=100,actual_materialized_or_authorized_route=True),6)
        self.s.finish(k,lease["token"],R(job_key=k,asset_sha256=H(k),asset_bytes=100,actual_materialized_or_authorized_route=True),6)
        self.assertEqual(self.s.row(k)["state"],"READY")
    def test_missing_actual_video_qa(self):
        k=self.add();self.rendered(k);r=self.s.claim("RENDERED","qa",self.a,3)
        p=fullproof(k,spec());p["full_video_pass"]=False
        with self.assertRaises(ValueError):self.s.finish(k,r["token"],p,4)
        self.assertEqual(self.s.row(k)["state"],"VERIFYING")
    def test_uncertain_upload_after_expiry_requires_reconciliation(self):
        k=self.add();self.ready(k)
        r=self.s.claim("READY","upload",self.a,5)
        self.assertIsNone(self.s.claim("READY","upload2",self.a,26));self.assertEqual(self.s.row(k)["state"],"RECONCILE")
        with self.assertRaises(ValueError):self.s.finish(k,r["token"],acceptable(k),27)
        with self.assertRaises(ValueError):self.s.observe(k,obs(k,"ACCEPTED",27,asset_sha256=H("wrong"),exact_transfer_reconciled=True),27)
        self.s.observe(k,obs(k,"ACCEPTED",27,asset_sha256=H(k),exact_transfer_reconciled=True),27)
        self.assertEqual(self.s.row(k)["state"],"ACCEPTED")
    def test_platform_status_must_be_actual(self):
        k=self.add();self.accepted(k)
        checkfields=dict(actual_hd_processed=True,actual_notice_clear=True,actual_cover_verified=True)
        with self.assertRaises(ValueError):self.s.observe(k,obs(k,"PUBLIC",10,**checkfields,actual_visibility="Public"),10)
        self.s.observe(k,obs(k,"PROCESSING",10),10)
        self.s.observe(k,obs(k,"RELEASE_READY",11,**checkfields),11)
        with self.assertRaises(ValueError):self.s.observe(k,obs(k,"SCHEDULED",12,**checkfields,actual_schedule_saved=True,scheduled_at=1000),12)
        self.s.observe(k,obs(k,"SCHEDULED",12,**checkfields,actual_schedule_saved=True,scheduled_at=100),12)
        self.assertEqual(self.s.row(k)["state"],"SCHEDULED") # no inference after scheduled time
        self.s.observe(k,obs(k,"SCHEDULED",120,**checkfields,actual_schedule_saved=True,scheduled_at=100),120)
        self.assertEqual(self.s.row(k)["state"],"SCHEDULED")
        with self.assertRaises(ValueError):self.s.observe(k,obs(k,"PUBLIC",130,**checkfields,actual_visibility="Private"),130)
        self.s.observe(k,obs(k,"PUBLIC",130,**checkfields,actual_visibility="Public"),130)
        self.assertEqual(self.s.row(k)["state"],"PUBLIC")
    def test_wrong_rid_retry_and_tombstone(self):
        k=self.add();self.accepted(k)
        with self.assertRaises(ValueError):self.s.observe(k,obs(k,"PROCESSING",9,"wrong"),9)
        p=R(job_key=k,owner_explicit_retry=True,actual_terminal_transfer_observed=True,original_preserved_verified=True,
          observed_platform="studio",remote_id="video"+k,terminal_state="cancelled",observed_at=9,original_asset_sha256=H(k))
        q=dict(p,owner_explicit_retry=False)
        with self.assertRaises(ValueError):self.s.authorize_retry(k,q,9)
        self.s.authorize_retry(k,p,9)
        r=self.s.claim("READY","u",self.a,10)
        with self.assertRaises(ValueError):self.s.finish(k,r["token"],acceptable(k),11)
        self.s.finish(k,r["token"],dict(acceptable(k),remote_id="freshID"),11)
        self.assertEqual(self.s.row(k)["remote_id"],"freshID")
    def test_duplicate_platform_id(self):
        k=self.add();self.accepted(k)
        self.s.observe(k,obs(k,"PROCESSING",10),10)
        s=spec(visual="other");k2=self.add(s);self.ready(k2,s)
        q=self.s.claim("READY","u",self.a,11)
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.finish(k2,q["token"],dict(acceptable(k2),remote_id="video"+k),12)
    def test_no_resurrection_from_public(self):
        k=self.add();self.accepted(k);fields=dict(actual_hd_processed=True,actual_notice_clear=True,actual_cover_verified=True)
        self.s.observe(k,obs(k,"RELEASE_READY",10,**fields),10)
        self.s.observe(k,obs(k,"PUBLIC",11,**fields,actual_visibility="Public"),11)
        self.assertEqual(self.add(),k);self.assertIsNone(self.s.claim("PLANNED","w",self.a,12))
    def test_accepted_transfer_holds_resource_until_observed_complete(self):
        k=self.add(rr=res(disk=700));self.ready(k)
        self.s.finish(k,self.s.claim("READY","u",self.a,5)["token"],acceptable(k),6)
        self.assertEqual(self.s.row(k)["active_disk"],700)
        k2=self.add(spec(visual="next"),res(disk=250))
        self.assertIsNone(self.s.claim("PLANNED","r",self.a,7))
        v=obs(k,"PROCESSING",8);v["actual_upload_complete"]=False
        with self.assertRaises(ValueError):self.s.observe(k,v,8)
        self.s.observe(k,obs(k,"PROCESSING",9),9)
        self.assertEqual(self.s.row(k)["active_disk"],0)
        self.assertEqual(self.s.claim("PLANNED","r",self.a,10)["key"],k2)
    def test_expiry_keeps_resource_until_stopped_not_only_fence(self):
        k=self.add(rr=res(disk=700));r=self.s.claim("PLANNED","worker",self.a,1)
        self.add(spec(visual="other"),res(disk=250))
        self.assertIsNone(self.s.claim("PLANNED","retry",self.a,22))
        self.assertEqual(self.s.row(k)["active_disk"],700)
        with self.assertRaises(ValueError):self.s.recover_local(k,R(job_key=k,worker="worker",expired_token=r["token"],actual_worker_stopped=False,observed_at=22),22)
        self.s.recover_local(k,R(job_key=k,worker="worker",expired_token=r["token"],actual_worker_stopped=True,observed_at=22),22)
        self.assertEqual(self.s.row(k)["active_disk"],0)
if __name__=="__main__":unittest.main(verbosity=2)
