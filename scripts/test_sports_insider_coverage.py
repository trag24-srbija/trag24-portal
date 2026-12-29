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


class FutureReturnTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 26, 7, tzinfo=dt.timezone.utc)
        self.fixtures = {
            201: {"id": 201, "league": "Premijer liga", "kickoff": "2026-12-26T15:00:00+00:00",
                  "home": "Everton", "away": "Sunderland", "home_keys": ["everton"], "away_keys": ["sunderland"]},
            202: {"id": 202, "league": "Premijer liga", "kickoff": "2026-12-29T20:15:00+00:00",
                  "home": "Everton", "away": "Man City", "home_keys": ["everton"], "away_keys": ["man city", "manchester city"]},
        }
        self.record = {
            "source": "Everton FC", "title": "Everton team news for Sunderland",
            "url": "https://www.evertonfc.com/news/2026/december/24/team-news/",
            "published_at": "2026-12-24T09:45:00+00:00",
            "description": (
                "James Garner will miss Everton's Boxing Day clash with Sunderland due to suspension. "
                "The midfielder received his fifth booking and now serves a one-match ban and will be available "
                "for selection again for the visit of Manchester City on 29 December."),
        }

    def extract(self, **overrides):
        return si.verified_official_returns([dict(self.record, **overrides)], self.fixtures, self.now)

    def test_target_future_fixture(self):
        rows = self.extract()
        self.assertEqual([r["fixture_id"] for r in rows], [202])
        self.assertEqual(rows[0]["information"][0]["subject"], "James Garner")
        self.assertIn("Njegov nastup nije potvrđen", rows[0]["information"][0]["summary"])
        self.assertEqual(rows[0]["statements"], [])

    def test_wrong_domain(self):
        self.assertFalse(self.extract(url="https://example.com/x"))

    def test_speculation(self):
        self.assertFalse(self.extract(description=self.record["description"].replace("will be available", "might be available")))

    def test_wrong_date(self):
        self.assertFalse(self.extract(description=self.record["description"].replace("29 December", "30 December")))

    def test_wrong_opponent(self):
        self.assertFalse(self.extract(description=self.record["description"].replace("Manchester City", "Manchester United")))

    def test_stale(self):
        self.assertFalse(self.extract(published_at="2025-12-24T09:45:00+00:00"))

    def test_youth(self):
        self.assertFalse(self.extract(title="Under-21 team news"))

    def test_dedup(self):
        matches = {}
        for row in self.extract() + self.extract():
            row = si.reconcile(matches, row, self.fixtures)
            matches[row["id"]] = si.merge(matches.get(row["id"]), row)
        self.assertEqual(len(matches), 1)
        self.assertEqual(len(next(iter(matches.values()))["information"]), 1)


class ReportedCoachTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 26, 17, tzinfo=dt.timezone.utc)
        self.fixtures = {
            301: {"id": 301, "league": "Premijer liga", "kickoff": "2026-12-27T16:30:00+00:00",
                  "home": "Man United", "away": "Nottingham", "home_keys": ["man united", "manchester united"],
                  "away_keys": ["nottingham", "nottingham forest"]},
        }
        self.record = {
            "source": "The Guardian", "title": "Manchester United's clash with Forest a must-win, says Pochettino",
            "url": "https://www.theguardian.com/football/2026/dec/26/test",
            "published_at": "2026-12-26T15:14:46+00:00",
            "description": "Mauricio Pochettino has called Manchester United’s clash with Nottingham Forest as “must-win”.",
        }

    def extract(self, **overrides):
        return si.verified_reported_coach_assessments([dict(self.record, **overrides)], self.fixtures, self.now)

    def test_exact_match_website_only(self):
        rows = self.extract()
        self.assertEqual([r["fixture_id"] for r in rows], [301])
        self.assertEqual(rows[0]["information"][0]["subject"], "Mauricio Pochettino")
        self.assertIn("The Guardian", rows[0]["information"][0]["summary"])
        self.assertFalse(rows[0]["statements"])

    def test_wrong_domain(self):
        self.assertFalse(self.extract(url="https://example.com/football/2026/dec/26/test"))

    def test_wrong_opponent(self):
        self.assertFalse(self.extract(description=self.record["description"].replace("Nottingham Forest", "Leeds United")))

    def test_speculative(self):
        self.assertFalse(self.extract(description=self.record["description"].replace("has called", "might call")))

    def test_stale(self):
        self.assertFalse(self.extract(published_at="2026-12-01T15:14:46+00:00"))

    def test_youth(self):
        self.assertFalse(self.extract(title="Under-21 clash"))

    def test_no_ai_records(self):
        # This record normally has no candidate keyword; its deterministic
        # extraction must not change the model's input limit or frequency.
        self.assertFalse(si.CANDIDATE.search(self.record["title"]+" "+self.record["description"]))
        raw = """<rss><channel><item><title>Man United must-win, says Pochettino</title>
        <description>Mauricio Pochettino has called Manchester United’s clash with Nottingham Forest as “must-win”.</description>
        <link>https://www.theguardian.com/football/2026/dec/26/test</link>
        <pubDate>Sat, 26 Dec 2026 15:14:46 GMT</pubDate></item></channel></rss>"""
        with patch.object(si,"read",return_value=raw.encode()):
            records=si.fetch_source(("The Guardian","https://www.theguardian.com/football/rss"), self.now)
        self.assertEqual(len(records),1)
        self.assertTrue(records[0]["direct_only"])
        self.assertEqual(si.select_records([[r for r in records if not r.get("direct_only")]], self.fixtures), [])

    def test_same_guid_and_date(self):
        row=self.extract()[0]
        old=dict(row, published_at="2026-12-25T16:00:00+00:00", information=[])
        result=si.merge(old,row)
        self.assertEqual(result["id"],old["id"])
        self.assertEqual(result["published_at"],old["published_at"])
        self.assertEqual(len(result["information"]),1)
        self.assertEqual(len(si.merge(result,row)["information"]),1)


class FreshCoverageTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 29, 6, tzinfo=dt.timezone.utc)
        self.fixtures = {
            401: {"id":401,"league":"Premijer liga","kickoff":"2026-12-30T19:30:00+00:00",
                  "home":"Fulham","away":"Arsenal","home_keys":["fulham"],"away_keys":["arsenal"]},
            402: {"id":402,"league":"Premijer liga","kickoff":"2026-12-30T20:15:00+00:00",
                  "home":"Aston Villa","away":"Liverpool","home_keys":["aston villa"],"away_keys":["liverpool"]},
        }
        self.record = {
            "source":"Sports Mole","title":"Arsenal predicted lineup vs Fulham",
            "description":"Mikel Arteta could make four changes to his Arsenal XI for the game against Fulham.",
            "url":"https://www.sportsmole.co.uk/football/arsenal/predicted-lineups/article.html",
            "published_at":"2026-12-28T11:12:43+00:00",
        }

    def candidate(self, record=None, kind="lineup_expected", title="Potvrđeni sastav Arsenala protiv Fulama",
                  summary="Mikel Arteta planira četiri promene u startnoj postavi Arsenala za duel sa Fulhamom."):
        record = record or self.record
        raw = {"fixture_id":401,"home":"Fulham","away":"Arsenal","league":"Premijer liga",
               "kickoff":self.fixtures[401]["kickoff"],"title":title,"statements":[],
               "information":[{"source":0,"kind":kind,"subject":"Arsenal","summary":summary,
                               "evidence":record["description"]}]}
        return si.candidate(raw,[record],self.now,self.fixtures)

    def test_prediction_is_not_coach_decision(self):
        row=self.candidate()
        self.assertIsNotNone(row)
        self.assertIn("Sports Mole predviđa 4 izmene", row["information"][0]["summary"])
        self.assertNotIn("planira",row["information"][0]["summary"])
        self.assertIn("očekivani sastav",row["title"])
        self.assertNotIn("Potvrđeni sastav",row["title"])

    def test_prediction_headline_and_social_are_attributed(self):
        row = self.candidate(title="Arteta planira četiri promene u sastavu Arsenala")
        self.assertIsNotNone(row)
        self.assertNotIn("Arteta planira", row["title"])
        self.assertIn("Sports Mole", row["title"])
        self.assertNotIn("Arteta planira", si.social_description(row))
        self.assertIn("Sports Mole predviđa", si.social_description(row))
        old = dict(row, information=[], title="Fulham – Arsenal: najava",
                   published_at="2026-12-27T10:00:00+00:00")
        updated = si.merge(old, row)
        self.assertNotIn("Arteta planira", updated["latest_update"]["title"])
        self.assertIn("Sports Mole predviđa", updated["latest_update"]["summary"])
        self.assertEqual(updated["published_at"], old["published_at"])

    def test_prediction_only_cannot_supply_unverified_analysis(self):
        rec2 = dict(self.record, url="https://www.sportsmole.co.uk/football/arsenal/predicted-lineups/second.html",
                    description="Arsenal could make two changes against Fulham.")
        raw = {"fixture_id":401,"home":"Fulham","away":"Arsenal","league":"Premijer liga",
               "kickoff":self.fixtures[401]["kickoff"],"title":"Arteta planira promene", "statements":[],
               "information":[{"source":i,"kind":"lineup_expected","subject":"Arsenal",
                    "summary":"Mikel Arteta planira četiri promene u sastavu Arsenala.",
                    "evidence":r["description"]} for i,r in enumerate([self.record,rec2])],
               "analysis":{"summary":"Arteta je odlučio da izmeni tim i njegov novi plan je potvrđen.",
                   "basis":[{"source":i,"evidence":r["description"]} for i,r in enumerate([self.record,rec2])]}}
        row=si.candidate(raw,[self.record,rec2],self.now,self.fixtures)
        self.assertIsNotNone(row)
        self.assertIsNone(row["analysis"])
        self.assertNotIn("odlučio",si.social_description(row))

    def test_prediction_cannot_be_confirmed_xi(self):
        rec=dict(self.record,description="Arsenal confirmed lineup vs Fulham.")
        self.assertIsNone(self.candidate(rec,kind="lineup_confirmed"))

    def test_real_confirmed_lineup_keeps_headline(self):
        rec=dict(self.record,source="Arsenal FC",url="https://www.arsenal.com/news/team",
                 description="Arsenal confirmed lineup vs Fulham.")
        row=self.candidate(rec,kind="lineup_confirmed",
                           summary="Arsenal je zvanično potvrdio sastav pred utakmicu sa Fulhamom.")
        self.assertIsNotNone(row)
        self.assertEqual(row["title"],"Potvrđeni sastav Arsenala protiv Fulama")

    def test_wrong_competition_prefix_on_verified_candidate(self):
        rec = dict(self.record, url="https://www.sportsmole.co.uk/football/arsenal/injury-news/team-news/article.html",
                   description="Arsenal injury and suspension news for Fulham v Arsenal.")
        row = self.candidate(rec, kind="injury",
                             title="Liga šampiona: Fulham i Arsenal pred međusobni duel",
                             summary="Sports Mole prenosi vesti o povredama Arsenala pred Fulham.")
        self.assertIsNotNone(row)
        self.assertNotIn("Liga šampiona", row["title"])
        self.assertIn("Fulham – Arsenal", row["title"])

    def test_correct_competition_and_context_not_changed(self):
        rec = dict(self.record, url="https://www.sportsmole.co.uk/football/arsenal/injury-news/team-news/article.html",
                   description="Arsenal injury and suspension news for Fulham v Arsenal.")
        for title in ("Premijer liga: Fulham i Arsenal pred duel",
                      "Arsenal protiv Fulama posle meča Lige šampiona"):
            row = self.candidate(rec, kind="injury", title=title,
                                 summary="Sports Mole prenosi vesti o povredama Arsenala pred Fulham.")
            self.assertEqual(row["title"], title)

    def test_mismatched_competition_does_not_bypass_evidence(self):
        rec = dict(self.record, description="Arsenal could make four changes against Fulham.")
        self.assertIsNone(self.candidate(rec, kind="lineup_confirmed",
                                         title="Liga šampiona: potvrđeni sastav Arsenala"))

    def test_legacy_latest_update_title_only_and_no_replay(self):
        rec = dict(self.record, url="https://www.sportsmole.co.uk/football/arsenal/injury-news/team-news/article.html",
                   description="Arsenal injury and suspension news for Fulham v Arsenal.")
        row = self.candidate(rec, kind="injury", title="Premijer liga: Fulham i Arsenal pred duel",
                             summary="Sports Mole prenosi vesti o povredama Arsenala pred Fulham.")
        row.update(social_description="Zamrznuti opis",
                   forecast={"score":[1, 1]},
                   updated_at="2026-12-28T18:00:00Z",
                   latest_update={"title":"Liga šampiona: Fulham i Arsenal pred duel",
                                  "summary":row["information"][0]["summary"],
                                  "source_url":rec["url"], "source_published_at":rec["published_at"]})
        import copy
        old = copy.deepcopy(row)
        result = si.correct_latest_competition(row, self.fixtures, self.now)
        self.assertEqual(row, old)
        self.assertNotEqual(result["latest_update"]["title"], old["latest_update"]["title"])
        result["latest_update"]["title"] = old["latest_update"]["title"]
        self.assertEqual(result, old)
        self.assertEqual(si.correct_latest_competition(row, {}, self.now), old)
        self.assertEqual(si.correct_latest_competition(row, self.fixtures, self.now+dt.timedelta(days=3)), old)

    def test_recycled_prediction_dedup_without_history_deletion(self):
        row=self.candidate()
        first=row["information"][0]
        other=dict(first,evidence_id="old-two",summary="Stari drugačiji opis istog teksta.")
        old=dict(row,information=[first,other])
        incoming=dict(row,information=[dict(first,evidence_id="new-variant")])
        self.assertEqual(si.merge(old,incoming)["information"],[first,other])
        distinct=dict(first,source_url="https://www.sportsmole.co.uk/football/arsenal/predicted-lineups/new.html",
                      evidence_id="new-fact")
        self.assertEqual(len(si.merge(old,dict(row,information=[distinct]))["information"]),3)
        updated=dict(first,source_published_at="2026-12-29T05:00:00+00:00",evidence_id="newer-source")
        self.assertEqual(len(si.merge(old,dict(row,information=[updated]))["information"]),3)

    def test_new_material_and_other_fixture_preserved(self):
        old=self.record
        known={(401,old["url"],old["published_at"])}
        fresh=dict(old,source="AFC Bournemouth",url="https://www.afcb.co.uk/news/fresh",
                   title="Fulham v Arsenal: pre-match team news",
                   description="Fulham v Arsenal head coach provides injury update.",
                   published_at="2026-12-29T05:00:00+00:00")
        guide=dict(old,url="https://www.sportsmole.co.uk/football/guide",
                   title="Fulham vs Arsenal: how to watch",description="Fulham vs Arsenal TV coverage.",
                   published_at="2026-12-29T05:10:00+00:00")
        single=dict(old,url="https://www.sportsmole.co.uk/football/other",
                    title="Aston Villa vs Liverpool: team news",description="Aston Villa vs Liverpool injury update.")
        with patch.object(si,"MAX_RECORDS",2):
            result=si.select_records([[old,guide,fresh,single]],self.fixtures,{401,402},known)
        self.assertEqual({x["url"] for x in result},{fresh["url"],single["url"]})
        self.assertEqual({x["fixture_ids"][0] for x in result},{401,402})

    def test_predicted_xi_is_not_a_coach_quote(self):
        rec=self.record
        raw={"fixture_id":401,"home":"Fulham","away":"Arsenal","league":"Premijer liga",
             "kickoff":self.fixtures[401]["kickoff"],"title":"Fulam – Arsenal: Arteta o sastavu",
             "information":[],"statements":[{"source":0,"coach":"Mikel Arteta",
                 "at":rec["published_at"],"evidence":rec["description"],
                 "summary":"Arteta najavljuje četiri promene u sastavu Arsenala."}]}
        self.assertIsNone(si.candidate(raw,[rec],self.now,self.fixtures))

    def test_ranking_only_does_not_change_ai_fingerprint(self):
        a=self.record
        b=dict(a,url="https://www.sportsmole.co.uk/football/new")
        self.assertEqual(si.candidate_fingerprint([a,b],self.fixtures),
                         si.candidate_fingerprint([b,a],self.fixtures))
        self.assertNotEqual(si.candidate_fingerprint([a,b],self.fixtures),
                            si.candidate_fingerprint([a,dict(b,description="new detail")],self.fixtures))

    def test_unchanged_source_remains_when_unique(self):
        seen={(401,self.record["url"],self.record["published_at"])}
        self.assertEqual(len(si.select_records([[self.record]],self.fixtures,{401},seen)),1)

    def test_known_source_time_normalization(self):
        row={"fixture_id":401,"information":[{"source_url":self.record["url"],
                "source_published_at":"2026-12-28T11:12:43Z"}],"statements":[]}
        self.assertEqual(si.known_source_times([row]),{(401,self.record["url"],self.record["published_at"])})


