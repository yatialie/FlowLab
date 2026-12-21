"""Download and checksum complete public gameplay recordings via their Internet Archive metadata."""
from pathlib import Path
import requests,json,time,os,sys,zlib,hashlib,threading,concurrent.futures as cf
from urllib.parse import quote
from record import sha,probe,ROOT as R
D=R/'Sources'
def get(n,label):
 if n!='outlast':raise ValueError(n)
 endpoint='https://archive.org/metadata/TOT-Program1-DC'
 response=requests.get(endpoint,timeout=55);response.raise_for_status();meta=response.json()
 assert meta['metadata']['identifier']=='TOT-Program1-DC'
 assert meta['metadata']['creator']=='Danish Craft' and meta['metadata']['licenseurl']=='https://creativecommons.org/licenses/by/4.0/'
 item=meta['metadata']
 af=[x for x in meta['files'] if x['name'].lower().endswith(('.mp4','.mkv','.webm')) and int(x.get('height','0'))>=1080]
 src=next(q for q in af if q['name']=='Release The Prisoners (Program 1).mp4' and q['source']=='original');name=src['name'];size=int(src['size'])
 assert size<5200000000
 urls=['https://archive.org/download/'+item['identifier']+'/'+quote(name)]+['https://'+meta[t]+meta['dir']+'/'+quote(name)for t in ('d1','d2')if meta.get(t) and meta.get('dir')]
 out=D/(label+Path(name).suffix);partial=D/(label+'.part');journal=D/(label+'.ranges.json')
 print('SOURCE',item['title'],name,size,flush=True)
 if not out.exists():
  lock=threading.Lock()
  step=8*1024**2;count=(size+step-1)//step
  new_partial=not partial.exists()
  if new_partial:
   with partial.open('xb')as f:f.truncate(size)
  done=set(json.loads(journal.read_text()))if journal.exists() and not new_partial else set()
  def work(i):
   a=i*step;b=min(size,a+step)-1
   for retry in range(8):
    try:
     url=urls[(i+retry)%len(urls)]
     with requests.get(url,headers={'Range':f'bytes={a}-{b}'},timeout=(18,63),stream=True)as res:
      if res.status_code!=206 or not res.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):raise ValueError(str(res.status_code))
      buf=res.content;assert len(buf)==b-a+1
     with lock:
      with partial.open('r+b') as f:f.seek(a);f.write(buf)
      done.add(i);journal.write_text(json.dumps(sorted(done)))
      if len(done)%10==0:print(len(done),count,flush=True)
     return
    except Exception as e:
     if retry in (2,6):print('retry',i,str(e)[:75],flush=True)
     time.sleep((retry+1)*.35)
   raise IOError(str(i))
  with cf.ThreadPoolExecutor(4)as ex:list(ex.map(work,[i for i in range(count)if i not in done]))
 file=out if out.exists()else partial
 checksum=0
 with file.open('rb')as fin:
  for chunk in iter(lambda:fin.read(2**20),b''):checksum=zlib.crc32(chunk,checksum)
 assert file.stat().st_size==size and '%08x'%checksum==src['crc32']
 if file==partial:file.replace(out)
 data=dict(item=item['identifier'],source='https://archive.org/details/'+item['identifier'],title=item['title'],credit=item.get('creator'),license=item.get('licenseurl'),bytes=size,crc32=src['crc32'],sha256=sha(out),media=probe(out),filename=name)
 (D/(label+'-verified.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
 print('SOURCE VERIFIED',data,flush=True)
if __name__=='__main__':get(*sys.argv[1:])