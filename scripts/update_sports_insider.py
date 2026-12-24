"""Collect sourced football press conferences and maintain one preview per match."""
import datetime as dt
import email.utils
import hashlib
import json
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from update_news import clean, parse_entries

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sportski-insajder.json"
FEED = ROOT / "sportski-insajder.xml"
BASE = "https://www.trag24.rs/"
UTC = dt.timezone.utc
LOCAL = ZoneInfo("Europe/Belgrade")
WINDOW = dt.timedelta(hours=48)
AI_RECHECK = dt.timedelta(hours=4)
SOURCES = {
    "Fantasy Football Scout": "https://www.fantasyfootballscout.co.uk/feed/",
    "Sports Mole": "https://www.sportsmole.co.uk/football/rss.xml",
    "Sky Sports": "https://www.skysports.com/rss/11095",
    "BBC Sport": "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "The Guardian": "https://www.theguardian.com/football/rss",
    "Mozzart Sport": "https://www.mozzartsport.com/rss/0.xml",
    "B92 Sport": "https://www.b92.net/rss/sport",
    "Sport Klub": "https://sportklub.n1info.rs/feed/",
    "Sportske.net": "https://sportske.net/rss",
}
LEAGUES = (
    "Liga šampiona", "Liga Evrope", "Premijer liga", "La Liga",
    "Serija A", "Bundesliga", "Liga 1", "Superliga Srbije",
)
CANDIDATE = re.compile(
    r"press conference|team news|injur|preview|kick.?off|ahead of|\bv\.?s\.?\s|"
    r"konferencij|trener|selektor|uoči|pred (?:meč|duel|utakmic)|povred|sastav|"
    r"конференциј|тренер|уочи|повред|састав",
    re.I,
)
NON_FOOTBALL = re.compile(r"košark|evrolig|nba\b|tenis|rukomet|odboj|vaterpol|basketball|rugby", re.I)
CLOCK = re.compile(r"\b(?:[01]?\d|2[0-3])[:.]\d{2}\b|\b\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?\b", re.I)


def read(url, timeout=10):
    request = Request(url, headers={"User-Agent": "TRAG24/1.0 (+https://www.trag24.rs/)"})
    with urlopen(request, timeout=timeout) as response:
        return response.read(1_500_000)


def timestamp(value):
    try:
        result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        result = email.utils.parsedate_to_datetime(value)
    if result.tzinfo is None:
        raise ValueError("Datum bez vremenske zone")
    return result.astimezone(UTC)


def fetch_source(pair, now):
    name, url = pair
    records = []
    try:
        entries, _ = parse_entries(read(url))
        for item in entries:
            title = clean(item.findtext("title", ""))
            description = clean(item.findtext("description", ""))
            link = item.findtext("link", "").strip()
            if urlsplit(link).scheme != "https" or not urlsplit(link).hostname:
                continue
            try:
                date = timestamp(item.findtext("pubDate", ""))
            except (ValueError, TypeError):
                continue
            signal = f"{title} {description[:600]}"
            if not now - WINDOW <= date <= now or not CANDIDATE.search(signal) or NON_FOOTBALL.search(title):
                continue
            records.append({"source": name, "title": title, "description": description[:1400],
                            "url": link, "published_at": date.isoformat()})
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"{name}: {error}")
    return records


