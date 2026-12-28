"""Owner-operated Google installed-app PKCE/loopback setup. Dry explain by default."""
from __future__ import annotations
import argparse,base64,hashlib,hmac,http.server,json,pathlib,secrets,time
from urllib.parse import urlencode,urlsplit,parse_qs
from creator_ops import require,SCOPES
from official_adapter import SecureHTTP,KeyringStore,CHANNEL,API_ROOT,OAUTH_ROOT

READ="https://www.googleapis.com/auth/youtube.readonly"
AUTH="https://accounts.google.com/o/oauth2/v2/auth"
def b64(data):return base64.urlsafe_b64encode(data).decode().rstrip("=")
def pkce(verifier):return b64(hashlib.sha256(verifier.encode("ascii")).digest())
def make_flow(client_id,port,now=None,lifetime=300):
    require(isinstance(client_id,str) and client_id.endswith(".apps.googleusercontent.com"),"installed-app client ID required")
    require(type(port) is int and 1024<=port<=65535 and 60<=lifetime<=600,"loopback settings")
    now=time.monotonic() if now is None else now
    verifier=b64(secrets.token_bytes(48));state=b64(secrets.token_bytes(32))
    redirect=f"http://127.0.0.1:{port}/oauth2callback"
    scopes=[READ,SCOPES["upload"]]
    query={"client_id":client_id,"redirect_uri":redirect,"response_type":"code","scope":" ".join(scopes),"access_type":"offline","prompt":"consent","state":state,"code_challenge":pkce(verifier),"code_challenge_method":"S256"}
    return {"verifier":verifier,"state":state,"redirect":redirect,"scopes":scopes,"expires":now+lifetime,"authorization_url":AUTH+"?"+urlencode(query)}
def parse_callback(path,host,flow,now,already_used=False):
    require(not already_used and now<=flow["expires"],"OAuth callback expired or used")
    require(host==urlsplit(flow["redirect"]).netloc,"loopback Host mismatch")
    u=urlsplit(path);require(not u.scheme and not u.netloc and u.path=="/oauth2callback" and not u.fragment,"callback route")
    q=parse_qs(u.query,keep_blank_values=True,strict_parsing=True)
    require(all(len(v)==1 for v in q.values()) and isinstance(flow["state"],str) and len(q.get("state",[]))==1 and hmac.compare_digest(q["state"][0],flow["state"]),"OAuth state mismatch")
    require("error" not in q,"owner denied consent")
    code=q.get("code",[""])[0]
    require(isinstance(code,str) and 1<=len(code)<=4096 and not any(c in code for c in "\r\n\x00"),"authorization code missing")
    return code
