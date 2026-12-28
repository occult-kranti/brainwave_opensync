"""OpenSync creator ops: local queue and injected official HTTP transport.

Network and keyring integration lives in a separate module. The adapter, vault, and owner
review evidence are deliberately explicit. Never bind this prototype to an
existing publishing database without a separately reviewed integration.
"""
from __future__ import annotations
import argparse, contextlib, datetime as dt, hashlib, json, os, pathlib, re, sqlite3, time, uuid
from urllib.parse import urlsplit,parse_qs
ALIGN=256*1024
CHUNK=4*1024*1024
MAX_SIZE=256*1024**3
MAX_AGE=30*86400
YT="https://www.googleapis.com"
BEGIN=YT+"/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
STATUS=YT+"/youtube/v3/videos"
SCOPES={"upload":"https://www.googleapis.com/auth/youtube.upload",
        "analytics":["https://www.googleapis.com/auth/youtube.readonly","https://www.googleapis.com/auth/yt-analytics.readonly"]}
HEX=re.compile(r"^[a-f0-9]{64}$")
VID=re.compile(r"^[A-Za-z0-9_-]{11}$")
FAMILY=("Dense Sand","Ascend","Astral Vision","Mandelbrot")
def require(v,msg):
    if not v:raise ValueError(msg)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(v):return sha(canonical(v).encode())
from .local_media import fingerprint, source_range
def validate_metadata(m):
    require(set(m)=={"channel","title","description","tags","category","kids","notify","publish_at","family","mode","frequency","duration","kind"},"exact metadata fields required")
    require(isinstance(m["channel"],str) and bool(m["channel"].strip()),"channel")
    require(isinstance(m["title"],str) and 1<=len(m["title"])<=100 and m["title"]==m["title"].strip(),"title")
    require(isinstance(m["description"],str) and len(m["description"].encode())<=5000,"description")
    require(isinstance(m["tags"],list) and all(isinstance(t,str) and t for t in m["tags"]),"tags")
    require(sum(len(t)+2+(" " in t)*2 for t in m["tags"])<=500,"tags too long")
    require(m["family"] in FAMILY and m["mode"] in ("binaural","equal-channel","monaural","mixed") and isinstance(m["frequency"],str) and m["frequency"],"source classification")
    require(type(m["duration"]) is int and 1<=m["duration"]<=43200,"duration")
    require(m["kind"] in ("short","long") and (m["kind"]!="short" or m["duration"] in (70,71,141,142)),"kind")
    require(type(m["kids"]) is bool and type(m["notify"]) is bool and isinstance(m["category"],str) and m["category"].isdigit(),"explicit destination settings")
    require(m["publish_at"] is None or type(m["publish_at"]) is int,"publish_at epoch or private-only")
    return m
