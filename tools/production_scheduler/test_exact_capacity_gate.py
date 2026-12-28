import sqlite3, threading, unittest, uuid
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from exact_capacity_gate import Device, Growth, Measurement, ExactGate, available_by_device, edition_identity, capture_measurement

G=1024**3
def h(n): return f"{n:064x}"
def spec(n): return {"source_sha256":h(n),"program_sha256":h(n+100),"visual_sha256":h(n+200),"layout_sha256":h(n+300),"format":"16:9","display_seconds":4271,"encoded_seconds":4270,"audio_mode":"native_original"}

class GateTests(unittest.TestCase):
    def setUp(self):
        self.now=10_000_000_000
        self.floors={"dev-root":8*G,"dev-target":4*G}
        self.c=sqlite3.connect(":memory:",isolation_level=None)
        self.g=ExactGate(self.c,"boot-a",self.floors,clock_ns=lambda:self.now,lease_ns=1_000_000_000)
    def tearDown(self):self.c.close()
    def snap(self,root=20*G,target=18*G,growth=(),external=None,**kwargs):
        return Measurement(kwargs.get("host","boot-a"),kwargs.get("sid","s1"),kwargs.get("time",self.now),{"dev-root":Device(root,self.floors["dev-root"]),"dev-target":Device(target,self.floors["dev-target"])},tuple(growth),kwargs.get("complete",True),external or {})
    def claim(self,n,req=None,s=None,cp=None,out=None,count=41,worker="w",**kwargs):
        s=s or self.snap()
        return self.g.claim(spec(n),out or h(n+1000),count,cp,worker,req or {"dev-root":1*G},s,cross_route_complete=kwargs.pop("route",True),external_snapshot_id=kwargs.pop("snapshot_id",s.sample_id),**kwargs)
    def stop(self,r,worker="w",**kwargs):
        return {"edition_key":r["edition_key"],"token":r["token"],"worker":worker,"worker_host_epoch":"boot-a","observer_host_epoch":"boot-a","actual_worker_stopped":True,"receipt_sha":h(999),"observed_ns":self.now,**kwargs}
    def test_alias_sampler_uses_minimum_same_device_and_real_available_blocks(self):
        paths=["r1","r2","t"];dev={"r1":11,"r2":11,"t":22};blocks={"r1":20,"r2":18,"t":30}
        m=capture_measurement(paths,{"11":8*G,"22":4*G},"boot-a",lambda sid:(),lambda sid:{"22":G},inventory_complete=True,clock_ns=lambda:self.now,stat=lambda p:SimpleNamespace(st_dev=dev[p]),statvfs=lambda p:SimpleNamespace(f_bavail=blocks[p],f_frsize=G))
        self.assertEqual(len(m.devices),2);self.assertEqual(m.devices["11"].free,18*G);self.assertEqual(m.devices["22"].free,30*G)
        cap=available_by_device(m,{},now_ns=self.now,host_epoch="boot-a")
        self.assertEqual(cap,{"11":10*G,"22":25*G})
    def test_snapshot_defensively_copies_and_freezes_maps(self):
        d={"dev-root":Device(20*G,8*G)};e={"dev-root":G};m=Measurement("boot-a","s",self.now,d,(),True,e)
        d["dev-root"]=Device(1,0);e["dev-root"]=0
        self.assertEqual(m.devices["dev-root"].free,20*G);self.assertEqual(m.external_remaining["dev-root"],G)
        with self.assertRaises(TypeError):m.devices["dev-root"]=Device(5,1)
    def test_slow_sample_rejected(self):
        ticks=iter([0,1_000_000_001])
        with self.assertRaises(ValueError):capture_measurement(["r"],{"11":G},"boot-a",lambda sid:(),lambda sid:{},inventory_complete=True,clock_ns=lambda:next(ticks),stat=lambda p:SimpleNamespace(st_dev=11),statvfs=lambda p:SimpleNamespace(f_bavail=20,f_frsize=G))
    def test_measured_remaining_growth_avoids_double_count(self):
        a=self.claim(1,{"dev-root":6*G});self.assertEqual(a["state"],"CLAIMED")
        # Initially 20GiB free; active growth 6GiB. Worker has allocated 4GiB.
        # Now free=16GiB; actual remaining=2GiB. Protected floor=8GiB.
        s=self.snap(root=16*G,growth=[Growth(a["token"],"dev-root","s1",4*G)])
        b=self.claim(2,{"dev-root":5*G},s)
        self.assertEqual(b["state"],"CLAIMED");self.assertEqual(b["available_by_device"]["dev-root"],6*G)
        # Old complete-reserve subtraction leaves only 2GiB and rejects 5GiB.
        self.assertEqual(16*G-8*G-6*G,2*G)
    def test_unknown_growth_conservative(self):
        self.claim(1,{"dev-root":6*G})
        b=self.claim(2,{"dev-root":5*G},self.snap(root=16*G))
        self.assertEqual(b["state"],"HOLD_CAPACITY")
    def test_wrong_device_no_credit_and_external_growth(self):
        a=self.claim(1,{"dev-root":6*G,"dev-target":2*G})
        s=self.snap(root=16*G,target=16*G,growth=[Growth(a["token"],"dev-target","s1",2*G)],external={"dev-root":1*G})
        b=self.claim(2,{"dev-root":2*G},s);self.assertEqual(b["state"],"HOLD_CAPACITY")
        c=self.claim(3,{"dev-target":5*G},s);self.assertEqual(c["state"],"CLAIMED")
    def test_stale_future_wrong_host_and_incomplete_snapshots(self):
        for s in [self.snap(time=self.now-5_000_000_001),self.snap(time=self.now+1),self.snap(host="boot-b"),self.snap(complete=False)]:
            with self.assertRaises(ValueError):self.claim(1,s=s)
    def test_configured_floor_cannot_be_lowered(self):
        s=self.snap();s=replace(s,devices={**s.devices,"dev-root":Device(20*G,0)})
        with self.assertRaises(ValueError):self.claim(1,s=s)
    def test_duplicate_unbound_or_over_budget_growth_rejected(self):
        a=self.claim(1,{"dev-root":G})
        g=Growth(a["token"],"dev-root","s1",G)
        for obs in [(g,g),(replace(g,sample_id="old"),),(replace(g,allocated=G+1),),(replace(g,device_id="dev-target"),),(replace(g,claim_token="bad"),)]:
            with self.assertRaises(ValueError):self.claim(2,s=self.snap(growth=obs))
    def test_external_route_and_identity_held(self):
        self.assertEqual(self.claim(1,route=False)["state"],"HOLD_INVENTORY")
        self.assertEqual(self.claim(1,snapshot_id="stale")["state"],"HOLD_INVENTORY")
        self.assertEqual(self.claim(1,external_editions=[edition_identity(spec(1))])["state"],"HOLD_EXTERNAL_DUPLICATE")
        self.assertEqual(self.claim(1,external_outputs=[h(1001)])["state"],"HOLD_EXTERNAL_DUPLICATE")
        self.assertEqual(self.claim(1,external_editions=(x for x in [edition_identity(spec(1))]))["state"],"HOLD_EXTERNAL_DUPLICATE")
    def test_duplicate_exact_edition_and_output_key(self):
        a=self.claim(1);self.assertEqual(self.claim(1)["state"],"HOLD_EXISTING_CLAIMED")
        self.assertEqual(self.claim(1,out=h(8888))["state"],"HOLD_EXISTING_CLAIMED")
        self.assertEqual(self.claim(2,out=h(1001))["state"],"HOLD_OUTPUT_COLLISION")
    def test_segment_lineage_gap_and_conflicting_retry(self):
        a=self.claim(1);k=a["edition_key"];token=a["token"];cp=a["checkpoint_sha"]
        with self.assertRaises(ValueError):self.g.commit_segment(k,token,2,cp,h(1),h(2))
        b=self.g.commit_segment(k,token,1,cp,h(1),h(2));self.assertEqual(b["verified_segments"],1)
        self.assertEqual(self.g.commit_segment(k,token,1,cp,h(1),h(2))["state"],"ALREADY_COMMITTED")
        with self.assertRaises(ValueError):self.g.commit_segment(k,token,1,cp,h(3),h(2))
        with self.assertRaises(ValueError):self.g.commit_segment(k,token,2,cp,h(4),h(5))
    def test_33_of_41_crash_expired_claim_and_resume_exact_checkpoint(self):
        a=self.claim(1);cp=a["checkpoint_sha"]
        for i in range(1,34):cp=self.g.commit_segment(a["edition_key"],a["token"],i,cp,h(100+i),h(200+i))["checkpoint_sha"]
        self.now+=1_000_000_001
        self.assertEqual(self.claim(1)["state"],"HOLD_EXISTING_RECONCILE")
        with self.assertRaises(ValueError):self.g.commit_segment(a["edition_key"],a["token"],34,cp,h(134),h(234))
        with self.assertRaises(ValueError):self.g.pause_confirmed(a["edition_key"],a["token"],worker_stopped_proof=self.stop(a,worker="wrong"),expected_checkpoint=cp)
        self.g.pause_confirmed(a["edition_key"],a["token"],worker_stopped_proof=self.stop(a),expected_checkpoint=cp)
        with self.assertRaises(ValueError):self.claim(1,cp=h(666))
        b=self.claim(1,cp=cp);self.assertEqual(b["verified_segments"],33);self.assertNotEqual(a["token"],b["token"])
        for i in range(34,42):cp=self.g.commit_segment(b["edition_key"],b["token"],i,cp,h(100+i),h(200+i))["checkpoint_sha"]
        self.assertEqual(self.g.output_produced(b["edition_key"],b["token"],output_sha=h(12345),full_verification_sha=h(12346),worker_stopped_proof=self.stop(b),expected_checkpoint=cp)["state"],"OUTPUT_PRODUCED")
        self.assertEqual(self.claim(1)["state"],"HOLD_EXISTING_OUTPUT_PRODUCED")
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM exact_segments").fetchone()[0],41)
    def test_incomplete_output_not_ready(self):
        a=self.claim(1);cp=a["checkpoint_sha"]
        with self.assertRaises(ValueError):self.g.output_produced(a["edition_key"],a["token"],output_sha=h(100),full_verification_sha=h(101),worker_stopped_proof=self.stop(a),expected_checkpoint=cp)
    def test_heartbeat_respects_floors_and_no_extension_without_measurement(self):
        a=self.claim(1,{"dev-root":G});self.now+=500_000_000
        self.assertEqual(self.g.heartbeat(a["edition_key"],a["token"],self.snap(root=8*G))["state"],"HOLD_CAPACITY_PAUSE")
        self.assertEqual(self.g.heartbeat(a["edition_key"],a["token"],self.snap())["state"],"LEASE_EXTENDED")
        self.now+=600_000_000
        self.assertEqual(self.g.commit_segment(a["edition_key"],a["token"],1,a["checkpoint_sha"],h(1),h(2))["state"],"CHECKPOINT_COMMITTED")
    def test_one_of_24_racing_same_edition_claims(self):
        uri="file:race_"+uuid.uuid4().hex+"?mode=memory&cache=shared"
        keeper=sqlite3.connect(uri,uri=True,isolation_level=None);ExactGate(keeper,"boot-a",self.floors,clock_ns=lambda:self.now)
        barrier=threading.Barrier(24)
        def run(i):
            c=sqlite3.connect(uri,uri=True,isolation_level=None,timeout=0.1)
            # Avoid concurrent schema DDL; initialization before race is serialized externally.
            with init_lock:g=ExactGate(c,"boot-a",self.floors,clock_ns=lambda:self.now)
            barrier.wait()
            try:return g.claim(spec(17),h(1017),41,None,"w"+str(i),{"dev-root":G},self.snap(),cross_route_complete=True,external_snapshot_id="s1")["state"]
            finally:c.close()
        init_lock=threading.Lock()
        with ThreadPoolExecutor(max_workers=24) as pool:results=list(pool.map(run,range(24)))
        self.assertEqual(results.count("CLAIMED"),1);self.assertTrue(all(x=="CLAIMED" or x.startswith("HOLD_") for x in results));self.assertEqual(keeper.execute("SELECT COUNT(*) FROM exact_claims").fetchone()[0],1)
        keeper.close()

if __name__=="__main__":unittest.main(verbosity=2)
