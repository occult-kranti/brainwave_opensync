"""Default-disabled official Google API transport. No sign-in is performed here."""
from __future__ import annotations
import datetime as dt, http.client, json, pathlib, re, ssl, time
from urllib.parse import urlencode,urlsplit,parse_qs
from zoneinfo import ZoneInfo
from .core import *
HOSTS={"www.googleapis.com","youtube.googleapis.com","youtubeanalytics.googleapis.com","oauth2.googleapis.com"}
CHANNEL=re.compile(r"^UC[A-Za-z0-9_-]{22}$")
API_ROOT="https://youtube.googleapis.com/youtube/v3"
OAUTH_ROOT="https://oauth2.googleapis.com"
UPLOAD="https://www.googleapis.com/upload/youtube/v3/videos"
SAFE_READ={"channels","playlistItems","videos"}
def route(method,url):
    u=urlsplit(url);require(u.scheme=="https" and u.netloc in HOSTS and not u.fragment and not u.username,"unsupported endpoint")
    args=parse_qs(u.query,strict_parsing=True,keep_blank_values=True)
    require(all(len(v)==1 for v in args.values()) and not set(args)&{"access_token","refresh_token","key","client_secret"},"unsafe query")
    if u.netloc in ("www.googleapis.com","youtube.googleapis.com"):
        if method=="GET" and u.path in {"/youtube/v3/"+name for name in SAFE_READ}:
            name=u.path.rsplit("/",1)[1]
            allowed={"channels":{"part","mine","maxResults","pageToken"},"playlistItems":{"part","playlistId","maxResults","pageToken"},"videos":{"part","id"}}[name]
            require(set(args)<=allowed,"unexpected read query")
            if name=="channels":require(args.get("mine")==["true"] and "part" in args,"owner channel only")
            if name=="playlistItems":require("playlistId" in args and "part" in args,"uploads playlist only")
            if name=="videos":require("id" in args and "part" in args and all(VID.fullmatch(x) for x in args["id"][0].split(",")),"exact video IDs only")
            return "other",1
        if method=="POST" and u.path=="/upload/youtube/v3/videos":
            require(args.get("uploadType")==["resumable"] and args.get("part")==["snippet,status"] and set(args)<={"uploadType","part","notifySubscribers"},"invalid insert query")
            return "upload",1
        if method=="PUT" and u.path=="/upload/youtube/v3/videos":
            require(valid_url(url),"invalid resumable session");return "session",1
        if method=="POST" and u.path=="/upload/youtube/v3/thumbnails/set":
            require(set(args)=={"videoId"} and VID.fullmatch(args["videoId"][0]),"thumbnail ID");return "other",50
        if method=="PUT" and u.path=="/youtube/v3/videos":
            require(args=={"part":["status"]},"schedule state only");return "other",50
    if u.netloc=="youtubeanalytics.googleapis.com" and method=="GET" and u.path=="/v2/reports":
        require(args.get("ids")==["channel==MINE"],"owner Analytics only");return "analytics",1
    if u.netloc=="oauth2.googleapis.com" and method=="POST" and u.path in ("/token","/revoke"):
        require(not args,"OAuth secrets only in body");return "oauth",0
    raise ValueError("endpoint denied")

class SecureHTTP:
    """Direct HTTPS; no proxy, no redirect, no implicit retry, bounded response."""
    def __init__(self,enabled=False,timeout=15):
        require(type(timeout) in (int,float) and 0<timeout<=20,"timeout must fit lease")
        self.enabled=enabled;self.timeout=timeout
    def send(self,method,url,headers,body):
        require(self.enabled is True,"live network disabled")
        route(method,url)
        u=urlsplit(url);conn=http.client.HTTPSConnection(u.netloc,context=ssl.create_default_context(),timeout=self.timeout)
        try:
            conn.request(method,u.path+("?" + u.query if u.query else ""),body=body,headers=headers)
            resp=conn.getresponse()
            # 308 is a resumable acknowledgement, NOT a redirect.
            require(resp.status==308 or not 300<=resp.status<400,"redirect denied")
            deadline=time.monotonic()+self.timeout;chunks=[];size=0
            while True:
                remaining=deadline-time.monotonic()
                require(remaining>0,"response deadline")
                if conn.sock:conn.sock.settimeout(remaining)
                block=resp.read1(min(65536,4*1024**2+1-size))
                if not block:break
                chunks.append(block);size+=len(block)
                require(size<=4*1024**2,"response exceeds budget")
            raw=b"".join(chunks)
            result={}
            if raw:
                try:result=json.loads(raw)
                except (ValueError,UnicodeError):require(resp.status==308,"non-JSON response")
            require(isinstance(result,dict),"JSON object required")
            safe_headers={k:v for k,v in resp.getheaders() if k.lower() in ("range","location","retry-after")}
            return {"status":resp.status,"headers":safe_headers,"body":result}
        finally:conn.close()

