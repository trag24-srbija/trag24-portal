"""Optional reader archive in a generated Pages directory only."""
from collections import defaultdict
from datetime import datetime
from html import escape
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

ROOT = 'https://www.trag24.rs'
ARCH = '/arhiva-analiza/'
ZONE = ZoneInfo('Europe/Belgrade')
LIMIT = 3_000_000
PAGE = 30
ID = re.compile(r'ai-[0-9a-f]{16}\Z')
# Don't repeat potentially sensitive headlines in the archive. Current articles are untouched.
DETAILS = re.compile(r'pucnj|ubist|ubijen|masakr|teroriz|eksploz|napad|nasilj|mal[oо]let|kidnap|silovan|\bstradal|пуцњ|убис|убиј|масакр|терор|експлоз|напад|насиљ|малолет|киднап|силован|страдал', re.I)
MONTHS = ['januar','februar','mart','april','maj','jun','jul','avgust','septembar','oktobar','novembar','decembar']
SELECTION = (
 ('standard-plate-i-cene.html','Da li su plate pretekle cene u Srbiji?'),
 ('standard-pijacna-korpa.html','Ista pijačna korpa u tri grada'),
 ('standard-racun-za-struju.html','Kako uporediti potrošnju sa dva računa za struju'),
 ('kompas-cena-po-kilogramu.html','Koje je pakovanje stvarno jeftinije?'),
)
class Meta(HTMLParser):
 def __init__(self, path):
  super().__init__(); self.urls=[]; self.noindex=False
  self.feed(path.read_text(encoding='utf-8'))
 def handle_starttag(self, tag, attrs):
  a={k:(v or '') for k,v in attrs}
  if tag=='link' and 'canonical' in a.get('rel','').lower().split():self.urls.append(a.get('href'))
  if tag=='meta' and a.get('name','').lower() in ('robots','googlebot'):
   self.noindex |= 'noindex' in a.get('content','').lower()

def available(p, url):
 if not p.is_file() or p.is_symlink(): return False
 m=Meta(p)
 return not m.noindex and m.urls==[ROOT+url]

def a(url,label):
 return f'<a href="{escape(url,quote=True)}">{escape(label)}</a>'

def date_for(x):
 try:
  dt=datetime.fromisoformat(x.get('objavljeno_u') or x.get('datum') or '')
  return dt.astimezone(ZONE) if dt.tzinfo else dt.replace(tzinfo=ZONE)
 except (TypeError, ValueError):return None

def layout(path,title,body):
 style='''*{box-sizing:border-box}body{margin:0;background:#f5f3ef;color:#132136;font:16px/1.6 system-ui,sans-serif}header{background:#101d30;border-bottom:3px solid #b92336;padding:13px 0}header a{color:#fff}main,header div{max-width:860px;width:calc(100% - 32px);margin:auto}main{padding:23px 0 45px}h1,h2{font-family:Georgia,serif;line-height:1.15}h1{font-size:clamp(2rem,6vw,3.4rem)}section{background:white;border:1px solid #dadfe6;border-radius:14px;padding:16px 22px;margin:18px 0}a{color:#8b1a2c}a:focus-visible{outline:3px solid #bd6600;outline-offset:3px}li{margin:.55em 0;overflow-wrap:anywhere}time{color:#47566a;font-size:.88rem}nav{display:flex;gap:16px;flex-wrap:wrap;margin:16px 0}'''
 return (f'<!doctype html><html lang="sr-Latn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
  f'<meta name="robots" content="noindex,follow"><link rel="canonical" href="{ROOT}{path}"><title>{escape(title)} | TRAG 24</title><style>{style}</style></head>'
  f'<body><header><div>{a("/","TRAG 24")} · {a("/analize.html","Nazad na Analize")}</div></header><main><h1>{escape(title)}</h1>{body}</main></body></html>')

