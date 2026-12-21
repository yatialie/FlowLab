"""Public archival gameplay input. Fetch contiguous pieces of the original via Range."""
import requests,concurrent.futures as cf,sys,json,time
from pathlib import Path
from urllib.parse import quote
R=Path(__file__).resolve().parents[1];D=R/'Data';S=D/'Reel';S.mkdir(exist_ok=True)
def download(prefix,chunks):
 d=json.loads(next(D.glob(prefix+'*.json')).read_bytes());f=next(x for x in d['files'] if x['name'].endswith('.mkv'))
 n=int(f['size']);filename=quote(f['name'])
 urls=['https://archive.org/download/'+d['metadata']['identifier']+'/'+filename,'https://'+d['d1']+d['dir']+'/'+filename]
 print('Source',d['metadata']['creator'],urls[0],n,flush=True)
 def fetch(i):
  step=8*1024**2;a=i*step;b=min(n,(i+1)*step)-1;p=S/(prefix+'-%04d.blk'%i)
  if a>=n:return
  if p.exists() and p.stat().st_size==b-a+1:return p
  for j in range(5):
   try:
    with requests.get(urls[j%2],headers={'Range':'bytes=%d-%d'%(a,b)},timeout=(22,70),stream=True) as r:
     if r.status_code!=206 or not r.headers.get('content-range','').startswith(f'bytes {a}-{b}/'):
      print('bad response',i,r.status_code,r.headers.get('Content-Range',''),flush=True);continue
     block=r.content
     if len(block)!=b-a+1:raise IOError(str(len(block)))
     p.write_bytes(block);print('MB',i,round(len(block)/1e6,1),flush=True);return p
   except Exception as ex:print('retry',i,str(ex)[:125])
   time.sleep(1+j*.75)
  raise IOError(str(i))
 with cf.ThreadPoolExecutor(4) as pool:
  fs=[pool.submit(fetch,i) for i in range(chunks)]
  with (D/(prefix+'.mkv')).open('wb') as movie:
   for i,f in enumerate(fs):
    p=f.result()
    if p is not None:movie.write(p.read_bytes());movie.flush()
 print('OK',chunks)
if __name__=='__main__':download(sys.argv[1],int(sys.argv[2]))