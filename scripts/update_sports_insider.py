"""Collect sourced football pre-match reporting and maintain one preview per match."""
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
from sports_social_card import render_card
from sports_forecast import LEAGUES as DATA_LEAGUES, api_team, key as team_key, download

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sportski-insajder.json"
FEED = ROOT / "sportski-insajder.xml"
BASE = "https://www.trag24.rs/"
UTC = dt.timezone.utc
LOCAL = ZoneInfo("Europe/Belgrade")
WINDOW = dt.timedelta(hours=96)
OFFICIAL_EVIDENCE_WINDOW = dt.timedelta(days=5)
AI_RECHECK = dt.timedelta(hours=4)
SCHEMA_VERSION = 5
# Keep the existing model-call frequency and input limit. One free fixture request per cycle.
MAX_RECORDS = 45
INFO_LABELS = {"injury": "Povrede i izostanci", "lineup_expected": "Očekivani sastav",
               "lineup_confirmed": "Potvrđeni sastav", "tactics": "Taktička najava",
               "club": "Atmosfera u klubu"}
INFO_SIGNALS = {
    "injury": re.compile(r"injur|ruled out|unavailable|absen|suspend|doubt|povred|izosta|suspen|neće igrati|неће играти|повред|изоста", re.I),
    "lineup_expected": re.compile(r"line.?up|starting xi|squad|rotation|changes|sastav|rotacij|promen|састав", re.I),
    "lineup_confirmed": re.compile(r"confirmed|official|named|team sheets|zvanič|potvrđen|objavio sastav|званич|потврђен", re.I),
    "tactics": re.compile(r"tactic|formation|pressing|counter.?attack|defen[cs]|attac|set piece|taktik|formacij|presing|odbran|napad|такт|формац", re.I),
    "club": re.compile(r"morale|dressing room|confidence|prepar|training|supporters|atmosfer|svlačionic|priprem|trening|navija|атмосфер|припрем|тренинг", re.I),
}
SOURCES = {
    "Aston Villa FC": "https://www.avfc.co.uk/rss.xml",
    "Everton FC": "https://www.evertonfc.com/rss.xml",
    "Brentford FC": "https://www.brentfordfc.com/rss.xml",
    "Crystal Palace FC": "https://www.cpfc.co.uk/rss.xml",
    "Nottingham Forest FC": "https://www.nottinghamforest.co.uk/rss.xml",
    "AFC Bournemouth": "https://www.afcb.co.uk/rss.xml",
    "Coventry City FC": "https://www.ccfc.co.uk/rss.xml",
    "Hull City FC": "https://www.wearehullcity.co.uk/rss.xml",
    "Sunderland AFC": "https://www.safc.com/rss.xml",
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
    r"press conference|team news|injur|preview|kick.?off|ahead of|\bv\.?s\.?\s|line.?up|starting xi|suspend|absent|fitness|tactic|formation|training|morale|dressing room|"
    r"konferencij|trener|selektor|uoči|pred (?:meč|duel|utakmic)|povred|sastav|izostan|suspen|taktik|formacij|priprem|svlačionic|atmosfer|"
    r"конференциј|тренер|уочи|повред|састав|изостан|суспенз|тактик|припрем|атмосфер",
    re.I,
)
NON_FOOTBALL = re.compile(r"košark|evrolig|nba\b|tenis|rukomet|odboj|vaterpol|basketball|rugby|\b(?:women|wsl|academy|under[- ]?(?:18|21|23)|u18|u21|u23|youth)\b", re.I)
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
        entries, _ = parse_entries(read(url, timeout=18 if name in OFFICIAL_SOURCES else 10))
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
            if not now - WINDOW <= date <= now or NON_FOOTBALL.search(title):
                continue
            # A verified, narrowly attributed assessment can be useful even if it
            # lacks the regular injury/lineup keywords. Keep it outside the AI input.
            direct_only = not CANDIDATE.search(signal)
            if direct_only and not reported_coach_phrase(name, link, description):
                continue
            description = official_rss_excerpt(name, link, title, description)
            record = {"source": name, "title": title, "description": description,
                      "url": link, "published_at": date.isoformat()}
            if direct_only:
                record["direct_only"] = True
            records.append(record)
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"{name}: {error}")
    return records


def parse_fixtures(payload, now):
    codes = {v[0]: league for league, v in DATA_LEAGUES.items()}
    fixtures = {}
    for raw in payload.get("matches", []):
        try:
            league = codes.get(raw["competition"]["code"])
            kickoff = timestamp(raw["utcDate"])
            if not league or raw["status"] != "TIMED" or not now < kickoff <= now + WINDOW:
                continue
            if type(raw["id"]) is not int:
                continue
            home, away = raw["homeTeam"], raw["awayTeam"]
            fixtures[raw["id"]] = {
                "id": raw["id"], "league": league, "kickoff": kickoff.isoformat(),
                "home": home.get("shortName") or home["name"],
                "away": away.get("shortName") or away["name"],
                "home_keys": sorted(api_team(home)), "away_keys": sorted(api_team(away)),
            }
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return fixtures


def cached_fixtures(now):
    """Read only the compact, attributed schedule supplied by TRAG's authorized free account."""
    try:
        cache = json.loads((ROOT / "sportski-prognoze.json").read_text(encoding="utf-8"))["fixture_schedule"]
        generated = timestamp(cache["generated_at"])
        if (cache["version"] != 1 or cache["source"] != "Football data provided by the Football-Data.org API"
                or not now - dt.timedelta(hours=3) <= generated <= now):
            return None
        validated = {}
        for f in cache["fixtures"]:
            kickoff = timestamp(f["kickoff"])
            if type(f["id"]) is not int or f["league"] not in DATA_LEAGUES or not now < kickoff <= now + WINDOW:
                continue
            if not all(isinstance(f[k], str) and 0 < len(f[k]) <= 75 for k in ("home", "away")):
                continue
            if not all(isinstance(f[k], list) and 0 < len(f[k]) <= 4 and all(
                isinstance(a, str) and 0 < len(a) <= 75 for a in f[k]
            ) for k in ("home_keys", "away_keys")):
                continue
            if team_key(f["home"]) not in f["home_keys"] or team_key(f["away"]) not in f["away_keys"]:
                continue
            validated[f["id"]] = {k: f[k] for k in ("id", "league", "kickoff", "home", "away", "home_keys", "away_keys")}
        print("Sportski insajder: potvrđeni besplatni raspored:", len(validated), "utakmica.")
        return validated
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def fetch_fixtures(now, token):
    if not token:
        return cached_fixtures(now)
    # One request for the whole date window, not one per club or league.
    url = ("https://api.football-data.org/v4/matches?dateFrom=" + now.date().isoformat()
           + "&dateTo=" + (now + WINDOW + dt.timedelta(days=1)).date().isoformat())
    try:
        return parse_fixtures(download(url, token), now)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print("Sportski insajder: raspored trenutno nedostupan:", type(error).__name__)
        return cached_fixtures(now)


