"""Bounded GET transport, optional HTTPX, transient retries and public metadata cache."""
import json, time, threading
from urllib import parse as up, request as ur, error as ue
import vortex_logs as vlog

HOSTS={"api.openverse.org","images-api.nasa.gov","archive.org","api.artic.edu"}
CAP=4*1024*1024
try:
    from cachetools import TTLCache
    _cache=TTLCache(maxsize=128,ttl=600)
except ImportError:
    _cache={}
_lock=threading.RLock()

class NoRedirect(ur.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

class Transient(Exception):pass

def _get(url):
    headers={"User-Agent":"VortexStudio/0.13 (https://github.com/david6666711/p2p_messenger)","Accept":"application/json"}
    try:
        import httpx
    except ImportError:
        httpx=None
    if httpx:
        try:
            with httpx.Client(timeout=httpx.Timeout(15,connect=6),follow_redirects=False,headers=headers) as client:
                with client.stream("GET",url) as r:
                    status=r.status_code
                    vlog.event("media","Discovery host=%s HTTP=%d",up.urlsplit(url).hostname,status)
                    if status in (408,500,502,503,504):raise Transient("HTTP "+str(status))
                    if status!=200:raise RuntimeError("HTTP "+str(status))
                    raw=bytearray()
                    for chunk in r.iter_bytes():
                        raw.extend(chunk)
                        if len(raw)>CAP:raise ValueError("Response exceeds limit")
                    return bytes(raw)
        except httpx.TransportError:raise Transient("Network unavailable") from None
    try:
        with ur.build_opener(NoRedirect()).open(ur.Request(url,headers=headers),timeout=15) as r:
            vlog.event("media","Discovery host=%s HTTP=%s",up.urlsplit(url).hostname,r.status)
            raw=r.read(CAP+1)
            if len(raw)>CAP:raise ValueError("Response exceeds limit")
            return raw
    except ue.HTTPError as e:
        vlog.event("media","Discovery HTTP=%d host=%s",e.code,up.urlsplit(url).hostname,level=30)
        if e.code in (408,500,502,503,504):raise Transient("HTTP "+str(e.code)) from None
        raise RuntimeError("HTTP "+str(e.code)) from None
    except (ue.URLError,TimeoutError):raise Transient("Network unavailable") from None

def public_json(endpoint,params=None):
    p=up.urlsplit(endpoint)
    if p.scheme!="https" or p.netloc not in HOSTS or p.query or p.fragment:
        raise ValueError("Unapproved endpoint")
    url=endpoint+("?" + up.urlencode(params,doseq=True) if params else "")
    with _lock:
        item=_cache.get(url)
        if item and item[0]>time.monotonic():
            vlog.event("media","Discovery metadata cache hit host=%s",p.hostname)
            return json.loads(item[1])
    try:
        from tenacity import Retrying,stop_after_attempt,wait_fixed,retry_if_exception_type
    except ImportError:
        try:raw=_get(url)
        except Transient:
            time.sleep(.8);raw=_get(url)
    else:
        raw=Retrying(stop=stop_after_attempt(2),wait=wait_fixed(.8),retry=retry_if_exception_type(Transient),reraise=True)(_get,url)
    obj=json.loads(raw)
    if not isinstance(obj,dict):raise ValueError("Invalid metadata response")
    with _lock:
        if len(_cache)>=128:_cache.pop(next(iter(_cache)),None)
        if len(raw)<=512*1024:_cache[url]=(time.monotonic()+600,raw)
    return obj
