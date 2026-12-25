#!/usr/bin/env python3
"""Extra 15-second TRAG24 Reels for Facebook/Instagram only, no AI generation."""
import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from generate_daily_programs import DATA, OUT, TZ, PROGRAMS, clean_summary, make_card, choose

SLOTS = ("00", "02", "04", "06", "12", "18")
WINDOW = dt.timedelta(hours=12)
REPO = "trag24-srbija/trag24-portal"
SENSITIVE = re.compile(r"ubistv|samoub|silovan|teror|masakr|eksploz|oružj|ranjen|stradal|poginu|"
                       r"pogib|nestal|malolet|devojčic|dečak|traged|smrt|preminu|nasil|"
                       r"zločin|povređen|saobraćajn.*nesreć|ratn.*dejstv", re.I)
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{6,80}\Z")


def title_key(title):
    normalized = unicodedata.normalize("NFKC", str(title).casefold())
    return " ".join(re.findall(r"\w+", normalized))


def near_title(a, b):
    aa, bb = set(a.split()), set(b.split())
    shared = len(aa & bb)
    return shared >= 5 and shared / max(1, min(len(aa), len(bb))) >= .70


def url_keys(urls):
    # Tracking parameters cannot make the same source article new.
    return frozenset((urlsplit(u).hostname or "").lower().removeprefix("www.") + urlsplit(u).path.rstrip("/") for u in verified_urls(urls))


def verified_urls(values):
    if not isinstance(values, list):
        return []
    result = []
    for url in values:
        if not isinstance(url, str):
            continue
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname and parsed.username is None and parsed.password is None:
            result.append(url)
    return list(dict.fromkeys(result))


