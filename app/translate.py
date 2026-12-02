"""Тарҷумаи тоҷикӣ -> русӣ тавассути хидмати ройгони MyMemory (интернет лозим аст)."""
import json, ssl, urllib.parse, urllib.request

URL = "https://api.mymemory.translated.net/get"

def _context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()

def _request(piece):
    q = urllib.parse.urlencode({"q": piece, "langpair": "tg|ru"})
    with urllib.request.urlopen(URL + "?" + q, timeout=6, context=_context()) as r:
        return json.loads(r.read(100_000))

def to_russian(text):
    """Тарҷума ё None, агар хидмат дастнорас бошад. Хидмат то 500 байт қабул мекунад."""
    pieces, current = [], ""
    for part in text.split(", "):
        joined = f"{current}, {part}" if current else part
        if len(joined.encode()) > 450 and current:
            pieces.append(current)
            current = part
        else:
            current = joined
    pieces.append(current)
    try:
        out = []
        for piece in pieces:
            d = _request(piece)
            result = str(d["responseData"]["translatedText"]).strip()
            if int(d["responseStatus"]) != 200 or not result:
                return None
            out.append(result)
        return ", ".join(out)
    except Exception:
        return None
