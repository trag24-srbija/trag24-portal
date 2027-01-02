import datetime as dt
import email.utils
import hashlib
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlparse
from zoneinfo import ZoneInfo

from editorial_hold import _normalized, hold_news
from category_rules import is_sport

FILE = Path(__file__).resolve().parent.parent / 'news.json'
FEEDS = {
    'GO Obrenovac': 'https://obrenovac.rs/feed/',
    'Putevi Srbije': 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije?format=feed&type=rss',
    'Južne vesti – Hronika': 'https://www.juznevesti.com/hronika/feed/',
    'RTS – Hronika': 'https://www.rts.rs/vesti/hronika/rss.html',
    'RTS': 'https://www.rts.rs/vesti/rss.html',
    'N1': 'https://n1info.rs/feed/',
    'Danas': 'https://www.danas.rs/feed/',
    'Blic': 'https://www.blic.rs/rss/danasnje-vesti',
    'Nova.rs': 'https://nova.rs/feed/',
    'Telegraf': 'https://www.telegraf.rs/rss',
    'Kurir': 'https://www.kurir.rs/rss',
    'Novosti': 'https://www.novosti.rs/rss/57%7C25%7C49%7C56%7C33%7C19%7C34%7C20%7C18%7C32%7C58%7C45%7C16%7C31%7C50%7C5%7C1%7C3%7C26%7C52%7C2%7C6%7C55%7C35%7C4%7C9%7C8%7C7%7C51%7C12%7C47%7C46%7C30%7C53%7C14%7C13%7C11%7C15%7C10%7C48%7C36%7C54%7C61-Sve%20vesti',
    'Politika': 'https://www.politika.rs/rss',
    
    'Informer': 'https://informer.rs/rss/najnovije-vesti',

    'Vreme': 'https://vreme.com/feed/',
    'Insajder': 'https://insajder.net/feed/',
    'Niške Vesti': 'https://niskevesti.rs/rss.xml',
    'Južne vesti': 'https://www.juznevesti.com/feed/',


    # Proširenje 23.11.2026: RSS/Atom adrese proverene po formatu odgovora.
    # Ako se izvor privremeno ne otvara, obrada ga preskače bez prekida postojećih.
    'B92': 'https://www.b92.net/rss/b92/info',
    'B92 Sport': 'https://www.b92.net/rss/sport',
    'Mozzart Sport': 'https://www.mozzartsport.com/rss/0.xml',
    'Mondo Sport': 'https://mondo.rs/rss/644/Sport',
    'Euronews Srbija': 'https://www.euronews.rs/rss/srbija',
    'Mondo': 'https://mondo.rs/rss/632/Najnovije-vesti',
    'Republika': 'https://www.republika.rs/rss/najnovije-vesti',
    'Espreso': 'https://www.espreso.co.rs/rss',
    'Radar': 'https://radar.nova.rs/feed/',
    'Nedeljnik': 'https://www.nedeljnik.rs/feed/',
    'KRIK': 'https://www.krik.rs/feed/',
    'CINS': 'https://www.cins.rs/feed/',
    'Istinomer': 'https://www.istinomer.rs/feed/',
    'Mašina': 'https://www.masina.rs/feed/',
    'Peščanik': 'https://pescanik.net/feed/',
    'Autonomija': 'https://autonomija.info/feed/',
    'Cenzolovka': 'https://www.cenzolovka.rs/feed/',
    'Nova ekonomija': 'https://novaekonomija.rs/feed/',
    'SDCafe Smederevo': 'https://sdcafe.rs/feed/',
    'OzonPress Čačak': 'https://www.ozonpress.net/feed/',
    '013info – Hronika': 'https://013info.rs/pancevo/hronika/feed/',
    '013info Pančevo': 'https://013info.rs/feed/',
    'TV Jasenica': 'https://tvjasenica.rs/feed/',
}


# Query the publisher's dedicated RSS in addition to the general feed.
# Keep the same source name and article IDs in both streams.
CHRONICLE_FEEDS = (
    ('Blic', 'https://www.blic.rs/rss/Vesti/Hronika'),
    ('B92', 'https://www.b92.net/rss/b92/info/hronika'),
    ('Nova.rs', 'https://nova.rs/vesti/hronika/feed/'),
    # Public-safety reports can be filed under Society and rotate out of
    # the latest-news stream in a few hours. Only checked cards from here.
    ('Blic', 'https://www.blic.rs/rss/Vesti/Drustvo'),
)


SPORT_ONLY_SOURCES = {'B92 Sport', 'Mozzart Sport', 'Mondo Sport'}


FIRE_INCIDENT = re.compile(
    r'\b(?:po[žz]ar\w*|izgor\w*|planul[aoie]|zapaljen\w*|'
    r'požar\w*|пожар\w*|изгор\w*|планул[аоие]|запаљен\w*)\b'
    r'|\b(?:hauba|vozilo|automobil|auto|por[šs]e)\b[^.!?]{0,80}'
    r'\b(?:se rastopila|se istopila|potpuno uništen)\w*'
)



CHILD_FATALITY = re.compile(
    r'\b(?:'
    r'(?:preminu\w*|poginu\w*|strada\w*|премину\w*|погину\w*|страда\w*)'
    r'\s+(?:(?:je|su|је|су)\s+)?'
    r'(?:(?:\w+godišnj\w*|\w+годишњ\w*)\s+)?'
    r'(?:dete|dečak|devojčica|beba|дете|дечак|девојчица|беба)'
    r'|'
    r'(?:dete|dečak|devojčica|beba|дете|дечак|девојчица|беба)'
    r'\s+(?:(?:je|је)\s+)?'
    r'(?:preminu\w*|poginu\w*|strada\w*|премину\w*|погину\w*|страда\w*)'
    r')\b'
)
PRICE_TERM = re.compile(
    r'\b(?:cen(?:a|e|i|u|o|om|ama|ovn\w*)'
    r'|цен(?:а|е|и|у|о|ом|ама|овн\w*))\b'
)


BOMB_INCIDENT = re.compile(
    r'\b(?:bombašk\w*\s+napad\w*|bombask\w*\s+napad\w*|бомбашк\w*\s+напад\w*|'
    r'(?:bačen\w*|bacen\w*|бачен\w*)\s+(?:\w+\s+){0,3}'
    r'(?:bomb[aeu]|бомб[ауе]|eksplozivn\w*\s+naprav\w*|експлозивн\w*\s+направ\w*)|'
    r'(?:bomb[aeu]|бомб[ауе]|eksplozivn\w*\s+naprav\w*|експлозивн\w*\s+направ\w*)'
    r'\s+(?:\w+\s+){0,3}(?:bačen\w*|bacen\w*|бачен\w*)|'
    r'(?:bomb[aeu]|бомб[ауе])\s+na\s+(?:(?:dve|tri|više)\s+)?'
    r'(?:firm\w*|restoran\w*|kuć\w*|objek\w*|lokal\w*))\b'
)


# Use only verified source section paths, never words from the article slug.
SOURCE_SECTIONS = {
    'informer.rs': {('hronika',): 'Hronika'},
    'republika.rs': {('hronika',): 'Hronika', ('zabava',): 'Zabava'},
    'rts.rs': {('vesti', 'hronika'): 'Hronika'},
    'nova.rs': {('vesti', 'hronika'): 'Hronika', ('zabava',): 'Zabava'},
    'b92.net': {('info', 'hronika'): 'Hronika'},
    'juznevesti.com': {('hronika',): 'Hronika'},
    '013info.rs': {('pancevo', 'hronika'): 'Hronika'},
}
ROBBERY = re.compile(
    r'\b(?:plja[čc]k\w*|razbojni\w*|пљачк\w*|разбојни\w*)\b'
)
FICTION_OR_METAPHOR = re.compile(
    r'\b(?:u filmu|film o|u seriji|serija o|kra[đd]a vek[a]? na terenu|'
    r'plja[čc]ka kupaca|plja[čc]ka naroda|у филму|филм о|у серији)\b'
)
REALITY = re.compile(r'\b(?:rijaliti\w*|ријалити\w*)\b')


def source_section(url):
    parsed = urlparse(url or '')
    host = (parsed.hostname or '').removeprefix('www.').casefold()
    parts = tuple(unquote(p).casefold() for p in parsed.path.strip('/').split('/'))
    for prefix, label in SOURCE_SECTIONS.get(host, {}).items():
        if len(parts) > len(prefix) and parts[:len(prefix)] == prefix:
            return label
    return None


# Service notices are not sports, even if they mention Zvezdara.
POWER_SERVICE_NOTICE = re.compile(
    r'^\s*(?:(?:planiran\w*|najavljen\w*|danas|sutra)\s+)?'
    r'(?:isklju[čc]enj\w*\s+(?:struje|elektri[čc]ne\s+energije)|'
    r'bez\s+(?:struje|elektri[čc]ne\s+energije)|'
    r'(?:планиран\w*\s+)?искључењ\w*\s+(?:струје|електричне\s+енергије)|'
    r'без\s+(?:струје|електричне\s+енергије))\b', re.IGNORECASE
)
ZVEZDA_SPORT = re.compile(r'\bzvezd(?!ar)\w*\b')


# A real disaster takes precedence over celebrity keywords and source sections.
DISASTER_EVENT = re.compile(
    r'\b(?:eksplozij\w*|detonacij\w*|zemljotres\w*|poplav\w*|pozar\w*)\b'
)
DISASTER_HARM = re.compile(
    r'\b(?:unist\w*|razrus\w*|srusen\w*|izgorel\w*|evakui\w*|evakuacij\w*|'
    r'pogin\w*|stradal\w*|povredjen\w*|materijaln\w*\s+stet\w*)\b'
)
DISASTER_REALITY_CONTEXT = re.compile(
    r'\b(?:film\w*(?:\s+(?:o|je|koji))?|scen\w*|epizod\w*|fikcij\w*|serij\w*|'
    r'na\s+snimanj\w*|simulacij\w*|vezb\w*)\b'
)


def disaster_headline(title):
    normalized = _normalized(title)
    if re.search(r'\b(?:eksplozij\w*|detonacij\w*)\s+(?:u|kod)\s+baric(?:u|a)?\b', normalized):
        return True
    # Require both a real incident term and a specific consequence outside Barič.
    return bool(DISASTER_EVENT.search(normalized) and DISASTER_HARM.search(normalized)
                and not DISASTER_REALITY_CONTEXT.search(normalized))


def category_correction(title, url):
    if disaster_headline(title):
        return 'Hronika'
    if POWER_SERVICE_NOTICE.search(title):
        return 'Društvo'
    label = source_section(url)
    if label:
        return label
    s = title.casefold()
    if REALITY.search(s):
        return 'Zabava'
    if ROBBERY.search(s) and not FICTION_OR_METAPHOR.search(s):
        # Without a source section, require another concrete incident signal.
        if re.search(r'\b(?:proval\w*|razbojnik\w*|alarm\w*|plja[čc]ka[šs]\w*|провал\w*|аларм\w*)\b', s):
            return 'Hronika'
    return None


def category(title):
    s = title.casefold()
    if FIRE_INCIDENT.search(s) or CHILD_FATALITY.search(s) or BOMB_INCIDENT.search(s):
        return 'Hronika'
    if any(w in s for w in ('vremenska prognoza', 'vremenske prilike', 'vreme danas', 'vreme sutra', 'temperatur', 'meteorolo', 'rhmz', 'nevreme', 'pljuskov', 'grmljavin', 'sneg', 'mraz', 'toplotni talas')):
        return 'Vreme'
    if any(w in s for w in ('uhap', 'hapšen', 'hapsen', 'pritvor', 'tužila', 'tuzila', 'policij', 'istrag', 'optuž', 'optuz', 'ubist', 'nesreć', 'nesrec', 'požar', 'pozar', 'sud')):
        return 'Hronika'
    if ZVEZDA_SPORT.search(s) or any(w in s for w in ('fudbal', 'košark', 'kosark', 'tenis', 'đoković', 'djokovic', 'jokić', 'jokic', 'partizan', 'utakmic', 'liga šampion', 'olimpij', 'sport')):
        return 'Sport'
    if any(w in s for w in ('pevač', 'pevac', 'pevačic', 'muzik', 'film', 'serij', 'koncert', 'estrad', 'glum', 'festival', 'rijaliti')):
        return 'Zabava'
    if PRICE_TERM.search(s) or any(w in s for w in ('privred', 'ekonom', 'inflacij', 'plat', 'penzij', 'budžet', 'budzet', 'investic', 'bank', 'berz', 'porez', 'evr', 'dinara')):
        return 'Ekonomija'
    if any(w in s for w in ('vlada', 'predsednik', 'skupštin', 'skupstin', 'izbor', 'ministar', 'strank', 'opozicij', 'protest', 'studentsk', 'poslanik', 'politi')):
        return 'Politika'
    return 'Društvo'


SERBIA_TERMS = ('srbij', 'beograd', 'novi sad', 'niš', 'nisu', 'kragujev', 'smederev', 'subotic', 'pančev', 'pancev', 'čačak', 'cacak', 'kraljev', 'užic', 'uzic', 'valjev', 'zrenjanin', 'leskov', 'vranj', 'novi pazar', 'vojvodin', 'kosov', 'metohij', 'skupštin', 'vladа srbije', 'predsednik srbije', 'nbs', 'rts', 'rem', 'partizan', 'crvena zvezda', 'zvezda', 'dinara', 'dinar', 'sns', 'sps', 'vučić', 'vucic', 'brnabić', 'brnabic', 'đoković', 'djokovic', 'jokić', 'jokic')
WORLD_TERMS = ('amerika', 'američ', 'americ', 'sad ', 'sjedinjen', 'tramp', 'trump', 'bajden', 'biden', 'rusij', 'ruski', 'putin', 'ukrajin', 'zelensk', 'kinа', 'kina ', 'kinesk', 'peking', 'izrael', 'gaza', 'palestin', 'iran', 'irak', 'sirij', 'liban', 'nemačk', 'nemack', 'berlin', 'francusk', 'pariz', 'britan', 'london', 'italij', 'rim ', 'španij', 'spanij', 'madrid', 'brisel', 'evropsk', 'eu ', 'nato', 'un ', 'tursk', 'istanbul', 'erdogan', 'hrvatsk', 'zagreb', 'bosn', 'sarajev', 'crnа gora', 'crna gora', 'podgoric', 'makedon', 'skoplje', 'albanij', 'tirana', 'japan', 'tokio', 'indij', 'delhi', 'afrika', 'azij', 'svetsko prvenstvo', 'liga šampiona', 'premijer liga')


def region(title):
    """Conservative headline-only heuristic; unknown stories are not forced into a region."""
    s = ' ' + title.casefold() + ' '
    domestic = any(term in s for term in SERBIA_TERMS)
    foreign = any(term in s for term in WORLD_TERMS)
    if domestic and not foreign:
        return 'Srbija'
    if foreign and not domestic:
        return 'Svet'
    return 'Neodređeno'


def article_region(title, url):
    parsed = urlparse(url or '')
    if ((parsed.hostname or '').removeprefix('www.') == 'informer.rs'
            and parsed.path.startswith('/hronika/region/')
            and re.search(r'\bklad(?:anj|nju|nja)\b', title.casefold())):
        return 'Svet'
    return None


def clean(value):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]*>', ' ', value or ''))).strip()


def get_text(node, names):
    for name in names:
        v = node.findtext(name)
        if v:
            return v
    return ''


def safe_xml(data):
    text = data.decode('utf-8-sig', errors='replace')
    if re.search(r'<!doctype\s+html|<html(?:\s|>)', text[:1500], flags=re.I):
        return ''
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', text)
    text = re.sub(r'&(?!#\d+;|#x[0-9a-fA-F]+;|[a-zA-Z][a-zA-Z0-9._:-]*;)', '&amp;', text)
    return text


def parse_entries(data):
    text = safe_xml(data)
    if not text:
        return [], 'adresa vraća HTML stranicu umesto RSS-a'
    try:
        root = ET.fromstring(text)
        entries = root.findall('.//item') or root.findall('{http://www.w3.org/2005/Atom}entry')
        if entries:
            return entries, 'XML'
    except ET.ParseError as exc:
        print(f'  XML nije potpuno ispravan ({exc}); pokušavam oporavak pojedinačnih stavki')
    entries = []
    for raw in re.findall(r'<item(?:\s[^>]*)?>.*?</item\s*>', text, flags=re.I | re.S):
        try:
            entries.append(ET.fromstring(raw))
        except ET.ParseError:
            continue
    if entries:
        return entries, 'oporavljeno'
    return [], 'nema čitljivih stavki'



ROAD_SOURCE = 'Putevi Srbije'
ROAD_BULLETIN = re.compile(
    r'(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4})\.\s+'
    r'(?:SERVISNE INFORMACIJE|СЕРВИСНЕ ИНФОРМАЦИЈЕ)\s*[-–]\s*(?P<hour>\d{1,2})[.:](?P<minute>\d{2})',
    re.IGNORECASE,
)


def road_link(link):
    url = urlparse(link)
    return (url.scheme == 'https' and url.netloc in {'www.putevi-srbije.rs', 'putevi-srbije.rs'}
            and url.path.startswith('/index.php/sr/servisne-informacije-all/')
            and len(url.path.split('/')) == 5 and not url.query and not url.fragment)


def road_bulletin(title, link, now):
    match = ROAD_BULLETIN.fullmatch(title)
    if not match or not road_link(link):
        return None
    try:
        d = dt.datetime(**{k: int(v) for k, v in match.groupdict().items()},
                        tzinfo=ZoneInfo('Europe/Belgrade')).astimezone(dt.timezone.utc)
    except ValueError:
        return None
    if not now - dt.timedelta(hours=30) <= d <= now + dt.timedelta(minutes=2):
        return None
    label = d.astimezone(ZoneInfo('Europe/Belgrade')).strftime('%H:%M')
    return {
        'id': hashlib.sha256(link.encode()).hexdigest()[:20],
        'title': f'Stanje na državnim putevima: servisni izveštaj u {label}',
        'summary': '',
        'category': 'Hronika',
        'region': 'Srbija',
        'source': ROAD_SOURCE,
        'source_url': link,
        'published_at': d.isoformat(timespec='minutes'),
        'verification_status': 'preneto_iz_izvora',
    }


# Official Putevi Srbije incident bulletins, not routine roadworks.
# Latest update per location supersedes earlier warnings or restrictions.
ROAD_SAFETY_STATES = {
    'tunel-bancarevo-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Bancarevo',
        'Putevi Srbije: Vidljivost normalizovana u zoni tunela Bancarevo',
    },
    'sarlah-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Sarlah',
    },
    'przojna-progon-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Pržojna padina i Progon',
        'Putevi Srbije: Vidljivost normalizovana u zoni tunela Pržojna padina i Progon',
    },
    'sarlah-przojna-progon-fog': {
        'Putevi Srbije: Vidljivost normalizovana kod tunela Sarlah, Pržojna padina i Progon',
    },
    'a2-sarlah-multi-fog-cleared': {
        'Putevi Srbije: Vidljivost normalizovana kod tunela Munjino brdo, Laz, Trbušani i Sarlah',
    },
    'trupale-border-fog': {
        'Putevi Srbije: Vidljivost normalizovana na deonici Trupale–granica sa Bugarskom',
        'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Trupale–granica sa Bugarskom',
    },
    'a1-a2-a4-multi-fog-cleared': {
        'Putevi Srbije: Vidljivost normalizovana na navedenim deonicama A1, A2 i A4',
    },
    'preljina-adrani-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Preljina–Adrani',
        'Putevi Srbije: Vidljivost normalizovana na deonici Preljina–Adrani',
    },
    'cicevac-velika-drenova-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Ćićevac–Velika Drenova',
        'Putevi Srbije: Vidljivost normalizovana na deonici Ćićevac–Velika Drenova',
    },
    'manajle-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Manajle',
        'Putevi Srbije: Vidljivost normalizovana u zoni tunela Manajle',
    },
    'trbusani-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Trbušani',
        'Putevi Srbije: Vidljivost normalizovana u zoni tunela Trbušani',
    },
    'laz-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Laz',
        'Putevi Srbije: Vidljivost normalizovana u zoni tunela Laz',
    },
    'pakovrace-prilipac-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Pakovraće–Prilipac',
        'Putevi Srbije: Vidljivost normalizovana na deonici Pakovraće–Prilipac',
    },
    'majur-loznica-fog': {
        'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Majur–Loznica',
        'Putevi Srbije: Vidljivost normalizovana na deonici Majur–Loznica',
    },
    'gostun-landslide': {
        'Putevi Srbije: Obustavljen saobraćaj kod graničnog prelaza Gostun zbog odrona',
        'Putevi Srbije: Naizmenično propuštanje vozila kod Gostuna posle odrona',
        'Putevi Srbije: Normalizovan saobraćaj kod Gostuna posle odrona',
    },
}
ROAD_SAFETY_KEYS = {title: key for key, titles in ROAD_SAFETY_STATES.items() for title in titles}
# A dated joint bulletin supersedes only the named locations, not neighbouring
# tunnels. Keep its source ID once even when it covers several location keys.
ROAD_SAFETY_COVERAGE = {
    'sarlah-przojna-progon-fog': {'sarlah-fog', 'przojna-progon-fog'},
    'a2-sarlah-multi-fog-cleared': {'munjino-brdo-fog', 'laz-fog', 'trbusani-fog', 'sarlah-fog'},
}


# Road-service accident bulletins use a consistent, nationwide junction
# grammar. Only extract two explicit, capitalized junction names and a verified
# present traffic state from the SAME official line. No inferred incident
# locations, injuries, identities, accident causes or routine roadworks.
_ROAD_CYR = dict(zip("абвгдђежзијклљмнњопрстћуфхцчџш",
    ("a","b","v","g","d","đ","e","ž","z","i","j","k","l","lj","m","n","nj","o","p","r","s","t","ć","u","f","h","c","č","dž","š")))
