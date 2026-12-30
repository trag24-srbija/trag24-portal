"""Chronological candidate comparison. Never publishes forecasts.
Train 2021-23, choose on 2024, report 2025 repeated historical holdout.
Data: OpenFootball CC0. Candidate uses ONLY results from earlier UTC days.
"""
import sys,json,math,hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
sys.path.insert(0,'scripts')
import sports_forecast as sf
from sports_learning import distribution,outcome
LEAGUES={v[1]:k for k,v in sf.LEAGUES.items() if v[1]}
def feat(rows,match,now):
 h,a=sf.key(match['home']),sf.key(match['away'])
 day=now.replace(hour=0,minute=0,second=0,microsecond=0)
 prev=[r for r in rows if r['at']<day and r['score'] is not None]
 lh=np.mean([r['score'][0] for r in prev]); la=np.mean([r['score'][1] for r in prev]); l=(lh+la)/2
 # Opponent-adjusted attack/defense: rates relative to venue-specific league
 # expectation, shrunk toward average and iterated on prior games only.
 teams=sorted({next(iter(r[side])) for r in prev for side in ['home','away']})
 names={t:i for i,t in enumerate(teams)}
 ih=np.array([names[next(iter(r['home']))] for r in prev]);ia=np.array([names[next(iter(r['away']))] for r in prev])
 gh=np.array([r['score'][0] for r in prev]);ga=np.array([r['score'][1] for r in prev])
 w=np.exp(-np.log(2)*np.array([(day-r['at']).total_seconds()/86400 for r in prev])/70)
 def binc(i,z):return np.bincount(i,weights=z,minlength=len(names))
 att=np.ones(len(names));deff=np.ones(len(names))
 for _ in range(8):
  att=(5*l+binc(ih,w*gh)+binc(ia,w*ga))/(5*l+binc(ih,w*lh*deff[ia])+binc(ia,w*la*deff[ih]))
  deff=(5*l+binc(ia,w*gh)+binc(ih,w*ga))/(5*l+binc(ia,w*lh*att[ih])+binc(ih,w*la*att[ia]))
 ii,jj=names[h],names[a]
 adjusted=[lh*att[ii]*deff[jj],la*att[jj]*deff[ii]]
 def recent(t):
  ix,iz=(ih==t),(ia==t)
  goals=binc(ih,w*gh)+binc(ia,w*ga)
  conceded=binc(ih,w*ga)+binc(ia,w*gh)
  den=binc(ih,w)+binc(ia,w)
  return (goals[t]+3*l)/(den[t]+3),(conceded[t]+3*l)/(den[t]+3)
 hi,hd=recent(ii);ai,ad=recent(jj)
 return np.array(adjusted),np.array([(hi+ad)/2,(ai+hd)/2])
def main():
 cases=[];hashes={}
 for path in sorted(Path('dataset').glob('*.json')):
  y,league=path.stem.split('-',1);y=int(y);name=LEAGUES[league]
  raw=path.read_bytes();hashes[path.name]=hashlib.sha256(raw).hexdigest()
  rows=sf.parse_open(json.loads(raw),sf.LEAGUES[name][2]);rows.sort(key=lambda r:r['at'])
  count=0
  for r in rows:
   if r['score'] is None:continue
   m={'home':next(iter(r['home'])),'away':next(iter(r['away'])),'league':name,'kickoff':r['at'].isoformat()}
   now=r['at']-sf.dt.timedelta(seconds=1)
   p=sf.estimate(rows,m,now)
   if not p or p.get('model_version')!='TRAG-24-2.0':continue
   adj,rec=feat(rows,m,now)
   cases.append((y,name,p['expected_goals'],adj.tolist(),rec.tolist(),list(r['score'])))
   count+=1
  print(path,count,flush=True)
 json.dump({'cases':cases,'hashes':hashes},open('cases.json','w'))
if __name__=='__main__':main()
