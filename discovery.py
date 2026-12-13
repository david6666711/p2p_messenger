"""Additional discovery sources. Reference results are never auto-downloaded."""
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor,as_completed
from urllib import parse as up
import re, uuid
import network_engine as net
import source_relevance
import media_hunter as media
import external_apis as ext
import vortex_logs as vlog

SOURCES={"Openverse":("image","audio"),"NASA":("image","video","audio"),
         "Internet Archive":("video","audio","image"),"Art Institute Chicago":("image",)}
IMAGE_HOSTS={"www.artic.edu","lakeimagesweb.artic.edu"}
@dataclass(frozen=True)
class Hit:
    provider:str
    kind:str
    title:str
    source:str
    author:str=""
    license:str=""
    asset:media.Asset|None=None

def terms(query):
    words=re.findall(r"[\w-]+",query,flags=re.UNICODE)
    if not words:raise ValueError("Введи поисковый запрос")
    return " ".join(words[:12])[:160]

def _id(value):
    return str(uuid.UUID(str(value)))

def parse_openverse(data,kind):
    out=[]
    for r in data.get("results",[]):
        try:
            ident=_id(r["id"])
            title=media.plain(r.get("title") or "Openverse")
            lic=media.plain(r.get("license","")).upper()+" "+media.plain(r.get("license_version",""))
            out.append(Hit("Openverse",kind,title,"https://openverse.org/"+("image" if kind=="image" else "audio")+"/"+ident,media.plain(r.get("creator") or ""),lic.strip()))
        except (KeyError,ValueError,TypeError,AttributeError):continue
    return out

def openverse_commons_titles(data):
    out=[]
    for r in data.get("results",[]):
        url=r.get("foreign_landing_url") or ""
        if not isinstance(url,str) or not media.allowed(url,"commons.wikimedia.org"):continue
        p=up.urlsplit(url)
        if not p.path.startswith("/wiki/"):continue
        title=up.unquote(p.path[6:]).replace("_"," ")
        if title.startswith("File:") and "|" not in title:out.append(title)
    return list(dict.fromkeys(out))[:8]

def commons_fallback(query,kind):
    try:
        assets=media.search(query,kind)
        if assets:return assets
    except Exception as e:
        vlog.failure("media","Commons primary search",e)
        if kind=="video":raise
    if kind not in ("image","audio"):return []
    data=net.public_json("https://api.openverse.org/v1/"+("images/" if kind=="image" else "audio/"),
                         {"q":terms(query),"page_size":12,"license":"cc0,pdm,by","mature":"false","source":"wikimedia"})
    return media.lookup_commons(openverse_commons_titles(data),kind)

def parse_nasa(data,kind):
    out=[]
    for item in data.get("collection",{}).get("items",[]):
        d=(item.get("data") or [{}])[0]
        ident=d.get("nasa_id","")
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}",ident):continue
        out.append(Hit("NASA",kind,media.plain(d.get("title","NASA asset")),"https://images.nasa.gov/details/"+up.quote(ident,safe=""),media.plain(d.get("photographer") or d.get("center") or ""),"Проверить права"))
    return out

def parse_archive(data,kind):
    out=[]
    for d in data.get("response",{}).get("docs",[]):
        ident=d.get("identifier","")
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}",ident):continue
        out.append(Hit("Internet Archive",kind,media.plain(d.get("title") or ident),"https://archive.org/details/"+up.quote(ident,safe=""),media.plain(d.get("creator","")),"Проверить права"))
    return out

def parse_artic(data):
    out=[]
    base=data.get("config",{}).get("iiif_url","")
    p=up.urlsplit(base)
    if p.scheme!="https" or p.netloc not in IMAGE_HOSTS or p.path.rstrip("/")!="/iiif/2" or p.query or p.fragment:return out
    for d in data.get("data",[]):
        if d.get("is_public_domain") is not True:continue
        ident=d.get("id");image=d.get("image_id")
        if type(ident) is not int or ident<=0 or not isinstance(image,str) or not re.fullmatch(r"[A-Za-z0-9-]{1,100}",image):continue
        title=media.plain(d.get("title") or "Artwork");author=media.plain(d.get("artist_display") or "Art Institute of Chicago")
        source=f"https://www.artic.edu/artworks/{ident}"
        url=base.rstrip("/")+"/"+image+"/full/843,/0/default.jpg"
        asset=media.Asset("image",title,url,source,author,"CC0","https://creativecommons.org/publicdomain/zero/1.0/","image/jpeg",media.LIMIT)
        out.append(Hit("Art Institute Chicago","image",title,source,author,"CC0",asset))
    return out