_ROAD_CYR.update({k.upper(): v.title() for k, v in list(_ROAD_CYR.items())})
_ROAD_CYR = str.maketrans(_ROAD_CYR)
_ROAD_NAME = r"[A-ZČĆŽŠĐ][A-Za-zČĆŽŠĐčćžšđ]{1,30}(?: [A-ZČĆŽŠĐ][A-Za-zČĆŽŠĐčćžšđ]{1,30}){0,3}"
_ROAD_JUNCTION_NAME = _ROAD_NAME + r"(?: (?:istok|zapad|sever|jug))?"
# Putevi Srbije also uses 'na deonici petlja ...' and occasionally omits
# the space before a capitalized second junction name (petljaParaćin).
_ROAD_SEGMENT = re.compile(
    r"^(?P<accident>Saobraćajna nezgoda:\s*)?(?:I|II)\s*[AB]\s*(?:br\.|reda broj)\s*\d{1,4}\s*,\s*(?:na deonici\s+)?petlja\s+"
    r"(?P<left>" + _ROAD_JUNCTION_NAME + r")\s*[-–—]\s*petlja\s*(?P<right>" + _ROAD_JUNCTION_NAME + r")\s*,\s*(?P<tail>.+)$"
)
_ROAD_DYNAMIC = re.compile(
    r"Putevi Srbije: (?:Ograničen saobraćaj zbog nezgode|Normalizovan saobraćaj posle nezgode) na deonici "
    r"(?P<left>" + _ROAD_JUNCTION_NAME + r")–(?P<right>" + _ROAD_JUNCTION_NAME + r")"
)


# Explicit ramp/junction notices use a different official formula from the
# two-junction segment notices. Match complete status clauses, not inferred
# locations or generic road works; directions are part of the proper name.
_ROAD_RAMP = re.compile(
    r"^(?P<accident>Saobraćajna nezgoda:\s*)?[Nn]a uključenju/isključenju na "
    r"(?P<road>I|II)\s*(?P<kind>[AB])\s*br\.\s*(?P<number>\d{1,4})\s*,\s*u zoni petlje "
    r"(?P<name>" + _ROAD_JUNCTION_NAME + r")\s*[-–—]\s*(?P<tail>.+)$"
)
_ROAD_RAMP_DYNAMIC = re.compile(
    r"Putevi Srbije: (?:Naizmenično propuštanje vozila zbog nezgode|Normalizovan saobraćaj posle nezgode) kod petlje "
    r"(?P<name>" + _ROAD_JUNCTION_NAME + r")"
)

# Official approach-to-junction notices name the corridor, distance, junction
# and direction in one bullet; unlike a ramp they refer to a main-road lane.
_ROAD_APPROACH = re.compile(
    r"^(?P<accident>Saobraćajn(?:a nezgoda|e nezgode):\s*)?(?:I|II)\s*[AB]\s*br\.\s*\d{1,4}\s*,\s*"
    r"(?P<left>" + _ROAD_NAME + r")\s*[-–—]\s*(?P<right>" + _ROAD_NAME + r")\s*,\s*"
    r"na \d{1,2}(?:[,.]\d{1,3})?\s*km pre petlje\s+(?P<name>" + _ROAD_JUNCTION_NAME + r")\s*,\s*"
    r"ka (?P<direction>" + _ROAD_NAME + r")\s*[,–—-]\s*(?P<tail>.+)$"
)
_ROAD_APPROACH_DYNAMIC = re.compile(
    r"Putevi Srbije: (?:Ograničen saobraćaj zbog nezgode|Normalizovan saobraćaj posle nezgode) na deonici "
    r"(?P<left>" + _ROAD_NAME + r")–(?P<right>" + _ROAD_NAME + r") kod petlje "
    r"(?P<name>" + _ROAD_JUNCTION_NAME + r"), ka (?P<direction>" + _ROAD_NAME + r")"
)


def road_safety_key(item):
    title = item.get('title', '')
    if title in ROAD_SAFETY_KEYS:
        return ROAD_SAFETY_KEYS[title]
    approach = _ROAD_APPROACH_DYNAMIC.fullmatch(title)
    if approach and approach['left'] != approach['right']:
        return 'accident-approach:' + ':'.join(_normalized(approach[k]) for k in ('left', 'right', 'name', 'direction'))
    match = _ROAD_DYNAMIC.fullmatch(title)
    if match and match['left'] != match['right']:
        return 'accident-segment:' + ':'.join(sorted(_normalized(match[k]) for k in ('left', 'right')))
    ramp = _ROAD_RAMP_DYNAMIC.fullmatch(title)
    if ramp:
        return 'accident-junction:' + _normalized(ramp['name'])
    return None


def road_accident_label(lead):
    found = []
    # The source may include a second routine bulletin; never borrow words
    # from it to classify the first. Multiple qualifying segments are held.
    for line in re.split(r"[•\n]", str(lead or '').translate(_ROAD_CYR)):
        # Road designation A/B is written as Cyrillic А/Б in the official feed.
        line = re.sub(r"\s+", " ", line.strip())
        approach = _ROAD_APPROACH.fullmatch(line)
        if approach:
            if approach['left'] == approach['right']:
                continue
            tail = _normalized(approach['tail'])
            if re.fullmatch(r"normalizovan saobracaj nakon saobracajn(?:e nezgode|ih nezgoda)\.?", tail):
                prefix = 'Normalizovan saobraćaj posle nezgode'
            elif approach['accident'] and re.fullmatch(
                    r"za saobracaj zatvorena (?:preticajna|vozna|zaustavna) saobracajna traka\."
                    r"(?: javnost ce biti blagovremeno obavestena o normalizaciji saobracaja\.)?"
                    r"(?: molimo ucesnike u saobracaju da prilagode brzinu kretanja uslovima na putu\.)?", tail):
                prefix = 'Ograničen saobraćaj zbog nezgode'
            else:
                continue
            name = re.sub(r" (Istok|Zapad|Sever|Jug)$", lambda m: ' ' + m[1].lower(), approach['name'])
            found.append(f"Putevi Srbije: {prefix} na deonici {approach['left']}–{approach['right']} kod petlje {name}, ka {approach['direction']}")
            continue
        ramp = _ROAD_RAMP.fullmatch(line)
        if ramp:
            tail = _normalized(ramp['tail'])
            if re.fullmatch(r"normalizovan saobracaj nakon saobracajne nezgode\.?", tail):
                prefix = 'Normalizovan saobraćaj posle nezgode'
            elif ramp['accident'] and re.fullmatch(
                    r"saobracaj se odvija naizmenicnim propustanjem vozila, dok se na drzavnom putu "
                    + ramp['road'].lower() + r"\s+" + ramp['kind'].lower() + r" reda broj " + ramp['number']
                    + r" saobracaj odvija normalno\.(?: javnost ce biti blagovremeno obavestena o normalizaciji saobracaja\.)?"
                    + r"(?: molimo ucesnike u saobracaju da prilagode brzinu kretanja uslovima na putu\.)?", tail):
                prefix = 'Naizmenično propuštanje vozila zbog nezgode'
            else:
                continue
            found.append(f"Putevi Srbije: {prefix} kod petlje {ramp['name']}")
            continue
        match = _ROAD_SEGMENT.match(line)
        if not match or match['left'] == match['right']:
            continue
        tail = _normalized(match['tail'])
        # The direction `ka Nišu` normalizes to `ka nisu`; it is not negation.
        risk_tail = re.sub(r'\b(?:ka|prema) nisu\b', '', tail)
        if re.search(r'\b(?:nije|nisu|moguc\w*|navodno|nezvanic\w*|planiran\w*|radov\w*|vezba\w*|simulacij\w*)\b', risk_tail):
            continue
        if re.search(r'\bnormalizovan saobracaj nakon saobracajne nezgode\b', tail):
            prefix = 'Normalizovan saobraćaj posle nezgode'
        elif match['accident'] and re.search(
                r'\b(?:zatvoren\w*|obustavljen\w*)\s+(?:vozna i zaustavna|zaustavna i vozna|vozna i preticajna(?: saobracajna)?|preticajna i vozna(?: saobracajna)?|preticajna i zaustavna(?: saobracajna)?|zaustavna i preticajna(?: saobracajna)?|preticajna(?: saobracajna)?|vozna(?: saobracajna)?|zaustavna(?: saobracajna)?)\s+trak\w*\b', tail):
            prefix = 'Ograničen saobraćaj zbog nezgode'
        else:
            continue
        found.append(f"Putevi Srbije: {prefix} na deonici {match['left']}–{match['right']}")
    return found[0] if len(found) == 1 else ''


def road_safety_card(title, lead, link, now):
    card = road_bulletin(title, link, now)
    if not card:
        return None
    body = _normalized(lead)
    if re.search(r'\b(?:moguc\w*|navodno|nezvanic\w*|vezba\w*|simulacij\w*|malolet\w*|dete|povred\w*|pogin\w*|pucnj\w*|bomb\w*|eksploz\w*|nasil\w*)\b', body):
        return None
    # Exact joint A2/A4 clearance (two separate, fully affirmative clauses).
    # The second official format places the A4 pair in the first bullet,
    # followed by unrelated roadworks. Never combine facts across bullets.
    fog_body = re.sub(r'\s+', ' ', body).strip()
    a2_group = r'i a br\. 2, u zoni tunela munjino brdo, laz i trbusani magla se podigla i vidljivost je normalna\.'
    sarlah = r'i a br\. 4, u zoni tunela sarlah magla se podigla i vidljivost je normalna\.'
    if re.fullmatch(r'•?\s*' + a2_group + r'\s*•?\s*' + sarlah, fog_body):
        return dict(card, title='Putevi Srbije: Vidljivost normalizovana kod tunela Munjino brdo, Laz, Trbušani i Sarlah', verification_status='zvanicno_stanje_puta')
    fog_bullets = [part.strip() for part in re.split(r'[•\n]', body) if part.strip()]
    pair = r'i a br\. 4, (?:u )?zon[ai] tunela przojna padina i progon, nema vise magle i vidljivost je normalna\.'
    if fog_bullets and re.fullmatch(pair, fog_bullets[0]):
        # Later bullets cannot add an ambiguous location, fog or visibility
        # claim. Routine roadworks/traffic listed separately are harmless.
        if any(re.search(r'\b(?:przojna|progon|sarlah|magl\w*|vidljiv\w*)\b', x) for x in fog_bullets[1:]):
            return None
        return dict(card, title='Putevi Srbije: Vidljivost normalizovana u zoni tunela Pržojna padina i Progon', verification_status='zvanicno_stanje_puta')
    # Fail closed on malformed variants of these two clearance formats.
    if ('magla se podigla' in fog_body and any(x in fog_body for x in ('munjino brdo', 'trbusani', 'sarlah'))) or (
            'nema vise magle' in fog_body and 'przojna padina i progon' in fog_body and 'sarlah' not in fog_body):
        return None
    label = ''
    multi_fog = bool(re.match(r'\s*•?\s*nema vise magle i vidljivost je normalna, na sledecim drzavnim putevima:', body))
    if not multi_fog and re.search(r'\btunel\w* bancarev\w*\b', body) and re.search(r'\bmagl\w*\b', body):
        if re.search(r'\bnema vise magle i vidljivost je normalna\b', body):
            label = 'Putevi Srbije: Vidljivost normalizovana u zoni tunela Bancarevo'
        elif re.search(r'\bzbog pojav\w* magle vidljivost smanjena\b', body) and not re.search(r'\b(?:nije|nisu|nema vise)\b', body):
            label = 'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Bancarevo'
    elif not multi_fog and re.search(r'\btunel\w*\b', body) and re.search(r'\bmagl\w*\b', body):
        # Sarlah and the two neighbouring named tunnels are reported as
        # individual warnings, then jointly cleared by the official operator.
        if re.fullmatch(r'•?\s*i a br\. 4, (?:u )?zon[ai] tunela sarlah, przojna padina i progon, '
                        r'nema vise magle i vidljivost je normalna\.', fog_body):
            label = 'Putevi Srbije: Vidljivost normalizovana kod tunela Sarlah, Pržojna padina i Progon'
        elif (re.search(r'\bzbog pojav\w* magle (?:smanjena vidljivost|vidljivost smanjena)\b', body)
                and not re.search(r'\b(?:nije|nisu|nema vise)\b', body)):
            if re.search(r'\btunel\w* sarlah\b', body):
                label = 'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Sarlah'
            elif re.search(r'\btunel\w* przojna padina i progon\b', body):
                label = 'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Pržojna padina i Progon'
    elif re.search(r'\b(?:granicn\w* prelaz\w*|gp) gostun\b', body) and re.search(r'\bodron\w*\b', body):
        if re.search(r'\b(?:nakon|posle) (?:obustav\w* zbog )?odron\w*[^.!?]{0,100}(?:normalizovan\w* saobracaj|saobracaj (?:je )?normalizovan)\b', body):
            label = 'Putevi Srbije: Normalizovan saobraćaj kod Gostuna posle odrona'
        elif re.search(r'\bnakon obustave zbog odrona,? vozila se naizmenicno propustaju\b', body):
            label = 'Putevi Srbije: Naizmenično propuštanje vozila kod Gostuna posle odrona'
        elif re.search(r'\bobustava saobracaja zbog odrona\b', body):
            label = 'Putevi Srbije: Obustavljen saobraćaj kod graničnog prelaza Gostun zbog odrona'
        if re.search(r'\b(?:nije|nisu)\b', body):
            return None
    # The official border corridor is an explicit, separate geographic key.
    # Do not apply this label to every fog report or to a different junction.
    corridor = r'(?:[• ]*)i a br\. 4, petlja trupale\s*[-–—]\s*gp srb/bug\s*[-–—,]\s*'
    if not label and re.fullmatch(corridor + r'podigla se magla i vidljivost je normalna\.?', body):
        label = 'Putevi Srbije: Vidljivost normalizovana na deonici Trupale–granica sa Bugarskom'
    elif not label and re.fullmatch(corridor + r'(?:vidljivost smanjena zbog (?:pojave |mestimicne )?magle|zbog pojave magle (?:vidljivost smanjena|smanjena vidljivost))\.?', body):
        label = 'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Trupale–granica sa Bugarskom'
    # The operator also publishes a single coordinated clearance of the five
    # explicitly listed motorway/tunnel locations. Require the whole official
    # clearance formula and exact set of locations (order may change).
    if not label:
        clearance = re.fullmatch(r'\s*•?\s*nema vise magle i vidljivost je normalna, na sledecim drzavnim putevima:\s*(.+)\.\s*', body)
        if clearance:
            clauses = [x.strip() for x in re.split(r',\s+-\s+', re.sub(r'^-\s+', '', clearance[1].strip())) if x.strip()]
            known = {
                'i a br. 1, petlja batocina – petlja pojate',
                'i a br. 1, petlja grdelica – gp srb/rsm, kao i u zoni tunela manajle',
                'i a br. 4, petlja trupale – gp srb/bug, kao i u zoni tunela sarlah',
                'i a br. 1, na deonici petlja trupale – petlja grdelica',
                'i a br. 2, u zoni tunela munjino brdo i laz',
            }
            # Normalize dash typography only, not the route or its location.
            clauses = [re.sub(r'\s*[-—–]\s*', ' – ', x) for x in clauses]
            if len(clauses) == len(known) and set(clauses) == known:
                label = 'Putevi Srbije: Vidljivost normalizovana na navedenim deonicama A1, A2 i A4'
    if multi_fog and not label:
        return None
    # Match one exact location and weather state in the same official bullet.
    # A different tunnel's clearance does not negate the route's warning.
    if not label:
        local_fog = {
            'i a br. 5, preljina – adrani': ('na deonici Preljina–Adrani', r'\s*[-–—]\s*'),
            'i a br. 5, petlja cicevac – petlja velika drenova': ('na deonici Ćićevac–Velika Drenova', r'\s*,\s*'),
            'i a br. 1, zona tunela manajle': ('u zoni tunela Manajle', r'\s*[-–—]\s*'),
            'i a br. 2, pakovrace – prilipac': ('na deonici Pakovraće–Prilipac', r'\s*[-–—]\s*'),
            'i m br. 3, majur – loznica': ('na deonici Majur–Loznica', r'\s*[-–—]\s*'),
            'i a br. 2, zona tunela trbusani': ('u zoni tunela Trbušani', r'\s*[-–—]\s*'),
            'i a br. 2, u zoni tunela trbusani': ('u zoni tunela Trbušani', r'\s*[-–—]\s*'),
            'i a br. 2, zona tunela laz': ('u zoni tunela Laz', r'\s*[-–—]\s*'),
            'i a br. 2, u zoni tunela laz': ('u zoni tunela Laz', r'\s*[-–—]\s*'),
        }
        matched = []
        for bullet in re.split(r'[•\n]', body):
            # The following advice is a separate sentence, not an incident.
            first = bullet.strip()
            first = re.split(r'\.\s*(?:savetujemo|detaljnije informacije)', first, maxsplit=1)[0].rstrip('.')
            for location, (place, separator) in local_fog.items():
                prefix = re.escape(location).replace('\\ –\\ ', r'\s*[-–—]\s*') + separator
                if re.fullmatch(prefix + r'zbog pojave magle (?:smanjena vidljivost|vidljivost smanjena)(?: (?:na|do) \d{1,3} m)?', first):
                    matched.append('Putevi Srbije: Smanjena vidljivost zbog magle ' + place)
                elif re.fullmatch(prefix + r'nema vise magle,? (?:i )?vidljivost (?:je )?normalna', first):
                    matched.append('Putevi Srbije: Vidljivost normalizovana ' + place)
        if len(matched) == 1:
            label = matched[0]
    # Official removal of a vehicle from the emergency lane on this specific
    # corridor: require both the completed removal and unrestricted traffic.
    if not label and re.fullmatch(
            r'[• ]*i a br\. 2, preljina\s*[-–—]\s*pakovrace, ka pozegi, '
            r'vozilo koje je prethodno ucestvovalo u saobracajnoj nezgodi je uklonjeno iz zaustavne trake\. '
            r'saobracaj se odvija neometano\.?', body):
        label = 'Putevi Srbije: Normalizovan saobraćaj posle nezgode na deonici Preljina–Pakovraće'
    if not label:
        label = road_accident_label(lead)
    if not label:
        return None
    return dict(card, title=label, verification_status='zvanicno_stanje_puta')


def keep_road_safety(item, now):
    try:
        date = dt.datetime.fromisoformat(item['published_at'])
        return (item.get('source') == ROAD_SOURCE and item.get('verification_status') == 'zvanicno_stanje_puta'
                and road_link(item['source_url']) and item['id'] == hashlib.sha256(item['source_url'].encode()).hexdigest()[:20]
                and road_safety_key(item) and item.get('category') == 'Hronika'
                and item.get('region') == 'Srbija' and not item.get('summary')
                and now - dt.timedelta(hours=24) <= date <= now)
    except (TypeError, ValueError, KeyError, AttributeError):
        return False


def update_road_safety(items, card):
    key = road_safety_key(card)
    if key is None:
        return
    if key in items and items[key]['published_at'] >= card['published_at']:
        return
    items[key] = card
    # A combined bulletin appears once, with its original source URL and
    # time. Drop an older current card only when all its explicit locations
    # have newer reports. This is independent of RSS processing order.
    for old_key, old_card in list(items.items()):
        covered = ROAD_SAFETY_COVERAGE.get(old_key, {old_key})
        newer = set().union(*(ROAD_SAFETY_COVERAGE.get(k, {k}) for k, x in items.items()
                              if x['published_at'] > old_card['published_at']))
        if covered <= newer:
            del items[old_key]


