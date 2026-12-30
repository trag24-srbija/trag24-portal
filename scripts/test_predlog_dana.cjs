const fs=require('fs'), vm=require('vm'), assert=require('assert/strict');
const path=require('path');
const root=path.resolve(__dirname,'..');
const data=JSON.parse(fs.readFileSync(path.join(root,'sportski-predlog-dana.json'))).entries['2026-12-30'];
const cutoff=Math.min(...data.picks.map(p=>Date.parse(p.kickoff)));
function setup(file,now){
 let clock=now, timer, listener, copied, shared;
 class FakeDate extends Date{static now(){return clock}}
 class Element{constructor(tag){this.tagName=tag;this.children=[];this.textContent='';this.hidden=true}append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}select(){}}
 const nodes=Object.fromEntries(['ticket','share','share-status'].map(x=>[x,new Element(x)]));
 const document={getElementById:x=>nodes[x],createElement:x=>new Element(x),addEventListener:(event,fn)=>{assert.equal(event,'visibilitychange');listener=fn}};
 const navigator={clipboard:{writeText:async s=>{copied=s}}};
 const ctx=vm.createContext({Date:FakeDate,Intl,URLSearchParams,document,navigator,setTimeout:(fn,delay)=>{timer={fn,delay}},console,location:{search:'?datum=2026-12-30'},fetch:async()=>({ok:true,json:async()=>({version:1,entries:{[data.date]:data}})})});
 let src=fs.readFileSync(path.join(root,'sportski-predlog-dana.html'),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1].replace(/load\(\);\s*$/,'globalThis.test={validTicket,systemStats,makeShareText,render,load,sharePayload,isClosed}');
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
 console.log('PASS: archive sharing regression checks; before/exact/after kickoff, timer, visibility, native, clipboard and textarea fallback; actual snapshot expected gross',s.expectedGross,'net',s.expectedNet);
})().catch(e=>{console.error(e);process.exitCode=1});