class KeyringStore:
    """No plaintext/chained/fallback backends. Explicit OS-backed keyring."""
    def __init__(self,enabled=False):
        require(enabled is True,"secret access disabled")
        import keyring
        self.kr=keyring
        b=keyring.get_keyring()
        mod=type(b).__module__
        require(mod.startswith(("keyring.backends.SecretService","keyring.backends.kwallet","keyring.backends.macOS","keyring.backends.Windows")),"no reviewed OS-backed keyring; stop")
        self.backend=b
    def get(self,namespace,key):return self.backend.get_password(namespace,key)
    def put(self,namespace,key,value):self.backend.set_password(namespace,key,value)
    def delete(self,namespace,key):
        if self.get(namespace,key) is not None:self.backend.delete_password(namespace,key)

class SessionVault:
    def __init__(self,q,store):self.q=q;self.store=store
    def key(self,k):
        r=self.q.row(k);return digest([r["meta"]["channel"],k,r["identity"]])
    def get(self,k):
        data=self.store.get("opensync-resumable-session",self.key(k))
        if data is None:return None
        obj=json.loads(data);require(obj.get("binding")==self.key(k) and valid_url(obj.get("uri")),"session binding mismatch")
        return obj["uri"]
    def put(self,k,value):
        require(valid_url(value),"session invalid")
        old=self.get(k);require(old is None or old==value,"session replacement denied")
        self.store.put("opensync-resumable-session",self.key(k),canonical({"binding":self.key(k),"uri":value}))
    def delete(self,k):self.store.delete("opensync-resumable-session",self.key(k))

class OAuthProvider:
    """Use an already owner-provisioned refresh token in OS keyring; no interactive auth."""
    def __init__(self,http,store,channel,client_id,client_secret,scopes,clock=time.time):
        require(CHANNEL.fullmatch(channel) and all(s.startswith("https://www.googleapis.com/auth/") for s in scopes),"OAuth configuration")
        self.http=http;self.store=store;self.channel=channel;self.client_id=client_id;self.client_secret=client_secret
        self.scopes=set(scopes);self.clock=clock;self.token=None;self.expires=0;self.granted=set()
    def access(self,required):
        require(set(required)<=self.scopes,"scope not authorized")
        if self.token and self.clock()<self.expires-60 and set(required)<=self.granted:return self.token
        self.token=None;self.expires=0;self.granted=set()
        refresh=self.store.get("opensync-oauth-refresh",self.channel)
        require(isinstance(refresh,str) and refresh,"owner OAuth refresh token not provisioned")
        data=urlencode({"client_id":self.client_id,"client_secret":self.client_secret,"refresh_token":refresh,"grant_type":"refresh_token"}).encode()
        res=self.http.send("POST",OAUTH_ROOT+"/token",{"Content-Type":"application/x-www-form-urlencoded"},data)
        b=res.get("body",{})
        require(res["status"]==200 and isinstance(b.get("access_token"),str) and b.get("token_type","").lower()=="bearer","OAuth refresh failed")
        offered=set(b.get("scope","").split())
        # Some refresh responses omit scope; configured scopes are owner-provisioned
        # grant ceiling, never request expanded scope. API still enforces token grants.
        require(not offered or set(required)<=offered,"OAuth scope insufficient")
        require(type(b.get("expires_in")) is int and 60<b["expires_in"]<=86400,"OAuth expiry invalid")
        self.token=b["access_token"];self.expires=self.clock()+b["expires_in"];self.granted=offered or self.scopes
        return self.token
    def revoke(self,channel):
        require(channel==self.channel,"wrong account")
        refresh=self.store.get("opensync-oauth-refresh",channel)
        try:
            if refresh:
                res=self.http.send("POST",OAUTH_ROOT+"/revoke",{"Content-Type":"application/x-www-form-urlencoded"},urlencode({"token":refresh}).encode())
                require(res["status"]==200,"revocation not acknowledged")
            return True
        finally:
            self.token=None;self.expires=0;self.granted=set();self.store.delete("opensync-oauth-refresh",channel)

