"""Collect public match context. Never place wagers or replace existing selections."""
import json, math, re, unicodedata, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

TZ=ZoneInfo('Europe/Belgrade')
LEAGUES={'Premijer liga':'eng.1','La Liga':'esp.1','Serija A':'ita.1'}
BASE='https://site.api.espn.com/apis/site/v2/sports/soccer/'
def fetch(url):
    try:
        with urllib.request.urlopen(url,timeout=6) as res:
            return json.load(res)
    except Exception as e:
        print('Unavailable',url.split('?')[0],type(e).__name__)
        return {}
def key(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
    return re.sub('[^a-z0-9]','',re.sub(r'\b(fc|afc|cf|ac|ssc|ss|as|rcd|acf)\b','',s))
def decimal(v):
    s=str(v).replace('−','-')
    if not re.fullmatch(r'[+-]?\d+',s):return None
    a=int(s)
    if abs(a)<100:return None
    return round(1+(a/100 if a>0 else 100/abs(a)),4)
def prices(o):
    ml=o.get('moneyline') or {}
    out={}
    for side,t in [('home','1'),('away','2'),('draw','X')]:
        v=(((ml.get(side) or {}).get('close') or {}).get('odds')
           or (o.get(side+'TeamOdds') or {}).get('moneyLine') or o.get(side+'MoneyLine'))
        q=decimal(v)
        if q and q<=100:out[t]=q
    return out
def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
@lru_cache(None)
def weather(city,country,hour):
    if not city:return None
    places=fetch('https://geocoding-api.open-meteo.com/v1/search?'+urllib.parse.urlencode(dict(name=city,countryCode=country,count=1))).get('results',[])
    if not places:return None
    p=places[0]
    if p.get('country_code')!=country:return None
    data=fetch('https://api.open-meteo.com/v1/forecast?'+urllib.parse.urlencode(dict(latitude=p['latitude'],longitude=p['longitude'],hourly='temperature_2m,precipitation,wind_speed_10m'))).get('hourly',{})
    if hour not in data.get('time',[]):return None
    i=data['time'].index(hour)
    return f"{city} · {data['temperature_2m'][i]} °C · {data['precipitation'][i]} mm · vetar {data['wind_speed_10m'][i]} km/h"
def collect(task):
    i,m,ev,now=task
    c=ev['competitions'][0]
    row=dict(at=now.isoformat(),kickoff=m['kickoff'],event=ev['id'])
    start=parse(m['kickoff'])
    data=fetch(BASE+LEAGUES[m['league']]+'/summary?event='+ev['id']) if start-now<timedelta(hours=3) else {}
    for o in (c.get('odds') or [])+(data.get('pickcenter') or []):
        q=prices(o)
        if len(q)==3:
            row.update(odds=q,provider=(o.get('provider') or {}).get('name','ESPN'))
            break
    venue=(data.get('gameInfo') or {}).get('venue') or c.get('venue') or {}
    city=(venue.get('address') or {}).get('city')
    row['weather']=weather(city,{'eng':'GB','esp':'ES','ita':'IT'}[LEAGUES[m['league']][:3]],start.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:00'))
    row['officials']=[x.get('displayName') for x in data.get('gameInfo',{}).get('officials',[]) if x.get('displayName')]
    row['teams']=[]
    for team in data.get('rosters',[]):
        names=lambda starter:[x['athlete']['displayName'] for x in team.get('roster',[]) if x.get('starter') is starter and x.get('athlete',{}).get('displayName')]
        if len(names(True))==11:
            row['teams'].append(dict(name=team['team']['displayName'],xi=names(True),bench=names(False)))
    return i,row
def safe(task):
    try:return collect(task)
    except Exception as e:print(task[0],type(e).__name__)
def run():
    now=datetime.now(timezone.utc)
    path=Path('sportski-live.json')
    old=json.loads(path.read_text()) if path.exists() else {}
    archive=json.loads(Path('sportski-prognoze.json').read_text())
    fixtures=archive['fixture_schedule']['fixtures']
    tasks=[]
    for league,code in LEAGUES.items():
        dates=now.strftime('%Y%m%d')+'-'+(now+timedelta(days=2)).strftime('%Y%m%d')
        events=fetch(BASE+code+'/scoreboard?dates='+dates+'&limit=100').get('events',[])
        for ev in events:
            if ev.get('status',{}).get('type',{}).get('state')!='pre':continue
            start=parse(ev['date'])
            if not now<start<now+timedelta(hours=50):continue
            teams={x['homeAway']:x['team'] for x in ev['competitions'][0]['competitors']}
            for i,m in archive['matches'].items():
                if m['league']!=league or parse(m['kickoff'])!=start:continue
                fx=next((f for f in fixtures if f['home']==m['home'] and f['away']==m['away'] and parse(f['kickoff'])==start),{})
                if all({key(teams[s].get(k)) for k in ['displayName','shortDisplayName','name']}&({key(m[s]),*map(key,fx.get(s+'_keys',[]))}-{''}) for s in ('home','away')):
                    tasks.append((i,m,ev,now))
    with ThreadPoolExecutor(4) as pool:
        for result in pool.map(safe,tasks):
            if not result:continue
            i,row=result
            prev=old.get(i,{})
            hist=prev.get('history',[]) if prev.get('kickoff')==row['kickoff'] else []
            if row.get('odds'):hist.append({k:row[k] for k in ('at','odds','provider')})
            old[i]=dict(row,history=hist[-120:])
    print('Matched',len(tasks),'fixtures')
    path.write_text(json.dumps(old,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