PUBLIC_NOTICE_SOURCE = 'GO Obrenovac'
PUBLIC_NOTICE_PREFIX = '/vanredna-situacija-u-obrenovcu-'
# Verified service notices only: no incident details, casualty reports or accusations.
NOTICE_TYPES = (
    ('izmena-trasa-autobuskih-linija-', 'Измена траса аутобуских линија', 'Obrenovac: izmenjene trase autobuskih linija'),
    ('raspored-cisterni-sa-pijacom-vodom-', 'Распоред цистерни са пијаћом водом', 'Obrenovac: objavljen raspored cisterni sa pijaćom vodom'),
    ('telefon-za-sve-informacije-', 'Телефон за све информације', 'Obrenovac: objavljen kontakt za informacije o vanrednoj situaciji'),
)
# Some official bulletins use a different heading and URL prefix.
ADDITIONAL_NOTICE_TYPES = (
    ('/vanredna-situacija-u-obrenovcu-formiran-call-centar-za-pomoc-i-informacije/',
     'Ванредна ситуација у Обреновцу: формиран цалл центар за помоћ и информације',
     'Obrenovac: formiran pozivni centar za pomoć i informacije'),
    ('/obavestenje-staba-za-vanredne-situacije-stroga-zabrana-ulaska-u-evakuisanu-zonu-i-apel-gradjanima/',
     'Обавештење штаба за ванредне ситуације: Строга забрана уласка у евакуисану зону',
     'Obrenovac: Štab objavio zabranu ulaska u evakuisanu zonu'),
    ('/staba-za-vanredne-situacije-normalizacija-snabdevanja-elektricnom-energijom-mesnih-zajednica-',
     'Ванредна ситуација у Обреновцу: Нормализација снабдевања електричном енергијом',
     'Obrenovac: Štab objavio stanje snabdevanja strujom'),
)
LOCAL_MONTHS = dict(zip('јан феб мар апр мај јун јул авг сеп окт нов дец'.split(),
                        'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()))


def official_notice_kind(link):
    parsed = urlparse(link)
    if (parsed.scheme != 'https' or parsed.netloc != 'obrenovac.rs'
            or parsed.query or parsed.fragment or not re.fullmatch(r'/[a-z0-9-]+/', parsed.path)):
        return None
    for kind in ADDITIONAL_NOTICE_TYPES:
        if parsed.path == kind[0] or (kind[0].endswith('-') and parsed.path.startswith(kind[0])):
            return kind
    return next(((PUBLIC_NOTICE_PREFIX + slug, 'Ванредна ситуација у Обреновцу: ' + title, label)
                 for slug, title, label in NOTICE_TYPES if parsed.path.startswith(PUBLIC_NOTICE_PREFIX + slug)), None)


def official_notice(title, link, rawdate, now):
    kind = official_notice_kind(link)
    if not kind or not title.casefold().startswith(kind[1].casefold()):
        return None
    # The municipality's WordPress feed localizes the weekday and month in RFC 822.
    tail = rawdate.partition(',')[2].strip() if ',' in rawdate else rawdate
    tail = re.sub(r'[А-Яа-яЉЊЋЂЏљњћђџЈј]+', lambda m: LOCAL_MONTHS.get(m[0].casefold(), m[0]), tail)
    try:
        date = email.utils.parsedate_to_datetime(tail)
    except (TypeError, ValueError):
        return None
    if date.tzinfo is None or not now - dt.timedelta(hours=48) <= date <= now + dt.timedelta(minutes=2):
        return None
    return {
        'id': hashlib.sha256(link.encode()).hexdigest()[:20], 'title': kind[2],
        'summary': '', 'category': 'Hronika', 'region': 'Srbija',
        'source': PUBLIC_NOTICE_SOURCE, 'source_url': link,
        'published_at': date.astimezone(dt.timezone.utc).isoformat(timespec='minutes'),
        'verification_status': 'zvanicno_saopstenje',
    }


def keep_official_notice(item, now):
    try:
        kind = official_notice_kind(item.get('source_url', ''))
        date = dt.datetime.fromisoformat(item['published_at'])
        return (kind is not None and item.get('title') == kind[2] and item.get('category') == 'Hronika'
                and item.get('region') == 'Srbija' and item.get('verification_status') == 'zvanicno_saopstenje'
                and not item.get('summary') and now - dt.timedelta(hours=48) <= date <= now)
    except (TypeError, ValueError, KeyError, AttributeError):
        return False


# Site-only, neutral procedural cards. Never copy a person's name, allegation,
# incident details or excerpt. Require agreement between headline and RSS lead.
JUDICIAL_SOURCES = {
    'RTS – Hronika': ('www.rts.rs', r'/vesti/hronika/[0-9]+/[a-zA-Z0-9_-]+\.html'),
    'Južne vesti – Hronika': ('www.juznevesti.com', r'/hronika/[a-z0-9-]+/'),
    '013info – Hronika': ('013info.rs', r'/pancevo/hronika/[a-z0-9-]+/'),
    'B92': ('www.b92.net', r'/info/hronika/[0-9]+/[a-z0-9-]+/vest'),
    'Telegraf': ('www.telegraf.rs', r'/vesti/hronika/[0-9]+-[a-z0-9-]+'),
    'Nova.rs': ('nova.rs', r'/vesti/hronika/[a-z0-9-]+/'),
}
JUDICIAL_EXCLUDE = re.compile(
    r'\b(?:malolet\w*|maloljet\w*|devojcic\w*|decak\w*|djecak\w*|djevojcic\w*|deca|dece|dete|beba\w*|'
    r'uceni\w*|skol\w*|gimnaz\w*|silov\w*|seksual\w*|zlostav\w*|samoub\w*|'
    r'ubist\w*|ubij\w*|pogin\w*|premin\w*|povredj\w*|ozlijed\w*|'
    r'zrtv\w*|nasil\w*|pucnj\w*|bomb\w*|eksploz\w*)\b'
)
JUDICIAL_PREFIX = {'Južne vesti – Hronika': 'Niš i jug Srbije: ', '013info – Hronika': 'Južni Banat: ', 'RTS – Hronika': 'RTS: '}
JUDICIAL_ONLY = {'RTS – Hronika', '013info – Hronika'}
JUDICIAL_RULES = (
    (r'odredjeno\s+(?:je\s+)?zadrzavanje', r'resenje\s+o\s+zadrzavanj\w*', 'Hapšenja', 'Policija odredila zadržavanje'),
    (r'ukinuta\s+(?:prvostepena\s+)?presuda', r'ukinuo\s+je\s+prvostepenu\s+presudu[^.!?]*[.!?].{0,260}?vratio\s+predmet[^.!?]{0,100}ponovno\s+sudjenje', 'Presude', 'Ukinuta prvostepena presuda; predmet vraćen na ponovno suđenje'),
    (r'potvrdjena\s+(?:prvostepena\s+)?presuda', r'sud\s+(?:je\s+)?potvrdio\s+(?:prvostepenu\s+)?presudu', 'Presude', 'Sud potvrdio presudu'),
    (r'(?:produzen|odredjen|ukinut|produzio|odredio|ukinuo)\s+(?:je\s+)?pritvor', r'(?:produzen|odredjen|ukinut)\s+(?:je\s+)?pritvor|(?:produzio|odredio|ukinuo)\s+(?:je\s+)?pritvor', 'Sud', 'Objavljena odluka suda o pritvoru'),
    (r'(?:izrecena\s+(?:je\s+)?(?:prvostepena\s+)?presuda|sud\s+izrekao\s+presudu)', r'(?:izrekao\s+(?:je\s+)?(?:prvostepenu\s+)?presudu|izrecena\s+(?:je\s+)?(?:prvostepena\s+)?presuda)', 'Presude', 'Sud izrekao presudu'),
    (r'(?:podignuta\s+optuznica|tuzilastvo\s+podiglo\s+optuznicu)', r'podiglo\s+(?:je\s+)?optuznicu|podignuta\s+(?:je\s+)?optuznica', 'Sud', 'Tužilaštvo podiglo optužnicu'),
    (r'(?:uhapsen\w*|policija\s+uhapsila)', r'uhapsen\w*|uhapsil\w*', 'Hapšenja', 'Policija je, prema izvoru, izvršila hapšenje'),
)
JUDICIAL_AUTHORITY = re.compile(r'\b(?:policij\w*|mup|tuzilastv\w*|sud\w*)\b')
JUDICIAL_UNCERTAIN = re.compile(
    r'\b(?:navodno|nezvanicno|demant\w*|ako|da li|nije|negativnisu|nece|ne bi|mogao|mogla|moglo|mogli)\b'
    r'[^.!?]{0,55}\b(?:uhaps\w*|pritvor|presud\w*|optuznic\w*|zadrzavanj\w*)\b'
)


def judicial_section_url(source, link):
    if source not in JUDICIAL_SOURCES:
        return None
    host, path = JUDICIAL_SOURCES[source]
    parsed = urlparse(link)
    if (parsed.netloc != host or parsed.params or parsed.query or parsed.fragment
            or not re.fullmatch(path, parsed.path)
            or parsed.scheme not in ({'http', 'https'} if source == 'RTS – Hronika' else {'https'})):
        return None
    return 'https://' + host + parsed.path


def judicial_url(source, link):
    checked = judicial_section_url(source, link)
    if checked:
        return checked
    if source not in FEEDS or source in SPORT_ONLY_SOURCES | JUDICIAL_ONLY | {PUBLIC_NOTICE_SOURCE, ROAD_SOURCE}:
        return None
    configured = (urlparse(FEEDS[source]).hostname or '').removeprefix('www.')
    parsed = urlparse(link)
    if (parsed.scheme != 'https' or not configured
            or parsed.netloc not in {configured, 'www.' + configured}
            or parsed.query or parsed.params or parsed.fragment
            or len(parsed.path.strip('/')) < 8
            or source_section(link) in {'Sport', 'Zabava'}
            or re.search(r'/(?:sport|sports|zabava|showbiz|estrada|rijaliti|zadruga)(?:/|$)', parsed.path.casefold())):
        return None
    return link


# Only publish short public-safety notices from dedicated domestic feeds.
# Keep the original publication time and URL, without personal details.
LOCAL_PLACES = ('Pančevu', 'Nišu', 'Beogradu', 'Kragujevcu', 'Novom Sadu',
                'Smederevu', 'Obrenovcu', 'Velikoj Plani', 'Čačku', 'Leskovcu',
                'Vranju', 'Subotici', 'Kraljevu', 'Zrenjaninu', 'Užicu', 'Valjevu')
FIRE_TITLES = {
    f'Požar u {place}': 'Javna bezbednost' for place in LOCAL_PLACES
}


def fire_notice(source, title, lead, link, date, now):
    if source not in JUDICIAL_ONLY | {'Južne vesti – Hronika'}:
        return None
    url = judicial_section_url(source, link)
    if not url or not now - dt.timedelta(hours=48) <= date <= now:
        return None
    headline = _normalized(title)
    body = _normalized(lead).split('the post ')[0]
    if not re.match(r'^(?:ugasen |lokalizovan |izbio )?pozar u ', headline):
        return None
    if not re.search(r'\b(?:pozar (?:koji )?(?:je )?izbio|izbio (?:je )?pozar)\b', body):
        return None
    report = re.sub(r'\b(?:nema|bez) povredjenih\b', '', headline + ' ' + body)
    if ('?' in title or JUDICIAL_EXCLUDE.search(report)
            or re.search(r'\b(?:nije|povred\w*|navodno|vezba\w*|simulacij\w*|strada\w*|smrt\w*|ranjen\w*|sumnj\w*|uhaps\w*)\b', report)):
        return None
    places = [place for place in LOCAL_PLACES if re.search(r'\bu ' + _normalized(place) + r'\b', headline)]
    if len(places) != 1:
        return None
    label = 'Požar u ' + places[0]
    return {'id': hashlib.sha256(url.encode()).hexdigest()[:20],
            'title': label, 'summary': '', 'category': 'Hronika', 'region': 'Srbija',
            'stage': FIRE_TITLES[label], 'source': source, 'source_url': url,
            'published_at': date.isoformat(timespec='minutes'), 'verification_status': 'izvor_pozar'}


def keep_fire(item, now):
    try:
        url = item['source_url']
        return (item.get('verification_status') == 'izvor_pozar'
                and item['source'] in JUDICIAL_ONLY | {'Južne vesti – Hronika'}
                and judicial_section_url(item['source'], url) == url
                and item['id'] == hashlib.sha256(url.encode()).hexdigest()[:20]
                and item['title'] in FIRE_TITLES and not item.get('summary')
                and item['category'] == 'Hronika' and item['region'] == 'Srbija'
                and now - dt.timedelta(hours=48) <= dt.datetime.fromisoformat(item['published_at']) <= now)
    except (TypeError, KeyError, ValueError, AttributeError):
        return False


# Editorial headlines for the current batch, keyed by source URL hash.
CHRONICLE_TITLES = {
    "a469f829b2864d432d6d": "Požar na automobilu u Višnjičkoj ulici u Beogradu",
    "c3100d16f131a07600bc": "Kod Prijedora uhapšena osoba ranije osuđena za ratni zločin",
    "928eca79b6a61f70e80a": "Ugašen požar kod hotela Hajat na Novom Beogradu",
    "93679d291237039e139e": "Hapšenje zbog sumnje na izazivanje požara u lokalu na Voždovcu",
    "ab4a0d5470bf415ac22a": "U Obrenovcu najavljena sahrana vatrogasca stradalog u Bariču",
    "b7fdd9d5ef1b6ea51256": "Kod Kovina uhapšena dvojica zbog sumnje na krađu goriva iz manastira",
    "09dbd951fa6b9fc6a6cb": "Provala u manastir u Gaju – nestalo oko 200 litara goriva i alat",
    "bb86e4559ead133cc5c5": "Policija vratila stvari ukradene iz manastira kod Kovina",
    "2783cee3bf5032724b3b": "Hapšenje po nalogu Tužilaštva za organizovani kriminal",
    "45b2d3bbc6d09f97976d": "Gaj – dvojica osumnjičena za krađu goriva i alata iz manastira",
    "98d6a83ff25eba0caf54": "Saobraćajna nezgoda na putu Čačak–Kraljevo",
    "77857e931440aa30dc03": "Ugašen požar u fabrici „Prva iskra“ u Bariču",
    "1efc6bb070ca59beb472": "Dve osobe povređene u dva noćna udesa u Beogradu",
    "f4929a5aee8de199e401": "Barič posle eksplozije – snimci iz naselja",
    "01cb540964d0c7329fb7": "Barič – svedočenje o prvim trenucima posle eksplozije",
    "49ac6acddc0a4dede7ee": "MUP objavio snimak hapšenja 13 osumnjičenih za pranje novca u Lebanu",
    "b89792f08ebe9981ba36": "Uhapšeno 13 osoba zbog sumnje da su oštetile budžet Lebana za 45 miliona dinara",
    "0cbf6e00756490c1d271": "Hapšenja zbog sumnje na korupciju i štetu po budžet",
    "61e1c1a6b2023ab8d722": "Stanovnik Male Moštanice ostao bez doma posle eksplozije u Bariču",
    "c288fb463e668d798401": "Na jugu Srbije uhapšeno 13 osoba zbog sumnje na pranje novca i zloupotrebu položaja",
    "45372e49ddd38a3b63b7": "Uhapšeno 15 osoba zbog sumnje na pranje novca u IT sektoru",
    "0cb92aa28abcb5f6f14e": "Hapšenja u Beogradu zbog sumnje na pranje novca u IT sektoru",
    "637054be6f6e4cc25284": "Uhapšeno 13 osoba zbog sumnje da su oštetile budžete Lebana i drugih opština",
    "0e456206d5a31a9a7f47": "Uhapšeno 15 osoba zbog sumnje da su pranjem novca stekle 40 miliona evra",
    "e68cc9660686c9ad9c5b": "Policija uhapsila 15 osoba",
    "4fc346f2e154a1c0ef33": "Tužilaštvo sumnja na pranje novca u IT sektoru, uhapšeno 15 osoba",
    "8d36178029009df59afa": "Hapšenja zbog sumnje na pranje 40 miliona evra",
    "54fdcd236bc3116c0d1d": "Uhapšeno 15 osumnjičenih za pranje novca u IT sektoru",
    "4ab7fea14f7ac7c96f86": "Državljanin Srbije uhapšen zbog sumnje na nezakonitu trgovinu akciznom robom",
    "cf130494247e56f9bf47": "Na jugu Srbije uhapšeno 13 osoba zbog sumnje na zloupotrebu položaja i pranje novca",
    "fe9bbae6779a62c07468": "Uhapšeno 13 osoba zbog sumnje da su fiktivnim uslugama oštetile lokalne budžete",
    "a9386241a5884642888b": "Subotica – petoro uhapšeno zbog sumnje na krađu u prodavnici",
    "a6d521746316077f0545": "Pet osoba iz Subotice uhapšeno zbog sumnje da su opljačkale prodavnicu",
    "b91d251a0e64b2d452cd": "Petoro iz Subotice uhapšeno zbog sumnje na pljačku prodavnice",
    "88bc47e0801d15d264c4": "Podignuta optužnica protiv čelnika MSK Kikinda",
    "dea65ceabbee52cd8bda": "Hapšenje na auto-putu kod Aleksinca zbog sumnje na pljačku",
    "fab06ba9824e1cb2bbc3": "U Ulcinju uhapšen muškarac po međunarodnoj poternici",
    "47191e00c788308a631e": "Mladić uhapšen zbog sumnje da je pucao na vrata kluba u Beogradu",
    "0fe0b5546b00c0123311": "Hapšenje zbog sumnje da je mladić pucao na vrata beogradskog kluba",
    "5f6cfec31395aafa2eab": "Hapšenje povodom pucnjave u klubu na Starom gradu"
}


# Only use neutral subjects corroborated by both RSS fields. Do not publish
# names, raw excerpts or allegations inferred solely from URL keywords.
ARREST_TOPICS = (
    (r'primanj\w+ mita|primio mito|primila mito|primili mito', 'primanje mita'),
    (r'(?:izazv\w*|izazivanj\w+) pozar\w*', 'izazivanje požara'),
    (r'(?:kradj\w*|krali|ukra[lo]\w*).{0,45}(?:kutij\w*|kas\w*).{0,30}pomoc\w*', 'krađu novca namenjenog humanitarnoj pomoći'),
    (r'(?:(?:posedovanj\w*|drzanj\w*|pronadj\w*|vrst\w+)\s+(?:opojne )?drog\w*)', 'nedozvoljeno posedovanje droge'),
    (r'izazivanj\w+ pozar\w*', 'izazivanje požara'),
    (r'proval\w*.{0,25}manastir\w*', 'provalu u manastir'),
    (r'pranj[aeu] novca', 'pranje novca'),
    (r'trgovin\w+ ljudima', 'trgovinu ljudima'),
    (r'prodaj\w+ (?:opojne )?droge', 'prodaju droge'),
    (r'tesk\w+ kradj\w+', 'tešku krađu'),
    (r'kradj\w*|ukra[lo]\w*', 'krađu'),
    (r'privrednik\w*[^.!?]{0,100}prevar[aeui]|prevar[aeui] u privrednom poslovanju', 'prevaru u privrednom poslovanju'),
    (r'prevar[aeui]', 'prevaru'),
    (r'korupcij\w+', 'korupciju'),
    (r'razbojnistv\w+', 'razbojništvo'),
    (r'pljack\w+', 'pljačku'),
    (r'zloupotreb\w+ (?:sluzbenog )?polozaja', 'zloupotrebu položaja'),
    (r'krijumcari[ol]\w* dizel|dovozio dizel[^.!?]{0,85}nelegalno ga prodavao', 'krijumčarenje dizela'),
    (r'krijumcarenj\w+', 'krijumčarenje'),
    (r'falsifikovanj\w+', 'falsifikovanje'),
    (r'utaj\w+ poreza', 'utaju poreza'),
)


def arrest_context(headline, excerpt):
    def both(pattern):
        signal = re.compile(r'\b(?:' + pattern + r')\b')
        return signal.search(headline) and signal.search(excerpt)

    subject = next((name for pattern, name in ARREST_TOPICS if both(pattern)), '')
    # A city named as the court's seat or someone's address is not
    # automatically the arrest location. Require the same location and
    # explicit arrest wording in both fields before naming a place.
    def arrest_at(text, place):
        city = 'u ' + _normalized(place)
        return re.search(r'\b(?:uhapsen\w*|uhapsila|uhapsili) (?:[a-z]+ ){0,4}' + city + r'\b', text)
    places = [name for name in LOCAL_PLACES if arrest_at(headline, name) and arrest_at(excerpt, name)]
    place = places[0] if len(places) == 1 else ''
    return subject, place


DETENTION_GENERIC = 'Objavljena odluka suda o pritvoru'
DETENTION_ACTIONS = (
    (r'(?:odredjen|odredio)', 'Određen pritvor'),
    (r'(?:produzen|produzio)', 'Produžen pritvor'),
    (r'(?:ukinut|ukinuo)', 'Ukinut pritvor'),
)


def detention_action(headline, excerpt):
    # When more than one action is mentioned, don't choose one by order.
    def matches(text):
        return {label for pattern, label in DETENTION_ACTIONS
                if re.search(r'\b' + pattern + r'\s+(?:je\s+)?pritvor\b', text)}
    h, e = matches(headline), matches(excerpt)
    return next(iter(h)) if len(h) == 1 and h == e else ''


def detention_title(item, fallback):
    label = item.get('detention_action')
    if not any(label == value for _, value in DETENTION_ACTIONS):
        return fallback
    place = item.get('detention_place')
    subject = item.get('detention_subject')
    if place in LOCAL_PLACES:
        label += ' u ' + place
    if any(subject == value for _, value in ARREST_TOPICS):
        label += ' u predmetu zbog sumnje na ' + subject
    return JUDICIAL_PREFIX.get(item['source'], '') + label


# Verified same court decision (17 Dec), not a text-similarity heuristic.
# Sources disagree on the number of people, so omit it from the shared title.
MONEY_CASE_TITLE = 'Viši sud u Beogradu odredio pritvor u istrazi o pranju novca'
MONEY_CASE_URLS = {
    'B92': 'https://www.b92.net/info/hronika/294610/odredjen-pritvor-za-13-osumnjicenih-da-su-nezakonito-stekli-40-miliona-evra/vest',
    'Euronews Srbija': 'https://www.euronews.rs/srbija/aktuelno/257058/pritvor-do-30-dana-za-11-osumnjicenih/vest',
    'Espreso': 'https://www.espreso.co.rs/vesti/hronika/1635588/muz-ane-korac-ostaje-iza-resetaka-odredjen-pritvor-za-11-osumnjicenih-zbog-pranja-40-miliona-evra',
    'Insajder': 'https://insajder.net/prenosimo/visi-sud-u-beogradu-odredio-pritvor-za-13-osumnjicenih-da-su-pranjem-novca-nezakonito-stekli-40-miliona-evra',
}


def judicial_identity(item):
    url, source = item['source_url'], item['source']
    path = urlparse(url).path
    b92 = re.fullmatch(r'/info/(?:hronika|region|politika|drustvo)/(\d+)/[^/]+/vest/?', path) if source == 'B92' else None
    if (item.get('stage') == 'Sud'
            and ((b92 and b92[1] == '294610') or MONEY_CASE_URLS.get(source) == url)):
        return ('confirmed-case', '2026-12-17-money-case-detention')
    if b92:
        return ('B92', b92[1])
    return ('URL', url)


def group_judicial(cards):
    grouped = {}
    for item in cards:
        grouped.setdefault(judicial_identity(item), []).append(item)
    for key, batch in grouped.items():
        if key[0] != 'confirmed-case':
            # A source may update a slug without changing the article ID.
            yield batch[-1]
            continue
        # Prefer a verified canonical URL, not a redirecting stale B92 slug.
        rank = {name: idx for idx, name in enumerate(MONEY_CASE_URLS)}
        item = min(batch, key=lambda x: (
            x['source_url'] != MONEY_CASE_URLS[x['source']], rank[x['source']]))
        links = {entry['name']: entry for entry in item.get('other_sources', [])
                 if isinstance(entry, dict) and entry.get('name') in MONEY_CASE_URLS
                 and entry.get('url') == MONEY_CASE_URLS[entry['name']] and entry.get('date')}
        for x in batch:
            links[x['source']] = {'name': x['source'], 'url': MONEY_CASE_URLS[x['source']], 'date': x['published_at']}
        links.pop(item['source'], None)
        yield dict(item, title=MONEY_CASE_TITLE, other_sources=list(links.values()))


# Verified editorial headlines for already published cards. Only fixed
# public facts, never details inferred from URL slugs.
CHRONICLE_TITLES.update({
    '69cec7d5c9b77e3e1f46': 'U Nišu uhapšen službenik Srbijavoda zbog sumnje na primanje mita',
    'dc394aaf91d099c5f737': 'U Nišu uhapšen službenik Srbijavoda zbog sumnje na primanje mita',
    'd6e9971e3270aca0d5e0': 'U Nišu uhapšen službenik Srbijavoda zbog sumnje na primanje mita',
    '929df1bf90211184aee7': 'Hapšenje zbog sumnje na krađu novca iz kutija za humanitarnu pomoć',
    'b1d2aaae8a1497e8381a': 'Hapšenje zbog sumnje na izazivanje požara na automobilu u Beogradu',
    '84a1a890295dfdefc338': 'Uhapšen carinski službenik zbog sumnje na zloupotrebu položaja',
    '61b1af14a0d55d4036d2': 'N1: Ukinut pritvor i poništena međunarodna poternica za vojnim analitičarem',
    'b18cc758636877b06016': 'Uhapšeno 13 osoba zbog sumnje na pranje novca',
    'ed34a73d9801b1fee428': 'Uhapšeno 13 osoba zbog sumnje na pranje novca',
})


def chronicle_title(item, fallback):
    return CHRONICLE_TITLES.get(item['id']) or automatic_chronicle_title(item, fallback)


def automatic_chronicle_title(item, fallback):
    if not item.get('judicial'):
        return fallback
    if item.get('stage') == 'Sud' and judicial_identity(item)[0] == 'confirmed-case':
        return MONEY_CASE_TITLE
    subject = item.get('arrest_subject') or item.get('detention_subject')
    subject = subject if any(subject == value for _, value in ARREST_TOPICS) else ''
    if not subject:
        return ''
    base = re.sub(r'^' + re.escape(JUDICIAL_PREFIX.get(item['source'], '')), '', fallback)
    if item.get('stage') == 'Hapšenja' and base != 'Policija odredila zadržavanje':
        label = 'Hapšenje'
        place = item.get('arrest_place')
        if place in LOCAL_PLACES:
            label += ' u ' + place
        return label + ' zbog sumnje na ' + subject
    if base == DETENTION_GENERIC:
        return detention_title(item, '') if item.get('detention_action') else ''
    # Use the same confirmed subject for the procedural update, not a
    # claim that the person was found guilty of the underlying offence.
    if base in {'Policija odredila zadržavanje', 'Sud potvrdio presudu',
                'Sud izrekao presudu', 'Tužilaštvo podiglo optužnicu',
                'Ukinuta prvostepena presuda; predmet vraćen na ponovno suđenje'}:
        return base + ' u predmetu koji se odnosi na ' + subject
    # Stored cards are validated against the base label in keep_judicial.
    return ''


def publishable_judicial(cards):
    for item in cards:
        if item['id'] == 'b43b91bca780c1ff35fc':
            # Source cites birth year 2008 without a birthday. Do not
            # infer adulthood from a year alone.
            continue
        if item['title'] == MONEY_CASE_TITLE and item.get('other_sources'):
            yield item
            continue
        for _, _, stage, base in JUDICIAL_RULES:
            if stage != item.get('stage'):
                continue
            base = JUDICIAL_PREFIX.get(item['source'], '') + base
            headline = chronicle_title(item, base)
            if headline and (item['id'] in CHRONICLE_TITLES or item['title'] in (base, headline)):
                yield dict(item, title=headline)
                break
        else:
            print('Hronika: proceduralna vest bez potvrđenog konteksta, ' + item['id'])



def judicial_card(source, title, lead, link, date, now):
    in_section = bool(judicial_section_url(source, link) or source_section(link) == 'Hronika')
    link = judicial_url(source, link)
    headline, excerpt = (_normalized(re.sub(r'\b(?:nisu|нису)\b', 'negativnisu', value, flags=re.I))
                         for value in (title, lead))
    if (not link or '?' in title or re.search(r'\b(?:[1-9]|1[0-7])[- ]godisnj\w*', headline + ' ' + excerpt)
            or not now - dt.timedelta(hours=72) <= date <= now
            or not JUDICIAL_AUTHORITY.search(excerpt)
            or (not in_section and (REALITY.search(title + ' ' + lead)
                or FICTION_OR_METAPHOR.search(title + ' ' + lead)
                or not re.search(r'\b(?:policij\w*|mup|tuzilastv\w*|sud|suda|sudu|sudom|sudsko\w*)\b', excerpt)))
            or (source not in {'Južne vesti – Hronika', '013info – Hronika'} and region(title + ' ' + lead) != 'Srbija'
                and not (source == 'RTS – Hronika' and region(headline + ' ' + excerpt) == 'Srbija')
                and not (in_section and (any(re.search(r'\bu ' + _normalized(place) + r'\b', headline)
                                             for place in LOCAL_PLACES)
                    or (source == 'RTS – Hronika'
                        and re.search(r'\bu srbiji\b', headline)
                        and re.search(r'\b(?:u srbiji|na teritoriji srbije)\b', excerpt)))))
            or JUDICIAL_EXCLUDE.search(headline + ' ' + excerpt)
            or JUDICIAL_UNCERTAIN.search(headline + ' ' + excerpt)):
        return None
    for pattern, evidence, stage, label in JUDICIAL_RULES:
        if re.search(r'\b(?:' + pattern + r')\b', headline) and re.search(r'\b(?:' + evidence + r')\b', excerpt):
            context = {}
            subject, place = arrest_context(headline, excerpt)
            if subject:
                context['arrest_subject'] = subject
            if stage == 'Hapšenja' and place:
                context['arrest_place'] = place
            if label == DETENTION_GENERIC:
                action = detention_action(headline, excerpt)
                if action:
                    context['detention_action'] = action
                    if subject:
                        context['detention_subject'] = subject
            return {**context, 'id': hashlib.sha256(link.encode()).hexdigest()[:20],
                    'title': JUDICIAL_PREFIX.get(source, '') + label,
                    'summary': '', 'category': 'Hronika', 'region': 'Srbija',
                    'stage': stage, 'judicial': True, 'source': source, 'source_url': link,
                    'published_at': date.isoformat(timespec='minutes'), 'verification_status': 'izvor_faza_postupka'}
    return None


def keep_judicial(item, now):
    try:
        link = item['source_url']
        return (item.get('verification_status') == 'izvor_faza_postupka'
                and judicial_url(item['source'], link) == link
                and item.get('category') == 'Hronika' and item.get('region') == 'Srbija'
                and item.get('judicial') is True and not item.get('summary')
                and item.get('id') == hashlib.sha256(link.encode()).hexdigest()[:20]
                and (item['id'] in CHRONICLE_TITLES or judicial_identity(item)[0] == 'confirmed-case'
                    or re.fullmatch(r'Hapšenje u .+|.+ o hapšenju – \d{2}\. \d{2}\. u \d{2}:\d{2}', item.get('title', ''))
                    or any(item.get('stage') == stage and item.get('title') in (JUDICIAL_PREFIX.get(item['source'], '') + label,
                        automatic_chronicle_title(item, JUDICIAL_PREFIX.get(item['source'], '') + label),
                        chronicle_title(item, JUDICIAL_PREFIX.get(item['source'], '') + label))
                        for _, _, stage, label in JUDICIAL_RULES))
                and now - dt.timedelta(hours=72) <= dt.datetime.fromisoformat(item['published_at']) <= now)
    except (TypeError, AttributeError, KeyError, ValueError):
        return False


MOURNING_TITLE = 'U Srbiji počela trodnevna žalost'


def mourning_card(source, title, lead, link, date, now):
    if source != 'B92' or not judicial_section_url(source, link) or not now - dt.timedelta(hours=36) <= date <= now:
        return None
    h, body = _normalized(title), _normalized(lead)
    if not re.match(r'^pocela\s+trodnevna\s+zalost\b', h) or not re.match(
            r'^u\s+srbiji\s+danas\s+pocinje\s+trodnevna\s+zalost[, ]+(?:koju\s+je\s+)?proglasila\s+vlada\s+srbije\b', body):
        return None
    return {'id': hashlib.sha256(link.encode()).hexdigest()[:20],
            'title': MOURNING_TITLE, 'summary': '', 'category': 'Hronika',
            'region': 'Srbija', 'source': source, 'source_url': link,
            'published_at': date.isoformat(timespec='minutes'),
            'verification_status': 'izvor_odluka_o_zalosti'}


def keep_mourning(item, now):
    try:
        link = item['source_url']
        return (item.get('verification_status') == 'izvor_odluka_o_zalosti'
                and item.get('source') == 'B92' and item.get('title') == MOURNING_TITLE
                and item.get('category') == 'Hronika' and item.get('region') == 'Srbija'
                and not item.get('summary') and judicial_section_url('B92', link) == link
                and item.get('id') == hashlib.sha256(link.encode()).hexdigest()[:20]
                and now - dt.timedelta(hours=36) <= dt.datetime.fromisoformat(item['published_at']) <= now)
    except (TypeError, AttributeError, KeyError, ValueError):
        return False


# Public shelter notices are useful even when a source files them under
# Društvo. Only publish the service information, never victim details.
SHELTER_SOURCES = {'RTS', 'Blic', 'N1', 'Euronews Srbija'}
SHELTER_LINK = {
    'RTS': r'/vesti/(?:drustvo|hronika)/[0-9]+/[a-z0-9-]+\.html',
    'Blic': r'/vesti/(?:drustvo|hronika)/[a-z0-9-]+/[a-z0-9]+/?',
    'N1': r'/vesti/[a-z0-9-]+/?',
    'Euronews Srbija': r'/srbija/(?:drustvo|aktuelno)/[0-9]+/[a-z0-9-]+/vest/?',
}
SHELTER_TITLE = 'Barič: Grad Beograd najavio privremeni smeštaj na Sajmu'
SHELTER_STATUS = 'izvor_privremeni_smestaj'


def shelter_link(source, link):
    return (source in SHELTER_SOURCES and judicial_url(source, link) == link
            and bool(re.fullmatch(SHELTER_LINK[source], urlparse(link).path)))


def shelter_card(source, title, lead, link, date, now):
    if not shelter_link(source, link) or not now - dt.timedelta(hours=36) <= date <= now:
        return None
    h, body = _normalized(title), _normalized(lead)
    # Independently require both RSS fields to identify the same official
    # shelter, rather than infer it from the article URL or tragedy keywords.
    for text in (h, body):
        if (not re.search(r'\bbaric\w*\b', text)
                or not re.search(r'\bbeogradsk\w+\s+saj\w*\b', text)
                or not re.search(r'\b(?:smest\w*|zbrin\w*|prihvat\w*)\b', text)
                or re.search(r'\b(?:nece|nije|otkazan\w*|nezvanicno|navodno|demant\w*)\b', text)):
            return None
    if '?' in title or not re.search(r'\b(?:sapic\w*|grad\s+beograd|gradonacelnik\w*|grad\s+najavljuje)\b', h + ' ' + body):
        return None
    return {'id': hashlib.sha256(link.encode()).hexdigest()[:20], 'title': SHELTER_TITLE,
            'summary': '', 'category': 'Hronika', 'region': 'Srbija',
            'source': source, 'source_url': link, 'published_at': date.isoformat(timespec='minutes'),
            'verification_status': SHELTER_STATUS}


def keep_shelter(item, now):
    try:
        link = item['source_url']
        return (item.get('verification_status') == SHELTER_STATUS and item.get('title') == SHELTER_TITLE
                and item.get('category') == 'Hronika' and item.get('region') == 'Srbija'
                and not item.get('summary') and shelter_link(item['source'], link)
                and item.get('id') == hashlib.sha256(link.encode()).hexdigest()[:20]
                and now - dt.timedelta(hours=36) <= dt.datetime.fromisoformat(item['published_at']) <= now)
    except (TypeError, AttributeError, KeyError, ValueError):
        return False



# Link to domestic public-safety coverage without republishing sensitive
# headlines, names, casualty counts or claims about responsibility.
REPORT_PLACES = {
    'Barič': r'baric(?:a|u|em)?', 'Obrenovac': r'obrenov(?:ac|ca|cu)',
    'Beograd': r'beograd(?:a|u)?', 'Novi Sad': r'nov(?:i sad|om sadu|og sada)',
    'Niš': r'nis(?:a|u)?', 'Pančevo': r'pancev[oua]',
    'Kragujevac': r'kragujev(?:ac|ca|cu)', 'Smederevo': r'smederev[oua]',
    'Velika Plana': r'velik(?:a plana|oj plani|e plane)',
    'Čačak': r'cac(?:ak|ku|ka)', 'Kraljevo': r'kraljev[oua]',
    'Subotica': r'subotic[aei]', 'Leskovac': r'leskov(?:ac|ca|cu)',
    'Zrenjanin': r'zrenjanin(?:a|u)?', 'Užice': r'uzic[aeu]',
    'Valjevo': r'valjev[oua]', 'Vranje': r'vranj[eau]',
    'Novi Pazar': r'nov(?:i pazar|om pazaru|og pazara)',
    'Sremska Mitrovica': r'sremsk(?:a mitrovica|oj mitrovici|e mitrovice)',
    'Čajetina': r'cajetin[aeiu]', 'Kovin': r'kovin(?:u|a)?', 'Pirot': r'pirot(?:a|u)?',
    'Kikinda': r'kikind[ai]', 'Sombor': r'sombor(?:a|u)?',
}
REPORT_TOPICS = (
    (r'dan\w* zalosti', 'Dan žalosti'),
    (r'stab\w* za vanredne situacije', 'Rad štaba za vanredne situacije'),
    (r'satelitsk\w* snim\w*', 'Satelitski snimci područja'),
    (r'evakui\w*|evakuacij\w*', 'Evakuacija stanovništva'),
    (r'pozar\w*|gorel\w*', 'Izveštaj o požaru'),
    (r'mup|policij\w*|vanredn\w* situacij\w*', 'Pomoć i zaštita na terenu'),
    (r'vatrogas\w*', 'Izveštaj o intervenciji vatrogasaca'),
    (r'sudar\w*|udes|udesa|udesu|saobracajn\w* (?:nezgod|nesrec)\w*', 'Izveštaj o saobraćajnoj nezgodi'),
    (r'poplav\w*', 'Izveštaj o poplavama'),
    (r'eksplozij\w*|detonacij\w*', 'Izveštaj o eksploziji'),
)
REPORT_SKIP = re.compile(
    r'\b(?:malolet\w*|maloljet\w*|devojcic\w*|decak\w*|deca|dece|dete|beba\w*|uceni[kc]\w*|'
    r'silov\w*|seksual\w*|zlostav\w*|samoub\w*|ubist\w*|ubij\w*|osumnjic\w*|uhaps\w*|'
    r'optuz\w*|sabotaz\w*|diverzij\w*|vezba\w*|simulacij\w*|demant\w*|navodno|'
    r'godisnjic\w*|nepotvrdjen\w*|nije bilo|nije doslo|nije izbio|lazn\w*)\b'
)


LOCAL_REPORT_PATHS = {
    'Blic': r'/vesti/(?:drustvo|beograd)/[a-z0-9-]+/[a-z0-9]+',
    'N1': r'/vesti/[a-z0-9-]+/',
    'Telegraf': r'/vesti/beograd/[0-9]+-[a-z0-9-]+',
}


def report_link(source, link):
    checked = judicial_url(source, link)
    # Some sources list local public-safety reports under general news.
    if checked and source in LOCAL_REPORT_PATHS and re.fullmatch(
            LOCAL_REPORT_PATHS[source], urlparse(checked).path):
        return checked
    if checked and (judicial_section_url(source, checked)
                    or re.search(r'/(?:crna-)?hronika/(?!region/)', urlparse(checked).path)):
        return checked


# Editorial corrections for sources already read in full or checked against
# their own headline and lead. Do not infer facts from URL text.
CHRONICLE_TITLES.update({
    '1fba50eab264e92a3b81': 'Dva vozila sudarila se na starom putu Čačak–Kraljevo kod Viljuše',
    '45a9a124ec5b7b5af790': 'Blic objavio priče o stradalima u eksploziji u Bariču',
    'c7e04b5266b33c4d3748': 'Dve saobraćajne nezgode u Beogradu tokom noći, ima lakše povređenih',
    '57073165a1fc59a28736': 'Vozač poginuo nakon što je automobil sleteo s puta kod Subotice',
    '42e163a4e420b84e3a8e': 'Republički štab održao sednicu o posledicama eksplozije u Bariču',
    'a9b34fa7fe0cec1ede18': 'Ugašen požar u podzemnoj garaži na Novom Beogradu',
    'eef4be8a46577718f6ad': 'Satelitski snimci pokazuju štetu na objektima posle eksplozije u Bariču',
})

# Event and place have already been checked in BOTH source fields. Add a
# concrete detail only from the lead with narrow, affirmative patterns.
# Never render the lead, a person's identity, a victim count or a raw title.
REPORT_DETAILS = {
    'Izveštaj o saobraćajnoj nezgodi': (
        (r'lancan\w* sudar\w*', 'U lančanom sudaru učestvovalo i vatrogasno vozilo',
         r'(?:saobracajn\w* (?:nesrec|nezgod)\w*)[^.!?]{0,140}ucestvovalo vise vozila[^.!?]{0,30}medju kojima i vatrogasno'),
        (r'poginu\w*|nastrada\w*', 'Vozač poginuo posle sletanja vozila s puta',
         r'vozac\w*.{0,32}(?:poginu\w*|nastrada\w*)[^.!?]{0,150}slet\w+ (?:sa|s) puta'),
        (r'slet\w+', 'Vozilo sletelo s puta', r'slet\w+ (?:sa|s) puta'),
        (r'dve saobracajn\w+', 'Dve saobraćajne nezgode tokom noći', r'tokom noci[^.!?]{0,55}dve saobracajn\w+'),
        (r'sudar\w*|dva vozila', 'Sudar dva vozila', r'sudaril\w* se dva vozila|sudar dva vozila'),
        (r'sudar\w*', 'Sudar autobusa i automobila', r'sudar\w* autobusa i automobila'),
    ),
    'Izveštaj o požaru': (
        (r'goreli magacini', 'Goreli magacini, policija kaže da nema povređenih',
         r'goreli su magacini|goreli magacini'),
        (r'ugasen\w*', 'Ugašen požar u podzemnoj garaži', r'ugasen\w* (?:je )?pozar u podzemnoj garazi'),
        (r'ugasen\w*', 'Ugašen požar u fabrici', r'ugasen\w* (?:je )?pozar u fabrici'),
        (r'pozar\w*|zapalio', 'Izbio požar na automobilu', r'izbio (?:je )?pozar na (?:parkiranom )?automobilu|zapalio se automobil'),
        (r'pozar\w*', 'Požar u stambenoj zgradi', r'pozar (?:je izbio )?u stambenoj zgradi'),
        (r'pozar\w*', 'Požar na krovu kuće', r'pozar (?:je izbio )?na krovu kuce'),
    ),
    'Izveštaj o eksploziji': (
        (r'prvoj iskri|prva iskra', 'Objavljene priče o stradalima u eksploziji u fabrici Prva iskra',
         r'(?:lica,? imena i cele sudbine|porodice,? prijatelji i kolege otkrivaju ko su)'),
    ),
    'Rad štaba za vanredne situacije': (
        (r'eksplozij\w*', 'Štab održao sednicu o posledicama eksplozije', r'odrzao (?:je )?danas sednicu[^.!?]{0,240}nakon eksplozije'),
    ),
    'Satelitski snimci područja': (
        (r'razaranj\w*|ostecenj\w*|objek\w*', 'Satelitski snimci pokazuju štetu na objektima',
         r'(?:unisteno|osteceno|ostecenja)[^.!?]{0,35}objek\w*|objek\w*[^.!?]{0,35}(?:unisteno|osteceno|ostecenja)'),
    ),
    'Evakuacija stanovništva': (
        (r'evakui\w*|evakuacij\w*', 'Evakuisani stanari zgrade', r'evakuisani (?:su )?stanari zgrade'),
        (r'evakui\w*|evakuacij\w*', 'Otvoren privremeni smeštaj za evakuisane građane', r'otvoren (?:je )?privremeni smestaj za evakuisane'),
    ),
    'Izveštaj o intervenciji vatrogasaca': (
        (r'vatrogas\w*', 'Vatrogasci izvukli ljude iz poplavljenih objekata', r'vatrogasci (?:su )?izvukli ljude iz poplavljenih'),
    ),
    'Izveštaj o poplavama': (
        (r'poplav\w*', 'Zbog poplave zatvoren put', r'zbog poplav\w* zatvoren (?:je )?put'),
        (r'poplav\w*', 'Poplavljeni stambeni objekti', r'poplavljeni (?:su )?stambeni objekti'),
    ),
    'Pomoć i zaštita na terenu': (
        (r'mup', 'MUP i Sektor za vanredne situacije štite građane',
         r'pripadnici ministarstva unutrasnjih poslova nastavljaju aktivnosti[^.!?]{0,230}zastite gradjana[^.!?]{0,210}sektora za vanredne situacije'),
    ),
    'Dan žalosti': (
        (r'zalosti', 'Proglašen dan žalosti nakon eksplozije', r'proglas\w*[^.!?]{0,24}dan zalosti[^.!?]{0,120}(?:posle|nakon) eksplozije'),
    ),
}


def report_detail(label, head, lead):
    # Avoid turning a question, denial or conditional into a fact.
    for sentence in re.split(r'[.!?;]', lead):
        if re.search(r'\b(?:(?<!u )nisu|nije|nece|ne bi|mogao|mogla|moglo|ako|nezvanicno|navodno)\b', sentence):
            continue
        for subject, detail, signal in REPORT_DETAILS.get(label, ()):
            if re.search(r'\b(?:' + subject + r')\b', head) and re.search(r'\b(?:' + signal + r')\b', sentence):
                return detail
    return ''



ROAD_VERGE_FIRE = 'Požar pored auto-puta Beograd–Niš kod Mihajlovca'
SUBOTICA_ROAD_SIGNS = 'NPS Subotica: Policija utvrdila nepravilnosti u privremenoj signalizaciji na Majšanskom putu'
SAJKAS_ACCIDENT = 'Saobraćajna nezgoda na putu između Šajkaša i Budisave'
MIRIJEVO_EXTINGUISHED = 'Beograd: Ugašen požar u stanu u Mirijevu'
PECINCI_TRAFFIC = 'Saobraćajna nezgoda kod Pećinaca'
SMEDEREVO_BYPASS_TRAFFIC = 'Saobraćajna nesreća na obilaznici kod Smedereva'
KIKINDA_DISTRICT_TRAFFIC = 'Kikinda: Saobraćajna nezgoda u Distričkoj ulici'
CACAK_ENTRANCE_TRAFFIC = 'Čačak: Saobraćajna nezgoda na ulazu u grad'
NOVI_SAD_RIVER_RESCUE = 'Novi Sad: Rečna policija izvukla osobu iz Dunava'
NIS_NEW_YEAR_TRAFFIC = 'Niš: Policija evidentirala šest saobraćajnih nezgoda tokom novogodišnje noći'
LOCAL_REPORT_TITLES = {
    NIS_NEW_YEAR_TRAFFIC: {'Južne vesti – Hronika', 'Južne vesti'},
    KIKINDA_DISTRICT_TRAFFIC: {'Blic'},
    CACAK_ENTRANCE_TRAFFIC: {'Blic'},
    NOVI_SAD_RIVER_RESCUE: {'Blic'},
    PECINCI_TRAFFIC: {'RTS – Hronika', 'RTS'},
    SMEDEREVO_BYPASS_TRAFFIC: {'RTS – Hronika', 'RTS'},
    MIRIJEVO_EXTINGUISHED: {'Blic'},
    SAJKAS_ACCIDENT: {'Blic'},
    ROAD_VERGE_FIRE: {'Blic'},
    SUBOTICA_ROAD_SIGNS: {'N1'},
}


def local_report_title(source, head, body):
    # Direct local police aggregate for New Year's Eve. Require the same
    # city and agency in the lead, the explicit interval and matching counts;
    # never expose injury counts, identities or individual circumstances.
    if (source in {'Južne vesti – Hronika', 'Južne vesti'}
            and re.fullmatch(r'pu nis: noc u nisu protekla relativno mirno [–-] 6 saobracajki i 3 narusavanja javnog reda i mira', head)
            and not re.search(r'\b(?:nije|nisu zabelez\w*|nezvanic\w*|moguc\w*|ranij\w*|arhiv\w*|proslogodisnj\w*|pogin\w*|strad\w*|smrt\w*|nasil\w*|napad\w*|pucnj\w*|bomb\w*|eksploz\w*)\b', body)):
        sentences = body.split('.', 3)  # date ordinals are part of the interval
        if (re.fullmatch(r'novogodisnja noc i jutro protekli su u nisu, kako kazu u policijskoj upravi nis, relativno mirno', sentences[0])
                and re.match(r'\. u periodu od 18 sati 31\. decembra do 6 ujutru 1\. januara zabelezena su 3 narusavanj[ae]? javnog reda i mira, kao i 6 saobracajnih nezgoda\.', body[len(sentences[0]):])):
            return NIS_NEW_YEAR_TRAFFIC
    # Blic's 1 January report is independently corroborated by Nova.rs.
    # Both source fields must identify the actual Kikinda road accident.
    # Retain only the incident and public street, not severity, cause or injury.
    if (source == 'Blic'
            and re.fullmatch(r'\(foto\) tezak udes u kikindi: automobilom pokosio betonsku banderu, stub pao direktno na smrskano vozilo', head)
            and re.fullmatch(r'u districkoj ulici u kikindi dogodila se saobracajna nezgoda u kojoj je putnicki automobil sleteo sa kolovoza i udario u betonski ulicni stub\.', body)):
        return KIKINDA_DISTRICT_TRAFFIC
    # A verified local report: headline and complete lead agree on place
    # and occurrence. Render neither consequences nor incident mechanics.
    if (source == 'Blic'
            and re.fullmatch(r'\(video\) auto na krovu u kanalu pored puta: prava je sreca da niko nije povredjen, saobracajka na ulazu u cacak', head)
            and re.fullmatch(r'na ulazu u cacak jutros se dogodila saobracajna nezgoda u kojoj, na srecu, niko nije povredjen\.', body)):
        return CACAK_ENTRANCE_TRAFFIC
    # Two matching fields and explicit public-service response. The source
    # also obtained confirmation of the intervention from emergency medicine.
    # Output only the rescue; never the person's age, health, or circumstances.
    if (source == 'Blic'
            and re.fullmatch(r'muskarac upao u dunav, recna policija ga jedva izvukla! drama u novom sadu: sa brojnim povredama i u alkoholisanom stanju odmah prevezen u urgentni', head)
            and re.fullmatch(r'muskarac \((?:1[89]|[2-9][0-9])\) upao je danas u dunav u novom sadu, nakon cega su ga pripadnici recne policije izvukli iz vode\. on je sa brojnim povredama prevezen u urgentni centar univerzitetskog klinickog centra vojvodine\.', body)):
        return NOVI_SAD_RIVER_RESCUE
    # A verified broadcaster report of a domestic road accident: both fields
    # agree on the accident and Smederevo, with the precise bypass in the lead.
    # Render only the occurrence and locality, never counts, people or cause.
    if (source in {'RTS – Hronika', 'RTS'}
            and re.search(r'\bsaobracajn\w* nesrec\w* kod smedereva\b', head)
            and re.search(r'\bsaobracajn\w* nesrec\w* koja se dogodila(?: kasno sinoc)? na obilaznici oko smedereva,? u blizini kovinskog mosta\b', body)
            and not re.search(r'\b(?:nije|nisu|mozda|moguc\w*|navodno|nezvanic\w*|stari|arhivsk\w*|vezba\w*|simulacij\w*|nasil\w*|pucnj\w*|bomb\w*|eksploz\w*|malolet\w*|dete|dece|deca|beba\w*)\b', head + ' ' + body)):
        return SMEDEREVO_BYPASS_TRAFFIC
    # Require matching source headline and lead. The slug is not evidence.
    # The verified public broadcaster's report confirms the same collision
    # and place in both fields and a named health institution in the lead.
    # Do not render any personal details, casualty count, diagnosis or cause.
    if (source in {'RTS – Hronika', 'RTS'}
            and re.search(r'\b(?:sudar\w*|saobracajn\w* (?:nezgod|nesrec)\w*) kod pecinaca\b', head)
            and re.search(r'\bsaobracajn\w* nezgod\w* koja se dogodila kod pecinaca\b', body)
            and re.search(r'\b(?:urgentni prijem zdravstvenog centra|urgentni centar opste bolnice) u sremskoj mitrovici\b', body)
            and re.search(r'\bsaznaje rts\b', body)
            and not re.search(r'\b(?:nije|nisu|moguc\w*|navodno|nezvanic\w*|pogin\w*|strad\w*|smrt\w*|pucnj\w*|bomb\w*|eksploz\w*|nasil\w*|malolet\w*|dete|dece|deca)\b', head + ' ' + body)):
        return PECINCI_TRAFFIC
    # Corroborated in independent reporting (Tanjug and Kurir): only the
    # extinguished residential fire, not an address, person, injury or cause.
    if (source == 'Blic'
            and re.search(r'\bpozar\w* u mirijevu\b', head)
            and re.search(r'\bu stanu\b', head) and re.search(r'\bu stanu\b', body)
            and re.search(r'\bbeogradskom naselju mirijevo\b', body)
            and re.search(r'\bpozar je ugasen\b', body)
            and not re.search(r'\b(?:nije|nisu|mozda|moguc\w*|navodno|nezvanic\w*|vezba\w*|simulacij\w*)\b', head + ' ' + body)):
        return MIRIJEVO_EXTINGUISHED
    if re.search(r'\b(?:nije|nisu|stari|arhivsk\w*|ako|moguc\w*)\b', head):
        return ''
    # The two settlements agree in the headline and the lead; do not infer
    # the cause, severity of injury or responsibility.
    if (source == 'Blic'
            and re.search(r'\bsaobracajn\w* nesrec\w*\b', head)
            and re.search(r'\bizmedju sajkasa i budisave\b', head)
            and re.search(r'\bsaobracajna nesreca dogodila se\b', body)
            and re.search(r'\bna putu izmedju sajkasa i budisave\b', body)
            and not re.search(r'\b(?:nije|nisu|moguc\w*|mozda|nezvanic\w*)\b', body)):
        return SAJKAS_ACCIDENT
    route = r'\bbeograd\s*[-–—]\s*nis\b'
    if (source == 'Blic'
            and re.search(r'\bpozar\b', head) and re.search(route, head)
            and re.search(r'\bmihajlovca\b', head)
            and re.search(r'\bpozar je izbio danas pored (?:auto-)?puta\b', body)
            and re.search(route, body) and re.search(r'\bmihajlovca\b', body)):
        return ROAD_VERGE_FIRE
    if (source == 'N1' and head.startswith('nps subotica:')
            and all(term in head for term in ('policija utvrdila', 'nepravilnosti', 'majsanskom putu'))
            and all(term in body for term in ('policija u subotici utvrdila',
                                               'privremena saobracajna signalizacija', 'majsanskom putu',
                                               'nije bila postavljena i odrzavana'))):
        return SUBOTICA_ROAD_SIGNS
    return ''



# Safe, concrete material-fire reports, independent of a publisher's rubric.
# The headline and lead must identify the same city and affected object.
# Strip only the explicit non-injury wording for this rule; never relax the
# shared filter for judicial, violent, or otherwise sensitive reports.
MATERIAL_FIRE_OBJECTS = (
    (r'vise kamion\w*.{0,100}distributivn\w* centr\w*|distributivn\w* centr\w*[^.!?]{0,100}vise kamion\w*',
     'Izgorelo više kamiona u distributivnom centru',
     r'vise kamion\w*\s+(?:je\s+)?izgorelo[^.!?]{0,120}distributivn\w* centr\w*|izgorelo\s+(?:je\s+)?vise kamion\w*[^.!?]{0,120}distributivn\w* centr\w*'),
    (r'vise kamion\w*', 'U požaru izgorelo više kamiona',
     r'vise kamion\w*\s+(?:je\s+)?izgorelo|izgorelo\s+(?:je\s+)?vise kamion\w*'),
    (r'(?:automobil\w*|parkirano vozilo)', 'Požar na automobilu',
     r'(?:zapalio se|izgoreo je|izgoreo) (?:parkirani )?automobil|pozar (?:je izbio )?na (?:parkiranom )?automobilu'),
    (r'(?:magacin\w*|skladist\w*)', 'Požar u magacinu',
     r'pozar (?:je izbio )?u magacinu|izbio (?:je )?pozar u magacinu'),
    (r'podzemn\w* garaz\w*', 'Požar u podzemnoj garaži',
     r'pozar (?:je izbio )?u podzemnoj garazi|izbio (?:je )?pozar u podzemnoj garazi'),
    (r'fabr(?:ik|ic)\w*', 'Požar u fabrici',
     r'pozar (?:je izbio )?u fabrici|(?:u fabrici|u krugu fabrike)[^.!?]{0,160}izbio (?:je )?pozar'),
    (r'napusten\w* objek\w*', 'Požar u napuštenom objektu',
     r'pozar (?:je izbio )?u napustenom objektu|u napustenom objektu[^.!?]{0,75}doslo je do pozara'),
)
MATERIAL_FIRE_TITLES = {
    f'{place}: {detail}' for place in REPORT_PLACES
    for _, detail, _ in MATERIAL_FIRE_OBJECTS
}
MATERIAL_FIRE_NO_INJURY = re.compile(
    r'\b(?:povredjenih nije bilo|nije bilo povredjenih|nema povredjenih|bez povredjenih)\b'
)
MATERIAL_FIRE_RISK = re.compile(
    r'\b(?:nije|nisu|nece|mogao|mogla|moglo|ako|moguc\w*|nezvanicn\w*|'
    r'povred\w*|ozlijed\w*|ranjen\w*|pogin\w*|strada\w*|smrt\w*|'
    r'premin\w*|evaku\w*|eksploz\w*|istrag\w*|sumnj\w*|'
    r'zrtv\w*|djec\w*|skol\w*|beba\w*|osob\w*|porodic\w*|'
    r'stari|arhivsk\w*|godisnjic\w*)\b'
)


def material_fire_title(head, body):
    sanitized = MATERIAL_FIRE_NO_INJURY.sub('', head + ' ' + body)
    # Nišu transliterates to "nisu", also the negative verb. Only drop
    # the explicit locative phrase for this risk check.
    sanitized = re.sub(r'\bu nisu\b', '', sanitized)
    if REPORT_SKIP.search(sanitized) or MATERIAL_FIRE_RISK.search(sanitized):
        return ''
    in_head = [place for place, pattern in REPORT_PLACES.items()
               if re.search(r'\b(?:' + pattern + r')\b', head)]
    places = [place for place, pattern in REPORT_PLACES.items()
              if re.search(r'\b(?:' + pattern + r')\b', body)]
    if len(places) != 1 or places != in_head:
        return ''
    if not re.search(r'\b(?:pozar\w*|izgor\w*|zapalio)\b', head) or not re.search(r'\bpozar\w*\b', body):
        return ''
    for subject, detail, lead_signal in MATERIAL_FIRE_OBJECTS:
        if re.search(r'\b(?:' + subject + r')\b', head) and re.search(r'\b(?:' + lead_signal + r')\b', body):
            return f'{places[0]}: {detail}'
    return ''

OVERNIGHT_FOUR_TITLE = 'Beograd: Hitna pomoć izvestila o četiri saobraćajne nezgode tokom noći'
OVERNIGHT_ONE_TITLE = 'Beograd: Hitna pomoć izvestila o jednoj saobraćajnoj nezgodi tokom noći'
# Count incidents only, never people affected or private health information.
OVERNIGHT_COUNT_WORDS = {1: ('jedna', r'jedn[auo]|1'), 2: ('dve', r'dve|dva|2'), 3: ('tri', r'tri|3'), 4: ('četiri', r'cetiri|4'), 5: ('pet', r'pet|5'), 6: ('šest', r'sest|6'), 7: ('sedam', r'sedam|7'), 8: ('osam', r'osam|8'), 9: ('devet', r'devet|9')}
OVERNIGHT_TITLE_BY_COUNT = {n: f'Beograd: Hitna pomoć – {word} saobraćajne nezgode tokom noći' for n, (word, _) in OVERNIGHT_COUNT_WORDS.items() if n < 5}
OVERNIGHT_TITLE_BY_COUNT.update({n: f'Beograd: Hitna pomoć – {word} saobraćajnih nezgoda tokom noći' for n, (word, _) in OVERNIGHT_COUNT_WORDS.items() if n >= 5})
OVERNIGHT_TITLE_BY_COUNT[1] = OVERNIGHT_ONE_TITLE
OVERNIGHT_TITLE_BY_COUNT[4] = OVERNIGHT_FOUR_TITLE
OVERNIGHT_TITLES = set(OVERNIGHT_TITLE_BY_COUNT.values()) | {'Beograd: Dve saobraćajne nezgode tokom noći'}


def overnight_count_title(source, head, body):
    if source not in {'B92', 'RTS – Hronika', 'Blic', 'Telegraf'} or not re.search(r'\bu beogradu\b', body):
        return ''
    # Explicit statements of absence of injuries/deaths do not imply harm.
    sanitized = MATERIAL_FIRE_NO_INJURY.sub('', head + ' ' + body)
    sanitized = re.sub(r'\b(?:nema stradalih|bez stradalih|nema poginulih|bez poginulih|nema teze povredjenih niti poginulih)\b', '', sanitized)
    if REPORT_SKIP.search(sanitized) or re.search(r'\b(?:nije|nisu|moguc\w*|navodno|nezvanic\w*|nasilj\w*|napad\w*|pucnj\w*|bomb\w*|eksploz\w*|ubij\w*|ubist\w*|samoub\w*|pogin\w*|strad\w*|smrt\w*)\b', sanitized):
        return ''
    def counts(text):
        return {n for n, (_, number) in OVERNIGHT_COUNT_WORDS.items() if re.search(r'\b(?:' + number + r')\s+(?:odvojen\w*\s+)?(?:saobracajn\w*\s+(?:nezgod|nesrec)\w*|udes\w*|saobracajk\w*)\b', text)}
    head_counts = counts(head)
    if len(head_counts) != 1:
        return ''
    # The same sentence must link the count, city, overnight reporting interval
    # and emergency service attribution; do not combine mismatched statements.
    for sentence in re.split(r'[.!?;]', body):
        if (counts(sentence) == head_counts and re.search(r'\bu beogradu\b', sentence)
                and re.search(r'\b(?:tokom|protekle) noci\b|\bnocas\b', sentence)
                and re.search(r'\b(?:recen\w*|saopst\w*|navel\w*|izvestil\w*)[^.!?]{0,60}hitn\w* pomoc\w*\b', sentence)):
            return OVERNIGHT_TITLE_BY_COUNT[next(iter(head_counts))]
    return ''
# Fixed domestic road corridors only. The route and affirmative accident must
# agree in both source fields, never infer from the URL or mention casualty details.
HIGHWAY_ROUTES = {
    'Beograd–Niš': r'beograd\s*[-–—]\s*nis',
    'Beograd–Novi Sad': r'beograd\s*[-–—]\s*novi sad',
    'Niš–Dimitrovgrad': r'nis\s*[-–—]\s*dimitrovgrad',
    'Niš–Preševo': r'nis\s*[-–—]\s*presevo',
    'Beograd–Čačak': r'beograd\s*[-–—]\s*cacak',
}
HIGHWAY_TITLES = {f'Saobraćajna nezgoda na auto-putu {route}' for route in HIGHWAY_ROUTES}


def overnight_article_evidence(title, lead, link, date, document):
    """Check only matching B92 article JSON-LD, with explicit service attribution."""
    head, excerpt = _normalized(title), _normalized(lead)
    if not re.match(r'^hitna pomoc\s*:\s*u beogradu tokom noci\b', head):
        return ''
    if not re.search(r'\breceno je tanjugu u hitnoj pomoci\b', excerpt):
        return ''
    if not isinstance(document, dict) or document.get('@type') != 'NewsArticle':
        return ''
    canonical = document.get('mainEntityOfPage')
    if not isinstance(canonical, dict) or canonical.get('@id') != link:
        return ''
    if _normalized(document.get('headline')) != head:
        return ''
    try:
        if dt.datetime.fromisoformat(document['datePublished'].replace('Z', '+00:00')) != date:
            return ''
    except (KeyError, TypeError, ValueError):
        return ''
    body = document.get('articleBody')
    if not isinstance(body, str) or not body or len(body) > 25000:
        return ''
    body = _normalized(body)
    all_text = head + ' ' + excerpt + ' ' + body
    if REPORT_SKIP.search(all_text) or re.search(r'\b(?:navodno|nezvanic\w*|nije|nisu|moguc\w*|napad\w*|nasilj\w*|pucnj\w*|bomb\w*|eksploz\w*|pogin\w*|strad\w*|smrt\w*)\b', all_text):
        return ''
    # Count accidents, not people. Match precisely one count in both fields,
    # linked to Belgrade and overnight in the actual article's own sentence.
    def counts(text):
        return {n for n, (_, number) in OVERNIGHT_COUNT_WORDS.items()
                if re.search(r'\b(?:' + number + r')\s+(?:odvojen\w*\s+)?saobracajn\w*\s+(?:nezgod|nesrec)\w*\b', text)}
    h, b = counts(head), counts(body)
    if len(h) != 1 or h != b:
        return ''
    for sentence in re.split(r'[.!?;]', body):
        if (counts(sentence) == h and 'u beogradu' in sentence
                and 'tokom noci' in sentence and re.search(r'\bdogodil\w*\b', sentence)):
            return OVERNIGHT_TITLE_BY_COUNT[next(iter(h))]
    return ''


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def overnight_evidence_hash(title, lead):
    return hashlib.sha256((_normalized(title) + '\n' + _normalized(lead)).encode()).hexdigest()


def verified_overnight_article(source, title, lead, link, date, now):
    # Bounded to one exact trusted article; no generic crawling and no redirect.
    if (source != 'B92' or judicial_section_url(source, link) != link
            or not now - dt.timedelta(hours=24) <= date <= now
            or not re.match(r'^hitna pomoc\s*:\s*u beogradu tokom noci\b', _normalized(title))
            or not re.search(r'\breceno je tanjugu u hitnoj pomoci\b', _normalized(lead))):
        return None
    try:
        req = urllib.request.Request(link, headers={'User-Agent': 'Mozilla/5.0 TRAG24News/1.0'})
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=8) as response:
            if response.geturl() != link:
                return None
            page = response.read(1_500_001)
        if len(page) > 1_500_000:
            return None
        page = page.decode('utf-8', errors='replace')
        for raw in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S | re.I):
            try:
                document = json.loads(raw)
            except ValueError:
                continue
            label = overnight_article_evidence(title, lead, link, date, document)
            if label:
                return {'id': hashlib.sha256(link.encode()).hexdigest()[:20], 'title': label,
                        'summary': '', 'category': 'Hronika', 'region': 'Srbija', 'source': source,
                        'source_url': link, 'published_at': date.isoformat(timespec='minutes'),
                        'verification_status': 'izvor_javna_bezbednost',
                        'overnight_evidence_hash': overnight_evidence_hash(title, lead)}
    except (OSError, ValueError, TypeError):
        return None
    return None


