"""Opt-in U fokusu fallback: verified Eurostat numbers, no AI and no scraping."""
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.request import urlopen
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Belgrade")
DATASET = "prc_hicp_minr"
API = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
       + DATASET + "?lang=en&freq=M&geo=RS&geo=EU27_2020&unit=RCH_A&coicop18=TOTAL&lastTimePeriod=6")
SOURCE = "https://ec.europa.eu/eurostat/databrowser/product/page/PRC_HICP_MINR"
DIMENSIONS = ["freq", "unit", "coicop18", "geo", "time"]
MONTHS = ("januar", "februar", "mart", "april", "maj", "jun",
          "jul", "avgust", "septembar", "oktobar", "novembar", "decembar")
BILLING_ERRORS = {"insufficient_quota", "billing_hard_limit_reached",
                  "billing_not_active", "credit_balance_exhausted"}


def fetch():
    with urlopen(API, timeout=12) as response:
        if response.geturl() != API:
            raise ValueError("Izvor je preusmeren")
        raw = response.read(131_073)
        if len(raw) > 131_072:
            raise ValueError("Odgovor je prevelik")
    return json.loads(raw, parse_float=Decimal)


def earlier(month):
    return (datetime.fromisoformat(month + "-01") - timedelta(days=1)).strftime("%Y-%m")


def display_period(month):
    return f"{MONTHS[int(month[-2:]) - 1]} {month[:4]}."


def fmt(value):
    return f"{value:.1f}".replace(".", ",")


def movement(value, compared_to):
    delta = value - compared_to
    if not delta:
        return "ista"
    return f"{'viša' if delta > 0 else 'niža'} za {fmt(abs(delta))} procentnih poena"


def make_item(payload, now, existing):
    """Reject stale, incomplete, unstable or duplicate data. No side effects."""
    if now.tzinfo is None:
        return None
    local_day = now.astimezone(TZ).date()
    month = earlier(local_day.strftime("%Y-%m"))
    previous = earlier(month)
    uid = f"podaci-hicp-{month}"
    if any(isinstance(x, dict) and x.get("id") == uid for x in existing):
        return None
    try:
        updated = datetime.fromisoformat(payload["updated"])
        if (not updated.tzinfo or updated > now or updated.astimezone(TZ).date() != local_day
                or payload["id"] != DIMENSIONS):
            return None
        dims = payload["dimension"]
        indexes = {d: dims[d]["category"]["index"] for d in DIMENSIONS}
        for d, code in {"freq": "M", "unit": "RCH_A", "coicop18": "TOTAL"}.items():
            if indexes[d] != {code: 0}:
                return None
        length = len(indexes["time"])
        if (not 2 <= length <= 6 or payload["size"] != [1, 1, 1, 2, length]
                or set(indexes["geo"]) != {"RS", "EU27_2020"}
                or sorted(indexes["geo"].values()) != [0, 1]
                or sorted(indexes["time"].values()) != list(range(length))
                or not all(re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", v) for v in indexes["time"])
                or max(indexes["time"]) != month):
            return None

        def reading(geo, period):
            key = str(indexes["geo"][geo] * length + indexes["time"][period])
            if payload.get("status", {}).get(key):
                raise ValueError("Vrednost ima oznaku kvaliteta ili privremenosti")
            value = Decimal(str(payload["value"][key]))
            if not value.is_finite() or not Decimal("-100") < value < Decimal("100"):
                raise ValueError("Neočekivana vrednost")
            return value.quantize(Decimal("0.1"))

        rs, old, eu = reading("RS", month), reading("RS", previous), reading("EU27_2020", month)
    except (ValueError, TypeError, KeyError, AttributeError, InvalidOperation):
        return None

    return {
        "id": uid, "datum": local_day.isoformat(), "objavljeno_u": now.isoformat(),
        "kategorija": "Ekonomija", "region": "Srbija", "status": "objavljeno",
        "naslov": f"Eurostat: harmonizovana inflacija u Srbiji {fmt(rs)}%, u EU {fmt(eu)}% ({display_period(month)})",
        "autor": "TRAG 24 — automatska obrada zvaničnih podataka",
        "slika": f"slike/{uid}.png",
        "tekst": [
            f"Za {display_period(month)} harmonizovana godišnja stopa inflacije iznosila je "
            f"{fmt(rs)}% u Srbiji i {fmt(eu)}% u Evropskoj uniji (27 članica), prema podacima Eurostata.",
            f"U Srbiji je stopa za prethodni mesec bila {fmt(old)}%. "
            f"Nova stopa je {movement(rs, old)} u odnosu na prethodno očitavanje i "
            f"{movement(rs, eu)} u odnosu na stopu Evropske unije.",
            "Poređenje koristi isti harmonizovani pokazatelj za Srbiju i EU. "
            "On prati promene cena u odnosu na isti mesec prethodne godine, "
            "ne razliku u nivou cena između Srbije i EU niti promenu računa svakog domaćinstva.",
            "TRAG 24 je izračunao razlike u procentnim poenima oduzimanjem stopa iz tabele Eurostata. "
            "Pregled je sastavljen automatski, bez generativne veštačke inteligencije.",
        ],
        "izvori": [SOURCE],
    }
