"""Coverage regression for official full and short pre-match reports."""
import datetime as dt
import unittest
from unittest.mock import patch

import update_sports_insider as si

NOW = dt.datetime(2026, 12, 25, 16, tzinfo=dt.timezone.utc)
FIXTURES = {
    101: {"id": 101, "league": "Premijer liga", "kickoff": "2026-12-27T16:30:00+00:00",
          "home": "Man United", "away": "Nottingham", "home_keys": ["man united", "manchester united"],
          "away_keys": ["nottingham", "nottingham forest"]},
    102: {"id": 102, "league": "Premijer liga", "kickoff": "2026-12-27T19:00:00+00:00",
          "home": "Crystal Palace", "away": "Arsenal", "home_keys": ["crystal palace"], "away_keys": ["arsenal"]},
}


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.forest = {
            "source": "Nottingham Forest FC", "title": "Forest preview | Man Utd await",
            "url": "https://www.nottinghamforest.co.uk/news/2026/december/24/forest-preview/",
            "published_at": "2026-12-24T12:00:00+00:00",
            "description": "Forest travel to Man Utd. " + "Earlier match review. " * 140
            + "Team news The game comes too soon for Chris Wood, although the forward could return after a hamstring injury.",
        }
        self.forest["description"] = si.official_rss_excerpt(
            self.forest["source"], self.forest["url"], self.forest["title"], self.forest["description"])
        self.palace = {
            "source": "Crystal Palace FC", "title": "Team news: Frank ahead of Arsenal",
            "url": "https://www.cpfc.co.uk/news/first-team/team-news-ahead-of-arsenal/",
            "published_at": "2026-12-23T16:22:29+00:00",
            "description": "Crystal Palace take on Arsenal on Sunday (27th December, 19:00 GMT).",
        }
        page = b"<p>Jean-Philippe Mateta suffered an injury last weekend and he won't feature against Arsenal.</p><p>Ben Chilwell is out for Arsenal, he has a calf injury.</p>"
        with patch.object(si, "read", return_value=page):
            self.records = si.enrich_official_short_reports(
                si.select_records([[self.forest], [self.palace]], FIXTURES), FIXTURES)

    def test_two_fixtures_three_facts(self):
        rows = si.verified_official_absences(self.records, FIXTURES, NOW)
        self.assertEqual({r["fixture_id"] for r in rows}, {101, 102})
        self.assertEqual({d["subject"] for r in rows for d in r["information"]},
                         {"Chris Wood", "Jean-Philippe Mateta", "Ben Chilwell"})
        self.assertTrue(all(not r["statements"] for r in rows))

    def test_wrong_source(self):
        records = [dict(r, url="https://example.com/x") for r in self.records]
        self.assertEqual(si.verified_official_absences(records, FIXTURES, NOW), [])
        self.assertEqual(si.record_fixture_ids(dict(self.forest, source="Other source"), FIXTURES), [])

    def test_stale(self):
        records = [dict(r, published_at="2025-12-24T15:00:00+00:00") for r in self.records]
        self.assertEqual(si.verified_official_absences(records, FIXTURES, NOW), [])

    def test_youth(self):
        records = [dict(r, title="Under-21 preview "+r["title"]) for r in self.records]
        self.assertEqual(si.verified_official_absences(records, FIXTURES, NOW), [])

    def test_speculation(self):
        row = next(r for r in self.records if r["fixture_ids"] == [101])
        row = dict(row, description=row["description"].replace("The game comes too soon for", "The game might come too soon for"))
        self.assertEqual(si.verified_official_absences([row], FIXTURES, NOW), [])

    def test_wrong_opponent(self):
        row = next(r for r in self.records if r["fixture_ids"] == [102])
        row = dict(row, description=row["description"].replace("against Arsenal", "against Everton").replace("out for Arsenal", "out for Everton"))
        self.assertEqual(si.verified_official_absences([row], FIXTURES, NOW), [])

    def test_one_card_per_match(self):
        rows = si.verified_official_absences(self.records, FIXTURES, NOW)
        current = {}
        for row in rows + rows:
            row = si.reconcile(current, row, FIXTURES)
            current[row["id"]] = si.merge(current.get(row["id"]), row)
        self.assertEqual(len(current), 2)
        self.assertEqual(sum(len(r["information"]) for r in current.values()), 3)


if __name__ == "__main__":
    unittest.main()
