const fs=require('fs'),vm=require('vm'),assert=require('assert')
const html=fs.readFileSync('index.html','utf8')
const a=html.indexOf('function insiderOutcomeProbabilities('),b=html.indexOf('function insiderRiskSignals(')
assert(a>=0&&b>a)
class El{constructor(tag){this.tag=tag;this.children=[];this.textContent='';this.className='';}append(...x){this.children.push(...x)}}
const ctx=vm.createContext({document:{createElement:t=>new El(t)},Date,Math,Number,Array,Object,console,insiderForecastArchive:{}})
vm.runInContext(html.slice(a,b),ctx)
for(const [g,rho] of [[[1.58,1.16],-.02836469834157168],[[1.27,1.81],-.02836469834157168],[[.1,.1],0],[[8,8],-.04],[[20,1],0],[[0,0],0],[[1.5,1.5],-.02]]){
 const p=ctx.insiderOutcomeProbabilities(g,[0,0],rho),f=ctx.insiderMatchFlow(g,rho)
 assert(f&&f.timeline.length===6)
 assert(Math.abs(f.first.reduce((n,x)=>n+x,0)-1)<1e-10)
 for(const row of f.timeline){
  assert(Math.abs(row.outcomes.reduce((n,x)=>n+x,0)-1)<1e-10)
  assert(row.outcomes.every(x=>x>=0&&x<=1))
  assert(row.scoreProbability>=0&&row.scoreProbability<=1)
 }
 for(let i=0;i<3;i++)assert(Math.abs(f.timeline[5].outcomes[i]-p.outcomes[i])<1e-10)
 assert.equal(f.timeline[5].score.join(':'),p.topScores[0].score.join(':'))
 assert(Math.abs(f.timeline[5].scoreProbability-p.topScores[0].probability)<1e-10)
 assert(Math.abs(f.first[2]-p.scoreProbability)<1e-10)
 const panel=new El('main');ctx.addInsiderMatchFlow(panel,{expected_goals:g},rho);assert.equal(panel.children.length,1)
 console.log(g,rho,'OK')
}
assert.equal(ctx.insiderMatchFlow([-1,2]),null)
assert.equal(ctx.insiderMatchFlow([1,2],1),null)
const k=new Date(Date.now()+3600000).toISOString(),past=new Date(Date.now()-3600000).toISOString(),future=new Date(Date.now()+1800000).toISOString(),match={id:'a',home:'Home',away:'Away',kickoff:k}
const fact={player:'Test',team:'Home',role:'Napadač',availability:'Nepotvrđen',assessment:'Provera',source_url:'https://club.example',source_published_at:past,metrics:[{label:'Golovi',value:3}]}
ctx.insiderForecastArchive.a={...match,player_context:{version:1,checked_at:past,players:[fact,{...fact,player:'bad',source_published_at:future},{...fact,player:'bad2',team:'Other'},{...fact,player:'bad3',source_url:'javascript:alert(1)'}]}}
assert.equal(ctx.insiderPlayerContext(match).length,1)
assert.equal(ctx.insiderPlayerContext({...match,home:'Other'}),null)
const panel=new El('main');ctx.addInsiderPlayers(panel,ctx.insiderPlayerContext(match));assert.equal(panel.children.length,1)
console.log('10 scenario/validation checks passed')
