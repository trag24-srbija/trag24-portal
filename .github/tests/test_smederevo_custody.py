"""Regression for a neutral, court-attributed custody update. Synthetic names."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import update_news as news

TITLE = "Укинут притвор бившој градоначелници Смедерева Мили Милић и још двоје осумњичених"
LEAD = ('Бившој градоначелници Смедерева Мили Милић, бившој начелници Градске управе '
        'Мари Марић и бившем в. д. директору ЈКП "Зеленило и гробља" Петру Петровићу '
        'укинут је притвор, потврђено је за РТС у Вишем суду у Смедереву.')
URL = "https://www.rts.rs/vesti/hronika/6119072/pritvor-gradonacelnica-smedereva-divlja-deponija.html"
SOURCE = "RTS – Hronika"
NOW = dt.datetime(2026, 12, 31, 16, 7, tzinfo=dt.timezone.utc)
DATE = dt.datetime(2026, 12, 31, 15, 42, 8, tzinfo=dt.timezone.utc)
EXPECTED = "Smederevo: Viši sud potvrdio ukidanje pritvora bivšoj gradonačelnici i još dvema osobama"


class CustodyTest(unittest.TestCase):
    def test_verified_and_retained(self):
        card = news.public_case_card(SOURCE, TITLE, LEAD, URL, DATE, NOW)
        self.assertIsNotNone(card)
        self.assertEqual(card["title"], EXPECTED)
        self.assertEqual(card["category"], "Hronika")
        self.assertEqual(card["region"], "Srbija")
        self.assertEqual(card["source_url"], URL)
        self.assertEqual(card["summary"], "")
        self.assertEqual(card["published_at"], "2026-12-31T15:42+00:00")
        self.assertTrue(news.keep_report(card, NOW))
        self.assertFalse(news.keep_report(dict(card, source="Blic"), NOW))
        self.assertFalse(news.keep_report(dict(card, source_url=URL + "?bogus=1"), NOW))

    def test_no_unverified_or_mismatched_news(self):
        variants = [
            (TITLE.replace("Смедерева", "Београда"), LEAD),
            (TITLE.replace("градоначелници", "директорки"), LEAD),
            (TITLE, LEAD.replace("Мили Милић", "Ани Анић")),
            (TITLE, LEAD.replace("Смедереву.", "Београду.")),
            (TITLE, LEAD.replace("потврђено је за РТС", "наводно је за РТС")),
            (TITLE, LEAD.replace("потврђено је за РТС у Вишем суду у Смедереву.", "саопштио је адвокат.")),
            (TITLE, LEAD.replace("укинут је притвор", "није укинут притвор")),
            (TITLE, LEAD.replace("укинут је притвор", "предложено је укидање притвора")),
            (TITLE + "?", LEAD),
            (TITLE, LEAD + " Малолетно дете."),
            (TITLE, LEAD + " Повређени мушкарац."),
            (TITLE, ""),
        ]
        for title, lead in variants:
            with self.subTest(title=title, lead=lead):
                self.assertEqual(news.public_case_title(SOURCE, title, lead), "")

    def test_source_date_and_domain_guards(self):
        self.assertIsNone(news.public_case_card("Blic", TITLE, LEAD, URL, DATE, NOW))
        self.assertIsNone(news.public_case_card(SOURCE, TITLE, LEAD, URL, NOW + dt.timedelta(seconds=1), NOW))
        self.assertIsNone(news.public_case_card(SOURCE, TITLE, LEAD, URL, NOW - dt.timedelta(hours=49), NOW))
        self.assertIsNone(news.public_case_card(SOURCE, TITLE, LEAD, URL.replace("www.rts.rs", "example.com"), DATE, NOW))


if __name__ == "__main__":
    unittest.main(verbosity=2)
