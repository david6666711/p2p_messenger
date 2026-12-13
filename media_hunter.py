"""Keyless media discovery; restricted downloads from Wikimedia Commons."""
from dataclasses import dataclass, asdict
from pathlib import Path
import json, re, html, urllib.parse, urllib.request, uuid
import ai_director
import vortex_logs as vlog
from engine import probe, run, executable

LIMIT = 60 * 1024 * 1024
API = "https://commons.wikimedia.org/w/api.php"
KINDS = {"video":"video", "image":"bitmap", "audio":"audio"}
EXT = {"video/webm":".webm","video/mp4":".mp4","video/ogg":".ogv",
       "image/jpeg":".jpg","image/png":".png","image/webp":".webp","audio/mpeg":".mp3",
       "audio/ogg":".ogg","audio/opus":".opus","audio/webm":".webm","audio/wav":".wav","audio/x-wav":".wav",
       "audio/flac":".flac","audio/x-flac":".flac"}

@dataclass(frozen=True)
class Asset:
    kind: str
    title: str
    url: str
    source: str
    author: str
    license: str
    license_url: str
    mime: str
    size: int

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def allowed(url, host):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.netloc == host and not p.username and not p.password

@vlog.track('media','HTTP fetch')
def fetch(url, host, cap):
    if not allowed(url, host):
        raise ValueError("Недопустимый адрес источника")
    req = urllib.request.Request(url, headers={"User-Agent":"VortexStudio/0.7 (https://github.com/david6666711/p2p_messenger)"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as resp:
        vlog.event('media','HTTP %s host=%s',resp.status,host)
        length = resp.headers.get("Content-Length")
        if length and int(length) > cap:
            raise ValueError("Файл превышает лимит")
        data = resp.read(cap + 1)
        if len(data) > cap:
            raise ValueError("Файл превышает лимит")
        vlog.event('media','Received %d bytes from %s',len(data),host)
        return data

def plain(value):
    return html.unescape(re.sub(r"<[^>]*>", " ", str(value))).strip()[:500]

def parse_results(data, kind):
    result = []
    rejected = {}
    pages = data.get("query", {}).get("pages", [])
    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1
    for page in pages:
        try:
            item = page["imageinfo"][0]
            meta = item.get("extmetadata", {})
            def get(k):
                return plain(meta.get(k, {}).get("value", ""))
            lic = get("LicenseShortName")
            if lic in ("CC0 1.0", "CC0 1.0 Universal"):lic = "CC0"
            if lic.casefold()=="public domain":lic="Public domain"
            if not (lic in ("CC0", "Public domain") or re.fullmatch(r"CC BY (?:2\.0|2\.5|3\.0|4\.0)", lic)):
                reject("license");continue
            if get("Restrictions").casefold() not in ("","none","no restrictions"):
                reject("restrictions");continue
            mime = item["mime"]
            if mime not in EXT or not mime.startswith(kind + "/"):
                reject("format");continue
            size = int(item["size"])
            url, source = item["url"], item["descriptionurl"]
            author = get("Artist")
            if not 0 < size <= LIMIT:
                reject("size");continue
            if not (allowed(url,"upload.wikimedia.org") and allowed(source,"commons.wikimedia.org")):
                reject("host");continue
            license_url = get("LicenseUrl")
            if license_url.startswith("http://creativecommons.org/"):
                license_url="https://"+license_url[len("http://"):]
            if lic.startswith("CC BY ") and (not author or not allowed(license_url,"creativecommons.org")):
                reject("attribution");continue
            result.append(Asset(kind, plain(page["title"]), url, source, author or "Не указан", lic, license_url, mime, size))
        except (KeyError, ValueError, TypeError, IndexError, AttributeError):
            reject("metadata")
    vlog.event("media","Commons raw=%d eligible=%d category=%s rejected=%s",len(pages),len(result),kind,rejected)
    return result

def query_variants(query):
    # Prevent injected search operators, and progressively shorten phrases.
    words = re.findall(r"[\w-]+",query,flags=re.UNICODE)
    words = [w for w in words if w.casefold() not in {"a","an","the","of","in","with","for","and","cinematic","footage","stock","video","image","audio"}]
    if not words:return []
    candidates=[" ".join(words[:8])," ".join(words[:3])," ".join(words[:2]),words[0]]
    return list(dict.fromkeys(x[:160] for x in candidates if x))

@vlog.track('media','Commons search')
def search(query, kind):
    if kind not in KINDS or not query.strip():
        raise ValueError("Укажи запрос и категорию")
    variants=query_variants(query)
    if not variants:return []
    for attempt,phrase in enumerate(variants,1):
        vlog.event("media","Commons search attempt=%d/%d category=%s",attempt,len(variants),kind)
        params={"action":"query","generator":"search","gsrsearch":phrase+" filetype:"+KINDS[kind],
                "gsrnamespace":6,"gsrlimit":40,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata",
                "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Restrictions",
                "format":"json","formatversion":2}
        data=json.loads(fetch(API+"?"+urllib.parse.urlencode(params),"commons.wikimedia.org",4*1024*1024))
        if "error" in data:raise RuntimeError("Wikimedia: ошибка поиска")
        result=parse_results(data,kind)
        if result:return result
    return []

def lookup_commons(titles,kind):
    """Revalidate exact Wikimedia file records obtained from other indexes."""
    safe=list(dict.fromkeys(t for t in titles if isinstance(t,str) and t.startswith("File:") and 5<len(t)<=250 and "|" not in t and not any(ord(c)<32 for c in t)))[:8]
    if not safe or kind not in KINDS:return []
    params={"action":"query","titles":"|".join(safe),"prop":"imageinfo","iiprop":"url|mime|size|extmetadata",
            "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Restrictions","format":"json","formatversion":2}
    data=json.loads(fetch(API+"?"+urllib.parse.urlencode(params),"commons.wikimedia.org",4*1024*1024))
    if "error" in data:raise RuntimeError("Wikimedia: ошибка проверки файла")
    return parse_results(data,kind)

def queries(provider, model, key, brief):
    prompt = ("You are a stock-media researcher. Given the user brief, produce three short English search phrases "
              "for Wikimedia Commons: video footage, still image, and music or sound. Use only 1 to 3 concrete English words per phrase, describing subjects likely to exist in a stock library. Preserve named subjects when essential; never replace a specific character, show or game with unrelated portraits, abstract artwork or a generic synonym. Use concrete distinctive terms, not vague mood words alone. "
              "Do not invent URLs. Return only JSON with keys video, image, audio. User brief: " + brief[:4000])
    raw = ai_director.request(provider, model, key, prompt, max_tokens=500).strip()
    # Strip ordinary Markdown fences too.
    if raw.startswith(chr(96)*3):
        raw = raw.split("\n",1)[-1].rsplit(chr(96)*3,1)[0].strip()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("ИИ не вернул поисковые запросы")
    result = {}
    for kind in KINDS:
        value = data.get(kind)
        if not isinstance(value, str) or not value.strip() or len(value)>160 or "://" in value:
            raise ValueError("ИИ вернул некорректный запрос")
        result[kind] = value.strip()
    return result

def new_session():
    root = Path.home() / "VortexStudio_media" / uuid.uuid4().hex[:12]
    root.mkdir(parents=True, exist_ok=False)
    return root

@vlog.track('media','Download asset')
def download(asset, root):
    vlog.event('media','Downloading kind=%s license=%s size=%d',asset.kind,asset.license,asset.size)
    root = Path(root)
    name = re.sub(r"[^\w -]", "_", Path(asset.title.removeprefix("File:")).stem, flags=re.UNICODE).strip(" ._")[:65] or asset.kind
    dest = root / (uuid.uuid4().hex[:8] + "_" + name + EXT[asset.mime])
    try:
        from external_apis import DOWNLOAD_HOSTS
        host=urllib.parse.urlsplit(asset.url).hostname or ""
        if host not in DOWNLOAD_HOSTS | {"upload.wikimedia.org","www.artic.edu","lakeimagesweb.artic.edu"}:raise ValueError("Недопустимый CDN")
        dest.write_bytes(fetch(asset.url, host, min(LIMIT, asset.size + 1024*1024)))
        if asset.kind == "image":
            # Make a normal editable four-second clip from the still frame.
            output = dest.with_suffix(".mp4")
            run([executable("ffmpeg"),"-v","error","-loop","1","-i",str(dest),"-t","4","-r","30",
                 "-vf","scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1",
                 "-an","-c:v","libx264","-pix_fmt","yuv420p","-threads","2",str(output)])
        else:
            output = dest
        info = probe(str(output))
        if not info.get("video" if asset.kind != "audio" else "audio") or info["duration"] < .1:
            raise ValueError("Загруженный файл не является подходящим медиа")
        record = asdict(asset)
        record["local_file"] = output.name
        record["note"] = "Изображение преобразовано в 4-секундный клип" if asset.kind == "image" else "При монтаже возможны изменения"
        # Each successful import is documented separately; no key is stored.
        with (root/"SOURCES.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False)+"\n")
        with (root/"CREDITS.txt").open("a", encoding="utf-8") as f:
            f.write(f"{output.name}: {asset.title} — {asset.author}\n{asset.source}\n{asset.license} {asset.license_url}\n{record['note']}\n\n")
        vlog.event('media','Asset imported kind=%s duration=%.2fs',asset.kind,info['duration'])
        return str(output)
    except Exception:
        dest.unlink(missing_ok=True)
        if asset.kind == "image":
            dest.with_suffix(".mp4").unlink(missing_ok=True)
        raise
