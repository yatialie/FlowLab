"""Optional large backbone from pinned upstream, check against the supplied FAH hash manifest."""
from pathlib import Path
import subprocess,json,concurrent.futures,hashlib,time,sys
H=Path(__file__).resolve().parents[2]
def get(task):
 target,expected=task
 dst=H/'weights'/target
 dst.parent.mkdir(exist_ok=True,parents=True)
 def verify(f):
  h=hashlib.sha256()
  with open(f,'rb') as fh:
   for b in iter(lambda:fh.read(1024*1024), b''):h.update(b)
  return h.hexdigest()==expected
 if dst.is_file():
  assert verify(dst),dst
  return
 part=dst.with_suffix(dst.suffix+'.partial')
 url='https://huggingface.co/noahcao/FAH/resolve/351b27d1c181c0fe12a7986034b1f3510837a271/'+target
 for i in range(4):
  print('Fetch',target,'try',i,flush=True)
  ret=subprocess.run(['curl.exe','-sfLS','--connect-timeout','20','--speed-time','50','--speed-limit','6000','--max-time','1800','--retry','1','-C','-',url+('?download=true' if i%2 else ''),'-o',str(part)])
  if ret.returncode==0 and verify(part):
   part.rename(dst);print('Verified',target,dst.stat().st_size);return
  if ret.returncode==0:raise RuntimeError('Bad digest for '+str(part))
 raise RuntimeError(target)
tasks=[(line.split()[1],line.split()[0]) for line in (H/'weights/SHA256SUMS').read_text().splitlines() if line.split()[1].split('/')[0] in sys.argv[1:]]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(get,tasks))