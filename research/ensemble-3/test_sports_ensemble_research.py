import unittest
from datetime import datetime, timedelta, timezone
from sports_ensemble_research import Observation, evaluate, candidate_inputs, loss, fit_goal_candidate, predict_goal_candidate
UTC=timezone.utc
START=datetime(2024,1,1,tzinfo=UTC)
def row(i,source,metric,estimate,actual=(1,0),offset=-1):
    kickoff=START+timedelta(days=i)
    return Observation(str(i),"test",kickoff,kickoff+timedelta(hours=offset),source,metric,estimate,actual)
def data(n=240):
    rows=[]
    for i in range(n):
        rows += [row(i,"TRAG24","goals",(0,0)),row(i,"Football Analytics","goals",(1,0))]
    return rows
class Tests(unittest.TestCase):
    def test_goal_source_selects_earlier_better_one(self):
        r=evaluate(data(),"test","goals",["TRAG24","Football Analytics"],START+timedelta(days=120))
        self.assertEqual(r["selection"],"Football Analytics")
        self.assertEqual(r["reason"],"candidate_for_further_validation")
        self.assertFalse(r["deployment_ready"])
    def test_insufficient_sample(self):
        r=evaluate(data(40),"test","goals",["TRAG24","Football Analytics"],START+timedelta(days=20))
        self.assertIsNone(r["selection"])
    def test_holdout_reversal_rejects(self):
        d=data(120)
        for i in range(120,240):
            d += [row(i,"TRAG24","goals",(1,0)),row(i,"Football Analytics","goals",(0,0))]
        self.assertEqual(evaluate(d,"test","goals",["TRAG24","Football Analytics"],START+timedelta(days=120))["reason"],"no_independent_improvement")
    def test_unlicensed_source(self):
        self.assertIsNone(loss(row(0,"Ballileo","shots",(10,8),(10,8))))
        with self.assertRaises(ValueError):
            evaluate([],"test","shots",["TRAG24","Ballileo"],START)
    def test_post_kickoff_rejected(self):
        self.assertIsNone(loss(row(0,"Football Analytics","goals",(1,0),offset=0)))
    def test_conflicting_actual_excluded(self):
        d=data()
        d[1]=row(0,"Football Analytics","goals",(1,0),(2,0))
        self.assertEqual(evaluate(d,"test","goals",["TRAG24","Football Analytics"],START+timedelta(days=120))["train_n"],119)
    def test_no_unverified_metric_input(self):
        self.assertEqual(candidate_inputs([],[],"test",START),{})
    def test_outcome_loss(self):
        self.assertLess(loss(row(0,"Forepitch","outcome",(.7,.2,.1),(0,))),loss(row(0,"TRAG24","outcome",(.4,.3,.3),(0,))))
    def test_numeric_model_refuses_missing_or_future_rows(self):
        with self.assertRaises(ValueError):
            fit_goal_candidate([],["goals"],START)
    def test_numeric_model_trains_only_prematch_rows(self):
        r=[]
        for i in range(110):
            when=START+timedelta(days=i)
            r.append(dict(fixture_id=str(i),kickoff=when,generated_at=when-timedelta(hours=1),values={"goals":(1.5,.9),"shots":(13,9)},actual_goals=(2,1)))
        f=fit_goal_candidate(r,["goals","shots"],START+timedelta(days=105))
        self.assertEqual(f["n"],105)
        self.assertFalse(f["deployment_ready"])
        self.assertIsNone(predict_goal_candidate(f,{"goals":(1,.5)}))
        self.assertEqual(len(predict_goal_candidate(f,{"goals":(1,.5),"shots":(12,7)})),2)
if __name__=="__main__":unittest.main()