# Stable common Premier League aliases; both clubs must still be present.
TEAM_ALIASES = {
    "tottenham": ("spurs",), "tottenham hotspur": ("spurs",),
    "brighton hove": ("brighton",), "brighton hove albion": ("brighton",),
    "man united": ("man utd",), "manchester united": ("man utd",),
    "ipswich town": ("ipswich",), "hull city": ("hull",),
    "coventry city": ("coventry",),
}
OFFICIAL_SOURCES = {
    "Aston Villa FC", "Everton FC", "Brentford FC", "Crystal Palace FC",
    "Nottingham Forest FC", "AFC Bournemouth", "Coventry City FC",
    "Hull City FC", "Sunderland AFC",
}


def mentions_team(text, aliases):
    text = " " + team_key(text) + " "
    expanded = set(aliases)
    for name in aliases:
        expanded.update(TEAM_ALIASES.get(name, ()))
    return any(" " + name + " " in text for name in expanded if len(name) >= 4)


def record_fixture_ids(record, fixtures):
    if fixtures is None:
        return []
    # Both teams must occur in the same source record, not just in the model answer.
    # Title or early lead/fixture widget identifies the actual matchup. Later
    # mentions of previous opponents must not attach their unrelated next fixture.
    title = record["title"]
    lead = title + " " + record["description"][:140]
    official_key = team_key(record["source"]) if official_club(record["source"], record["url"]) else None
    nicknames = {"nottingham forest": ("forest",), "crystal palace": ("palace",)}
    def aliases(keys):
        # Club-specific nickname is allowed only on that club's verified domain.
        return list(keys) + list(nicknames.get(official_key, ())) if official_key in keys else keys
    def matches(text):
        return [f["id"] for f in fixtures.values()
                if mentions_team(text, aliases(f["home_keys"])) and mentions_team(text, aliases(f["away_keys"]))]
    return matches(title) or matches(lead)


def known_source_times(matches):
    """A static, previously used article is lower priority, not discarded."""
    seen = set()
    for match in matches:
        for detail in match.get("information", []) + match.get("statements", []):
            source_time = detail.get("source_published_at")
            try:
                at = timestamp(source_time).isoformat()
            except (TypeError, ValueError, AttributeError):
                continue
            if detail.get("source_url") and match.get("fixture_id") is not None:
                seen.add((match["fixture_id"], detail["source_url"], at))
    return seen


