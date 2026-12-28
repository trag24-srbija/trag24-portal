"""Historical only. Chronological pre-match features, no odds or future info."""
import collections as c, datetime as dt, json, math
from pathlib import Path
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import PoissonRegressor
from scipy.special import gammaln
from scipy.optimize import minimize_scalar
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import sports_forecast as sf
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,28,tzinfo=UTC)
rows=[]
for league,(code,file,zone) in sf.LEAGUES.items():
 if not file: continue
 history=c.defaultdict(list); elo=c.defaultdict(lambda:1500.)
 # pre-match history across seasons, updated only after all matches on same UTC date
 for yr in range(2018,2027):
  f=Path(f'data/{yr}-{file}.json')
  if not f.exists():continue
  raw=sf.parse_open(json.loads(f.read_text()),zone)
  raw=[r for r in raw if r['at']<NOW]
  schedule=sorted(raw,key=lambda r:r['at'])
  raw=[r for r in raw if r['score'] is not None]
  games=sorted(raw,key=lambda r:r['at'])
  for day in sorted(set(r['at'].date() for r in games)):
   daily=[r for r in games if r['at'].date()==day]; cutoff=dt.datetime.combine(day,dt.time(),UTC)
   for r in daily:
    h=next(iter(r['home']));a=next(iter(r['away'])); mt={'home':h,'away':a,'league':league,'kickoff':r['at'].isoformat()}
    # exact same production feature extractor and eligibility rule
    p=sf.estimate(schedule,mt,cutoff-dt.timedelta(microseconds=1) if r['at']==cutoff else cutoff)
    if not p or p.get('model_version')!='TRAG-24-2.0':continue
    def ff(team,opponent,home):
     ha=history[team]; op=history[opponent]
     def wstats(records,half):
      if not records:return [1.4,1.4,0.5,0.,0.]
      age=np.array([(day-x[0]).days for x in records])
      w=np.exp(-np.log(2)*age/half)
      d=np.array([x[1:] for x in records],float)
      v=(w[:,None]*d).sum(axis=0)/(w.sum()+5)
      # shrink to pooled mean when sample is small
      v[:2]+=5*1.4/(w.sum()+5);v[2]+=5*.5/(w.sum()+5)
      return [*v,w.sum()]
     out=[float(home),(elo[team]-elo[opponent])/400,
          math.log(max(.05,p['expected_goals'][0 if home else 1])),
          math.log(max(.05,p['expected_goals'][1 if home else 0]))]
     for half in (60,180,365):
      out+=wstats(ha,half)+wstats(op,half)
     out += [min(21,(day-ha[-1][0]).days) if ha else 21,min(21,(day-op[-1][0]).days) if op else 21]
     out += [float(l==league) for l in sf.MODEL2_LEAGUES_ORDER] if hasattr(sf,'MODEL2_LEAGUES_ORDER') else [float(l==league) for l in sorted(sf.MODEL2_LEAGUES)]
     return out
    rows.append((yr,league,day.isoformat(),h,a,*r['score'],*p['expected_goals'],ff(h,a,True),ff(a,h,False)))
   # all matches today are withheld while generating forecast
   for r in daily:
    h=next(iter(r['home']));a=next(iter(r['away']));i,j=r['score']; pr=1/(1+10**((elo[a]-elo[h]-60)/400))
    d=20*((1 if i>j else 0 if i<j else .5)-pr)
    # opponent-relative result residual; no outcomes from future games
    history[h].append((day,i,j,1 if i>j else 0 if i<j else .5, (elo[a]-1500)/400))
    history[a].append((day,j,i,1 if j>i else 0 if j<i else .5, (elo[h]-1500)/400))
    elo[h]+=d;elo[a]-=d
  print('data',league,yr,len(games),'total eligible',len(rows),flush=True)
np.save('rows.npy',np.array(rows,dtype=object),allow_pickle=True)
