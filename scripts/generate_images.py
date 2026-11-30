
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, PngImagePlugin

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "analize.json"
IMAGES = ROOT / "slike"
IMAGES.mkdir(exist_ok=True)

NAVY = "#071629"
NAVY_LIGHT = "#142C49"
WHITE = "#FFF9ED"
RED = "#BA2039"
CARD_LAYOUT = "editorial-glass-v4"
VALID_LAYOUTS = {CARD_LAYOUT}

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


HD_CATEGORIES = {
    "politika": "politika",
    "društvo": "drustvo",
    "sport": "sport",
    "hronika": "hronika",
    "vreme": "vreme",
    "vremenska prognoza": "vreme",
    "zabava": "zabava",
    "kultura": "zabava",
    "ekonomija": "ekonomija",
    "privreda": "ekonomija",
}


def select_editorial_image(item):
    category = str(item.get("kategorija") or "").strip().casefold()
    title = str(item.get("naslov") or "").casefold()
    region = str(item.get("region") or "").strip().casefold()
    if category == "sport" and re.search(r"košark|evrolig|alimpijević|\bnba\b", title):
        choice = "kosarka"
    elif category == "sport" and re.search(r"tenis|đoković|vimbldon|rolan garos", title):
        choice = "tenis"
    elif region == "svet" or category == "svet":
        if re.search(r"diplomat|pregovor|samit|bilateral", title):
            choice = "diplomatija"
        elif category == "politika":
            choice = "svetska-politika"
        else:
            choice = "svet"
    elif category in {"vreme", "vremenska prognoza"} and re.search(r"sneg|snež|mećav", title):
        choice = "sneg"
    elif category in {"društvo", "servis", "servisne informacije"} and re.search(
        r"bez struje|isključenj\w* struj|elektrodistribucij", title
    ):
        choice = "struja"
    elif category in {"društvo", "servis", "servisne informacije"} and re.search(
        r"bez vode|vodovod|vodosnabdev|prekid isporuke vode", title
    ):
        choice = "voda"
    elif category in {"društvo", "servis", "servisne informacije"} and re.search(
        r"radovi na (put|auto-put|autoput)|asfaltir|rekonstrukcij\w* ulic", title
    ):
        choice = "radovi"
    elif category in {"društvo", "servis", "servisne informacije"} and re.search(
        r"tramvaj|gradski prevoz", title
    ):
        choice = "servis"
    else:
        choice = HD_CATEGORIES.get(category)
    assets = ROOT / "scripts" / "card_assets"
    candidates = (choice, "studio") if choice else ("studio",)
    for candidate in candidates:
        try:
            with Image.open(assets / f"hd-{candidate}.jpg") as photo:
                if min(photo.size) >= 1080:
                    photo = photo.convert("RGB")
                    if candidate == "studio":
                        # The card draws its own wordmark, address and AI label.
                        photo = photo.crop((0, 174, photo.width, 1115))
                    return photo
        except OSError:
            continue
    return None


