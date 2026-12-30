"""Offline sports card/feed regression test. No network access required."""
import datetime as dt
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import update_sports_insider as insider
from sports_social_card import render_card

class SportCardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "assets/rubrike").mkdir(parents=True)
        Image.new("RGB", (1000, 600), "#32485f").save(self.root / "assets/rubrike/sport.webp")
        self.now = dt.datetime(2026, 12, 24, 10, tzinfo=dt.timezone.utc)
        self.rows = [
            {"id": "si-a89132b4fea6ea2c", "title": "Aston Vila – Lids: Ampadu suspendovan, još dvojica pod znakom pitanja",
             "league": "Premijer liga", "kickoff": "2026-12-26T12:30:00+00:00",
             "published_at": "2026-12-24T07:17:28+00:00"},
            {"id": "si-9858ea7486541e4e", "title": "Hal – Liverpul: Iraola upozorava na brze tranzicije domaćina",
             "league": "Premijer liga", "kickoff": "2026-12-26T17:30:00+00:00",
             "published_at": "2026-12-24T07:17:28+00:00"},
        ]

    def test_unique_valid_jpegs_and_identity(self):
        with patch.object(insider, "ROOT", self.root):
            xml = insider.render_feed(self.rows, self.now)
            self.assertEqual(xml, insider.render_feed(self.rows, self.now))
        items = ET.fromstring(xml).findall("./channel/item")
        self.assertEqual(len(items), 2)
        urls = set()
        for row, item in zip(self.rows, items):
            self.assertEqual(item.findtext("guid"), row["id"])
            self.assertEqual(item.findtext("title"), row["title"])
            self.assertEqual(insider.timestamp(item.findtext("pubDate")), insider.timestamp(row["published_at"]))
            enc = item.find("enclosure").attrib
            self.assertNotIn("share.jpg", enc["url"])
            self.assertEqual(enc["type"], "image/jpeg")
            urls.add(enc["url"])
            path = self.root / enc["url"].removeprefix(insider.BASE)
            self.assertEqual(path.stat().st_size, int(enc["length"]))
            with Image.open(path) as img:
                self.assertEqual(img.size, (1080,1080))
                self.assertEqual(img.format, "JPEG")
                img.verify()
        self.assertEqual(len(urls), 2)

    def test_legacy_inter_fixture_guid_is_preserved_in_feed(self):
        row = dict(self.rows[0], id="si-4caf74998a62cdcb7", fixture_id=558476,
                   title="Inter – Sasuolo: Dimarco povređen, nastup neizvestan",
                   league="Serija A")
        with patch.object(insider, "ROOT", self.root):
            items = ET.fromstring(insider.render_feed([row], self.now)).findall("./channel/item")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].findtext("guid"), row["id"])
        self.assertTrue(items[0].findtext("link").endswith("#" + row["id"]))
        path = self.root / items[0].find("enclosure").get("url").removeprefix(insider.BASE)
        with Image.open(path) as image:
            self.assertEqual(image.size, (1080, 1080))
            image.verify()
        for invalid in (dict(row, fixture_id=1), dict(row, id="si-4caf74998a62cdcb8"),
                        dict(row, id="../unsafe")):
            with self.assertRaises(ValueError):
                render_card(invalid, self.root)

    def test_missing_art_is_not_logo(self):
        (self.root / "assets/rubrike/sport.webp").unlink()
        with patch.object(insider, "ROOT", self.root):
            items = ET.fromstring(insider.render_feed(self.rows, self.now)).findall("./channel/item")
        self.assertEqual(items, [])

    def test_stale_match_not_sent(self):
        with patch.object(insider, "ROOT", self.root):
            items = ET.fromstring(insider.render_feed(self.rows, self.now + dt.timedelta(days=4))).findall("./channel/item")
        self.assertEqual(items, [])

if __name__ == "__main__":
    unittest.main()
