import datetime as dt
import unittest
import copy
from daily_proposal import build,build_daily,candidates,fixture_id,probabilities,UTC,SOURCE

class DailyProposalTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2027,1,2,8,30,tzinfo=UTC)
        self.archive={"fixture_schedule":{"source":SOURCE,"generated_at":self.now.isoformat(),"fixtures":[]},"matches":{}}
        self.entries={"version":1,"entries":{}}
        self.odds={"checked_at":self.now.isoformat(),"source":"Example source","source_url":"https://example.com/odds","quotes":{}}
    def add(self,n):
        for i in range(n):
            f={"id":i+1,"home":f"Home {i}","away":f"Away {i}","league":"Test","kickoff":"2027-01-02T15:00:00Z"}
            id=fixture_id(f); self.archive["fixture_schedule"]["fixtures"].append(f)
            self.archive["matches"][id]={**f,"actual_score":None,"last_forecast":{"model_version":"TRAG-24-2.0","expected_goals":[2.5-i*.06,.7],"score_correlation":-.03,"generated_at":self.now.isoformat(),"data_through":"2026-12-30"}}
            self.odds["quotes"][id]={"outcome":"1","kickoff":f["kickoff"],"odds":2.0}
    def test_formats(self):
        for n,fixed,pool,required in [(4,1,3,2),(5,2,3,2),(6,2,4,2),(7,2,5,3),(10,2,5,3)]:
            self.setUp();self.add(n);r,status=build(self.archive,self.entries,self.odds,self.now)
            self.assertEqual(status,"ready");self.assertEqual(r["system"],{"fixed":fixed,"pool":pool,"required":required});self.assertEqual(len(r["picks"]),fixed+pool)
            self.assertEqual(sum(p["fixed"] for p in r["picks"]),fixed);self.assertEqual(r["example_stake_rsd"],0)
            self.assertEqual([p["probability"] for p in r["picks"]],sorted([p["probability"] for p in r["picks"]],reverse=True))
    def test_insufficient(self):
        self.add(3);self.assertEqual(build(self.archive,self.entries,self.odds,self.now),(None,"insufficient_matches"))
    def test_missing_odds_no_downgrade(self):
        self.add(7);self.odds["quotes"].pop(next(iter(self.odds["quotes"])));self.assertEqual(build(self.archive,self.entries,self.odds,self.now),(None,"missing_verified_odds"))
    def test_existing_immutable(self):
        self.add(7);self.entries["entries"]["2027-01-02"]={"original":"frozen"};before=copy.deepcopy(self.entries)
        self.assertEqual(build(self.archive,self.entries,self.odds,self.now),(None,"existing"));self.assertEqual(self.entries,before)
    def test_stale_schedule(self):
        self.add(7);self.archive["fixture_schedule"]["generated_at"]="2027-01-01T00:00:00Z";self.assertEqual(candidates(self.archive,self.now),[])
    def test_started_and_next_day(self):
        self.add(5);self.archive["fixture_schedule"]["fixtures"][0]["kickoff"]="2027-01-02T06:00:00Z";self.archive["fixture_schedule"]["fixtures"][1]["kickoff"]="2027-01-03T15:00:00Z";self.assertEqual(len(candidates(self.archive,self.now)),3)
    def test_wrong_odds_signal(self):
        self.add(4);self.odds["quotes"][next(iter(self.odds["quotes"]))]["outcome"]="2";self.assertEqual(build(self.archive,self.entries,self.odds,self.now)[1],"missing_verified_odds")
    def test_forecast_invalid(self):
        self.add(4);self.archive["matches"][next(iter(self.archive["matches"]))]["last_forecast"]["generated_at"]="2027-01-02T17:00:00Z";self.assertEqual(len(candidates(self.archive,self.now)),3)
    def test_normalization(self):
        ps=probabilities({"model_version":"TRAG-24-2.0","expected_goals":[2.5,0.7],"score_correlation":-.03});self.assertAlmostEqual(sum(ps),1);self.assertGreater(ps[0],ps[2])
    def test_multi_thresholds(self):
        for count,fmt in [(2,[]),(3,[(3,0,0)]),(4,[(3,0,0),(1,3,2)]),(5,[(3,0,0),(2,3,2)]),(6,[(3,0,0),(2,3,2),(2,4,2)]),(7,[(3,0,0),(2,3,2),(2,5,3)]),(10,[(3,0,0),(2,3,2),(2,5,3)])]:
            self.setUp();self.add(count)
            result,status=build_daily(self.archive,self.entries,self.odds,self.now)
            self.assertEqual([tuple(t["system"][k] for k in ("fixed","pool","required")) for t in result.values()],fmt)
            self.assertEqual(status,"ready" if fmt else "insufficient_matches")
    def test_multi_frozen_incremental(self):
        self.add(3)
        first,_=build_daily(self.archive,self.entries,self.odds,self.now)
        self.entries["daily_tickets"]={"2027-01-02":first}
        old=copy.deepcopy(self.entries)
        self.add(7)
        more,status=build_daily(self.archive,self.entries,self.odds,self.now)
        self.assertEqual(list(more),["2","3"]);self.assertEqual(self.entries,old)
    def test_multi_quotes_independent(self):
        self.add(7)
        for p in candidates(self.archive,self.now)[3:]:
            self.odds["quotes"].pop(p["id"])
        r,status=build_daily(self.archive,self.entries,self.odds,self.now)
        self.assertEqual(list(r),["1"])
    def test_multi_morning(self):
        self.now=dt.datetime(2027,1,2,7,0,tzinfo=UTC)
        self.archive["fixture_schedule"]["generated_at"]=self.now.isoformat()
        self.odds["checked_at"]=self.now.isoformat()
        self.add(3);self.assertEqual(build_daily(self.archive,self.entries,self.odds,self.now)[1],"ready")
if __name__=="__main__": unittest.main()