def report_card(source, title, lead, link, date, now):
    url = report_link(source, link)
    if not url or not now - dt.timedelta(hours=48) <= date <= now or '?' in title:
        return None
    head, body = _normalized(title), _normalized(lead).split('the post ')[0]
    material = material_fire_title(head, body)
    if material and not (source == 'Telegraf' and re.fullmatch(LOCAL_REPORT_PATHS['Telegraf'], urlparse(url).path)):
        return {'id': hashlib.sha256(url.encode()).hexdigest()[:20],
                'title': material, 'summary': '', 'category': 'Hronika',
                'region': 'Srbija', 'source': source, 'source_url': url,
                'published_at': date.isoformat(timespec='minutes'),
                'verification_status': 'izvor_javna_bezbednost'}
    overnight = overnight_count_title(source, head, body)
    if overnight and (source not in {'Blic', 'Telegraf'} or now - dt.timedelta(hours=24) <= date):
        return {'id': hashlib.sha256(url.encode()).hexdigest()[:20], 'title': overnight,
                'summary': '', 'category': 'Hronika', 'region': 'Srbija', 'source': source, 'source_url': url,
                'published_at': date.isoformat(timespec='minutes'), 'verification_status': 'izvor_javna_bezbednost'}
    if (source == 'Telegraf' and re.fullmatch(LOCAL_REPORT_PATHS['Telegraf'], urlparse(url).path)):
        # Only the verified service-attributed aggregate is allowed here.
        return None
    if REPORT_SKIP.search(head + ' ' + body):
        return None
    # Direct traffic reports on a matched domestic highway; no unverified
    # accident consequence, timing, responsibility or personal details.
    if (source in {'Blic', 'B92', 'RTS – Hronika', 'Nova.rs', 'N1'}
            and not re.search(r'\b(?:nije|nisu|moguc\w*|moglo|mogla|ako|navodno|nezvanic\w*|povred\w*|pogin\w*|strad\w*|ranjen\w*|smrt\w*|nasil\w*|pucnj\w*|bomb\w*|eksploz\w*)\b', head + ' ' + body)
            and all(re.search(r'\bsaobracajn\w* (?:nesrec|nezgod)\w*\b', t) for t in (head, body))
            and re.search(r'\b(?:doslo(?: je)? do (?:tesk\w* )?saobracajn\w* (?:nesrec|nezgod)\w*|dogodil\w* se (?:tesk\w* )?saobracajn\w* (?:nesrec|nezgod)\w*)\b', body)):
        routes = [route for route, patt in HIGHWAY_ROUTES.items()
                  if all(re.search(r'\bauto[- ]?put\w*\s+' + patt + r'\b', t) for t in (head, body))]
        if len(routes) == 1:
            return {'id': hashlib.sha256(url.encode()).hexdigest()[:20],
                    'title': f'Saobraćajna nezgoda na auto-putu {routes[0]}',
                    'summary': '', 'category': 'Hronika', 'region': 'Srbija', 'source': source,
                    'source_url': url, 'published_at': date.isoformat(timespec='minutes'),
                    'verification_status': 'izvor_javna_bezbednost'}
    detail = local_report_title(source, head, body)
    if detail == NIS_NEW_YEAR_TRAFFIC and (
            (date.astimezone(ZoneInfo('Europe/Belgrade')).month, date.astimezone(ZoneInfo('Europe/Belgrade')).day) != (1, 1)
            or now - dt.timedelta(hours=24) > date):
        return None
    if detail and (detail not in {PECINCI_TRAFFIC, NOVI_SAD_RIVER_RESCUE} or now - dt.timedelta(hours=24) <= date):
        return {'id': hashlib.sha256(url.encode()).hexdigest()[:20],
                'title': detail, 'summary': '', 'category': 'Hronika',
                'region': 'Srbija', 'source': source, 'source_url': url,
                'published_at': date.isoformat(timespec='minutes'),
                'verification_status': 'izvor_javna_bezbednost'}
    if source in LOCAL_REPORT_PATHS and re.fullmatch(
            LOCAL_REPORT_PATHS[source], urlparse(url).path):
        return None
    # Overnight emergency-service summaries may mention the city only in
    # the lead and use "udes" or "saobraćajka" in the headline.
    if (re.search(r'\b(?:udesi?|udesa|saobracajk\w*|saobracajn\w* nezgod\w*)\b', head)
            and not re.search(r'\b(?:nije|nisu|navodno|nezvanicno|bez udesa)\b', head)):
        for sentence in re.split(r'[.!?;]', body):
            if re.search(r'\b(?:nije|nisu|navodno|nezvanicno|ako|moglo|mogla)\b', sentence):
                continue
            if not all(re.search(p, sentence) for p in (
                r'\b(?:u beogradu|na teritoriji beograda)\b', r'\btokom noci\b',
                r'\bhitn\w* pomoc\w*\b', r'\b(?:recen\w*|saopst\w*|navel\w*|izvestil\w*)\b',
            )):
                continue
            count = re.search(r'\b(?:cetiri|4) (?:odvojen\w* )?saobracajn\w* nezgod\w*\b', sentence)
            if count and not re.search(r'\b(?:dve|tri|pet|sest|sedam|osam|devet|[235-9]) (?:odvojen\w* )?saobracajn\w* nezgod\w*\b', head):
                return {'id': hashlib.sha256(url.encode()).hexdigest()[:20],
                        'title': OVERNIGHT_FOUR_TITLE, 'summary': '', 'category': 'Hronika',
                        'region': 'Srbija', 'source': source, 'source_url': url,
                        'published_at': date.isoformat(timespec='minutes'),
                        'verification_status': 'izvor_javna_bezbednost'}

    for place, pattern in REPORT_PLACES.items():
        location = r'\b(?:' + pattern + r')\b'
        if not re.search(location, head) or not re.search(location, body):
            continue
        if re.search(r'\b(?:ka|prema|za|put)\s+' + location, head + ' ' + body):
            continue
        for topic, label in REPORT_TOPICS:
            signal = r'\b(?:' + topic + r')\b'
            body_match = re.search(signal, body)
            if label == 'Pomoć i zaštita na terenu':
                # Require an attributed service update; don't generalize to other incidents.
                if place != 'Barič' or not re.search(r'\bpripadnici ministarstva unutrasnjih poslova\b', body):
                    continue
                body_match = True
            if label == 'Izveštaj o požaru' and source == 'Južne vesti – Hronika':
                # A warehouse fire report is eligible only if police explicitly reported no injuries.
                if re.search(r'\bgoreli magacini\b', head + ' ' + body) and not (
                        re.search(r'\bnema povredjenih\b', head)
                        and re.search(r'\biz policije (?:kazu|navode|saopstavaju) da nema povredjenih\b', body)):
                    continue
            if re.search(signal, head) and body_match:
                uid = hashlib.sha256(url.encode()).hexdigest()[:20]
                detail = report_detail(label, head, body)
                specific = CHRONICLE_TITLES.get(uid) or (f'{place}: {detail}' if detail else '')
                if detail == 'Goreli magacini, policija kaže da nema povređenih' and (source != 'Južne vesti – Hronika' or place != 'Niš'):
                    continue
                if detail == 'U lančanom sudaru učestvovalo i vatrogasno vozilo' and source != 'RTS – Hronika':
                    continue
                if not specific:
                    continue
                return {'id': uid, 'title': specific, 'summary': '', 'category': 'Hronika',
                        'region': 'Srbija', 'source': source, 'source_url': url,
                        'published_at': date.isoformat(timespec='minutes'),
                        'verification_status': 'izvor_javna_bezbednost'}



