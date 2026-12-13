"""Conservative relevance gate for automatic stock selection."""
import re
from pathlib import Path

# Named franchise requests need actual source footage, not generic stock substitutes.
FANDOM=re.compile(r"\b(?:morty|морти|rick\s+(?:and|&)\s+morty|рик\s+и\s+морти|minecraft|майнкрафт[а-я]*|майнкрафт|murder\s+drones|дрон[а-я]*[- ]убийц[а-я]*|evil\s+morty)\b",re.I)
STOP={"a","an","the","of","and","in","on","for","with","stock","cinematic","footage","video","image","audio","photo","picture","clip","file","jpg","jpeg","png","mp4","webm","ogg","mp3","background"}
def requires_original(brief):
    return bool(FANDOM.search(brief))

def tokens(s):
    words=re.findall(r"[^\W_]+",s.casefold(),flags=re.UNICODE)
    return {w for w in words if len(w)>=3 and w not in STOP and not w.isdecimal()}

def relevant(query,title):
    wanted=tokens(query)
    got=tokens(Path(title).name)
    if not wanted:return False
    # Deliberately fail closed: every meaningful word must occur in the title.
    # This is a conservative lexical filter, not semantic or visual recognition.
    return wanted.issubset(got)
