import copy
import datetime as dt
import json
import unittest
from pathlib import Path
import sports_learning as sl

NOW=dt.datetime(2027,2,1,12,tzinfo=sl.UTC)
def match(k,actual=None,eg=(1.4,1.3)):
    v={"home":"A","away":"B","league":"Premijer liga","kickoff":k.isoformat(),
       "last_forecast":{"model_version":"TRAG-24-2.0","score":[1,1],"expected_goals":list(eg),"source_url":sl.OFFICIAL,
        "score_correlation":-.02836469834157168,"generated_at":(k-dt.timedelta(days=2)).isoformat(),"data_through":"2026-12-27"}}
    if actual is not None:v.update(actual_score=actual,result_source=sl.OFFICIAL)
    return v

class LearningTests(unittest.TestCase):
    def test_prior_only_and_official(self):
        a={"matches":{"valid":match(NOW-dt.timedelta(days=1),[2,0]),"future":match(NOW+dt.timedelta(days=1),[2,0]),"late":match(NOW-dt.timedelta(days=1),[1,0]),"fallback":match(NOW-dt.timedelta(days=1),[0,1])}}
        a["matches"]["late"]["last_forecast"]["generated_at"]=NOW.isoformat()
        a["matches"]["fallback"]["result_source"]="https://other.example/"
        res=sl.run(a,{},None,NOW)
        self.assertEqual(set(res["journal"]),{"valid"})
        self.assertEqual(res["summary"]["status"],"collecting")
    def test_history_rules(self):
        k=dt.datetime(2026,12,27,14,tzinfo=sl.UTC)
        f=match(k,eg=(1.43,1.76))["last_forecast"]
        self.assertEqual(sl.historical_prediction(f,k)["score"],[1,1])
        k=dt.datetime(2026,12,30,19,tzinfo=sl.UTC)
        f=match(k,eg=(1.09,1.76))["last_forecast"]
        p=sl.historical_prediction(f,k)
        self.assertEqual(p["score"],[0,1])
        self.assertEqual(p["top3"],[[0,1],[1,2],[0,2]])
        self.assertAlmostEqual(sum(p["outcome_probabilities"]),1)
    def test_below_threshold(self):
        a={"matches":{str(i):match(NOW-dt.timedelta(days=i+1),[2,1]) for i in range(29)}}
        s=sl.run(a,{},None,NOW)
        self.assertEqual(s["summary"]["status"],"collecting")
        self.assertEqual(s["trials"],{})
    def test_train_and_frozen_trial(self):
        a={"matches":{str(i):match(NOW-dt.timedelta(days=i+1),[2,1]) for i in range(30)}}
        a["matches"]["next"]=match(NOW+dt.timedelta(hours=24))
        original=copy.deepcopy(a)
        s=sl.run(a,{},None,NOW)
        self.assertEqual(a,original)
        self.assertEqual(s["summary"]["status"],"shadow")
        self.assertEqual(s["summary"]["candidate_train_n"],30)
        self.assertEqual(s["summary"]["candidate_trials"],1)
        trial=next(iter(s["trials"].values()))
        self.assertNotIn("next",s["candidates"][0]["training_ids"])
        self.assertLess(sl.stamp(trial["frozen_at"]),sl.stamp(trial["kickoff"]))
        a["matches"]["next"]["last_forecast"]["expected_goals"]=[5.,5.]
        s2=sl.run(a,{},s,NOW+dt.timedelta(minutes=30))
        self.assertEqual(next(iter(s2["trials"].values())),trial)
        a["matches"]["next"].update(actual_score=[2,1],result_source=sl.OFFICIAL)
        s3=sl.run(a,{},s2,NOW+dt.timedelta(days=2))
        t=next(iter(s3["trials"].values()))
        self.assertEqual(t["actual_score"],[2,1])
        self.assertEqual(s3["summary"]["prospective"]["n"],1)
        self.assertFalse(s3["summary"]["prospective"]["gate_passed"])
        self.assertFalse(s3["summary"]["production_changed"])
    def test_future_forecast_leak(self):
        f=match(NOW+dt.timedelta(hours=1))
        f["last_forecast"]["generated_at"]=(NOW+dt.timedelta(minutes=30)).isoformat()
        c={"id":"test","training_ids":[],"multipliers":[1.,1.]}
        self.assertIsNone(sl.predict_trial("bad",f,c,NOW))
    def test_no_auto_deploy(self):
        t={"kickoff":"2027-02-01T12:00:00Z","actual_score":[1,0],"result_source":sl.OFFICIAL,
           "baseline":{"score":[0,0],"outcome":1,"balanced":False,"top3":[[0,0]],"outcome_probabilities":[.30,.5,.2],"expected_goals":[.4,.2]},
           "candidate":{"score":[1,0],"outcome":0,"balanced":False,"top3":[[1,0]],"outcome_probabilities":[.6,.2,.2],"expected_goals":[1.,.1]}}
        self.assertFalse(sl.evaluate([t]*99)["gate_passed"])
        self.assertTrue(sl.evaluate([t]*100)["gate_passed"])
    def test_real_base_if_present(self):
        path=Path("sportski-prognoze.json")
        if not path.exists():self.skipTest("no fixture data")
        arch=json.loads(path.read_text())
        reviews=json.loads(Path("sportski-prognoze-osvrti.json").read_text())
        s=sl.run(arch,reviews,None,dt.datetime(2026,12,28,1,tzinfo=sl.UTC))
        self.assertEqual(s["summary"]["official_games"],3)
        self.assertEqual(s["summary"]["official_exact_hits"],0)
        self.assertEqual(s["summary"]["official_top3_hits"],1)
        self.assertEqual(s["summary"]["official_decisive_hits"],1)
        self.assertEqual(s["summary"]["historical_training_records"],10)
        self.assertEqual(sl.run(arch,reviews,s,dt.datetime(2026,12,28,1,30,tzinfo=sl.UTC)),s)
if __name__=="__main__":unittest.main()
