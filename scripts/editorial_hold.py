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

# In regular news, re-open only service information and clearly non-injury fire reports.
# Analysis intake and all other callers retain the stricter default.
_CHRONICLE_SERVICE = re.compile(
    r"\b(?:preventivn\w*\s+(?:akcij\w*|kontrol\w*)|"
    r"bezbednost\w*\s+(?:(?:u|na)\s+)?saobracaj\w*|"
    r"(?:apel\w*|upozor\w*|savet\w*)\s+(?:mup\w*|policij\w*|vozac\w*|vatrogasc\w*)|"
    r"ne\s+palit\w*\s+(?:vatru|strnjik\w*)|"
    r"(?:kontrolisano|plansko)\s+paljenj\w*)\b"
)
_CHRONICLE_FIRE = re.compile(r"\b(?:pozar\w*|vatrogasc\w*|izgore\w*)\b")
_NO_INJURIES = re.compile(r"\b(?:bez povredjen\w*|nema povredjen\w*|nije bilo povredjen\w*)\b")
_CHRONICLE_MORE_RISK = re.compile(
    r"\b(?:det[ei]\w*|uceni[kc]\w*|skol\w*|tinejdz\w*|"
    r"nestal\w*|nestan\w*|poginu\w*|premin\w*|strada\w*|smrt\w*|ranjen\w*|"
    r"samoub\w*|nasil\w*|pucnj\w*|puca\w*|bomb\w*|eksploz\w*|"
    r"haps\w*|krivic\w*|krivc\w*|kradj\w*|proval\w*|optuz\w*|presud\w*|"
    r"istrag\w*|istraz\w*|tuzil\w*)\b"
)

def hold_news(item, *, allow_service_chronicle=False):
    checks = ("title", "source_title", "summary")
    if str(item.get("id", "")) in _KNOWN or any(hold_text(item.get(key)) for key in checks):
        return True
    if item.get("category") not in {"Hronika", "Hapšenja i istrage"} and not _crime_path(item.get("source_url")):
        return False
    if not allow_service_chronicle or item.get("category") != "Hronika":
        return True
    title = item.get("title") or ""
    if (item.get("verification_status") != "preneto_iz_izvora"
            or (item.get("source_title") or title) != title
            or not item.get("source") or not str(item.get("source_url") or "").startswith("https://")):
        return True
    if any(_CHRONICLE_MORE_RISK.search(_normalized(item.get(key))) for key in checks):
        return True
    title = _normalized(title)
    if re.search(r"\b(?:povred\w*|ozljed\w*)\b", _NO_INJURIES.sub("", title)):
        return True
    return not (_CHRONICLE_SERVICE.search(title)
                or (_CHRONICLE_FIRE.search(title) and _NO_INJURIES.search(title)))

def hold_analysis(item):
    sources = item.get("izvori")
    return (item.get("kategorija") == "Hronika"
            or (isinstance(sources, list) and any(_crime_path(url) for url in sources))
            or hold_text(item.get("naslov"))
            or hold_text(item.get("tekst")))