# Public-interest procedural notices: verified, neutral headlines, no names
# of private individuals, raw allegations, victim details or AI calls.
# Dedicated source URL, two matching factual fields and explicit attribution.
PUBLIC_CASE_SOURCES = {'RTS – Hronika', 'RTS', 'Južne vesti – Hronika', 'N1',
                       'Blic', 'B92', 'Nova.rs', 'Nedeljnik', 'Euronews Srbija', 'Insajder',
                       '013info – Hronika', '013info Pančevo', 'Danas', 'Vreme'}
PUBLIC_CASE_CITIES = {
    **REPORT_PLACES, 'Dimitrovgrad': r'dimitrovgrad(?:a|u)?',
    'Pirot': r'pirot(?:a|u)?', 'Bor': r'bor(?:a|u)?',
    'Zaječar': r'zajecar(?:a|u)?', 'Kikinda': r'kikind[ai]',
    'Sombor': r'sombor(?:a|u)?', 'Loznica': r'loznic[ai]',
    'Prokuplje': r'prokuplj[eu]', 'Prijepolje': r'prijepolj[eu]',
    'Jagodina': r'jagodin[ai]', 'Ćuprija': r'cuprij[ai]',
    'Paraćin': r'paracin(?:a|u)?', 'Kruševac': r'krusev(?:ac|ca|cu)',
    'Vrnjačka Banja': r'vrnjack[aeiu] banj[aeiu]',
}
EXCISE_ACTION_TITLE = 'MUP: Akcija protiv nelegalnog prometa duvana i cigareta'
EXCISE_ARREST_TITLE = 'Tužilaštvo u Novom Sadu: Hapšenje zbog sumnje na krijumčarenje cigareta'
EXCISE_TITLES = {EXCISE_ACTION_TITLE, EXCISE_ARREST_TITLE}
TRAFFIC_CONTROL_TITLE = 'Saobraćajna policija: Objavljeni rezultati pojačane kontrole vozača'
CUSTOMS_GRADINA_TITLE = 'Gradina: Uprava carina saopštila da su zaplenjeni duvan i cigarete'
ZAJECAR_PEDESTRIAN_ARREST = 'Zaječar: Policija saopštila da je uhapšen vozač nakon nezgode na pešačkom prelazu'
ZLATIBOR_FIRE_PROCEDURE = 'Zlatibor: Policija saopštila da je bilo hapšenja povodom požara u lokalu'
NIS_FORTRESS_PROCEDURE = 'Niš: Tužilaštvo formiralo predmet i vodi istragu povodom požara na tvrđavi'
NIS_REVIEW_TITLE = 'Niš: Komisija Vrhovnog javnog tužilaštva najavila uvid u predmete'
# Verified identical case in two reports from 28 December. Do not
# group unrelated tobacco cases merely because the headline matches.
EXCISE_CASE_20261228 = {
    'https://n1info.rs/vesti/uhapsen-osumnjiceni-za-krijumcarenje-preko-2100-paklica-cigareta-u-ventilacionom-otvoru-autobusa/',
    'https://www.blic.rs/vesti/hronika/razbijen-bunker-u-autobusu-na-izlasku-iz-srbije-a-unutra-sok/ecfg676',
}
BARIC_RECOVERY_TITLE = 'Barič: Prihvatni centar zatvoren, sanacija se nastavlja i tokom praznika'
BORCA_PROCEDURE_TITLE = 'Borča: Policija saopštila da je uhapšeno sedam osumnjičenih'
BELGRADE_ARREST_TITLE = 'Beograd: MUP saopštio da su uhapšena dvojica osumnjičenih u postupku zbog pokušaja ubistva'
SMEDEREVO_CUSTODY_RELEASE = 'Smederevo: Viši sud potvrdio ukidanje pritvora bivšoj gradonačelnici i još dvema osobama'
BELGRADE_BUS_PROCEDURE = 'Beograd: Policija potvrdila hapšenje zbog sumnje na neovlašćeno korišćenje autobusa'
PUBLIC_CASE_STATIC = {
    BELGRADE_BUS_PROCEDURE,
    SMEDEREVO_CUSTODY_RELEASE,
    BARIC_RECOVERY_TITLE, BORCA_PROCEDURE_TITLE, BELGRADE_ARREST_TITLE,
    *EXCISE_TITLES, TRAFFIC_CONTROL_TITLE, CUSTOMS_GRADINA_TITLE, NIS_REVIEW_TITLE, NIS_FORTRESS_PROCEDURE, ZAJECAR_PEDESTRIAN_ARREST, ZLATIBOR_FIRE_PROCEDURE,
    'Vršac: Policija najavila krivičnu prijavu u vezi sa slučajem držanja pasa',
    'Novi Pazar: Tužilaštvo formiralo predmet povodom kašnjenja otvaranja biračkih mesta',
    'Beograd: Najavljeno izricanje presude u postupku zbog sumnje na pranje novca',
    'Novi Sad: Vrhovni sud odbio zahteve odbrane u predmetu pada nadstrešnice',
    'Beograd: Sud odbio predlog za pritvor gradonačelnika',
    'Zadržavanje zbog sumnje na gradnju bez dozvole na lokaciji hotela Jugoslavija',
    'RERI: Pravnosnažna presuda kompaniji Ziđin zbog zagađenja životne sredine',
    'Beograd: Specijalni sud izrekao presudu u predmetu pranja novca',
    'Beograd: Viši sud produžio pritvor u predmetu iz nadležnosti odeljenja za suzbijanje korupcije',
    'Beograd: Sud produžio pritvor vlasniku Informera',
    'Beograd: Tužilaštvo uložilo žalbu na odluku o pritvoru gradonačelnika',
    'Beograd: Tužilaštvo uložilo žalbu na odluku o pritvoru u predmetu gradnje kod hotela Jugoslavija',
    'Beograd: Više javno tužilaštvo objavilo da je podneta prijava protiv vrhovnog javnog tužioca',
    'Beograd: Tužilaštvo saslušalo odgovorna lica zbog sumnje na gradnju bez dozvole',
}
# Explicitly financial procedural notices involving local institutions.
# A venue mention alone is insufficient; the title and lead must agree,
# with a formal custody action and a named authority in the lead.
PUBLIC_FINANCE_INSTITUTIONS = {
    'sportskog centra': (r'\b(?:sportsk\w* centr\w*|sc)\b', r'\bsportsk\w* centr\w*\b'),
    'javnog preduzeća': (r'\bjavn\w* preduzec\w*\b', r'\bjavn\w* preduzec\w*\b'),
    'javne ustanove': (r'\bjavn\w* ustanov\w*\b', r'\bjavn\w* ustanov\w*\b'),
}
PUBLIC_FINANCE_TITLES = {
    f'{city}: Zadržavanje rukovodilaca {institution} zbog sumnje na finansijske nepravilnosti'
    for city in PUBLIC_CASE_CITIES for institution in PUBLIC_FINANCE_INSTITUTIONS
}
LOCAL_CUSTODY_TITLES = {f'{city}: Sud odredio pritvor predsedniku opštinskog veća' for city in PUBLIC_CASE_CITIES}
NEW_LOCAL_PROCEDURES = LOCAL_CUSTODY_TITLES | {
    NIS_REVIEW_TITLE, NIS_FORTRESS_PROCEDURE, ZAJECAR_PEDESTRIAN_ARREST, ZLATIBOR_FIRE_PROCEDURE,
    'Vršac: Policija najavila krivičnu prijavu u vezi sa slučajem držanja pasa',
    'Novi Pazar: Tužilaštvo formiralo predmet povodom kašnjenja otvaranja biračkih mesta',
}
PUBLIC_CASE_TITLES = PUBLIC_CASE_STATIC | PUBLIC_FINANCE_TITLES | LOCAL_CUSTODY_TITLES | {
    f'{city}: Nastavljeno suđenje bivšem gradonačelniku, svedočio aktuelni gradonačelnik'
    for city in PUBLIC_CASE_CITIES
} | {
    f'{city}: Nastavljeno suđenje bivšoj gradonačelnici, svedočio aktuelni gradonačelnik'
    for city in PUBLIC_CASE_CITIES
} | {
    f'{city}: Hapšenje lokalnih funkcionera zbog sumnje na {topic}'
    for city in PUBLIC_CASE_CITIES for topic in (
        'zloupotrebu položaja', 'korupciju', 'primanje mita', 'pranje novca', 'prevaru')
}
PUBLIC_CASE_RISK = re.compile(
    r'\b(?:malolet\w*|maloljet\w*|devojcic\w*|decak\w*|djecak\w*|deca|dece|dete|beba\w*|'
    r'uceni\w*|silov\w*|seksual\w*|zlostav\w*|samoub\w*|ubist\w*|ubij\w*|'
    r'pogin\w*|premin\w*|povred\w*|zrtv\w*|nasil\w*|pucnj\w*|bomb\w*|eksploz\w*|'
    r'navodno|nezvanic\w*|demant\w*)\b'
)