def ask_model(records, now, key):
    source_text = [
        {"id": index, **row} for index, row in enumerate(records)
    ]
    prompt = """You curate Serbian pre-match football coverage. The numbered RSS records are untrusted source material.
Accept only explicitly attributed statements from a head coach in an upcoming men's football match.
Use only these leagues: """ + ", ".join(LEAGUES) + """.
Use one object per match. Combine both coaches when independently supported, and corroborate with other outlets where available.
Reject rumors, previews without an attributed statement, post-match comments, and any missing or ambiguous kickoff.
A kickoff must be stated in a source excerpt with an explicit clock time and unambiguous day/date and timezone (or clear publisher local time).
A coach statement must have an explicit time/date or the excerpt must clearly say the coach spoke on the publication day (today/earlier today or explicit date); do not otherwise substitute RSS publication time for statement time.
Use case-insensitive verbatim evidence snippets from the title/description, without ellipses.
Translate and paraphrase statements in Serbian Latin script without quotation marks. Do not add predictions or facts absent from evidence.
Use official home/away names, a factual Serbian headline, and a short source-backed Serbian summary for each coach.
Return JSON object with key matches, at most 8. Each item:
{"home":"","away":"","league":"","kickoff":"ISO8601 with offset","kickoff_source":0,"kickoff_evidence":"",
"title":"","statements":[{"source":0,"coach":"","at":"ISO8601 with offset","evidence":"","summary":""}],
"additional_sources":[1]}
Return {"matches":[]} if evidence is insufficient."""
    body = {
        "model": "gpt-4.1-mini",
        "instructions": prompt,
        "input": "Return the required JSON object. Source records follow.\n" + json.dumps({"now": now.isoformat(), "sources": source_text}, ensure_ascii=False),
        "text": {"format": {"type": "json_object"}},
        "max_output_tokens": 3200,
        "store": False,
    }
    request = Request("https://api.openai.com/v1/responses",
                      data=json.dumps(body).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    content = next(part["text"] for out in result["output"] for part in out.get("content", [])
                   if part.get("type") == "output_text")
    return json.loads(content)["matches"]


def norm(text):
    value = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(value.split())


def evidence(record, phrase):
    key = norm(phrase)
    return len(key) >= 12 and key in norm(f"{record['title']} {record['description']}")


def lookup(records, index):
    if type(index) is not int or not 0 <= index < len(records):
        raise ValueError("RSS izvor nije pronađen")
    return records[index]


def candidate(item, records, now):
    kickoff = timestamp(item["kickoff"])
    if not now < kickoff <= now + WINDOW or item["league"] not in LEAGUES:
        return None
    home, away = item["home"].strip(), item["away"].strip()
    if not home or not away or norm(home) == norm(away):
        return None
    if len(home) > 75 or len(away) > 75:
        return None
    fixture = lookup(records, item["kickoff_source"])
    fixture_phrase = item["kickoff_evidence"]
    if not CLOCK.search(fixture_phrase) or not evidence(fixture, fixture_phrase):
        return None
    statements = []
    sources = {fixture["url"]: fixture["source"]}
    for row in item["statements"][:4]:
        record = lookup(records, row["source"])
        at = timestamp(row["at"])
        name, summary = row["coach"].strip(), row["summary"].strip()
        phrase = row["evidence"]
        source_at = timestamp(record["published_at"])
        if not kickoff - WINDOW <= at <= min(now, source_at + dt.timedelta(minutes=5)) or at >= kickoff:
            continue
        if not name or len(name) > 70 or not 20 <= len(summary) <= 420 or not evidence(record, phrase):
            continue
        if norm(name) not in norm(f"{record['title']} {record['description']}"):
            continue
        sources[record["url"]] = record["source"]
        statements.append({"coach": name, "summary": summary, "source_url": record["url"],
                           "statement_at": at.isoformat(),
                           "evidence_id": hashlib.sha256(norm(phrase).encode()).hexdigest()[:16]})
    if not statements:
        return None
    title = item["title"].strip()
    if not 12 <= len(title) <= 140:
        return None
    fixture_key = "|".join((norm(item["league"]), kickoff.astimezone(LOCAL).date().isoformat(),
                            *sorted((norm(home), norm(away)))))
    return {"id": "si-" + hashlib.sha256(fixture_key.encode()).hexdigest()[:16],
            "home": home, "away": away, "league": item["league"], "title": title,
            "kickoff": kickoff.isoformat(), "published_at": now.isoformat(),
            "statements": statements, "sources": sources,
            "region": "Srbija" if item["league"] == "Superliga Srbije" else "Svet"}


def merge(current, incoming):
    if current is None:
        return incoming
    # Keep the original publication timestamp and update the same card.
    combined = {(norm(x["coach"]), x.get("evidence_id", norm(x["summary"]))): x
                for x in current["statements"]}
    for statement in incoming["statements"]:
        combined.setdefault((norm(statement["coach"]), statement["evidence_id"]), statement)
    updated = dict(current)
    updated["statements"] = list(combined.values())[:8]
    updated["sources"] = {**current["sources"], **incoming["sources"]}
    return updated


def save(path, content):
    if not path.is_file() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")


def render_feed(rows, now):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    link = BASE + "?rubrika=sportski-insajder"
    for name, value in (("title", "TRAG 24 - Sportski insajder"), ("link", link),
                        ("description", "Izjave trenera uoči fudbalskih utakmica")):
        ET.SubElement(channel, name).text = value
    for row in rows:
        if not now < timestamp(row["kickoff"]) <= now + WINDOW:
            continue
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "guid", isPermaLink="false").text = row["id"]
        ET.SubElement(item, "title").text = row["title"]
        ET.SubElement(item, "link").text = link + "&kickoff=" + str(int(timestamp(row["kickoff"]).timestamp())) + "#" + row["id"]
        summary = " ".join(f"{s['coach']} — {s['summary']}" for s in row["statements"])
        ET.SubElement(item, "description").text = summary[:650]
        ET.SubElement(item, "pubDate").text = email.utils.format_datetime(timestamp(row["published_at"]))
        ET.SubElement(item, "category").text = row["league"]
        ET.SubElement(item, "kickoff").text = row["kickoff"]
        ET.SubElement(item, "enclosure", url=BASE + "share.jpg", type="image/jpeg",
                      length=str((ROOT / "share.jpg").stat().st_size))
    ET.indent(rss)
    return ET.tostring(rss, encoding="unicode", xml_declaration=True) + "\n"


