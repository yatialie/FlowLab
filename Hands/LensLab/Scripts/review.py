from lab import *
from scipy.ndimage import maximum_filter1d
from fusion import runs
def aslist(x):
 return np.rint(x*.5).astype(int).reshape(-1).tolist()
def rounded(x):
 return round(float(x),3) if np.isfinite(x)else None
def bookmarks(m):
 return [int(i+max(0,(j-i-1)//2))for i,j in runs(m)]
def load_item(key,stat):
 keyFile=E/(key+'-same.npz')
 a=dict(np.load(keyFile));n=len(a['ref']);frames=[];control=key.startswith('Bare')
 f=next(v for v in FOVS if key.endswith(str(v)))
 strong=a['blocked'][:,:,4::4]&a['mask'][:,:,4::4]
 if control:strong[:]=False
 for i in range(n):
  pair=[]
  for h in [0,1]:
   state=1 if a['obs'][i,h]else 2 if a['valid'][i,h] else 0
   orig=aslist(a['nativeUV'][i,h]);pred=aslist(a['outputUV'][i,h]) if state else None
   e=[float(t) if np.isfinite(t) else None for t in a['tip'][i,h]]
   mask=strong[i,h]
   pair.append(dict(p=orig,q=pred,state=state,e=e,w=rounded(a['wrist'][i,h]),b=rounded(a['hinge'][i,h].mean()),out=int(21-a['mask'][i,h].sum()),block=int(mask.sum()),mask=mask.astype(int).tolist()))
  frames.append(pair)
 edge=bookmarks(~a['mask'].all((1,2)))
 cover=bookmarks((strong.sum(2)>=3).any(1))
 err=np.where(a['valid'],np.nan_to_num(a['tip'].mean(-1)),0.).max(1)
 candidates=np.flatnonzero((err>0)&(maximum_filter1d(err,size=15)==err))
 worst=sorted(map(int,candidates[np.argsort(-err[candidates])[:5]]))
 return dict(frames=frames,edge=edge,cover=cover,worst=worst,s=stat,f=f)
def build():
 data={}
 main=load(E/'Rebound.json')['shots']
 for k in MOVES:
  for f in FOVS:
   key=k+str(f);data[key]=load_item(key,main[key])
  key='Bare'+k+'110';data[key]=load_item(key,load(E/(key+'-result.json')))
 doc=(L/'Scripts/review.html').read_text(encoding='utf8').replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False))
 (D/'Review.html').write_text(doc,encoding='utf8')
 print('REVIEW',len(data),len(doc))
if __name__=='__main__':build()
