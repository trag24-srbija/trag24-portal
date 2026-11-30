
import json
import re
import hashlib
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
CARD_LAYOUT = "editorial-photo-v2"
VALID_LAYOUTS = {CARD_LAYOUT, "portal-cta-v1"}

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


ILLUSTRATION_TOPICS = (
    (r"struj|elektrodistrib|dalekovod", (0,)),
    (r"vodovod|vodosnabdev|bez vode", (1,)),
    (r"železnic|\bvoz\b|prug|pruz", (3,)),
    (r"autobus|gradski prevoz", (4,)),
    (r"saobraćaj|autoput|radovi na putu", (2,)),
    (r"penzij", (7,)),
    (r"plat[aeu]|zarad|minimalac|kurs|dinar|evro\b", (6, 7)),
    (r"cen[aeu]|poskupl|inflacij|korpa|namirnic", (5, 6)),
    (r"fabrik|industrij|privred|radn[ao] mest", (8,)),
    (r"poljoprivred|pšenic|žetv", (9,)),
    (r"košark|evrolig|alimpijević", (12, 13)),
    (r"tenis|đoković|vimbldon", (14,)),
    (r"fudbal|liga šampiona|stadion", (10, 11)),
    (r"balet|žizel", (15, 16)),
    (r"pozorišt|teatar|predstav", (16,)),
    (r"knjig|bibliotek|književ", (17,)),
    (r"izložb|muzej|galerij", (18,)),
    (r"koncert|muzik|festival", (19,)),
    (r"izbor|glasanj|birališt", (20,)),
    (r"skupštin|ministar|vlada|politik", (21,)),
    (r"sud|tužilašt|presud", (22,)),
    (r"bolnic|hitna pomoć|zdrav", (23,)),
    (r"policij|hapšen|hronik", (24,)),
    (r"sneg|snež|mraz", (26,)),
    (r"kiš|nevrem|oluj", (25,)),
    (r"prognoz|sunčan|temperatur", (25, 26, 27)),
    (r"ekonomij", (5, 6, 8)),
    (r"sport", (10, 11, 12, 13, 14)),
    (r"kultur|zabav", (16, 17, 18, 19)),
    (r"svet|region", (28, 29)),
)


def illustration_index(item):
    title = str(item.get("naslov") or "").casefold()
    category = str(item.get("kategorija") or "").casefold()
    options = (29,)
    for subject in (title, category):
        match = next((cells for pattern, cells in ILLUSTRATION_TOPICS if re.search(pattern, subject)), None)
        if match:
            options = match
            break
    if options == (20,) and str(item.get("region", "")).casefold() == "svet":
        options = (29,)
    digest = hashlib.sha256(str(item.get("id") or title).encode()).digest()
    return options[digest[0] % len(options)]


