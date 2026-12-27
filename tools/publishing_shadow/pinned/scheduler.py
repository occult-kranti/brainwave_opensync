"""Offline production scheduler. No network, platform actions, deletions, or live DB binding.

The calling verifier must produce real receipts, and the transport adapter must use
the official platform/session workflow. The DB records proof and leases; it is NOT
an upload API or an authenticity oracle. SQLite DB must be on a local filesystem.
"""
from __future__ import annotations
import contextlib
from dataclasses import dataclass
from hashlib import sha256
import json
import os
import shutil
import sqlite3
import time
import uuid

GIB = 2**30
LONG_FUTURE = {2*3600+22*60+22,3*3600+33*60+33,4*3600+44*60+44,5*3600+55*60+55}
LEGACY_CUTDOWNS = {10*3600+10*60+10,9*3600+9*60+9,8*3600+8*60+8,7*3600+7*60+7,6*3600+6*60+6,5*3600+55*60+55}
SHORTS = {71,142}
ACTIVE = {"RENDERING","VERIFYING","PACKAGING","UPLOADING"}
STAGED = {"PLANNED":"RENDERING","RENDERED":"VERIFYING","OFFLINE_CERTIFIED":"PACKAGING","READY":"UPLOADING"}
EXPIRY_RECOVERY = {"RENDERING":"PLANNED","VERIFYING":"RENDERED","PACKAGING":"OFFLINE_CERTIFIED","UPLOADING":"RECONCILE"}
END_STATES = {"ACCEPTED","PROCESSING","RELEASE_READY","SCHEDULED","PUBLIC","FAILED","CANCELLED"}

def check(cond, message):
    if not cond: raise ValueError(message)

def hexsha(value):
    return isinstance(value,str) and len(value)==64 and all(c in "0123456789abcdef" for c in value)

def canonical(v): return json.dumps(v, sort_keys=True, separators=(",",":"), allow_nan=False)
def digest(v): return sha256(canonical(v).encode()).hexdigest()
def intpos(v): return type(v) is int and v>0
def receipt(p):
    # A content-addressed receipt permits audit/reconciliation; it does not
    # independently establish authenticity. Trust only the designated adapter.
    check(isinstance(p,dict) and hexsha(p.get("receipt_sha256")), "unbound proof receipt")
    return p

@dataclass(frozen=True)
class Resources:
    disk: int
    ram: int
    cpu: int
    def __post_init__(self):
        for v in (self.disk,self.ram,self.cpu):
            check(type(v) is int and v>=0,"invalid resource snapshot")

@dataclass(frozen=True)
class Policy:
    disk_floor: int=8*GIB
    ram_floor: int=3*GIB
    max_cpu: int=6
    max_render: int=2
    max_verify: int=1
    max_package: int=1
    max_upload: int=1
    max_attempts: int=3
    lease_ttl: int=180
    # Conservative disk floor must be raised by deployment if browser upload
    # can duplicate the entire file in its staging directory.

def snapshot(path, cpu_ceiling=None):
    raw=None
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                raw=int(line.split()[1])*1024;break
    check(raw is not None,"no actual available RAM observation")
    cpu=len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else (os.cpu_count() or 1)
    return Resources(shutil.disk_usage(path).free,raw,min(cpu,cpu_ceiling or cpu))

