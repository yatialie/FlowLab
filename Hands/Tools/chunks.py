import requests,concurrent.futures as cf,os,hashlib,time,json
from pathlib import Path
md=json.load(open('Source/fah.json'));W=Path('weights/fah-s');n=1037048139
url='https://huggingface.co/noahcao/FAH/resolve/'+md['sha']+'/fah-s/model.pt'
def get(i):
 p=W/('part%03d'%i);s=16*1024**2
 a=i*s;b=min(a+s,n)-1
 for j in range(10):
  if p.is_file() and p.stat().st_size==b-a+1:return p
  if (W/'model.pt').is_file():return None
  try:
   with requests.get(url+'?download=true&part='+str(i)+'&try='+str(j),headers={'Range':f'bytes={a}-{b}'},stream=True,timeout=(16,30)) as r:
    if r.status_code!=206:print(i,r.status_code,flush=True);time.sleep(2);continue
    d=r.content
    if len(d)==b-a+1:p.write_bytes(d);print('ok',i,flush=True);return p
  except Exception as e:print(i,str(e)[:78],flush=True)
 raise ValueError(i)
with cf.ThreadPoolExecutor(5) as e:q=list(e.map(get,range(1+(n-1)//(16*1024**2))))
if all(q):
 t=W/'complete.bin'
 with t.open('wb') as out:
  for p in q:out.write(p.read_bytes())
 assert hashlib.sha256(t.read_bytes()).hexdigest()=='f469c80356391c2993c58b4421ef3ee81c36549af932cffed1824a038147484c'
 os.replace(t,W/'model.pt')
 print('DONE')
