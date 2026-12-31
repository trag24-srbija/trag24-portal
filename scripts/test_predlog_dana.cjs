const fs=require('fs'), vm=require('vm'), assert=require('assert/strict');
const path=require('path');
const root=path.resolve(__dirname,'..');
const data=JSON.parse(fs.readFileSync(path.join(root,'sportski-predlog-dana.json'))).entries['2026-12-30'];
const cutoff=Math.min(...data.picks.map(p=>Date.parse(p.kickoff)));
function setup(file,now){
 let clock=now, timer, listener, copied, shared;
 class FakeDate extends Date{static now(){return clock}}
 class Element{constructor(tag){this.tagName=tag;this.children=[];this.textContent='';this.hidden=true}append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}setAttribute(k,v){this[k]=v}select(){}}
 const nodes=Object.fromEntries(['ticket','share','share-status','archive-nav','archive-banner'].map(x=>[x,new Element(x)]));
 const document={getElementById:x=>nodes[x],createElement:x=>new Element(x),addEventListener:(event,fn)=>{assert.equal(event,'visibilitychange');listener=fn}};
 const navigator={clipboard:{writeText:async s=>{copied=s}}};
 const ctx=vm.createContext({Date:FakeDate,Intl,URLSearchParams,document,navigator,setTimeout:(fn,delay)=>{timer={fn,delay}},console,location:{search:'?datum=2026-12-30'},fetch:async()=>({ok:true,json:async()=>({version:1,entries:{[data.date]:data}})})});
 let src=fs.readFileSync(path.join(root,'sportski-predlog-dana.html'),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1].replace(/load\(\);\s*$/,'globalThis.test={validTicket,systemStats,makeShareText,render,load,sharePayload,isClosed,ticketResult,ticketFormat}');
 vm.runInContext(src,ctx);
 return {ctx,nodes,navigator,setNow:v=>{clock=v},getTimer:()=>timer,refresh:()=>listener(),getCopied:()=>copied};
}
(async()=>{
 const a=setup('fixed.html',cutoff-1);let s=a.ctx.test.systemStats(data);
 assert(a.ctx.test.validTicket(data,data.date,cutoff-1));
 assert.equal(s.count,10);assert(Math.round(s.expectedGross)===6948);assert.equal(Math.round(s.expectedNet),-3052);assert.equal(Math.round(10000*(1-s.winProbability))/100,87.06);
 await a.ctx.test.load();assert.equal(a.nodes.share.hidden,false);assert.match(a.nodes.share.textContent,/Podeli tiket/);assert.equal(a.getTimer().delay,1);
 await a.nodes.share.onclick();assert(a.getCopied().includes(data.picks[0].match));assert(a.getCopied().includes('?datum=2026-12-30'));
 a.setNow(cutoff);a.getTimer().fn();assert.match(a.nodes.share.textContent,/Podeli arhivu/);assert.match(a.nodes.ticket.children[0].children[1].textContent,/arhivski/);
 await a.nodes.share.onclick();assert(!a.getCopied().includes(data.picks[0].match));assert.match(a.getCopied(),/Arhivski statistički pregled 30.12.2026/);assert.match(a.nodes['share-status'].textContent,/arhive/);
 let native; a.navigator.share=async payload=>{native=payload};await a.nodes.share.onclick();assert.match(native.title,/Arhivski/);assert(!native.text.includes('FIKS:'));assert(native.url.endsWith('2026-12-30'));
 const b=setup('fixed.html',cutoff-1);await b.ctx.test.load();b.setNow(cutoff+1);await b.nodes.share.onclick();assert.match(b.getCopied(),/Arhivski/);assert(!b.getCopied().includes('FIKS:'));
 const c=setup('fixed.html',cutoff-1);await c.ctx.test.load();c.navigator.share=async()=>{c.setNow(cutoff);throw new Error('unsupported')};await c.nodes.share.onclick();assert.match(c.getCopied(),/Arhivski/);
 const e=setup('fixed.html',cutoff-1);await e.ctx.test.load();e.setNow(cutoff);e.refresh();assert.match(e.nodes.share.textContent,/arhivu/);
 const f=setup('fixed.html',cutoff);await f.ctx.test.load();assert.equal(f.getTimer(),undefined);assert.match(f.nodes.share.textContent,/arhivu/);f.navigator.clipboard.writeText=async()=>{throw Error('unsupported')};await f.nodes.share.onclick();assert.match(f.nodes['share-status'].children[1].value,/Arhivski/);assert(!f.nodes['share-status'].children[1].value.includes('FIKS:'));
 for(const [size,fix,pool,required,count] of [[4,1,3,2,3],[5,2,3,2,3],[6,2,4,2,6],[7,2,5,3,10]]){
  const d=JSON.parse(JSON.stringify(data));d.picks=d.picks.slice(0,size).map((p,i)=>({...p,fixed:i<fix,odds:2,probability:0.5}));d.system={fixed:fix,pool,required};
  const t=a.ctx.test;t.validTicket(d,d.date,cutoff-1);assert(t.validTicket(d,d.date,cutoff-1));
  const s=t.systemStats(d);assert.equal(s.count,count);assert(Math.abs(s.winProbability-Math.pow(.5,fix)*Array.from({length:1<<pool},(_,i)=>i.toString(2).split('1').length-1).filter(n=>n>=required).length/Math.pow(2,pool))<1e-10);
  assert.equal(s.returns[pool][0],10000*Math.pow(2,fix+required));
  const archive={matches:Object.fromEntries(d.picks.map(p=>[p.id,{kickoff:p.kickoff,result_source:'https://www.football-data.org/',actual_score:p.outcome==='1'?[1,0]:p.outcome==='2'?[0,1]:[1,1]}]))};
  const z=setup('fixed.html',Math.max(...d.picks.map(p=>Date.parse(p.kickoff)))+1),r=z.ctx.test.ticketResult(d,archive);assert(r.passed);assert.equal(r.gross,10000*Math.pow(2,fix+required));assert.equal(r.known,size);
  z.ctx.test.render(d,archive);assert.match(z.nodes.ticket.children[0].children[0].textContent,new RegExp(required+'/'+pool));
  const w=JSON.parse(JSON.stringify(d));w.system.required=1;assert(!t.validTicket(w,w.date,cutoff-1));
 }
 console.log('PASS: all four adaptive formats, payouts, probabilities and archive rendering');
 console.log('PASS: archive sharing regression checks; before/exact/after kickoff, timer, visibility, native, clipboard and textarea fallback; actual snapshot expected gross',s.expectedGross,'net',s.expectedNet);
})().catch(e=>{console.error(e);process.exitCode=1});
