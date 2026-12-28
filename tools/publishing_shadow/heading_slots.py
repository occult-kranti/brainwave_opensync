"""Offline long-cover reservation ledger, sharing the scheduler transaction."""
import json, time
from scheduler import check, hexsha, receipt

FAMILIES=("Dense Sand","Ascend","Astral Vision","Mandelbrot")

class HeadingSlots:
    def __init__(self,scheduler):
        self.q=scheduler
        self.q.c.executescript("""
          CREATE TABLE IF NOT EXISTS headings(
            key TEXT PRIMARY KEY REFERENCES jobs(key), family TEXT NOT NULL,
            slot INTEGER NOT NULL CHECK(slot>0), preset TEXT NOT NULL,
            frequency TEXT NOT NULL, UNIQUE(family,slot));
          CREATE TABLE IF NOT EXISTS heading_excluded(
            key TEXT PRIMARY KEY REFERENCES jobs(key), reason TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS cover_saves(
            key TEXT NOT NULL REFERENCES jobs(key), remote_id TEXT NOT NULL,
            cover_sha TEXT NOT NULL, observed REAL NOT NULL,
            PRIMARY KEY(key,remote_id));
        """)
    def reserve_plan(self,entries):
        """Authoritative plan order, not a renderer call. Explicit contiguous slots.
        Replays must supply exactly the same immutable metadata. Entire batch atomic."""
        with self.q.atomic():
            for e in entries:
                k=e["key"]; r=self.q.row(k); kind=r["kind"]
                reason=e.get("excluded")
                prior=self.q.c.execute("SELECT * FROM headings WHERE key=?",(k,)).fetchone()
                exclusion=self.q.c.execute("SELECT reason FROM heading_excluded WHERE key=?",(k,)).fetchone()
                if reason:
                    check(reason in ("short","preview","historical_retouch"),"unknown excluded edition")
                    check(not prior and (not exclusion or exclusion["reason"]==reason),"edition classification cannot change")
                    check((kind=="short") if reason=="short" else True,"short exclusion mismatch")
                    check(e.get("slot") is None,"excluded edition cannot receive a slot")
                    self.q.c.execute("INSERT OR IGNORE INTO heading_excluded VALUES(?,?)",(k,reason))
                    continue
                check(kind=="long" and not exclusion,"only new long editions may reserve")
                f=e["family"]; n=e["slot"]; p=e["preset"]; hz=e["frequency"]
                check(f in FAMILIES and type(n) is int and n>0 and isinstance(p,str) and p.strip()
                      and isinstance(hz,str) and hz.strip() and "\n" not in hz,"invalid cover metadata")
                if prior:
                    check(tuple(prior)==(k,f,n,p,hz),"reservation mismatch on replay")
                    continue
                next_n=self.q.c.execute("SELECT COALESCE(MAX(slot),0)+1 FROM headings WHERE family=?",(f,)).fetchone()[0]
                check(n==next_n,"plan slot is missing, reordered or already reserved")
                self.q.c.execute("INSERT INTO headings VALUES(?,?,?,?,?)",(k,f,n,p,hz))
    def cover_fields(self,key,ad_receipt=None,now=None):
        row=self.q.c.execute("SELECT * FROM headings WHERE key=?",(key,)).fetchone()
        check(row is not None,"no planned long cover")
        q=self.q.row(key); secs=q["target"]
        h,r=divmod(secs,3600); m,s=divmod(r,60)
        duration=f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
        # This is the target displayed length, not actual encoded length.
        ads=False
        if ad_receipt is not None:
            now=time.time() if now is None else now
            receipt(ad_receipt)
            at=ad_receipt.get("observed_at")
            ads=(ad_receipt.get("job_key")==key and ad_receipt.get("creator_ads_added") is False
                 and ad_receipt.get("actual_creator_settings_verified") is True
                 and ad_receipt.get("observed_platform") in ("studio","official_api")
                 and type(at) in (float,int) and 0<=now-at<=300)
        return {"family":row["family"],"planned_slot":row["slot"],
                "heading":"Chakra Tuning Meditation" if row["slot"]<=10 else row["preset"],
                "header":f'{row["frequency"]} · {duration}',"duration":duration,
                "ad_badge":"NO ADS ADDED" if ads else None}
    def counts(self):
        # Scheduler PUBLIC is accepted only on fresh exact-ID observation, not elapsed time.
        return {f:dict(self.q.c.execute("""SELECT COUNT(*) AS planned_slots,
                 COALESCE(SUM(CASE WHEN j.state='PUBLIC' THEN 1 ELSE 0 END),0) AS confirmed_public
                 FROM headings h JOIN jobs j USING(key) WHERE family=?""",(f,)).fetchone()) for f in FAMILIES}
    def record_saved_cover(self,key,p,now):
        receipt(p)
        check(p.get("job_key")==key and p.get("actual_cover_saved") is True
              and p.get("observed_platform") in ("studio","official_api")
              and p.get("remote_id") and hexsha(p.get("cover_sha256"))
              and type(p.get("observed_at")) in (int,float) and 0<=now-p["observed_at"]<=300,
              "no fresh saved-cover proof")
        with self.q.atomic():
            check(self.q.row(key)["remote_id"]==p["remote_id"],"cover remote ID mismatch")
            old=self.q.c.execute("SELECT * FROM cover_saves WHERE key=? AND remote_id=?",(key,p["remote_id"])).fetchone()
            check(not old or p["observed_at"]>=old["observed"],"stale cover save")
            self.q.c.execute("INSERT OR REPLACE INTO cover_saves VALUES(?,?,?,?)",(key,p["remote_id"],p["cover_sha256"],p["observed_at"]))
    def cover_action(self,key,desired_sha,observed_public_sha=None):
        check(hexsha(desired_sha),"bad cover hash")
        rid=self.q.row(key)["remote_id"]
        check(rid,"unknown remote ID")
        row=self.q.c.execute("SELECT * FROM cover_saves WHERE key=? AND remote_id=?",(key,rid)).fetchone()
        if row and row["cover_sha"]==desired_sha:
            return "SAVED_PUBLIC_CONFIRMED" if observed_public_sha==desired_sha else "SAVED_WAIT_PROPAGATION_DO_NOT_RESEND"
        return "VERIFY_SAVED_STATE_BEFORE_ANY_WRITE"
