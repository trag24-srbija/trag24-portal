const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('sportski-predlog-dana.html','utf8'),data=JSON.parse(fs.readFileSync('sportski-predlog-dana.json','utf8')),d=data.entries['2026-12-30'];
class El{constructor(tag){this.tag=tag;this.children=[];this.hidden=true;this.textContent='';this.className=''}append(...v){this.children.push(...v)}replaceChildren(...v){this.children=v}select(){this.selected=true}}
const elements={ticket:new El('section'),share:new El('button'),'share-status':new El('div')};
let copied='',sharePayload=null;
const ctx=vm.createContext({console,Date,Math,Number,Array,Set,Object,Intl,URLSearchParams,document:{createElement:t=>new El(t),getElementById:id=>elements[id]},navigator:{clipboard:{writeText:async v=>{copied=v}}}});
let source=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace(/load\(\);\s*$/,'');
vm.runInContext(source,ctx);
assert.equal(vm.runInContext("belDate(new Date('2026-12-30T23:15:00Z'))",ctx),'2026-12-31');
assert(ctx.validTicket(d,'2026-12-30',Date.parse('2026-12-30T09:00:00Z')));
assert(!ctx.validTicket({...d,picks:[...d.picks.slice(0,6),d.picks[0]]},d.date,Date.now()));
assert(!ctx.validTicket({...d,picks:d.picks.slice(0,6)},d.date,Date.now()));
assert(!ctx.validTicket({...d,odds_checked_at:'2027-01-01T00:00:00Z'},d.date,Date.now()));
assert(!ctx.validTicket({...d,created_at:'2026-12-30T20:00:00Z'},d.date,Date.parse('2026-12-30T21:00:00Z')));
const s=ctx.systemStats(d);
assert.equal(s.count,10);assert.equal(s.unit,1000);assert(Math.abs(s.winProbability-.1293616)<1e-5);
assert.equal(Math.round(s.returns[3][0]),16235);assert.equal(Math.round(s.returns[3][1]),31228);assert.equal(Math.round(s.returns[4][0]),74722);assert.equal(Math.round(s.returns[4][1]),107037);assert.equal(Math.round(s.returns[5][0]),237901);
ctx.render(d);assert(!elements.share.hidden);assert.equal(elements.ticket.className,'ticket');
(async()=>{await elements.share.onclick();assert(copied.includes('https://www.trag24.rs/sportski-predlog-dana.html?datum=2026-12-30'));assert(copied.includes('Fulam – Arsenal 2'));assert(copied.includes('mogući gubitak celog uloga'));ctx.navigator.share=async payload=>{sharePayload=payload};await elements.share.onclick();assert(sharePayload.url.endsWith('?datum=2026-12-30'));assert.equal(sharePayload.title,'TRAG 24 · Predlog dana');console.log('21 data, payout, display & share checks passed')})().catch(e=>{console.error(e);process.exit(1)})
