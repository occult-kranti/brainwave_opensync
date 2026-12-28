import concurrent.futures,http.client,json,subprocess,sys,tempfile,threading,time,unittest
from urllib.parse import parse_qs,urlsplit
from oauth_setup import *
from test_official_adapter import Store,C
CLIENT="fixture.apps.googleusercontent.com"
class FakeHTTP:
    def __init__(self,scenario="normal"):self.scenario=scenario;self.calls=[]
    def send(self,method,url,headers,body):
        self.calls.append((method,url))
        if url.endswith("/token"):
            if self.scenario=="exchange_denied":return {"status":400,"body":{"error":"invalid_grant"}}
            q=parse_qs(body.decode());require(q["grant_type"]==["authorization_code"] and len(q["code_verifier"][0])>=43,"PKCE missing")
            scopes=READ+" "+SCOPES["upload"]+(" https://www.googleapis.com/auth/youtube.force-ssl" if self.scenario=="extra_scope" else "")
            return {"status":200,"body":{"access_token":"fake-access","refresh_token":"fake-refresh","expires_in":3600,"token_type":"Bearer","scope":scopes}}
        if "/channels?" in url:
            return {"status":200,"body":{"items":[{"id":"UC"+"z"*22 if self.scenario=="wrong_channel" else C}]}}
        if url.endswith("/revoke"):return {"status":200,"body":{}}
        raise ValueError("fixture endpoint")
class Tests(unittest.TestCase):
    def test_dry_run_no_keyring_network(self):
        result=subprocess.check_output([sys.executable,str(pathlib.Path(__file__).with_name("oauth_setup.py"))],text=True)
        self.assertEqual(json.loads(result)["mode"],"EXPLAIN_ONLY_NO_NETWORK_NO_KEYRING")
    def test_pkce_rfc_vector_and_state(self):
        self.assertEqual(pkce("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"),"E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")
        f=make_flow(CLIENT,9876,now=10);q=parse_qs(urlsplit(f["authorization_url"]).query)
        self.assertEqual(q["code_challenge_method"],["S256"])
        self.assertEqual(q["state"],[f["state"]]);self.assertNotIn("verifier",f["authorization_url"])
        self.assertGreaterEqual(len(f["verifier"]),43)
    def test_callback_state_host_duplicate_expiry(self):
        f=make_flow(CLIENT,9876,now=10);url="/oauth2callback?code=fixture&state="+f["state"]
        self.assertEqual(parse_callback(url,"127.0.0.1:9876",f,20),"fixture")
        for p,h,t,used in ((url,"evil.invalid",20,False),(url+"&code=second","127.0.0.1:9876",20,False),(url,"127.0.0.1:9876",400,False),(url,"127.0.0.1:9876",20,True),("/oauth2callback?code=fixture&state=bad","127.0.0.1:9876",20,False)):
            with self.assertRaises(ValueError):parse_callback(p,h,f,t,used)
    def test_local_loopback_accepts_only_valid_callback(self):
        s=Loopback();f=make_flow(CLIENT,s.port)
        def get(path):
            conn=http.client.HTTPConnection("127.0.0.1",s.port,timeout=3)
            try:conn.request("GET",path);response=conn.getresponse();response.read();return response.status
            finally:conn.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(s.wait,f)
            self.assertEqual(get("/oauth2callback?code=fixture&state=invalid"),400)
            self.assertEqual(get("/oauth2callback?code=fixture&state="+f["state"]),200)
            self.assertEqual(future.result(timeout=4),"fixture")
    def test_success_channel_verified_secrets_only_keyring(self):
        f=make_flow(CLIENT,9876,now=10);s=Store();h=FakeHTTP()
        result=provision(h,s,CLIENT,"fake-client-secret",f,"fake-code",C,now=20)
        self.assertTrue(result["channel_verified"]);self.assertNotIn("fake-refresh",json.dumps(result))
        self.assertEqual(s.get("opensync-oauth-refresh",C),"fake-refresh")
    def test_exchange_rejection_expiry_wrong_channel_extra_scope(self):
        for scenario in ("exchange_denied","wrong_channel","extra_scope"):
            f=make_flow(CLIENT,9876,now=10);s=Store();h=FakeHTTP(scenario)
            with self.assertRaises(ValueError):provision(h,s,CLIENT,"fake-client-secret",f,"fake-code",C,now=20)
            self.assertFalse(s.d)
            if scenario!="exchange_denied":self.assertTrue(any(u.endswith("/revoke") for _,u in h.calls))
        h=FakeHTTP();s=Store()
        with self.assertRaises(ValueError):provision(h,s,CLIENT,"secret",make_flow(CLIENT,9876,now=10),"fake-code",C,now=400)
        self.assertFalse(h.calls)
    def test_keyring_partial_write_reconciles_and_revokes(self):
        class FailStore(Store):
            def put(self,n,k,v):
                super().put(n,k,v)
                if n.endswith("client-secret"):raise OSError("keyring partial")
        s=FailStore();h=FakeHTTP();f=make_flow(CLIENT,9876,now=10)
        with self.assertRaises(OSError):provision(h,s,CLIENT,"secret",f,"fake-code",C,now=20)
        self.assertFalse(s.d);self.assertTrue(any(u.endswith("/revoke") for _,u in h.calls))
    def test_existing_credentials_not_overwritten(self):
        f=make_flow(CLIENT,9876,now=10);s=Store();s.put("opensync-oauth-refresh",C,"existing");h=FakeHTTP()
        with self.assertRaises(ValueError):provision(h,s,CLIENT,"secret",f,"fake-code",C,now=20)
        self.assertEqual(s.get("opensync-oauth-refresh",C),"existing");self.assertFalse(h.calls)
if __name__=="__main__":unittest.main()