class Loopback:
    """Listen only on 127.0.0.1; callback query is never logged."""
    def __init__(self):
        self.flow=None;self.code=None;self.denied=False
        owner=self
        class Handler(http.server.BaseHTTPRequestHandler):
            def setup(self):
                self.request.settimeout(2)
                super().setup()
            def log_message(self,*args):pass
            def do_GET(self):
                status=400;message=b"Authorization not accepted. Return to the setup terminal."
                try:
                    require(owner.flow is not None,"flow not started")
                    owner.code=parse_callback(self.path,self.headers.get("Host"),owner.flow,time.monotonic(),owner.code is not None)
                    status=200;message=b"Authorization received. You may close this tab."
                except ValueError as e:
                    if str(e)=="owner denied consent":owner.denied=True
                self.send_response(status);self.send_header("Content-Type","text/plain; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(message)));self.end_headers();self.wfile.write(message)
        self.server=http.server.HTTPServer(("127.0.0.1",0),Handler);self.server.timeout=1
        self.port=self.server.server_address[1]
    def wait(self,flow):
        self.flow=flow
        try:
            while time.monotonic()<=flow["expires"] and self.code is None and not self.denied:self.server.handle_request()
            require(not self.denied and self.code is not None,"authorization not completed")
            return self.code
        finally:self.server.server_close()
    def close(self):self.server.server_close()

def exchange(http,client_id,client_secret,flow,code,now=None):
    now=time.monotonic() if now is None else now
    require(now<=flow["expires"],"authorization expired")
    body=urlencode({"client_id":client_id,"client_secret":client_secret,"code":code,"code_verifier":flow["verifier"],"redirect_uri":flow["redirect"],"grant_type":"authorization_code"}).encode()
    res=http.send("POST",OAUTH_ROOT+"/token",{"Content-Type":"application/x-www-form-urlencoded"},body)
    d=res.get("body",{})
    require(res.get("status")==200,"token exchange failed; no credentials stored")
    try:
        require(isinstance(d.get("access_token"),str) and d["access_token"] and isinstance(d.get("refresh_token"),str) and d["refresh_token"] and d.get("token_type","").lower()=="bearer","token exchange failed; no credentials stored")
        require(type(d.get("expires_in")) is int and 60<d["expires_in"]<=86400,"invalid token expiry")
        granted=set(d.get("scope","").split());require(granted==set(flow["scopes"]),"exact requested read/upload grant required")
    except Exception:
        # A returned refresh token with malformed/excess grant must be revoked.
        try:
            bad_token=d.get("refresh_token") or d.get("access_token")
            require(isinstance(bad_token,str) and bad_token,"no returned token to revoke")
            cleanup=http.send("POST",OAUTH_ROOT+"/revoke",{"Content-Type":"application/x-www-form-urlencoded"},urlencode({"token":bad_token}).encode())
            require(cleanup.get("status")==200,"revocation failed")
        except Exception:raise ValueError("grant rejected; owner must revoke in Google permissions")
        raise
    return d

def provision(http,store,client_id,client_secret,flow,code,expected_channel,now=None):
    require(CHANNEL.fullmatch(expected_channel),"exact owner channel ID required")
    require(store.get("opensync-oauth-refresh",expected_channel) is None and store.get("opensync-oauth-client-secret",expected_channel) is None,"existing credentials; do not overwrite")
    token=None;stored=[]
    try:
        token=exchange(http,client_id,client_secret,flow,code,now)
        res=http.send("GET",API_ROOT+"/channels?part=id&mine=true&maxResults=50",{"Authorization":"Bearer "+token["access_token"]},None)
        data=res.get("body",{});items=data.get("items",[])
        require(res.get("status")==200 and not data.get("nextPageToken") and len(items)==1 and items[0].get("id")==expected_channel,"wrong authorized channel")
        for n,v in (("opensync-oauth-refresh",token["refresh_token"]),("opensync-oauth-client-secret",client_secret)):
            # Track attempted write before dispatch; a keyring can save then raise.
            stored.append(n);store.put(n,expected_channel,v)
            require(store.get(n,expected_channel)==v,"keyring write verification failed")
        return {"status":"OWNER_AUTHORIZED_READ_UPLOAD","channel_verified":True,"scopes":flow["scopes"],"credential_storage":"OS_KEYRING"}
    except Exception:
        cleanup_failed=False
        for n in stored:
            try:store.delete(n,expected_channel)
            except Exception:cleanup_failed=True
        if token and token.get("refresh_token"):
            try:
                r=http.send("POST",OAUTH_ROOT+"/revoke",{"Content-Type":"application/x-www-form-urlencoded"},urlencode({"token":token["refresh_token"]}).encode())
                if r.get("status")!=200:cleanup_failed=True
            except Exception:cleanup_failed=True
        require(not cleanup_failed,"provisioning failed; owner must revoke at Google permissions and clear keyring")
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-consent",action="store_true");parser.add_argument("--client-json");parser.add_argument("--channel")
    a=parser.parse_args()
    if not a.live_consent:
        print(json.dumps({"mode":"EXPLAIN_ONLY_NO_NETWORK_NO_KEYRING","requires":"existing owner Google Cloud Desktop OAuth client with YouTube Data API enabled; OS keyring; exact channel ID; user opens consent URL personally","scopes":[READ,SCOPES["upload"]]}));return
    require(a.client_json and a.channel and CHANNEL.fullmatch(a.channel),"owner client config and exact channel required")
    p=pathlib.Path(a.client_json);require(p.is_file() and not p.is_symlink() and not(p.stat().st_mode&0o077),"owner-private installed credential file (0600) required")
    config=json.loads(p.read_text());d=config.get("installed",{});client_id=d.get("client_id");client_secret=d.get("client_secret")
    require(isinstance(client_secret,str) and client_secret,"installed-app client secret required")
    # Keyring backend checked before presenting consent. No browser automation.
    store=KeyringStore(enabled=True)
    require(store.get("opensync-oauth-refresh",a.channel) is None and store.get("opensync-oauth-client-secret",a.channel) is None,"existing credentials; stop")
    server=Loopback()
    try:
        flow=make_flow(client_id,server.port)
        print("Open this consent URL yourself on this same computer; return here when finished:",flush=True)
        print(flow["authorization_url"],flush=True)
        code=server.wait(flow)
        result=provision(SecureHTTP(enabled=True),store,client_id,client_secret,flow,code,a.channel)
        print(json.dumps(result))
    finally:server.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        print(json.dumps({"status":"STOPPED","error":type(e).__name__,"action":"No token printed. Review local owner setup and Google permissions if consent was attempted."}))
        raise SystemExit(1)
