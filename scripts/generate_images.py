
import json
import re
import hashlib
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


ILLUSTRATION_TOPICS = (
    (r"struj|elektrodistrib|dalekovod", (0,)),
    (r"vodovod|vodosnabdev|bez vode", (1,)),
    (r"železnic|voz\b|prug|pruz", (3,)),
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
        (r"potrag|nestal|spasav", (13, 14, 25)), (r"prug|voz\b", (26,)),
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
    if bank:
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
        label_x = right - 12
        label_y = photo_bottom - 16
        draw.text((label_x, label_y), "AI ilustracija", font=font(19),
                  fill=WHITE, anchor="rd", stroke_width=2, stroke_fill=NAVY)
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
        illustration = select_editorial_image(item) if not portrait.exists() or not story.exists() else None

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
