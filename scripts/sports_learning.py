#!/usr/bin/env python3
"""TRAG 24 shadow learning. Offline, deterministic, never changes published forecasts.

Records verified past errors. Learns small goal-rate calibration corrections on
already settled matches, freezes a candidate, and prospectively compares it with
the contemporaneous live model. Candidates are explicitly experimental; a passed
gate means review, not auto-deployment. No network, credentials or paid calls.
"""
import argparse
import copy
import datetime as dt
import hashlib
import json
import math
import pathlib
import re
from collections import Counter

UTC=dt.timezone.utc
VERSION=1
HISTORY_START=dt.datetime(2026,12,26,23,tzinfo=UTC)
ALIGN_FIRST=dt.datetime(2026,12,27,11,tzinfo=UTC)
MODAL_FIRST=dt.datetime(2026,12,27,13,tzinfo=UTC)
ALIGN_AGAIN=dt.datetime(2026,12,27,21,42,tzinfo=UTC)
GROUPED=dt.datetime(2026,12,27,22,tzinfo=UTC)
OFFICIAL="https://www.football-data.org/"
TRAIN_MIN=30
SELECT_MIN=60
SELECT_HOLDOUT=30
TEST_MIN=100
COHORT_LIMIT=120
EPS=1e-15
TAGS={
 "sastav":r"sastav|postav|rotacij|starter",
 "povreda_izostanak":r"povred|izosta|suspenzij|van ekipe|neće igrati|nedostup",
 "povratak":r"povrat|vrati|oporav|odsluž",
 "golman":r"golman|odbranio|mrež",
 "realizacija":r"realiz|šans|šut|završnic|pogodak|het-trik",
 "prekidi":r"prekid|korner|slobodn",
 "odmor":r"odmor|umor|raspored|energij",
 "forma":r"forma|niz|bodov",
 "kartoni":r"karton|isključ",
 "odbrana":r"odbran|primljeni|primio",
 "remi":r"remi|izjednač|nerešen",
 "podaci":r"nije dostup|nedostaj|nije potvrđen|nepotvrđen",
}

def stamp(value):
    try:
        x=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        return x.astimezone(UTC) if x.tzinfo else None
    except (TypeError,AttributeError,ValueError):
        return None

def score_ok(s):
    return isinstance(s,list) and len(s)==2 and all(type(x) is int and 0<=x<=60 for x in s)

def outcome(s):
    return 0 if s[0]>s[1] else 1 if s[0]==s[1] else 2

def valid_forecast(f,k,at=None):
    if not isinstance(f,dict) or not k: return False
    g=stamp(f.get("generated_at")); e=f.get("expected_goals")
    return bool(g and g<k and (at is None or g<=at) and score_ok(f.get("score"))
      and isinstance(e,list) and len(e)==2 and all(type(x) in (int,float) and math.isfinite(x) and 0<x<=20 for x in e))

def rho_of(f):
    r=f.get("score_correlation",0)
    return r if f.get("model_version")=="TRAG-24-2.0" and type(r) in (int,float) and -.04<=r<=0 and max(f["expected_goals"])<=8 else 0.0

def distribution(eg,rho):
    h,a=eg
    if min(h,a)<=0 or max(h,a)>20: raise ValueError("Invalid expected goals")
    if max(h,a)>8: rho=0.0
    ps=[]
    for rate in (h,a):
        p=[math.exp(-rate)]
        for i in range(1,61):p.append(p[-1]*rate/i)
        ps.append(p)
    rows=[]; outcomes=[0.,0.,0.]
    for i in range(61):
        for j in range(61):
            factor=1-h*a*rho if i==j==0 else 1+h*rho if (i,j)==(0,1) else 1+a*rho if (i,j)==(1,0) else 1-rho if i==j==1 else 1
            prob=ps[0][i]*ps[1][j]*factor
            s=[i,j]; k=outcome(s)
            outcomes[k]+=prob;rows.append((s,prob))
    total=sum(outcomes)
    rows=[(s,p/total) for s,p in rows]
    rows.sort(key=lambda x:(-x[1],x[0][0],x[0][1]))
    return [v/total for v in outcomes],rows

