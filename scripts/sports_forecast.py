"""TRAG 24 sport analysis, deterministic expected-goal estimate, not a certainty.
No odds, paid API calls, social publication or extra workflow schedule.
"""
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import unicodedata
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sportski-insajder.json"
ARCHIVE = ROOT / "sportski-prognoze.json"
UTC = dt.timezone.utc
API = "https://api.football-data.org/v4/competitions/"
OPEN = "https://raw.githubusercontent.com/openfootball/football.json/master/"
LEAGUES = {
    "Premijer liga": ("PL", "en.1", "Europe/London"),
    "La Liga": ("PD", "es.1", "Europe/Madrid"),
    "Serija A": ("SA", "it.1", "Europe/Rome"),
    "Bundesliga": ("BL1", "de.1", "Europe/Berlin"),
    "Liga 1": ("FL1", "fr.1", "Europe/Paris"),
    "Liga šampiona": ("CL", None, "Europe/Belgrade"),
}
VERSION = "TRAG-24-1.0"


def stamp(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def key(name):
    name = ''.join(c for c in unicodedata.normalize("NFKD", name.casefold())
                   if not unicodedata.combining(c))
    parts = re.findall(r"[a-z0-9]+", name)
    while parts and parts[0] in {"fc", "afc", "cf", "sc", "ac"}:
        parts.pop(0)
    while parts and parts[-1] in {"fc", "afc", "cf", "sc", "ac"}:
        parts.pop()
    return ' '.join(parts)


def api_team(team):
    if not isinstance(team.get("name"), str):
        raise ValueError("Missing team")
    return {key(team["name"]), key(team.get("shortName") or team["name"])}


def score(value):
    if isinstance(value, (list, tuple)) and len(value) == 2 and all(type(n) is int and 0 <= n <= 20 for n in value):
        return tuple(value)
    return None


def parse_api(data):
    rows = []
    for m in data["matches"]:
        if m.get("status") in {"POSTPONED", "CANCELLED", "SUSPENDED"}:
            continue
        s = m.get("score", {})
        regulation = s.get("regularTime") if s.get("duration") in {"EXTRA_TIME", "PENALTY_SHOOTOUT"} else s.get("fullTime")
        regulation = regulation or {}
        rows.append({"at": stamp(m["utcDate"]), "home": api_team(m["homeTeam"]),
                     "away": api_team(m["awayTeam"]),
                     "score": score([regulation.get("home"), regulation.get("away")]) if m.get("status") == "FINISHED" else None})
    return rows


def parse_open(data, zone):
    rows = []
    for m in data["matches"]:
        try:
            when = dt.datetime.fromisoformat(m["date"] + "T" + (m.get("time") or "00:00"))
            when = when.replace(tzinfo=ZoneInfo(zone)).astimezone(UTC)
            rows.append({"at": when, "home": {key(m["team1"])}, "away": {key(m["team2"])},
                         "score": score(m.get("score", {}).get("ft"))})
        except (TypeError, KeyError, ValueError, AttributeError):
            continue
    return rows


def download(url, token=None):
    headers = {"User-Agent": "TRAG24/1.0 (+https://www.trag24.rs/)"}
    if token:
        headers["X-Auth-Token"] = token
    with urlopen(Request(url, headers=headers), timeout=10) as response:
        return json.loads(response.read(3_000_000))


def datasets(league, now, token):
    if league not in LEAGUES:
        return
    code, file, zone = LEAGUES[league]
    year = now.year if now.month >= 7 else now.year - 1
    if token:
        try:
            yield (parse_api(download(API + code + "/matches?season=" + str(year), token)),
                   "Football data provided by the Football-Data.org API", "https://www.football-data.org/")
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as err:
            print("Football-Data:", league, type(err).__name__)
    if file:
        try:
            season = f"{year}-{str(year + 1)[-2:]}"
            path = season + "/" + file + ".json"
            yield (parse_open(download(OPEN + path), zone),
                   "OpenFootball (javni podaci)", "https://github.com/openfootball/football.json/blob/master/" + path)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as err:
            print("OpenFootball:", league, type(err).__name__)


def fixture(rows, match):
    home, away = key(match["home"]), key(match["away"])
    kickoff = stamp(match["kickoff"])
    found = [r for r in rows if home in r["home"] and away in r["away"] and
             abs((r["at"] - kickoff).total_seconds()) <= 15 * 60]
    return found[0] if len(found) == 1 else None


def mean(values):
    return sum(values) / len(values)


def rates(rows, team):
    return (mean([r["score"][0 if team in r["home"] else 1] for r in rows]),
            mean([r["score"][1 if team in r["home"] else 0] for r in rows]))


def forecast_context(rows, match, now):
    """Descriptive, pre-match context; none of these values changes goal estimates."""
    kickoff = stamp(match["kickoff"])
    if now >= kickoff or match.get("league") not in LEAGUES:
        return None
    zone = ZoneInfo(LEAGUES[match["league"]][2])
    cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    prior = sorted((r for r in rows if r["at"] < cutoff and r["score"] is not None),
                   key=lambda r: r["at"])
    home, away = key(match["home"]), key(match["away"])

    def team_stats(team):
        matches = [r for r in prior if team in r["home"] or team in r["away"]]
        if len(matches) < 5:
            return None
        pairs = [(r["score"][0], r["score"][1]) if team in r["home"] else
                 (r["score"][1], r["score"][0]) for r in matches]
        points = sum(3 if a > b else 1 if a == b else 0 for a, b in pairs)
        recent = ["P" if a > b else "N" if a == b else "I" for a, b in pairs[-5:]]
        last_day = matches[-1]["at"].astimezone(zone).date()
        kickoff_day = kickoff.astimezone(zone).date()
        return {"played": len(matches), "points_per_game": round(points / len(matches), 2),
                "last_five": recent, "scored_per_game": round(mean([a for a, b in pairs]), 2),
                "conceded_per_game": round(mean([b for a, b in pairs]), 2),
                "days_since_competition_match": (kickoff_day - last_day).days}

    h, a = team_stats(home), team_stats(away)
    if h is None or a is None:
        return None
    meetings = []
    for r in prior:
        if home in r["home"] and away in r["away"]:
            meetings.append((r["at"], list(r["score"])))
        elif away in r["home"] and home in r["away"]:
            meetings.append((r["at"], list(reversed(r["score"]))))
    return {"version": 1, "home": h, "away": a,
            "head_to_head_count": len(meetings),
            "last_head_to_head": {"date": meetings[-1][0].date().isoformat(),
                                  "score": meetings[-1][1]} if meetings else None,
            "scope": "same_competition_current_season"}


def estimate(rows, match, now):
    """Strictly pre-match, minimum five recent played matches each, no missing last fixtures."""
    kickoff = stamp(match["kickoff"])
    if now >= kickoff or fixture(rows, match) is None:
        return None
    home, away = key(match["home"]), key(match["away"])
    cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    prior = sorted((r for r in rows if r["at"] < cutoff), key=lambda r: r["at"])
    h = [r for r in prior if home in r["home"] or home in r["away"]]
    a = [r for r in prior if away in r["home"] or away in r["away"]]
    if any(len(t) < 5 or not all(r["score"] is not None for r in t[-5:]) or now-t[-1]["at"] > dt.timedelta(days=14) for t in (h,a)):
        return None
    played = [r for r in prior if r["score"] is not None]
    # Prevent calculation from seriously incomplete league data.
    if len(played) < 40 or len(played) < 0.9 * len(prior):
        return None
    hs = [r for r in played if home in r["home"]]
    av = [r for r in played if away in r["away"]]
    if min(len(hs), len(av)) < 3:
        return None
    hgf,hga = rates(h[-5:], home)
    agf,aga = rates(a[-5:], away)
    hsgf,hsga = rates(hs, home)
    avgf,avga = rates(av, away)
    lh = mean([r["score"][0] for r in played])
    la = mean([r["score"][1] for r in played])
    eh = .45*(hsgf+avga)/2 + .35*(hgf+aga)/2 + .20*lh
    ea = .45*(avgf+hsga)/2 + .35*(agf+hga)/2 + .20*la
    def p(k, lam):
        return math.exp(-lam)*lam**k/math.factorial(k)
    exact = max(((p(i,eh)*p(j,ea),i,j) for i in range(13) for j in range(13)), key=lambda x:x[0])
    return {"version": VERSION, "score":[exact[1],exact[2]],
            "expected_goals":[round(eh,2),round(ea,2)],
            "data_through":max(r["at"] for r in played).date().isoformat(),
            "home_recent_goals":[round(hgf,2),round(hga,2)],
            "away_recent_goals":[round(agf,2),round(aga,2)],
            "context":forecast_context(rows, match, now)}


def apply(data, archive, now, fetch):
    records = archive.setdefault("matches", {})
    cache = {}
    def read(league):
        if league not in cache:
            cache[league] = list(fetch(league))
        return cache[league]
    for match in data.get("matches", []):
        kickoff = stamp(match["kickoff"])
        if not now < kickoff <= now + dt.timedelta(days=4):
            continue
        # Only valid supported preview data; qualitative coach analysis stays separate.
        previous = match.pop("forecast", None)
        for rows, source, url in read(match["league"]):
            p = estimate(rows, match, now)
            if p is None:
                continue
            p.update(source=source, source_url=url)
            if previous and all(previous.get(k)==v for k,v in p.items()):
                p["generated_at"] = previous["generated_at"]
            else:
                p["generated_at"] = now.isoformat()
            match["forecast"] = p
            old = records.setdefault(match["id"], {k:match[k] for k in ("home","away","league","kickoff")})
            old.setdefault("first_forecast", p)
            old["last_forecast"] = p
            break
    for saved in records.values():
        if saved.get("actual_score") is not None or not now - dt.timedelta(days=14) < stamp(saved["kickoff"]) < now:
            continue
        for rows, source, url in read(saved["league"]):
            r = fixture(rows, saved)
            if r and r["score"] is not None:
                saved["actual_score"] = list(r["score"])
                saved["result_source"] = url
                saved["exact_hit"] = saved["last_forecast"]["score"] == saved["actual_score"]
                break
    return data, archive


def main():
    if not DATA.is_file():
        return
    now = dt.datetime.now(UTC).replace(microsecond=0)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8")) if ARCHIVE.is_file() else {}
    token = os.getenv("FOOTBALL_DATA_API_KEY")
    apply(data, archive, now, lambda l: datasets(l, now, token))
    for path, content in ((DATA,data),(ARCHIVE,archive)):
        out = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        if not path.is_file() or path.read_text(encoding="utf-8") != out:
            path.write_text(out, encoding="utf-8")
    print("TRAG 24 prognoza:", sum(bool(x.get("forecast")) and stamp(x["kickoff"])>now for x in data["matches"]), "aktivnih prognoza")

if __name__ == "__main__":
    main()