# Row boundaries follow each original contact sheet.
EDITORIAL_BANKS = {
    "sport": ("sport", (0, 172, 342, 510, 677, 828, 971), (
        (r"fudbal|golman|liga šampiona", (0, 1, 2, 3, 4)),
        (r"košark|evrolig|alimpijević", (5, 6)),
        (r"odbojk", (7, 29)), (r"rukomet", (8,)), (r"vaterpol", (9,)),
        (r"stoni tenis", (11,)), (r"tenis|đoković", (10,)),
        (r"plivanj", (12,)), (r"atletik|maraton", (13, 14, 17)),
        (r"bicikl", (15, 16)), (r"kajak", (18,)), (r"veslanj", (19,)),
        (r"boks", (20,)), (r"džudo", (21,)), (r"mačevanj", (22,)),
        (r"tegovi", (23,)), (r"gimnastik", (24,)), (r"skijanj", (25,)),
        (r"hokej", (26,)), (r"formula|motosport", (27,)), (r"streličar", (28,)),
    ), (0, 5, 7, 10, 13)),
    "hronika": ("hronika", (0, 180, 354, 520, 678, 831, 971), (
        (r"prevar|internet", (23,)), (r"požar|vatrogasc", (5, 6, 7, 8)),
        (r"poplav", (9,)), (r"sud|presud|tužilašt", (15, 16, 17, 18)),
        (r"zatvor", (19,)), (r"proval|krađ", (21, 24)),
        (r"potrag|nestal|spasav", (13, 14, 25)), (r"prug|\bvoz\b", (26,)),
        (r"udes|saobraćaj|sudar", (2, 3, 4, 27)), (r"istrag", (20, 22)),
        (r"hitna pomoć|bolnic", (10, 11, 12)),
    ), (0, 1, 20, 29)),
    "vreme": ("vreme", (0, 184, 359, 522, 670, 820, 972), (
        (r"poledic|ledena kiša", (14, 19)), (r"mraz", (13, 14)),
        (r"sneg|snež|mećav", (15, 16, 17, 18)), (r"magl", (10, 11, 12)),
        (r"grmljavin|munj|nevrem|oluj", (8, 24)), (r"\bgrad\b", (9,)),
        (r"kiš|pljusk", (5, 6, 7, 26)), (r"vet[ra]", (20, 21, 22)),
        (r"vruć|tropsk", (1,)), (r"oblač", (3, 23)),
        (r"sunčan|vedr", (0, 2, 4, 27)),
    ), (3, 23, 26, 27)),
    "društvo": ("drustvo", (0, 163, 325, 487, 647, 810, 971), (
        (r"invaliditet|pristupač", (9,)), (r"donir|humanitarn", (20, 23)),
        (r"davanjem krvi|davalac krvi|krvi", (7,)), (r"apoteka|lekov", (8,)),
        (r"bolnic|zdrav|dom zdravlja", (5, 6)),
        (r"fakultet|student|univerzitet", (2,)), (r"škol|učenik|nastav", (0, 1, 3, 4)),
        (r"prevoz|autobus", (15,)), (r"rasvet", (17,)), (r"šalter|dokument", (18,)),
        (r"recikl|čišćenj|otpad", (22,)), (r"kućni ljubim|azil", (14,)),
        (r"porodic|roditelj|park|igrališt", (10, 11, 29)),
    ), (12, 16, 27, 28, 29)),
    "politika": ("politika", (0, 174, 345, 510, 675, 825, 971), (
        (r"izbor|birališt|glasanj", (5, 6, 7, 8, 9)),
        (r"skupštin|parlament|poslanic", (0, 1, 2, 3, 4)),
        (r"konferencij|medijima", (10, 11, 12, 13, 14)),
        (r"opštin|samouprav|lokaln", (15, 16, 17, 25)),
        (r"samitu|diplomat|evropsk|pregovor", (20, 21, 22, 23, 24)),
        (r"protest|okupljanj", (26,)), (r"debat", (27,)),
    ), (18, 19, 28, 29)),
    "zabava": ("zabava", (0, 168, 334, 501, 667, 830, 971), (
        (r"koncert|muzik|pevač|festival", (0, 1, 2, 3, 4, 14, 25, 29)),
        (r"film|bioskop|premijer", (5, 6, 7, 8, 9, 19)),
        (r"pozorišt|balet|stand.up|predstav", (10, 11, 12, 13)),
        (r"televiz|emisij|podkast|radio", (15, 16, 17, 18)),
        (r"recept|kuvar|hrana|kaf[aeu]", (20, 21, 22)),
        (r"modn|šmink", (23, 24)),
    ), (26, 27, 28, 29)),
}

GENERAL_ROWS = (
    ("opste", (0, 180, 342, 502, 663, 823, 971)),
    ("opste-2", (0, 177, 344, 511, 678, 850, 1024)),
)


