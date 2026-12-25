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
    def test_parse_api(self):
        d={"matches":[{"status":"FINISHED","utcDate":"2026-12-20T14:00:00Z","homeTeam":{"name":"Aston Villa FC","shortName":"Aston Villa"},"awayTeam":{"name":"Leeds United FC"},"score":{"duration":"REGULAR","fullTime":{"home":2,"away":1}}}]}
        self.assertEqual(parse_api(d)[0]["score"],(2,1))
        self.assertIn("aston villa",parse_api(d)[0]["home"])

if __name__=="__main__": unittest.main()
