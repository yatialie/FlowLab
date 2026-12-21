import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from surface_lib import *
import sys,time
from mathutils.bvhtree import BVHTree
import csv
def bvh(v,f):return BVHTree.FromPolygons(v.tolist(),f,all_triangles=True)
def collect(x):
 a=np.unique(x);mp=np.full(len(g),-1);mp[a]=np.arange(len(a))
 return a,mp[x].tolist(),x
parts=[]
for j in range(6):
 ok=((g>=2+3*j)&(g<=4+3*j)) if j<5 else (g==0)
 tf=ft[ok[ft].all(1)]
 parts.append(collect(tf))
sections=[np.flatnonzero((g==4+3*k)&(np.arange(len(g))<ns)) for k in range(5)]
nms='IMRPTW'
t,fp=create_sheet(18);pf=fp.tolist()
def norm(x):return np.sqrt(np.sum(x*x,axis=-1))
def checker(name,limit=181,step=1):
 data=dict(np.load(D/(name+'.npz')))
 SCal=data if 'flex' in data else input0
 start=time.monotonic()
 records=[];touches=[];planes=[];subindices=[]
 for i in range(0,limit,step):
  if 'paperP' in data:
   kk=np.arange(len(t))%(len(t)//2)
   sheet=data['paperP'][i,kk]+data['paperQ'][i,kk,:,2]*t[:,2:]
  else:sheet=Rpaper(i,t,SCal)
  tree=bvh(sheet,pf)
  hands=[];frame=[];phase=0
  for h in [0,1]:
   m=skinned(data,i,h)
   hands.append(m)
   hand=[bvh(m[ind],faces0) for ind,faces0,_ in parts]
   if m[:,2].min()<0:
    ix=np.flatnonzero(m[:,2]<0)
    records.append([i,'RL'[h],'ground','+'.join(map(str,np.unique(g[ix]))),len(ix),round(float(m[ix,2].min()*10),4)])
   for a in range(6):
    issues=hand[a].overlap(tree)
    if issues:
     points=parts[a][2][np.array(issues)[:,0]]
     ids=np.unique(points)
     records.append([i,'RL'[h],nms[a],'paper',len(issues),'+'.join(map(str,np.unique(g[ids])))+('_nail' if max(ids)>=ns else '')])
     subindices.extend([[i,h,vv] for vv in ids])
    for b in range(a):
     pair=hand[a].overlap(hand[b])
     if a==5:pair=[(a0,b0) for a0,b0 in pair if g[parts[b][2][b0][0]]>=3+b*3]
     if not pair:continue
     ix1=parts[a][2][np.array(pair)[:,0]]
     ix2=parts[b][2][np.array(pair)[:,1]]
     records.append([i,'RL'[h],nms[a],nms[b],len(pair),str(int(ix1.max()>=ns or ix2.max()>=ns))])
     for qa,qb in zip(ix1[::max(1,len(ix1)//15)],ix2[::max(1,len(ix2)//15)]):
      planes.append([i,h,h,*qa,*qb])
   for k,sel in enumerate(sections):
    candidates=[tree.find_nearest(pt) for pt in m[sel].tolist()]
    j=np.argmin([a0[-1] for a0 in candidates])
    ppt,normal,trid,di=candidates[j]
    uv=(np.array(ppt)-SCal['p'][i])@SCal['q'][i]
    # On top or underneath the sheet. Edge contacts may map to side-wall triangles.
    touches.append([i,'RL'[h],nms[k],round(di*10,4),round(uv[0]*10,4),round(uv[1]*10,4),round(uv[2]*10,4),int(sel[j]),int(trid)])
   frame.append([m[:,2].min(),m[(g==0),2].min()])
  if np.all(hands[0].max(0)>hands[1].min(0)) and np.all(hands[0].min(0)<hands[1].max(0)):
   allT=[bvh(hh,ft.tolist()) for hh in hands]
   pair=allT[0].overlap(allT[1])
   if pair:
    records.append([i,'RL','R','L',len(pair),''])
    for ia,ib in pair[::max(1,len(pair)//20)]:planes.append([i,0,1,*ft[ia],*ft[ib]])
  if i%30==0:print(name,'checked',i,len(records),round(time.monotonic()-start,1),flush=True)
 with (L/'Review'/(name+'-issues.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['frame','hand','region','other','triangles','info']);w.writerows(records)
 with (L/'Review'/(name+'-touch.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['frame','hand','finger','mm','u_mm','v_mm','z_mm','vertex','face']);w.writerows(touches)
 np.savez(D/(name+'-pairs.npz'),indices=np.asarray(subindices).reshape(-1,3),planes=np.asarray(planes).reshape(-1,9))
 for h,j,k in sorted(set((a[1],a[2],a[3]) for a in records)):
  vals=[x for x in records if x[1:4]==[h,j,k]]
  n=np.array([x[0] for x in vals])
  print(h,j,k,len(n),'range',[(a[0]+422,a[-1]+422) for a in np.split(n,np.where(np.diff(n)>step)[0]+1)],'worst',max(vals,key=lambda k:k[4]),flush=True)
 print('checked',name,len(records),'total',round(time.monotonic()-start,1),flush=True)
if __name__=='__main__':checker(*[v if k==0 else int(v) for k,v in enumerate(sys.argv[sys.argv.index('--')+1:])])