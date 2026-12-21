from pathlib import Path
import json,requests,re,concurrent.futures as cf,zipfile,collections
R=Path(__file__).resolve().parents[1];B=R/'Bench';D=R/'Data'
def get(url,p,headers=None):
 for i in range(3):
  try:
   with requests.get(url,timeout=(15,70),stream=True,headers=headers) as a:
    if headers:assert a.status_code==206
    a.raise_for_status();p.write_bytes(a.content);return
  except Exception as ex:print('retry',p.name,str(ex)[:80],flush=True)
 raise RuntimeError(url)
def meta(item):
 p=D/(item+'.json')
 if not p.exists():get('https://archive.org/metadata/'+item,p)
 data=json.loads(p.read_bytes())
 print(item,data['metadata'].get('creator'),data['metadata'].get('licenseurl'),[(x['name'][:60],x.get('width'),x.get('height'),x.get('size'),x.get('length')) for x in data['files'] if x['name'].endswith(('.mp4','.mkv','.webm'))][:5],flush=True)
def tail(name):
 a=(B/(name+'.headers')).read_text()
 n=int(re.findall(r'Content-Length: (\d+)',a,flags=re.I)[-1])
 url='https://ml-site.cdn-apple.com/datasets/egodex/'+name+'.zip';p=B/(name+'.tail')
 if not p.exists():get(url,p,{'Range':f'bytes={n-38000000}-{n-1}'})
 print(name,len(p.read_bytes()),flush=True)
 z=zipfile.ZipFile(p);count=collections.Counter(x.filename.split('/')[1] for x in z.infolist() if x.filename.endswith('.mp4'))
 print(name,len(z.infolist()),count.most_common(16))
if __name__=='__main__':
 items=[q['identifier'] for q in json.loads((D/'alyx.json').read_text(encoding='utf8')) if q.get('licenseurl') and q['identifier'].startswith(('2020-03-23','2020-03-24','2020-03-26'))]+['videoplayback_20260712_0836']
 with cf.ThreadPoolExecutor(6) as pool:
  fs=[pool.submit(meta,it)for it in items]+[pool.submit(tail,it)for it in ('part1','extra')]
  for f in cf.as_completed(fs):
   if f.exception():print(str(f.exception())[:97])
