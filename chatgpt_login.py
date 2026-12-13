"""Official Sign in with ChatGPT (local OSS preview). No cookie extraction.
Tokens live in OS credential storage if available, otherwise in process memory.
"""
import base64, hashlib, hmac, json, os, secrets, threading, time, uuid, webbrowser
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib import request as ur, parse as up, error as ue
import vortex_logs as vlog
import credential_store

ISSUER="https://auth.openai.com"
AUTHORIZE=ISSUER+"/api/accounts/authorize"
TOKEN=ISSUER+"/api/accounts/oauth/token"
JWKS=ISSUER+"/.well-known/jwks.json"
RESOURCE="https://api.openai.com/v1"
SCOPE="openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
PERMISSION="chatgpt.tokens.use.direct"
HOME=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".config")/"VortexStudio"
SERVICE="VortexStudio.ChatGPT"
_lock=threading.RLock()
_profiles={}
_active=None
_loaded=False

class NoRedirect(ur.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def _open(url, data=None, token=None, content_type=None, timeout=30):
    headers={"Accept":"application/json","User-Agent":"VortexStudio/0.11"}
    if token:headers["Authorization"]="Bearer "+token
    if content_type:headers["Content-Type"]=content_type
    try:
        return ur.build_opener(NoRedirect()).open(ur.Request(url,data=data,headers=headers),timeout=timeout)
    except ue.HTTPError as e:
        vlog.event("api","ChatGPT OAuth/Responses HTTP %d",e.code,level=40)
        raise RuntimeError(f"ChatGPT HTTP {e.code}. Проверь разрешения, лимиты и подключение.") from None
    except (ue.URLError,TimeoutError):
        raise RuntimeError("ChatGPT: нет ответа сервера") from None

def _json(url,data=None,token=None):
    with _open(url,data,token,"application/x-www-form-urlencoded" if data else None) as r:
        raw=r.read(4*1024*1024+1)
        if len(raw)>4*1024*1024:raise RuntimeError("Ответ слишком большой")
        return json.loads(raw)

def _vault():
    try:
        import keyring
        b=keyring.get_keyring()
        mod=type(b).__module__
        if mod in ("keyring.backends.Windows","keyring.backends.macOS","keyring.backends.SecretService"):
            return b
    except Exception:pass
    return None

def _load():
    global _loaded,_profiles,_active
    if _loaded:return
    _loaded=True
    b=_vault()
    if b:
        try:
            raw=credential_store.read(b,SERVICE)
            if raw:
                obj=json.loads(raw);_profiles=obj["profiles"];_active=obj.get("active")
        except Exception:vlog.event("api","OS credential vault unavailable",level=30)

def _save():
    b=_vault()
    if b:
        try:
            credential_store.write(b,SERVICE,json.dumps({"profiles":_profiles,"active":_active},ensure_ascii=True))
            return True
        except Exception as e:vlog.event("api","Credential vault write failed; session only; type=%s",type(e).__name__,level=30)
    return False

def host_id():
    HOME.mkdir(parents=True,exist_ok=True)
    p=HOME/"host-id.txt"
    if p.exists():
        value=p.read_text(encoding="ascii").strip()
        if value.startswith("urn:uuid:"):
            uuid.UUID(value[9:]);return value
        raise RuntimeError("Некорректный локальный host ID")
    value="urn:uuid:"+str(uuid.uuid4())
    try:
        with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"w",encoding="ascii") as out:out.write(value)
        return value
    except FileExistsError:return host_id()