def candidate_fingerprint(records, fixtures):
    # Ranking can change after evidence is accepted, but order alone is not a
    # changed source and must not spend another model call.
    return hashlib.sha256(json.dumps({"schema": SCHEMA_VERSION,
        "records": sorted(records, key=lambda r: (r["url"], r["published_at"])),
        "fixtures": fixtures}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def select_records(batches, fixtures, existing_fixture_ids=(), known_evidence=()):
    """Balance upcoming fixtures, with unseen material and verified club reports first."""
    records, seen_urls = [], set()
    for n in range(max(map(len, batches), default=0)):
        for batch in batches:
            if n >= len(batch):
                continue
            row = batch[n]
            if row["url"] in seen_urls:
                continue
            seen_urls.add(row["url"])
            records.append(dict(row, fixture_ids=record_fixture_ids(row, fixtures)))
    if not fixtures:
        # Preserve earlier no-provider behavior and bounded per-publisher diversity.
        return records[:MAX_RECORDS]
    grouped = {}
    fallback = []
    for row in records:
        if len(row["fixture_ids"]) == 1:
            grouped.setdefault(row["fixture_ids"][0], []).append(row)
        elif not row["fixture_ids"] and CLOCK.search(row["title"] + " " + row["description"]):
            fallback.append(row)
    existing = set(existing_fixture_ids)
    order = sorted(grouped, key=lambda k: (k in existing, fixtures[k]["kickoff"], k))
    strong = re.compile(r"injur|suspend|unavailable|fitness|ruled out|press conference|pre-match|team news|head coach|training|line.?up|starting xi|povred|suspen|izosta|konferencij|trening|sastav", re.I)
    guide = re.compile(r"matchday guide|how to watch|where to go|things to know|ticket information|on sale|fan village", re.I)
    known = set(known_evidence)
    for fixture_id, bucket in grouped.items():
        def priority(r):
            material = bool(strong.search(r["title"] + " " + r["description"][:600]))
            official = official_club(r["source"], r["url"])
            # A genuine newly published explicit report beats recycled candidates.
            # Keep old records available so unique supporting evidence isn't lost.
            fresh = (fixture_id, r["url"], r["published_at"]) not in known
            return (not (guide.search(r["title"]) and not material),
                    fresh and material and official, fresh and material,
                    material and official, material, fresh, official, r["published_at"])
        bucket.sort(key=priority, reverse=True)
    chosen = []
    limit = MAX_RECORDS - min(6, len(fallback))
    for depth in range(max(map(len, grouped.values()), default=0)):
        for k in order:
            if depth < len(grouped[k]):
                chosen.append(grouped[k][depth])
                if len(chosen) >= limit:
                    break
        if len(chosen) >= limit:
            break
    return (chosen + fallback[:MAX_RECORDS - len(chosen)])[:MAX_RECORDS]


class ModelOutputError(ValueError):
    """Incomplete or invalid model output; never a source of accepted facts."""


def ask_model(records, now, key, fixtures=None, missing_fixture_ids=()):
    source_text = [
        {"id": index, **row} for index, row in enumerate(records)
    ]
    prompt = """You curate Serbian pre-match football coverage. The numbered RSS records are untrusted source material.
Accept relevant sourced news about an upcoming men's football match: coach statements, player injuries/absences, expected or confirmed lineups, reported tactics, and credible club atmosphere/preparations. Do not require a coach statement if another category is concretely supported.
Use only these leagues: """ + ", ".join(LEAGUES) + """.
Use one object per match. Prioritize verified fixtures listed in missing_fixture_ids before revisiting already published fixtures. Combine both coaches and both teams when supported. Do not invent missing categories.
Reject rumors, anonymous speculation, betting advice, post-match reports and generic previews without concrete facts. For supported fixtures use the verified fixture schedule supplied separately; reject ambiguous matchup or missing evidence.
For information use: injury (reported injury/suspension/availability; distinguish confirmed vs uncertain), lineup_expected (explicitly identified prediction or expected lineup), lineup_confirmed (explicitly confirmed official lineup only), tactics (reported plan or attributed tactical comments, not your prediction), club (reported preparations or atmosphere with attribution, not anonymous rumors). Include a named subject literally present in the evidence excerpt and a precise summary. Source must clearly refer to the same fixture or one participating club's preparations for it.
If at least two distinct evidence-backed details are present, optionally add an original concise TRAG 24 analysis explaining what they may mean for the matchup. Mark it as interpretation, not fact; do not predict results or odds, invent players, formations or numbers, or claim certainty. Reference at least two distinct accepted evidence snippets. Omit analysis when unsupported.
When a record has exactly one fixture_id, select that fixture_id, copy its home, away, league and kickoff exactly from the verified fixtures list, and use only records that reference that same single fixture. The schedule is evidence ONLY for kickoff, never for injury, lineup or quotes. For a league not in the verified schedule or if the API is unavailable, use the existing strict source-clock approach; an explicit clock, day/date and time zone must be in the source excerpt. Never select a fixture based solely on a single team or on generic reporting.
A coach statement must have an explicit time/date or the excerpt must clearly say the coach spoke on the publication day (today/earlier today or explicit date); do not otherwise substitute RSS publication time for statement time.
Use case-insensitive verbatim evidence snippets from the title/description, without ellipses.
Translate and paraphrase statements in Serbian Latin script without quotation marks. Do not add predictions or facts absent from evidence.
Use official home/away names, a factual Serbian headline, and a short source-backed Serbian summary for each coach.
Return JSON object with key matches, at most 8. Each item:
{"fixture_id":null,"home":"","away":"","league":"","kickoff":"ISO8601 with offset","kickoff_source":0,"kickoff_evidence":"",
"title":"","statements":[{"source":0,"coach":"","at":"ISO8601 with offset","evidence":"","summary":""}],
"information":[{"source":1,"kind":"injury|lineup_expected|lineup_confirmed|tactics|club","subject":"","evidence":"","summary":""}],
"analysis":{"summary":"","basis":[{"source":0,"evidence":""},{"source":1,"evidence":""}]}}
Use Serbian Latin script; statements and information can be empty arrays. Include only supported fields. Avoid duplicate details and distinguish reported from confirmed facts.
Keep the JSON concise: short evidence spans containing the entire supported fact, summaries of at most 160 characters where possible, and omit optional analysis if space is limited. Prioritize complete objects across distinct matches; return fewer complete objects rather than risk an unfinished JSON document.
Return {"matches":[]} if evidence is insufficient."""
    body = {
        "model": "gpt-4.1-mini",
        "instructions": prompt,
        "input": "Return the required JSON object. Source records follow.\n" + json.dumps({"now": now.isoformat(), "missing_fixture_ids": sorted(missing_fixture_ids), "verified_fixtures": [{k:v for k,v in f.items() if k not in ("home_keys","away_keys")} for f in (fixtures or {}).values() if any(f["id"] in r.get("fixture_ids", []) for r in records)], "sources": source_text}, ensure_ascii=False),
        "text": {"format": {"type": "json_object"}},
        "max_output_tokens": 3200,
        "store": False,
    }
    request = Request("https://api.openai.com/v1/responses",
                      data=json.dumps(body).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    if result.get("status") == "incomplete":
        raise ModelOutputError("AI odgovor nije potpun")
    try:
        content = next(part["text"] for out in result["output"] for part in out.get("content", [])
                       if part.get("type") == "output_text")
        parsed = json.loads(content)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("matches"), list):
            raise ModelOutputError("AI odgovor nema listu najava")
        return parsed["matches"]
    except (json.JSONDecodeError, StopIteration, TypeError, KeyError, AttributeError) as error:
        raise ModelOutputError("AI odgovor nije ispravan JSON") from error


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


PREDICTED_LINEUP_PATH = re.compile(r"/(?:predicted-lineups?|predicted-xi)(?:/|$)", re.I)
PREDICTED_CHANGES = re.compile(
    r"\b(?:could|may|might|is expected to|are expected to)\s+(?:make|name|ring)\s+(?:up to\s+)?"
    r"(?P<count>one|two|three|four|five|six|seven|eight|nine|ten|eleven|\d{1,2})\s+changes\b", re.I)
PREDICTION_COUNTS = dict(zip(("one", "two", "three", "four", "five", "six", "seven", "eight",
                             "nine", "ten", "eleven"), range(1, 12)))
SERBIAN_UNCERTAINTY = re.compile(r"očekiv|očekuje|moguć|mogao|mogla|mogli|može|predviđ|prognoz|procen|verovat|pretpostav", re.I)
SERBIAN_CERTAINTY = re.compile(
    r"\b(?:potvrdi\w*|potvrđu\w*|odluči\w*|najav\w*|planir\w*|sigurno|garant\w*|obelodani\w*|izabra\w*|odabra\w*|će)\b", re.I)
CONFIRMED_HEADLINE = re.compile(
    r"\b(?:potvrđ\w*|zvaničn\w*|služben\w*)\b.{0,60}\b(?:sastav\w*|postav\w*)\b|"
    r"\b(?:sastav\w*|postav\w*)\b.{0,45}\b(?:potvrđ\w*|zvaničn\w*|služben\w*)\b", re.I)


def predicted_lineup_source(url):
    return bool(PREDICTED_LINEUP_PATH.search(urlsplit(url).path))


def prediction_key(detail):
    if detail.get("kind") != "lineup_expected" or not predicted_lineup_source(detail.get("source_url", "")):
        return None
    try:
        published = timestamp(detail.get("source_published_at")).isoformat()
    except (TypeError, ValueError, AttributeError):
        return None
    return (norm(detail["subject"]), detail["source_url"], published)


def qualify_predicted_lineup(record, phrase, summary):
    """Never turn a journalist's predicted XI into a coach's confirmed decision."""
    # Prefer a literal, explicit hypothetical change count over model prose.
    hit = PREDICTED_CHANGES.search(phrase)
    if not hit:
        if SERBIAN_UNCERTAINTY.search(summary) and not SERBIAN_CERTAINTY.search(summary):
            return f"Prema proceni izvora {record['source']}: {summary}"
        return None
    count = hit.group("count").lower()
    n = int(count) if count.isdigit() else PREDICTION_COUNTS[count]
    if not 1 <= n <= 11:
        return None
    unit = "izmena" if n == 1 or n >= 5 else "izmene"
    return f"{record['source']} predviđa {n} {unit} u početnoj postavi; zvanični sastav nije potvrđen."


COMPETITION_PREFIXES = {
    **{norm(league): league for league in LEAGUES},
    "champions league": "Liga šampiona",
    "uefa champions league": "Liga šampiona",
    "europa league": "Liga Evrope",
    "uefa europa league": "Liga Evrope",
    "premier league": "Premijer liga",
    "premier liga": "Premijer liga",
    "serie a": "Serija A",
    "ligue 1": "Liga 1",
    "лига шампиона": "Liga šampiona",
    "лига европе": "Liga Evrope",
    "премијер лига": "Premijer liga",
}


def competition_title(title, fixture, details):
    """A leading competition label must agree with an already verified fixture.

    Do not rewrite a genuine reference to another competition in the body of a
    headline. If its explicit prefix contradicts the fixture, use only the
    fixture identities and the accepted type of information.
    """
    prefix, sep, _ = title.partition(":")
    claimed = COMPETITION_PREFIXES.get(norm(prefix)) if sep else None
    if claimed is None or claimed == fixture["league"]:
        return title
    kinds = {detail.get("kind") for detail in details}
    if kinds == {"injury"}:
        topic = "povrede i izostanci"
    elif kinds == {"lineup_expected"}:
        topic = "očekivani sastav, bez zvanične potvrde"
    else:
        topic = "vesti pred meč"
    return f"{fixture['home']} – {fixture['away']}: {topic}"


def correct_latest_competition(row, fixtures, now):
    """Correct only the live website update label, never replay the original RSS."""
    fixture = (fixtures or {}).get(row.get("fixture_id"))
    latest = row.get("latest_update")
    if not fixture or not isinstance(latest, dict) or not isinstance(latest.get("title"), str):
        return row
    if not (now < timestamp(row["kickoff"]) <= now + WINDOW and
            fixture["league"] == row["league"] and timestamp(fixture["kickoff"]) == timestamp(row["kickoff"])
            and team_key(row["home"]) in fixture["home_keys"] and team_key(row["away"]) in fixture["away_keys"]):
        return row
    details = [x for x in row.get("statements", []) + row.get("information", [])
               if x.get("source_url") == latest.get("source_url")]
    title = competition_title(latest["title"], fixture, details)
    if title == latest["title"]:
        return row
    return dict(row, latest_update=dict(latest, title=title))


def candidate(item, records, now, fixtures=None):
    kickoff = timestamp(item["kickoff"])
    if not now < kickoff <= now + WINDOW or item["league"] not in LEAGUES:
        return None
    home, away = item["home"].strip(), item["away"].strip()
    if not home or not away or norm(home) == norm(away):
        return None
    if len(home) > 75 or len(away) > 75:
        return None
    provider_id = item.get("fixture_id")
    verified = None
    if fixtures is not None and item["league"] in DATA_LEAGUES:
        if type(provider_id) is not int or provider_id not in fixtures:
            return None
        verified = fixtures[provider_id]
        if (verified["league"] != item["league"] or timestamp(verified["kickoff"]) != kickoff
                or team_key(home) not in verified["home_keys"] or team_key(away) not in verified["away_keys"]):
            return None
        sources = {"https://www.football-data.org/": "Football data provided by the Football-Data.org API"}
    else:
        if provider_id is not None:
            return None
        fixture = lookup(records, item["kickoff_source"])
        fixture_phrase = item["kickoff_evidence"]
        if not CLOCK.search(fixture_phrase) or not evidence(fixture, fixture_phrase):
            return None
        sources = {fixture["url"]: fixture["source"]}
    statements = []
    information = []
    accepted = {}
    for row in item.get("statements", [])[:4]:
        record = lookup(records, row["source"])
        if verified and record_fixture_ids(record, fixtures) != [provider_id]:
            continue
        at = timestamp(row["at"])
        name, summary = row["coach"].strip(), row["summary"].strip()
        phrase = row["evidence"]
        # A predicted lineup article is a journalist's proposal, not a quote.
        # Permit a separate explicit coach attribution if literally in evidence.
        if predicted_lineup_source(record["url"]) and not re.search(
                r"\b" + re.escape(norm(name)) + r"\s+(?:has\s+)?(?:said|told|explained|confirmed|declared|stated|poručio|rekao|potvrdio)\b",
                norm(phrase)):
            continue
        source_at = timestamp(record["published_at"])
        if not kickoff - WINDOW <= at <= min(now, source_at + dt.timedelta(minutes=5)) or at >= kickoff:
            continue
        if not name or len(name) > 70 or not 20 <= len(summary) <= 420 or not evidence(record, phrase):
            continue
        if norm(name) not in norm(f"{record['title']} {record['description']}"):
            continue
        sources[record["url"]] = record["source"]
        detail = {"coach": name, "summary": summary, "source_url": record["url"],
                  "statement_at": at.isoformat(), "source_published_at": source_at.isoformat(),
                  "evidence_id": hashlib.sha256(norm(phrase).encode()).hexdigest()[:16]}
        statements.append(detail)
        accepted[(row["source"], norm(phrase))] = record["url"]
    for row in item.get("information", [])[:10]:
        record = lookup(records, row["source"])
        if verified and record_fixture_ids(record, fixtures) != [provider_id]:
            continue
        kind = row["kind"]
        if kind not in INFO_LABELS:
            continue
        subject, summary = row["subject"].strip(), row["summary"].strip()
        phrase = row["evidence"]
        source_at = timestamp(record["published_at"])
        evidence_window = OFFICIAL_EVIDENCE_WINDOW if verified and official_club(record["source"], record["url"]) else WINDOW
        if not max(kickoff - evidence_window, now - WINDOW) <= source_at <= now:
            continue
        if not subject or len(subject) > 75 or not 20 <= len(summary) <= 420:
            continue
        if not evidence(record, phrase) or norm(subject) not in norm(phrase):
            continue
        if not INFO_SIGNALS[kind].search(phrase):
            continue
        is_prediction = predicted_lineup_source(record["url"])
        if kind == "lineup_confirmed" and (is_prediction or not INFO_SIGNALS["lineup_expected"].search(phrase) or
                re.search(r"expected|predicted|could|likely|possible|očekivan|moguć|moguće|вероват|могућ", phrase, re.I)):
            continue
        if kind == "lineup_expected" and is_prediction:
            summary = qualify_predicted_lineup(record, phrase, summary)
            if summary is None:
                continue
        sources[record["url"]] = record["source"]
        detail = {"kind": kind, "label": INFO_LABELS[kind], "subject": subject,
                  "summary": summary, "source_url": record["url"],
                  "source_published_at": source_at.isoformat(),
                  "evidence_id": hashlib.sha256(norm(phrase).encode()).hexdigest()[:16]}
        prediction = prediction_key(detail)
        if not any((x["kind"] == kind and x["evidence_id"] == detail["evidence_id"]) or
                   (prediction is not None and prediction_key(x) == prediction) for x in information):
            information.append(detail)
            accepted[(row["source"], norm(phrase))] = record["url"]
    if not statements and not information:
        return None
    analysis = None
    raw_analysis = item.get("analysis")
    if isinstance(raw_analysis, dict):
        summary = raw_analysis.get("summary", "")
        basis = set()
        analysis_sources = set()
        for b in raw_analysis.get("basis", []):
            if not isinstance(b, dict) or not isinstance(b.get("evidence"), str):
                continue
            index = b.get("source")
            if type(index) is not int:
                continue
            token = (index, norm(b["evidence"]))
            if token in accepted:
                basis.add(token[1])
                analysis_sources.add(accepted[token])
        if isinstance(summary, str) and 45 <= len(summary.strip()) <= 480 and len(basis) >= 2:
            analysis = {"summary": summary.strip(), "source_urls": sorted(analysis_sources)}
    title = item["title"].strip()
    # A journalist's possible lineup is not an attributed statement or a
    # confirmed coach plan. Do not let the unrestricted model headline or
    # analysis reintroduce that claim into the website, latest_update or RSS.
    prediction_only = bool(information) and not statements and all(
        x["kind"] == "lineup_expected" and predicted_lineup_source(x["source_url"])
        for x in information)
    if prediction_only:
        publishers = sorted({sources[x["source_url"]] for x in information})
        title = f"{home} – {away}: očekivani sastav ({', '.join(publishers)}), bez zvanične potvrde"
        analysis = None
    elif analysis and all(predicted_lineup_source(url) for url in analysis["source_urls"]):
        analysis = None
    if not prediction_only and CONFIRMED_HEADLINE.search(title) and not any(x["kind"] == "lineup_confirmed" for x in information):
        if any(x["kind"] == "lineup_expected" for x in information):
            title = f"{home} – {away}: očekivani sastav, bez zvanične potvrde"
        else:
            return None
    if verified:
        title = competition_title(title, verified, statements + information)
    if not 12 <= len(title) <= 140:
        return None
    fixture_key = "|".join((norm(item["league"]), kickoff.astimezone(LOCAL).date().isoformat(),
                            *sorted((norm(home), norm(away)))))
    # Prefer provider identities for new fixtures; existing public IDs are reconciled before merge.
    if verified:
        fixture_key = "football-data|" + str(provider_id)
    return {"id": "si-" + hashlib.sha256(fixture_key.encode()).hexdigest()[:16],
            **({"fixture_id": provider_id} if verified else {}),
            "home": home, "away": away, "league": item["league"], "title": title,
            "kickoff": kickoff.isoformat(), "published_at": now.isoformat(),
            "statements": statements, "information": information, "analysis": analysis, "sources": sources,
            "region": "Srbija" if item["league"] == "Superliga Srbije" else "Svet"}


# Explicit current absences from checked official club RSS and linked match previews.
# These are not inferred from player mentions and do not need a model call.
CLUB_DOMAINS = {
    "Aston Villa FC": {"avfc.co.uk"},
    "Everton FC": {"evertonfc.com"},
    "Brentford FC": {"brentfordfc.com"},
    "Crystal Palace FC": {"cpfc.co.uk"},
    "Nottingham Forest FC": {"nottinghamforest.co.uk"},
    "AFC Bournemouth": {"afcb.co.uk"},
    "Coventry City FC": {"ccfc.co.uk"},
    "Hull City FC": {"wearehullcity.co.uk"},
    "Sunderland AFC": {"safc.com"},
}
def official_club(source, url):
    host = (urlsplit(url).hostname or "").removeprefix("www.")
    return urlsplit(url).scheme == "https" and host in CLUB_DOMAINS.get(source, set())


def official_rss_excerpt(source, url, title, description):
    """Keep the match-identifying lead and a later team-news section in full-text club RSS."""
    if official_club(source, url) and re.search(r"preview|team news|fitness update|pre-match", title, re.I):
        hit = re.search(r"\bteam news\b", description, re.I)
        if hit and hit.start() >= 800:
            return description[:800] + " " + description[hit.start():hit.start() + 599]
    return description[:1400]


def enrich_official_short_reports(records, fixtures):
    """Read at most two official first-team team-news pages with short RSS leads."""
    extra = 0
    out = []
    for record in records:
        if (extra < 2 and record["source"] == "Crystal Palace FC"
                and official_club(record["source"], record["url"])
                and urlsplit(record["url"]).path.startswith("/news/first-team/")
                and re.search(r"^team news:", record["title"], re.I)
                and len(record["description"]) < 400
                and len(record.get("fixture_ids", ())) == 1):
            extra += 1
            try:
                page = read(record["url"], timeout=18).decode("utf-8", errors="replace")
                parts = [clean(x) for x in re.findall(r"<p\b[^>]*>(.*?)</p>", page, re.I | re.S)]
                parts = [p for p in parts if 20 <= len(p) <= 600 and not NON_FOOTBALL.search(p)
                         and INFO_SIGNALS["injury"].search(p) and p not in record["description"]]
                if parts:
                    record = dict(record, description=(record["description"] + " " + " ".join(parts))[:1400])
            except (OSError, ValueError):
                pass
        out.append(record)
    return out


# A literal personal name (two to four components, uppercase initials) and
# an unconditional, complete confirmation of unavailability.
NAME = r"[A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][A-ZÀ-ÖØ-Þa-zà-öø-ÿ][^\W\d_]+)?(?:\s+[A-ZÀ-ÖØ-Þ][^\W\d_]+(?:[-’'][A-ZÀ-ÖØ-Þa-zà-öø-ÿ][^\W\d_]+)?){1,3}"
OFFICIAL_SUSPENSIONS = [
    re.compile(r"\b(?P<name>" + NAME + r")\s+will miss\b[^.!?]{4,150}\bdue to (?:a )?suspension(?=[.!?])"),
    re.compile(r"\bwith (?P<name>" + NAME + r")\s+unavailable through suspension(?=[;.!?])"),
]


OFFICIAL_INJURIES = [
    # The precise match is established independently before extracting the sentence.
    (re.compile(r"\bThe game comes too soon for (?P<name>" + NAME + r"), although [^.!?]{5,150}\binjury(?=[.!?])"), False),
    (re.compile(r"\b(?P<name>" + NAME + r") suffered (?:an|a) injury[^.!?]{5,180}\b(?:won['’]t|will not) feature against (?P<opponent>[A-Z][A-Za-z .-]{2,60})(?=[.!?])"), True),
    (re.compile(r"\b(?P<name>" + NAME + r") is out for (?P<opponent>[A-Z][A-Za-z .-]{2,60}),[^.!?]{5,120}\binjury(?=[.!?])"), True),
]


def verified_official_absences(records, fixtures, now):
    if not fixtures:
        return []
    rows = []
    for index, record in enumerate(records):
        if not official_club(record["source"], record["url"]):
            continue
        ids = record_fixture_ids(record, fixtures)
        if len(ids) != 1 or record.get("fixture_ids") != ids:
            continue
        fixture = fixtures[ids[0]]
        if team_key(record["source"]) not in fixture["home_keys"] + fixture["away_keys"]:
            continue
        # Source article must be a current, named pre-match report, not a
        # retrospective, youth or women's report or a rumor.
        combined = record["description"][:1400]
        if NON_FOOTBALL.search(record["title"]) or not re.search(
                r"team news|fitness update|preview|pre-match", record["title"], re.I):
            continue
        patterns = [(p, "suspenzije", False) for p in OFFICIAL_SUSPENSIONS]
        patterns += [(p, "povrede", opponent) for p, opponent in OFFICIAL_INJURIES]
        for pattern, cause, check_opponent in patterns:
            for hit in pattern.finditer(combined):
                matched = hit.group()
                name = hit.group("name")
                # "could return" later does not negate "game comes too soon".
                uncertain = matched.split(", although", 1)[0] if cause == "povrede" else matched
                if re.search(r"\b(?:if|could|might|may|would|reported|rumou?r|alleged|potential)\b", uncertain, re.I):
                    continue
                if check_opponent:
                    own = team_key(record["source"])
                    opponents = fixture["away_keys"] if own in fixture["home_keys"] else fixture["home_keys"]
                    if team_key(hit.group("opponent")) not in opponents:
                        continue
                summary = f"{name} neće biti na raspolaganju zbog {cause}, prema zvaničnoj objavi kluba."
                raw = {"fixture_id": fixture["id"], "home": fixture["home"],
                       "away": fixture["away"], "league": fixture["league"],
                       "kickoff": fixture["kickoff"],
                       "title": f"{fixture['home']} – {fixture['away']}: {name} neće igrati zbog {cause}",
                       "statements": [], "information": [{"source": index,
                           "kind": "injury", "subject": name, "summary": summary,
                           "evidence": matched}]}
                try:
                    item = candidate(raw, records, now, fixtures)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if item:
                    rows.append(item)
    return rows


# A report on this week's match can also explicitly confirm a one-game ban
# ending for the *next* fixture. Never carry a generic status across fixtures.
OFFICIAL_BAN_RETURN = re.compile(
    r"\b(?P<name>" + NAME + r")\s+will miss\b[^.!?]{4,150}\bdue to (?:a )?suspension\.\s+"
    r"[^.!?]{5,200}\bserves a one-match ban and will be available for selection again for the visit of "
    r"(?P<opponent>[A-Z][A-Za-z .-]{2,60}) on (?P<day>\d{1,2}) "
    r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)(?=[.!?])"
)
MONTHS = ("January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December")


def verified_official_returns(records, fixtures, now):
    """Specific future fixture named and dated in the club's own current team report."""
    if not fixtures:
        return []
    rows = []
    for record in records:
        if not official_club(record["source"], record["url"]):
            continue
        if NON_FOOTBALL.search(record["title"]) or not re.search(
                r"team news|fitness update|preview|pre-match", record["title"], re.I):
            continue
        try:
            source_at = timestamp(record["published_at"])
        except (ValueError, TypeError):
            continue
        if not now - WINDOW <= source_at <= now:
            continue
        current_ids = record_fixture_ids(record, fixtures)
        if len(current_ids) != 1:
            continue
        current = fixtures[current_ids[0]]
        own = team_key(record["source"])
        if own not in current["home_keys"] + current["away_keys"]:
            continue
        for hit in OFFICIAL_BAN_RETURN.finditer(record["description"]):
            phrase = hit.group()
            if re.search(r"\b(?:if|could|might|may|would|reported|rumou?r|alleged|potential)\b", phrase, re.I):
                continue
            target = [f for f in fixtures.values()
                      if f["id"] != current["id"] and f["league"] == current["league"]
                      and own in f["home_keys"] and team_key(hit.group("opponent")) in f["away_keys"]
                      and timestamp(current["kickoff"]) < timestamp(f["kickoff"]) <= now + WINDOW
                      and timestamp(f["kickoff"]).day == int(hit.group("day"))
                      and timestamp(f["kickoff"]).month == MONTHS.index(hit.group("month")) + 1]
            if len(target) != 1:
                continue
            f = target[0]
            name = hit.group("name")
            # Eligibility after a suspension is not a fitness or starting-XI guarantee.
            summary = f"{name} će posle odslužene suspenzije od jedne utakmice ponovo imati pravo nastupa, prema zvaničnoj objavi kluba. Njegov nastup nije potvrđen."
            rows.append({
                "id": "si-" + hashlib.sha256(("football-data|" + str(f["id"])).encode()).hexdigest()[:16],
                "fixture_id": f["id"], "home": f["home"], "away": f["away"], "league": f["league"],
                "title": f"{f['home']} – {f['away']}: {name} se vraća u konkurenciju nakon suspenzije",
                "kickoff": f["kickoff"], "published_at": now.isoformat(), "statements": [],
                "information": [{"kind": "injury", "label": INFO_LABELS["injury"], "subject": name,
                                 "summary": summary, "source_url": record["url"],
                                 "source_published_at": source_at.isoformat(),
                                 "evidence_id": hashlib.sha256(norm(phrase).encode()).hexdigest()[:16]}],
                "analysis": None, "sources": {
                    "https://www.football-data.org/": "Football data provided by the Football-Data.org API",
                    record["url"]: record["source"]}, "region": "Svet",
            })
    return rows


# Narrow, attributable assessments from the existing Guardian football feed.
# The reporting timestamp is NOT assigned as the coach's statement timestamp.
COACH_MUST_WIN = re.compile(
    r"\b(?P<coach>" + NAME + r") has called (?P<club>[A-Z][A-Za-z .-]{2,60})[’']s "
    r"clash with (?P<opponent>[A-Z][A-Za-z .-]{2,60}) as [“\"‘']must-win[”\"’'](?=[ .,:;]|$)"
)


def reported_coach_phrase(source, url, description):
    parts = urlsplit(url)
    if (source != "The Guardian" or parts.scheme != "https"
            or parts.hostname not in ("theguardian.com", "www.theguardian.com")
            or not re.match(r"^/football/\d{4}/[a-z]{3}/\d{2}/", parts.path)):
        return None
    return COACH_MUST_WIN.search(description)


def verified_reported_coach_assessments(records, fixtures, now):
    """Exact-match attribution from reputable reporting, without private statement alerts."""
    if not fixtures:
        return []
    rows = []
    for record in records:
        hit = reported_coach_phrase(record["source"], record["url"], record["description"])
        if not hit or NON_FOOTBALL.search(record["title"]):
            continue
        try:
            source_at = timestamp(record["published_at"])
        except (TypeError, ValueError):
            continue
        if not now - dt.timedelta(hours=36) <= source_at <= now:
            continue
        club, opp = team_key(hit.group("club")), team_key(hit.group("opponent"))
        name = hit.group("coach")
        if club == opp or norm(name) not in norm(record["title"] + " " + record["description"]):
            continue
        # A direct phrase must name both distinct teams, not merely "United".
        target = [f for f in fixtures.values()
                  if now < timestamp(f["kickoff"]) <= now + dt.timedelta(hours=48)
                  and source_at < timestamp(f["kickoff"])
                  and ((club in f["home_keys"] and opp in f["away_keys"])
                       or (club in f["away_keys"] and opp in f["home_keys"]))]
        if len(target) != 1:
            continue
        f = target[0]
        summary = f"{name} ocenio je da njegova ekipa mora da pobedi u predstojećem duelu, navodi The Guardian."
        rows.append({
            "id": "si-" + hashlib.sha256(("football-data|" + str(f["id"])).encode()).hexdigest()[:16],
            "fixture_id": f["id"], "home": f["home"], "away": f["away"], "league": f["league"],
            "title": f"{f['home']} – {f['away']}: {name} ističe imperativ pobede",
            "kickoff": f["kickoff"], "published_at": now.isoformat(), "statements": [],
            # Website-only attributed context, not a timed interview event.
            "information": [{"kind": "club", "label": INFO_LABELS["club"], "subject": name,
                             "summary": summary, "source_url": record["url"],
                             "source_published_at": source_at.isoformat(),
                             "evidence_id": hashlib.sha256(norm(hit.group()).encode()).hexdigest()[:16]}],
            "analysis": None, "sources": {
                "https://www.football-data.org/": "Football data provided by the Football-Data.org API",
                record["url"]: record["source"]}, "region": "Svet",
        })
    return rows


def detail_time(row):
    return row.get("source_published_at", row.get("source_published_date", ""))


def reconcile(matches, item, fixtures):
    """Keep an existing public identity for the same confirmed fixture."""
    provider = item.get("fixture_id")
    if provider is None:
        # An API outage must not create a second card for a known match.
        found = [m for m in matches.values() if m["league"] == item["league"]
                 and team_key(m["home"]) == team_key(item["home"])
                 and team_key(m["away"]) == team_key(item["away"])
                 and timestamp(m["kickoff"]) == timestamp(item["kickoff"])]
        if len(found) == 1:
            return dict(item, id=found[0]["id"], home=found[0]["home"], away=found[0]["away"])
        return None if len(found) > 1 else item
    f = (fixtures or {}).get(provider)
    if not f:
        return item
    found = [m for m in matches.values() if m.get("fixture_id") == provider or
             (m.get("fixture_id") is None and m["league"] == f["league"]
              and team_key(m["home"]) in f["home_keys"] and team_key(m["away"]) in f["away_keys"]
              and timestamp(m["kickoff"]) == timestamp(f["kickoff"]))]
    if len(found) == 1:
        item = dict(item, id=found[0]["id"], home=found[0]["home"], away=found[0]["away"])
    elif len(found) > 1:
        return None
    return item


def social_description(row):
    parts = [f"{s['coach']} — {s['summary']}" for s in row.get("statements", [])]
    parts += [f"{s['label']}: {s['summary']}" for s in row.get("information", [])]
    if row.get("analysis"):
        parts.append("Procena TRAG 24: " + row["analysis"]["summary"])
    return " ".join(parts)[:650]


def merge(current, incoming):
    if current is None:
        return incoming
    # Same RSS GUID and original publication; newest verified fact is a separate website field.
    updated = dict(current)
    # Old social items must retain their original content and GUID.
    updated.setdefault("social_description", social_description(current))
    if incoming.get("fixture_id") is not None:
        updated["fixture_id"] = incoming["fixture_id"]
    if incoming["kickoff"] != current["kickoff"]:
        # Only a stable provider ID can establish that a changed time is the same match.
        if current.get("fixture_id") is None or current["fixture_id"] != incoming.get("fixture_id"):
            return current
        updated["kickoff"] = incoming["kickoff"]
        updated.pop("forecast", None)
    old_details = current.get("statements", []) + current.get("information", [])
    old_latest = max((detail_time(x) for x in old_details), default="")
    added = []
    combined = {(norm(x["coach"]), x.get("evidence_id", norm(x["summary"]))): x
                for x in current.get("statements", [])}
    for statement in incoming["statements"]:
        k = (norm(statement["coach"]), statement["evidence_id"])
        if k not in combined:
            added.append(statement)
            combined[k] = statement
    updated["statements"] = sorted(combined.values(), key=detail_time, reverse=True)[:8]
    extra = {(x["kind"], norm(x["subject"]), x["evidence_id"]): x
             for x in current.get("information", [])}
    # Preserve all existing history, but repeated paraphrases of a static
    # predicted lineup must not consume slots reserved for distinct new facts.
    predictions = {k for x in current.get("information", []) if (k := prediction_key(x)) is not None}
    for detail in incoming.get("information", []):
        k = (detail["kind"], norm(detail["subject"]), detail["evidence_id"])
        prediction = prediction_key(detail)
        if k not in extra and (prediction is None or prediction not in predictions):
            added.append(detail)
            extra[k] = detail
            if prediction is not None:
                predictions.add(prediction)
    updated["information"] = sorted(extra.values(), key=detail_time, reverse=True)[:16]
    fresh = [x for x in added if detail_time(x) > old_latest]
    if fresh:
        newest = max(fresh, key=detail_time)
        updated["updated_at"] = incoming["published_at"]
        updated["latest_update"] = {
            "title": incoming["title"], "summary": newest["summary"],
            "source_url": newest["source_url"], "source_published_at": detail_time(newest)
        }
        if incoming.get("analysis"):
            updated["analysis"] = incoming["analysis"]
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
                        ("description", "Izjave trenera, sastavi, izostanci, taktika i analize pred fudbalske utakmice")):
        ET.SubElement(channel, name).text = value
    for row in rows:
        if not now < timestamp(row["kickoff"]) <= now + WINDOW:
            continue
        # Never send the generic portal logo on social networks.
        # If rendering fails, the match remains on the website, not in social RSS.
        try:
            image_path, image_size = render_card(row, ROOT)
        except (OSError, ValueError, KeyError) as error:
            print("Sportski insajder: slika nije spremna za", row["id"], type(error).__name__)
            continue
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "guid", isPermaLink="false").text = row["id"]
        ET.SubElement(item, "title").text = row["title"]
        ET.SubElement(item, "link").text = link + "&kickoff=" + str(int(timestamp(row["kickoff"]).timestamp())) + "#" + row["id"]
        ET.SubElement(item, "description").text = row.get("social_description", social_description(row))
        ET.SubElement(item, "pubDate").text = email.utils.format_datetime(timestamp(row["published_at"]))
        ET.SubElement(item, "category").text = row["league"]
        ET.SubElement(item, "kickoff").text = row["kickoff"]
        ET.SubElement(item, "enclosure", url=BASE + image_path, type="image/jpeg",
                      length=str(image_size))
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
    fixtures = fetch_fixtures(now, os.getenv("FOOTBALL_DATA_API_KEY"))
    existing_fixture_ids = {f["id"] for f in (fixtures or {}).values()
                            if any(m.get("fixture_id") == f["id"] or (
                               m["league"] == f["league"] and timestamp(m["kickoff"]) == timestamp(f["kickoff"])
                               and team_key(m["home"]) in f["home_keys"] and team_key(m["away"]) in f["away_keys"])
                               for m in matches.values())}
    records = select_records([[r for r in batch if not r.get("direct_only")] for batch in batches], fixtures,
                             existing_fixture_ids, known_source_times(matches.values()))
    records = enrich_official_short_reports(records, fixtures)
    # The fixed AI input cap must not drop directly extractable official facts.
    all_records = [row for batch in batches for row in batch]
    selected_urls = {row["url"] for row in records}
    official_extra = [dict(row, fixture_ids=record_fixture_ids(row, fixtures))
                      for row in all_records if row["url"] not in selected_urls
                      and official_club(row["source"], row["url"])]
    verified = verified_official_absences(records + official_extra, fixtures, now)
    # Check every official report for explicit future-fixture updates, outside the AI cap.
    verified += verified_official_returns(all_records, fixtures, now)
    verified += verified_reported_coach_assessments(all_records, fixtures, now)
    seeded = 0
    for item in verified:
        item = reconcile(matches, item, fixtures)
        if item:
            if item["id"] not in matches:
                seeded += 1
            matches[item["id"]] = merge(matches.get(item["id"]), item)
    print("Sportski insajder: direktno potvrđene nove klupske najave:", seeded)
    print(f"Sportski insajder: {len(records)} RSS kandidata iz {sum(bool(batch) for batch in batches)} izvora.")
    key = os.getenv("OPENAI_API_KEY")
    # Revisit unchanged feeds periodically as matches enter the 96-hour window.
    # Any changed source record triggers normal processing on the next cycle.
    fingerprint = candidate_fingerprint(records, fixtures)
    try:
        already_checked = (ai_check.get("fingerprint") == fingerprint
                           and now - AI_RECHECK <= timestamp(ai_check["checked_at"]) <= now)
    except (KeyError, ValueError, TypeError):
        already_checked = False
    if records and already_checked:
        print("Isti RSS kandidati; bez dodatnog AI poziva.")
    elif records and key:
        try:
            proposed = ask_model(records, now, key, fixtures, set(fixtures or {}) - existing_fixture_ids)
            for raw in proposed[:8]:
                try:
                    item = candidate(raw, records, now, fixtures)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if item:
                    item = reconcile(matches, item, fixtures)
                    if item:
                        matches[item["id"]] = merge(matches.get(item["id"]), item)
            ai_check = {"fingerprint": fingerprint, "checked_at": now.isoformat()}
        except ModelOutputError as error:
            # Keep the last validated fingerprint untouched and render only already
            # accepted material. A malformed response must not block its RSS/images.
            if not verified and not any(now < timestamp(row["kickoff"]) <= now + WINDOW for row in matches.values()):
                raise SystemExit(str(error))
            print(f"{error}; RSS osvežavam samo iz prethodno i direktno potvrđenih najava. AI provera ostaje nezavršena.")
        except HTTPError as error:
            detail = ""
            try:
                fields = json.load(error).get("error", {})
                detail = str(fields.get("param") or fields.get("code") or fields.get("type") or "")
            except (ValueError, OSError, AttributeError):
                pass
            detail = re.sub(r"[^a-zA-Z0-9_.-]", "", detail)[:80]
            if not verified:
                raise SystemExit(f"AI obrada nije završena (HTTP {error.code}, {detail}).")
            print(f"AI obrada nije završena (HTTP {error.code}, {detail}); čuvam samo direktno potvrđene klupske činjenice.")
        except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
            print(f"AI obrada nije završena: {error}")
            if not verified:
                raise SystemExit(1)
    elif records and not verified:
        raise SystemExit("Nedostaje OPENAI_API_KEY.")
    rows = sorted((correct_latest_competition(row, fixtures, now) for row in matches.values()),
                  key=lambda row: row["published_at"], reverse=True)
    save(DATA, json.dumps({"matches": rows, "ai_check": ai_check}, ensure_ascii=False, indent=2) + "\n")
    save(FEED, render_feed(rows, now))
    print(f"Aktivne najave: {sum(now < timestamp(x['kickoff']) <= now + WINDOW for x in rows)}")


if __name__ == "__main__":
    main()
