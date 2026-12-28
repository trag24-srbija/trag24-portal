import numpy as np, json
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import PoissonRegressor
from scipy.special import gammaln
from scipy.optimize import minimize_scalar
R=np.load('rows.npy',allow_pickle=True)
yr=R[:,0].astype(int); score=R[:,5:7].astype(int)
x=np.array(R[:,9:11].tolist(),float)
base=R[:,7:9].astype(float)
assert np.isfinite(x).all() and np.isfinite(base).all()
train=yr<=2023; val=yr==2024; test=yr==2025; current=yr==2026
k=np.arange(21)
i,j=np.meshgrid(k,k,indexing='ij')
def probs(rate,rho=0.):
 d=np.exp(k[None,None,:]*np.log(rate[:,:,None])-rate[:,:,None]-gammaln(k[None,None,:]+1))
 p=d[:,0,:,None]*d[:,1,None,:]
 h,a=rate.T
 p[:,0,0]*=1-h*a*rho;p[:,0,1]*=1+h*rho;p[:,1,0]*=1+a*rho;p[:,1,1]*=1-rho
 p=np.maximum(p,1e-15);return p/p.sum(axis=(1,2),keepdims=True)
p0=probs(base,-.02836469834157168)
ti=np.arange(len(R)); y=np.minimum(score,20)
target=np.where(score[:,0]>score[:,1],0,np.where(score[:,0]==score[:,1],1,2))
def loss(p,mask):return -np.log(p[ti,y[:,0],y[:,1]][mask]).mean()
def outcomes(p):return np.stack([p[:,i>j].sum(1),p[:,i==j].sum(1),p[:,i<j].sum(1)],axis=1)
def metrics(p,m):
 q=outcomes(p)[m]; yt=target[m]; ranks=np.argsort(-p[m].reshape(m.sum(),-1),axis=1,kind='stable'); correct=y[m,0]*21+y[m,1]
 return dict(n=int(m.sum()),outcome=int((q.argmax(1)==yt).sum()), exact=int((ranks[:,0]==correct).sum()),top3=int((ranks[:,:3]==correct[:,None]).any(1).sum()),score_logloss=round(loss(p,m),5),outcome_logloss=round(-np.log(q[np.arange(len(q)),yt]).mean(),5),brier=round(np.mean(((q-np.eye(3)[yt])**2).sum(1)),5))
reports={}
candidates=[]
for alpha in (.01,.05,.2,1.):
 mdl=make_pipeline(StandardScaler(),PoissonRegressor(alpha=alpha,max_iter=500))
 mdl.fit(x[train].reshape(-1,x.shape[-1]),score[train].ravel())
 rate=np.clip(mdl.predict(x.reshape(-1,x.shape[-1])).reshape(-1,2),.05,6.)
 rr=minimize_scalar(lambda rho: loss(probs(rate,rho),val),bounds=(-.07,.035),method='bounded')
 p=probs(rate,rr.x); candidates.append((loss(p,val),alpha,rr.x,p))
_,alpha,rho,p1=min(candidates,key=lambda p:p[0])
w=minimize_scalar(lambda w:loss(w*p1+(1-w)*p0,val),bounds=(0,1),method='bounded').x;p2=w*p1+(1-w)*p0
for name,p in [('TRAG2',p0),('dynamic',p1),('ensemble',p2)]:
 reports[name]={str(s):metrics(p,m) for s,m in [('train',train),('validation',val),('test',test),('current',current)] if m.any()}
 print(name,reports[name],flush=True)
print('alpha',alpha,'rho',rho,'weight',w,'rows',len(R),'date',R[:,2].max(),flush=True)
# no test-based model selection; independent temporal evaluation still required prospectively.
out={'rows':len(R),'coverage_by_season':{str(yr0):int((yr==yr0).sum()) for yr0 in np.unique(yr)},'date_latest':str(R[:,2].max()),'alpha':alpha,'rho':rho,'ensemble_weight':w,'models':reports}
open('report.json','w').write(json.dumps(out,indent=2))
from scipy.stats import binomtest
m=test
for label,pred0,pred1 in [('exact',p0.reshape(len(R),-1).argmax(1)==(y[:,0]*21+y[:,1]),p1.reshape(len(R),-1).argmax(1)==(y[:,0]*21+y[:,1])),('outcome',outcomes(p0).argmax(1)==target,outcomes(p1).argmax(1)==target)]:
 win=int((m & pred1 & ~pred0).sum());lose=int((m & pred0 & ~pred1).sum())
 print(label,'wins',win,'losses',lose,'paired_p',binomtest(win,win+lose).pvalue if win+lose else 1.)
