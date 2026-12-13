"""Private local bridge; no public port. All project operations approved in GUI."""
import hashlib, hmac, json, os, queue, secrets, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import tkinter.messagebox as mb
import vortex_logs as vlog
from engine import probe
import ai_director
from chatgpt_login import HOME

DESCRIPTOR=HOME/"mcp-session.json"

def _descriptor_write(value):
    HOME.mkdir(parents=True,exist_ok=True)
    p=HOME/("mcp-"+secrets.token_hex(8)+".tmp")
    with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"w",encoding="utf-8") as file:json.dump(value,file)
    os.replace(p,DESCRIPTOR)

class Bridge:
    def __init__(self,app):
        self.app=app;self.server=None;self.token=None;self.inbox=queue.Queue(maxsize=8);self.handling=False
    def start(self):
        if self.server:return
        if not mb.askyesno("MCP","Разрешить частный мост к студии? ChatGPT сможет запросить сведения и монтаж; каждый доступ к проекту подтверждается локально. Публичный порт не открывается.",parent=self.app):return
        self.token=secrets.token_urlsafe(48);vlog.remember_secret(self.token)
        bridge=self
        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                self.request.settimeout(8);super().setup()
            def log_message(self,*a):pass
            def reply(self,status,obj):
                data=json.dumps(obj,ensure_ascii=False).encode()
                self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)));self.end_headers()
                try:self.wfile.write(data)
                except OSError:pass
            def do_POST(self):
                if not bridge.token or self.path!="/request" or self.headers.get("Origin") or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+(bridge.token or "")):
                    self.reply(403,{"error":"Access denied"});return
                try:
                    n=int(self.headers.get("Content-Length","0"))
                    if not 0<n<=65536:raise ValueError()
                    data=json.loads(self.rfile.read(n))
                    if not isinstance(data,dict):raise ValueError()
                    answer=queue.Queue(maxsize=1);deadline=time.monotonic()+45
                    bridge.inbox.put_nowait((data,answer,deadline))
                    try:result=answer.get(timeout=46)
                    except queue.Empty:result={"error":"Timed out; approve requests in VORTEX Studio"}
                    self.reply(200,result)
                except Exception:self.reply(400,{"error":"Invalid or busy request"})
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        try:
            _descriptor_write({"port":self.server.server_port,"token":self.token})
        except Exception:
            self.server.server_close();self.server=None;self.token=None;raise
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        vlog.event("app","MCP bridge enabled")
        self.generation=secrets.token_hex(8)
        generation=self.generation
        self.app.after(100,lambda:self.poll(generation))
    def stop(self):
        server=self.server;token=self.token;self.server=None;self.token=None
        if server:
            def shutdown():
                server.shutdown();server.server_close()
            threading.Thread(target=shutdown,daemon=True).start()
            try:
                if json.loads(DESCRIPTOR.read_text(encoding="utf-8")).get("token")==token:DESCRIPTOR.unlink(missing_ok=True)
            except Exception:pass
            while True:
                try:_,answer,_=self.inbox.get_nowait();answer.put_nowait({"error":"MCP disabled"})
                except queue.Empty:break
            vlog.event("app","MCP bridge disabled")
    def catalog_revision(self):
        return hashlib.sha256(json.dumps(self.app.media,ensure_ascii=False).encode()).hexdigest()[:20]
    def poll(self,generation):
        if not self.server or self.generation!=generation:return
        if not self.handling:
            try:data,answer,deadline=self.inbox.get_nowait()
            except queue.Empty:pass
            else:
                self.handling=True
                try:
                    if time.monotonic()>deadline:result={"error":"Request expired"}
                    elif self.app.busy or self.app.grab_current():result={"error":"Studio busy or another dialog open"}
                    else:result=self.dispatch(data,deadline)
                except Exception as e:
                    vlog.failure("errors","MCP request",e);result={"error":"Request failed: "+type(e).__name__}
                finally:self.handling=False
                answer.put_nowait(result)
        if self.server and self.generation==generation:self.app.after(100,lambda:self.poll(generation))
    def dispatch(self,data,deadline):
        name=data.get("action")
        if name=="status":return {"enabled":True,"busy":self.app.busy,"version":"0.11"}
        if name not in ("catalog","project","propose_edit","export","ai_studio"):return {"error":"Unsupported action"}
        if not mb.askyesno("Запрос от ChatGPT / MCP","Разрешить операцию: "+name+"?\nНикакие API-ключи и произвольные файлы не передаются.",parent=self.app):return {"error":"Declined locally"}
        if time.monotonic()>deadline or not self.server:return {"error":"Request expired or disabled"}
        vlog.event("app","MCP approved action=%s",name)
        if name=="catalog":
            items=[]
            for i,path in enumerate(self.app.media[:100],1):
                try:
                    info=probe(path)
                    items.append({"source":i,"name":Path(path).name,"duration":info["duration"],"video":info["video"]})
                except Exception:items.append({"source":i,"name":Path(path).name,"unavailable":True})
            return {"revision":self.catalog_revision(),"items":items}
        if name=="project":
            return {"format":self.app.p.format,"duration":self.app.p.duration,"clips":[{"name":Path(c.path).name,"start":c.start,"end":c.end,"speed":c.speed,"text":c.text} for c in self.app.p.clips[:80]],"has_music":bool(self.app.p.music),"has_voice":bool(self.app.p.voice)}
        if name=="propose_edit":
            if data.get("revision")!=self.catalog_revision():return {"error":"Catalog changed; request catalog again"}
            target=float(data.get("target",0))
            if not 3<=target<=300:return {"error":"Target must be 3–300 seconds"}
            plan=data.get("plan")
            if not isinstance(plan,dict):return {"error":"Plan must be JSON object"}
            sources=[]
            for path in self.app.media[:100]:
                try:
                    info=probe(path);sources.append((path,info["duration"] if info["video"] else 0))
                except Exception:sources.append((path,0))
            result=ai_director.parse_plan(json.dumps(plan,ensure_ascii=False),sources,target)
            self.app.after(0,lambda:self.app.ai_review(result))
            return {"status":"Review opened; user must apply the plan locally","clips":len(result[0])}
        if name=="export":
            self.app.after(0,self.app.render)
            return {"status":"Export dialog requested; user selects destination and starts export"}
        if name=="ai_studio":
            import ai_studio
            self.app.after(0,lambda:ai_studio.open_workspace(self.app))
            return {"status":"AI Studio requested; user enters brief and confirms downloads"}