class Budget:
    """Local conservative counters plus owner-confirmed live quota/pacing gate."""
    def __init__(self,q,limits,clock=time.time):
        self.q=q;self.clock=clock;self.max={"upload":100,"other":10000,"session":10000,"analytics":10000}
        require(set(limits)==set(self.max) and all(type(v) is int and 0<=v<=self.max[k] for k,v in limits.items()),"budget limits")
        self.limits=limits
        q.c.execute("CREATE TABLE IF NOT EXISTS quota_local(day TEXT,bucket TEXT,used INTEGER,PRIMARY KEY(day,bucket))")
    def day(self):return dt.datetime.fromtimestamp(self.clock(),ZoneInfo("America/Los_Angeles")).date().isoformat()
    def permits(self,bucket,cost=1):
        row=self.q.c.execute("SELECT used FROM quota_local WHERE day=? AND bucket=?",(self.day(),bucket)).fetchone()
        return (row[0] if row else 0)+cost<=self.limits[bucket]
    def consume(self,bucket,cost):
        if bucket=="oauth":return
        with self.q.atomic():
            require(self.permits(bucket,cost),"local request budget exhausted")
            self.q.c.execute("INSERT INTO quota_local VALUES(?,?,?) ON CONFLICT(day,bucket) DO UPDATE SET used=used+excluded.used",(self.day(),bucket,cost))