def approval_identity(m,v,c):return digest({"metadata":m,"video_sha256":v["sha256"],"cover_sha256":c["sha256"]})
class Queue:
    def __init__(self,path):
        if str(path)!=":memory:":
            p=pathlib.Path(path)
            require(p.parent.is_dir() and p.parent.stat().st_uid==os.getuid() and not (p.parent.stat().st_mode&0o077),"database directory must be owner-private (0700)")
            try:
                fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600);os.close(fd)
            except FileExistsError:
                require(not p.is_symlink() and p.is_file() and p.stat().st_uid==os.getuid() and not(p.stat().st_mode&0o077),"database file must be owner-private (0600)")
        self.c=sqlite3.connect(path,isolation_level=None,timeout=10); self.c.row_factory=sqlite3.Row
        self.c.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON;
        CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, identity TEXT NOT NULL,meta TEXT NOT NULL,
        video TEXT NOT NULL, cover TEXT NOT NULL, vp TEXT NOT NULL, cp TEXT NOT NULL,
        state TEXT NOT NULL, approval TEXT, qa TEXT, token TEXT, expires REAL, reason TEXT,
        confirmed INTEGER NOT NULL DEFAULT 0, sent_end INTEGER NOT NULL DEFAULT 0,
        retry INTEGER NOT NULL DEFAULT 0, retry_at REAL NOT NULL DEFAULT 0,
        remote_id TEXT UNIQUE, observed REAL, ever_public INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS api_data(key TEXT PRIMARY KEY, channel TEXT NOT NULL, video_id TEXT,
        kind TEXT NOT NULL,payload TEXT NOT NULL, fetched REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS native_bindings(
            job_key TEXT PRIMARY KEY REFERENCES jobs(key) ON DELETE CASCADE,
            slot TEXT NOT NULL UNIQUE, proof TEXT NOT NULL, technical TEXT);
        CREATE TABLE IF NOT EXISTS channel_hold(channel TEXT PRIMARY KEY, reason TEXT NOT NULL);
        """)
        try: os.chmod(path,0o600)
        except (TypeError,OSError):pass
    @contextlib.contextmanager
    def atomic(self):
        self.c.execute("BEGIN IMMEDIATE")
        try:yield;self.c.commit()
        except BaseException:self.c.rollback();raise
    def row(self,k):
        x=self.c.execute("SELECT * FROM jobs WHERE key=?",(k,)).fetchone();require(x is not None,"unknown job")
        d=dict(x)
        for n in ("meta","video","cover","qa"):
            if d[n] is not None:d[n]=json.loads(d[n])
        return d
    def binding(self,k):
        row=self.c.execute("SELECT proof,technical FROM native_bindings WHERE job_key=?",(k,)).fetchone()
        if row is None:return None
        return {"proof":json.loads(row["proof"]), "technical":json.loads(row["technical"]) if row["technical"] else None}
    def check_identity(self,r):
        validate_metadata(r["meta"])
        require(r["key"]==digest([r["meta"]["channel"],r["video"]["sha256"]]) and
                r["identity"]==approval_identity(r["meta"],r["video"],r["cover"]),
                "queue identity changed")
    def check_review(self,r,review):
        self.check_identity(r)
        require(review.get("release_evidence_gate",True) is True,"technical evidence only")
        require(review.get("video_sha256")==r["video"]["sha256"] and review.get("cover_sha256")==r["cover"]["sha256"] and all(review.get(n) is True for n in ("full_decode_pass","source_verified","cover_visual_review","rights_confirmed","distinct_inventory_verified")),"exact media QA required")
        binding=self.binding(r["key"])
        if binding:
            from .intake import validate_release
            validate_release(r,binding,review)
    def draft(self,meta,video,cover,*,receipt=None):
        validate_metadata(meta)
        proof=None
        if receipt is None:
            v=fingerprint(video);c=fingerprint(cover)
        else:
            from .intake import prepare
            proof,v,c=prepare(receipt,video,cover,meta)
            slot=digest([meta["channel"],proof["source_sha256"],meta["kind"],meta["family"],meta["duration"]])
        require(v["bytes"]<=MAX_SIZE,"size limit")
        identity=approval_identity(meta,v,c)
        # A byte-identical asset must not be inserted twice to same channel even if metadata changes.
        key=digest([meta["channel"],v["sha256"]])
        with self.atomic():
            old=self.c.execute("SELECT identity FROM jobs WHERE key=?",(key,)).fetchone()
            if old:require(old["identity"]==identity,"existing exact asset; explicit revision workflow required")
            else:self.c.execute("INSERT INTO jobs(key,identity,meta,video,cover,vp,cp,state) VALUES(?,?,?,?,?,?,?,?)",
                    (key,identity,canonical(meta),canonical(v),canonical(c),str(pathlib.Path(video).resolve()),str(pathlib.Path(cover).resolve()),"DRAFT"))
            if proof is not None:
                existing=self.binding(key)
                if existing:
                    require(existing["proof"]==proof,"different QA receipt for existing asset")
                else:
                    require(not old,"unbound legacy job requires manual reconciliation")
                    require(not self.c.execute("SELECT 1 FROM native_bindings WHERE slot=?",(slot,)).fetchone(),
                            "same source, family and duration already staged for channel")
                    self.c.execute("INSERT INTO native_bindings(job_key,slot,proof) VALUES(?,?,?)",
                                   (key,slot,canonical(proof)))
        return key
    def mark_ready(self,k,review):
        with self.atomic():
            r=self.row(k)
            require(r["state"] in ("DRAFT","READY"),"cannot alter active job")
            self.check_review(r,review)
            keep=r["approval"] if r["qa"]==review else None
            self.c.execute("UPDATE jobs SET state='READY',qa=?,approval=? WHERE key=?",(canonical(review),keep,k))
    def approve(self,k,identity):
        with self.atomic():
            r=self.row(k);require(r["state"]=="READY" and identity==r["identity"],"review the exact READY version")
            self.check_review(r,r["qa"])
            self.c.execute("UPDATE jobs SET approval=? WHERE key=?",(identity,k))
    def claim(self,k,now,ttl=180):
        require(0<ttl<=600,"lease ttl")
        with self.atomic():
            r=self.row(k)
            require(not self.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(r["meta"]["channel"],)).fetchone(),"channel held")
            if r["expires"] is not None and now>=r["expires"]:
                # A crashed worker may still be sending. Never automatic takeover.
                self.c.execute("UPDATE jobs SET state='RECONCILE',reason='expired_lease_observe_worker',token=NULL,expires=NULL WHERE key=?",(k,))
                return None
            if r["token"] is not None or r["state"] not in ("READY","ACTIVE","STARTING") or r["retry_at"]>now:return None
            require(r["approval"]==r["identity"] and r["qa"],"approval missing")
            self.check_review(r,r["qa"])
            if self.c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mutation_journal'").fetchone():
                if self.c.execute("SELECT 1 FROM mutation_journal j JOIN jobs p ON p.key=j.job_key WHERE json_extract(p.meta,'$.channel')=? AND j.phase IN ('STARTED','DISPATCHING','READBACK_REQUIRED','API_ACK_WAIT_STUDIO')",(r["meta"]["channel"],)).fetchone():return None
            other=self.c.execute("SELECT 1 FROM jobs WHERE key!=? AND json_extract(meta,'$.channel')=? AND (token IS NOT NULL OR state IN ('STARTING','ACTIVE','RECONCILE','QUOTA_HOLD','AUTH_HOLD'))",(k,r["meta"]["channel"])).fetchone()
            if other:return None
            tok=uuid.uuid4().hex;self.c.execute("UPDATE jobs SET token=?,expires=? WHERE key=?",(tok,now+ttl,k));return tok
    def lease_row(self,k,tok,now):
        r=self.row(k);require(r["token"]==tok and r["expires"]>now,"stale lease");return r
    def save(self,k,tok,now,**fields):
        allowed={"state","reason","confirmed","sent_end","retry","retry_at","remote_id","observed"}
        require(fields and set(fields)<=allowed,"unknown state field")
        with self.atomic():
            self.lease_row(k,tok,now)
            self.c.execute("UPDATE jobs SET "+",".join(n+"=?" for n in fields)+" WHERE key=?",(*fields.values(),k))
    def release(self,k,tok):
        with self.atomic():
            self.c.execute("UPDATE jobs SET token=NULL,expires=NULL WHERE key=? AND token=?",(k,tok))
    def reconcile_resume(self,k,*,worker_stopped,owner_approved,vault,session_receipt,now):
        """No new insert. Require exact same-session evidence and old worker stopped."""
        with self.atomic():
            r=self.row(k)
            sess=vault.get(k)
            require(r["state"] in ("RECONCILE","QUOTA_HOLD","AUTH_HOLD") and worker_stopped is True and owner_approved is True and r["remote_id"] is None and r["approval"]==r["identity"],"reconciliation proof required")
            require(valid_url(sess) and session_receipt.get("session_sha256")==sha(sess.encode())
                    and session_receipt.get("job_key")==k and session_receipt.get("identity")==r["identity"]
                    and session_receipt.get("channel")==r["meta"]["channel"]
                    and session_receipt.get("actual_session_verified") is True
                    and type(session_receipt.get("observed_at")) in (int,float) and 0<=now-session_receipt["observed_at"]<=300,
                    "fresh exact same-session authorization required")
            require(not self.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(r["meta"]["channel"],)).fetchone(),"channel held")
            self.c.execute("UPDATE jobs SET state='ACTIVE',reason=NULL,retry_at=0,retry=0 WHERE key=?",(k,))
    def observe(self,k,result,now):
        with self.atomic():
            r=self.row(k)
            require(not self.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(r["meta"]["channel"],)).fetchone(),"channel held")
            require(r["state"] in ("ACCEPTED_PRIVATE","PROCESSING","PROCESSED_PRIVATE","SCHEDULED","API_PUBLIC_PROCESSED"),"no accepted upload")
            require(r["observed"] is None or now>=r["observed"],"stale platform observation")
            require(result.get("id")==r["remote_id"] and result.get("snippet",{}).get("channelId")==r["meta"]["channel"] and result.get("snippet",{}).get("title")==r["meta"]["title"],"identity mismatch")
            s=result.get("status",{});p=result.get("processingDetails",{});state="PROCESSING"
            if s.get("uploadStatus") in ("failed","rejected","deleted","terminated") or p.get("processingStatus") in ("failed","terminated"):state="RECONCILE"
            elif s.get("uploadStatus")=="processed" and p.get("processingStatus")=="succeeded":
                if s.get("privacyStatus")=="public":state="API_PUBLIC_PROCESSED"
                elif s.get("privacyStatus")=="private":
                    state="PROCESSED_PRIVATE"
                    when=s.get("publishAt")
                    if when:
                        state="RECONCILE"
                        try:
                            stamp=dt.datetime.fromisoformat(when.replace("Z","+00:00")).timestamp()
                            if stamp==r["meta"]["publish_at"]:state="SCHEDULED"
                        except (ValueError,TypeError,AttributeError):pass
            # No elapsed-time inference. Public can move back if platform reports private.
            self.c.execute("UPDATE jobs SET state=?,observed=?,ever_public=MAX(ever_public,?) WHERE key=?",(state,now,int(s.get("privacyStatus")=="public"),k))
            self.c.execute("INSERT OR REPLACE INTO api_data VALUES(?,?,?,?,?,?)",("status:"+k,r["meta"]["channel"],r["remote_id"],"video_status",canonical(result),now))
            return state
    def approve_schedule_revision(self,k,new_epoch,exact_identity,now):
        """Owner explicitly reviews revised timing for a never-public processed private job."""
        with self.atomic():
            r=self.row(k)
            require(r["state"]=="PROCESSED_PRIVATE" and not r["ever_public"] and r["token"] is None and r["reason"]!="accepted_session_cleanup_required","schedule revision unsafe")
            require(type(new_epoch) is int and 60<=new_epoch-now<=600,"owner timing window")
            m=dict(r["meta"],publish_at=new_epoch); identity=approval_identity(m,r["video"],r["cover"])
            require(identity==exact_identity,"explicit revised timing approval required")
            self.c.execute("UPDATE jobs SET meta=?,identity=?,approval=? WHERE key=?",(canonical(m),identity,identity,k))
    def schedule_request(self,k,now,release_check):
        """Build exact owner-approved videos.update request only. No HTTP write."""
        r=self.row(k); m=r["meta"]
        require(r["state"]=="PROCESSED_PRIVATE" and not r["ever_public"] and r["approval"]==r["identity"] and r["observed"] is not None and 0<=now-r["observed"]<=300,"fresh processed private evidence")
        require(m["publish_at"] is not None and 60<=m["publish_at"]-now<=600,"review fresh schedule (1–10min)")
        require(type(release_check.get("observed_at")) in (int,float) and 0<=now-release_check["observed_at"]<=300 and release_check.get("remote_id")==r["remote_id"] and release_check.get("cover_sha256")==r["cover"]["sha256"] and all(release_check.get(x) is True for x in ("studio_checks_clear","actual_hd","cover_saved","never_public_verified")),"release QA missing")
        timestamp=dt.datetime.fromtimestamp(m["publish_at"],dt.timezone.utc).isoformat().replace("+00:00","Z")
        cover=self.read_raw("cover:"+k,now,r["meta"]["channel"])
        require(cover and 0<=now-cover["fetched_epoch"]<=300 and cover["response"].get("remote_id")==r["remote_id"] and cover["response"].get("cover_sha256")==r["cover"]["sha256"] and cover["response"].get("actual_saved") is True,"fresh independent saved-cover observation required")
        stored=self.read_raw("status:"+k,now,r["meta"]["channel"])
        require(stored and stored["fetched_epoch"]==r["observed"],"exact current status snapshot required")
        observed=stored["response"]["status"]
        # Omission of these writable fields resets settings in videos.update.
        require(observed.get("license") in ("youtube","creativeCommon") and type(observed.get("embeddable")) is bool and type(observed.get("publicStatsViewable")) is bool,"missing writable status snapshot")
        require(observed.get("selfDeclaredMadeForKids")==m["kids"] and not observed.get("publishAt"),"audience or schedule changed")
        preserved={f:observed[f] for f in ("license","embeddable","publicStatsViewable","containsSyntheticMedia") if f in observed}
        return {"method":"PUT","url":STATUS+"?part=status","json":{"id":r["remote_id"],"status":{**preserved,"privacyStatus":"private","publishAt":timestamp,"selfDeclaredMadeForKids":m["kids"]}}}
    def remove_video_api_data(self,channel,video_id):
        """Invoke only after exact deletion confirmation from the authorized API."""
        with self.atomic():
            self.c.execute("DELETE FROM api_data WHERE channel=? AND video_id=?",(channel,video_id))
            if self.c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mutation_journal'").fetchone():
                self.c.execute("UPDATE mutation_journal SET remote_id='',payload=NULL,request_digest='',phase='EXPIRED_HOLD' WHERE remote_id=? AND job_key IN (SELECT key FROM jobs WHERE json_extract(meta,'$.channel')=?)",(video_id,channel))
            self.c.execute("UPDATE jobs SET remote_id=NULL,observed=NULL,state='RECONCILE',reason='remote_deleted' WHERE remote_id=? AND json_extract(meta,'$.channel')=?",(video_id,channel))
        self.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    def delete_owner_queue(self,channel,vault):
        """Explicit whole local-account deletion, not remote deletion. Stop workers first."""
        self.forget_channel(channel,vault,"owner_requested")
        with self.atomic():
            self.c.execute("DELETE FROM jobs WHERE json_extract(meta,'$.channel')=?",(channel,))
            self.c.execute("DELETE FROM channel_hold WHERE channel=?",(channel,))
        self.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    def revoke_authorization(self,channel,oauth_adapter,vault):
        """Immediately revoke through injected adapter; purge locally even on revocation error."""
        # Fence local requests before network token revocation.
        with self.atomic():
            self.c.execute("INSERT OR REPLACE INTO channel_hold VALUES(?,?)",(channel,"revoked"))
            self.c.execute("UPDATE jobs SET token=NULL,expires=NULL,state='RECONCILE',reason='authorization_removed' WHERE json_extract(meta,'$.channel')=?",(channel,))
        try:
            require(oauth_adapter.revoke(channel) is True,"token revocation acknowledgement absent")
        finally:
            self.forget_channel(channel,vault,"revoked")
    def record_cover_saved(self,k,proof,now):
        """Exact adapter/Studio observation, independent of public image cache."""
        r=self.row(k)
        require(r["remote_id"] and proof.get("remote_id")==r["remote_id"] and proof.get("cover_sha256")==r["cover"]["sha256"] and proof.get("actual_saved") is True and proof.get("source") in ("studio","official_api") and type(proof.get("observed_at")) in (int,float) and 0<=now-proof["observed_at"]<=300,"saved cover receipt")
        self.save_raw("cover:"+k,r["meta"]["channel"],r["remote_id"],"thumbnail_saved",proof,now)
    def thumbnail_request(self,k,now):
        """Prepare a byte-exact custom-cover request; upload not performed here."""
        r=self.row(k)
        require(r["state"]=="PROCESSED_PRIVATE" and r["approval"]==r["identity"] and r["observed"] is not None and 0<=now-r["observed"]<=300,"fresh processing and approval required")
        require(fingerprint(r["cp"])==r["cover"],"cover changed")
        saved=self.read_raw("cover:"+k,now,r["meta"]["channel"])
        require(saved is None,"exact saved cover already observed; wait propagation, do not resend")
        from PIL import Image
        with Image.open(r["cp"]) as im:
            require(im.format in ("JPEG","PNG"),"JPEG/PNG cover")
            media_type="image/jpeg" if im.format=="JPEG" else "image/png"
        require(r["cover"]["bytes"]<=2*1024**2,"conservative cover budget")
        return {"method":"POST","url":YT+"/upload/youtube/v3/thumbnails/set?videoId="+r["remote_id"],"file":r["cp"],"sha256":r["cover"]["sha256"],"media_type":media_type,
                "requires_byte_bound_read_before_dispatch":True}
    def read_cover_for_dispatch(self,k,request,now):
        """Adapter gets checked bytes, not a mutable path; caller must journal/dispatch immediately."""
        current=self.thumbnail_request(k,now)
        require(current==request,"cover request changed")
        r=self.row(k);data=pathlib.Path(r["cp"]).read_bytes()
        require(sha(data)==r["cover"]["sha256"] and len(data)==r["cover"]["bytes"],"cover changed before dispatch")
        return data
    def save_raw(self,key,channel,video_id,kind,response,now):
        require(kind in ("analytics_raw","video_status","thumbnail_saved"),"only raw platform data")
        require(isinstance(response,dict),"raw API object required")
        if kind=="analytics_raw":
            require(isinstance(response.get("columnHeaders"),list) and isinstance(response.get("rows",[]),list),"native analytics report shape")
        with self.atomic():
            require(not self.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(channel,)).fetchone(),"channel held")
            old=self.c.execute("SELECT channel,video_id,kind,fetched FROM api_data WHERE key=?",(key,)).fetchone()
            require(not old or (old["channel"],old["video_id"],old["kind"])==(channel,video_id,kind) and now>=old["fetched"],"cross-context or stale API cache update")
            self.c.execute("INSERT OR REPLACE INTO api_data VALUES(?,?,?,?,?,?)",(key,channel,video_id,kind,canonical(response),now))
    def expire_api_data(self,now):
        with self.atomic():
            # Drop remote references and hold for reconciliation; never enable reinsertion.
            # A stale analytics report/cover cannot invalidate a newer video status.
            # Only the job's own exact observation age controls its remote reference.
            self.c.execute("DELETE FROM api_data WHERE fetched<=?",(now-MAX_AGE,))
            if self.c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mutation_journal'").fetchone():
                self.c.execute("UPDATE mutation_journal SET remote_id='',payload=NULL,request_digest='',phase='EXPIRED_HOLD' WHERE updated<=? AND phase!='EXPIRED_HOLD'",(now-MAX_AGE,))
            self.c.execute("UPDATE jobs SET remote_id=NULL,observed=NULL,state='RECONCILE',reason='api_data_expired' WHERE observed<=?",(now-MAX_AGE,))
        self.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    def read_raw(self,key,now,channel):
        self.expire_api_data(now)
        r=self.c.execute("SELECT * FROM api_data WHERE key=?",(key,)).fetchone()
        if r is None:return None
        require(r["channel"]==channel,"API cache context mismatch")
        return {"source":"YouTube API raw response","fetched_epoch":r["fetched"],"response":json.loads(r["payload"])}
    def forget_channel(self,channel,vault,reason):
        """Local data deletion only. Caller must revoke OAuth token via Google immediately."""
        require(reason in ("owner_requested","revoked","refresh_failed"),"deletion reason")
        with self.atomic():
            # Fail closed first; in-flight worker must stop at next lease assertion.
            self.c.execute("INSERT OR REPLACE INTO channel_hold VALUES(?,?)",(channel,reason))
            keys=[r[0] for r in self.c.execute("SELECT key FROM jobs WHERE json_extract(meta,'$.channel')=?",(channel,))]
            self.c.execute("DELETE FROM api_data WHERE channel=?",(channel,))
            if self.c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mutation_journal'").fetchone():
                self.c.execute("DELETE FROM mutation_journal WHERE job_key IN (SELECT key FROM jobs WHERE json_extract(meta,'$.channel')=?)",(channel,))
            self.c.execute("UPDATE jobs SET remote_id=NULL,observed=NULL,state='RECONCILE',reason='authorization_removed',approval=NULL,token=NULL,expires=NULL WHERE json_extract(meta,'$.channel')=?",(channel,))
        failed=0
        try:
            for k in keys:
                try:vault.delete(k)
                except Exception:failed+=1
        finally:self.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        require(not failed,"secret cleanup incomplete; retry local purge before reauthorization")
    def close(self):self.c.close()

def valid_url(url):
    try:
        u=urlsplit(url)
        q=parse_qs(u.query,keep_blank_values=True,strict_parsing=True)
        ids=q.get("upload_id",[])
        return u.scheme=="https" and u.netloc in ("www.googleapis.com","youtube.googleapis.com") and u.path=="/upload/youtube/v3/videos" and not u.fragment and len(ids)==1 and bool(re.fullmatch(r"[A-Za-z0-9_.-]+",ids[0])) and not set(q)&{"access_token","refresh_token","key","client_secret"}
    except (ValueError,TypeError):return False
def hdr(r,n):return next((str(v) for k,v in r.get("headers",{}).items() if k.lower()==n.lower()),None)
def ack(r,total):
    h=hdr(r,"Range")
    if h is None:return 0
    m=re.fullmatch(r"bytes=0-(\d+)",h);require(m,"malformed Range")
    n=int(m[1])+1; require(0<n<=total,"Range out of bounds");return n
def retry_delay(r,n,now):
    raw=hdr(r,"Retry-After");specified=0
    if raw:
        try:specified=int(raw)
        except ValueError:
            from email.utils import parsedate_to_datetime
            try:specified=parsedate_to_datetime(raw).timestamp()-now
            except (ValueError,TypeError,OverflowError):pass
    return max(0,specified,min(900,2**n))
def classify(r):
    reason=str(r.get("reason",""))
    code=r.get("status")
    if re.search("quota|dailyLimit|uploadLimit",reason,re.I):return "QUOTA_HOLD"
    if code in (401,403) and reason not in ("rateLimitExceeded","userRateLimitExceeded"):return "AUTH_HOLD"
    if code in (429,500,502,503,504) or code==403 and reason in ("rateLimitExceeded","userRateLimitExceeded"):return "RETRY"
    return "RECONCILE"
class BudgetHold(Exception): pass
def tick(q,k,adapter,vault,clock=time.time,max_chunks=2):
    """Injected adapter only; request(method,url,headers,body), verified_channel(),
    inventory(key) => complete/fresh/no_match, budget_allows(operation).
    Adapter MUST enforce auth/TLS/no redirects/timeouts. Vault MUST be durable private.
    """
    require(type(max_chunks) is int and 1<=max_chunks<=8,"bounded tick")
    tok=q.claim(k,clock())
    if tok is None:return q.row(k)["state"]
    def r():return q.lease_row(k,tok,clock())
    def save(**kw):q.save(k,tok,clock(),**kw)
    def hold(code,state="RECONCILE"):save(state=state,reason=code);return state
    def retry(res):
        n=r()["retry"]+1
        if n>6:return hold("retry_budget")
        save(retry=n,retry_at=clock()+retry_delay(res,n,clock()),reason="transient");return r()["state"]
    def call(method,url,headers,body):
        r()
        if adapter.budget_allows(method) is not True:raise BudgetHold("budget hold")
        r()
        return adapter.request(method,url,headers,body)
    try:
        j=r();m=j["meta"];v=j["video"];total=v["bytes"]
        # Recheck cover and source stat before making any external request.
        try:
            if fingerprint(j["cp"])!=j["cover"]:return hold("cover changed")
            source_range(j["vp"],v,0,min(total,CHUNK))
        except (ValueError,OSError):return hold("source/cover inaccessible or changed")
        if adapter.verified_channel()!=m["channel"]:return hold("channel mismatch","AUTH_HOLD")
        sess=vault.get(k)
        if j["state"]=="READY":
            if sess is not None:return hold("unexplained existing session; reconcile")
            # One whole-file readback before the first insert; subsequent chunks
            # are individually certified, without repeated whole-file hashing.
            try:
                if fingerprint(j["vp"])!=v:return hold("source changed before insert")
            except (ValueError,OSError):return hold("source inaccessible")
            evidence=adapter.inventory(k)
            if not all(evidence.get(x) is True for x in ("complete","fresh","no_match")):return hold("inventory incomplete/duplicate")
            if adapter.budget_allows("POST") is not True:raise BudgetHold("budget hold")
            save(state="STARTING")
            body=canonical({"snippet":{"title":m["title"],"description":m["description"],"tags":m["tags"],"categoryId":m["category"]},"status":{"privacyStatus":"private","selfDeclaredMadeForKids":m["kids"]}}).encode()
            try:res=call("POST",BEGIN+"&notifySubscribers="+str(m["notify"]).lower(),{"Content-Type":"application/json; charset=UTF-8","X-Upload-Content-Length":str(total),"X-Upload-Content-Type":"video/mp4"},body)
            except BudgetHold:return hold("budget changed before initiation; reconcile")
            except Exception:return hold("ambiguous initiation")
            if res.get("status") not in (200,201):
                state=classify(res);return hold("initiation failed",state if state!="RETRY" else "RECONCILE")
            sess=hdr(res,"Location")
            if not valid_url(sess):return hold("invalid or ambiguous session")
            try:vault.put(k,sess)
            except Exception:return hold("session save ambiguous")
            save(state="ACTIVE",retry=0)
        elif j["state"]=="STARTING":
            if not valid_url(sess):return hold("ambiguous initiation")
            save(state="ACTIVE")
        if not valid_url(sess):return hold("missing session")
        def apply(res):
            st=res.get("status")
            if st in (200,201):
                b=res.get("body",{});rid=b.get("id",""); current=r()
                if current["sent_end"]!=total or not isinstance(rid,str) or not VID.fullmatch(rid) or b.get("snippet",{}).get("channelId")!=m["channel"] or b.get("snippet",{}).get("title")!=m["title"] or b.get("status",{}).get("privacyStatus")!="private":return hold("ambiguous final receipt")
                save(state="ACCEPTED_PRIVATE",remote_id=rid,confirmed=total,observed=clock(),reason=None,retry=0,retry_at=0)
                try:vault.delete(k)
                except Exception:save(reason="accepted_session_cleanup_required")
                return "ACCEPTED_PRIVATE"
            if st==308:
                try:n=ack(res,total)
                except ValueError:return hold("invalid acknowledgement")
                current=r()
                if not current["confirmed"]<=n<=current["sent_end"]:return hold("unexpected acknowledgement")
                advanced=n>current["confirmed"]; delay=retry_delay(res,0,clock()) if hdr(res,"Retry-After") else 0
                save(confirmed=n,retry=0 if advanced else current["retry"],retry_at=clock()+delay if delay else 0)
                return None
            state=classify(res)
            if state=="RETRY":return retry(res)
            return hold("remote hold",state)
        try:res=call("PUT",sess,{"Content-Length":"0","Content-Range":f"bytes */{total}"},b"")
        except (OSError,TimeoutError):return retry({})
        end=apply(res)
        if end:return end
        if r()["retry_at"]>clock():return "ACTIVE"
        for _ in range(max_chunks):
            j=r();start=j["confirmed"]
            if start==total:return retry({})
            n=min(CHUNK,total-start)
            try:payload=source_range(j["vp"],v,start,n)
            except (ValueError,OSError):return hold("source block changed/inaccessible")
            save(sent_end=max(j["sent_end"],start+n))
            try:res=call("PUT",sess,{"Content-Length":str(n),"Content-Type":"video/mp4","Content-Range":f"bytes {start}-{start+n-1}/{total}"},payload)
            except (OSError,TimeoutError):return retry({})
            end=apply(res)
            if end:return end
            if r()["confirmed"]==start:return retry(res)
            if r()["retry_at"]>clock():return "ACTIVE"
        return "ACTIVE"
    except BudgetHold:
        save(reason="budget paused");return r()["state"]
    finally:q.release(k,tok)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True)
    sub=p.add_subparsers(dest="action",required=True)
    d=sub.add_parser("draft");d.add_argument("metadata");d.add_argument("video");d.add_argument("cover")
    for name in ("show","ready","approve"):
        a=sub.add_parser(name);a.add_argument("key")
        if name!="show":a.add_argument("value")
    a=sub.add_parser("list")
    args=p.parse_args();q=Queue(args.db)
    try:
        if args.action=="draft":print(q.draft(json.loads(pathlib.Path(args.metadata).read_text()),args.video,args.cover))
        elif args.action=="ready":q.mark_ready(args.key,json.loads(pathlib.Path(args.value).read_text()))
        elif args.action=="approve":q.approve(args.key,args.value)
        elif args.action=="show":
            r=q.row(args.key); print(json.dumps({n:r[n] for n in ("key","identity","meta","state","reason","confirmed","remote_id")},indent=2))
        elif args.action=="list":
            print(json.dumps([dict(r) for r in q.c.execute("SELECT key,state,reason,confirmed FROM jobs")],indent=2))
    finally:q.close()
if __name__=="__main__":main()
