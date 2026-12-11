"""Conservative hold for automatic outputs; not a substitute for a human review."""
import re
import unicodedata
from urllib.parse import unquote, urlparse

# Used only for matching; published text is never transliterated by this module.
_CYR = dict(zip(
    map(ord, "абвгдђежзијклљмнњопрстћуфхцчџш"),
    ("a","b","v","g","d","dj","e","z","z","i","j","k","l","lj","m","n","nj","o","p","r","s","t","c","u","f","h","c","c","dz","s"),
))
_HIGH = re.compile(
    r"\b(?:malolet\w*|maloljet\w*|devojcic\w*|djevojcic\w*|decak\w*|djecak\w*|beba|bebe|novorodjenc\w*|"
    r"uhaps\w*|osumnjic\w*|optuzen\w*|optuznic\w*|nepravosnaz\w*|pritvor\w*|"
    r"ubist\w*|ubij\w*|izbo|izboden\w*|silov\w*|zlostavlj\w*|pedofil\w*|"
    r"pljack\w*|saobracajn\w*\s+nesrec\w*|hospitaliz\w*|septick\w*|"
    r"(?:smrt|nasilj\w*|zdravlj\w*)\s+(?:nad\s+)?(?:detet\w*|dece|djece|decom|ucenik\w*)|"
    r"\d{1,2}\s*(?:[-–]\s*)?godisnj\w*\s+(?:dete|devojcic\w*|decak\w*))\b"
)
# The known mistransformed headline stays out even if the category changes.
_KNOWN = {"84e82739aef03609522c"}

def _normalized(value):
    s = str(value or "").casefold().translate(_CYR).replace("đ", "dj")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

def hold_text(value):
    return bool(_HIGH.search(_normalized(value)))

def _crime_path(url):
    try:
        path = unquote(urlparse(str(url or "")).path)
    except ValueError:
        return False
    return any(_normalized(part) in {"hronika", "crna-hronika"} for part in path.split("/") if part)

def hold_news(item):
    return (str(item.get("id", "")) in _KNOWN
            or item.get("category") in {"Hronika", "Hapšenja i istrage"}
            or _crime_path(item.get("source_url"))
            or any(hold_text(item.get(key)) for key in ("title", "source_title", "summary")))

def hold_analysis(item):
    sources = item.get("izvori")
    return (item.get("kategorija") == "Hronika"
            or (isinstance(sources, list) and any(_crime_path(url) for url in sources))
            or hold_text(item.get("naslov"))
            or hold_text(item.get("tekst")))