class LiveAdapter:
    """Each invocation is exact-account/job/operation approved; no ambient live mode."""
    def __init__(self,q,key,approval,oauth,budget,http,provenance,vault=None,clock=time.time):
        self.q=q;self.key=key;self.approval=approval;self.oauth=oauth;self.budget=budget;self.http=http;self.provenance=provenance;self.vault=vault;self.clock=clock;self.uploads_playlist=None
        self.check()
    def check(self,operation=None):
        r=self.q.row(self.key);a=self.approval
        self.q.check_identity(r)
        if isinstance(self.http,SecureHTTP):
            require(self.q.binding(self.key) and r["approval"]==r["identity"] and r["qa"],"native approval required")
            self.q.check_review(r,r["qa"])
        require(a.get("approved") is True and a.get("job_key")==self.key and a.get("identity")==r["identity"] and a.get("channel")==r["meta"]["channel"] and CHANNEL.fullmatch(a["channel"]),"exact live invocation approval missing")
        require(type(a.get("issued_at")) in (int,float) and 0<=self.clock()-a["issued_at"]<=300 and type(a.get("expires_at")) in (int,float) and self.clock()<a["expires_at"]<=a["issued_at"]+600,"approval expired")
        require(a.get("actual_channel_quota_verified") is True and a.get("exclusive_channel_owner_verified") is True,"quota/ownership proof missing")
        require(not self.q.c.execute("SELECT 1 FROM channel_hold WHERE channel=?",(a["channel"],)).fetchone(),"channel held")
        require(type(a.get("operations")) is list and all(isinstance(op,str) and op in ("read","upload","cover","schedule") for op in a["operations"]),"invalid operations")
        if operation:require(operation in a["operations"],"operation not approved")
        if operation in ("upload","schedule","cover"):
            require(r["approval"]==r["identity"] and r["qa"],"exact approval required")
            self.q.check_review(r,r["qa"])
        if operation=="upload":
            qa=r.get("qa") or {}
            require(HEX.fullmatch(qa.get("edition_sha256","")) and isinstance(qa.get("ffprobe_streams"),dict) and qa.get("full_decode_pass") is True,"current renderer/probe receipt missing")
        return r
    def budget_allows(self,method):
        self.check()
        return self.budget.permits("upload" if method=="POST" else "session")
    def request(self,method,url,headers,body):
        bucket,cost=route(method,url)
        op="read" if method=="GET" else "upload" if bucket in ("upload","session") else "cover" if "thumbnails/set" in url else "schedule"
        r=self.check(op);require(bucket!="oauth","OAuth separate")
        if op=="upload":
            require(r["token"] is not None and r["expires"]>self.clock(),"active queue lease required")
            if method=="POST":
                m=r["meta"];expected={"snippet":{"title":m["title"],"description":m["description"],"tags":m["tags"],"categoryId":m["category"]},"status":{"privacyStatus":"private","selfDeclaredMadeForKids":m["kids"]}}
                require(url==BEGIN+"&notifySubscribers="+str(m["notify"]).lower(),"notification setting mismatch")
                require(r["state"]=="STARTING" and json.loads(body)==expected and headers.get("X-Upload-Content-Length")==str(r["video"]["bytes"]),"insert identity mismatch")
            else:
                require(self.vault is not None and self.vault.get(self.key)==url and r["state"]=="ACTIVE","exact active vault session required")
                cr=headers.get("Content-Range","");total=r["video"]["bytes"]
                if cr!=f"bytes */{total}":
                    match=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",cr);require(match,"invalid chunk")
                    a,b,t=map(int,match.groups())
                    require(a==r["confirmed"] and a<=b<total and t==total and b+1<=r["sent_end"] and len(body)==b-a+1 and body==source_range(r["vp"],r["video"],a,len(body)),"chunk bytes/cursor mismatch")
                else:require(body==b"","probe body must be empty")
        if op in ("cover","schedule"):
            j=self.q.c.execute("SELECT phase FROM mutation_journal WHERE job_key=? AND kind=?",(self.key,op)).fetchone()
            require(j and j["phase"]=="STARTED","write-ahead mutation journal required")
            rec=self.q.c.execute("SELECT request_digest,identity,remote_id FROM mutation_journal WHERE job_key=? AND kind=?",(self.key,op)).fetchone()
            require(rec["identity"]==r["identity"] and rec["remote_id"]==r["remote_id"],"mutation journal identity mismatch")
            if op=="schedule":require(digest({"method":method,"url":url,"json":json.loads(body)})==rec["request_digest"],"approved schedule payload mismatch")
            else:
                req={"method":method,"url":url,"file":r["cp"],"sha256":r["cover"]["sha256"],"media_type":headers.get("Content-Type"),"requires_byte_bound_read_before_dispatch":True}
                require(sha(body)==r["cover"]["sha256"] and digest({"request":req,"bytes_sha256":sha(body)})==rec["request_digest"],"approved cover payload mismatch")
        if "playlistItems" in url:
            require(self.uploads_playlist and parse_qs(urlsplit(url).query).get("playlistId")==[self.uploads_playlist],"unauthorized playlist")
        required=[SCOPES["upload"]] if op in ("upload","cover") else SCOPES["analytics"] if bucket=="analytics" else ["https://www.googleapis.com/auth/youtube.readonly"] if op=="read" else ["https://www.googleapis.com/auth/youtube.force-ssl"]
        token=self.oauth.access(required)
        self.check(op);self.budget.consume(bucket,cost);self.check(op)
        if op=="upload":
            require(self.q.row(self.key)["token"]==r["token"] and self.q.row(self.key)["expires"]>self.clock(),"lease changed before dispatch")
        if op in ("cover","schedule"):
            with self.q.atomic():
                current=self.check(op)
                require(current["state"]=="PROCESSED_PRIVATE" and (op!="schedule" or not current["ever_public"]),"remote state changed")
                cur=self.q.c.execute("UPDATE mutation_journal SET phase='DISPATCHING',updated=? WHERE job_key=? AND kind=? AND phase='STARTED' AND identity=? AND remote_id=?",(self.clock(),self.key,op,current["identity"],current["remote_id"]))
                require(cur.rowcount==1,"mutation already dispatched; readback only")
        require(not any(k.lower()=="authorization" for k in headers),"caller authorization forbidden")
        res=self.http.send(method,url,{**headers,"Authorization":"Bearer "+token},body)
        b=res.get("body",{});errs=b.get("error",{}).get("errors",[]) if isinstance(b.get("error"),dict) else []
        reason=errs[0].get("reason","") if errs and isinstance(errs[0],dict) else ""
        if classify({"status":res["status"],"reason":reason}) in ("QUOTA_HOLD","AUTH_HOLD"):
            with self.q.atomic():
                self.q.c.execute("INSERT OR REPLACE INTO channel_hold VALUES(?,?)",(self.approval["channel"],"platform_quota_or_auth"))
        return {**res,"reason":reason}
    def get(self,name,**params):
        r=self.request("GET",API_ROOT+"/"+name+"?"+urlencode(params),{},None)
        require(r["status"]==200 and isinstance(r["body"].get("items"),list),"owner API read failed")
        return r["body"]
    def verified_channel(self):
        d=self.get("channels",part="id,contentDetails",mine="true",maxResults=50)
        require(not d.get("nextPageToken") and len(d["items"])==1,"explicit single-channel authorization required")
        return d["items"][0]["id"]
    def video(self,rid):
        require(VID.fullmatch(rid),"video ID")
        d=self.get("videos",part="id,snippet,status,processingDetails,contentDetails",id=rid)
        require(len(d["items"])==1 and d["items"][0]["id"]==rid and d["items"][0]["snippet"]["channelId"]==self.approval["channel"],"exact owner video not observed")
        return d["items"][0]
    def owns_video(self,rid,channel):
        return self.video(rid)["snippet"]["channelId"]==channel
    def inventory(self,k):
        """All upload playlist pages and all video IDs must reconcile to local receipts.
        No published source hash is exposed by YouTube; missing provenance holds."""
        r=self.q.row(k); recipe=(r.get("qa") or {}).get("edition_sha256")
        require(HEX.fullmatch(recipe or ""),"renderer edition identity required")
        binding=self.q.binding(k)
        editions={recipe}
        if binding is not None:
            from .intake import editions as equivalent_editions
            editions=equivalent_editions(binding["proof"])
            require(recipe in editions,"inconsistent inventory proof")
        p=self.provenance
        require(p.get("channel")==r["meta"]["channel"] and p.get("complete_review") is True and type(p.get("observed_at")) in (int,float) and 0<=self.clock()-p["observed_at"]<=300,"fresh owner inventory receipt required")
        d=self.get("channels",part="id,contentDetails",mine="true",maxResults=50)
        require(not d.get("nextPageToken") and len(d["items"])==1 and d["items"][0]["id"]==p["channel"],"wrong channel")
        playlist=d["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"];self.uploads_playlist=playlist
        ids=[];idset=set();seen=set();page=None;count=None
        for _ in range(1000):
            args={"part":"contentDetails","playlistId":playlist,"maxResults":50}
            if page:args["pageToken"]=page
            data=self.get("playlistItems",**args)
            total=data.get("pageInfo",{}).get("totalResults")
            require(type(total) is int and total>=0 and (count is None or total==count),"unstable playlist inventory")
            count=total
            for item in data["items"]:
                rid=item["contentDetails"]["videoId"];require(VID.fullmatch(rid) and rid not in idset,"duplicate/invalid inventory ID");ids.append(rid);idset.add(rid)
            page=data.get("nextPageToken")
            if not page:break
            require(page not in seen,"pagination token cycle");seen.add(page)
        else:raise ValueError("inventory page budget exhausted")
        require(len(ids)==count,"incomplete playlist inventory")
        observed={}
        for i in range(0,len(ids),50):
            data=self.get("videos",part="id,snippet,status",id=",".join(ids[i:i+50]))
            for item in data["items"]:
                rid=item["id"];require(rid not in observed and item["snippet"]["channelId"]==p["channel"],"foreign/duplicate video")
                observed[rid]=item
        require(set(observed)==set(ids),"missing private/deleted/hidden item; inventory incomplete")
        entries=p.get("entries",{});require(set(entries)==set(observed),"owner provenance incomplete")
        matches=0
        for rid,e in entries.items():
            require(HEX.fullmatch(e.get("artifact_sha256","")) and HEX.fullmatch(e.get("edition_sha256","")) and e.get("title")==observed[rid]["snippet"]["title"] and e.get("actual_identity_verified") is True,"unverified/stale remote provenance")
            if e["artifact_sha256"]==r["video"]["sha256"] or e["edition_sha256"] in editions:matches+=1
        require(0<=self.clock()-p["observed_at"]<=300,"inventory proof expired during read")
        return {"complete":True,"fresh":True,"no_match":matches==0,"count":len(ids)}