class DirectOutsideCapTests(unittest.TestCase):
    def test_main_retains_official_fact_outside_ai_cap(self):
        now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        f1={"id":501,"league":"Premijer liga","kickoff":(now+dt.timedelta(hours=2)).isoformat(),
            "home":"Aston Villa","away":"Liverpool","home_keys":["aston villa"],"away_keys":["liverpool"]}
        f2={"id":502,"league":"Premijer liga","kickoff":(now+dt.timedelta(hours=3)).isoformat(),
            "home":"Everton","away":"Sunderland","home_keys":["everton"],"away_keys":["sunderland"]}
        published=(now-dt.timedelta(hours=1)).isoformat()
        generic={"source":"Sports Mole","title":"Aston Villa vs Liverpool team news",
                 "description":"Aston Villa vs Liverpool injury preview.",
                 "url":"https://www.sportsmole.co.uk/football/a","published_at":published}
        official={"source":"Everton FC","title":"Team news Everton vs Sunderland",
                  "description":"James Garner will miss Everton's game against Sunderland due to suspension.",
                  "url":"https://www.evertonfc.com/news/team","published_at":published}
        feeds={"Sports Mole":[generic],"Everton FC":[official]}
        saved={}
        from unittest.mock import Mock
        data=Mock()
        data.is_file.return_value=False
        with patch.object(si,"MAX_RECORDS",1), patch.object(si,"DATA",data), \
             patch.object(si,"SOURCES",{"Sports Mole":"https://example.com/a","Everton FC":"https://example.com/b"}), \
             patch.object(si,"fetch_source",side_effect=lambda pair,now:feeds[pair[0]]), \
             patch.object(si,"fetch_fixtures",return_value={501:f1,502:f2}), \
             patch.object(si.os,"getenv",return_value=None), patch.object(si,"render_feed",return_value="rss"), \
             patch.object(si,"save",side_effect=lambda path,content:saved.update({str(path):content})):
            si.main()
        import json
        data=json.loads(saved[str(data)])
        self.assertEqual([x["fixture_id"] for x in data["matches"]],[502])
        self.assertEqual(data["matches"][0]["information"][0]["subject"],"James Garner")



