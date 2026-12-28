import unittest,tempfile,pathlib,json,subprocess,sys
from PIL import Image
from opensync.core import *
from opensync.official_adapter import *
from opensync.mutations import Journal
from opensync.renderer_qa import probe
from urllib.parse import urlsplit,parse_qs
C="UC"+"x"*22; V="FakeID_0001"; SESSION=UPLOAD+"?upload_id=fake_session"
class Store:
    def __init__(self):self.d={}
    def get(self,n,k):return self.d.get((n,k))
    def put(self,n,k,v):self.d[n,k]=v
    def delete(self,n,k):self.d.pop((n,k),None)
class Credential:
    def access(self,required):return "fixture-bearer"
class Clock:
    def __init__(self):self.t=1000
    def __call__(self):return self.t
class HTTP:
    def __init__(self,meta,total,scenario="normal"):
        self.meta=meta;self.total=total;self.scenario=scenario;self.calls=[];self.confirmed=0;self.remote=None
    def send(self,method,url,headers,body):
        self.calls.append((method,urlsplit(url).path))
        u=urlsplit(url);q=parse_qs(u.query)
        require(headers.get("Authorization")=="Bearer fixture-bearer","fake credential")
        def ok(data,status=200,headers=None):return {"status":status,"body":data,"headers":headers or {}}
        if u.path.endswith("/channels"):return ok({"items":[{"id":C,"contentDetails":{"relatedPlaylists":{"uploads":"UUfake"}}}]})
        if u.path.endswith("/playlistItems"):
            if self.scenario=="page_missing":return ok({"items":[],"pageInfo":{"totalResults":1}})
            if self.scenario=="duplicate":
                return ok({"items":[{"contentDetails":{"videoId":V}}],"pageInfo":{"totalResults":1}})
            return ok({"items":[],"pageInfo":{"totalResults":0}})
        if method=="GET" and u.path.endswith("/videos"):
            if self.scenario=="duplicate":return ok({"items":[{"id":V,"snippet":{"channelId":C,"title":"old"}}]})
            return ok({"items":[self.remote] if self.remote else []})
        if method=="POST" and u.path.endswith("/videos"):return ok({},headers={"Location":SESSION})
        if method=="PUT" and "upload_id" in q:
            cr=headers["Content-Range"]
            if not cr.startswith("bytes */"):
                s,e,t=map(int,re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",cr).groups())
                require(s==self.confirmed and t==self.total and len(body)==e-s+1,"non-contiguous")
                self.confirmed=e+1
            if self.confirmed<self.total:return ok({},308,{"Range":f"bytes=0-{self.confirmed-1}"} if self.confirmed else {})
            return ok({"id":V,"snippet":{"channelId":C,"title":self.meta["title"]},"status":{"privacyStatus":"private"}},201)
        if method=="POST" and u.path.endswith("thumbnails/set"):
            self.remote["snippet"]["thumbnails"]={"default":{"url":"https://fixture.invalid/thumbnail"}}
            return ok({"items":[{"default":{"url":"https://fixture.invalid/thumbnail"}}]})
        if method=="PUT" and u.path=="/youtube/v3/videos":
            self.remote["status"].update(json.loads(body)["status"])
            if self.scenario=="lost_schedule":raise OSError("lost reply")
            return ok(self.remote)
        raise ValueError("unexpected fixture route")
class Test(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.d=pathlib.Path(self.temp.name)
        self.v=self.d/"v.mp4";self.v.write_bytes(b"a"*(CHUNK+11))
        self.cover=self.d/"c.jpg";Image.new("RGB",(1280,720),"blue").save(self.cover)
        self.q=Queue(self.d/"ops.sqlite");self.m={"channel":C,"title":"432 Hz fixture","description":"fixture","tags":["test"],"category":"22","kids":False,"notify":False,"publish_at":1100,"family":"Ascend","mode":"equal-channel","frequency":"432 Hz","duration":8541,"kind":"long"}
        self.k=self.q.draft(self.m,self.v,self.cover);r=self.q.row(self.k)
        source=sha(b"source");recipe=sha(b"recipe");self.edition=digest({"source_sha256":source,"recipe_sha256":recipe,"duration":8541,"family":"Ascend","kind":"long"})
        self.rec={"source_sha256":source,"recipe_sha256":recipe,"edition_sha256":self.edition,"job_key":self.k,"video_sha256":r["video"]["sha256"],"cover_sha256":r["cover"]["sha256"],**dict.fromkeys(("native_audio_verified","source_window_verified","visual_phase_verified","rights_confirmed","cover_visual_review","distinct_inventory_verified","full_decode_pass","source_verified"),True),"ffprobe_streams":{"width":1920,"height":1080}}
        self.q.mark_ready(self.k,self.rec);self.q.approve(self.k,r["identity"])
        self.clock=Clock();self.appr={"approved":True,"job_key":self.k,"identity":r["identity"],"channel":C,"issued_at":1000,"expires_at":1500,"actual_channel_quota_verified":True,"exclusive_channel_owner_verified":True,"operations":["read","upload","cover","schedule"]}
        self.store=Store();self.vault=SessionVault(self.q,self.store);self.journal=Journal(self.q)
        self.budget=Budget(self.q,{"upload":10,"other":1000,"session":100,"analytics":100},self.clock)
        self.prov={"channel":C,"complete_review":True,"observed_at":1000,"entries":{}}
    def tearDown(self):self.q.close();self.temp.cleanup()
    def adapter(self,scenario="normal"):
        http=HTTP(self.m,self.v.stat().st_size,scenario)
        a=LiveAdapter(self.q,self.k,self.appr,Credential(),self.budget,http,self.prov,self.vault,self.clock);return a,http
    def accept(self,scenario="normal"):
        a,h=self.adapter(scenario)
        self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock,max_chunks=2),"ACCEPTED_PRIVATE")
        h.remote={"id":V,"snippet":{"title":self.m["title"],"channelId":C},"status":{"privacyStatus":"private","uploadStatus":"processed","license":"youtube","embeddable":True,"publicStatsViewable":True,"selfDeclaredMadeForKids":False},"processingDetails":{"processingStatus":"succeeded"}}
        self.assertEqual(self.q.observe(self.k,a.video(V),1001),"PROCESSED_PRIVATE");return a,h
    def test_no_network_default(self):
        with self.assertRaises(ValueError):SecureHTTP().send("GET",API_ROOT+"/channels?part=id&mine=true",{},None)
    def test_dry_run_no_config_or_secret(self):
        x=subprocess.check_output([sys.executable,"-m","opensync.live_ops","--db",str(self.d/"ops.sqlite"),"--job",self.k,"upload"],text=True)
        self.assertEqual(json.loads(x)["mode"],"DRY_RUN_NO_NETWORK_OR_SECRETS")
    def test_route_guard(self):
        for method,url in [("GET","https://www.googleapis.com.evil/youtube/v3/videos?id=x"),("GET","https://youtube.googleapis.com@evil.test/youtube/v3/videos?id=x"),
                           ("GET",API_ROOT+"/videos?id="+V+"&key=secret"),("DELETE",API_ROOT+"/videos?id="+V),
                           ("POST",UPLOAD+"?uploadType=resumable&part=snippet,status&uploadType=resumable"),("GET",API_ROOT+"/channels?part=id&mine=false")]:
            with self.assertRaises(ValueError):route(method,url)
    def test_exact_upload(self):
        a,h=self.accept()
        self.assertEqual(sum(m=="POST" and p.endswith("/videos") for m,p in h.calls),1)
        self.assertFalse(self.store.d)
    def test_incomplete_inventory_no_insert(self):
        a,h=self.adapter("page_missing")
        with self.assertRaises(ValueError):tick(self.q,self.k,a,self.vault,self.clock)
        self.assertFalse(any(m=="POST" for m,p in h.calls))
    def test_recipe_duplicate_no_insert(self):
        self.prov["entries"]={V:{"title":"old","artifact_sha256":sha(b"different"),"edition_sha256":self.edition,"actual_identity_verified":True}}
        a,h=self.adapter("duplicate");self.assertEqual(tick(self.q,self.k,a,self.vault,self.clock),"RECONCILE")
        self.assertFalse(any(m=="POST" for m,p in h.calls))
    def test_unapproved_and_direct_write_denied(self):
        a,h=self.adapter()
        with self.assertRaises(ValueError):a.request("POST",UPLOAD+"?uploadType=resumable&part=snippet,status",{},b"{}")
        self.appr["expires_at"]=999
        with self.assertRaises(ValueError):a.verified_channel()
        self.assertFalse(h.calls)
    def test_cover_single_write_and_schedule_lost_reply(self):
        a,h=self.accept("lost_schedule")
        self.clock.t=1002
        self.assertEqual(self.journal.thumbnail(self.k,a,1002),"API_ACK_WAIT_STUDIO")
        with self.assertRaises(ValueError):self.journal.thumbnail(self.k,a,1003)
        proof={"remote_id":V,"cover_sha256":self.q.row(self.k)["cover"]["sha256"],"actual_saved":True,"source":"studio","observed_at":1003}
        self.journal.reconcile_cover(self.k,proof,1003)
        self.clock.t=1004
        check={"remote_id":V,"cover_sha256":proof["cover_sha256"],"observed_at":1003,**dict.fromkeys(("studio_checks_clear","actual_hd","cover_saved","never_public_verified"),True)}
        self.assertEqual(self.journal.schedule(self.k,a,1004,check),"VERIFIED")
        self.assertEqual(sum(m=="PUT" and p=="/youtube/v3/videos" for m,p in h.calls),1)
        self.assertEqual(self.q.row(self.k)["state"],"SCHEDULED")
    def test_probe_rejects_wrong_receipt(self):
        r=self.q.row(self.k)
        with self.assertRaises(ValueError):probe(r,dict(self.rec,source_sha256="invalid"))
    def test_ffprobe_fixture_adapter_control_flow(self):
        calls=[]
        def runner(args,**kwargs):
            calls.append(args[0])
            class P:stdout=json.dumps({"streams":[{"codec_type":"video","codec_name":"h264","width":1920,"height":1080},{"codec_type":"audio","codec_name":"aac","sample_rate":"48000","channels":2}],"format":{"duration":"8541.0"}})
            return P()
        r=probe(self.q.row(self.k),self.rec,run=runner);self.assertTrue(r["full_decode_pass"])
        self.assertEqual(calls,["ffprobe","ffmpeg"])
    def test_oauth_refresh_scope_and_revoke(self):
        class O:
            def __init__(self):self.calls=[]
            def send(self,m,u,h,b):
                self.calls.append(u)
                if u.endswith("/revoke"):return {"status":200,"body":{}}
                return {"status":200,"body":{"access_token":"fixture","token_type":"Bearer","expires_in":3600,"scope":SCOPES["upload"]}}
        http=O();self.store.put("opensync-oauth-refresh",C,"fixture-refresh")
        o=OAuthProvider(http,self.store,C,"fixture-client","fixture-secret",[SCOPES["upload"],SCOPES["analytics"][0]],self.clock)
        self.assertEqual(o.access([SCOPES["upload"]]),"fixture")
        self.assertEqual(o.access([SCOPES["upload"]]),"fixture")
        self.assertEqual(len(http.calls),1)
        with self.assertRaises(ValueError):o.access([SCOPES["analytics"][0]])
        self.assertTrue(o.revoke(C));self.assertIsNone(self.store.get("opensync-oauth-refresh",C))
    def test_quota_counters_are_atomic_and_bounded(self):
        b=Budget(self.q,{"upload":1,"other":1,"session":1,"analytics":1},self.clock)
        b.consume("upload",1);self.assertFalse(b.permits("upload"))
        with self.assertRaises(ValueError):b.consume("upload",1)
    def test_journal_restart_readback_only(self):
        a,h=self.accept();self.clock.t=1002
        proof={"remote_id":V,"cover_sha256":self.q.row(self.k)["cover"]["sha256"],"actual_saved":True,"source":"studio","observed_at":1002}
        self.q.record_cover_saved(self.k,proof,1002)
        check={"remote_id":V,"cover_sha256":proof["cover_sha256"],"observed_at":1002,**dict.fromkeys(("studio_checks_clear","actual_hd","cover_saved","never_public_verified"),True)}
        req=self.q.schedule_request(self.k,1002,check)
        self.journal.start(self.k,"schedule",digest(req),1002,req["json"]["status"])
        h.remote["status"].update(req["json"]["status"])
        self.assertEqual(Journal(self.q).reconcile_schedule(self.k,a,1003),"VERIFIED")
        self.assertFalse(any(m=="PUT" and p=="/youtube/v3/videos" for m,p in h.calls))
    def test_real_ffprobe_synthetic_silent_fixture(self):
        import shutil
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):self.skipTest("FFmpeg unavailable")
        f=self.d/"silent_1s.mp4"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-f","lavfi","-i","color=c=black:s=1920x1080:r=1","-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-t","1","-c:v","libx264","-preset","ultrafast","-threads","1","-c:a","aac",str(f)],check=True,capture_output=True,timeout=15)
        k=self.q.draft(dict(self.m,title="silent test fixture",duration=1),f,self.cover);j=self.q.row(k)
        rr=dict(self.rec,job_key=k,video_sha256=j["video"]["sha256"],edition_sha256=digest({"source_sha256":self.rec["source_sha256"],"recipe_sha256":self.rec["recipe_sha256"],"duration":1,"family":"Ascend","kind":"long"}))
        result=probe(j,rr,timeout=15,decode_timeout=15)
        self.assertTrue(result["full_decode_pass"]);self.assertEqual(result["ffprobe_streams"]["width"],1920)
    def test_mutation_dispatch_fence(self):
        a,h=self.accept();self.clock.t=1002
        req=self.q.thumbnail_request(self.k,1002);data=self.q.read_cover_for_dispatch(self.k,req,1002)
        self.journal.start(self.k,"cover",digest({"request":req,"bytes_sha256":sha(data)}),1002)
        a.request("POST",req["url"],{"Content-Type":req["media_type"],"Content-Length":str(len(data))},data)
        with self.assertRaises(ValueError):a.request("POST",req["url"],{"Content-Type":req["media_type"],"Content-Length":str(len(data))},data)
        self.assertEqual(sum(m=="POST" and "thumbnails" in p for m,p in h.calls),1)
        self.assertEqual(self.journal.existing(self.k,"cover")["phase"],"DISPATCHING")
    def test_technical_probe_cannot_mark_ready_without_inventory(self):
        r=self.q.row(self.k);receipt=dict(self.rec,distinct_inventory_verified=False,rights_confirmed=False)
        def runner(args,**kwargs):
            class P:stdout=json.dumps({"streams":[{"codec_type":"video","codec_name":"h264","width":1920,"height":1080},{"codec_type":"audio","codec_name":"aac","sample_rate":"48000","channels":2}],"format":{"duration":"8541.0"}})
            return P()
        result=probe(r,receipt,run=runner,release_evidence=False)
        self.assertFalse(result["release_evidence_gate"])
        with self.assertRaises(ValueError):self.q.mark_ready(self.k,result)
        with self.assertRaises(ValueError):probe(r,receipt,run=runner)
if __name__=="__main__":unittest.main()
