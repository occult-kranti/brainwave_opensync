"""Bounded reproducible synthetic stress workload (no actual media/platform I/O)."""
import tempfile,pathlib,time,random,concurrent.futures,json
from scheduler import *
from test_scheduler import spec,res,R,H
def run():
    rng=random.Random(207)
    labels=sorted(LONG_FUTURE,reverse=True)
    specs=[]
    for i in range(180):
        if i%3==0:s=spec(71 if i%2==0 else 142,str(i),"9:16","short")
        else:s=spec(labels[i%4],str(i))
        specs.append(s)
    workload=specs*4;rng.shuffle(workload)
    baseline_start=time.perf_counter();baseline=[validate_spec(s) for s in workload];baseline_time=time.perf_counter()-baseline_start
    # Baseline is explicitly a simplistic non-deduplicating FIFO manifest, not
    # a measured legacy app.
    with tempfile.TemporaryDirectory() as d:
        db=pathlib.Path(d)/"bench.sqlite"
        p=Policy(disk_floor=100,ram_floor=100,max_cpu=4,max_render=2,max_verify=1,lease_ttl=5,max_attempts=2)
        scheduler=Scheduler(db,p);scheduler.register_source(spec(),R(source_sha256=H("source"),source_program_sha256=H("program"),full_original_decode=True))
        start=time.perf_counter()
        def add(s):
            q=Scheduler(db,p)
            try:q.enqueue(s,res(cpu=2),now=0)
            finally:q.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as e:list(e.map(add,workload))
        enqueue_wall=time.perf_counter()-start
        actual=Resources(1000,1000,4)
        def claim(i):
            q=Scheduler(db,p)
            try:return q.claim("PLANNED",str(i),actual,now=1)
            finally:q.close()
        start=time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as e:claims=[x for x in e.map(claim,range(64)) if x]
        claim_wall=time.perf_counter()-start
        keys={x["key"] for x in claims}
        assert len(keys)==len(claims)==2 and all(x["target"]==max(LONG_FUTURE) for x in claims)
        # Crash all first workers; lease recovery assigns only two fresh fences.
        assert scheduler.claim("PLANNED","retry1",actual,7) is None
        for old in claims:
            scheduler.recover_local(old["key"],R(job_key=old["key"],worker=old["worker"],expired_token=old["token"],
                actual_worker_stopped=True,observed_at=7),7)
        r1=scheduler.claim("PLANNED","retry1",actual,7)
        r2=scheduler.claim("PLANNED","retry2",actual,7)
        assert r1 and r2 and {r1["key"],r2["key"]}==keys
        stale_rejections=0
        for old in claims:
            try:scheduler.finish(old["key"],old["token"],R(job_key=old["key"],source_sha256=H("source"),actual_output=True),8)
            except ValueError:stale_rejections+=1
        assert stale_rejections==2
        out={"synthetic_jobs":180,"submissions":len(workload),"baseline_naive_fifo_manifest_rows":len(baseline),
             "unique_identity_count":len(set(baseline)),"dedupe_rows":scheduler.c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],
             "duplicate_submissions_suppressed":len(workload)-180,
             "baseline_manifest_only_wall_s":baseline_time,"scheduler_enqueue_wall_s_8_threads":enqueue_wall,
             "parallel_claim_attempts":64,"parallel_claim_successes":len(claims),"parallel_claim_wall_s":claim_wall,
             "max_cpu_requested":sum(x["active_cpu"] for x in claims),"lease_expiry_reassignments":2,
             "stale_completion_rejections":stale_rejections,
             "scope":"synthetic scheduler workload only; baseline is intentionally naive FIFO, not measured production render speed"}
        scheduler.close()
        return out
if __name__=="__main__":print(json.dumps(run(),indent=2))
