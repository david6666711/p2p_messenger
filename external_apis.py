"""External media APIs. Credentials remain in memory. No YouTube/Spotify media download."""
from dataclasses import dataclass
from pathlib import Path
import base64, json, os, re, urllib.parse as up, urllib.request as ur, urllib.error as ue
import uuid
import vortex_logs as vlog
from media_hunter import Asset, LIMIT, allowed, NoRedirect, new_session
from engine import probe

SERVICES = ("Pexels", "Pixabay", "Freesound", "YouTube", "Spotify", "Fish Audio")
ENV = {"Pexels":"PEXELS_API_KEY","Pixabay":"PIXABAY_API_KEY","Freesound":"FREESOUND_API_KEY","YouTube":"YOUTUBE_API_KEY","Spotify":"SPOTIFY_CLIENT_SECRET","Fish Audio":"FISH_API_KEY"}
KINDS = {"Pexels":("video","image"),"Pixabay":("video","image"),"Freesound":("audio",),"YouTube":("video",),"Spotify":("audio",)}
KEY_URLS = {"Pexels":"https://www.pexels.com/api/","Pixabay":"https://pixabay.com/api/docs/","Freesound":"https://freesound.org/apiv2/apply/","YouTube":"https://console.cloud.google.com/apis/credentials","Spotify":"https://developer.spotify.com/dashboard","Fish Audio":"https://fish.audio/developers/"}
DOWNLOAD_HOSTS = {"videos.pexels.com","images.pexels.com","player.vimeo.com","cdn.pixabay.com","videos.pixabay.com","cdn.freesound.org"}
# Only allow providers' direct CDN hosts, never arbitrary model-supplied URLs.
DOWNLOAD_HOSTS.discard("player.vimeo.com")

@dataclass(frozen=True)
class Result:
    provider: str
    kind: str
    title: str
    source: str
    author: str
    asset: Asset | None = None

def initial():
    return {p:(os.environ.get(ENV[p],""),os.environ.get("SPOTIFY_CLIENT_ID","") if p=="Spotify" else "") for p in SERVICES}

def call(url, headers=None, data=None, cap=4*1024*1024):
    req=ur.Request(url, data=data, headers={"User-Agent":"VortexStudio/0.9", **(headers or {})})
    host=up.urlsplit(url).hostname
    try:
        with ur.build_opener(NoRedirect()).open(req,timeout=35) as response:
            vlog.event("api","External API host=%s HTTP=%s",host,response.status)
            raw=response.read(cap+1)
            if len(raw)>cap: raise ValueError("Ответ сервиса слишком большой")
            return raw
    except ue.HTTPError as e:
        vlog.event("api","External API host=%s HTTP=%s",host,e.code,level=40)
        raise RuntimeError(f"{host}: HTTP {e.code}") from None
    except (ue.URLError,TimeoutError):
        raise RuntimeError(f"{host}: ошибка сети") from None

def get(url, params, headers=None):
    return json.loads(call(url+"?"+up.urlencode(params),headers))

def spotify_token(client_id, secret):
    vlog.remember_secret(secret)
    auth=base64.b64encode((client_id+":"+secret).encode()).decode()
    data=up.urlencode({"grant_type":"client_credentials"}).encode()
    obj=json.loads(call("https://accounts.spotify.com/api/token",{"Authorization":"Basic "+auth,"Content-Type":"application/x-www-form-urlencoded"},data))
    token=obj["access_token"]
    vlog.remember_secret(token)
    return token

def make_asset(kind,title,url,source,author,license,license_url,mime,size=LIMIT):
    host=up.urlsplit(url).hostname or ""
    if host not in DOWNLOAD_HOSTS or not allowed(url,host):return None
    if not 0 < int(size or LIMIT) <= LIMIT:return None
    return Asset(kind,title,url,source,author,license,license_url,mime,int(size or LIMIT))

def source_ok(url, hosts):
    return any(allowed(url,h) for h in hosts)

