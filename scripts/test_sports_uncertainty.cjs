const fs=require('fs'),assert=require('assert'),vm=require('vm');
const h=fs.readFileSync('index.html','utf8');
class El{constructor(tag){this.tag=tag;this.children=[];this.className='';this.textContent='';this.hidden=false;this.style={};this.dataset={};this.classList={add:n=>this.className+=' '+n};} append(...x){this.children.push(...x)} find(cls){return this.all(cls)[0]} all(cls){return [...(this.className.split(' ').includes(cls)?[this]:[]),...this.children.flatMap(x=>x instanceof El?x.all(cls):[])]}}
const document={createElement:n=>new El(n),createTextNode:s=>s};
const context=vm.createContext({document,Date,Math,Number,Array,Object,console,addForecastParameterSummary(){},addInsiderRisk(){},addInsiderFactors(){}});
vm.runInContext(h.slice(h.indexOf('function insiderOutcomeProbabilities('),h.indexOf('function insiderRiskSignals'))+h.slice(h.indexOf('function addInsiderBrief('),h.indexOf('function addInsiderSources(')),context);
const records=JSON.parse(fs.readFileSync('sportski-prognoze.json')).matches, journal=JSON.parse(fs.readFileSync('sportski-ucenje.json')).journal;
function render(f,kick,mins=30,confirmed=false){
 const orig=Date.now;Date.now=()=>Date.parse(kick)-mins*60000;
 const card=new El('main');
 context.addInsiderBrief(card,{statements:[],information:confirmed?[{kind:'lineup_confirmed',summary:'Confirmed',source_url:'https://club.example',source_published_at:new Date(Date.parse(kick)-50*60000).toISOString()}]:[],kickoff:kick,forecast:f},{'https://club.example':'Club'});
 Date.now=orig;return card;
}
let n=0;
for(const [mid,j] of Object.entries(journal)){
 if(!j.official_history)continue;
 const f=records[mid].last_forecast,k=records[mid].kickoff,card=render(f,k);
 assert.equal(card.find('forecast-confidence').textContent.includes('NEMA JASNOG FAVORITA'),Math.max(...j.outcome_probabilities)<.5);
 assert.equal(card.all('forecast-confidence')[1].hidden,false);
 const p=context.insiderOutcomeProbabilities(f.expected_goals,f.score,f.score_correlation||0);
 assert(Math.abs(p.outcomes.reduce((a,b)=>a+b,0)-1)<1e-10);
 const g=card.find('insider-top-scores').find('forecast-context');
 if(g)for(const x of p.topScores)assert(g.textContent.includes(x.score.join(' : ')));
 console.log(j.home,j.away,card.find('forecast-confidence').textContent);n++;
}
const m=Object.entries(journal).find(([k,v])=>v.official_history)[0],x=records[m];
for(const [mins,confirmed,hidden] of [[30,true,true],[100,false,true],[-1,false,true],[75,false,false]]){
 assert.equal(render(x.last_forecast,x.kickoff,mins,confirmed).all('forecast-confidence')[1].hidden,hidden);n++;
}
console.log(n+' DOM scenarios passed');
