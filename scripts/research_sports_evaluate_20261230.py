"""Predeclared comparison: learn nonnegative convex weights, shared by both teams.
Choose using 2024 combined score+0.5 outcome log loss. 2025 is repeated holdout,
not a fresh prospective test. Do not deploy automatically.
"""
import json,numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln
D=json.load(open('cases.json'));C=D['cases'];year=np.array([r[0] for r in C]);league=np.array([r[1] for r in C]);base=np.array([r[2] for r in C]);adj=np.array([r[3] for r in C]);recent=np.array([r[4] for r in C]);actual=np.array([r[5] for r in C]);rho=-.02836469834157168
def rates(w):
 return np.clip((1-w[0]-w[1])*base+w[0]*adj+w[1]*recent,.05,8)
def metrics(lam,mask,r=rho,details=False):
 l=lam[mask];a=actual[mask];n=len(a);k=np.arange(21)
 p=np.exp(-l[:,:,None]+np.log(l[:,:,None])*k-gammaln(k+1))
 ps=p[:,0,:,None]*p[:,1,None,:]
 ps[:,0,0]*=1-l[:,0]*l[:,1]*r;ps[:,0,1]*=1+l[:,0]*r;ps[:,1,0]*=1+l[:,1]*r;ps[:,1,1]*=1-r
 ps/=ps.sum(axis=(1,2))[:,None,None];tri=np.sign(k[:,None]-k[None,:])
 probs=np.array([ps[:,tri==i].sum(1) for i in [1,0,-1]]).T
 outcomes=np.sign(a[:,0]-a[:,1]);o=(1-outcomes).astype(int)
 pm=ps.reshape(n,-1);ix=np.arange(n);best=pm.argmax(1)
 top3=np.argpartition(pm,-3,axis=1)[:,-3:]
 true=a[:,0]*21+a[:,1];pred=probs.argmax(1)
 grouped=pm.copy()
 maskcat=tri.reshape(-1)[None,:]==(1-pred)[:,None]
 balanced=np.sort(probs,axis=1)[:,-1]-np.sort(probs,axis=1)[:,-2]<.03
 grouped[~(maskcat|balanced[:,None])]=-1
 group=grouped.argmax(1);gtop=np.argpartition(grouped,-3,axis=1)[:,-3:]
 return dict(n=n,exact=float(np.mean(best==true)),group_exact=float(np.mean(group==true)),top3=float(np.mean(np.any(top3==true[:,None],axis=1))),group_top3=float(np.mean(np.any(gtop==true[:,None],axis=1))),outcome=float(np.mean(pred==o)),score_loss=float(-np.log(pm[ix,true]).mean()),outcome_loss=float(-np.log(probs[ix,o]).mean()),mae=float(np.abs(l-a).mean()),weak_n=int((probs.max(1)<.5).sum()),weak_hit=float(np.mean((pred==o)[probs.max(1)<.5])),strong_hit=float(np.mean((pred==o)[probs.max(1)>=.5])))
def loss(w,mask):
 z=metrics(rates(w),mask);return z['score_loss']+.5*z['outcome_loss']
train=year<=2023;val=year==2024;test=year==2025
# Only train candidates on 2021–23; choose among single-feature and combined
# models on 2024, with baseline also eligible.
candidates={'baseline':[0,0]}
for name,bounds in [('opponent_adjusted',[(0,1),(0,0)]),('recent',[(0,0),(0,1)]),('combined',[(0,1),(0,1)])]:
 fit=minimize(lambda x:loss(x,train),[0,0],bounds=bounds,constraints=[{'type':'ineq','fun':lambda w:1-w.sum()}],method='SLSQP',options={'ftol':1e-10})
 assert fit.success,fit
 candidates[name]=fit.x.tolist()
selected=min(candidates,key=lambda c:loss(candidates[c],val));print('SELECTED',selected,candidates)
out={'weights':candidates,'selected':selected,'metrics':{}}
for name,w in candidates.items():
 out['metrics'][name]={}
 for split,mask in [('train',train),('validation',val),('test',test),('validation_PL',val&(league=='Premijer liga')),('test_PL',test&(league=='Premijer liga'))]:
  out['metrics'][name][split]=metrics(rates(w),mask)
 print(name,json.dumps(out['metrics'][name],ensure_ascii=False))
json.dump(out,open('audit-results.json','w'),indent=2)
