"""Locate recurring contact pairs and analyze continuous regions for post-solve QA."""
from skincheck import *
from fusion import runs
import sys,collections
def analyze8(path):
 path=Path(path);data=dict(np.load(path));idx=np.flatnonzero(data['intersections']>0)
 t={k:data[k][idx]for k in ('P','Q','valid')};p,q,_,_=resolve(t)
 counts=run(mtx(p,q),t['valid'])[:,:,0]
 freq=[]
 for j in np.flatnonzero(counts.sum(0)):
  active=idx[counts[:,j]>0]
  example=np.zeros(len(data['P']),bool);example[active]=1
  spans=sorted(runs(example),key=lambda x:x[0]-x[1])
  freq.append([len(active),int(j),list(map(int,pairs0[j])),int(counts[:,j].max()),[list(map(int,p))for p in spans[:2]]])
 print(path.name,len(idx),'self',int((counts[:,:56].sum(1)>0).sum()),'cross',int((counts[:,56:].sum(1)>0).sum()))
 print('worst',sorted(freq,reverse=True)[:9])
if __name__=='__main__':
 for file in sys.argv[1:]:analyze8(file)