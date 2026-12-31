function compareSystems(picks){
 const n=picks.length,N=1<<n,states=Array.from({length:N},(_,m)=>m),size=states.map(m=>m.toString(2).split('1').length-1);
 const probabilities=states.map(m=>picks.reduce((v,p,i)=>v*((m>>i)&1?p.probability:1-p.probability),1));
 const odds=states.map(m=>picks.reduce((v,p,i)=>v*((m>>i)&1?p.odds:1),1));
 const best=[];
 for(const fixed of states){
 const f=size[fixed];if(f>3)continue;
 for(let k=1;k<=n-f;k++){
 const lines=states.filter(m=>(m&fixed)===fixed&&size[m]===k+f);
 let win=0,loss=0,mean=0,low=[Infinity,Infinity,Infinity],high=[0,0,0];
 for(const m of states){
 let pay=0;for(const l of lines)if((l&m)===l)pay+=odds[l]/lines.length;
 if(pay>1+1e-10)win+=probabilities[m];if(!pay)loss+=probabilities[m];mean+=pay*probabilities[m];
 let misses=n-size[m];if(misses<=2){low[misses]=Math.min(low[misses],pay);high[misses]=Math.max(high[misses],pay)}
 }
 const x={f,k,fixed,win,loss,mean,low,high,count:lines.length};
 if(!best[f]||win>best[f].win+1e-10||(Math.abs(win-best[f].win)<1e-10&&loss<best[f].loss))best[f]=x;
 }}
 return best.sort((a,b)=>b.win-a.win||a.loss-b.loss)
}

const fs=require('fs'), read=name=>JSON.parse(fs.readFileSync(name,'utf8'));
const local=ms=>new Date(ms).toLocaleDateString('sv-SE',{timeZone:'Europe/Belgrade'});
function daily(matches,live,entries,now){
 const day=local(now),iso=new Date(now).toISOString();
 if(entries[day]||Number(new Date(now).toLocaleString('en-GB',{hour:'2-digit',timeZone:'Europe/Belgrade'}))<8)return;
 const used=new Set(),past=[];
 for(const ticket of Object.values(entries)){
 for(const p of ticket.picks){
 if(used.has(p.id))continue;
 used.add(p.id);
 const m=matches[p.id];
 if(m?.result_source!=='https://www.football-data.org/'||!m.actual_score||m.kickoff!==p.kickoff||Date.parse(p.kickoff)>=now||!(Date.parse(ticket.created_at)<Date.parse(p.kickoff)))continue;
 const [a,b]=m.actual_score;
 past.push([p.probability,Number(p.outcome===(a>b?'1':a<b?'2':'X'))])
 }}
 const picks=[];
 for(const [id,row] of Object.entries(live)){
 const m=matches[id],f=m?.last_forecast,t=Date.parse(row.kickoff);
 if(!f||used.has(id)||!row.odds||row.kickoff!==m.kickoff||local(t)!==day||t<now+3600000||!(Date.parse(row.at)<=now&&Date.parse(row.at)>now-3600000)||!(Date.parse(f.generated_at)<=now&&Date.parse(f.data_through)>now-7*86400000))continue;
 if(!Array.isArray(f.expected_goals)||f.expected_goals.length!==2||!f.expected_goals.every(x=>Number.isFinite(x)&&x>0&&x<10))continue;
 const dist=x=>{let a=[Math.exp(-x)];for(let i=1;i<32;i++)a.push(a[i-1]*x/i);return a};
 const [h,a]=f.expected_goals.map(dist),pr={'1':0,'X':0,'2':0};
 h.forEach((v,i)=>a.forEach((u,j)=>pr[i>j?'1':i<j?'2':'X']+=v*u));
 const outcome=Object.keys(pr).sort((x,y)=>pr[y]-pr[x])[0],odds=row.odds[outcome];
 if(!(odds>1&&odds<=100))continue;
 const raw=pr[outcome],bin=past.filter(([p])=>Math.floor(p*10)===Math.floor(raw*10));
 const probability=bin.length>=100?(raw*100+bin.reduce((s,x)=>s+x[1],0))/(100+bin.length):raw;
 if(probability*odds<=1)continue;
 picks.push({id,match:m.home+' – '+m.away,kickoff:m.kickoff,outcome,probability,raw,odds,forecast_at:f.generated_at,provider:row.provider,checked:row.at})
 }
 picks.sort((a,b)=>b.probability-a.probability);picks.splice(7);
 if(picks.length<4)return;
 const x=compareSystems(picks)[0];
 picks.forEach((p,i)=>p.fixed=!!(x.fixed>>i&1));
 return {date:day,created_at:iso,odds_checked_at:picks.map(p=>p.checked).sort()[0],odds_source:'ESPN · '+[...new Set(picks.map(p=>p.provider))].join(', '),odds_source_url:'https://www.espn.com/soccer/',model:'TRAG-sim-v1',example_stake_rsd:0,system:{fixed:x.f,pool:picks.length-x.f,required:x.k},picks}
}
if(require.main===module){
 const path='sportski-predlog-dana.json',a=read(path);
 const t=daily(read('sportski-prognoze.json').matches,read('sportski-live.json'),a.entries,Date.now());
 if(t){a.entries[t.date]=t;fs.writeFileSync(path,JSON.stringify(a,null,2)+'\n');console.log('Simulation saved',t.date)}
 else console.log('Existing ticket, before 08:00 or insufficient fresh data')
}
module.exports=daily;
