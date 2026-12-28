import unittest,tempfile,pathlib,concurrent.futures
from shadow import Scheduler,Policy,Resources,receipt,digest,HeadingSlots
from heading_slots import FAMILIES
from scheduler import ACTIVE
class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.tmp.name)/"db"
        self.q=Scheduler(self.path);self.h=HeadingSlots(self.q)
        self.r={k:{"disk":1,"ram":1,"cpu":1} for k in ACTIVE}
    def tearDown(self):self.q.close();self.tmp.cleanup()
    def edition(self,label,family,slot,kind="long"):
        s={"source_sha256":digest(label),"source_program_sha256":digest("P"+label),"visual_sha256":digest("V"+family),"layout_sha256":digest("L"+kind),
           "kind":kind,"target_seconds":8542 if kind=="long" else 71,"encoded_seconds":8542 if kind=="long" else 71,
           "audio_mode":"native_original","format":"16:9" if kind=="long" else "9:16"}
        self.q.register_source(s,receipt("source",source_sha256=s["source_sha256"],source_program_sha256=s["source_program_sha256"],full_original_decode=True))
        return {"key":self.q.enqueue(s,self.r),"family":family,"slot":slot,"preset":label,"frequency":"432 Hz"}
    def plan(self,f,n):
        return [self.edition(f"{f} {i}",f,i) for i in range(1,n+1)]
    def test_40_slots_and_11th_per_family(self):
        for f in FAMILIES:
            a=self.plan(f,11); self.h.reserve_plan(a)
            for e in a[:10]:self.assertEqual(self.h.cover_fields(e["key"])["heading"],"Chakra Tuning Meditation")
            self.assertEqual(self.h.cover_fields(a[10]["key"])["heading"],a[10]["preset"])
            self.assertEqual(self.h.cover_fields(a[10]["key"])["header"],"432 Hz · 2:22:22")
        self.assertEqual(sum(x["planned_slots"] for x in self.h.counts().values()),44)
        self.assertEqual(sum(x["confirmed_public"] for x in self.h.counts().values()),0)
    def test_retry_and_restart_preserve_10(self):
        a=self.plan("Dense Sand",11); self.h.reserve_plan(a[:10]);self.q.close()
        self.q=Scheduler(self.path);self.h=HeadingSlots(self.q);self.h.reserve_plan(a[9:])
        self.assertEqual(self.h.cover_fields(a[9]["key"])["planned_slot"],10)
        self.assertEqual(self.h.counts()["Dense Sand"],{"planned_slots":11,"confirmed_public":0})
    def test_gap_and_conflicting_replay_roll_back(self):
        a=self.plan("Ascend",3)
        with self.assertRaises(ValueError):self.h.reserve_plan([a[0],a[2]])
        self.assertEqual(self.h.counts()["Ascend"]["planned_slots"],0)
        self.h.reserve_plan(a[:2])
        with self.assertRaises(ValueError):self.h.reserve_plan([dict(a[0],family="Mandelbrot")])
        with self.assertRaises(ValueError):self.h.reserve_plan([dict(a[2],slot=2)])
        self.assertEqual(self.h.counts()["Ascend"]["planned_slots"],2)
    def test_exclusions(self):
        for reason,kind in (("short","short"),("historical_retouch","long"),("historical_retouch","long"),("preview","short")):
            e=self.edition(reason+str(self.q.c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]),"Ascend",None,kind)
            self.h.reserve_plan([dict(e,excluded=reason)])
            with self.assertRaises(ValueError):self.h.reserve_plan([dict(e,slot=1)])
            with self.assertRaises(ValueError):self.h.cover_fields(e["key"])
        self.assertEqual(self.h.counts()["Ascend"]["planned_slots"],0)
    def test_concurrent_batch_replay_and_worker_order(self):
        a=self.plan("Mandelbrot",11);self.h.reserve_plan(a)
        def run(i):
            q=Scheduler(self.path); h=HeadingSlots(q)
            try:h.reserve_plan(a);return h.cover_fields(a[i]["key"])["planned_slot"]
            finally:q.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(list(pool.map(run,reversed(range(11)))),list(reversed(range(1,12))))
        self.assertEqual(self.h.counts()["Mandelbrot"]["planned_slots"],11)
    def test_public_count_only_observed(self):
        e=self.plan("Astral Vision",1)[0];self.h.reserve_plan([e]);k=e["key"]
        a=Resources(100*2**30,10*2**30,6)
        x=self.q.claim("PLANNED","r",a,1)
        self.q.finish(k,x["token"],receipt("render",job_key=k,source_sha256=digest(e["preset"]),actual_output=True),2)
        x=self.q.claim("RENDERED","qa",a,3);asset=digest("fixture")
        self.q.finish(k,x["token"],receipt("qa",job_key=k,source_sha256=digest(e["preset"]),encoded_seconds=8542,
            asset_sha256=asset,asset_bytes=100,full_input_sha=True,full_audio_pass=True,full_video_pass=True,cover_verified=True,native_source_bound=True,
            transferable=receipt("f",asset_sha256=asset,asset_bytes=100,actual_materialized_or_authorized_route=True)),4)
        x=self.q.claim("READY","u",a,5)
        self.q.finish(k,x["token"],receipt("accept",job_key=k,asset_sha256=asset,asset_bytes=100,observed_platform="official_api",actual_acceptance=True,remote_id="FAKE"),6)
        common=dict(job_key=k,actual_observation=True,observed_platform="studio",remote_id="FAKE",actual_upload_complete=True,actual_hd_processed=True,actual_notice_clear=True,actual_cover_verified=True)
        self.q.observe(k,receipt("ready",state="RELEASE_READY",observed_at=7,**common),7)
        self.q.observe(k,receipt("schedule",state="SCHEDULED",observed_at=8,scheduled_at=100,actual_schedule_saved=True,**common),8)
        self.assertEqual(self.h.counts()["Astral Vision"]["confirmed_public"],0)
        with self.assertRaises(ValueError):self.q.observe(k,receipt("public",state="PUBLIC",observed_at=200,**common),200)
        self.q.observe(k,receipt("actual",state="PUBLIC",observed_at=201,actual_visibility="Public",**common),201)
        self.assertEqual(self.h.counts()["Astral Vision"]["confirmed_public"],1)
        sha=digest("cover")
        self.h.record_saved_cover(k,receipt("saved",job_key=k,remote_id="FAKE",cover_sha256=sha,observed_at=202,actual_cover_saved=True,observed_platform="studio"),202)
        self.assertEqual(self.h.cover_action(k,sha,digest("old")),"SAVED_WAIT_PROPAGATION_DO_NOT_RESEND")
        self.assertEqual(self.h.cover_action(k,sha,sha),"SAVED_PUBLIC_CONFIRMED")
        self.assertEqual(self.h.cover_action(k,digest("other")),"VERIFY_SAVED_STATE_BEFORE_ANY_WRITE")
    def test_creator_ad_badge_verified_only(self):
        e=self.plan("Ascend",1)[0];self.h.reserve_plan([e]);k=e["key"]
        proof=receipt("ads",job_key=k,creator_ads_added=False,actual_creator_settings_verified=True,observed_platform="studio",observed_at=10)
        self.assertIsNone(self.h.cover_fields(k)["ad_badge"])
        self.assertEqual(self.h.cover_fields(k,proof,11)["ad_badge"],"NO ADS ADDED")
        self.assertIsNone(self.h.cover_fields(k,proof,500)["ad_badge"])
        self.assertIsNone(self.h.cover_fields(k,dict(proof,job_key="wrong"),11)["ad_badge"])
if __name__=="__main__":unittest.main()