def publish_archive(out, public_rows, available_bytes):
 # On failure do not expose a broken index and do not modify the existing Analize hub.
 hub=out/'analize.html'; old=hub.read_text(encoding='utf-8')
 anchor='<a class="weather-link" href="./vreme.html">'
 dest=out/'arhiva-analiza'
 if dest.exists() or old.count(anchor)!=1 or 'id="analize-mesecna-arhiva"' in old:return None
 grouped=defaultdict(list); used=set()
 for r in public_rows:
  if not isinstance(r,dict) or r.get('status')!='objavljeno':continue
  id=r.get('id'); title=r.get('naslov'); dt=date_for(r); rubric=r.get('kategorija')
  if not isinstance(title,str) or not title.strip() or not isinstance(id,str) or not ID.fullmatch(id) or id in used or dt is None:continue
  if rubric=='Hronika' or DETAILS.search(title):continue
  url='/analiza/'+id+'.html'
  if not available(out/url[1:],url):continue
  used.add(id); grouped[dt.strftime('%Y-%m')].append((dt,title,url))
 if not grouped:return None
 links=[]
 for month in sorted(grouped,reverse=True):
  y,m=month.split('-'); label=f'{MONTHS[int(m)-1].capitalize()} {y}.'
  links.append('<li>'+a(ARCH+month+'/1.html',label)+f' · {len(grouped[month])}</li>')
 selection=[]
 for fn,title in SELECTION:
  if available(out/fn,'/'+fn):selection.append('<li>'+a('/'+fn,title)+'</li>')
 body='<p>Pregled ranije objavljenih analiza sa trajnim adresama. Za aktuelne vesti i sve rubrike otvorite glavni pregled Analiza. Arhivski tekst prikazuje stanje na datum objave.</p>'
 if selection:body+='<section><h2>Izabrano iz Kompasa</h2><ul>'+''.join(selection)+'</ul></section>'
 body+='<section><h2>Po mesecima</h2><ul>'+''.join(links)+'</ul></section>'
 generated={'index.html':layout(ARCH,'Arhiva Analiza',body)}
 for month,items in grouped.items():
  items.sort(key=lambda r:(r[0],r[2]),reverse=True)
  pages=(len(items)+PAGE-1)//PAGE
  y,m=month.split('-'); label=f'{MONTHS[int(m)-1].capitalize()} {y}.'
  for ix in range(1,pages+1):
   path=ARCH+f'{month}/{ix}.html'
   one=['<li><time datetime="'+dt.isoformat()+'">'+dt.strftime('%d.%m.%Y. %H:%M')+'</time><br>'+a(url,t)+'</li>' for dt,t,url in items[(ix-1)*PAGE:ix*PAGE]]
   nav=a(ARCH,'Svi meseci')
   if ix>1:nav+=a(ARCH+f'{month}/{ix-1}.html','← Prethodna')
   if ix<pages:nav+=a(ARCH+f'{month}/{ix+1}.html','Sledeća →')
   chunk='<nav aria-label="Strane arhive">'+nav+f'<span>Strana {ix} od {pages}</span></nav>'
   generated[path[len(ARCH):]]=layout(path,'Arhiva Analiza · '+label,chunk+'<section><ol start="'+str((ix-1)*PAGE+1)+'">'+''.join(one)+'</ol></section>'+chunk)
 new=old.replace(anchor,'<a id="analize-mesecna-arhiva" class="weather-link" href="'+ARCH+'">Arhiva Analiza po mesecima →</a>\n'+anchor,1)
 addition=sum(len(x.encode('utf-8')) for x in generated.values())+len(new.encode('utf-8'))-len(old.encode('utf-8'))
 if addition>LIMIT or addition+len(generated)*1024>=available_bytes:return None
 with TemporaryDirectory(dir=out.parent,prefix='.analize-archive-') as tmp:
  w=Path(tmp)
  staged=w/'arhiva'
  for rel, page in generated.items():
   dst=staged/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_text(page,encoding='utf-8')
  newhub=w/'analize.html';newhub.write_text(new,encoding='utf-8')
  os.replace(staged,dest)
  try:os.replace(newhub,hub)
  except OSError:
   shutil.rmtree(dest,ignore_errors=True)
   raise
 return len(used),len(generated),addition
