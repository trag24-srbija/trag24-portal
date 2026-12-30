"""Render distinct square TRAG 24 football preview cards, without AI credits."""
import datetime as dt
import hashlib
import io
import re
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont, ImageOps

SIZE = 1080
NAVY = "#101d30"
GOLD = "#e8c57b"
WHITE = "#fffdf8"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
LOCAL = ZoneInfo("Europe/Belgrade")

def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)

def wrap(draw, text, face, width):
    lines, line = [], ""
    for word in text.split():
        if draw.textlength(word, font=face) > width:
            raise ValueError("Unbreakable headline word")
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=face) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines

def render_card(row, root):
    root = Path(root)
    match_id = row["id"]
    # Preserve the already published Inter–Sassuolo GUID and archive links.
    # Only this existing fixture has a legacy 17-character hex identifier.
    legacy = match_id == "si-4caf74998a62cdcb7" and row.get("fixture_id") == 558476
    if not legacy and not re.fullmatch(r"si-[0-9a-f]{16}", match_id):
        raise ValueError("Invalid match identifier")
    title = " ".join(row["title"].split())
    if not 12 <= len(title) <= 140:
        raise ValueError("Invalid headline")
    kickoff = dt.datetime.fromisoformat(row["kickoff"].replace("Z", "+00:00"))
    if kickoff.tzinfo is None:
        raise ValueError("Missing match timezone")
    when = kickoff.astimezone(LOCAL).strftime("%d.%m. · %H:%M")
    league = " ".join(row["league"].split())
    picture = root / "assets/rubrike/sport.webp"
    digest = hashlib.sha256(("v1|" + title + "|" + when + "|" + league).encode() + picture.read_bytes()).hexdigest()[:12]
    rel = Path("assets/sportski-insajder") / f"{match_id}-{digest}.jpg"
    path = root / rel
    if path.is_file():
        try:
            with Image.open(path) as previous:
                if previous.format == "JPEG" and previous.size == (SIZE, SIZE):
                    previous.verify()
                    return rel.as_posix(), path.stat().st_size
        except (OSError, ValueError, SyntaxError):
            pass
    canvas = Image.new("RGB", (SIZE, SIZE), NAVY)
    with Image.open(picture) as source:
        art = ImageOps.fit(source.convert("RGB"), (1080, 490), method=Image.Resampling.LANCZOS)
    canvas.paste(art, (0, 0))
    shade = Image.new("RGBA", (1080, 490), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(490):
        alpha = max(0, int(210 * (y - 280) / 210))
        sd.line((0, y, 1080, y), fill=(16, 29, 48, alpha))
    canvas.paste(shade, (0, 0), shade)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((48, 42, 273, 110), radius=13, fill=NAVY)
    draw.text((66, 51), "TRAG", font=font(41, True), fill=WHITE)
    draw.text((199, 51), "24", font=font(41, True), fill=GOLD)
    draw.rounded_rectangle((780, 45, 1030, 98), radius=9, fill=NAVY)
    draw.text((806, 56), "AI ilustracija", font=font(27, True), fill=WHITE)
    draw.rectangle((0, 485, 1080, 493), fill=GOLD)
    draw.text((66, 522), "SPORTSKI INSAJDER", fill=GOLD, font=font(35, True))
    draw.text((66, 582), f"{league}  •  {when}", fill="#d7e2ef", font=font(30))
    for size in range(61, 35, -1):
        face = font(size, True)
        try:
            lines = wrap(draw, title, face, 948)
        except ValueError:
            continue
        spacing = int(size * 1.24)
        if len(lines) * spacing <= 325:
            break
    else:
        raise ValueError("Headline does not fit")
    y = 654
    for line in lines:
        draw.text((66, y), line, font=face, fill=WHITE)
        y += spacing
    draw.line((66, 1004, 1014, 1004), fill=GOLD, width=2)
    draw.text((66, 1024), "www.trag24.rs", font=font(27, True), fill=GOLD)
    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=87, optimize=True, progressive=False)
    raw = out.getvalue()
    if len(raw) > 300_000:
        out = io.BytesIO()
        canvas.save(out, format="JPEG", quality=76, optimize=True, progressive=False)
        raw = out.getvalue()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
    return rel.as_posix(), len(raw)