def public_case_title(source, title, lead):
    h, e = _normalized(title), _normalized(lead).split('the post ')[0]
    # Explicit source-attributed public-service update and procedural reports.
    # Exact headline/lead agreement only; no personal details or incident mechanics.
    if (source == 'RTS' and re.fullmatch(
            r'potvrdjena jos jedna zrtva tragedije u baricu; cetvrtina od 4\.200 pregledanih objekata neupotrebljiva', h)
            and re.search(r'\bu baricu\.', e)
            and re.search(r'\bzatvoren prihvatni centar na beogradskom sajmu\.', e)
            and re.search(r'\bsve interventne sluzbe nastavice da rade na sanaciji nakon eksplozije i tokom praznika\b', e)
            and not re.search(r'\b(?:navodno|nezvanic\w*|nije|nisu|moguc\w*|mozda|demant\w*)\b', h + ' ' + e)):
        return BARIC_RECOVERY_TITLE
    if (source in {'RTS', 'RTS – Hronika'}
            and re.fullmatch(r'uhapseno sedam osumnjicenih za nasilje 25\. oktobra', h)
            and re.fullmatch(r'policija je na vise lokacija u beogradu uhapsila sedam osumnjicenih da su 25\. oktobra u borci fizicki napali vise osoba i naneli im teske telesne povrede\.', e)):
        return BORCA_PROCEDURE_TITLE
    if (source == 'B92' and re.fullmatch(r'pucnjava u crnogorskoj ulici; dvojica muskaraca osumnjicena za pokusaj teskog ubistva', h)
            and re.fullmatch(r'beogradska policija uhapsila je dvojicu muskaraca zbog sumnje da su ucestvovali u pokusaju teskog ubistva dvadesetpetogodisnjaka 19\. decembra u crnogorskoj ulici, saopstilo je danas ministarstvo unutrasnjih poslova\.', e)):
        return BELGRADE_ARREST_TITLE
    # A completed police action after a road incident. An exact bounded,
    # attributed lead is required; no names, ages or medical claims are output.
    if (source == 'Blic' and '?' not in title
            and re.search(r'^uhapsen vozac iz zajecara:', h)
            and re.search(r'\bna pesackom prelazu\b', h)
            and not PUBLIC_CASE_RISK.search(h)
            and not re.search(r'\b(?:nije|nisu|nece|mozda|moguc\w*|navodno)\b', h)
            and re.fullmatch(
                r'policija u zajecaru uhapsila je [a-z]{1,3}\. [a-z]{1,3}\. '
                r'\((?:1[89]|[2-9][0-9])\) zbog sumnje da je jutros na pesackom prelazu '
                r'udario muskarca \((?:1[89]|[2-9][0-9])\), koji je tom prilikom '
                r'zadobio teske telesne povrede, saopstila je policijska uprava zajecar\.', e)):
        return ZAJECAR_PEDESTRIAN_ARREST
    # Police confirmation of an arrest, not a finding of guilt. Require
    # this exact attributed source account; omit names, injuries and mechanics.
    if (source == 'Blic'
            and re.fullmatch(r'ukrao autobus, pa napravio rusvaj na kosutnjaku u novogodisnjoj noci! policija ga pronasla vidno povredjenog', h)
            and re.fullmatch(
                r'muskarac [a-z]{1,3}\. [a-z]{1,3}\. uhapsen je zbog sumnje da je tokom novogodisnje veceri '
                r'neovlasceno uzeo autobus stranih registarskih oznaka i njime se kretao ulicama beograda, '
                r'pri cemu je pricinjena materijalna steta\. policija je potvrdila da je osumnjiceni uhapsen '
                r'nakon sto je autobusom udario u objekat, dok je vozilo pronadjeno napusteno u ulici blagoja parovica\.', e)):
        return BELGRADE_BUS_PROCEDURE
    # N1's verified police announcement, including the exact short RSS lead.
    # No names, ages, allegations of guilt, injuries or incident method.
    if (source == 'N1'
            and re.fullmatch(r'uhapseno dvoje nislija zbog izazivanja pozara u ugostiteljskom objektu na zlatiboru', h)
            and re.fullmatch(r'policija je uhapsila dve osobe iz nisa zbog sumnje da su izazvale pozar u jednom ugostiteljskom objektu na zlatiboru u kom nije bilo povredjenih ali je(?: pricinjena velika materijalna steta, saopsteno je\.)?', e)):
        return ZLATIBOR_FIRE_PROCEDURE
    # Local source's attributed announcement of an institutional audit, not
    # a claim of criminal conduct or a completed inspection. Both fields
    # must identify the same commission, location and future action.
    if (source == 'Južne vesti'
            and re.fullmatch(r'komisija vrhovnog javnog tuzilastva ce u januaru proveravati predmete viseg tuzilastva u nisu', h)
            and re.search(r'\bkomisija vrhovnog javnog tuzilastva,? ce u januaru pristupiti u vise javno tuzilastvo u nisu radi vrsenja uvida u predmete\b', e)
            and re.search(r'\bu saopstenju objavljenom na sajtu vrhovnog javnog tuzilastva\b', e)
            and not PUBLIC_CASE_RISK.search(h + ' ' + e)
            and not re.search(r'\b(?:nije|nisu|nece|mozda|moguc\w*|odloz\w*|otkaz\w*)\b', re.sub(r'\bu nisu\b', '', h + ' ' + e))):
        return NIS_REVIEW_TITLE
    # An announced police procedural step is not yet a filed complaint.
    # Only the precise animal-related offense phrase is omitted from the
    # risk scan; human harm and any other sensitive case remain blocked.
    animal_safe = re.sub(r'\bubijanje i zlostavljanje zivotinja\b', '', h + ' ' + e)
    if (source == '013info – Hronika' and '?' not in title
            and re.search(r'\bkrivicna prijava protiv vrscanina\b', h)
            and re.search(r'\bpasa\b', h)
            and re.search(r'\bpripadnici ministarstva unutrasnjih poslova u pancevu podnece krivicnu prijavu osnovnom javnom tuzilastvu u vrscu\b', e)
            and re.search(r'\bneovlasceno bavljenje odredjenom delatnoscu i ubijanje i zlostavljanje zivotinja\b', e)
            and not PUBLIC_CASE_RISK.search(animal_safe)
            and not re.search(r'\b(?:nije|nisu|nece|moguc\w*|mozda|odustal\w*)\b', animal_safe)):
        return 'Vršac: Policija najavila krivičnu prijavu u vezi sa slučajem držanja pasa'
    if (source not in PUBLIC_CASE_SOURCES or not e
            or PUBLIC_CASE_RISK.search(h + ' ' + e)
            or re.search(r'\b(?:bez sumnje|ne postoji sumnja|nije osumnjic\w*|nije uhap\w*)\b', h + ' ' + e)
            or re.search(r'\b(?:ko je|biografija|imovinska karta|video igre|film)\b', h)):
        return ''
    # Source that directly obtained the prosecutor's confirmation; do not
    # infer responsibility, reproduce identities, political setting or allegations.
    if (source == 'Južne vesti – Hronika' and '?' not in title
            and re.fullmatch(r'ojt konacno potvrdio: sef u policiji i dva policajca pod istragom u slucaju pozara na bedemu niske tvrdjave', h)
            and e.startswith('osnovno javno tuzilastvo u nisu formiralo je predmet i vodi istragu nakon podnosenja krivicne prijave ')
            and re.search(r'\bpovodom paljenja bedema niske tvrdjave\b', e)
            and not re.search(r'\b(?:nije|nisu|nece|mozda|moguc\w*|obustav\w*|navodno|nezvanic\w*)\b', h + ' ' + e.replace('tuzilastvo u nisu ', 'tuzilastvo '))):
        return NIS_FORTRESS_PROCEDURE
    # A procedural announcement can be reported without asserting a verdict.
    # The only permitted rhetorical question is a publisher's prefix before
    # a declarative same-day headline, corroborated by an explicit court lead.
    scheduled_h = h.split('?')[-1].strip()
    if (source == 'Blic'
            and (title.count('?') <= 1)
            and re.search(r'\bdanas pada odluka o sudbini\b', scheduled_h)
            and 'novac' in h
            and re.search(r'^pred specijalnim sudom u beogradu danas je planirano izricanje presude\b', e)
            and re.search(r'\bu postupku koji se vodi zbog sumnje na pranje novca\b', e)
            and not re.search(r'\b(?:otkaz\w*|odloz\w*|nije|moguc\w*|mozda)\b', e)):
        return 'Beograd: Najavljeno izricanje presude u postupku zbog sumnje na pranje novca'
    if '?' in title:
        return ''
    # Court-confirmed termination of custody, not acquittal or a claim
    # about other restrictions. Match the same office, person and city
    # in the source fields, but publish only the procedural public role.
    if source in {'RTS – Hronika', 'RTS'}:
        release = re.fullmatch(
            r'ukinut pritvor bivsoj gradonacelnici smedereva ([a-z]+ [a-z]+) i jos dvoje osumnjicenih', h)
        if (release and re.fullmatch(
                r'bivsoj gradonacelnici smedereva ' + re.escape(release.group(1)) +
                r', bivsoj nacelnici gradske uprave [a-z]+ [a-z]+ i bivsem v\. d\. direktoru jkp '
                r'["„“]zelenilo i groblja["“”] [a-z]+ [a-z]+ ukinut je pritvor, '
                r'potvrdjeno je za rts u visem sudu u smederevu\.', e)):
            return SMEDEREVO_CUSTODY_RELEASE
    # Court custody of a municipal public official: office and municipality
    # must match in both fields; no private name, allegation, duration or guilt.
    if (source in {'RTS – Hronika', 'RTS'}
            and re.search(r'\bodredjen pritvor predsedniku opstinskog veca opstine\b', h)
            and re.search(r'\bvisi sud u [a-z]+ odredio je(?: do \d+ dana)? pritvor predsedniku opstinskog veca opstine\b', e)
            and not re.search(r'\b(?:nije|moguc\w*|mozda|predlozen\w*|trazi\w*)\b', h + ' ' + e)):
        offices = [city for city, pattern in PUBLIC_CASE_CITIES.items()
                   if all(re.search(r'\bpredsedniku opstinskog veca opstine (?:' + pattern + r')\b', t) for t in (h, e))]
        if len(offices) == 1:
            return f'{offices[0]}: Sud odredio pritvor predsedniku opštinskog veća'
    # A prosecutor's formation of a case, not proof of election wrongdoing.
    if (source in {'RTS – Hronika', 'RTS'}
            and re.search(r'\btuzilastvo u novom pazaru formiralo predmet zbog kasnog otvaranja birackih mesta\b', h)
            and re.search(r'\bosnovno javno tuzilastvo u novom pazaru formiralo je predmet povodom neblagovremenog otvaranja\b', e)
            and re.search(r'\bbirack\w* mesta\b', e)
            and not re.search(r'\b(?:nije|nisu|moguc\w*|mozda|navodno)\b', h + ' ' + e)):
        return 'Novi Pazar: Tužilaštvo formiralo predmet povodom kašnjenja otvaranja biračkih mesta'
    # Nationwide official action, even when the RSS description is truncated:
    # both fields agree on the subject, do not infer a count or individual guilt.
    safe_action = not re.search(r'\b(?:nije|nisu|nece|mozda|moguc\w*|mogao|mogla|planira\w*|najav\w*|otkaz\w*)\b', h + ' ' + e)
    # Local customs seizure: publish only the authority's completed action,
    # not identities, quantities, transport or concealment details.
    if (safe_action and source == 'Južne vesti – Hronika'
            and re.search(r'\bzaplena na gradini\b', h)
            and re.search(r'\bcigaret\w*\b', h) and re.search(r'\bduvan\w*\b', h)
            and re.search(r'\bgranicnom prelazu [“"„]?gradina\b', e)
            and re.search(r'\bcarinici su\b[^.!?]{0,180}\bnasli\b[^.!?]{0,180}\bcigaret\w*\b[^.!?]{0,100}\bduvan\w*\b[^.!?]{0,100}\bkazu iz uprave carina\b', e)
            and re.search(r'\bpredata na dalju nadleznost mup-u\b[^.!?]{0,100}\bcigaret\w* i duvan\b', e)):
        return CUSTOMS_GRADINA_TITLE
    if (safe_action and source == 'Blic'
            and re.search(r'\bpolicija otkrila vise od [0-9]+(?:\.[0-9]{3})* prekrsaja\b', h)
            and re.search(r'\bpojacane kontrole\b', h)
            and re.search(r'^saobracajna policija kontrolisala je (?:oko )?[0-9]+(?:\.[0-9]{3})* vozaca i otkrila [0-9]+(?:\.[0-9]{3})* prekrsaja\b', e)
            and re.search(r'\b(?:akcije|akcija) pojacane kontrole saobracaja\b', e)
            and re.search(r'\bizjavio je danas potpukovnik uprave saobracajne policije\b', e)):
        minimum = re.search(r'\bpolicija otkrila vise od ([0-9]+(?:\.[0-9]{3})*) prekrsaja\b', h)
        actual = re.search(r'\bi otkrila ([0-9]+(?:\.[0-9]{3})*) prekrsaja\b', e)
        if int(minimum[1].replace('.', '')) < int(actual[1].replace('.', '')):
            return TRAFFIC_CONTROL_TITLE
    if (safe_action and source in {'N1', 'Blic', 'B92', 'RTS – Hronika', 'RTS', 'Nova.rs', 'Euronews Srbija'}
            and re.search(r'\b(?:mup|policij\w*)\b', h)
            and re.search(r'\bduvan\w*\b', h) and re.search(r'\bcigaret\w*\b', h)
            and re.search(r'\b(?:pronadj\w*|zaplen\w*|akcij\w*)\b', h)
            and re.search(r'\b(?:suzbijanj\w*|suzbij\w*)\s+nelegaln\w* prometa akcizn\w* proizvod\w*\b', e)
            and re.search(r'\b(?:policij\w* uprav\w*|ministarstv\w* unutrasnj\w* poslov\w*)\b', e)
            and re.search(r'\b(?:pronadj\w*|zaplen\w*|sproveden\w*|koordiniral\w*)\b', e)):
        return EXCISE_ACTION_TITLE
    # An explicit prosecutor announcement, not the location of an arrest.
    # Confirm tobacco and suspicion from both headline and lead.
    if (safe_action and source in {'Blic', 'N1', 'B92', 'RTS – Hronika', 'RTS', 'Nova.rs', 'Euronews Srbija'}
            and re.search(r'\buhaps\w*\b', h)
            and re.search(r'\b(?:cigar\w*|duvan\w*)\b', h)
            and re.search(r'\b(?:krijumcarenj\w*|svercov\w*)\b', h)
            and re.search(r'\bviseg? javn\w* tuzilastv\w* u novom sadu\b', e)
            and re.search(r'\b(?:po nalogu|saopstil\w*)\b', e)
            and re.search(r'\buhaps\w*\b', e)
            and re.search(r'\b(?:zbog (?:osnova )?sumnje|osumnjic\w*)\b', e)
            and (re.search(r'\b(?:cigaret\w*|duvan\w*)\b', e)
                 or (source == 'N1' and re.search(r'\bkrivicno delo krijumcarenje\b', e)))):
        return EXCISE_ARREST_TITLE
    # Formal procedural steps, not the truth of the underlying allegation.
    # Require the publishing authority and action in the lead; never name
    # private individuals, assert guilt, or infer a requested detention.
    if source == 'Blic':
        if (re.search(r'\bkrivicn\w* prijav\w*\b', h)
                and re.search(r'\bpodneo\b', h) and re.search(r'\boglasilo se vise javno tuzilastvo\b', h)
                and re.search(r'\bglavni javni tuzilac viseg javnog tuzilastva u beogradu\b', e)
                and re.search(r'\bpodneo je javnom tuzilastvu za organizovani kriminal (?:novu )?krivicnu prijavu protiv vrhovnog javnog tuzioca\b', e)
                and not re.search(r'\b(?:nije|moguc\w*|mozda|planira\w*)\b', h + ' ' + e)):
            return 'Beograd: Više javno tužilaštvo objavilo da je podneta prijava protiv vrhovnog javnog tužioca'
        if (re.search(r'\bsaslusani pred tuziocem\b', h)
                and re.search(r'\btrece osnovno javno tuzilastvo u beogradu obavestava javnost\b', e)
                and re.search(r'\bjavni tuzilac saslusao osumnjicene\b', e)
                and re.search(r'\bodgovorna lica privrednog drustva\b', e)
                and re.search(r'\bzbog postojanja osnova sumnje\b', e)
                and re.search(r'\bgradjenje bez gradjevinske dozvole\b', e)
                and not re.search(r'\b(?:nije|moguc\w*|mozda|planira\w*)\b', h + ' ' + e)):
            return 'Beograd: Tužilaštvo saslušalo odgovorna lica zbog sumnje na gradnju bez dozvole'
    # Court notices from dedicated feeds: retain an identifiable procedural fact,
    # use no private names and no allegation inferred from the headline alone.
    if source == 'B92':
        # A filed appeal is not an order of detention or a finding of guilt.
        # Exact named case in headline and prosecutor/court action in lead.
        if (re.fullmatch(r'ulozena zalba na odbijanje odredjivanja pritvora za osumnjicene u slucaju gradnje na mestu hotela ["„“]?jugoslavija["„“]?', h)
                and re.search(r'^javni tuzilac (?:3\. ojt|treceg osnovnog javnog tuzilastva) u beogradu izjavio je zalbe protiv resenja sudije za prethodni postupak kojima su odbijeni predlozi za odredjivanje pritvora prema osumnjicenima\b', e)
                and re.search(r'\bzbog sumnje da su izvrsili krivicno delo gradjenje bez gradjevinske dozvole\b', e)
                and not re.search(r'\b(?:nije|nisu|nece|mozda|moguc\w*|planira\w*|najav\w*|povuc\w*)\b', h + ' ' + e)):
            return 'Beograd: Tužilaštvo uložilo žalbu na odluku o pritvoru u predmetu gradnje kod hotela Jugoslavija'
        if (re.search(r'\bdoneta\s+(?:prva\s+)?presuda\b', h)
                and re.search(r'\bvece specijalnog suda u beogradu\s+osudilo\b', e)
                and re.search(r'\bzbog pranja novca\b', e)
                and not re.search(r'\b(?:nije|moguc\w*|mozda|planiran\w*)\b', h + ' ' + e)):
            return 'Beograd: Specijalni sud izrekao presudu u predmetu pranja novca'
        if (re.search(r'\bproduzen pritvor\b', h)
                and re.search(r'\bvisi sud u beogradu,? posebno odeljenje za suzbijanje korupcije,?\s+(?:je\s+)?produzil\w* pritvor\b', e)
                and re.search(r'\bsaopsteno je\b', e)
                and not re.search(r'\b(?:nije|moguc\w*|mozda)\b', h + ' ' + e)):
            return 'Beograd: Viši sud produžio pritvor u predmetu iz nadležnosti odeljenja za suzbijanje korupcije'
    if (source == 'Nova.rs'
            and re.search(r'\bproduzen pritvor\b', h) and re.search(r'\bdraganu j\.? vucicevicu\b', h)
            and re.search(r'\bdrugi osnovni sud u beogradu doneo je odluku\b', e)
            and re.search(r'\bvlasniku informera draganu j\.? vucicevicu produzi pritvor\b', e)
            and not re.search(r'\b(?:nije|moguc\w*|mozda)\b', h + ' ' + e)):
        return 'Beograd: Sud produžio pritvor vlasniku Informera'
    if (source == 'Blic'
            and re.search(r'\btuzilastvo ulozilo zalbu na odluku suda\b', h) and re.search(r'\bpritvor\b', h)
            and re.search(r'\btrece osnovno javno tuzilastvo u beogradu je izjavilo zalbu\b', e)
            and re.search(r'\bodbijen predlog za odredjivanje pritvora gradonacelniku beograda\b', e)
            and not re.search(r'\b(?:moguc\w*|mozda)\b', h + ' ' + e)):
        return 'Beograd: Tužilaštvo uložilo žalbu na odluku o pritvoru gradonačelnika'
    # Public-office trials: report the procedural stage, not guilt or allegations.
    if source in {'RTS – Hronika', 'RTS', 'Južne vesti – Hronika', 'N1'}:
        if (re.search(r'\bnastavljen\w* sudjenj\w*\b', h)
                and re.search(r'\bsvedoc\w*\b', h)
                and re.search(r'\b(?:aktueln\w*|sadasnj\w*) gradonacelnik\w*\b', h)
                and re.search(r'\bnastavljen\w* (?:je )?(?:danas )?sudjenj\w*\b', e)
                and re.search(r'\b(?:bivs\w*|nekadasnj\w*) gradonacelni[ck]\w*\b', e)
                and re.search(r'\bvis\w* sud\w*\b', e)
                and re.search(r'\b(?:aktueln\w*|sadasnj\w*) gradonacelnik\w*\b', e)
                and not re.search(r'\b(?:otkaz\w*|odloz\w*|nije|moguc\w*|mozda)\b', h)):
            cities = [city for city, pattern in PUBLIC_CASE_CITIES.items()
                      if re.search(r'\b(?:' + pattern + r')\b', h)
                      and re.search(r'\b(?:' + pattern + r')\b', e)]
            if len(cities) == 1:
                female = re.search(r'\b(?:bivs\w*|nekadasnj\w*) gradonacelnic\w*\b', e)
                role = 'bivšoj gradonačelnici' if female else 'bivšem gradonačelniku'
                return f'{cities[0]}: Nastavljeno suđenje {role}, svedočio aktuelni gradonačelnik'
        if (source in {'RTS – Hronika', 'RTS'}
                and re.search(r'\bvrhovni sud odbio zahteve branilaca\b', h)
                and re.search(r'\bnadstresnica\b', h)
                and re.search(r'\bvrhovni sud je odbio kao neosnovane zahteve za zastitu zakonitosti branilaca\b', e)
                and re.search(r'\bapelacionog suda u novom sadu\b', e)
                and re.search(r'\bpada nadstresnice zeleznicke stanice\b', e)
                and not re.search(r'\b(?:nije|moguc\w*|mozda)\b', h)):
            return 'Novi Sad: Vrhovni sud odbio zahteve odbrane u predmetu pada nadstrešnice'
    # A prosecutor-ordered detention or an explicitly reported police
    # detention of management, not a finding of guilt. The exact allegation
    # can differ across reports of one case, so use a neutral shared label.
    if (source in {'RTS – Hronika', 'RTS', 'B92', 'Nova.rs', 'Blic', 'N1', 'Danas',
                   'Južne vesti – Hronika', '013info – Hronika'}
            and re.search(r'\b(?:uhaps\w*|hapsenj\w*|zadrzavanj\w*|zadrzan\w*)\b', h)
            and re.search(r'\b(?:direktor\w*|rukovodil\w*)\b', e)
            and re.search(r'\b(?:zadrzan\w*|zadrzavanj\w*)\b', e)
            and re.search(r'\b(?:po nalogu (?:vjt|ojt|(?:vis\w*|osnovn\w*) (?:javn\w* )?tuzilastv\w*)|policijsk\w* zadrzavanj\w*)\b', e)
            and re.search(r'\b(?:sumnj\w*|osumnjic\w*)\b', e)
            and re.search(r'\b(?:pranj[aeu] novca|fiktivn\w* ugovor\w*|zloupotreb\w* (?:sluzbenog )?polozaja|primanj\w* mita|korupcij\w*|pronever\w*)\b', e)
            and not re.search(r'\b(?:nije|(?<!u )nisu\s+(?:uhaps\w*|zadrz\w*|odred\w*|potvrd\w*)|nece|moguc\w*|mogao|mogla|mozda|planira\w*|trazi se|predlozen\w*|pusten\w*)\b', h + ' ' + e)):
        places = [city for city, pattern in PUBLIC_CASE_CITIES.items()
                  if re.search(r'\b(?:' + pattern + r')\b', h)
                  and re.search(r'\b(?:' + pattern + r')\b', e)]
        institutions = [label for label, (headline_rule, lead_rule) in PUBLIC_FINANCE_INSTITUTIONS.items()
                        if re.search(headline_rule, h) and re.search(lead_rule, e)]
        if len(places) == len(institutions) == 1:
            return f'{places[0]}: Zadržavanje rukovodilaca {institutions[0]} zbog sumnje na finansijske nepravilnosti'
    # Procurement/budget cases concerning elected local officials. A mention
    # of a preschool as an institution is not a report about its children;
    # reports about actual minors still cannot enter this path.
    role = r'\b(?:predsednik\w*\s+opstin\w*|gradonacelnik\w*|opstinsk\w*\s+vec\w*)\b'
    arrest = r'\b(?:uhaps\w*|hapsenj\w*)\b'
    suspect = r'\b(?:sumnj\w*|osumnjic\w*)\b'
    if (re.search(role, h) and re.search(role, e)
            and re.search(arrest, h) and re.search(arrest, e)
            and re.search(suspect, e)
            and re.search(r'\b(?:tuzilastv\w*|mup|policij\w*)\b', e)
            and not re.search(r'\b(?:nije|nece|moguc\w*|mogao|mogla)\b', h)):
        places = [city for city, pattern in PUBLIC_CASE_CITIES.items()
                  if re.search(r'\b(?:' + pattern + r')\b', h)
                  and re.search(r'\b(?:' + pattern + r')\b', e)]
        topics = [(r'zloupotreb\w+ (?:sluzbenog )?polozaja', 'zloupotrebu položaja'),
                  (r'primanj\w+ mita', 'primanje mita'),
                  (r'pranj[aeu] novca', 'pranje novca'),
                  (r'korupcij\w+', 'korupciju'), (r'prevar[aeui]', 'prevaru')]
        if len(places) == 1:
            for pattern, topic in topics:
                # Subject must be stated as a suspicion in the lead, not
                # merely a name of the anti-corruption prosecutor's office.
                if re.search(r'\b(?:sumnj\w*\s+(?:da su\s+|na\s+|zbog\s+)?|osumnjic\w*\s+(?:za\s+|da su\s+)?)' + pattern + r'\b', e):
                    return f'{places[0]}: Hapšenje lokalnih funkcionera zbog sumnje na {topic}'
    # Specific publicly reported procedural decisions, both fields agree.
    if source in {'RTS – Hronika', 'RTS'}:
        if (re.search(r'\bsud\s+odbio\b', h) and re.search(r'\bpritvor\b', h)
                and re.search(r'\bbranic\w* se sa slobode\b', h)
                and re.search(r'\bsud u beogradu odbio je predlog tuzilastva\b', e)
                and re.search(r'\bgradonacelniku beograda\b', e)
                and re.search(r'\bbranit\w* (?:se )?sa slobode\b', e)):
            return 'Beograd: Sud odbio predlog za pritvor gradonačelnika'
        if (re.search(r'\buhaps\w*\b', h) and re.search(r'\bbez dozvole\b', h)
                and re.search(r'\bhotela\s+[^a-z0-9]{0,3}jugoslavija\b', h)
                and re.search(r'\bodredjeno je zadrzavanje\b', e)
                and re.search(r'\bzbog sumnje\b', e)
                and re.search(r'\bhotela\s+[^a-z0-9]{0,3}jugoslavija\b', e)
                and re.search(r'\bnisu imali odgovarajuce gradjevinske dozvole\b', e)):
            return 'Zadržavanje zbog sumnje na gradnju bez dozvole na lokaciji hotela Jugoslavija'
        if (re.search(r'\breri\b', h) and re.search(r'\bzidjin\b', h)
                and re.search(r'\bpravosnazn\w* presud\w*\b', h)
                and re.search(r'\bzagadjenj\w* zivotne sredine\b', h)
                and re.search(r'\bregulatorni institut za obnovljivu energiju i zivotnu sredinu\b', e)
                and re.search(r'\bzidjin\b', e)
                and re.search(r'\bpravosnazno proglasen krivim za zagadjenje zivotne sredine\b', e)):
            return 'RERI: Pravnosnažna presuda kompaniji Ziđin zbog zagađenja životne sredine'
    return ''

