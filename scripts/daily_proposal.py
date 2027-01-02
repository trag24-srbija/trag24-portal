"""Deterministic, offline TRAG 24 statistical proposal. No wager or network calls."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
BEL = ZoneInfo("Europe/Belgrade")
FORMATS = {4: (1, 3, 2), 5: (2, 3, 2), 6: (2, 4, 2), 7: (2, 5, 3)}
SOURCE = "Football data provided by the Football-Data.org API"


def when(value):
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return t.astimezone(UTC) if t.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None


def fixture_id(f):
    return "si-" + hashlib.sha256(("football-data|" + str(f["id"])).encode()).hexdigest()[:16]


def probabilities(f):
    try:
        h, a = f["expected_goals"]
        if not all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 8 for v in (h, a)):
            return None
        if f["model_version"] != "TRAG-24-2.0":
            return None
        rho = f.get("score_correlation", 0)
        if type(rho) not in (int, float) or not math.isfinite(rho) or not -.04 <= rho <= 0:
            return None
        def poisson(l):
            v = [math.exp(-l)]
            for i in range(1, 61):
                v.append(v[-1] * l / i)
            return v
        p, q = poisson(h), poisson(a)
        sums = [0., 0., 0.]
        for i in range(61):
            for j in range(61):
                adj = {(0, 0): 1-h*a*rho, (0, 1): 1+h*rho, (1, 0): 1+a*rho, (1, 1): 1-rho}.get((i, j), 1)
                sums[0 if i > j else 1 if i == j else 2] += p[i]*q[j]*adj
        total = sum(sums)
        if total <= 0 or any(v < 0 for v in sums):
            return None
        return [v / total for v in sums]
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


def candidates(archive, now):
    schedule = archive.get("fixture_schedule", {})
    stamp = when(schedule.get("generated_at"))
    if schedule.get("source") != SOURCE or not stamp or not dt.timedelta(0) <= now-stamp <= dt.timedelta(hours=3):
        return []
    day = now.astimezone(BEL).date()
    rows = {}
    for fixture in schedule.get("fixtures", []):
        kickoff = when(fixture.get("kickoff"))
        if not kickoff or kickoff <= now or kickoff.astimezone(BEL).date() != day:
            continue
        try:
            key = fixture_id(fixture)
        except KeyError:
            continue
        match = archive.get("matches", {}).get(key, {})
        if when(match.get("kickoff")) != kickoff or match.get("actual_score") is not None or any(match.get(k) != fixture.get(k) for k in ("home", "away", "league")):
            continue
        f = match.get("last_forecast") or {}
        generated = when(f.get("generated_at"))
        if not generated or not dt.timedelta(0) <= now-generated <= dt.timedelta(days=4) or generated >= kickoff:
            continue
        try:
            through = dt.date.fromisoformat(f["data_through"])
        except (KeyError, ValueError, TypeError):
            continue
        if not 0 <= (day-through).days <= 21 or through > generated.astimezone(BEL).date():
            continue
        ps = probabilities(f)
        if not ps:
            continue
        ranked = sorted(range(3), key=lambda i:(-ps[i],i))
        if ps[ranked[0]] - ps[ranked[1]] < .03:
            continue
        rows[key] = {"id": key, "match": fixture["home"]+" – "+fixture["away"], "kickoff": fixture["kickoff"],
                     "forecast_at": f["generated_at"], "outcome": "1X2"[ranked[0]], "probability": ps[ranked[0]]}
    return sorted(rows.values(), key=lambda p:(-p["probability"],p["kickoff"],p["id"]))


def build(archive, entries, odds, now):
    day = now.astimezone(BEL).date().isoformat()
    if day in entries.get("entries", {}):
        return None, "existing"
    if now.astimezone(BEL).hour < 9:
        return None, "too_early"
    eligible = candidates(archive, now)
    size = min(7, len(eligible))
    if size < 4:
        return None, "insufficient_matches"
    fixed, pool, required = FORMATS[size]
    selected = eligible[:size]
    checked = when(odds.get("checked_at"))
    source = odds.get("source")
    url = odds.get("source_url")
    if not checked or not dt.timedelta(0) <= now-checked <= dt.timedelta(hours=2) or not isinstance(source,str) or not source.strip() or not isinstance(url,str) or not url.startswith("https://"):
        return None, "missing_verified_odds"
    quotes = odds.get("quotes", {})
    for i,p in enumerate(selected):
        q = quotes.get(p["id"],{})
        v = q.get("odds")
        if q.get("outcome") != p["outcome"] or when(q.get("kickoff")) != when(p["kickoff"]) or type(v) not in (int,float) or not math.isfinite(v) or not 1 < v <= 100:
            return None, "missing_verified_odds"
        p.update(odds=v, fixed=i<fixed)
    return {"date":day,"created_at":now.isoformat(),"odds_checked_at":odds["checked_at"],"odds_source":source,
            "odds_source_url":url,"model":"TRAG-24-2.0","example_stake_rsd":0,
            "system":{"fixed":fixed,"pool":pool,"required":required},"picks":selected}, "ready"


def build_daily(archive, entries, odds, now):
    """Append eligible independent slots; never overwrite an existing proposal."""
    day = now.astimezone(BEL).date().isoformat()
    if now.astimezone(BEL).hour < 8:
        return {}, "too_early"
    existing = entries.get("daily_tickets", {}).get(day, {})
    if not isinstance(existing, dict):
        return {}, "invalid_existing"
    eligible = candidates(archive, now)
    plans = []
    if len(eligible) >= 3:
        plans.append(("1", 3, (3, 0, 0)))
    if len(eligible) >= 4:
        n = min(5, len(eligible))
        plans.append(("2", n, FORMATS[n]))
    if len(eligible) >= 6:
        n = min(7, len(eligible))
        plans.append(("3", n, FORMATS[n]))
    plans = [p for p in plans if p[0] not in existing]
    if not plans:
        return {}, "existing" if existing else "insufficient_matches"
    checked = when(odds.get("checked_at"))
    source, url = odds.get("source"), odds.get("source_url")
    if not checked or not dt.timedelta(0) <= now-checked <= dt.timedelta(hours=2) or not isinstance(source,str) or not source.strip() or not isinstance(url,str) or not url.startswith("https://"):
        return {}, "missing_verified_odds"
    quotes = odds.get("quotes", {})
    result = {}
    for slot, n, (fixed,pool,required) in plans:
        selected = [dict(p) for p in eligible[:n]]
        for i,p in enumerate(selected):
            q=quotes.get(p["id"], {})
            v=q.get("odds")
            if q.get("outcome") != p["outcome"] or when(q.get("kickoff")) != when(p["kickoff"]) or type(v) not in (int,float) or not math.isfinite(v) or not 1 < v <= 100:
                break
            p.update(odds=v, fixed=i<fixed)
        else:
            result[slot]={"date":day,"slot":int(slot),"created_at":now.isoformat(),
                          "odds_checked_at":odds["checked_at"],"odds_source":source,"odds_source_url":url,
                          "model":"TRAG-24-2.0","example_stake_rsd":0,
                          "system":{"fixed":fixed,"pool":pool,"required":required},"picks":selected}
    return result, "ready" if result else "missing_verified_odds"


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True);p.add_argument("--entries",required=True)
    p.add_argument("--odds");p.add_argument("--now");p.add_argument("--output");p.add_argument("--multi",action="store_true")
    args=p.parse_args(); now=when(args.now) if args.now else dt.datetime.now(UTC)
    if not now: p.error("invalid --now")
    archive=json.loads(Path(args.archive).read_text()); entries=json.loads(Path(args.entries).read_text())
    if not args.odds:
        print(json.dumps({"candidates":candidates(archive,now)},ensure_ascii=False));return
    odds=json.loads(Path(args.odds).read_text())
    if args.multi:
        slots,status=build_daily(archive,entries,odds,now)
        print(json.dumps({"status":status,"slots":slots},ensure_ascii=False))
        if slots and args.output:
            day=now.astimezone(BEL).date().isoformat()
            entries.setdefault("daily_tickets",{}).setdefault(day,{}).update(slots)
            Path(args.output).write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n")
        return
    entry,status=build(archive,entries,odds,now)
    print(json.dumps({"status":status,"entry":entry},ensure_ascii=False))
    if entry and args.output:
        entries["entries"][entry["date"]]=entry
        Path(args.output).write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n")

if __name__ == "__main__":
    main()
