

#!/usr/bin/env python3
from copy import deepcopy
import datetime as dt
import email.utils
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from editorial_hold import hold_analysis
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analiza"
BASE = "https://www.trag24.rs/"
MEDIA_NS = "http://search.yahoo.com/mrss/"
ET.register_namespace("media", MEDIA_NS)

HEADINGS = {
    "ŠTA SE DOGODILO",
    "HRONOLOGIJA",
    "ŠTA NAVODE IZVORI",
    "ŠTA JE POTVRĐENO",
    "ŠTA NIJE POTVRĐENO",
    "ŠTA OSTAJE OTVORENO",
}


def esc(value):
    return html.escape(str(value), quote=True)


def valid_image(item):
    relative = str(
        item.get("slika") or item.get("image") or ""
    ).strip()

    if re.fullmatch(
        r"slike/[a-zA-Z0-9_-]+\.(png|jpg|jpeg|webp)",
        relative
    ):
        file = ROOT / relative
        if file.is_file():
            return (
                relative,
                BASE + quote(relative, safe="/") + "?v=" + hashlib.sha256(file.read_bytes()).hexdigest()[:12],
                file.stat().st_size,
            )

    return (
        "share.jpg",
        BASE + "share.jpg",
        (ROOT / "share.jpg").stat().st_size,
    )


def paragraphs(item):
    data = item.get("tekst", [])
    return data if isinstance(data, list) else [data]


def summary(item):
    for part in paragraphs(item):
        text = re.sub(
            r"\s+", " ",
            html.unescape(str(part))
        ).strip()
        text = re.sub(
            r"^[^:]{3,45}:\s*", "", text
        )
        if len(text) > 25:
            return text[:330].rstrip() + (
                "…" if len(text) > 330 else ""
            )
    return "Najnovija analiza portala TRAG 24."


def article_body(item):
    chunks = []

    for value in paragraphs(item):
        value = str(value).strip()
        match = re.match(
            r"^([^:]{3,50}):\s*(.*)$",
            value,
            re.S
        )

        if match and match.group(1).strip().upper() in HEADINGS:
            chunks.append(
                f"<h2>{esc(match.group(1).strip())}</h2>"
            )
            if match.group(2).strip():
                chunks.append(
                    f"<p>{esc(match.group(2).strip())}</p>"
                )
        elif value:
            chunks.append(f"<p>{esc(value)}</p>")

    sources = item.get("izvori", [])
    if isinstance(sources, list):
        links = [
            f'<li><a href="{esc(url)}" '
            f'rel="noopener noreferrer" target="_blank">'
            f'{esc(url)}</a></li>'
            for url in sources
            if isinstance(url, str)
            and url.startswith("https://")
        ]
        if links:
            chunks.append(
                "<h2>Izvori</h2><ul>"
                + "".join(links) + "</ul>"
            )

    chunks.append(
        '<p class="notice">'
        'Ova analiza je pripremljena uz pomoć '
        'veštačke inteligencije na osnovu '
        'javno dostupnih izvora. Navodi izvora '
        'nisu nužno nezavisno potvrđeni.'
        '</p>'
    )

    return "\n".join(chunks)


def display_date(item):
    date = str(item.get("datum", ""))
    if item.get("objavljeno_u"):
        try:
            stamp = dt.datetime.fromisoformat(
                str(item["objavljeno_u"]).replace("Z", "+00:00")
            )
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=dt.timezone.utc)
            return stamp.astimezone(
                ZoneInfo("Europe/Belgrade")
            ).strftime("%d.%m.%Y. u %H:%M")
        except (ValueError, TypeError):
            pass
    return date


def homepage_analytics():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    def section(label):
        result = re.search(
            rf"<!-- TRAG24 ANALYTICS {label} -->(.*?)<!-- /TRAG24 ANALYTICS {label} -->",
            page, re.S,
        )
        # In case the shared template is missing, do not load analytics.
        return result.group(1).strip() if result else ""
    return section("HEAD"), section("BANNER")