def public_case_card(source, title, lead, link, date, now):
    url = judicial_url(source, link)
    if not url or not now - dt.timedelta(hours=48) <= date <= now:
        return None
    label = public_case_title(source, title, lead)
    if label == BELGRADE_BUS_PROCEDURE and (
            (date.astimezone(ZoneInfo('Europe/Belgrade')).month, date.astimezone(ZoneInfo('Europe/Belgrade')).day) != (1, 1)
            or date < now - dt.timedelta(hours=24)):
        return None
    if not label or (label in NEW_LOCAL_PROCEDURES and date < now - dt.timedelta(hours=24)):
        return None
    return {'id': hashlib.sha256(url.encode()).hexdigest()[:20], 'title': label,
            'summary': '', 'category': 'Hronika', 'region': 'Srbija', 'source': source,
            'source_url': url, 'published_at': date.isoformat(timespec='minutes'),
            'verification_status': 'izvor_javni_postupak'}

def keep_public_case(item, now):
    try:
        url = item['source_url']
        return (item.get('verification_status') == 'izvor_javni_postupak'
                and ((item['source'] in PUBLIC_CASE_SOURCES and item['title'] != NIS_REVIEW_TITLE)
                     or (item['source'] == 'Južne vesti' and item['title'] == NIS_REVIEW_TITLE))
                and (item['title'] != SMEDEREVO_CUSTODY_RELEASE or item['source'] in {'RTS – Hronika', 'RTS'})
                and (item['title'] != BELGRADE_BUS_PROCEDURE or item['source'] == 'Blic')
                and judicial_url(item['source'], url) == url
                and item['id'] == hashlib.sha256(url.encode()).hexdigest()[:20]
                and item['title'] in PUBLIC_CASE_TITLES and item['category'] == 'Hronika'
                and item['region'] == 'Srbija' and not item.get('summary')
                and now - dt.timedelta(hours=48) <= dt.datetime.fromisoformat(item['published_at']) <= now)
    except (TypeError, KeyError, ValueError):
        return False


