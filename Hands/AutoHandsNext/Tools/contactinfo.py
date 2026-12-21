from depth import *
from skincheck import pairs0
from collections import Counter
import json,sys
def scan(folder,stem):
 folder=Path(folder);x=dict(np.load(folder/(stem+'.npz')))
 hit=json.loads((folder/(stem+'-between.json')).read_text())['intersections']
 print(stem,len(hit),Counter(y[2] for y in hit))
 ok=x['valid'].all(1);points=x['kps'];centre=points[:,:,[0,4,8,12,16,20]].mean(2)
 ray=unit(centre.mean(1))
 bad=np.zeros(len(centre),bool)
 for j,b,k,c in hit:
  if k>=56:bad[j]=True;bad[j+(b>0)]=True
 for a,b in intervals(maximum_filter1d(bad,size=8)&ok,x['cuts']):
  ids=np.flatnonzero(bad[a:b])+a
  if not ids.size:continue
  i=ids[len(ids)//2];j=next((a,b)for a,b in intervals(ok,x['cuts']) if a<=i<b)
  print('group',ids[0],ids[-1],'n',len(ids),'valid',j,'handshift range mm',(10*norm(x['handDelta'][ids])).min(0).round(2),(10*norm(x['handDelta'][ids])).max(0).round(2))
  d=centre[i,0]-centre[i,1]
  print('centre',centre[i].round(2).tolist(),'dir',ray[i].round(2),'proj',round(float(d@ray[i]),2),'delta',x['handDelta'][i].round(2).tolist(),'relative screen px',np.round(project(centre[i,0],x['focal'],x['size'])-project(centre[i,1],x['focal'],x['size']),1))
 if len(hit):
  print([(a,list(pairs0[a]))for a in sorted({k for _,_,k,_ in hit})])
 print('type',x['P'].dtype,x['handDelta'].dtype)
if __name__=='__main__':scan(*sys.argv[1:])