def validate_spec(s):
    for k in ("source_sha256","source_program_sha256","visual_sha256","layout_sha256"):
        check(hexsha(s.get(k)),f"missing exact {k}")
    target=s.get("target_seconds"); duration=s.get("encoded_seconds")
    check(intpos(target) and intpos(duration),"bad duration")
    kind=s.get("kind")
    check(s.get("audio_mode") in ("native_original","native_source_phase_adapted"),"not authorized native audio")
    check(s.get("format") in ("16:9","9:16"),"unsupported format")
    if kind=="short":
        check(target in SHORTS and s["format"]=="9:16" and duration in (target,target-1),"unsupported short")
        if s.get("derived_from_master") is not None:
            check(hexsha(s["derived_from_master"]),"invalid parent SHA")
            p=receipt(s.get("portrait_quality"))
            check(p.get("parent_sha256")==s["derived_from_master"] and p.get("layout_sha256")==s["layout_sha256"]
                  and p.get("actual_geometry_ok") is True and p.get("native_audio_sync_ok") is True
                  and p.get("distinct_from_existing") is True and p.get("measured_faster") is True,
                  "portrait reuse needs a distinct, faster, actual quality proof")
    elif kind=="long":
        check(s["format"]=="16:9","wrong long format")
        check(target in LONG_FUTURE or (s.get("legacy_cutdown") is True and target in LEGACY_CUTDOWNS),
              "future length unsupported")
        check(duration in (target,target-1),"wrong encoding duration")
    else: raise ValueError("unsupported kind")
    # Entire identity binds source bytes, phase program, visual/layout and duration.
    return digest({k:s[k] for k in ("source_sha256","source_program_sha256","visual_sha256","layout_sha256",
                                     "kind","target_seconds","encoded_seconds","audio_mode","format")})

def rewrite_mode(s, p):
    """Conditional candidate—not a certificate or permission to skip testing."""
    try:
        receipt(p)
        check(p.get("source_sha256")==s["source_sha256"] and p.get("source_program_sha256")==s["source_program_sha256"]
              and p.get("visual_sha256")==s["visual_sha256"],"wrong source key")
        for k in ("actual_independent_ab","exact_native_phase","actual_closed_gop","exact_decoded_frames",
                  "actual_packet_equality","native_continuous_audio","target_end_fade_verified"):
            check(p.get(k) is True,f"missing {k}")
    except (ValueError,KeyError,TypeError):
        return "NATIVE_RENDER_REQUIRED"
    return "CERTIFIED_VISUAL_REUSE_CANDIDATE"