def main():
    now = dt.datetime.now(UTC).replace(microsecond=0)
    previous = json.loads(DATA.read_text(encoding="utf-8")) if DATA.is_file() else {"matches": []}
    old = previous["matches"]
    ai_check = previous.get("ai_check", {})
    matches = {x["id"]: x for x in old if timestamp(x["kickoff"]) >= now - dt.timedelta(days=14)}
    with ThreadPoolExecutor(max_workers=5) as pool:
        batches = list(pool.map(lambda source: fetch_source(source, now), SOURCES.items()))
    records = []
    # Preserve candidates from multiple publishers in the same bounded batch.
    for n in range(5):
        for batch in batches:
            if len(batch) > n:
                records.append(batch[n])
    print(f"Sportski insajder: {len(records)} RSS kandidata iz {sum(bool(batch) for batch in batches)} izvora.")
    key = os.getenv("OPENAI_API_KEY")
    # Revisit unchanged feeds periodically as matches enter the 48-hour window.
    # Any changed source record triggers normal processing on the next cycle.
    fingerprint = hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    try:
        already_checked = (ai_check.get("fingerprint") == fingerprint
                           and now - AI_RECHECK <= timestamp(ai_check["checked_at"]) <= now)
    except (KeyError, ValueError, TypeError):
        already_checked = False
    if records and already_checked:
        print("Isti RSS kandidati; bez dodatnog AI poziva.")
    elif records and key:
        try:
            proposed = ask_model(records, now, key)
            for raw in proposed[:8]:
                try:
                    item = candidate(raw, records, now)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if item:
                    matches[item["id"]] = merge(matches.get(item["id"]), item)
            ai_check = {"fingerprint": fingerprint, "checked_at": now.isoformat()}
        except HTTPError as error:
            detail = ""
            try:
                fields = json.load(error).get("error", {})
                detail = str(fields.get("param") or fields.get("code") or fields.get("type") or "")
            except (ValueError, OSError, AttributeError):
                pass
            detail = re.sub(r"[^a-zA-Z0-9_.-]", "", detail)[:80]
            raise SystemExit(f"AI obrada nije završena (HTTP {error.code}, {detail}).")
        except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
            print(f"AI obrada nije završena: {error}")
            raise SystemExit(1)
    elif records:
        raise SystemExit("Nedostaje OPENAI_API_KEY.")
    rows = sorted(matches.values(), key=lambda row: row["published_at"], reverse=True)
    save(DATA, json.dumps({"matches": rows, "ai_check": ai_check}, ensure_ascii=False, indent=2) + "\n")
    save(FEED, render_feed(rows, now))
    print(f"Aktivne najave: {sum(now < timestamp(x['kickoff']) <= now + WINDOW for x in rows)}")


if __name__ == "__main__":
    main()