def select_editorial_image(item):
    title = str(item.get("naslov") or "").casefold()
    category = str(item.get("kategorija") or "").strip().casefold()
    digest = hashlib.sha256(str(item.get("id") or title).encode()).digest()
    bank = EDITORIAL_BANKS.get("vreme" if category == "vremenska prognoza" else category)
    if category == "društvo" and re.search(r"grejanj|toplan|elektrodistrib|bez struje", title):
        name, row_edges = GENERAL_ROWS[0]
        index = 0
    elif bank:
        name, row_edges, topics, defaults = bank
        options = next((cells for pattern, cells in topics if re.search(pattern, title)), defaults)
        index = options[digest[0] % len(options)]
    else:
        name, row_edges = GENERAL_ROWS[digest[1] % len(GENERAL_ROWS)]
        index = illustration_index(item)
    row, column = divmod(index, 5)
    try:
        with Image.open(ROOT / "scripts" / "card_assets" / f"editorial-{name}.jpg") as grid:
            width = grid.width
            # Remove the small baked-in caption before adding the card's own label.
            return grid.crop((
                column * width // 5 + 4, row_edges[row] + 4,
                (column + 1) * width // 5 - 4, row_edges[row + 1] - 18,
            )).convert("RGB")
    except OSError:
        return None


def draw_poster(item, width, height, destination, asset=None, illustration=None):
    image = Image.new("RGB", (width, height), NAVY)
    vertical = height > 1500
    photo_bottom = round(height * (0.59 if vertical else 0.69))
    left, right = (76, width - 145) if vertical else (65, width - 65)
    if illustration is None and asset:
        with Image.open(ROOT / "scripts" / "card_assets" / f"{asset}.jpg") as source:
            illustration = source.convert("RGB")
    if illustration is not None:
        image.paste(ImageOps.fit(illustration, (width, photo_bottom)), (0, 0))
        # Darken the top for the wordmark and blend the photo into the text panel.
        fade = Image.new("L", (1, photo_bottom))
        fade.putdata([
            max(round(170 * max(0, 1 - y / 215)),
                round(255 * max(0, (y - photo_bottom + 240) / 240) ** 1.4))
            for y in range(photo_bottom)
        ])
        image.paste(NAVY, (0, 0, width, photo_bottom), fade.resize((width, photo_bottom)))
    else:
        ImageDraw.Draw(image).rectangle((0, 0, width, photo_bottom), fill=NAVY_LIGHT)

    draw = ImageDraw.Draw(image)
    logo_top = 140 if vertical else 53
    logo_font = font(66, True)
    draw.text((left, logo_top), "TRAG", font=logo_font, fill=WHITE, anchor="lt")
    badge_x = left + round(draw.textlength("TRAG", font=logo_font)) + 12
    draw.rectangle((badge_x, logo_top - 8, badge_x + 110, logo_top + 58), fill=RED)
    draw.text((badge_x + 55, logo_top + 25), "24", font=logo_font, fill=WHITE, anchor="mm")
    if illustration is not None:
        draw.text((right, photo_bottom - 46), "AI ilustracija", font=font(19),
                  fill=WHITE, anchor="rd", stroke_width=2, stroke_fill=NAVY)

    category = "SERVISNE INFORMACIJE" if asset == "struja" else str(
        item.get("kategorija") or "VESTI"
    ).upper()
    category_y = photo_bottom + 12
    category_font = font(28, True)
    while category and draw.textlength(category, font=category_font) > right - left:
        category = category[:-1]
    draw.text((left, category_y), category, font=category_font, fill="#FF475B", anchor="lt")
    rule_y = category_y + 41
    draw.line((left, rule_y, right, rule_y), fill="#E32C50", width=3)

    top = rule_y + 22
    footer_y = height - (300 if vertical else 63)
    title = " ".join(str(item.get("naslov") or "TRAG 24").split())
    for size in range(104 if not vertical else 96, 29, -2):
        face = font(size, True)
        spacing = max(4, size // 9)
        lines = wrap(draw, title, face, right - left)
        if not lines or any(draw.textlength(line, font=face) > right - left for line in lines):
            continue
        bounds = draw.multiline_textbbox((0, 0), "\n".join(lines), font=face, spacing=spacing)
        if bounds[3] - bounds[1] <= footer_y - top - 26:
            break
    else:
        # Keep exceptional headlines inside the card. The article retains the full title.
        title = title[:200]
        while title:
            lines = wrap(draw, title + "…", face, right - left)
            bounds = draw.multiline_textbbox((0, 0), "\n".join(lines), font=face, spacing=spacing)
            if (bounds[3] - bounds[1] <= footer_y - top - 26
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