def historical_prediction(f,k,eg=None):
    # Reconstruct the published presentation rule, never rewrite the archive.
    baseline=eg is None
    eg=list(f["expected_goals"] if baseline else eg)
    p,rows=distribution(eg,rho_of(f));rank=sorted(range(3),key=lambda i:(-p[i],i))
    top=rank[0];balanced=p[top]-p[rank[1]]<.03
    grouped=k>=GROUPED;modal=k>=MODAL_FIRST
    aligned=not balanced and ((ALIGN_FIRST<=k<MODAL_FIRST) or k>=ALIGN_AGAIN)
    chosen=next((row for row in rows if outcome(row[0])==top),rows[0]) if aligned else (rows[0] if modal or not baseline else next(row for row in rows if row[0]==f["score"]))
    if grouped and not balanced: top3=[s for s,_ in rows if outcome(s)==top][:3]
    elif k>=ALIGN_AGAIN:top3=[chosen[0]]+[s for s,_ in rows if s!=chosen[0]][:2]
    elif modal:top3=[s for s,_ in rows[:3]]
    else:top3=[]
    return {"expected_goals":eg,"outcome_probabilities":p,"outcome":top,"balanced":balanced,"score":chosen[0],"top3":top3,"score_probability":chosen[1],"rho":rho_of(f)}

def actual_for(m,now):
    k=stamp(m.get("kickoff"))
    a=m.get("actual_score")
    return a if k and k<now and m.get("result_source")==OFFICIAL and score_ok(a) else None

def tags(texts):
    merged=" ".join(str(t) for t in texts).lower()
    return sorted(k for k,p in TAGS.items() if re.search(p,merged,re.I))

def verified_player_context(m,k):
    """Freeze only attributed player evidence recorded before kickoff; never train weights on it automatically."""
    c=m.get("player_context")
    if not isinstance(c,dict) or c.get("version")!=1:return None
    checked=stamp(c.get("checked_at"))
    if not checked or checked>=k or not isinstance(c.get("players"),list):return None
    players=[]
    for x in c["players"]:
        if not isinstance(x,dict) or x.get("team") not in (m.get("home"),m.get("away")):continue
        if not all(isinstance(x.get(n),str) and 0<len(x[n])<=1000 for n in ("player","team","role","availability","assessment","source_url","source_published_at")):continue
        if not x["source_url"].startswith("https://"):continue
        when=stamp(x["source_published_at"])
        if when is None and re.fullmatch(r"\d{4}-\d{2}-\d{2}",x["source_published_at"]):
            try:
                day=dt.date.fromisoformat(x["source_published_at"])
                if day<checked.date():when=dt.datetime.combine(day,dt.time.min,UTC)
            except ValueError:pass
        if not when or when>checked or when>=k:continue
        metrics=x.get("metrics")
        if not isinstance(metrics,list) or not metrics or len(metrics)>12:continue
        if any(not isinstance(y,dict) or not isinstance(y.get("label"),str) or not 0<len(y["label"])<=250 or type(y.get("value")) not in (int,float) or not math.isfinite(y["value"]) or y["value"]<0 or ("denominator" in y and (type(y["denominator"]) not in (int,float) or not math.isfinite(y["denominator"]) or y["denominator"]<=0)) for y in metrics):continue
        players.append({**{n:x[n] for n in ("player","team","role","availability","assessment","source_url","source_published_at")},
            "metrics":[{n:y[n] for n in ("label","value","denominator") if n in y} for y in metrics]})
        if len(players)>=30:break
    return {"version":1,"checked_at":c["checked_at"],"players":players} if players else None

