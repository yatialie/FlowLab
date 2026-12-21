import os,sys,hashlib,concurrent.futures as cf,subprocess as sp,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
meta=json.load(open('Source/fah.json'))
base="https://huggingface.co/noahcao/FAH/resolve/"+meta['sha']+'/'
def get(pair):
    n,sha=pair
    path=Path('weights')/n
    path.parent.mkdir(exist_ok=True,parents=True)
    for i in range(4):
        if not path.exists() or path.stat().st_size<10:
            print('fetch',n,flush=True)
            if sp.call(['curl.exe','--retry','2','--connect-timeout','18','--max-time','340','-fLsS','-o',str(path)+'.dl',base+n+('?download=true' if i%2 else '')])!=0:continue
            os.replace(str(path)+'.dl',path)
        if not sha or hashlib.sha256(path.read_bytes()).hexdigest()==sha:
            print('done',n,path.stat().st_size,flush=True);return path
        print('bad',n,flush=True);os.replace(path,str(path)+'.bad')
    raise Exception(n)
data=get(('SHA256SUMS',None)).read_text()
with cf.ThreadPoolExecutor(4) as ex:list(ex.map(get,[(v.split()[1].lstrip('*'),v.split()[0]) for v in data.splitlines() if len(v.split())==2 and v.split()[1].lstrip('*').startswith(('fah-s/','shared/'))]))