def draw_poster(item, width, height, destination, asset=None, illustration=None):
    image = Image.new("RGB", (width, height), NAVY)
    vertical = height > 1500
    photo_bottom = round(height * (0.82 if vertical else 0.88))
    left, right = (76, width - 145) if vertical else (52, width - 52)
    if illustration is not None:
        photo = ImageOps.fit(illustration, (width, photo_bottom), Image.Resampling.LANCZOS,
                             centering=(0.5, 0.25))
        image.paste(photo, (0, 0))
    else:
        ImageDraw.Draw(image).rectangle((0, 0, width, photo_bottom), fill=NAVY_LIGHT)

    panel_top = round(height * (0.51 if vertical else 0.49))
    panel_bottom = photo_bottom - 15
    panel_left, panel_right = left - 23, right + 23
    overlay = Image.new("RGBA", image.size)
    glass = ImageDraw.Draw(overlay)
    glass.rounded_rectangle(
        (panel_left, panel_top, panel_right, panel_bottom),
        radius=24, fill=(8, 29, 58, 227), outline=(105, 164, 205, 240), width=3
    )
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(image)
    logo_top = 140 if vertical else 53
    logo_font = font(66, True)
    draw.text((left, logo_top), "TRAG", font=logo_font, fill=WHITE,
              anchor="lt", stroke_width=2, stroke_fill=NAVY)
    badge_x = left + round(draw.textlength("TRAG", font=logo_font)) + 12
    draw.rounded_rectangle((badge_x, logo_top - 8, badge_x + 110, logo_top + 58), radius=7, fill=RED)
    draw.text((badge_x + 55, logo_top + 25), "24", font=logo_font, fill=WHITE, anchor="mm")
    if illustration is not None:
        label = "AI ilustracija"
        label_font = font(23, True)
        label_width = round(draw.textlength(label, font=label_font))
        draw.rounded_rectangle((right - label_width - 23, logo_top, right, logo_top + 39),
                               radius=7, fill=NAVY)
        draw.text((right - 12, logo_top + 9), label, font=label_font, fill=WHITE, anchor="rt")

    category = "SERVISNE INFORMACIJE" if asset == "struja" else str(
        item.get("kategorija") or "VESTI"
    ).upper()
    category_y = panel_top + 25
    category_font = font(28, True)
    while category and draw.textlength(category, font=category_font) > right - left:
        category = category[:-1]
    badge_width = round(draw.textlength(category, font=category_font))
    draw.rounded_rectangle((left - 9, category_y - 6, left + badge_width + 9, category_y + 32),
                           radius=6, fill="#144EAA")
    draw.text((left, category_y), category, font=category_font, fill=WHITE, anchor="lt")
    rule_y = category_y + 41
    draw.line((left, rule_y, right, rule_y), fill="#6DA6CF", width=3)

    top = rule_y + 22
    footer_y = photo_bottom + 28
    title = " ".join(str(item.get("naslov") or "TRAG 24").split())
    for size in range(66 if not vertical else 62, 29, -2):
        face = font(size, True)
        spacing = max(4, size // 9)
        lines = wrap(draw, title, face, right - left)
        if not lines or len(lines) > 5 or any(draw.textlength(line, font=face) > right - left for line in lines):
            continue
        bounds = draw.multiline_textbbox((0, 0), "\n".join(lines), font=face, spacing=spacing)
        if bounds[3] - bounds[1] <= panel_bottom - top - 22:
            break
    else:
        # Keep exceptional headlines inside the card. The article retains the full title.
        title = title[:200]
        while title:
            lines = wrap(draw, title + "…", face, right - left)
            bounds = draw.multiline_textbbox((0, 0), "\n".join(lines), font=face, spacing=spacing)
            if (len(lines) <= 5 and bounds[3] - bounds[1] <= panel_bottom - top - 22
                    and all(draw.textlength(line, font=face) <= right - left for line in lines)):
                break
            title = title[:-1]
        else:
            lines = ["TRAG 24"]
            bounds = draw.multiline_textbbox((0, 0), "TRAG 24", font=face, spacing=spacing)
    draw.multiline_text((left, top - bounds[1]), "\n".join(lines), font=face, fill=WHITE, spacing=spacing)
    draw.text((left, footer_y), "www.trag24.rs", font=font(31, True), fill=WHITE, anchor="lt")

    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("trag24_layout", CARD_LAYOUT)
    temporary = destination.with_suffix(".png.tmp")
    try:
        image.save(temporary, "PNG", optimize=True, pnginfo=metadata)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def has_current_layout(path, size):
    try:
        with Image.open(path) as image:
            if image.size != size or image.info.get("trag24_layout") not in VALID_LAYOUTS:
                return False
            image.verify()
            return True
    except (OSError, SyntaxError):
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

        cards = ((portrait, 1350), (story, 1920))
        pending = [(path, height) for path, height in cards
                   if not has_current_layout(path, (1080, height))]
        if pending:
            asset = editorial_asset(item)
            illustration = select_editorial_image(item)
            for path, height in pending:
                draw_poster(item, 1080, height, path, asset, illustration)
                print("Kreirana slika:", path.name)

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
