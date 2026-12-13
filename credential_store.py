"""Chunk large credentials into OS keyring entries; never use plaintext files."""
import json,re,uuid

CHUNK=700
MAX_CHUNKS=512
MANIFEST="profiles.manifest"

def _manifest(backend,service):
    raw=backend.get_password(service,MANIFEST)
    if not raw:return None
    obj=json.loads(raw)
    if not isinstance(obj,dict) or not re.fullmatch(r"[a-f0-9]{32}",str(obj.get("generation",""))) or type(obj.get("count")) is not int or not 1<=obj["count"]<=MAX_CHUNKS:
        raise ValueError("Invalid credential manifest")
    return obj

def _name(gen,i):return f"profiles.{gen}.{i}"

def read(backend,service):
    old=_manifest(backend,service)
    if not old:return backend.get_password(service,"profiles")
    parts=[]
    for i in range(old["count"]):
        value=backend.get_password(service,_name(old["generation"],i))
        if not isinstance(value,str):raise ValueError("Incomplete credential store")
        parts.append(value)
    return "".join(parts)

def write(backend,service,raw):
    old=_manifest(backend,service)
    chunks=[raw[i:i+CHUNK] for i in range(0,len(raw),CHUNK)]
    if not 1<=len(chunks)<=MAX_CHUNKS:raise ValueError("Credentials too large")
    gen=uuid.uuid4().hex;written=[]
    try:
        for i,chunk in enumerate(chunks):
            name=_name(gen,i)
            backend.set_password(service,name,chunk);written.append(name)
        backend.set_password(service,MANIFEST,json.dumps({"generation":gen,"count":len(chunks)}))
    except Exception:
        for name in written:
            try:backend.delete_password(service,name)
            except Exception:pass
        raise
    if old:
        for i in range(old["count"]):
            try:backend.delete_password(service,_name(old["generation"],i))
            except Exception:pass
    try:backend.delete_password(service,"profiles")
    except Exception:pass