def search(provider,kind,query):
    query=terms(query)
    if kind not in SOURCES.get(provider,()):return []
    if provider=="Openverse":
        data=net.public_json("https://api.openverse.org/v1/"+("images/" if kind=="image" else "audio/"),{"q":query,"page_size":12,"license":"cc0,pdm,by","mature":"false"})
        return parse_openverse(data,kind)
    if provider=="NASA":
        return parse_nasa(net.public_json("https://images-api.nasa.gov/search",{"q":query,"media_type":kind,"page_size":12}),kind)
    if provider=="Internet Archive":
        mt={"video":"movies","audio":"audio","image":"image"}[kind]
        return parse_archive(net.public_json("https://archive.org/advancedsearch.php",{"q":f'mediatype:{mt} AND ({query})',"fl[]":["identifier","title","creator"],"rows":12,"page":1,"output":"json"}),kind)
    if provider=="Art Institute Chicago":
        return parse_artic(net.public_json("https://api.artic.edu/api/v1/artworks/search",{"q":query,"query[term][is_public_domain]":"true","fields":"id,title,image_id,is_public_domain,artist_display","limit":8}))
    return []

def _score(query,title):
    try:
        from rapidfuzz.fuzz import token_set_ratio
        return token_set_ratio(query.casefold(),title.casefold())
    except ImportError:
        return 100*len(set(query.casefold().split())&set(title.casefold().split()))/max(1,len(query.split()))

def _parallel(jobs):
    hits=[];errors=[]
    with ThreadPoolExecutor(max_workers=5,thread_name_prefix="media-search") as pool:
        future={pool.submit(fn):name for name,fn in jobs}
        for task in as_completed(future):
            name=future[task]
            try:
                result=task.result()
                hits.extend(result)
                vlog.event("media","Federated source=%s results=%d",name,len(result))
            except Exception as e:
                errors.append(name+": "+type(e).__name__)
                vlog.failure("media","Federated source "+name,e)
    return hits,errors

def references(kind,query,configs,allow_freesound=False):
    query=terms(query)
    jobs=[(p,lambda p=p:search(p,kind,query)) for p,kinds in SOURCES.items() if kind in kinds]
    for p,kinds in ext.KINDS.items():
        if kind not in kinds or not configs.get(p,("",""))[0] or (p=="Freesound" and not allow_freesound):continue
        def find(p=p):
            return [Hit(p,kind,r.title,r.source,r.author,r.asset.license if r.asset else "Только ссылка",r.asset) for r in ext.search(p,kind,query,configs[p])]
        jobs.append((p,find))
    def commons():
        return [Hit("Wikimedia Commons",kind,a.title,a.source,a.author,a.license,a) for a in media.search(query,kind)]
    jobs.append(("Wikimedia Commons",commons))
    items,errors=_parallel(jobs)
    unique={r.source:r for r in items}
    return sorted(unique.values(),key=lambda r:(r.asset is not None,_score(query,r.title)),reverse=True)[:120],errors

def automatic(queries,configs,allow_freesound=False,report=lambda *_:None):
    """Only importable assets; no generic search links or unrelated museum filler."""
    jobs=[]
    for kind,query in queries.items():
        def commons(kind=kind,query=query):return commons_fallback(query,kind)
        jobs.append(("Commons/"+kind,commons))
        for p in ("Pexels","Pixabay","Freesound"):
            if kind not in ext.KINDS[p] or not configs.get(p,("",""))[0] or (p=="Freesound" and not allow_freesound):continue
            def stock(p=p,kind=kind,query=query):
                return [r.asset for r in ext.search(p,kind,query,configs[p]) if r.asset is not None]
            jobs.append((p+"/"+kind,stock))
    report(f"Параллельный поиск: {len(jobs)} запросов к источникам…")
    items,errors=_parallel(jobs)
    unique={a.url:a for a in items}
    accepted=[a for a in unique.values() if a.kind in queries and source_relevance.relevant(queries[a.kind],a.title)]
    vlog.event('media','Automatic relevance accepted=%d rejected=%d',len(accepted),len(unique)-len(accepted))
    ranked=sorted(accepted,key=lambda a:(a.kind,_score(queries[a.kind],a.title)),reverse=True)
    return ranked,errors