def _verified(raw,client,nonce):
    try:import jwt
    except ImportError:raise RuntimeError("Установи дополнительные зависимости через CONNECT_SETUP.bat") from None
    if not isinstance(raw,str) or len(raw)>65536:raise RuntimeError("Нет проверяемого ID token")
    header=jwt.get_unverified_header(raw)
    if header.get("alg")!="RS256" or not header.get("kid"):raise RuntimeError("Недопустимая подпись ID token")
    key=jwt.PyJWKClient(JWKS,timeout=10).get_signing_key_from_jwt(raw).key
    claims=jwt.decode(raw,key,algorithms=["RS256"],audience=client,issuer=ISSUER,options={"require":["exp","iss","aud","sub","nonce"]})
    if not hmac.compare_digest(str(claims["nonce"]),nonce):raise RuntimeError("Неверный nonce")
    if not claims["sub"]:raise RuntimeError("Нет subject")
    if isinstance(claims.get("aud"),list) and len(claims["aud"])>1 and claims.get("azp")!=client:raise RuntimeError("Неверный azp")
    return claims

def _remember_tokens(obj):
    for k in ("access_token","refresh_token","id_token"):vlog.remember_secret(obj.get(k,""))

def _exchange(fields):
    result=_json(TOKEN,up.urlencode(fields).encode())
    _remember_tokens(result)
    if not isinstance(result.get("access_token"),str) or not result["access_token"]:raise RuntimeError("Нет access token")
    if result.get("token_type","Bearer").lower()!="bearer":raise RuntimeError("Неверный token type")
    return result

def _credentials(obj,old=None):
    old=old or {}
    return {"access_token":obj["access_token"],"refresh_token":obj.get("refresh_token",old.get("refresh_token","")),
            "id_token":obj.get("id_token",old.get("id_token","")),
            "scopes":obj.get("scope"," ".join(old.get("scopes",[]))).split(),
            "expires":time.time()+max(0,int(obj.get("expires_in",0)))}

def sign_in(profile=None):
    global _active
    with _lock:
        _load()
        old=_profiles.get(profile) if profile else None
        client=old["client_id"] if old else "dynamic_agent_client"
        state=secrets.token_urlsafe(32);nonce=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(64)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        result={}
        class Callback(BaseHTTPRequestHandler):
            def setup(self):
                self.request.settimeout(8);super().setup()
            def log_message(self,*a):pass
            def do_GET(self):
                parsed=up.urlsplit(self.path);q=up.parse_qs(parsed.query)
                def one(k):return q.get(k,[""])[0] if len(q.get(k,[]))==1 else ""
                if parsed.path!="/auth/callback" or not hmac.compare_digest(one("state"),state):
                    self.send_error(400,"Invalid callback");return
                result.update(code=one("code"),client_id=one("client_id"),error=one("error"))
                body=b"VORTEX Studio: browser authorization received. Return to the application."
                self.send_response(200);self.send_header("Content-Type","text/plain; charset=utf-8");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        with HTTPServer(("127.0.0.1",0),Callback) as server:
            server.timeout=1
            redirect=f"http://127.0.0.1:{server.server_port}/auth/callback"
            params={"client_id":client,"ext_agent_host_id":host_id(),"response_type":"code","redirect_uri":redirect,
                    "scope":SCOPE,"resource":RESOURCE,"state":state,"nonce":nonce,"code_challenge_method":"S256","code_challenge":challenge}
            if old:
                if old.get("id_token"):params["id_token_hint"]=old["id_token"]
                elif old.get("email"):params["login_hint"]=old["email"]
            else:params["agent_name_hint"]="VORTEX Studio"
            if not webbrowser.open(AUTHORIZE+"?"+up.urlencode(params)):raise RuntimeError("Не удалось открыть браузер")
            deadline=time.monotonic()+180
            while not result and time.monotonic()<deadline:server.handle_request()
        if not result:raise RuntimeError("Вход не завершён: истекло время")
        if result["error"] or not result["code"]:raise RuntimeError("Авторизация отменена или отклонена")
        issued=result["client_id"] or (client if old else "")
        if not issued.startswith("oaiapp_") or (old and issued!=client):raise RuntimeError("Неверный issued client ID")
        tokens=_exchange({"grant_type":"authorization_code","client_id":issued,"code":result["code"],
                          "code_verifier":verifier,"redirect_uri":redirect,"resource":RESOURCE})
        identity=_verified(tokens.get("id_token"),issued,nonce)
        if old and identity["sub"]!=old["subject"]:raise RuntimeError("Вошёл другой аккаунт")
        entry={"client_id":issued,"subject":identity["sub"],"email":identity.get("email",""),
               **_credentials(tokens)}
        _profiles[issued]=entry;_active=issued
        saved=_save()
        vlog.event("api","ChatGPT account authorized; plan permission=%s secure storage=%s",PERMISSION in entry["scopes"],saved)
        return summary()