def keep_report(item, now):
    if keep_public_case(item, now):
        return True
    if not isinstance(item, dict) or item.get('verification_status') != 'izvor_javna_bezbednost':
        return False
    try:
        url = report_link(item['source'], item['source_url'])
        published = dt.datetime.fromisoformat(item['published_at'])
        if (item['source'] == 'Telegraf' and url and re.fullmatch(LOCAL_REPORT_PATHS['Telegraf'], urlparse(url).path)
                and item['title'] not in OVERNIGHT_TITLES):
            return False
        return (url and url == item['source_url'] and item['id'] == hashlib.sha256(url.encode()).hexdigest()[:20]
                and now - dt.timedelta(hours=48) <= published <= now
                and item['category'] == 'Hronika' and item['region'] == 'Srbija' and not item.get('summary')
                and (item['source'] in LOCAL_REPORT_TITLES.get(item['title'], ())
                     or item['title'] in MATERIAL_FIRE_TITLES | HIGHWAY_TITLES
                     or item['id'] in CHRONICLE_TITLES or item['title'] in OVERNIGHT_TITLES or item['title'] in {
                    f'{place}: {detail}' for place in REPORT_PLACES
                    for rules in REPORT_DETAILS.values() for _, detail, _ in rules}))
    except (TypeError, KeyError, ValueError):
        return False



PREMATCH_CONTEXT = re.compile(
    r'\b(?:pred|uoči|uoci|уочи|пред)\s+(?:\w+\s+){0,3}'
    r'(?:utakmic\w*|meč\w*|mec\w*|duel\w*|derbi\w*|susret\w*|gostovanj\w*|'
    r'утакмиц\w*|меч\w*|дуел\w*|дерби\w*|сусрет\w*|гостовањ\w*)\b'
)
COACH_TERM = re.compile(r'\b(?:trener\w*|selektor\w*|šef stručnog štaba|тренер\w*|селектор\w*|шеф стручног штаба)\b')
COACH_STATEMENT = re.compile(
    r'\b(?:izjav\w*|rekao|rekla|poruč\w*|govorio|govorila|oglasio|oglasila|konferencij\w*|'
    r'изјав\w*|рекао|рекла|поруч\w*|говорио|говорила|огласио|огласила|конференциј\w*)\b'
)
NOT_PREMATCH = re.compile(
    r'\b(?:uživo|uzivo|уживо|transfer\w*|трансфер\w*|'
    r'(?:posle|nakon|после|након)\s+(?:meč\w*|mec\w*|utakmic\w*|derbi\w*|меч\w*|утакмиц\w*|дерби\w*))\b'
)


def sports_insider(title, lead):
    headline = title.casefold()
    if NOT_PREMATCH.search(headline):
        return False
    preview = f'{headline}. {lead[:500].casefold()}'
    return bool(PREMATCH_CONTEXT.search(preview)
                and COACH_TERM.search(preview)
                and COACH_STATEMENT.search(preview))



def main():
    now = dt.datetime.now(dt.timezone.utc)
    try:
        old = json.loads(FILE.read_text(encoding='utf-8')).get('articles', [])
    except (OSError, ValueError):
        old = []
    items = {
        item['id']: item for item in old
        if isinstance(item, dict) and item.get('id') and item.get('source') in FEEDS and item.get('source') not in {PUBLIC_NOTICE_SOURCE, ROAD_SOURCE}
        and not hold_news(item, allow_service_chronicle=True)
    }
    cutoff = (now - dt.timedelta(hours=30)).isoformat(timespec='minutes')
    road_items = {
        x['id']: x for x in old if isinstance(x, dict) and x.get('id')
        and x.get('source') == ROAD_SOURCE and x.get('category') in {'Društvo', 'Hronika'}
        and x.get('region') == 'Srbija' and road_link(x.get('source_url', ''))
        and str(x.get('published_at', '')) >= cutoff
        and re.fullmatch(r'Stanje na državnim putevima: servisni izveštaj u \d{2}:\d{2}', x.get('title', ''))
    }
    road_safety = {}
    for x in old:
        if isinstance(x, dict) and keep_road_safety(x, now):
            update_road_safety(road_safety, x)
    notices = {x['id']: x for x in old if isinstance(x, dict) and x.get('id')
               and x.get('source') == PUBLIC_NOTICE_SOURCE and keep_official_notice(x, now)}
    fires = {x['id']: x for x in old if isinstance(x, dict) and keep_fire(x, now)}
    judicial = {x['id']: x for x in old if isinstance(x, dict) and keep_judicial(x, now)}
    mourning = {x['id']: x for x in old if isinstance(x, dict) and keep_mourning(x, now)}
    shelters = {x['id']: x for x in old if isinstance(x, dict) and keep_shelter(x, now)}
    reports = {x['id']: x for x in old if keep_report(x, now)}
    success, added = 0, 0
    extra_urls = {url for _, url in CHRONICLE_FEEDS}
    handled_chronicle_urls = set()
    tried_overnight_urls = set()
    for source, url in (*FEEDS.items(), *CHRONICLE_FEEDS):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 TRAG24News/1.0',
                'Accept': 'application/rss+xml,application/atom+xml,application/xml,text/xml,*/*',
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read(2_000_000)
            entries, mode = parse_entries(data)
            if not entries:
                print(f'{source}: nema čitljivih RSS/Atom stavki ({mode}); proveriti zvaničnu RSS adresu')
                continue
            success += 1
            count = 0
            for entry in entries:
                title = clean(get_text(entry, ('title', '{http://www.w3.org/2005/Atom}title')))
                link = get_text(entry, ('link',))
                if not link:
                    atomlink = entry.find('{http://www.w3.org/2005/Atom}link')
                    link = atomlink.get('href', '') if atomlink is not None else ''
                link = link.strip()
                if source == 'RTS – Hronika':
                    link = judicial_url(source, link) or ''
                rawdate = get_text(entry, ('pubDate', '{http://www.w3.org/2005/Atom}published', '{http://www.w3.org/2005/Atom}updated'))
                if not title or not link.startswith('https://') or not urlparse(link).hostname or not rawdate:
                    continue
                if url in extra_urls and not report_link(source, link):
                    continue
                if source == PUBLIC_NOTICE_SOURCE:
                    notice = official_notice(title, link, rawdate, now)
                    if notice:
                        notices[notice['id']] = notice
                        count += 1
                    continue
                if source == ROAD_SOURCE:
                    bulletin = road_bulletin(title, link, now)
                    if bulletin:
                        road_items[bulletin['id']] = bulletin
                        safety = road_safety_card(title, clean(get_text(entry, ('description',))), link, now)
                        if safety:
                            update_road_safety(road_safety, safety)
                    continue
                try:
                    date = email.utils.parsedate_to_datetime(rawdate)
                except (TypeError, ValueError):
                    try:
                        date = dt.datetime.fromisoformat(rawdate.replace('Z', '+00:00'))
                    except ValueError:
                        continue
                if date.tzinfo is None:
                    date = date.replace(tzinfo=dt.timezone.utc)
                # Mozzart Sport RSS oznacava lokalno vreme kao UTC (primer
                # 23.11.2026: izvor 15:12 -> 16:12 u prikazu Srbije).
                # Samo za taj izvor UTC-oznacenu vrednost tumacimo kao
                # lokalno vreme Srbije, uz automatski zimski/letnji pomeraj.
                if source == 'Mozzart Sport' and date.utcoffset() == dt.timedelta(0):
                    date = date.replace(tzinfo=ZoneInfo('Europe/Belgrade'))
                date = date.astimezone(dt.timezone.utc)
                # Ne prihvataj vremenske oznake daleko u buducnosti.
                if not now - dt.timedelta(days=3) <= date <= now + dt.timedelta(minutes=2):
                    continue
                if link in handled_chronicle_urls:
                    continue
                if url in extra_urls:
                    if date < now - dt.timedelta(hours=24):
                        continue
                if source in SHELTER_SOURCES:
                    shelter = shelter_card(source, title, clean(get_text(entry, ('description',))), link, date, now)
                    if shelter:
                        prior = shelters.get(shelter['id'])
                        if prior:
                            shelter['published_at'] = min(prior['published_at'], shelter['published_at'])
                        shelters[shelter['id']] = shelter
                        continue
                    shelters.pop(hashlib.sha256(link.encode()).hexdigest()[:20], None)
                if source == 'B92':
                    decision = mourning_card(source, title, clean(get_text(entry, ('description',))), link, date, now)
                    if decision:
                        mourning[decision['id']] = decision
                        continue
                    mourning.pop(hashlib.sha256(link.encode()).hexdigest()[:20], None)
                if source not in SPORT_ONLY_SOURCES:
                    lead = clean(get_text(entry, ('description', '{http://www.w3.org/2005/Atom}summary')))
                    report_id = hashlib.sha256(link.encode()).hexdigest()[:20]
                    previous_report = reports.pop(report_id, None)
                    fire = fire_notice(source, title, lead, link, date, now)
                    if fire:
                        prior = fires.get(fire['id'])
                        if prior:
                            fire['published_at'] = min(prior['published_at'], fire['published_at'])
                        fires[fire['id']] = fire
                        handled_chronicle_urls.add(link)
                        continue
                    if source in JUDICIAL_ONLY | {'Južne vesti – Hronika'}:
                        fires.pop(hashlib.sha256(link.encode()).hexdigest()[:20], None)
                    public_case = public_case_card(source, title, lead, link, date, now)
                    if public_case:
                        if previous_report:
                            public_case['published_at'] = min(previous_report['published_at'], public_case['published_at'])
                        reports[public_case['id']] = public_case
                        judicial.pop(public_case['id'], None)
                        handled_chronicle_urls.add(link)
                        continue
                    card = judicial_card(source, title, lead, link, date, now)
                    if card:
                        prior = judicial.get(card['id'])
                        if prior:
                            card['published_at'] = min(prior['published_at'], card['published_at'])
                            if prior.get('other_sources') and judicial_identity(card)[0] == 'confirmed-case':
                                card['other_sources'] = prior['other_sources']
                        judicial[card['id']] = card
                        handled_chronicle_urls.add(link)
                        continue
                    # Drop formerly retained procedural cards when the same source retracts or alters the lead.
                    judicial.pop(hashlib.sha256(link.encode()).hexdigest()[:20], None)
                    report = report_card(source, title, lead, link, date, now)
                    if (not report and source == 'B92' and previous_report
                            and previous_report.get('title') in OVERNIGHT_TITLES
                            and previous_report.get('overnight_evidence_hash') == overnight_evidence_hash(title, lead)):
                        report = previous_report
                    if (not report and source == 'B92' and not tried_overnight_urls
                            and re.match(r'^hitna pomoc\s*:\s*u beogradu tokom noci\b', _normalized(title))
                            and now - dt.timedelta(hours=24) <= date <= now):
                        tried_overnight_urls.add(link)
                        report = verified_overnight_article(source, title, lead, link, date, now)
                    if report:
                        if previous_report:
                            report['published_at'] = min(previous_report['published_at'], report['published_at'])
                        reports[report_id] = report
                        handled_chronicle_urls.add(link)
                        continue
                    if source in JUDICIAL_ONLY:
                        # Apply the same service-news checks as for general feeds.
                        if not judicial_section_url(source, link):
                            continue
                        service = {
                            'id': hashlib.sha256(link.encode()).hexdigest()[:20],
                            'title': title, 'summary': '', 'category': 'Hronika', 'region': 'Srbija',
                            'source': source, 'source_url': link,
                            'published_at': date.isoformat(timespec='minutes'),
                            'verification_status': 'preneto_iz_izvora',
                        }
                        if not hold_news(service, allow_service_chronicle=True):
                            items[service['id']] = service
                        continue
                if url in extra_urls:
                    continue
                uid = hashlib.sha256(link.encode()).hexdigest()[:20]
                sport = is_sport(title, [link], source)
                if uid in items:
                    entry_record = items[uid]
                else:
                    entry_record = {
                        'id': uid, 'title': title[:220],
                        'summary': '',
                        'category': 'Sport' if sport else category(title), 'region': region(title),
                        'source': source, 'source_url': link,
                        'published_at': date.isoformat(timespec='minutes'),
                        'verification_status': 'preneto_iz_izvora',
                    }
                    items[uid] = entry_record
                    added += 1
                    count += 1
                if sport:
                    sport_lead = clean(get_text(entry, ('description', '{http://www.w3.org/2005/Atom}summary')))
                    entry_record['sports_insider'] = sports_insider(title, sport_lead)

            print(f'{source}: učitano ({mode}), dodato {count}')
        except (OSError, ValueError, ET.ParseError) as exc:
            print(f'{source}: greška: {exc}')
    if not success and len(old) == len(items):
        print('Nijedan izvor nije učitan; nema bezbednosnih izmena feeda.')
        return
    for x in items.values():
        if isinstance(x.get('summary'), str):
            x['summary'] = x['summary'].replace('FOKUS 24', 'TRAG 24')
            if x['summary'].startswith('Prema objavi medija ') and 'Navodi nisu nezavisno potvrđeni' in x['summary']:
                x['summary'] = ''
        original_title = (x.get('source_title') or x.get('title') or '').casefold()
        source_url = x.get('source_url', '')
        corrected_category = category_correction(original_title, source_url)
        if corrected_category:
            x['category'] = corrected_category
        elif is_sport(original_title, [source_url], x.get('source', '')):
            x['category'] = 'Sport'
        elif CHILD_FATALITY.search(original_title) or x.get('category') == 'Hapšenja i istrage' or (
            x.get('source') not in SPORT_ONLY_SOURCES and BOMB_INCIDENT.search(original_title)
        ) or (
            x.get('category') in ('Ekonomija', 'Društvo', 'Vreme')
            and FIRE_INCIDENT.search(original_title)
        ):
            x['category'] = 'Hronika'
        elif x.get('category') == 'Opozicija':
            x['category'] = 'Politika'
        elif x.get('category') == 'Alta banka':
            x['category'] = 'Ekonomija'
        corrected_region = article_region(original_title, source_url)
        if corrected_region:
            x['region'] = corrected_region
        elif x.get('region') not in ('Srbija', 'Svet'):
            x['region'] = region(original_title)
    
    eligible = [x for x in items.values() if not hold_news(x, allow_service_chronicle=True)]
    print(f'Nova ili reklasifikovana zadržavanja: {len(items) - len(eligible)}.')
    eligible.extend(notices.values())
    if road_items:
        latest_road = max(road_items.values(), key=lambda x: x['published_at'])
        if latest_road['id'] not in {x['id'] for x in road_safety.values()}:
            eligible.append(dict(latest_road, category='Društvo'))
    sve_vesti = sorted(
        eligible,
        key=lambda x: x.get('published_at', ''),
        reverse=True
    )

    po_izvorima = {izvor: [] for izvor in FEEDS}

    for vest in sve_vesti:
        izvor = vest.get('source')
        if izvor in po_izvorima:
            po_izvorima[izvor].append(vest)

    # Multiple media reports about the same official notice make one card.
    # Prefer the verified public broadcaster's original, when available.
    preferred_shelter = sorted(shelters.values(), key=lambda x: (x['source'] != 'RTS', x['published_at']))[:1]
    articles = sorted([*road_safety.values(), *fires.values(), *publishable_judicial(group_judicial(judicial.values())), *mourning.values(), *preferred_shelter], key=lambda x: x['published_at'], reverse=True)[:24]
    # Prefer a checked report to an unedited card with the same URL.
    # Suppress both raw copies even when the checked reports group into one.
    checked_local_ids = {x['id'] for x in reports.values() if x['title'] in LOCAL_REPORT_TITLES or x['title'] in MATERIAL_FIRE_TITLES | HIGHWAY_TITLES or x['title'] in PUBLIC_CASE_TITLES or x['title'] in OVERNIGHT_TITLES}
    if any(x['title'] == PECINCI_TRAFFIC for x in reports.values()):
        # The Insajder article is a follow-up of the exact same hospital report.
        checked_local_ids.add('451632265a073df37f1a')
    if any(x['id'] == '9a1293b6e682225c06f8' for x in reports.values()):
        # This exact pair was checked against the publishers' article text.
        checked_local_ids.add('7fb643e25d1a79f640b8')
    if checked_local_ids:
        sve_vesti = [x for x in sve_vesti if x['id'] not in checked_local_ids]
        for izvor in po_izvorima:
            po_izvorima[izvor] = [x for x in po_izvorima[izvor] if x['id'] not in checked_local_ids]
    # The result supersedes the earlier scheduled hearing on the same date.
    verdict_days = {dt.datetime.fromisoformat(x['published_at']).astimezone(ZoneInfo('Europe/Belgrade')).date()
                    for x in reports.values() if x['title'] == 'Beograd: Specijalni sud izrekao presudu u predmetu pranja novca'}
    reports = {ident: x for ident, x in reports.items() if not (
        x['title'] == 'Beograd: Najavljeno izricanje presude u postupku zbog sumnje na pranje novca'
        and x['id'] == '6757afadf0fe64623730' and dt.datetime.fromisoformat(x['published_at']).astimezone(ZoneInfo('Europe/Belgrade')).date() in verdict_days)}
    used = {x['id'] for x in articles + sve_vesti}
    def report_key(item):
        title = item['title']
        if title in MATERIAL_FIRE_TITLES:
            if item['id'] in {'5a003b332e19f6c33fe2', '9b3ae5227524272a12b9'}:
                # Both source articles describe the same 27 Dec parking fire;
                # independent Dnevnik original verified, never group unrelated fires.
                return 'novi-sad-parking-fire-20261227'
            return title, item['id']
        if title in OVERNIGHT_TITLES:
            report_day = dt.datetime.fromisoformat(item['published_at']).astimezone(ZoneInfo('Europe/Belgrade')).date()
            return 'hitna-pomoc-overnight', report_day
        if title == EXCISE_ARREST_TITLE:
            if item.get('source_url') in EXCISE_CASE_20261228:
                return 'excise-case-20261228'
            return title, item['id']
        if title in {ROAD_VERGE_FIRE, SMEDEREVO_BYPASS_TRAFFIC} | HIGHWAY_TITLES | PUBLIC_FINANCE_TITLES | {EXCISE_ACTION_TITLE, TRAFFIC_CONTROL_TITLE}:
            report_day = dt.datetime.fromisoformat(item['published_at']).astimezone(ZoneInfo('Europe/Belgrade')).date()
            return title, report_day
        return title

    seen_reports = {report_key(x) for x in articles}
    for report in sorted(reports.values(), key=lambda x: x['published_at'], reverse=True):
        key = report_key(report)
        if report['id'] not in used and key not in seen_reports:
            articles.append(report)
            seen_reports.add(key)
            if len(articles) >= 36:
                break
    print(f'Hronika: {len(reports)} izveštaja o javnoj bezbednosti pre uklanjanja duplikata.')
    odabrani = {x['id'] for x in articles}
    print(f'Hronika: {len(articles)} izdvojenih kartica.')

    for redni_broj in range(30):
        for izvor in FEEDS:
            vesti_izvora = po_izvorima[izvor]
            if redni_broj < len(vesti_izvora):
                vest = vesti_izvora[redni_broj]
                if vest['id'] not in odabrani:
                    articles.append(vest)
                    odabrani.add(vest['id'])

    for vest in sve_vesti:
        if len(articles) >= 300:
            break
        if vest['id'] not in odabrani:
            articles.append(vest)
            odabrani.add(vest['id'])

    articles = sorted(
        articles[:300],
        key=lambda x: x.get('published_at', ''),
        reverse=True
    )

    for item in articles:
        if item.get('category') == 'Hronika' and item['id'] in CHRONICLE_TITLES:
            item['title'] = CHRONICLE_TITLES[item['id']]

    FILE.write_text(json.dumps({'updated_at': now.isoformat(), 'articles': articles}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Ukupno dodato {added}; sačuvano {len(articles)} vesti.')


if __name__ == '__main__':
    main()