def select_article(document, day, hour, used_ids=(), used_titles=(), used_source_sets=()):
    if hour not in SLOTS:
        raise ValueError("Unknown supplemental slot")
    deadline = dt.datetime.combine(day, dt.time(int(hour)), TZ)
    used_ids, used_titles = set(used_ids), set(used_titles)
    picks = []
    for item in document.get("analize", []):
        if not isinstance(item, dict) or item.get("status") != "objavljeno":
            continue
        ident, headline = str(item.get("id", "")), str(item.get("naslov", "")).strip()
        if not ID_PATTERN.fullmatch(ident) or not 15 <= len(headline) <= 160:
            continue
        key = title_key(headline)
        if ident in used_ids or key in used_titles or any(near_title(key, old) for old in used_titles):
            continue
        try:
            stamp = dt.datetime.fromisoformat(str(item["objavljeno_u"]).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                continue
            stamp = stamp.astimezone(TZ)
        except (KeyError, TypeError, ValueError):
            continue
        if not deadline - WINDOW <= stamp <= deadline:
            continue
        urls = verified_urls(item.get("izvori"))
        hosts = list(dict.fromkeys(urlsplit(u).hostname.lower().removeprefix("www.") for u in urls))
        if len(hosts) < 2:
            continue
        links = url_keys(urls)
        if any(len(links & old) >= 2 for old in used_source_sets):
            continue
        summary = clean_summary(item)
        full_source_text = str(item.get("tekst", ""))
        if len(summary) < 65 or SENSITIVE.search(headline + " " + full_source_text):
            continue
        if re.search(r"\b(?:PROBA|TEST)\b", headline, re.I):
            continue
        # Avoid historical headlines framed as today's event.
        years = re.findall(r"\b(?:19|20)\d{2}\b", headline + " " + summary)
        if re.search(r"\b(?:danas|juče|sutra|ove godine|ovoj godini)\b", headline + " " + summary, re.I):
            if any(int(y) < day.year for y in years):
                continue
        picks.append((stamp, ident, {"id": ident, "title": headline,
            "summary": summary, "sources": hosts[:3], "source_urls": urls,
            "category": str(item.get("kategorija", "")),
            "published_date": stamp.date().isoformat(), "published_at": stamp.isoformat(),
            "title_key": key}))
    picks.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return picks[0][2] if picks else None


def release_tag(day, hour):
    return f"standard-reel-{hour}-{day.isoformat()}"


def apply_used_metadata(meta, ids, titles, source_sets=None):
    story = meta.get("vest")
    if not isinstance(story, dict):
        raise ValueError("Release metadata lacks article")
    ident, headline = story.get("id"), story.get("title")
    if isinstance(ident, str) and ID_PATTERN.fullmatch(ident):
        ids.add(ident)
    if isinstance(headline, str) and headline.strip():
        titles.add(title_key(headline))
    if source_sets is not None:
        links = url_keys(story.get("source_urls"))
        if len(links) >= 2:
            source_sets.add(links)


def collect_recent_used(day):
    """Fail closed if a prior release exists but its editorial metadata is unreadable."""
    ids, titles, source_sets = set(), set(), set()
    wanted = []
    for date in (day - dt.timedelta(days=1), day):
        for hour in SLOTS:
            wanted.append((release_tag(date, hour), "standard-manifest.json"))
        for hour in ("11", "14"):
            wanted.append((f"premium-{hour}-{date.isoformat()}", f"TRAG24-{hour}-{date.isoformat()}.json"))
    with tempfile.TemporaryDirectory() as tmp:
        for tag, filename in wanted:
            result = subprocess.run(
                ["gh", "release", "view", tag, "--repo", REPO, "--json", "isDraft,assets"],
                capture_output=True, text=True, timeout=15)
            if result.returncode != 0:
                if "release not found" in result.stderr.lower() or "http 404" in result.stderr.lower():
                    continue
                raise RuntimeError("Cannot safely check recent publication ledger")
            meta = json.loads(result.stdout)
            if meta.get("isDraft") is True:
                continue
            if filename not in {x.get("name") for x in meta.get("assets", [])}:
                raise RuntimeError("Public release missing editorial metadata")
            destination = Path(tmp) / tag
            destination.mkdir()
            subprocess.run(["gh", "release", "download", tag, "--repo", REPO,
                            "--pattern", filename, "--dir", str(destination)],
                           check=True, timeout=25, capture_output=True)
            apply_used_metadata(json.loads((destination / filename).read_text(encoding="utf-8")), ids, titles, source_sets)
    return ids, titles, source_sets


def public_article_ready(ident):
    """Do not promote an article until the exact canonical public URL exists."""
    if not ID_PATTERN.fullmatch(ident):
        return False
    url = "https://www.trag24.rs/analiza/" + ident + ".html"
    try:
        with urlopen(Request(url, headers={"User-Agent": "TRAG24/1.0 (+https://www.trag24.rs/)"}),
                     timeout=12) as response:
            page = response.read(100000).decode("utf-8", errors="replace")
            return (response.status == 200 and response.url == url and
                    '<link rel="canonical" href="' + url + '">' in page)
    except (OSError, ValueError):
        return False


def make_standard_card(day, hour, story):
    if hour not in SLOTS:
        raise ValueError("Unknown supplemental slot")
    PROGRAMS[hour] = {"title": "TRAG 24 VESTI", "subtitle": "AKTUELNO IZ SRBIJE I SVETA",
                      "accent": "#D5B472", "category": "REDOVNE VESTI"}
    return make_card(hour, day, story)


def build_packet(day, hour, story, video, run_id, approved=False):
    if hour not in SLOTS or not str(run_id).isdecimal() or int(run_id) < 1:
        raise ValueError("Invalid slot or run ID")
    if not isinstance(story, dict) or not ID_PATTERN.fullmatch(str(story.get("id", ""))):
        raise ValueError("Missing article identity")
    sources = list(dict.fromkeys(story.get("sources", [])))
    source_hosts = {urlsplit(u).hostname.lower().removeprefix("www.") for u in verified_urls(story.get("source_urls"))}
    deadline = dt.datetime.combine(day, dt.time(int(hour)), TZ)
    stamp = dt.datetime.fromisoformat(story["published_at"])
    if stamp.tzinfo is None or not deadline - WINDOW <= stamp <= deadline:
        raise ValueError("Article is stale or future-dated")
    if (len(sources) < 2 or not set(sources).issubset(source_hosts)
            or not story.get("title") or not story.get("summary")):
        raise ValueError("Insufficient verified sources")
    if not video.is_file() or video.suffix != ".mp4" or video.stat().st_size < 20000:
        raise ValueError("Missing valid video")
    code = hour + "00"
    key = f"trag24:{'LIVE' if approved else 'PREVIEW'}:{day.isoformat()}:{code}"
    stamp = dt.datetime.combine(day, dt.time(int(hour)), TZ)
    canonical = "https://www.trag24.rs/analiza/" + story["id"] + ".html"
    caption = f"TRAG 24 | REDOVNE VESTI\n\n{story['title']}\n\n{canonical}\nPregled objavljenih izvora; navodi nisu nezavisno potvrđeni.\n#TRAG24 #Vesti"
    return {
        "schema": "trag24.make.premium.v1",
        "mode": "PRODUCTION" if approved else "PREVIEW_ONLY",
        "publish_enabled": bool(approved), "test_only": not bool(approved),
        "date": day.isoformat(), "timezone": "Europe/Belgrade", "repository": REPO,
        "github_run_id": str(run_id), "artifact_name": f"TRAG24-STANDARD-{hour}", "content_ready": 1,
        "posts": [{"id": key, "program": code, "title": "REDOVNE VESTI", "event_date": day.isoformat(),
            "content_date": story["published_date"], "timezone": "Europe/Belgrade",
            "planned_local_time": stamp.isoformat(), "headline": story["title"], "caption": caption,
            "media_file": video.name, "cover_file": video.with_suffix(".png").name,
            "media_url": (f"https://github.com/{REPO}/releases/download/{release_tag(day, hour)}/{video.name}" if approved else None),
            "duration_seconds": 15, "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
            "sources": sources, "editorial_status": "READY" if approved else "HOLD_REVIEW",
            "publishing_enabled": bool(approved),
            "destinations": {p: {"idempotency_key": f"{key}:{p}", "status": "READY" if approved else "HOLD_REVIEW"}
                for p in ("facebook", "instagram")}}],
        "notice": "Supplemental Reels only: Facebook and Instagram. No TikTok delivery."
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--program", choices=SLOTS, required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--video")
    p.add_argument("--github-run-id")
    p.add_argument("--approved", action="store_true")
    args = p.parse_args()
    day, hour = dt.date.fromisoformat(args.date), args.program
    stem = f"TRAG24-{hour}-{day.isoformat()}"
    manifest = OUT / "standard-manifest.json"
    if args.video:
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        if metadata["datum"] != day.isoformat() or metadata["sat"] != hour + ":00":
            raise ValueError("Wrong manifest for slot")
        packet = build_packet(day, hour, metadata["vest"], Path(args.video),
                              args.github_run_id, args.approved)
        (OUT / "standard-make.json").write_text(json.dumps(packet, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        return
    ids, titles, source_sets = collect_recent_used(day)
    # Preserve likely 11:00 and 14:00 themes for the unchanged premium programs.
    for scheduled in ("11", "14"):
        upcoming = choose(scheduled, day)
        if upcoming:
            apply_used_metadata({"vest": upcoming}, ids, titles, source_sets)
    published = json.loads(DATA.read_text(encoding="utf-8"))
    article = None
    for _ in range(4):
        candidate = select_article(published, day, hour, ids, titles, source_sets)
        if candidate is None:
            break
        if public_article_ready(candidate["id"]):
            article = candidate
            break
        ids.add(candidate["id"])
    if article is None:
        print("SKIP: nema nove prikladne objavljene teme sa dva izvora")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    make_standard_card(day, hour, article).save(OUT / (stem+".png"), optimize=True)
    metadata = {"schema": "trag24.standard.manifest.v1", "datum": day.isoformat(),
                "sat": hour+":00", "program": "REDOVNE VESTI", "vest": article}
    manifest.write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("OK:", article["id"])


if __name__ == "__main__":
    main()
