"""Durable write-ahead metadata mutations. Never retries an uncertain write."""
from creator_ops import canonical,digest,sha,require
class Journal:
    def __init__(self,q):
        self.q=q
        q.c.execute("""CREATE TABLE IF NOT EXISTS mutation_journal(job_key TEXT,kind TEXT,identity TEXT NOT NULL,
        request_digest TEXT NOT NULL,phase TEXT NOT NULL,remote_id TEXT NOT NULL,updated REAL,payload TEXT,
        PRIMARY KEY(job_key,kind))""")
    def existing(self,k,kind):
        r=self.q.c.execute("SELECT * FROM mutation_journal WHERE job_key=? AND kind=?",(k,kind)).fetchone()
        return dict(r) if r else None
    def start(self,k,kind,request_digest,now,payload=None):
        with self.q.atomic():
            r=self.q.row(k)
            require(r["approval"]==r["identity"] and r["remote_id"] and r["state"]=="PROCESSED_PRIVATE" and (kind!="schedule" or not r["ever_public"]) and not self.existing(k,kind),"mutation already attempted; reconcile only")
            require(r["token"] is None and not self.q.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(r["meta"]["channel"],)).fetchone(),"active worker or channel hold")
            require(not self.q.c.execute("SELECT 1 FROM mutation_journal j JOIN jobs p ON p.key=j.job_key WHERE p.key!=? AND json_extract(p.meta,'$.channel')=? AND j.phase IN ('STARTED','DISPATCHING','READBACK_REQUIRED','API_ACK_WAIT_STUDIO')",(k,r["meta"]["channel"])).fetchone(),"other mutation unresolved")
            require(not self.q.c.execute("SELECT 1 FROM jobs WHERE key!=? AND json_extract(meta,'$.channel')=? AND (token IS NOT NULL OR state IN ('ACTIVE','STARTING','RECONCILE','QUOTA_HOLD','AUTH_HOLD'))",(k,r["meta"]["channel"])).fetchone(),"other unresolved transfer")
            self.q.c.execute("INSERT INTO mutation_journal VALUES(?,?,?,?,?,?,?,?)",(k,kind,r["identity"],request_digest,"STARTED",r["remote_id"],now,canonical(payload) if payload is not None else None))
    def phase(self,k,kind,phase,now):
        with self.q.atomic():
            r=self.existing(k,kind);require(r,"journal missing")
            self.q.c.execute("UPDATE mutation_journal SET phase=?,updated=? WHERE job_key=? AND kind=?",(phase,now,k,kind))
    def thumbnail(self,k,adapter,now):
        req=self.q.thumbnail_request(k,now);data=self.q.read_cover_for_dispatch(k,req,now)
        self.start(k,"cover",digest({"request":req,"bytes_sha256":sha(data)}),now)
        try:
            res=adapter.request("POST",req["url"],{"Content-Type":req["media_type"],"Content-Length":str(len(data))},data)
            if res["status"]!=200 or not res["body"].get("items"):
                self.phase(k,"cover","READBACK_REQUIRED",now);return "READBACK_REQUIRED"
            # Exact ID post-write readback must show a thumbnail descriptor.
            # API returns transformed image URLs, not the submitted exact bytes.
            actual=adapter.video(self.q.row(k)["remote_id"])
            if not actual.get("snippet",{}).get("thumbnails"):
                self.phase(k,"cover","READBACK_REQUIRED",now);return "READBACK_REQUIRED"
            self.phase(k,"cover","API_ACK_WAIT_STUDIO",now)
            return "API_ACK_WAIT_STUDIO"
        except Exception:
            self.phase(k,"cover","READBACK_REQUIRED",now);return "READBACK_REQUIRED"
    def reconcile_cover(self,k,proof,now):
        prior=self.existing(k,"cover");require(prior and prior["phase"] in ("API_ACK_WAIT_STUDIO","READBACK_REQUIRED","STARTED","DISPATCHING"),"no candidate mutation")
        require(proof.get("source")=="studio","independent actual Studio cover confirmation required")
        self.q.record_cover_saved(k,proof,now);self.phase(k,"cover","VERIFIED",now);return "VERIFIED"
    def schedule(self,k,adapter,now,release_check):
        req=self.q.schedule_request(k,now,release_check)
        self.start(k,"schedule",digest(req),now,req["json"]["status"])
        try:res=adapter.request("PUT",req["url"],{"Content-Type":"application/json; charset=UTF-8"},canonical(req["json"]).encode())
        except Exception:pass
        self.phase(k,"schedule","READBACK_REQUIRED",now)
        return self.reconcile_schedule(k,adapter,now,req["json"]["status"])
    def reconcile_schedule(self,k,adapter,now,expected=None):
        prior=self.existing(k,"schedule");require(prior and prior["phase"] in ("STARTED","DISPATCHING","READBACK_REQUIRED"),"no schedule candidate")
        import json
        if expected is None:
            require(prior["payload"],"no durable expected schedule")
            expected=json.loads(prior["payload"])
        r=self.q.row(k);require(prior["identity"]==r["identity"] and prior["remote_id"]==r["remote_id"],"journal identity mismatch")
        req={"method":"PUT","url":"https://www.googleapis.com/youtube/v3/videos?part=status","json":{"id":r["remote_id"],"status":expected}}
        require(digest(req)==prior["request_digest"],"expected schedule differs from approved request")
        try:actual=adapter.video(r["remote_id"])
        except Exception:return "READBACK_REQUIRED"
        s=actual.get("status",{})
        import datetime as dt
        for n,v in expected.items():
            if n=="publishAt":
                try:
                    if dt.datetime.fromisoformat(s.get(n,"").replace("Z","+00:00"))!=dt.datetime.fromisoformat(v.replace("Z","+00:00")):return "READBACK_REQUIRED"
                except (ValueError,AttributeError):return "READBACK_REQUIRED"
            elif s.get(n)!=v:return "READBACK_REQUIRED"
        if self.q.observe(k,actual,now)!="SCHEDULED":return "READBACK_REQUIRED"
        self.phase(k,"schedule","VERIFIED",now);return "VERIFIED"