def summary():
    with _lock:
        _load()
        p=_profiles.get(_active,{})
        return {"profile_id":_active,"connected":bool(p.get("access_token")),"plan":PERMISSION in p.get("scopes",[]),
                "account":p.get("email") or "ChatGPT","secure_storage":_vault() is not None}

def profiles():
    with _lock:
        _load()
        return [(k,(p.get("email") or "ChatGPT")+" · "+k[-6:]) for k,p in _profiles.items()]

def select(profile):
    global _active
    with _lock:
        _load()
        if profile not in _profiles:raise ValueError("Аккаунт не найден")
        _active=profile;_save();return summary()

def disconnect_local():
    with _lock:
        _load()
        p=_profiles.get(_active)
        if p:
            for k in ("access_token","refresh_token","id_token"):p.pop(k,None)
            p["scopes"]=[];p["expires"]=0
            _save()

def access_token():
    with _lock:
        _load()
        p=_profiles.get(_active)
        if not p or PERMISSION not in p.get("scopes",[]) or not p.get("access_token"):raise RuntimeError("Сначала войди через ChatGPT и разреши использование плана")
        if p.get("expires",0)<=time.time()+60:
            if not p.get("refresh_token"):raise RuntimeError("Войди через ChatGPT повторно")
            try:
                new=_exchange({"grant_type":"refresh_token","client_id":p["client_id"],"refresh_token":p["refresh_token"],"resource":RESOURCE})
            except Exception:
                raise RuntimeError("Не удалось продлить сеанс. Войди повторно.") from None
            p.update(_credentials(new,p));_save()
        if PERMISSION not in p.get("scopes",[]):raise RuntimeError("Разрешение плана не предоставлено")
        token=p["access_token"];vlog.remember_secret(token);return token

def models():
    obj=_json(RESOURCE+"/models",token=access_token())
    out=[(x["slug"],x.get("display_name",x["slug"])) for x in obj.get("models",[]) if x.get("visibility")=="list" and x.get("slug")]
    if not out:raise RuntimeError("Аккаунт не вернул доступных моделей")
    return out

def inference(model,prompt,frames=()):
    token=access_token()
    content=[{"type":"input_text","text":prompt}]
    for label,data in frames:content.extend([{"type":"input_text","text":label},{"type":"input_image","image_url":"data:image/jpeg;base64,"+data,"detail":"low"}])
    if model=="auto":model=models()[0][0]
    payload={"model":model,"input":[{"role":"user","content":content}],"store":False,"stream":True}
    out=[];completed=False;total=0
    with _open(RESOURCE+"/responses",json.dumps(payload,ensure_ascii=False).encode(),token,"application/json",180) as response:
        for line in response:
            total+=len(line)
            if total>16*1024*1024:raise RuntimeError("Ответ слишком большой")
            if not line.startswith(b"data:"):continue
            raw=line[5:].strip()
            if raw==b"[DONE]":break
            event=json.loads(raw)
            typ=event.get("type")
            if typ=="response.output_text.delta":out.append(event.get("delta",""))
            elif typ=="response.completed":completed=True;break
            elif typ in ("response.failed","response.incomplete","error"):raise RuntimeError("ChatGPT не завершил запрос. Проверь лимиты и модель.")
    text="".join(out)
    if not completed or not text.strip():raise RuntimeError("Ответ ChatGPT не завершён")
    return text
