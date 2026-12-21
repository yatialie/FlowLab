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
for i in [149,155,160,166,178,403,412,415,418,470,474,481,483]:
 sc.frame_set(i+1);ob=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
 ob.data.vertices.foreach_get('co',v)
 points=v.reshape(-1,3)
 if 38<=i<=667:
  for k in ([0] if i<400 else [1] if i>510 else [0,1]):
   loc=(points[sides[k]]-P[i,0])@Q[i,0]
   b=BVHTree.FromPolygons(loc.tolist(),fa[k])
   hits=bvh.overlap(b)
   if hits:
    ids=np.unique(np.concatenate([fa[k][p[1]] for p in hits]));q=loc[ids];rg=np.linalg.norm(q[:,:2],axis=1)
    print(i,k,len(hits),np.unique(g[sides[k][ids]]),q.min(0).round(2),q.max(0).round(2),rg.min().round(3))
   if k==0:
    cap=BVHTree.FromPolygons(((points[pivots]-P[i,0])@Q[i,0]).tolist(),bf)
    h=cap.overlap(b)
    if h:capHits.append([i,len(h)])

