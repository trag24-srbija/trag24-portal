import copy
import datetime as dt
import unittest
from sports_forecast import *

NOW=dt.datetime(2026,12,24,8,0,tzinfo=UTC)

def sample():
    m={"id":"test","home":"Home FC","away":"Away FC","league":"Premijer liga","kickoff":"2026-12-26T12:30:00+00:00"}
    rows=[]
    for n in range(12):
        date=NOW-dt.timedelta(days=40-n*3)
        for i in range(4):
            rows.append({"at":date,"home":{f"x{i}"},"away":{f"y{i}"},"score":(1,1)})
        rows.append({"at":date,"home":{"home"} if n%2==0 else {"opponent"},"away":{"opponent"} if n%2==0 else {"home"},"score":(2,1) if n%2==0 else (0,2)})
        rows.append({"at":date,"home":{"away"} if n%2==0 else {"other"},"away":{"other"} if n%2==0 else {"away"},"score":(1,0)})
    rows.append({"at":stamp(m["kickoff"]),"home":{"home"},"away":{"away"},"score":None})
    return rows,m

class Tests(unittest.TestCase):
    def test_valid(self):
        rows,m=sample()
        p=estimate(rows,m,NOW)
        self.assertIsNotNone(p)
        self.assertEqual(p["version"],VERSION)
        self.assertEqual(len(p["score"]),2)
        self.assertEqual(p["home_recent_goals"],[2.0,0.4])
    def test_optimized_model_and_fallback(self):
        rows,m=sample()
        p=estimate(rows,m,NOW)
        self.assertEqual(p["model_version"],"TRAG-24-2.0")
        self.assertEqual(p["score_correlation"],MODEL2_RHO)
        self.assertTrue(all(.05 <= x <= 8.0 for x in p["expected_goals"]))
        self.assertEqual(p["baseline_score"], modal_score(*p["baseline_expected_goals"]))
        m["league"]="Liga šampiona"
        fallback=estimate(rows,m,NOW)
        self.assertNotIn("model_version",fallback)
        self.assertEqual(fallback["score"],p["baseline_score"])
        self.assertEqual(fallback["expected_goals"],p["baseline_expected_goals"])
    def test_learned_rate_parity(self):
        x=[[1.2,1.5,1.4,1.7],[0.9,1.3,1.2,1.1]]
        f=[[1,1,.3,.2,.1,-.2],[1,0,-.3,-.2,-.1,.2]]
        vals=goal_rates_v2(x,f)
        self.assertEqual(len(vals),2)
        self.assertAlmostEqual(sum(MODEL2_WEIGHTS),1.0)
        self.assertEqual(modal_score(1.58,1.05,MODEL2_RHO),[1,1])
        self.assertGreater(dc_factor(0,0,1.58,1.05,MODEL2_RHO),1)
    def test_future_excluded(self):
        rows,m=sample()
        p=estimate(rows,m,NOW)
        rows[-1]["score"]=(20,20)
        self.assertEqual(estimate(rows,m,NOW),p)
    def test_descriptive_context(self):
        rows,m=sample()
        c=forecast_context(rows,m,NOW)
        self.assertEqual(c["scope"],"same_competition_current_season")
        self.assertEqual(c["home"]["played"],12)
        self.assertEqual(c["home"]["points_per_game"],3.0)
        self.assertEqual(c["home"]["last_five"],["P"]*5)
        self.assertEqual(c["head_to_head_count"],0)
        self.assertIsNone(c["last_head_to_head"])
        self.assertIsNone(forecast_context(rows,m,stamp(m["kickoff"])))
    def test_context_reverse_venue_and_future(self):
        rows,m=sample()
        rows.append({"at":NOW-dt.timedelta(days=15),"home":{"away"},"away":{"home"},"score":(2,1)})
        before=forecast_context(rows,m,NOW)
        self.assertEqual(before["head_to_head_count"],1)
        self.assertEqual(before["last_head_to_head"]["score"],[1,2])
        rows.append({"at":NOW+dt.timedelta(hours=3),"home":{"home"},"away":{"away"},"score":(12,0)})
        self.assertEqual(forecast_context(rows,m,NOW),before)
    def test_unknown_fixture(self):
        rows,m=sample()
        m["away"]="Wrong FC"
        self.assertIsNone(estimate(rows,m,NOW))
    def test_after_kickoff(self):
        rows,m=sample()
        self.assertIsNone(estimate(rows,m,stamp(m["kickoff"])))
    def test_missing_recent(self):
        rows,m=sample()
        next(r for r in reversed(rows[:-1]) if "home" in r["home"] or "home" in r["away"])["score"]=None
        self.assertIsNone(estimate(rows,m,NOW))
    def test_current_stale(self):
        rows,m=sample()
        for r in rows[:-1]:
            r["at"] -= dt.timedelta(days=30)
        self.assertIsNone(estimate(rows,m,NOW))
    def test_apply_idempotent_and_settle(self):
        rows,m=sample()
        data={"matches":[m]}; archive={}
        fetch=lambda l:[(rows,"Test data","https://example.test")]
        apply(data,archive,NOW,fetch)
        self.assertIn("forecast",m)
        old=copy.deepcopy(data)
        apply(data,archive,NOW+dt.timedelta(minutes=30),fetch)
        self.assertEqual(old,data)
        self.assertIn("first_forecast",archive["matches"]["test"])
        rows[-1]["score"]=(1,0)
        apply(data,archive,stamp(m["kickoff"])+dt.timedelta(hours=3),fetch)
        self.assertEqual(archive["matches"]["test"]["actual_score"],[1,0])
    def test_openfootball_score_formats_and_unknown_fixtures(self):
        fixture={"date":"2026-08-20","team1":"Home FC","team2":"Away FC"}
        raw=[dict(fixture,score={"ft":[2,1]}),dict(fixture,score=[2,1]),
             dict(fixture,score=None),dict(fixture,score={"ht":[0,0]}),
             dict(fixture,score=[True,1]),dict(fixture,score=[1,1,1]),fixture]
        rows=parse_open({"matches":raw},"UTC")
        self.assertEqual(len(rows),7)
        self.assertEqual([r["score"] for r in rows],
                         [(2,1),(2,1),None,None,None,None,None])
        self.assertTrue(all(r["home"]=={"home"} and r["away"]=={"away"} for r in rows))

    def test_parse_api(self):
        d={"matches":[{"status":"FINISHED","utcDate":"2026-12-20T14:00:00Z","homeTeam":{"name":"Aston Villa FC","shortName":"Aston Villa"},"awayTeam":{"name":"Leeds United FC"},"score":{"duration":"REGULAR","fullTime":{"home":2,"away":1}}}]}
        self.assertEqual(parse_api(d)[0]["score"],(2,1))
        self.assertIn("aston villa",parse_api(d)[0]["home"])

if __name__=="__main__": unittest.main()
