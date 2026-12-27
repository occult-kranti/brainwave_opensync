import unittest,tempfile,pathlib,copy
from shadow import *
from scheduler import ACTIVE
H=lambda x: hashlib.sha256(str(x).encode()).hexdigest()
def snap(now=100):
    return {"observed_at":now,"inventory_complete":False,"ordinary_ready_count":0,"ordinary_public_count":22,
       "active":[{"remote_id":"ActiveID123","target":"11:11:11","status":"UPLOAD_PENDING_PRIVATE","percent":26,"observed_at":now,"actual_upload_complete":False}],
       "retired":[{"remote_id":"CancelID123","terminal":"cancelled","owner_explicit":True}],
       "active_qa":[{"target":"9:09:09","status":"DIRECT_VIDEO_IN_PROGRESS"}]}
def rows():
    return [{"target":"9:09:09","encoded_seconds":32948,"stage":"STREAM_AUDIO_VERIFIED","logical_bytes":12384621161},
            {"target":"10:10:10","encoded_seconds":36609,"stage":"OFFLINE_AV_CERTIFIED","logical_bytes":13760537157}]
def portrait():
    p={"expected_source_sha256":H("source"),"source_start_s":24,"short_target_s":71,"family":"ascend_full_bleed"}
    r={"full_canary_decode":True,"source_sha256":H("source"),"seconds":10,"encode_wall_seconds":5}
    c={"inventory_status":"NOT_DUPLICATE_VERIFIED","source_sha256":H("source"),"source_start_s":24,"short_target_s":71,
        "visual_review_pass":True,"native_quality_equivalence_pass":True,"comparable_native_wall_seconds":100,"same_workload_and_hardware":True}
    return p,r,c
