"""TRAG24 3.0 offline source selector. No network, production writes or publishing."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite, log
from statistics import mean

METRICS = ("goals", "shots", "shots_on_target", "corners", "possession",
           "fouls", "yellow_cards", "red_cards", "passes", "outcome")
MIN_TRAIN = 100
MIN_TEST = 100

# Only explicitly permitted sources. These external archives contain *settled* forecasts;
# availability before future kickoff is not implied. Never scrape Ballileo.
RESEARCH_ALLOWED = {"TRAG24": set(METRICS),
                    "Forepitch": {"outcome"},
                    "Football Analytics": {"goals", "outcome"},
                    "KickoffPredict": {"outcome"}}

@dataclass(frozen=True)
class Observation:
    fixture_id: str
    league: str
    kickoff: datetime
    generated_at: datetime
    source: str
    metric: str
    estimate: tuple
    actual: tuple

def valid_value(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) and v >= 0

def loss(record):
    if not record.fixture_id or not record.league or record.metric not in METRICS:
        return None
    if record.metric not in RESEARCH_ALLOWED.get(record.source, set()):
        return None
    if not record.kickoff.tzinfo or not record.generated_at.tzinfo or record.generated_at >= record.kickoff:
        return None
    p, a = record.estimate, record.actual
    if not all(valid_value(v) for v in (*p, *a)):
        return None
    if record.metric == "outcome":
        if len(p)!=3 or len(a)!=1 or type(a[0])!=int or a[0] not in (0,1,2) or abs(sum(p)-1)>.002:
            return None
        return -log(max(1e-12,p[a[0]]/sum(p)))
    if len(p)!=2 or len(a)!=2:
        return None
    if record.metric == "possession" and (any(v>100 for v in (*p,*a)) or abs(sum(p)-100)>1 or abs(sum(a)-100)>1):
        return None
    return mean(abs(x-y) for x,y in zip(p,a))

def paired_records(records, league, metric, sources):
    """All compared forecasts must concern the identical fixture and settled value."""
    index={}
    ambiguous=set()
    for r in records:
        if r.league!=league or r.metric!=metric or r.source not in sources or loss(r) is None:
            continue
        key=(r.fixture_id,r.kickoff)
        slot=index.setdefault(key,{})
        old=slot.get(r.source)
        if old is not None:
            # Retain last known pre-match snapshot; conflicting same-time values invalidate it.
            if old.generated_at==r.generated_at and old!=r:
                ambiguous.add(key)
            elif old.generated_at<r.generated_at:
                slot[r.source]=r
        else:slot[r.source]=r
    out=[]
    for key,slot in index.items():
        if key not in ambiguous and sources==set(slot) and len({r.actual for r in slot.values()})==1:
            out.append((key[1],key[0],slot))
    return sorted(out,key=lambda item:(item[0],item[1]))

def evaluate(records, league, metric, sources, cutoff, baseline="TRAG24",
             min_train=MIN_TRAIN,min_test=MIN_TEST):
    """Choose on earlier common matches; compare on untouched later matches.
    Certification remains manual following the report, no automatic activation.
    """
    sources=set(sources)
    if baseline not in sources or len(sources)<2 or not cutoff.tzinfo:
        raise ValueError("Need a baseline, comparator and timezone-aware cutoff")
    if not all(metric in RESEARCH_ALLOWED.get(s,set()) for s in sources):
        raise ValueError("Metric or source not authorized")
    paired=paired_records(records,league,metric,sources)
    train=[r[2] for r in paired if r[0]<cutoff]
    test=[r[2] for r in paired if r[0]>=cutoff]
    scores=lambda seq: {s:mean(loss(r[s]) for r in seq) for s in sorted(sources)} if seq else {}
    a,b=scores(train),scores(test)
    result={"league":league,"metric":metric,"train_n":len(train),"test_n":len(test),
            "train_loss":a,"test_loss":b,"selection":None,"deployment_ready":False}
    if len(train)<min_train or len(test)<min_test:
        return {**result,"reason":"insufficient_common_matches"}
    winner=min(a,key=lambda k:(a[k],k!=baseline,k))
    result["selection"]=winner
    if winner==baseline or b[winner]>=b[baseline]:
        return {**result,"reason":"no_independent_improvement"}
    # We intentionally require evidence beyond a trivial improvement, no live activation.
    return {**result,"reason":"candidate_for_further_validation",
            "test_improvement":b[baseline]-b[winner]}

def candidate_inputs(reports, upcoming, league, kickoff):
    """Prepare metric-specific values only from independently improved candidates.
    No fallback to unverified, restricted, untimestamped or stale numbers.
    """
    out={}
    for r in reports:
        if r["league"]!=league or r["reason"]!="candidate_for_further_validation":
            continue
        source=r["selection"];metric=r["metric"]
        eligible=[x for x in upcoming if x["league"]==league and x["kickoff"]==kickoff
                  and x["source"]==source and x["metric"]==metric
                  and x.get("generated_at") is not None and x["generated_at"]<kickoff
                  and metric in RESEARCH_ALLOWED.get(source,set())]
        # Exact fixture ID is supplied by caller; never mix clubs playing at the same time.
        ids={x["fixture_id"] for x in eligible}
        if len(ids)!=1:continue
        picked=max(eligible,key=lambda x:x["generated_at"])
        vals=picked["estimate"]
        if metric=="outcome":
            ok=len(vals)==3 and all(valid_value(v) for v in vals) and abs(sum(vals)-1)<.002
        else:
            ok=len(vals)==2 and all(valid_value(v) for v in vals)
        if ok:out[metric]={"source":source,"values":vals,"fixture_id":picked["fixture_id"]}
    if len({x["fixture_id"] for x in out.values()})>1:return {}
    return out

def fit_goal_candidate(train, metrics, validation_cutoff):
    """Offline regularized Poisson regression using ONLY selected PRE-MATCH metrics.
    Input rows: kickoff, generated_at, fixture_id, values {metric: (home,away)},
    actual_goals (settled), verified source contract enforced by caller.
    Never use a row whose kickoff falls in the later validation/test period.
    A later untouched holdout must beat current production before consideration.
    """
    from scipy.optimize import minimize
    import numpy as np
    metrics=tuple(metrics)
    if not metrics or "goals" not in metrics or any(m not in METRICS or m=="outcome" for m in metrics):
        raise ValueError("Numeric metrics and verified expected goals required")
    entries=[]
    seen=set()
    for row in train:
        if not row["generated_at"]<row["kickoff"]<validation_cutoff or row["fixture_id"] in seen:
            continue
        if any(m not in row["values"] or len(row["values"][m])!=2 or not all(valid_value(v) for v in row["values"][m]) for m in metrics):
            continue
        goals=row["actual_goals"]
        if len(goals)!=2 or not all(type(v)==int and 0<=v<=20 for v in goals):continue
        seen.add(row["fixture_id"])
        for side in (0,1):
            entries.append(([float(side==0)]+[float(row["values"][m][i]) for m in metrics for i in (side,1-side)],goals[side]))
    if len(seen)<MIN_TRAIN:raise ValueError("Insufficient complete historical rows")
    X=np.asarray([x[0] for x in entries]);y=np.asarray([x[1] for x in entries])
    mu=X.mean(axis=0);scale=X.std(axis=0);scale[scale<1e-8]=1
    X=(X-mu)/scale
    X=np.column_stack([np.ones(len(X)),X])
    def objective(b):
        z=np.clip(X@b,-5,3)
        return float(np.mean(np.exp(z)-y*z)+.01*np.sum(b[1:]**2))
    f=minimize(objective,np.zeros(X.shape[1]),method="L-BFGS-B")
    if not f.success:raise ValueError("Independent fit failed")
    return {"metrics":metrics,"means":mu.tolist(),"scales":scale.tolist(),"coefficients":f.x.tolist(),
            "n":len(seen),"deployment_ready":False}

def predict_goal_candidate(model, values):
    """Returns expected goal rates, not a guaranteed score."""
    from math import exp
    metrics=model["metrics"]
    if any(m not in values or len(values[m])!=2 or not all(valid_value(v) for v in values[m]) for m in metrics):
        return None
    answer=[]
    for side in (0,1):
        x=[float(side==0)]+[float(values[m][i]) for m in metrics for i in (side,1-side)]
        b=model["coefficients"];z=b[0]+sum(w*(v-m)/s for w,v,m,s in zip(b[1:],x,model["means"],model["scales"]))
        answer.append(round(max(.05,min(8,exp(max(-5,min(3,z))))),3))
    return answer
