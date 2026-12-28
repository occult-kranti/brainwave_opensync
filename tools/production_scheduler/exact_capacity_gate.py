"""Offline resource/edition claim gate for shared local scheduler integration.

No renderer, filesystem mutation, publication, network or credential handling.
Measurement and receipt authenticity belong to designated real adapters.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from types import MappingProxyType
from collections.abc import Mapping

HEX = re.compile(r"^[a-f0-9]{64}$")
ACTIVE = ("CLAIMED", "RECONCILE")

def need(v, reason):
    if not v:
        raise ValueError(reason)

def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def is_sha(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None

def amount(value):
    return type(value) is int and value >= 0

@dataclass(frozen=True)
class Device:
    free: int
    floor: int

    def __post_init__(self):
        need(amount(self.free) and amount(self.floor), "invalid device capacity")

@dataclass(frozen=True)
class Growth:
    """Actual allocated bytes already reflected in THIS free-space observation.
    Never use logical/sparse size, delayed estimates, or cumulative traffic.
    """
    claim_token: str
    device_id: str
    sample_id: str
    allocated: int

@dataclass(frozen=True)
class Measurement:
    host_epoch: str
    sample_id: str
    measured_ns: int
    devices: dict[str, Device]  # stable mounted device identity; aliases merged
    growth: tuple[Growth, ...]
    inventory_complete: bool
    external_remaining: dict[str, int]  # bounded growth of other known processes

    def __post_init__(self):
        # A worker cannot mutate the observation while another uses it.
        need(isinstance(self.devices,Mapping) and isinstance(self.external_remaining,Mapping),"invalid measurement maps")
        object.__setattr__(self,"devices",MappingProxyType(dict(self.devices)))
        object.__setattr__(self,"growth",tuple(self.growth))
        object.__setattr__(self,"external_remaining",MappingProxyType(dict(self.external_remaining)))

def capture_measurement(path_aliases, floors, host_epoch, growth_reader, external_reader, *, inventory_complete,
                        clock_ns=time.monotonic_ns, stat=os.stat, statvfs=os.statvfs,
                        max_window_ns=1_000_000_000):
    """Capture per-device free bytes from authorized existing paths, read-only.

    `growth_reader(sample_id)` must report only proven monotonic allocated bytes
    of this claim, existing before the *later* free-space readings, exclusive to
    the reservation (no reflink/dedup/sparse-credit guesses). Do not credit volatile
    temp files: if cleanup/truncation can race this sample, return no credit.
    External observer must provide bounded remaining growth and attest complete
    process inventory under the same scheduler admission ownership.
    """
    need(isinstance(path_aliases,(tuple,list)) and path_aliases and len(set(path_aliases))==len(path_aliases),"distinct authorized path aliases required")
    need(inventory_complete is True,"complete process inventory required")
    start=clock_ns();sid=uuid.uuid4().hex
    growth=tuple(growth_reader(sid));external=dict(external_reader(sid))
    devices={}
    for path in path_aliases:
        dev=str(stat(path).st_dev)
        need(dev in floors,"unconfigured filesystem device")
        v=statvfs(path)
        need(str(stat(path).st_dev)==dev,"filesystem device changed during observation")
        free=v.f_bavail*v.f_frsize
        need(amount(free),"invalid observed free blocks")
        # Aliased paths cannot double count capacity; take conservative minimum.
        prev=devices.get(dev)
        devices[dev]=Device(min(prev.free,free) if prev else free,floors[dev])
    need(set(devices)==set(floors),"missing configured filesystem measurement")
    end=clock_ns();need(0<=end-start<=max_window_ns,"non-coherent/slow resource snapshot")
    return Measurement(host_epoch,sid,start,devices,growth,True,external)

def edition_identity(spec):
    fields = ("source_sha256", "program_sha256", "visual_sha256", "layout_sha256",
              "format", "display_seconds", "encoded_seconds", "audio_mode")
    need(set(spec) == set(fields), "exact edition identity fields required")
    for k in fields[:4]:
        need(is_sha(spec[k]), "invalid " + k)
    need(spec["format"] in ("9:16", "16:9") and spec["audio_mode"] in ("native_original", "native_source_phase_adapted"), "unsupported source/format")
    need(type(spec["display_seconds"]) is int and spec["display_seconds"] > 0 and
         type(spec["encoded_seconds"]) is int and spec["encoded_seconds"]>0 and spec["encoded_seconds"] in (spec["display_seconds"], spec["display_seconds"] - 1), "invalid signed duration")
    return sha(spec)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

def device_request(request, devices):
    need(isinstance(request, dict) and request and all(isinstance(k, str) and k in devices and amount(v) for k,v in request.items()), "unknown/invalid device request")
    return request

def available_by_device(snapshot, active, *, now_ns, host_epoch, max_age_ns=5_000_000_000):
    """Return additional allocatable physical bytes after floors and reservations.

    `active`: token -> device -> peak incremental allocated bytes (not media size).
    A fresh measured portion can reduce only that exact token/device reservation.
    Unobserved portions retain their complete reservation.
    """
    need(isinstance(snapshot, Measurement) and snapshot.inventory_complete is True and snapshot.host_epoch == host_epoch and bool(snapshot.sample_id),
         "complete same-host inventory required")
    need(amount(snapshot.measured_ns) and 0 <= now_ns - snapshot.measured_ns <= max_age_ns, "stale or future capacity measurement")
    need(snapshot.devices and all(isinstance(k,str) and k and isinstance(v,Device) for k,v in snapshot.devices.items()), "missing device capacity/floors")
    need(isinstance(snapshot.external_remaining, Mapping) and all(k in snapshot.devices and amount(v) for k,v in snapshot.external_remaining.items()), "unbounded external growth")
    for req in active.values(): device_request(req,snapshot.devices)
    realized = {}
    for g in snapshot.growth:
        need(isinstance(g,Growth) and g.sample_id == snapshot.sample_id and g.claim_token in active and
             g.device_id in active[g.claim_token] and amount(g.allocated), "unbound realized growth observation")
        key = (g.claim_token,g.device_id)
        need(key not in realized and g.allocated <= active[g.claim_token][g.device_id], "duplicate/exceeded growth budget")
        realized[key] = g.allocated
    free = {k: v.free-v.floor-snapshot.external_remaining.get(k,0) for k,v in snapshot.devices.items()}
    for token,req in active.items():
        for dev,peak in req.items():
            free[dev] -= peak-realized.get((token,dev),0)
    return free

SCHEMA = """
CREATE TABLE IF NOT EXISTS exact_claims(
    edition_key TEXT PRIMARY KEY, spec TEXT NOT NULL, output_key TEXT NOT NULL UNIQUE,
    segment_total INTEGER NOT NULL, checkpoint_sha TEXT NOT NULL, verified_segments INTEGER NOT NULL,
    state TEXT NOT NULL, token TEXT UNIQUE, worker TEXT, host_epoch TEXT,
    peak_request TEXT, expires_ns INTEGER,
    output_sha TEXT UNIQUE, full_verification_sha TEXT, stop_receipt TEXT,
    CHECK(verified_segments>=0 AND verified_segments<=segment_total),
    CHECK(state IN ('CLAIMED','RECONCILE','PAUSED','OUTPUT_PRODUCED'))
);
CREATE TABLE IF NOT EXISTS exact_segments(
    edition_key TEXT NOT NULL REFERENCES exact_claims(edition_key), idx INTEGER NOT NULL,
    segment_sha TEXT NOT NULL, verification_sha TEXT NOT NULL,
    previous_checkpoint TEXT NOT NULL, resulting_checkpoint TEXT NOT NULL,
    PRIMARY KEY(edition_key,idx)
);
"""

class ExactGate:
    """Use a single local ledger. Atomic BEGIN IMMEDIATE only around metadata.

    Real integration must call under the same scheduler DB/transaction ownership
    or replace its claim transaction, never run an independent competing ledger.
    An expired lease keeps the output and entire remaining reservation blocked.
    """
    def __init__(self, connection: sqlite3.Connection, host_epoch: str, floors: dict[str,int], *, clock_ns=time.monotonic_ns, lease_ns=180_000_000_000):
        need(isinstance(host_epoch,str) and host_epoch and amount(lease_ns) and lease_ns>0, "invalid host lease configuration")
        need(isinstance(floors,dict) and floors and all(isinstance(k,str) and k and amount(v) for k,v in floors.items()),"fixed configured device floors required")
        self.floors=dict(floors)
        need(not connection.in_transaction,"initialize schema outside existing transaction")
        self.c=connection
        self.c.row_factory=sqlite3.Row
        self.host_epoch=host_epoch
        self.clock_ns=clock_ns
        self.lease_ns=lease_ns
        self.c.execute("PRAGMA foreign_keys=ON")
        self.c.executescript(SCHEMA)

    def _begin(self):
        # Busy is a fail-closed decision; caller may re-observe and retry later.
        try:
            self.c.execute("BEGIN IMMEDIATE")
            return True
        except sqlite3.OperationalError as e:
            if getattr(e,"sqlite_errorcode",0) & 255 in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
                return False
            raise

    def _row(self,key):
        return self.c.execute("SELECT * FROM exact_claims WHERE edition_key=?",(key,)).fetchone()

    def _reconcile_expired(self,now):
        self.c.execute("""UPDATE exact_claims SET state='RECONCILE' WHERE state='CLAIMED'
                          AND (host_epoch<>? OR expires_ns<=?)""",(self.host_epoch,now))

    def _capacity(self, measurement, now):
        need(isinstance(measurement,Measurement) and {k:v.floor for k,v in measurement.devices.items()}==self.floors,"measurement floors/devices differ from configured policy")
        active={}
        for a in self.c.execute("SELECT token,peak_request FROM exact_claims WHERE state IN ('CLAIMED','RECONCILE')"):
            need(a["token"] and a["peak_request"],"active reservation missing")
            active[a["token"]]=json.loads(a["peak_request"])
        return available_by_device(measurement,active,now_ns=now,host_epoch=self.host_epoch)

    def claim(self, spec, output_key, segment_total, expected_checkpoint, worker, request, measurement, *, cross_route_complete=False, external_snapshot_id=None, external_editions=(), external_outputs=()):
        """Claim new or exact paused output. Return reason/lease, not READY.
        output_key identifies canonical destination independent of temporary path.
        External exact outputs and editions must have been reconciled by caller.
        """
        key=edition_identity(spec)
        need(is_sha(output_key) and type(segment_total) is int and segment_total>0 and isinstance(worker,str) and worker, "invalid output/segment plan")
        need(expected_checkpoint is None or is_sha(expected_checkpoint), "invalid expected checkpoint")
        if cross_route_complete is not True or not isinstance(measurement,Measurement) or external_snapshot_id!=measurement.sample_id:
            return {"state":"HOLD_INVENTORY"}
        external_editions=tuple(external_editions);external_outputs=tuple(external_outputs)
        need(all(is_sha(x) for x in external_editions) and all(is_sha(x) for x in external_outputs),"unverified external identities")
        if key in external_editions or output_key in external_outputs:
            return {"state":"HOLD_EXTERNAL_DUPLICATE"}
        if not self._begin():
            return {"state":"HOLD_BUSY"}
        try:
            now=self.clock_ns()
            self._reconcile_expired(now)
            r=self._row(key)
            if r and r["state"]!="PAUSED":
                self.c.commit()
                return {"state":"HOLD_EXISTING_"+r["state"],"edition_key":key}
            if r:
                need(r["spec"]==canonical(spec) and r["output_key"]==output_key and r["segment_total"]==segment_total and
                     expected_checkpoint==r["checkpoint_sha"] and is_sha(r["stop_receipt"]), "resume plan/checkpoint/termination mismatch")
            else:
                need(expected_checkpoint is None, "new edition cannot adopt unrelated checkpoint")
            other=self.c.execute("SELECT edition_key FROM exact_claims WHERE output_key=? AND edition_key<>?",(output_key,key)).fetchone()
            if other:
                self.c.commit()
                return {"state":"HOLD_OUTPUT_COLLISION"}
            avail=self._capacity(measurement,now)
            device_request(request,measurement.devices)
            # Any known device below protected floor is a global safe-pause signal,
            # even if requested output is on a different filesystem.
            if any(v<0 for v in avail.values()) or any(avail[d]<growth for d,growth in request.items()):
                self.c.commit()
                return {"state":"HOLD_CAPACITY","available_by_device":avail}
            token=uuid.uuid4().hex
            if r:
                self.c.execute("""UPDATE exact_claims SET state='CLAIMED',token=?,worker=?,host_epoch=?,peak_request=?,expires_ns=? WHERE edition_key=?""",
                               (token,worker,self.host_epoch,canonical(request),now+self.lease_ns,key))
                cp=r["checkpoint_sha"];done=r["verified_segments"]
            else:
                cp=sha([key,output_key,segment_total,"genesis"]);done=0
                self.c.execute("""INSERT INTO exact_claims(edition_key,spec,output_key,segment_total,checkpoint_sha,verified_segments,state,token,worker,host_epoch,peak_request,expires_ns)
                                  VALUES(?,?,?,?,?,0,'CLAIMED',?,?,?,?,?)""",
                               (key,canonical(spec),output_key,segment_total,cp,token,worker,self.host_epoch,canonical(request),now+self.lease_ns))
            self.c.commit()
            return {"state":"CLAIMED","edition_key":key,"token":token,"checkpoint_sha":cp,"verified_segments":done,"segment_total":segment_total,"available_by_device":avail}
        except BaseException:
            self.c.rollback()
            raise

    def _lease(self,key,token,now):
        r=self._row(key)
        need(r is not None and r["state"]=="CLAIMED" and r["token"]==token and r["host_epoch"]==self.host_epoch and now<r["expires_ns"],"expired/stale claim fence")
        return r

    def heartbeat(self,key,token,measurement):
        need(self._begin(),"ledger busy")
        try:
            now=self.clock_ns();self._lease(key,token,now)
            avail=self._capacity(measurement,now)
            if any(v<0 for v in avail.values()):
                self.c.commit();return {"state":"HOLD_CAPACITY_PAUSE","available_by_device":avail}
            self.c.execute("UPDATE exact_claims SET expires_ns=? WHERE edition_key=?",(now+self.lease_ns,key));self.c.commit()
            return {"state":"LEASE_EXTENDED","available_by_device":avail}
        except BaseException:
            self.c.rollback();raise

    def commit_segment(self,key,token,index,previous_checkpoint,segment_sha,verification_sha):
        """Commit only contiguous, already verified exact segments; idempotent transport retry."""
        need(type(index) is int and index>0 and all(is_sha(x) for x in (previous_checkpoint,segment_sha,verification_sha)),"invalid segment receipt")
        need(self._begin(),"ledger busy")
        try:
            now=self.clock_ns();r=self._lease(key,token,now)
            old=self.c.execute("SELECT * FROM exact_segments WHERE edition_key=? AND idx=?",(key,index)).fetchone()
            if old:
                need((old["segment_sha"],old["verification_sha"],old["previous_checkpoint"])==(segment_sha,verification_sha,previous_checkpoint),"conflicting segment replay")
                self.c.commit()
                return {"state":"ALREADY_COMMITTED","checkpoint_sha":r["checkpoint_sha"],"verified_segments":r["verified_segments"]}
            need(index==r["verified_segments"]+1 and index<=r["segment_total"] and previous_checkpoint==r["checkpoint_sha"],"segment gap or stale checkpoint")
            cp=sha([key,index,previous_checkpoint,segment_sha,verification_sha])
            self.c.execute("INSERT INTO exact_segments VALUES(?,?,?,?,?,?)",(key,index,segment_sha,verification_sha,previous_checkpoint,cp))
            self.c.execute("UPDATE exact_claims SET verified_segments=?,checkpoint_sha=? WHERE edition_key=?",(index,cp,key))
            self.c.commit()
            return {"state":"CHECKPOINT_COMMITTED","checkpoint_sha":cp,"verified_segments":index}
        except BaseException:
            self.c.rollback();raise

    def _stop_proof(self,r,token,proof):
        now=self.clock_ns()
        need(isinstance(proof,dict) and proof.get("edition_key")==r["edition_key"] and proof.get("token")==token and proof.get("worker")==r["worker"] and proof.get("worker_host_epoch")==r["host_epoch"] and proof.get("observer_host_epoch")==self.host_epoch and proof.get("actual_worker_stopped") is True and is_sha(proof.get("receipt_sha")) and amount(proof.get("observed_ns")) and 0<=now-proof["observed_ns"]<=5_000_000_000,"fresh exact supervisor termination proof required")
        return proof["receipt_sha"]

    def pause_confirmed(self,key,token,*,worker_stopped_proof,expected_checkpoint):
        """Explicit supervisor proof; never infer termination from lease expiry."""
        need(is_sha(expected_checkpoint),"checkpoint receipt required")
        need(self._begin(),"ledger busy")
        try:
            r=self._row(key)
            need(r is not None and r["state"] in ACTIVE and r["token"]==token and r["checkpoint_sha"]==expected_checkpoint,"wrong worker/checkpoint")
            stop=self._stop_proof(r,token,worker_stopped_proof)
            self.c.execute("""UPDATE exact_claims SET state='PAUSED',token=NULL,worker=NULL,host_epoch=NULL,peak_request=NULL,expires_ns=NULL,stop_receipt=? WHERE edition_key=?""",(stop,key))
            self.c.commit()
        except BaseException:
            self.c.rollback();raise

    def output_produced(self,key,token,*,output_sha,full_verification_sha,worker_stopped_proof,expected_checkpoint):
        """Full render output produced, distinct from release READY or publication."""
        need(all(is_sha(x) for x in (output_sha,full_verification_sha,expected_checkpoint)),"output/stop receipts required")
        need(self._begin(),"ledger busy")
        try:
            r=self._lease(key,token,self.clock_ns())
            need(r["verified_segments"]==r["segment_total"] and r["checkpoint_sha"]==expected_checkpoint,"incomplete output checkpoint")
            stop=self._stop_proof(r,token,worker_stopped_proof)
            self.c.execute("""UPDATE exact_claims SET state='OUTPUT_PRODUCED',output_sha=?,full_verification_sha=?,stop_receipt=?,token=NULL,worker=NULL,host_epoch=NULL,peak_request=NULL,expires_ns=NULL WHERE edition_key=?""",(output_sha,full_verification_sha,stop,key))
            self.c.commit()
            return {"state":"OUTPUT_PRODUCED","output_sha":output_sha,"full_verification_sha":full_verification_sha}
        except BaseException:
            self.c.rollback();raise