class Shadow(unittest.TestCase):
    def test_pin_drift_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            folder=pathlib.Path(d)
            for n in verify_pins():
                (folder/n).write_bytes((P/"pinned"/n).read_bytes())
            self.assertEqual(len(verify_pins(folder)),5)
            (folder/"scheduler.py").write_text("modified")
            with self.assertRaises(ValueError):verify_pins(folder)
    def test_live_like_snapshot_blocks_duplicate_and_storage(self):
        s=snap();p,r,c=portrait()
        o=plan_shadow(s,rows(),Resources(18500000000,5*2**30,9),[("portal",p,r,None)],101)
        self.assertEqual(o["ordinary_public_count"],22);self.assertEqual(o["ordinary_ready_count"],0)
        self.assertEqual(o["retired_transfer_count"],1);self.assertEqual(o["active_external"][0]["next"],"OBSERVE_ONLY_DO_NOT_RESTART")
        self.assertEqual(o["cutdown_actions"][0]["target"],"10:10:10")
        self.assertIn("SINGLE_STAGING_DISK_INSUFFICIENT",o["cutdown_actions"][0]["holds"])
        self.assertIn("EXTERNAL_TRANSFER_OWNS_UPLOAD_LANE",o["upload_blockers"])
        self.assertIn("CHANNEL_DUPLICATE_INVENTORY_INCOMPLETE",o["upload_blockers"])
        self.assertEqual(o["portrait_decisions"][0]["decision"],"HOLD_INVENTORY")
        self.assertEqual(o["cutdown_actions"][1]["offline_next"],"OBSERVE_EXISTING_QA_DO_NOT_DUPLICATE")
        self.assertEqual(o["verification_capacity"],"HELD_BY_EXISTING_QA")
        o2=plan_shadow(s,rows(),Resources(50*2**30,5*2**30,9),[("portal",p,r,c)],101)
        self.assertEqual(o2["portrait_decisions"][0]["decision"],"HOLD_INVENTORY")
        self.assertNotIn("ActiveID123",canonical(o));self.assertNotIn("CancelID123",canonical(o))
    def test_stale_aggregate_never_public_inference(self):
        o=plan_shadow(snap(),rows(),Resources(50*2**30,5*2**30,9),[],500)
        self.assertFalse(o["snapshot_fresh"]);self.assertIn("REFRESH_AUTHORITATIVE_PLATFORM_INVENTORY",o["upload_blockers"])
        self.assertEqual(o["active_external"][0]["observed_percent"],26)
    def test_active_retired_duplicate_fails(self):
        s=snap();s["retired"][0]["remote_id"]=s["active"][0]["remote_id"]
        with self.assertRaises(ValueError):verify_snapshot(s,101)
    def test_two_active_same_id_fails(self):
        s=snap();s["active"].append(copy.deepcopy(s["active"][0]))
        with self.assertRaises(ValueError):verify_snapshot(s,101)
    def test_pending_cannot_be_complete(self):
        s=snap();s["active"][0]["actual_upload_complete"]=True
        with self.assertRaises(ValueError):verify_snapshot(s,101)
    def test_no_active_but_inventory_incomplete(self):
        s=snap();s["active"]=[]
        o=plan_shadow(s,rows(),Resources(50*2**30,5*2**30,9),[],101)
        self.assertNotIn("EXTERNAL_TRANSFER_OWNS_UPLOAD_LANE",o["upload_blockers"])
        self.assertIn("CHANNEL_DUPLICATE_INVENTORY_INCOMPLETE",o["upload_blockers"])
        for a in o["cutdown_actions"]:self.assertEqual(a["next"],"HOLD_UPLOAD")
    def test_portrait_gate_distinct_quality_and_speed(self):
        p,r,c=portrait()
        self.assertEqual(portrait_route(p,r,c),"CROP_CANDIDATE_FULL_QA_REQUIRED")
        self.assertEqual(portrait_route(p,r,dict(c,inventory_status="ALREADY_PUBLIC")),"HOLD_INVENTORY")
        self.assertEqual(portrait_route(p,r,dict(c,native_quality_equivalence_pass=False)),"NATIVE_QUALITY_REQUIRED")
        self.assertEqual(portrait_route(p,r,dict(c,comparable_native_wall_seconds=20)),"NATIVE_NO_MATERIAL_SPEED_GAIN")
    def setup_queue(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        q=Scheduler(pathlib.Path(t.name)/"fixture.sqlite",Policy(disk_floor=100,ram_floor=100,max_cpu=2,lease_ttl=100))
        self.addCleanup(q.close)
        s={"source_sha256":H("s"),"source_program_sha256":H("prog"),"visual_sha256":H("v"),"layout_sha256":H("portrait"),
            "kind":"short","target_seconds":71,"encoded_seconds":71,"audio_mode":"native_original","format":"9:16"}
        q.register_source(s,receipt("source",source_sha256=s["source_sha256"],source_program_sha256=s["source_program_sha256"],full_original_decode=True))
        r={k:{"disk":10,"ram":10,"cpu":1} for k in ACTIVE};a=Resources(1000,1000,2);k=q.enqueue(s,r,now=0)
        x=q.claim("PLANNED","r",a,1);q.finish(k,x["token"],receipt("render",job_key=k,source_sha256=s["source_sha256"],actual_output=True),2)
        x=q.claim("RENDERED","qa",a,3);f=fixture();asset=f["sha256"];n=f["size"]
        q.finish(k,x["token"],receipt("qa",job_key=k,source_sha256=s["source_sha256"],encoded_seconds=71,
                  asset_sha256=asset,asset_bytes=n,full_input_sha=True,full_audio_pass=True,full_video_pass=True,cover_verified=True,native_source_bound=True,
                  transferable=receipt("fixture",asset_sha256=asset,asset_bytes=n,actual_materialized_or_authorized_route=True)),4)
        x=q.claim("READY","u",a,5)
        j={**f,"key":k,"channel":"SYNTHETIC_CHANNEL","title":"Synthetic fixture only","durationSeconds":71,"privacy":"private",
           "kids":False,"description":"Synthetic source bytes","tags":[]}
        return q,k,x["token"],j,a
    def test_full_queue_transport_integration_lost_partial(self):
        q,k,token,j,a=self.setup_queue();res=run_fixture(j,"lost_partial")
        self.assertEqual(res["counts"]["begin"],1);self.assertEqual(res["result"]["phase"],"ACCEPTED_PRIVATE")
        self.assertEqual(transport_finish_shadow(q,k,token,j,res,6)["state"],"ACCEPTED")
        self.assertIsNone(q.claim("READY","u2",a,7))
        self.assertEqual(res["processing"]["phase"],"PROCESSING")
        self.assertEqual(res["public_without_processed"]["phase"],"PROCESSING")
        self.assertEqual(res["wrong_id"]["phase"],"REVIEW")
        with self.assertRaises(ValueError):apply_public_shadow(q,k,res,{},8)
        self.assertEqual(q.row(k)["state"],"ACCEPTED")
        self.assertEqual(apply_public_shadow(q,k,res,{"actual_hd_processed":True,"actual_notice_clear":True,"actual_cover_verified":True},9)["state"],"PUBLIC")
        # Repeated claimed READY requests cannot resurrect public assets.
        self.assertIsNone(q.claim("READY","u",a,12))
    def test_ambiguous_begin_holds_in_reconcile(self):
        q,k,t,j,a=self.setup_queue();res=run_fixture(j,"ambiguous_begin")
        self.assertEqual(res["counts"]["begin"],1)
        self.assertEqual(transport_finish_shadow(q,k,t,j,res,6)["state"],"RECONCILE")
        self.assertIsNone(q.claim("READY","u",a,7))
    def test_incomplete_duplicate_inventory_no_insert(self):
        for case in ("duplicate","incomplete_inventory"):
            with self.subTest(case=case):
                q,k,t,j,a=self.setup_queue();res=run_fixture(j,case)
                self.assertEqual(res["counts"]["begin"],0)
                self.assertEqual(transport_finish_shadow(q,k,t,j,res,6)["state"],"RECONCILE")
    def test_malformed_accepted_receipt_does_not_transition(self):
        q,k,t,j,a=self.setup_queue();res=run_fixture(j,"normal");res["asset_sha256"]=H("wrong")
        with self.assertRaises(ValueError):transport_finish_shadow(q,k,t,j,res,6)
        self.assertEqual(q.row(k)["state"],"UPLOADING")
    def test_transport_output_only_fixture_and_pinned_job(self):
        q,k,t,j,a=self.setup_queue();res=run_fixture(j,"normal");res["fixture_only"]=False
        with self.assertRaises(ValueError):transport_finish_shadow(q,k,t,j,res,6)
        j["channel"]="actual_not_allowed"
        with self.assertRaises(ValueError):transport_finish_shadow(q,k,t,j,res,6)
if __name__=="__main__":unittest.main(verbosity=2)