class Scheduler:
    def __init__(self,path,policy=Policy()):
        self.policy=policy;self.c=sqlite3.connect(path,timeout=15,isolation_level=None)
        self.c.row_factory=sqlite3.Row
        self.c.execute("PRAGMA foreign_keys=ON")
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.execute("PRAGMA synchronous=FULL")
        self.c.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(
          key TEXT PRIMARY KEY,spec TEXT NOT NULL,kind TEXT NOT NULL,target INTEGER NOT NULL,
          state TEXT NOT NULL,resources TEXT NOT NULL,priority INTEGER NOT NULL DEFAULT 0,
          token TEXT, worker TEXT,expires REAL, attempts INTEGER NOT NULL DEFAULT 0,
          active_disk INTEGER NOT NULL DEFAULT 0,active_ram INTEGER NOT NULL DEFAULT 0,active_cpu INTEGER NOT NULL DEFAULT 0,
          proof TEXT,asset_sha TEXT,asset_bytes INTEGER, remote_id TEXT UNIQUE,
          observed REAL,revision INTEGER NOT NULL DEFAULT 0,error TEXT);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
          key TEXT NOT NULL REFERENCES jobs(key),at REAL NOT NULL,state TEXT NOT NULL,detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS remote_history(remote_id TEXT PRIMARY KEY,key TEXT NOT NULL REFERENCES jobs(key), reason TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sources(key TEXT PRIMARY KEY,proof TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_stage_priority ON jobs(state,target DESC,key);
        """)
    @contextlib.contextmanager
    def atomic(self):
        self.c.execute("BEGIN IMMEDIATE")
        try: yield;self.c.commit()
        except BaseException: self.c.rollback();raise
    def event(self,key,state,at,detail):
        self.c.execute("INSERT INTO events(key,at,state,detail) VALUES(?,?,?,?)",(key,at,state,canonical(detail)))
    def row(self,k):
        row=self.c.execute("SELECT * FROM jobs WHERE key=?",(k,)).fetchone()
        check(row is not None,"unknown job")
        return dict(row)
    def register_source(self,s,p):
        receipt(p); check(hexsha(s.get("source_sha256")) and hexsha(s.get("source_program_sha256")),"source missing")
        for k in ("source_sha256","source_program_sha256"):
            check(p.get(k)==s[k],"source proof mismatch")
        check(p.get("full_original_decode") is True,"source has no full original decode")
        key=digest([s["source_sha256"],s["source_program_sha256"]]); data=canonical(p)
        with self.atomic():
            old=self.c.execute("SELECT proof FROM sources WHERE key=?",(key,)).fetchone()
            if old: check(old["proof"]==data,"source certificate immutable under same identity")
            else:self.c.execute("INSERT INTO sources VALUES(?,?)",(key,data))
        return key
    def enqueue(self,s,res,priority=0,now=None):
        k=validate_spec(s); now=time.time() if now is None else now
        check(type(priority) is int,"priority not integer")
        normal={}
        for state in ACTIVE:
            v=res.get(state)
            check(isinstance(v,dict) and set(v)=={"disk","ram","cpu"},"missing stage resource request")
            normal[state]=Resources(**v).__dict__
        data=canonical(s)
        with self.atomic():
            sk=digest([s["source_sha256"],s["source_program_sha256"]])
            check(self.c.execute("SELECT 1 FROM sources WHERE key=?",(sk,)).fetchone(),"uncertified source")
            row=self.c.execute("SELECT key FROM jobs WHERE key=?",(k,)).fetchone()
            if not row:
                self.c.execute("INSERT INTO jobs(key,spec,kind,target,state,resources,priority) VALUES(?,?,?,?,?,?,?)",
                               (k,data,s["kind"],s["target_seconds"],"PLANNED",canonical(normal),priority))
                self.event(k,"PLANNED",now,{"event":"enqueue"})
        return k
    def recover(self,now):
        expired=self.c.execute("SELECT key,state,attempts FROM jobs WHERE state IN ('RENDERING','VERIFYING','PACKAGING','UPLOADING') AND token IS NOT NULL AND expires<=?",(now,)).fetchall()
        for r in expired:
            # A lease expiry fences stale completion, but is NOT proof that a
            # worker stopped. Hold its reservations until real supervisor
            # evidence exists; do not requeue potentially still-running work.
            state="RECONCILE" if r["state"]=="UPLOADING" else "RECONCILE_LOCAL"
            self.c.execute("""UPDATE jobs SET state=?,expires=NULL,revision=revision+1,error=? WHERE key=?""",
                           (state,"expired:"+r["state"],r["key"]))
            self.event(r["key"],state,now,{"event":"lease_expired","from":r["state"]})
        return len(expired)
    def recover_local(self,key,p,now=None):
        now=time.time() if now is None else now;receipt(p)
        with self.atomic():
            r=self.row(key)
            check(r["state"]=="RECONCILE_LOCAL" and p.get("job_key")==key and
                  p.get("expired_token")==r["token"] and p.get("worker")==r["worker"] and
                  p.get("actual_worker_stopped") is True and
                  type(p.get("observed_at")) in (int,float) and 0<=now-p["observed_at"]<=300,
                  "local retry needs fresh exact worker termination evidence")
            previous=r["error"].split(":",1)[1]
            state=EXPIRY_RECOVERY[previous]
            if r["attempts"]>=self.policy.max_attempts:state="FAILED"
            self.c.execute("""UPDATE jobs SET state=?,token=NULL,worker=NULL,expires=NULL,
              active_disk=0,active_ram=0,active_cpu=0,revision=revision+1,error=NULL WHERE key=?""",(state,key))
            self.event(key,state,now,{"event":"verified_local_worker_stopped","receipt":p["receipt_sha256"]})
    def claim(self,stage,worker,actual,now=None):
        now=time.time() if now is None else now
        check(stage in STAGED and isinstance(worker,str) and worker,"bad claim")
        check(isinstance(actual,Resources),"fresh resource snapshot required")
        nextstate=STAGED[stage];p=self.policy
        limits={"RENDERING":p.max_render,"VERIFYING":p.max_verify,"PACKAGING":p.max_package,"UPLOADING":p.max_upload}
        with self.atomic():
            self.recover(now)
            # A potentially accepted transfer is reconciled before another starts.
            if nextstate=="UPLOADING" and self.c.execute("SELECT 1 FROM jobs WHERE state IN ('RECONCILE','ACCEPTED') LIMIT 1").fetchone():
                return None
            count=self.c.execute("SELECT COUNT(*) FROM jobs WHERE state=? OR (state='RECONCILE_LOCAL' AND error=?)",(nextstate,"expired:"+nextstate)).fetchone()[0]
            if count>=limits[nextstate]: return None
            used=self.c.execute("SELECT COALESCE(SUM(active_disk),0),COALESCE(SUM(active_ram),0),COALESCE(SUM(active_cpu),0) FROM jobs WHERE state IN ('RENDERING','VERIFYING','PACKAGING','UPLOADING','RECONCILE_LOCAL','RECONCILE','ACCEPTED')").fetchone()
            # Upload order is longest eligible long first, then Shorts. No smaller job
            # blocked by a long job's disk estimate except when no job fits. Bounded
            # concurrency and actual resource headroom take precedence over priority.
            for r in self.c.execute("SELECT * FROM jobs WHERE state=? ORDER BY CASE kind WHEN 'long' THEN 0 ELSE 1 END,target DESC,priority DESC,key",(stage,)):
                req=json.loads(r["resources"])[nextstate]; d,m,c=req["disk"],req["ram"],req["cpu"]
                if actual.disk-used[0]-d<p.disk_floor or actual.ram-used[1]-m<p.ram_floor or used[2]+c>min(p.max_cpu,actual.cpu): continue
                token=uuid.uuid4().hex
                self.c.execute("""UPDATE jobs SET state=?,token=?,worker=?,expires=?,attempts=attempts+1,
                  active_disk=?,active_ram=?,active_cpu=?,revision=revision+1 WHERE key=?""",
                  (nextstate,token,worker,now+p.lease_ttl,d,m,c,r["key"]))
                self.event(r["key"],nextstate,now,{"event":"claim","worker":worker})
                return self.row(r["key"])
            return None
    def _leased(self,key,token,now):
        r=self.row(key);check(r["state"] in ACTIVE and r["token"]==token and now<r["expires"],"stale/invalid lease fence")
        return r
    def heartbeat(self,key,token,actual,now=None):
        now=time.time() if now is None else now
        check(isinstance(actual,Resources),"fresh resource snapshot required")
        with self.atomic():
            r=self._leased(key,token,now)
            check(actual.disk>=self.policy.disk_floor and actual.ram>=self.policy.ram_floor,"resource floor reached; pause safely")
            self.c.execute("UPDATE jobs SET expires=? WHERE key=?",(now+self.policy.lease_ttl,key))
    def finish(self,key,token,p,now=None):
        now=time.time() if now is None else now
        receipt(p)
        with self.atomic():
            r=self._leased(key,token,now);s=json.loads(r["spec"]);stage=r["state"]
            state=None; remote=None;sha=r["asset_sha"];size=r["asset_bytes"]
            check(p.get("job_key")==key,"proof bound to another job")
            if stage=="RENDERING":
                check(p.get("source_sha256")==s["source_sha256"] and p.get("actual_output") is True,"missing rendered output proof")
                state="RENDERED"
            elif stage=="VERIFYING":
                check(p.get("source_sha256")==s["source_sha256"] and p.get("encoded_seconds")==s["encoded_seconds"],"proof source or duration mismatch")
                check(hexsha(p.get("asset_sha256")) and intpos(p.get("asset_bytes")),"missing exact asset identity")
                check(all(p.get(n) is True for n in ("full_input_sha","full_audio_pass","full_video_pass","cover_verified","native_source_bound")),"QA incomplete")
                sha=p["asset_sha256"];size=p["asset_bytes"]
                # Nonmaterialized logical proof never becomes upload-ready solely by QA.
                transfer=p.get("transferable")
                if transfer:
                    receipt(transfer)
                    check(transfer.get("asset_sha256")==sha and transfer.get("asset_bytes")==size and
                          transfer.get("actual_materialized_or_authorized_route") is True,"missing transferable asset proof")
                    state="READY"
                else:state="OFFLINE_CERTIFIED"
            elif stage=="PACKAGING":
                check(p.get("asset_sha256")==sha and p.get("asset_bytes")==size and
                      p.get("actual_materialized_or_authorized_route") is True,"materialization/transport incomplete")
                state="READY"
            elif stage=="UPLOADING":
                check(p.get("asset_sha256")==sha and p.get("asset_bytes")==size,"upload source mismatch")
                check(p.get("observed_platform") in ("official_api","studio") and p.get("actual_acceptance") is True and
                      isinstance(p.get("remote_id"),str) and len(p["remote_id"])>0,"missing actual platform acceptance")
                remote=p["remote_id"];check(not self.c.execute("SELECT 1 FROM remote_history WHERE remote_id=?",(remote,)).fetchone(),"remote ID already retired")
                state="ACCEPTED"
            check(state is not None,"bad transition")
            self.c.execute("""UPDATE jobs SET state=?,proof=?,asset_sha=?,asset_bytes=?,remote_id=COALESCE(?,remote_id),
              observed=CASE WHEN ? IS NOT NULL THEN ? ELSE observed END,
              token=NULL,worker=NULL,expires=NULL,
              active_disk=CASE WHEN ?='ACCEPTED' THEN active_disk ELSE 0 END,
              active_ram=CASE WHEN ?='ACCEPTED' THEN active_ram ELSE 0 END,
              active_cpu=CASE WHEN ?='ACCEPTED' THEN active_cpu ELSE 0 END,attempts=0,
              revision=revision+1,error=NULL WHERE key=?""",(state,canonical(p),sha,size,remote,remote,now,state,state,state,key))
            self.event(key,state,now,{"event":"finish","receipt":p["receipt_sha256"]})
            return self.row(key)
    def fail(self,key,token,reason,now=None):
        now=time.time() if now is None else now
        check(isinstance(reason,str) and len(reason)<=300,"bounded error reason required")
        with self.atomic():
            r=self._leased(key,token,now);state=EXPIRY_RECOVERY[r["state"]]
            if state!="RECONCILE" and r["attempts"]>=self.policy.max_attempts:state="FAILED"
            # fail() is called by worker only after its own local process has ended.
            # Upload failures can be ambiguous (timeout after acceptance); retain reserve.
            keep=state=="RECONCILE"
            self.c.execute("""UPDATE jobs SET state=?,error=?,token=NULL,worker=NULL,expires=NULL,
               active_disk=CASE WHEN ? THEN active_disk ELSE 0 END,
               active_ram=CASE WHEN ? THEN active_ram ELSE 0 END,
               active_cpu=CASE WHEN ? THEN active_cpu ELSE 0 END,revision=revision+1 WHERE key=?""",(state,reason,keep,keep,keep,key))
            self.event(key,state,now,{"event":"fail","reason":reason})
    def observe(self,key,p,now=None):
        """Record fresh exact platform evidence. No network or time-based promotion."""
        now=time.time() if now is None else now
        receipt(p);check(p.get("observed_platform") in ("official_api","studio") and p.get("job_key")==key,"wrong observation provenance")
        check(p.get("actual_observation") is True and type(p.get("observed_at")) in (float,int) and p["observed_at"]<=now and now-p["observed_at"]<=300,
              "stale or hypothetical observation")
        with self.atomic():
            r=self.row(key);obs=p["observed_at"];old=r["state"];new=p.get("state");rid=p.get("remote_id")
            check(r["observed"] is None or obs>=r["observed"],"out of order observation")
            check(old in {"RECONCILE","ACCEPTED","PROCESSING","RELEASE_READY","SCHEDULED","PUBLIC"},"unexpected platform state")
            if old=="RECONCILE":
                # Recovered acceptance requires source matching, not title heuristics.
                check(new=="ACCEPTED" and p.get("asset_sha256")==r["asset_sha"] and p.get("exact_transfer_reconciled") is True and
                      isinstance(rid,str) and rid,"uncertain transfer must be reconciled with exact source identity")
                check(not self.c.execute("SELECT 1 FROM remote_history WHERE remote_id=?",(rid,)).fetchone(),"retired remote ID")
            else:
                check(rid==r["remote_id"] and rid,"wrong remote ID")
                allowed={"ACCEPTED":{"ACCEPTED","PROCESSING","RELEASE_READY"},"PROCESSING":{"PROCESSING","RELEASE_READY"},
                         "RELEASE_READY":{"RELEASE_READY","SCHEDULED","PUBLIC"},"SCHEDULED":{"SCHEDULED","PUBLIC"},"PUBLIC":{"PUBLIC"}}
                check(new in allowed[old],"invalid platform transition")
            if new in ("PROCESSING","RELEASE_READY","SCHEDULED","PUBLIC"):
                check(p.get("actual_upload_complete") is True,"transfer completion must be observed")
            if new in ("RELEASE_READY","SCHEDULED","PUBLIC"):
                check(all(p.get(n) is True for n in ("actual_hd_processed","actual_notice_clear","actual_cover_verified")),"release quality not verified")
            if new=="SCHEDULED":
                check(type(p.get("scheduled_at")) in (int,float) and p.get("actual_schedule_saved") is True,"no saved schedule evidence")
                if old=="SCHEDULED":
                    check(p["scheduled_at"]==json.loads(r["proof"])["scheduled_at"],"unexpected schedule change")
                else:
                    check(60<=p["scheduled_at"]-obs<=600,"schedule must be verified within1–10min at creation")
            if new=="PUBLIC":
                check(p.get("actual_visibility")=="Public","elapsed time is not Public evidence")
            keep=new=="ACCEPTED"
            self.c.execute("""UPDATE jobs SET state=?,remote_id=?,observed=?,proof=?,revision=revision+1,
              token=NULL,worker=NULL,expires=NULL,
              active_disk=CASE WHEN ? THEN active_disk ELSE 0 END,
              active_ram=CASE WHEN ? THEN active_ram ELSE 0 END,
              active_cpu=CASE WHEN ? THEN active_cpu ELSE 0 END WHERE key=?""",
              (new,rid,obs,canonical(p),keep,keep,keep,key))
            self.event(key,new,now,{"event":"observation","receipt":p["receipt_sha256"]})
    def authorize_retry(self,key,p,now=None):
        """Only record explicit terminal cancellation/failure and specific owner retry.
        This does not cancel the transfer or invoke any external service."""
        now=time.time() if now is None else now;receipt(p)
        with self.atomic():
            r=self.row(key)
            check(r["state"] in {"RECONCILE","ACCEPTED","PROCESSING"},"retry not supported")
            check(p.get("job_key")==key and p.get("owner_explicit_retry") is True and
                  p.get("actual_terminal_transfer_observed") is True and p.get("original_preserved_verified") is True
                  and p.get("observed_platform") in ("studio","official_api") and
                  p.get("remote_id")==r["remote_id"] and p.get("terminal_state") in ("cancelled","failed","confirmed_no_transfer")
                  and p.get("original_asset_sha256")==r["asset_sha"]
                  and type(p.get("observed_at")) in (int,float) and 0<=now-p["observed_at"]<=300,
                  "retry requires explicit owner + fresh terminal evidence + original intact")
            if r["remote_id"] is None:
                check(p["terminal_state"]=="confirmed_no_transfer","unknown ID requires confirmed no transfer")
            if r["remote_id"]:
                self.c.execute("INSERT INTO remote_history VALUES(?,?,?)",(r["remote_id"],key,p["terminal_state"]))
            self.c.execute("""UPDATE jobs SET state='READY',remote_id=NULL,observed=NULL,proof=?,attempts=0,revision=revision+1,
              token=NULL,worker=NULL,expires=NULL,active_disk=0,active_ram=0,active_cpu=0 WHERE key=?""",(canonical(p),key))
            self.event(key,"READY",now,{"event":"authorized_retry","receipt":p["receipt_sha256"]})
    def status(self):
        return {r[0]:r[1] for r in self.c.execute("SELECT state,COUNT(*) FROM jobs GROUP BY state")}
    def close(self):
        self.c.close()
