"""Cache the public archival movie. Query head and index blocks first for local seeking."""
from pathlib import Path
import sys,json,subprocess as sp,requests,time,concurrent.futures as cf,os,math
from urllib.parse import quote
D=Path(__file__).resolve().parents[1]/'Data'
item='boneworks-2';meta=json.loads((D/(item+'.json')).read_bytes())
def video(number,version):
 name='Boneworks '+str(number)+('.ia' if version=='preview' else '')+'.mp4'
 f=next(x for x in meta['files'] if x['name']==name)
 url='https://archive.org/download/'+item+'/'+quote(name)
 urls=[url,'https://'+meta['d1']+meta['dir']+'/'+quote(name)]
 n=int(f['size']);step=8388608;count=math.ceil(n/step)
 out=D/('BW'+number+version+'.mp4');cache=D/('BW'+number+version+'.json')
 if not out.exists():out.touch()
 jobs=set(json.loads(cache.read_bytes()) if out.stat().st_size and cache.is_file() else [])
 def segment(i):
  a=i*step;b=min(n,a+step)-1
  for z in range(6):
   try:
    with requests.get(urls[z%2],headers={'Range':f'bytes={a}-{b}'},timeout=(20,74),stream=True) as req:
     if req.status_code!=206 or not req.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):raise IOError((req.status_code,req.headers.get('Content-Range')))
     data=req.content
     assert len(data)==b-a+1
     return data
   except Exception as e:print('retry',i,str(e)[:77]);time.sleep(z+1)
  raise RuntimeError(str(i))
 def install(todo):
  with cf.ThreadPoolExecutor(4) as pool:
   todo0=sorted(set(i for i in todo if 0<=i<count)-jobs)
   # Bound live memory when one block is slow.
   for start in range(0,len(todo0),12):
    batch=todo0[start:start+12]
    tasks={pool.submit(segment,i):i for i in batch}
    for future in cf.as_completed(tasks):
     idx=tasks[future];buf=future.result()
     with out.open('r+b') as u:
      u.seek(idx*step);u.write(buf)
     jobs.add(idx);cache.write_text(json.dumps(sorted(jobs)));print('Ready',idx,len(jobs),flush=True)
 if version=='preview':install(range(count));return
 install([0,1,2]+list(range(count-8,count)))
 for spec in sys.argv[3:]:
  lo,hi=map(float,spec.split('-'))
  cmd=['ffprobe','-loglevel','error','-select_streams','v:0','-show_entries','packet=pos','-read_intervals',str(lo)+'%+#1','-of','csv=p=0',str(out)]
  def pos(t):
   cmd[8]=str(t)+'%+#1'
   return int(sp.check_output(cmd,stderr=sp.DEVNULL).splitlines()[0].split(b',')[0])
  begin,end=pos(lo),pos(hi);print('select',lo,hi,begin,end,flush=True)
  install(range(begin//step-2,end//step+5))
if __name__=='__main__':video(sys.argv[1],sys.argv[2])