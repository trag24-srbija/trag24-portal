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

# Regular news can admit unmodified, low-risk reports from original sources.
# Analysis intake and other callers retain the stricter default.
_CHRONICLE_SERVICE = re.compile(
    r"\b(?:preventivn\w*\s+(?:akcij\w*|kontrol\w*)|"
    r"bezbednost\w*\s+(?:(?:u|na)\s+)?saobracaj\w*|"
    r"(?:apel\w*|upozor\w*|savet\w*)\s+(?:mup\w*|policij\w*|vozac\w*|vatrogasc\w*)|"
    r"(?:mup|saobracajna policija)\s*[:–-]\s*(?:apel\w*|upozor\w*|savet\w*)|"
    r"(?:obustav\w*|izmen\w*|normaliz\w*|uspostav\w*)\s+(?:(?:rezim\w*|redovn\w*)\s+)?saobracaj\w*|"
    r"(?:obilazn\w*|alternativn\w*)\s+(?:pravac|rut\w*)|"
    r"ne\s+palit\w*\s+(?:vatru|strnjik\w*)|"
    r"(?:kontrolisano|plansko)\s+paljenj\w*)\b"
)
_CHRONICLE_FIRE = re.compile(r"\b(?:pozar\w*|vatrogasc\w*|izgore\w*)\b")
_CHRONICLE_COLLISION = re.compile(r"\b(?:udes\w*|sudar\w*|saobracajn\w*\s+(?:nesrec\w*|nezgod\w*))\b")
_TRAFFIC_ACCIDENT = re.compile(r"\bsaobracajn\w*\s+nesrec\w*\b")
_NO_INJURIES = re.compile(r"\b(?:bez povredjen\w*|nema povredjen\w*|nije bilo povredjen\w*)\b")
_CHRONICLE_MORE_RISK = re.compile(
    r"\b(?:det[ei]\w*|uceni[kc]\w*|skol\w*|tinejdz\w*|"
    r"nestal\w*|nestan\w*|poginu\w*|premin\w*|strada\w*|smrt\w*|"
    r"samoub\w*|nasil\w*|pucnj\w*|puca\w*|bomb\w*|eksploz\w*|"
    r"haps\w*|krivic\w*|krivc\w*|kradj\w*|proval\w*|optuz\w*|presud\w*|"
    r"istrag\w*|istraz\w*|tuzil\w*|evaku\w*|jeziv\w*|stravic\w*|uznemiruj\w*)\b"
)
_INJURY = re.compile(r"\b(?:povred\w*|ozljed\w*|ranjen\w*|zbrinut\w*)\b")

def hold_news(item, *, allow_service_chronicle=False):
    checks = ("title", "source_title", "summary")
    terms = [_normalized(item.get(key)) for key in checks]
    high_risk = any(_HIGH.search(term) for term in terms)
    if str(item.get("id", "")) in _KNOWN:
        return True
    if item.get("category") not in {"Hronika", "Hapšenja i istrage"} and not _crime_path(item.get("source_url")):
        return high_risk
    if not allow_service_chronicle or item.get("category") != "Hronika":
        return True
    title = item.get("title") or ""
    if (item.get("verification_status") != "preneto_iz_izvora"
            or (item.get("source_title") or title) != title
            or not item.get("source") or not str(item.get("source_url") or "").startswith("https://")):
        return True
    normalized_title = terms[0]
    collision = bool(_CHRONICLE_COLLISION.search(normalized_title))
    safe_collision = collision and bool(_NO_INJURIES.search(normalized_title))
    if high_risk and (not safe_collision or any(_HIGH.search(_TRAFFIC_ACCIDENT.sub("", term)) for term in terms)):
        return True
    if re.search(r"\b(?:nije|nisu|nepotvrdjeno|navodno)\s+(?:bio\s+|bilo\s+)?bez\s+povredjen\w*", normalized_title):
        return True
    if any(_CHRONICLE_MORE_RISK.search(term) or _INJURY.search(_NO_INJURIES.sub("", term)) for term in terms):
        return True
    if collision:
        return not safe_collision
    if _CHRONICLE_FIRE.search(normalized_title):
        return not bool(_NO_INJURIES.search(normalized_title))
    return not bool(_CHRONICLE_SERVICE.search(normalized_title))

def hold_analysis(item):
    sources = item.get("izvori")
    return (item.get("kategorija") == "Hronika"
            or (isinstance(sources, list) and any(_crime_path(url) for url in sources))
            or hold_text(item.get("naslov"))
            or hold_text(item.get("tekst")))
