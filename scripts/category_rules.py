"""Shared category checks for news and analyses."""
import re
from urllib.parse import urlparse

SPORT_SECTIONS = {"sport", "sports", "fudbal", "kosarka", "košarka", "tenis", "football"}
SPORT_EVENT = re.compile(
    r"\b(?:lig[aeiu]\s+[šs]ampion\w*|galatasaraj\w*|galatasaray\w*|"
    r"лиг[аеыу]\s+шампион\w*)\b", re.IGNORECASE
)

def is_sport(title, urls=(), source=""):
    if source in {"B92 Sport", "Mozzart Sport", "Mondo Sport"}:
        return True
    sections = []
    for url in urls:
        if not isinstance(url, str):
            continue
        try:
            parts = {p.casefold() for p in urlparse(url).path.split("/") if p}
        except ValueError:
            continue
        sections.append(bool(parts & SPORT_SECTIONS))
    if sections and all(sections):
        return True
    return bool(SPORT_EVENT.search(str(title or "")))