def write_page(item, uid, image_path, image_url, analytics):
    title = str(item["naslov"]).strip()
    page_url = (
        BASE + "analiza/" + quote(uid) + ".html"
    )
    date = display_date(item)
    author = str(item.get("autor", "TRAG 24"))
    description = summary(item)
    category = str(item.get("kategorija") or "Analize")
    asset = {
        "politika": "politika",
        "hronika": "hronika",
        "društvo": "drustvo",
        "sport": "sport",
        "ekonomija": "ekonomija",
        "zabava": "zabava",
        "vreme": "vreme",
        "vremenska prognoza": "vreme",
        "kultura": "zabava",
        "privreda": "ekonomija",
    }.get(category.strip().casefold(), "sve-vesti")
    image_src = f"../assets/rubrike/{asset}.webp"
    source_footer = ""
    for source in item.get("izvori") or []:
        if not isinstance(source, str) or not source.startswith(("https://", "http://")):
            continue
        try:
            domain = urlsplit(source).hostname
        except ValueError:
            continue
        if domain:
            source_footer = (
                f'<div class="analysis-source"><span>Izvor: {esc(domain.removeprefix("www."))}</span>'
                f'<a href="{esc(source)}" target="_blank" rel="noopener noreferrer">Pročitaj izvor ↗</a></div>'
            )
            break

    image_size = (
        ("1200", "630")
        if image_path == "share.jpg"
        else ("1080", "1350")
    )

    image_type = (
        "image/jpeg"
        if image_path.lower().endswith((".jpg", ".jpeg"))
        else "image/png"
    )

    page = f'''<!DOCTYPE html>
<html lang="sr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | TRAG 24</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(page_url)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="TRAG 24">
<meta property="og:url" content="{esc(page_url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{esc(image_url)}">
<meta property="og:image:secure_url" content="{esc(image_url)}">
<meta property="og:image:type" content="{image_type}">
<meta property="og:image:width" content="{image_size[0]}">
<meta property="og:image:height" content="{image_size[1]}">
<meta name="twitter:card" content="summary_large_image">
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f3f4f6;color:#142238;font-family:Arial,sans-serif}}
header,footer{{background:#142238;color:white;padding:24px 20px}}
header strong{{font-size:27px}}
header p{{color:#cad4df}}
main{{max-width:820px;margin:25px auto;background:white;padding:30px;line-height:1.75}}
h1{{font-size:clamp(27px,4vw,39px);line-height:1.25}}
h2{{font-size:23px;margin-top:27px}}
p,li{{font-size:17px}}
a{{color:#a92338;overflow-wrap:anywhere}}
.meta{{color:#657389;font-size:14px}}
.notice{{font-size:13px;color:#637083;border-top:1px solid #e2e8f0;padding-top:15px}}
footer a{{color:white}}
</style>
<link rel="stylesheet" href="../analysis-cover.css">
{analytics[0]}
</head>
<body>
<header>
<strong>TRAG 24</strong>
<p>Srbija. Činjenice. Događaji.</p>
</header>
<main>
<a href="../index.html" style="display:inline-block;background:#b92336;color:#fff;padding:12px 18px;border-radius:10px;text-decoration:none;font-weight:700;margin-bottom:12px">← Sve vesti</a>
<div class="analysis-cover">
<img src="{esc(image_src)}" alt="">
<span class="analysis-brand" aria-hidden="true">TRAG <b>24</b></span>
<span class="analysis-label">AI ilustracija</span>
<div class="analysis-panel">
<div class="analysis-meta"><span class="analysis-category">{esc(category.upper())}</span><span>{esc(date)}</span></div>
<h1>{esc(title)}</h1>
</div>
{source_footer}
</div>
<p class="meta">{esc(date)} · {esc(author)}</p>
{article_body(item)}
</main>
<footer>
TRAG 24 | <a href="../">Najnovije vesti</a> | <a href="../politika-privatnosti.html">Politika privatnosti</a> | <a href="../?analitika=podesavanja">Podešavanja analitike</a>
</footer>
{analytics[1]}
</body>
</html>
'''

    destination = OUT / (uid + ".html")
    if (
        not destination.is_file()
        or destination.read_text(encoding="utf-8") != page
    ):
        destination.write_text(
            page, encoding="utf-8"
        )

    return page_url


def budget_feed(feed, now):
    """Isolate one current, small, already-cleared item for Make Free."""
    result = deepcopy(feed)
    channel = result.find("channel")
    entries = []
    timezone = ZoneInfo("Europe/Belgrade")
    local_day = now.astimezone(timezone).date()
    for entry in channel.findall("item"):
        channel.remove(entry)
        try:
            stamp = email.utils.parsedate_to_datetime(entry.findtext("pubDate") or "")
            enclosure = entry.find("enclosure")
            if enclosure is None:
                continue
            size = int(enclosure.get("length", "0"))
            media = urlsplit(enclosure.get("url", ""))
            if (not stamp.tzinfo
                    or not now - dt.timedelta(hours=24) <= stamp <= now
                    or stamp.astimezone(timezone).date() != local_day
                    or not 0 < size <= 4_750_000
                    or media.scheme != "https" or media.netloc != "www.trag24.rs"
                    or not enclosure.get("type", "").startswith("image/")):
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        entries.append((stamp, entry))
    if entries:
        channel.append(max(entries, key=lambda t: t[0])[1])
    return result