def parse(provider,kind,data):
    results=[]
    if provider=="Pexels":
        for item in data.get("videos" if kind=="video" else "photos",[]):
            source=item.get("url","")
            if not source_ok(source,{"www.pexels.com","pexels.com"}):continue
            author=item.get("user",{}).get("name","") if kind=="video" else item.get("photographer","")
            title=item.get("alt") or "Pexels "+str(item["id"])
            if kind=="video":
                candidates=[v for v in item.get("video_files",[]) if v.get("file_type")=="video/mp4" and 0<(v.get("width") or 0)<=1920 and source_ok(v.get("link",""),DOWNLOAD_HOSTS)]
                v=min(candidates,key=lambda x:abs((x.get("width") or 0)-1280),default={})
                url=v.get("link","");mime="video/mp4"
            else:
                url=item.get("src",{}).get("large","");mime="image/jpeg"
            asset=make_asset(kind,title,url,source,author,"Pexels License","https://www.pexels.com/license/",mime)
            results.append(Result(provider,kind,title,source,author,asset))
    elif provider=="Pixabay":
        for item in data.get("hits",[]):
            source=item.get("pageURL","")
            if not source_ok(source,{"pixabay.com","www.pixabay.com"}):continue
            title=item.get("tags") or "Pixabay "+str(item["id"])
            author=item.get("user","")
            v=item.get("videos",{}).get("medium") or item.get("videos",{}).get("small") or {}
            url=v.get("url","") if kind=="video" else item.get("largeImageURL","")
            size=v.get("size",LIMIT) if kind=="video" else LIMIT
            asset=make_asset(kind,title,url,source,author,"Pixabay Content License","https://pixabay.com/service/license-summary/","video/mp4" if kind=="video" else "image/jpeg",size)
            results.append(Result(provider,kind,title,source,author,asset))
    elif provider=="Freesound":
        for item in data.get("results",[]):
            source=item.get("url","")
            if not source_ok(source,{"freesound.org","www.freesound.org"}):continue
            lic=item.get("license",""); normalized=lic.replace("http://","https://")
            eligible=bool(re.fullmatch(r"https://creativecommons\.org/(?:publicdomain/zero/1\.0|licenses/by/(?:3\.0|4\.0))/?",normalized))
            title=item.get("name","Sound");author=item.get("username","")
            asset=make_asset("audio",title,item.get("previews",{}).get("preview-hq-mp3",""),source,author,"CC0" if "/zero/" in normalized else "CC BY",normalized,"audio/mpeg") if eligible else None
            results.append(Result(provider,kind,title,source,author,asset))
    elif provider=="YouTube":
        for item in data.get("items",[]):
            vid=item.get("id",{}).get("videoId","")
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):continue
            s=item.get("snippet",{})
            results.append(Result(provider,kind,s.get("title","Video"),"https://www.youtube.com/watch?v="+vid,s.get("channelTitle","")))
    elif provider=="Spotify":
        for item in data.get("tracks",{}).get("items",[]):
            source=item.get("external_urls",{}).get("spotify","")
            if source_ok(source,{"open.spotify.com"}):
                results.append(Result(provider,kind,item.get("name","Track"),source,", ".join(a["name"] for a in item.get("artists",[]) if "name" in a)))
    return results

def search(provider,kind,query,credentials):
    if kind not in KINDS.get(provider,()):raise ValueError("Категория не поддерживается")
    key,extra=credentials
    if not key or (provider=="Spotify" and not extra):raise ValueError("Укажи ключ и, для Spotify, Client ID")
    vlog.remember_secret(key)
    query=query.strip()[:160]
    if not query:raise ValueError("Пустой запрос")
    vlog.event("api","Search provider=%s kind=%s",provider,kind)
    if provider=="Pexels":
        endpoint="https://api.pexels.com/v1/videos/search" if kind=="video" else "https://api.pexels.com/v1/search"
        data=get(endpoint,{"query":query,"per_page":10},{"Authorization":key})
    elif provider=="Pixabay":
        data=get("https://pixabay.com/api/videos/" if kind=="video" else "https://pixabay.com/api/",{"key":key,"q":query,"per_page":10,"safesearch":"true"})
    elif provider=="Freesound":
        data=get("https://freesound.org/apiv2/search/text/",{"query":query,"page_size":10,"fields":"id,name,url,username,license,previews"},{"Authorization":"Token "+key})
    elif provider=="YouTube":
        data=get("https://www.googleapis.com/youtube/v3/search",{"key":key,"part":"snippet","type":"video","maxResults":8,"q":query,"safeSearch":"strict"})
    elif provider=="Spotify":
        token=spotify_token(extra,key)
        data=get("https://api.spotify.com/v1/search",{"q":query,"type":"track","limit":8,"market":"US"},{"Authorization":"Bearer "+token})
    else:raise ValueError("Неизвестный сервис")
    return parse(provider,kind,data)

def check(provider,credentials):
    key,extra=credentials
    if not key:raise ValueError("Введи ключ")
    if provider=="Fish Audio":
        # No paid synthesis during a connectivity check.
        raise ValueError("Fish Audio проверяется при явном запуске озвучки")
    if provider=="Spotify":
        spotify_token(extra,key);return
    search(provider,KINDS[provider][0],"nature",credentials)

FISH_MODELS = ("s3-pro-free", "s3-pro", "drama-3")

def speech(key, reference, text, model="s3-pro-free"):
    if model not in FISH_MODELS:raise ValueError("Недопустимая модель Fish Audio")
    if not key or not reference.strip() or not text.strip():raise ValueError("Нужны ключ, ID разрешённого голоса и текст")
    if len(text)>4000:raise ValueError("До 4000 символов за запрос")
    vlog.remember_secret(key)
    data=json.dumps({"text":text,"reference_id":reference.strip(),"format":"mp3"},ensure_ascii=False).encode()
    raw=call("https://api.fish.audio/v1/tts",{"Authorization":"Bearer "+key,"Content-Type":"application/json","model":model},data,cap=LIMIT)
    root=new_session(); dest=root/"narration.mp3";dest.write_bytes(raw)
    if not probe(str(dest))["audio"]:
        dest.unlink(missing_ok=True);raise ValueError("Сервис не вернул аудио")
    return str(dest)

def auto_assets(kind,query,configs,allow_freesound=False):
    found=[]
    for p in ("Pexels","Pixabay","Freesound"):
        if kind not in KINDS[p] or not configs.get(p,("", ""))[0] or (p=="Freesound" and not allow_freesound):continue
        try:
            found.extend(r.asset for r in search(p,kind,query,configs[p]) if r.asset is not None)
        except Exception as e:
            vlog.failure("api","External search "+p,e)
    return found
