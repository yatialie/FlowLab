import sys,time,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from surface_lib import *
from letter import parts as shapes,models,seams
from mathutils.bvhtree import BVHTree
def bvh(v,f):return BVHTree.FromPolygons(v.tolist(),f,all_triangles=True)
def collect(x):
 a=np.unique(x);mp=np.full(len(g),-1);mp[a]=np.arange(len(a))
 return a,mp[x].tolist(),x
parts=[]
for j in range(6):
 sel=((g>=2+3*j)&(g<=4+3*j)) if j<5 else (g==0)
 parts.append(collect(ft[sel[ft].all(1)]))
sections=[np.flatnonzero((g==4+3*k)&(np.arange(len(g))<ns)) for k in range(5)]
nms='IMRPTW';labels=['back','pocket','card','seam']
def limits(a0,b0):return bool((a0[1]>b0[0]).all() and (a0[0]<b0[1]).all())
def bounds(x):return x.min(0),x.max(0)
def checker(name,limit=181,step=1):
 data=dict(np.load(D/(name+'.npz')));cal=data if 'bodyP' in data else input0
 start=time.monotonic();records=[];touches=[];planes=[];subindices=[]
 for i in range(0,limit,step):
  sleeves=models(cal,i);sec,sf=seams(sleeves)
  objects=sleeves+[sec]
  trees=[bvh(v,f.tolist()) for v,f in zip(objects,[a[1] for a in shapes]+[sf])];objbounds=[bounds(z) for z in objects]
  for j in [0,1,3]:
   overlap=trees[j].overlap(trees[2])
   if overlap:records.append([i,'body',labels[j],'card',len(overlap),''])
  hands=[]
  for h in [0,1]:
   x=skinned(data,i,h);hands.append(x);bnds=[bounds(x[ix]) for ix,f,tf in parts]
   hand=[bvh(x[ix],tr) for ix,tr,tf in parts]
   if x[:,2].min()<0:
    ix=np.flatnonzero(x[:,2]<0)
    records.append([i,'RL'[h],'ground','+'.join(map(str,np.unique(g[ix]))),len(ix),round(float(x[ix,2].min()*10),4)])
    subindices.extend([[i,h,vv]for vv in ix])
   for a in range(6):
    for o,tree in enumerate(trees):
     if not limits(bnds[a],objbounds[o]):continue
     issues=hand[a].overlap(tree)
     if issues:
      pts=parts[a][2][np.array(issues)[:,0]];ids=np.unique(pts)
      records.append([i,'RL'[h],nms[a],labels[o],len(issues),'+'.join(map(str,np.unique(g[ids])))+('_nail' if max(ids)>=ns else '')])
      subindices.extend([[i,h,vv] for vv in ids])
    for b in range(a):
     if not limits(bnds[a],bnds[b]):continue
     pair=hand[a].overlap(hand[b])
     if a==5:pair=[(a0,b0)for a0,b0 in pair if g[parts[b][2][b0][0]]>=3+b*3]
     if not pair:continue
     ix1=parts[a][2][np.array(pair)[:,0]];ix2=parts[b][2][np.array(pair)[:,1]]
     records.append([i,'RL'[h],nms[a],nms[b],len(pair),str(int(ix1.max()>=ns or ix2.max()>=ns))])
     for qa,qb in zip(ix1[::max(1,len(ix1)//15)],ix2[::max(1,len(ix2)//15)]):planes.append([i,h,h,*qa,*qb])
   for k,sel in enumerate(sections):
    for o in range(3):
     if o==2 and h==1 and k!=4:continue
     if o==1 and h==0 and k not in (4,0):continue
     P=cal['bodyP'][i,o] if 'bodyP' in cal else input0['objects'][i,o]
     Q=cal['bodyQ'][i,o] if 'bodyQ' in cal else input0['framesQ'][i,o]
     candidates=[trees[o].find_nearest(pt) for pt in x[sel].tolist()]
     j=np.argmin([a0[-1]for a0 in candidates]);pt,nm,idx,di=candidates[j]
     pos=(np.array(pt)-P)@Q
     if o==2 and 'bodyP' in cal and cal['bodyP'].shape[1]>3:
      P=cal['bodyP'][i,7];Q=cal['bodyQ'][i,7]
      pos=(np.array(pt)-P)@Q+[5*14.55/8.,0.,0.]
     touches.append([i,'RL'[h],nms[k],labels[o],round(di*10,4),*np.round(pos*10,4),sel[j],idx])
  if limits(*[bounds(p0) for p0 in hands]):
   a0,b0=[bvh(pt,ft.tolist())for pt in hands]
   pair=a0.overlap(b0)
   if pair:records.append([i,'RL','R','L',len(pair),''])
  if i%30==0:print(name,'tested',i,len(records),round(time.monotonic()-start,1),flush=True)
 for tag,header,rows in [('issues',['frame','hand','region','other','triangles','info'],records),('touch',['frame','hand','finger','object','mm','u_mm','v_mm','z_mm','vertex','face'],touches)]:
  with (L/'Review'/(name+'-'+tag+'.csv')).open('w',newline='') as f0:
   out=csv.writer(f0);out.writerow(header);out.writerows(rows)
 np.savez(D/(name+'-pairs.npz'),indices=np.asarray(subindices).reshape(-1,3),planes=np.asarray(planes).reshape(-1,9))
 for h,j,k in sorted(set((a[1],a[2],a[3])for a in records)):
  vals=[x for x in records if x[1:4]==[h,j,k]];n=np.array([x[0]for x in vals])
  print(h,j,k,len(n),'range',[(p[0],p[-1]) for p in np.split(n,np.where(np.diff(n)>step)[0]+1)],'worst',max(vals,key=lambda k:k[4]),flush=True)
 print('DONE',name,len(records),round(time.monotonic()-start,1),flush=True)
if __name__=='__main__':checker(*[v if k==0 else int(v) for k,v in enumerate(sys.argv[sys.argv.index('--')+1:])])