class ModelOutputRecoveryTests(unittest.TestCase):
    def call(self, response):
        import io, json
        with patch.object(si, "urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as request:
            try:
                return si.ask_model([], NOW, "test")
            finally:
                body=json.loads(request.call_args.args[0].data)
                self.assertEqual(body["max_output_tokens"], 3200)
                self.assertEqual(request.call_count, 1)

    def test_incomplete_valid_looking_json_is_rejected(self):
        with self.assertRaises(si.ModelOutputError):
            self.call({"status":"incomplete","output":[{"content":[{"type":"output_text","text":"{\"matches\":[]}"}]}]})

    def test_real_failure_shapes_rejected(self):
        for content in ('{"matches":[{"title":"unfinished', r'{"matches":[{"title":"\u12xz"}]}', '{"matches":{}}'):
            with self.subTest(content=content), self.assertRaises(si.ModelOutputError):
                self.call({"status":"completed","output":[{"content":[{"type":"output_text","text":content}]}]})

    def test_valid_json_still_accepted(self):
        self.assertEqual(self.call({"status":"completed","output":[{"content":[{"type":"output_text","text":"{\"matches\":[]}"}]}]}), [])

    def run_main(self, active):
        import json, tempfile
        from pathlib import Path
        now=dt.datetime.now(dt.timezone.utc)
        kickoff=(now+dt.timedelta(hours=2 if active else -2)).isoformat()
        f={"id":501,"league":"Premijer liga","kickoff":kickoff,"home":"Everton","away":"Sunderland",
           "home_keys":["everton"],"away_keys":["sunderland"]}
        known={"id":"si-1234567890abcdef","fixture_id":501,"home":"Everton","away":"Sunderland",
          "league":"Premijer liga","kickoff":kickoff,
          "title":"Everton – Sanderlend: potvrđena informacija", "published_at":(now-dt.timedelta(hours=3)).isoformat(),
          "statements":[],"information":[{"kind":"club","label":"Klub","subject":"Everton","summary":"Proverena činjenica",
          "source_url":"https://www.evertonfc.com/news/test","source_published_at":(now-dt.timedelta(hours=3)).isoformat(),
          "evidence_id":"existing"}],"sources":{},"social_description":"Originalni opis."}
        original={"matches":[known],"ai_check":{"fingerprint":"old","checked_at":(now-dt.timedelta(hours=1)).isoformat()}}
        record={"source":"Sports Mole","title":"Everton vs Sunderland: team news",
                "description":"Everton vs Sunderland team news and preview.","url":"https://www.sportsmole.co.uk/football/a",
                "published_at":(now-dt.timedelta(hours=1)).isoformat(),"fixture_ids":[501]}
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)/"sports.json";feed=Path(tmp)/"sports.xml"
            data.write_text(json.dumps(original));feed.write_text("old RSS")
            with (patch.object(si,"DATA",data),patch.object(si,"FEED",feed),patch.object(si,"SOURCES",{"Sports Mole":"https://example.com"}),
                 patch.object(si,"fetch_source",return_value=[record]),patch.object(si,"fetch_fixtures",return_value={501:f}),
                 patch.object(si,"select_records",return_value=[record]),patch.object(si,"enrich_official_short_reports",return_value=[record]),
                 patch.object(si,"verified_official_absences",return_value=[]),patch.object(si,"verified_official_returns",return_value=[]),
                 patch.object(si,"verified_reported_coach_assessments",return_value=[]),patch.object(si.os,"getenv",return_value="test"),
                 patch.object(si,"ask_model",side_effect=si.ModelOutputError("AI odgovor nije potpun")),
                 patch.object(si,"render_card",return_value=("assets/sportski-insajder/test.jpg",123)) as render):
                if active:
                    si.main()
                    self.assertEqual(json.loads(data.read_text()),original)
                    self.assertIn("si-1234567890abcdef",feed.read_text())
                    self.assertIn("Originalni opis.",feed.read_text())
                    self.assertEqual(render.call_count,1)
                else:
                    with self.assertRaises(SystemExit):si.main()
                    self.assertEqual(feed.read_text(),"old RSS")
                    self.assertEqual(json.loads(data.read_text()),original)

    def test_active_previously_validated_cards_still_render(self):
        self.run_main(True)

    def test_no_active_cards_fail_closed(self):
        self.run_main(False)


if __name__ == "__main__":
    unittest.main()
