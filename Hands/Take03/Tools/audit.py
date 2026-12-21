import bpy,numpy as np,json,math
from pathlib import Path
L=Path('C:/FlowLab/Hands/Take03');D=L/'Build'
bpy.ops.wm.open_mainfile(filepath=str(D/'NightShift.blend'))
d=np.load(D/'motion.npz');P,Q=d['P'],d['Q'];n=d['n']
sc=bpy.context.scene;o=next(o for o in sc.objects if o.type=='MESH')
g=np.array([o.vertex_groups[max(v.groups,key=lambda h:h.weight).group].name for v in o.data.vertices])
v=np.zeros(3*len(g),'f')
mask=np.zeros(len(g),bool)
for f in o.data.polygons:
 if o.data.materials[f.material_index].name=='Skin':mask[list(f.vertices)]=1
ix=[np.flatnonzero(mask&np.char.endswith(g,'_'+s)) for s in 'RL']
results=[];gmin=10000
other=[];floor=[]
from mathutils.bvhtree import BVHTree
sides=[np.flatnonzero(np.char.endswith(g,'_'+s)) for s in 'RL']
mapping=np.zeros(len(g),int)
for side in sides:mapping[side]=np.arange(len(side))
fa=[[],[]]
for face in o.data.polygons:
 ids=np.array(face.vertices);label=g[ids[0]]
 if label.endswith(('_R','_L')):fa[int(label.endswith('_L'))].append(mapping[ids].tolist())
foreix=np.char.startswith(g,'forearm')
pivots=np.where(g=='Plunger')[0];bp=np.zeros(len(g),int);bp[pivots]=np.arange(len(pivots));bf=[bp[list(f.vertices)].tolist() for f in o.data.polygons if g[f.vertices[0]]=='Plunger']
capHits=[];barHits=[]
bids=np.where(g=='Barrel')[0];bp[bids]=np.arange(len(bids))
body=[bp[list(f.vertices)].tolist() for f in o.data.polygons if g[f.vertices[0]]=='Barrel']
bvh=BVHTree.FromPolygons(np.asarray([v.co[:] for v in o.data.vertices])[bids].tolist(),body)
for i in range(721):
 sc.frame_set(i+1);ob=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
 ob.data.vertices.foreach_get('co',v)
 points=v.reshape(-1,3)
 if 38<=i<=667:
  for k in ([0] if i<400 else [1] if i>510 else [0,1]):
   loc=(points[sides[k]]-P[i,0])@Q[i,0]
   b=BVHTree.FromPolygons(loc.tolist(),fa[k])
   hits=bvh.overlap(b)
   if hits:barHits.append([i,k,len(hits)])
   if k==0:
    cap=BVHTree.FromPolygons(((points[pivots]-P[i,0])@Q[i,0]).tolist(),bf)
    h=cap.overlap(b)
    if h:capHits.append([i,len(h)])
 rside,lside=(points[ids] for ids in sides)
 if np.all(rside.max(0)>lside.min(0)) and np.all(lside.max(0)>rside.min(0)):
  rt,lt=[BVHTree.FromPolygons(pts.tolist(),faces) for pts,faces in zip([rside,lside],fa)]
  hit=rt.overlap(lt)
  if hit:other.append([i,len(hit)])
 fore=points[foreix]
 floor.append(fore[fore[:,1]>=-23,2].min(initial=50)*10.)
 out=[i]
 for j,idx in enumerate(ix):
  x=v.reshape(-1,3)[idx]
  w=(x-P[i,0])@Q[i,0]
  r=np.linalg.norm(w[:,:2],axis=1)
  def tube(lo,hi,rad):return np.maximum(np.maximum(lo-w[:,2],w[:,2]-hi),r-rad)
  dis=np.minimum.reduce([tube(-16.4,-14.35,2.01),tube(-14.35,7.46,1.96),tube(7.46,8.25,2.09),tube(8.25,9.96,np.clip(2.49+(w[:,2]-8.25)*.83,2.49,3.32)),tube(9.96,13.47,3.36)])
  b=(x-P[i,1])@Q[i,0]
  ax=b@n;dx=np.linalg.norm(b-ax[:,None]*n,axis=1)
  sw=np.maximum.reduce([dx-.66,ax-.035,-.18-ax])
  gap=dis.min()
  out+=[gap*10,sw.min()*10,x[x[:,1]>=-23,2].min(initial=25)*10]
  for k in ('Index03','Middle03','Ring03','Little03','Thumb03'):
   out.append(np.min(dis[g[idx]==k+'_'+'RL'[j]])*10)
 results.append(out)
a=np.array(results)
np.savetxt(L/'Review/clearance.csv',a,delimiter=',',fmt='%.4f',header='frame0,'+','.join(s+k for s in ['R','L'] for k in ['Gap','Switch','Table','Index','Middle','Ring','Little','Thumb']),comments='')
for row in [0,1]:
 b=a[:,1+row*8:9+row*8]
 print('SIDE',row,'worst',b.min(0).round(2),'frames',a[b.argmin(0),0])
 b=b[100:427] if row==0 else b[455:590]
 print('holding',np.percentile(b,[5,50,95],axis=0).round(3))
print('button',a[156:216:5,[0,1,2]])
err=np.linalg.norm(P-np.asarray(json.loads((L/'Review/ue.json').read_text()))*[1,-1,1],axis=-1)*10
print('UE',len(P),P.shape[1],err.max(),err.mean())
print('BUTTON MESH',len(capHits),capHits[:7]);print('BARREL MESH',len(barHits),barHits[:7]);print('HANDS',len(other),other[:5]);print('FOREARM FLOOR',min(floor),np.argmin(floor));assert err.max()<.1 and not other and min(floor)>0;print('AUDIT OK')

