import json,urllib.request,concurrent.futures,pathlib
base='https://raw.githubusercontent.com/openfootball/football.json/master/'
p=pathlib.Path('data');p.mkdir(exist_ok=True)
tasks=[(y,l) for y in range(2018,2027) for l in ['en.1','de.1','es.1','it.1','fr.1']]
def get(t):
 y,l=t; f=p/f'{y}-{l}.json'
 try:
  with urllib.request.urlopen(base+f'{y}-{str(y+1)[-2:]}/{l}.json',timeout=20) as r: d=json.load(r)
  assert isinstance(d['matches'],list)
  f.write_text(json.dumps(d));return y,l,len(d['matches'])
 except Exception as e:return y,l,str(e)
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
 for r in ex.map(get,tasks):print(r,flush=True)
