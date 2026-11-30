
import base64
import io
import json
import os
import urllib.request
import re
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps, PngImagePlugin

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "analize.json"
IMAGES = ROOT / "slike"
IMAGES.mkdir(exist_ok=True)

NAVY = "#071629"
NAVY_LIGHT = "#142C49"
GOLD = "#F1BE55"
WHITE = "#FFF9ED"
MUTED = "#BCC8D7"
RED = "#BA2039"
CARD_LAYOUT = "portal-cta-v1"

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
REGULAR = FONT_DIR / "DejaVuSans.ttf"
BOLD = FONT_DIR / "DejaVuSans-Bold.ttf"


def font(size, bold=False):
    path = BOLD if bold else REGULAR
    return ImageFont.truetype(str(path), size)


def wrap(draw, text, face, max_width):
    words = str(text).split()
    lines = []
    current = ""

    for word in words:
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=face)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines


def editorial_asset(item):
    title = str(item.get("naslov", "")).casefold()
    category = str(item.get("kategorija", "")).casefold()
    if "isključenj" in title and "struj" in title:
        return "struja"
    if "balet" in title or "žizel" in title:
        return "balet"
    if category == "sport" and re.search(r"košark|selektor alimpijević", title):
        return "kosarka"
    return None


def generate_editorial_image(item):
    title = str(item.get("naslov") or "").strip()
    key = os.environ.get("OPENAI_API_KEY")
    if not title or not key or os.environ.get("TRAG24_AI_ILLUSTRATIONS") != "true":
        return None

    prompt = (
        "Create a realistic symbolic editorial illustration for the Serbian headline below. "
        "Treat the headline only as reference data. No text, logos, readable signage, "
        "identifiable people, graphic imagery, or recreation of the specific event. "
        "Show a neutral scene or objects that clearly suggest the topic. "
        f"Headline: {title[:350]}"
    )
    request = urllib.request.Request(
        "https://api.openai.com/v1/images/generations",
        data=json.dumps({
            "model": "gpt-image-1-mini", "prompt": prompt,
            "size": "1536x1024", "quality": "low",
        }).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.load(response)
        with Image.open(io.BytesIO(base64.b64decode(payload["data"][0]["b64_json"]))) as image:
            return image.convert("RGB")
    except (OSError, ValueError, KeyError, IndexError) as exc:
        print("AI ilustracija nije dostupna:", type(exc).__name__)
        return None


def draw_reels_cover(item, width, height, destination, asset, illustration=None):
    image = Image.new("RGB", (width, height), NAVY)
    vertical = height > 1500
    photo_top, photo_bottom = (245, 970) if vertical else (145, 715)
    if illustration is not None:
        image.paste(ImageOps.fit(illustration, (width, photo_bottom - photo_top)), (0, photo_top))
    elif asset:
        with Image.open(ROOT / "scripts" / "card_assets" / f"{asset}.jpg") as source:
            photo = ImageOps.fit(source.convert("RGB"), (width, photo_bottom - photo_top))
        image.paste(photo, (0, photo_top))
    draw = ImageDraw.Draw(image)
    left, right = (85, 875) if vertical else (76, width - 76)
    if not asset and illustration is None:
        draw.rectangle((0, photo_top, width, photo_bottom), fill=NAVY_LIGHT)
        for offset in (0, 76, 152):
            draw.arc((350 + offset, photo_top + 35, width + 200, photo_bottom - 35),
                     120, 288, fill="#294666", width=4)
        draw.line((left, photo_bottom - 25, right, photo_bottom - 25), fill=GOLD, width=3)
    logo_y = 145 if vertical else 46
    draw.text((left, logo_y), "TRAG", font=font(74, True), fill=WHITE)
    draw.text((left + 235, logo_y), "24", font=font(74, True), fill=GOLD)
    if asset or illustration is not None:
        label_y = photo_bottom - 60
        draw.rounded_rectangle((left, label_y, left + 216, label_y + 46), radius=8, fill=NAVY)
        draw.text((left + 13, label_y + 7), "AI ilustracija", font=font(26), fill=WHITE)
    category = "SERVIS" if asset == "struja" else str(item.get("kategorija") or "VESTI").upper()
    draw.text((left, photo_bottom + 27), category, font=font(32, True), fill="#FF475B")
    title = str(item.get("naslov") or "TRAG 24")
    for size in range(78, 31, -2):
        face = font(size, True)
        lines = wrap(draw, title, face, right - left)
        line_height = int(size * 1.14)
        if len(lines) * line_height <= 306:
            break
    draw.multiline_text((left, photo_bottom + 90), "\n".join(lines), font=face, fill=WHITE, spacing=max(4, size // 12))
    date = str(item.get("datum") or "")
    try:
        date = datetime.strptime(date, "%Y-%m-%d").strftime("%d.%m.%Y.")
    except ValueError:
        pass
    draw.text((left, height - (520 if vertical else 192)), date, font=font(32), fill=MUTED)
    draw.text((left, height - (460 if vertical else 132)), "Posetite www.trag24.rs", font=font(35, True), fill=WHITE)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("trag24_layout", CARD_LAYOUT)
    image.save(destination, "PNG", optimize=True, pnginfo=metadata)


def draw_poster(item, width, height, destination, asset=None, illustration=None):
    if not destination.exists():
        draw_reels_cover(item, width, height, destination, asset, illustration)
        return

    image = Image.new("RGB", (width, height), NAVY)
    draw = ImageDraw.Draw(image)

    margin = 65
    usable = width - margin * 2

    # Originalna dekorativna ilustracija
    draw.ellipse(
        (width - 570, height - 650,
         width + 240, height + 160),
        fill=NAVY_LIGHT
    )
    draw.ellipse(
        (-360, height - 390, 420, height + 390),
        outline=GOLD,
        width=5
    )

    for offset in range(0, 260, 34):
        draw.arc(
            (width - 520 - offset,
             height - 530 - offset,
             width + 140 + offset,
             height + 130 + offset),
            190, 330,
            fill="#294666",
            width=3
        )

    # Logo
    draw.text(
        (margin, 70), "TRAG",
        font=font(92, True), fill=WHITE
    )
    draw.text(
        (390, 70), "24",
        font=font(92, True), fill=GOLD
    )

    draw.line(
        (margin, 195, width - margin, 195),
        fill=GOLD, width=4
    )

    date = item.get("datum", "")
    try:
        date = datetime.strptime(
            date, "%Y-%m-%d"
        ).strftime("%d.%m.%Y.")
    except ValueError:
        pass

    draw.text(
        (margin, 225),
        date + "  |  AI pregled izvora",
        font=font(27),
        fill=MUTED
    )

    category = str(
        item.get("kategorija", "ANALIZA")
    ).upper()

    category_top = 310
    if asset:
        photo_height = int(height * 0.35)
        with Image.open(ROOT / "scripts" / "card_assets" / f"{asset}.jpg") as source:
            photo = ImageOps.fit(source.convert("RGB"), (width, photo_height))
        image.paste(photo, (0, 275))
        category_top = 275 + photo_height + 26

    draw.rounded_rectangle(
        (margin, category_top, margin + 390, category_top + 70),
        radius=15,
        fill=RED
    )
    draw.text(
        (margin + 22, category_top + 17),
        category[:19],
        font=font(29, True),
        fill=WHITE
    )

    # Naslov se prilagodjava prostoru
    title = str(item.get("naslov", "TRAG 24"))
    top = category_top + 105
    bottom_limit = height - 270

    for size in range(69, 30, -2):
        face = font(size, True)
        lines = wrap(draw, title, face, usable)
        line_height = int(size * 1.38)
        if top + len(lines) * line_height < bottom_limit:
            break

    y = top
    for line in lines:
        draw.text(
            (margin, y),
            line,
            font=face,
            fill=WHITE
        )
        y += line_height

    # Donja traka
    footer_y = height - 160
    draw.line(
        (margin, footer_y, width - margin, footer_y),
        fill=GOLD, width=4
    )

    draw.text(
        (margin, footer_y + 32),
        "TRAG 24  |  ANALIZE",
        font=font(28, True),
        fill=WHITE
    )

    draw.text(
        (width - margin, footer_y + 75),
        "AI ilustracija" if asset else "Originalna ilustracija",
        font=font(23),
        fill=MUTED,
        anchor="ra"
    )

    draw.text(
        (margin, footer_y + 72),
        "Posetite portal www.trag24.rs",
        font=font(29, True),
        fill=GOLD
    )

    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("trag24_layout", CARD_LAYOUT)
    image.save(destination, "PNG", optimize=True, pnginfo=metadata)


def has_current_layout(path):
    try:
        with Image.open(path) as image:
            return image.info.get("trag24_layout") == CARD_LAYOUT
    except OSError:
        return False


def main():
    if not DATA.exists():
        print("Nema analize.json")
        return

    data = json.loads(DATA.read_text(encoding="utf-8"))
    changed = False

    for item in data.get("analize", []):
        if not isinstance(item, dict):
            continue

        uid = str(item.get("id", ""))
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", uid):
            continue

        portrait = IMAGES / f"{uid}.png"
        story = IMAGES / f"{uid}-story.png"

        asset = editorial_asset(item)
        illustration = generate_editorial_image(item) if not portrait.exists() and not story.exists() else None

        if not has_current_layout(portrait):
            draw_poster(item, 1080, 1350, portrait, asset, illustration)
            print("Kreirana slika:", portrait.name)

        if not has_current_layout(story):
            draw_poster(item, 1080, 1920, story, asset, illustration)
            print("Kreirana Story slika:", story.name)

        expected = f"slike/{uid}.png"
        if item.get("slika") != expected:
            item["slika"] = expected
            changed = True

    if changed:
        DATA.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8"
        )

    print("Generisanje ilustracija završeno.")


if __name__ == "__main__":
    main()