def generate():
    data = json.loads(
        (ROOT / "analize.json").read_text(
            encoding="utf-8"
        )
    )

    analytics = homepage_analytics()
    OUT.mkdir(exist_ok=True)
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")

    for key, value in (
        ("title", "TRAG 24 - Analize"),
        ("link", BASE + "analize.html"),
        ("description", "Analize i pregledi izvora TRAG 24"),
        ("language", "sr-RS"),
    ):
        ET.SubElement(channel, key).text = value

    story_rss = deepcopy(rss)
    story_channel = story_rss.find("channel")
    story_channel.find("title").text = "TRAG 24 - Analize Story"
    story_channel.find("description").text = "Vertikalne kartice analiza TRAG 24"

    processed = set()
    published = 0

    for item in sorted(
        data.get("analize", []),
        key=lambda a: str(a.get("objavljeno_u") or a.get("datum", "")),
        reverse=True
    ):
        if not isinstance(item, dict):
            continue
        if item.get('status') == 'zadrzano_za_urednika':
            uid = str(item.get('id', ''))
            if re.fullmatch(r'ai-[a-z0-9]+', uid):
                old_page = OUT / (uid + '.html')
                held_page = ('<!doctype html><html lang="sr"><meta charset="utf-8">'
                             '<meta name="robots" content="noindex">'
                             '<title>Vest na proveri | TRAG 24</title>'
                             '<main><h1>Vest je privremeno povučena radi uredničke provere.</h1>'
                             '<a href="../analize.html">Nazad na Analize</a></main></html>\n')
                if old_page.is_file() and old_page.read_text(encoding='utf-8') != held_page:
                    old_page.write_text(held_page, encoding='utf-8')
            continue
        if item.get('status') != 'objavljeno':
            continue

        uid = str(item.get("id", "")).strip()
        title = str(item.get("naslov", "")).strip()

        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+", uid)
            or not title
            or uid in processed
        ):
            continue

        processed.add(uid)

        image_path, image_url, image_size = (
            valid_image(item)
        )

        page_url = write_page(
            item, uid, image_path, image_url, analytics
        )

        if published >= 30 or (uid.startswith("ai-") and hold_analysis(item)):
            continue

        published += 1

        entry = ET.SubElement(channel, "item")
        ET.SubElement(entry, "title").text = title
        ET.SubElement(entry, "link").text = page_url
        ET.SubElement(
            entry, "guid",
            {"isPermaLink": "false"}
        ).text = uid

        ET.SubElement(
            entry, "description"
        ).text = summary(item)

        ET.SubElement(
            entry, f"{{{MEDIA_NS}}}content",
            {"url": image_url, "medium": "image"}
        )

        ET.SubElement(
            entry, "enclosure",
            {
                "url": image_url,
                "type": (
                    "image/png"
                    if image_path.endswith(".png")
                    else "image/jpeg"
                ),
                "length": str(image_size),
            }
        )

        try:
            stamp = dt.datetime.fromisoformat(
                str(item.get("objavljeno_u") or item.get("datum", "")).replace(
                    "Z", "+00:00"
                )
            )
            if stamp.tzinfo is None:
                stamp = stamp.replace(
                    tzinfo=dt.timezone.utc
                )

            ET.SubElement(
                entry, "pubDate"
            ).text = email.utils.format_datetime(
                stamp
            )
        except (ValueError, TypeError):
            pass

        story_path = ROOT / "slike" / f"{uid}-story.png"
        if story_path.is_file():
            story_url = (
                BASE + f"slike/{uid}-story.png?v="
                + hashlib.sha256(story_path.read_bytes()).hexdigest()[:12]
            )
            story_entry = deepcopy(entry)
            story_entry.find(f"{{{MEDIA_NS}}}content").set("url", story_url)
            story_entry.find("enclosure").attrib.update({
                "url": story_url,
                "type": "image/png",
                "length": str(story_path.stat().st_size),
            })
            story_channel.append(story_entry)

    now = dt.datetime.now(dt.timezone.utc)
    for filename, feed in (
        ("analize-free-feed.xml", budget_feed(rss, now)),
        ("analize-free-story-feed.xml", budget_feed(story_rss, now)),
        ("analize-feed.xml", rss),
        ("analize-story-feed.xml", story_rss),
    ):
        ET.indent(feed, space="  ")
        ET.ElementTree(feed).write(
            ROOT / filename,
            encoding="utf-8",
            xml_declaration=True,
        )

    print(
        f"TRAG 24: {len(processed)} stranica, "
        f"{published} RSS vesti."
    )


if __name__ == "__main__":
    generate()