def review_fields(m,review,k,a):
    p=m.get("pre_match_review") or {}
    checked=stamp(p.get("checked_at"))
    facts=[]
    if checked and checked<k:
        for f in p.get("facts",[]):
            published=stamp(f.get("published_at"))
            if not published and isinstance(f.get("published_at"),str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",f["published_at"]):
                # Date-only evidence must be from an earlier day than the fixture.
                try:
                    day=dt.date.fromisoformat(f["published_at"])
                    published=dt.datetime.combine(day,dt.time.min,UTC) if day<k.date() else None
                except ValueError:pass
            if published and published<k and published<=checked and str(f.get("url","")).startswith("https://"):
                facts.append({"summary":f.get("summary",""),"url":f["url"],"published_at":f["published_at"]})
    valid_review=isinstance(review,dict) and stamp(review.get("kickoff"))==k and review.get("score")==a
    factors=review.get("factors",[]) if valid_review else []
    player_context=verified_player_context(m,k)
    return {**({"player_context":player_context} if player_context else {}),"pre_match_tags":tags([f["summary"] for f in facts]),"pre_match_sources":[f["url"] for f in facts],
            "post_match_tags":tags(factors),"post_match_sources":[s.get("url") for s in review.get("sources",[]) if str(s.get("url","")).startswith("https://")] if valid_review else [],
            "post_match_factors":factors,"review_verified":valid_review,
            "note":"Oznake se zasnivaju na dokumentovanim tekstovima, nisu dokaz uzroka niti koeficijenti modela."}

def journal_entry(mid,m,review,now):
    k=stamp(m.get("kickoff"));a=actual_for(m,now);f=m.get("last_forecast")
    if not a or not valid_forecast(f,k,now):return None
    p=historical_prediction(f,k)
    return {"id":mid,"league":m.get("league"),"home":m.get("home"),"away":m.get("away"),"kickoff":m["kickoff"],
      "forecast_generated_at":f["generated_at"],"model_version":f.get("model_version",f.get("version")),"data_through":f.get("data_through"),
      "official_history":k>=HISTORY_START,"actual_score":a,"result_source":OFFICIAL,"forecast_source":f.get("source_url"),"published_score":p["score"],"published_top3":p["top3"],
      "expected_goals":p["expected_goals"],"rho":p["rho"],"outcome_probabilities":p["outcome_probabilities"],"main_outcome":p["outcome"],"balanced":p["balanced"],
      "actual_outcome":outcome(a),"exact_hit":p["score"]==a,"top3_hit":a in p["top3"] if p["top3"] else None,
      "outcome_hit":p["outcome"]==outcome(a) if not p["balanced"] else None,
      "goal_residual":[a[i]-p["expected_goals"][i] for i in range(2)],"score_error":[a[i]-p["score"][i] for i in range(2)],
      "context":review_fields(m,review,k,a)}


def calibration_multipliers(records, pooled=False):
    if pooled:
        ratio=(50+sum(sum(v["actual_score"]) for v in records))/(50+sum(sum(v["expected_goals"]) for v in records))
        return [max(.8,min(1.2,ratio))]*2
    return [max(.8,min(1.2,(25+sum(v["actual_score"][i] for v in records))/(25+sum(v["expected_goals"][i] for v in records)))) for i in range(2)]

def correction_rates(eg, multipliers, contrast=1.0):
    # Conserve total rate while testing whether the stronger side is overstated.
    h,a=[eg[i]*multipliers[i] for i in range(2)]
    mean=(h+a)/2; gap=(h-a)*contrast/2
    return [min(8.,max(.05,mean+gap)),min(8.,max(.05,mean-gap))]

def validation_metrics(records, spec):
    n=len(records); outcome_loss=score_loss=mae=0.; exact=out_hit=0
    for v in records:
        eg=correction_rates(v["expected_goals"],spec["multipliers"],spec["contrast"])
        # Rho is frozen with new journal records; older ones use the original
        # documented model correlation when unavailable, never a fitted future value.
        rho=v.get("rho",0.0)
        p,rows=distribution(eg,rho)
        actual=v["actual_score"]; o=outcome(actual); top=max(range(3),key=lambda i:p[i])
        k=stamp(v["kickoff"]); rank=sorted(range(3),key=lambda i:(-p[i],i))
        balanced=p[rank[0]]-p[rank[1]]<.03
        aligned=not balanced and ((ALIGN_FIRST<=k<MODAL_FIRST) or k>=ALIGN_AGAIN)
        best=next((z for z,_ in rows if outcome(z)==top),rows[0][0]) if aligned else rows[0][0]
        exact+=best==actual; out_hit+=top==o
        outcome_loss-=math.log(max(EPS,p[o]))
        score_loss-=math.log(max(EPS,next(v for s,v in rows if s==actual)))
        mae+=sum(abs(actual[i]-eg[i]) for i in range(2))/2
    return {"n":n,"outcome_logloss":outcome_loss/n,"score_logloss":score_loss/n,"goal_mae":mae/n,"exact":exact,"outcome_hits":out_hit}

def select_hypothesis(valid):
    # Model selection uses only known completed fixtures. Validation is a strictly
    # later, disjoint chronological sample; the prospective gate is still separate.
    default={"method":"bounded_goal_bias_empirical_bayes","multipliers":calibration_multipliers(valid),"contrast":1.0}
    if len(valid)<SELECT_MIN:
        return default,{"status":"collecting","minimum":SELECT_MIN,"available":len(valid),"note":"Širi izbor korekcija tek posle dovoljno završenih mečeva."}
    hold=valid[-SELECT_HOLDOUT:]
    # Do not split matches at identical kickoff times across learning/validation.
    cutoff=stamp(hold[0]["kickoff"])
    train=[v for v in valid if stamp(v["kickoff"])<cutoff]
    hold=[v for v in valid if stamp(v["kickoff"])>=cutoff]
    if len(train)<TRAIN_MIN or len(hold)<SELECT_HOLDOUT:
        return default,{"status":"collecting","minimum":SELECT_MIN,"available":len(valid),"note":"Nedovoljno nezavisnih termina u dva uzorka."}
    options=[{"method":"unchanged","multipliers":[1.,1.],"contrast":1.0},
      {"method":"bounded_goal_bias_empirical_bayes","multipliers":calibration_multipliers(train),"contrast":1.0},
      {"method":"pooled_goal_rate","multipliers":calibration_multipliers(train,True),"contrast":1.0},
      {"method":"shrink_gap","multipliers":calibration_multipliers(train),"contrast":.85},
      {"method":"expand_gap","multipliers":calibration_multipliers(train),"contrast":1.15}]
    results=[{"method":o["method"],"metrics":validation_metrics(hold,o)} for o in options]
    base=results[0]["metrics"]
    acceptable=[i for i in range(1,len(options)) if results[i]["metrics"]["outcome_logloss"]<=base["outcome_logloss"]-.01
      and results[i]["metrics"]["score_logloss"]<=base["score_logloss"]-.01 and results[i]["metrics"]["goal_mae"]<=base["goal_mae"]
      and results[i]["metrics"]["exact"]>=base["exact"] and results[i]["metrics"]["outcome_hits"]>=base["outcome_hits"]]
    winner=min(acceptable,key=lambda i:(results[i]["metrics"]["outcome_logloss"]+results[i]["metrics"]["score_logloss"],i)) if acceptable else 0
    selected=copy.deepcopy(options[winner])
    if winner:selected["multipliers"]=calibration_multipliers(valid,selected["method"]=="pooled_goal_rate")
    return selected,{"status":"selected" if winner else "no_evidence","train_n":len(train),"holdout_n":len(hold),"cutoff":cutoff.isoformat(),
        "tested":results,"selected":selected["method"],"note":"Istorijski izbor hipoteze; pre primene obavezna prospektivna kontrola."}

def validated_flow(v, review, flow):
    # Explicit structured observations from verified post-match sources, not
    # speculative text parsing. Missing events remain unknown, not zero.
    if not isinstance(flow,dict) or not isinstance(review,dict):return None
    if stamp(flow.get("kickoff"))!=stamp(v["kickoff"]) or flow.get("score")!=v["actual_score"]:return None
    if stamp(review.get("kickoff"))!=stamp(v["kickoff"]) or review.get("score")!=v["actual_score"]:return None
    urls={s.get("url") for s in review.get("sources",[]) if isinstance(s,dict) and str(s.get("url","")).startswith("https://")}
    source=flow.get("source_url")
    if source not in urls:return None
    final=v["actual_score"]; ht=flow.get("half_time")
    if not score_ok(ht) or any(ht[i]>final[i] for i in (0,1)):return None
    first=flow.get("first_goal")
    if first not in ("home","away","none") or (first=="none")!=(sum(final)==0):return None
    if first=="home" and final[0]==0 or first=="away" and final[1]==0:return None
    cards=flow.get("red_cards")
    if not isinstance(cards,list) or len(cards)>10:return None
    result=[]
    for c in cards:
        if not isinstance(c,dict) or c.get("team") not in ("home","away") or c.get("phase") not in ("first_half","second_half","second_half_added_time"):return None
        minute=c.get("minute"); before=c.get("score_before")
        if minute is not None and (type(minute) is not int or not 1<=minute<=120):return None
        if not score_ok(before) or any(before[i]>final[i] for i in (0,1)):return None
        if c["phase"]=="first_half" and any(before[i]>ht[i] for i in (0,1)):return None
        if c["phase"]!="first_half" and any(before[i]<ht[i] for i in (0,1)):return None
        result.append({"team":c["team"],"minute":minute,"phase":c["phase"],"score_before":before,
              "goals_after":[final[i]-before[i] for i in (0,1)]})
    return {"kickoff":v["kickoff"],"score":final,"half_time":ht,"first_goal":first,"red_cards":result,"source_url":source}

def diagnostic_audit(official, flows):
    n=len(official); exact_misses=sum(not v["exact_hit"] for v in official)
    covered=[v for v in official if v.get("context",{}).get("pre_match_sources")]
    tags_by={}
    for tag in sorted(TAGS):
        present=[v for v in covered if tag in v["context"].get("pre_match_tags",[])]
        absent=[v for v in covered if tag not in v["context"].get("pre_match_tags",[])]
        if present:tags_by[tag]={"documented_n":len(present),"exact_misses":sum(not v["exact_hit"] for v in present),
          "other_documented_n":len(absent),"other_exact_misses":sum(not v["exact_hit"] for v in absent)}
    post=Counter(tag for v in official if not v["exact_hit"] for tag in v.get("context",{}).get("post_match_tags",[]))
    bins=[]
    for lo,hi in ((0,.5),(.5,.6),(.6,.7),(.7,1.00001)):
        rows=[v for v in official if lo<=max(v["outcome_probabilities"])<hi]
        if rows:bins.append({"min":lo,"max":min(hi,1.),"n":len(rows),"mean_probability":sum(max(v["outcome_probabilities"]) for v in rows)/len(rows),"actual_hits":sum(v["main_outcome"]==v["actual_outcome"] for v in rows)})
    events=[]; half_lead_lost=0; leading_first=0; red_before_equalized=0; red_at_draw=0
    for v in official:
        e=flows.get(v["id"])
        if not e:continue
        first=e["first_goal"]; half=outcome(e["half_time"]); final=outcome(e["score"])
        leading_first+=v["main_outcome"] in (0,2) and first==("home" if v["main_outcome"]==0 else "away")
        half_lead_lost+=half!=1 and final!=half
        for card in e["red_cards"]:
            before=outcome(card["score_before"])
            red_before_equalized+=before!=1 and before==(0 if card["team"]=="home" else 2)
            red_at_draw+=before==1
        events.append({"id":v["id"],"home":v["home"],"away":v["away"],"first_goal":first,"half_time":e["half_time"],"red_cards":e["red_cards"],"score":e["score"],"source_url":e["source_url"]})
    suggestions=[]
    if n<SELECT_MIN:suggestions.append("Mali uzorak: ne menjati težine na osnovu nekoliko promašaja; sačekati dovoljno završenih mečeva.")
    if n and len(covered)<n:suggestions.append("Dopuniti proverene informacije o sastavu i povredama; nepoznat signal nije odsustvo signala.")
    if half_lead_lost:suggestions.append("Testirati sposobnost zadržavanja vođstva i promenu ritma posle poluvremena.")
    if red_before_equalized or red_at_draw:suggestions.append("Odvojiti crveni karton pri vođstvu od kartona posle izjednačenja. Događaji tokom meča nisu ulaz u premeč prognozu.")
    if post:suggestions.append("Uporediti učinak realizacije, sastava, odbrane i drugih ponavljajućih signala na nezavisnom uzorku.")
    return {"version":1,"n":n,"exact_misses":exact_misses,"pre_match_coverage":len(covered),"pre_match_associations":tags_by,
        "post_match_miss_tags":dict(sorted(post.items())),"calibration_bins":bins,
        "mean_goal_residual":[sum(v["goal_residual"][i] for v in official)/n for i in (0,1)] if n else None,
        "flow_n":len(events),"leading_category_scored_first":leading_first,"half_time_lead_lost":half_lead_lost,"red_while_leading":red_before_equalized,"red_at_draw":red_at_draw,
        "recent_flow":sorted(events,key=lambda e:e["id"])[-12:],"suggestions":suggestions,
        "note":"Opisne veze i promašaji nisu dokaz uzroka. Prvi gol nije zasebna prognoza bez premeč zapisa. Nepoznata evidencija nije negativan nalaz."}

def fit(journal,now):
    valid=[v for v in journal.values() if v["model_version"]=="TRAG-24-2.0" and v.get("forecast_source")==OFFICIAL and stamp(v["kickoff"])<now]
    if len(valid)<TRAIN_MIN:return None
    valid.sort(key=lambda x:(x["kickoff"],x["id"]))
    # Empirical-Bayes shrinkage: equivalent to 25 goals of prior exposure per side.
    # A candidate learns observed score-rate residuals, not unvalidated causal tags.
    selected,selection=select_hypothesis(valid)
    multipliers=selected['multipliers']
    train_ids=[v["id"] for v in valid]
    material=json.dumps([(v["id"],v["forecast_generated_at"],v["actual_score"],v["expected_goals"]) for v in valid],sort_keys=True,separators=(",",":"))
    digest=hashlib.sha256(material.encode()).hexdigest()
    return {"id":"cal-"+digest[:16],"created_at":now.isoformat(),"method":selected["method"],"contrast":selected["contrast"],"selection":selection,"train_n":len(valid),
            "training_ids":train_ids,"training_hash":digest,"multipliers":multipliers,"status":"shadow"}

def predict_trial(mid,m,candidate,now):
    k=stamp(m.get("kickoff"));f=m.get("last_forecast")
    if not k or not now<k or not valid_forecast(f,k,now) or f.get("model_version")!="TRAG-24-2.0" or f.get("source_url")!=OFFICIAL:return None
    if mid in candidate["training_ids"]:return None
    baseline=historical_prediction(f,k)
    eg=correction_rates(f["expected_goals"],candidate["multipliers"],candidate.get("contrast",1.0))
    shadow=historical_prediction(f,k,eg)
    return {"id":mid,"candidate_id":candidate["id"],"kickoff":m["kickoff"],"home":m["home"],"away":m["away"],"league":m["league"],
        "frozen_at":now.isoformat(),"baseline_generated_at":f["generated_at"],"baseline":baseline,"candidate":shadow}

def settle_trial(t,m,now):
    if "actual_score" in t or t.get("expired"):return
    k=stamp(t["kickoff"]); frozen=stamp(t["frozen_at"])
    if not k or not frozen or frozen>=k or not m or any(m.get(key)!=t.get(key) for key in ("kickoff","home","away","league")):return
    a=actual_for(m,now)
    if a:t["actual_score"]=a;t["result_source"]=OFFICIAL;t["settled_at"]=now.isoformat()
    elif now>k+dt.timedelta(days=14):t["expired"]=True

def metrics(trials,model):
    n=len(trials)
    if not n:return {"n":0,"exact":0,"outcome":0,"decisive_n":0,"decisive_hits":0,"top3":0,"log_loss":None,"brier":None,"goal_mae":None}
    exact=hit=top3=dec_n=dec_hits=0;loss=brier=mae=0.
    for t in trials:
        p=t[model];a=t["actual_score"];o=outcome(a);prob=p["outcome_probabilities"]
        exact+=p["score"]==a;hit+=p["outcome"]==o;top3+=a in p["top3"]
        if not p["balanced"]:dec_n+=1;dec_hits+=p["outcome"]==o
        loss-=math.log(max(EPS,prob[o]));brier+=sum((prob[i]-(i==o))**2 for i in range(3))
        mae+=sum(abs(a[i]-p["expected_goals"][i]) for i in range(2))/2
    return {"n":n,"exact":exact,"outcome":hit,"decisive_n":dec_n,"decisive_hits":dec_hits,"top3":top3,"log_loss":loss/n,"brier":brier/n,"goal_mae":mae/n}

def evaluate(trials):
    settled=sorted([t for t in trials if t.get("result_source")==OFFICIAL and score_ok(t.get("actual_score"))],key=lambda t:t["kickoff"])
    b=metrics(settled,"baseline");c=metrics(settled,"candidate");n=len(settled)
    wins=sum(t["candidate"]["score"]==t["actual_score"] and t["baseline"]["score"]!=t["actual_score"] for t in settled)
    losses=sum(t["candidate"]["score"]!=t["actual_score"] and t["baseline"]["score"]==t["actual_score"] for t in settled)
    discordant=wins+losses;p=sum(math.comb(discordant,k) for k in range(wins,discordant+1))/2**discordant if discordant else 1.
    halves=[settled[:n//2],settled[n//2:]]
    stable=all(half and metrics(half,"candidate")["exact"]>=metrics(half,"baseline")["exact"] and metrics(half,"candidate")["log_loss"]<=metrics(half,"baseline")["log_loss"] for half in halves)
    # The gate is predeclared. Passing requests review and never deploys.
    ready=n>=TEST_MIN and wins-losses>=5 and p<.05 and c["outcome"]>=b["outcome"] and c["log_loss"]<=b["log_loss"]-.01 and c["brier"]<=b["brier"] and c["goal_mae"]<=b["goal_mae"] and stable
    return {"n":n,"baseline":b,"candidate":c,"exact_discordant_wins":wins,"exact_discordant_losses":losses,"paired_exact_p_one_sided":p,"stable_halves":bool(stable),"gate_passed":bool(ready)}

def run(archive,reviews,state,now):
    if state and state.get("version")!=VERSION:raise ValueError("Invalid learning state version")
    state=copy.deepcopy(state) if state else {"version":VERSION,"created_at":now.isoformat(),"journal":{},"candidates":[],"trials":{}}
    matches=archive.get("matches",{});review_matches=reviews.get("matches",{});journal=state["journal"]
    for mid,m in matches.items():
        v=journal_entry(mid,m,review_matches.get(mid),now)
        if v:
            originally=journal.get(mid)
            if not originally:journal[mid]=v
            elif originally["actual_score"]==v["actual_score"] and originally["published_score"]==v["published_score"] and originally["forecast_generated_at"]==v["forecast_generated_at"]:
                # Late source-verified review may add context, but frozen prediction stays fixed.
                if v["context"]["review_verified"] and not originally["context"]["review_verified"]: originally["context"]=v["context"]
                # Recover the already archived distribution parameter, only if the frozen forecast identity and goal rates agree.
                if originally.get("expected_goals")==v["expected_goals"]:originally.setdefault("rho",v["rho"])
    active=state["candidates"][-1] if state["candidates"] else None
    if active and active["status"]=="shadow":
        cohort=[t for t in state["trials"].values() if t["candidate_id"]==active["id"]]
        for t in cohort:settle_trial(t,matches.get(t["id"]),now)
        if len(cohort)>=COHORT_LIMIT and all("actual_score" in t or t.get("expired") for t in cohort):
            result=evaluate(cohort);active["decision"]=result;active["completed_at"]=now.isoformat();active["status"]="review_candidate" if result["gate_passed"] else "rejected"
    if not active or active["status"]=="rejected":
        candidate=fit(journal,now)
        if candidate and (not active or candidate["training_hash"]!=active["training_hash"]):
            state["candidates"].append(candidate);active=candidate
    if active and active["status"]=="shadow":
        cohort=[t for t in state["trials"].values() if t["candidate_id"]==active["id"]]
        for mid,m in sorted(matches.items(),key=lambda x:(x[1].get("kickoff",""),x[0])):
            if len(cohort)>=COHORT_LIMIT:break
            if active["id"]+"|"+mid in state["trials"]:continue
            t=predict_trial(mid,m,active,now)
            if t:state["trials"][active["id"]+"|"+mid]=t;cohort.append(t)
    official=[v for v in journal.values() if v["official_history"]]
    flows=state.setdefault("match_flow_observations",{})
    explicit=reviews.get("match_flow",{})
    if isinstance(explicit,dict):
        for mid,v in journal.items():
            if mid not in flows:
                observed=validated_flow(v,review_matches.get(mid),explicit.get(mid))
                if observed:flows[mid]=observed
    current=[v for v in journal.values() if v["model_version"]=="TRAG-24-2.0" and v.get("forecast_source")==OFFICIAL]
    misses=[v for v in official if not v["exact_hit"]];tag_counts=Counter(tag for v in misses for tag in v["context"]["pre_match_tags"])
    eval_current=evaluate([t for t in state["trials"].values() if active and t["candidate_id"]==active["id"]]) if active else None
    state["summary"]={"official_games":len(official),"historical_training_records":len(current),"official_exact_hits":sum(v["exact_hit"] for v in official),
      "official_top3_hits":sum(v["top3_hit"] is True for v in official),"official_top3_n":sum(v["top3_hit"] is not None for v in official),
      "official_decisive_hits":sum(v["outcome_hit"] is True for v in official),"official_decisive_n":sum(v["outcome_hit"] is not None for v in official),
      "documented_pre_match_tags_in_exact_misses":dict(sorted(tag_counts.items())),"exact_miss_count":len(misses),
      "train_min":TRAIN_MIN,"test_min":TEST_MIN,"cohort_limit":COHORT_LIMIT,
      "status":active["status"] if active else "collecting","candidate_id":active["id"] if active else None,
      "candidate_train_n":active["train_n"] if active else None,
      "candidate_trials":sum(t["candidate_id"]==active["id"] for t in state["trials"].values()) if active else 0,
      "prospective":eval_current,
      "diagnostics":diagnostic_audit(official,flows),"hypothesis_selection":active.get("selection") if active else {"status":"collecting","minimum":SELECT_MIN,"available":len(current)},
      "production_changed":False,"note":"Učenje u probnom režimu; produkcijski model se ne menja. Oznake konteksta nisu uzročne tvrdnje."}
    return state

def load(path,default=None):
    p=pathlib.Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",default="sportski-prognoze.json");p.add_argument("--reviews",default="sportski-prognoze-osvrti.json")
    p.add_argument("--state",default="sportski-ucenje.json");p.add_argument("--output",default=None)
    arg=p.parse_args()
    a=load(arg.archive)
    if not isinstance(a,dict):raise SystemExit("Nedostaje verifikovana arhiva")
    review=load(arg.reviews,{})
    old=load(arg.state,{})
    state=run(a,review,old,dt.datetime.now(UTC))
    changed=state!=old
    if changed or arg.output:
        pathlib.Path(arg.output or arg.state).write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"changed":changed,"summary":state["summary"]},ensure_ascii=False))

if __name__=="__main__":main()
