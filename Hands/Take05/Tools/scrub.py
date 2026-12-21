"""Check the actual exported scene mesh in Blender. Includes cuffs, nail material sections and desk.
Sample a fractional evaluation between each contiguous pair of poses.
"""
from pathlib import Path
import sys,json,numpy as np,bpy,csv,time
from mathutils.bvhtree import BVHTree
L=Path(__file__).resolve().parents[1];D=L/'Build'
args=sys.argv[sys.argv.index('--')+1:];lab=args[0];sub=int(args[1]) if len(args)>1 else 2
bpy.ops.wm.open_mainfile(filepath=str(D/(lab+'.blend')),load_ui=False)
scene=bpy.context.scene
o=scene.objects['Hands_and_note']
with bpy.data.libraries.load(str(L.parent/'Take03'/'Note'/'Build'/'Registry.blend')) as (a,b):b.objects=list(a.objects)
room=next(ob for ob in b.objects if ob.type=='MESH')
scene.collection.objects.link(room)
g=np.array([o.vertex_groups[max(v.groups,key=lambda a:a.weight).group].name for v in o.data.vertices])
parts=[np.where(np.char.endswith(g,'_'+h))[0] for h in 'RL']+[np.where(~np.char.endswith(g,'_L')&~np.char.endswith(g,'_R'))[0]]
tri=np.array([t.vertices[:] for t in o.data.loop_triangles],np.int32)
mat=np.array([o.data.materials[t.material_index].name for t in o.data.loop_triangles])
du=[];labels=[]
for ids in parts:
 mp=np.full(len(g),-1);mp[ids]=np.arange(len(ids))
 local=mp[tri];ok=local[:,0]>=0
 assert np.all(local[ok]>=0)
 du.append(local[ok].tolist());labels.append(mat[ok])
def mesh(v,faces):return BVHTree.FromPolygons(v.tolist(),faces,all_triangles=True)
desk=BVHTree.FromObject(room,bpy.context.evaluated_depsgraph_get())
# The inside return of each cuff intentionally wraps around the wrist. Check
# that no forearm protrudes through the exterior knit after the rolled edge.
subt=[]
vrest=np.array([v.co[:] for v in o.data.vertices])
for k in (0,1):
 masks=[(labels[k]=='Cuff04')&(vrest[parts[k]][np.array(du[k])][:,:,1].mean(1)<-3.35),labels[k]=='Skin04']
 ss=[]
 for sel in masks:
  tr=np.asarray(du[k])[sel];ids=np.unique(tr)
  remap=np.full(len(parts[k]),-1);remap[ids]=np.arange(len(ids))
  ss.append((ids,remap[tr].tolist()))
 subt.append(ss)
print(lab,len(tri),len(g),[len(x)for x in parts],flush=True)
values=np.zeros(len(g)*3,'f');start=time.monotonic();out=[]
count=0;last=[None]*3
for n in [i*sub+k for i in [21,22,47,59,62,66,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,90,95,96,99,102,113,114,115,116,117,118,121,124,129,150,152,154,156,159] for k in range(1,sub)]:
 f=(n//sub)
 scene.frame_set(f+1,subframe=(n%sub)/sub)
 obj=o.evaluated_get(bpy.context.evaluated_depsgraph_get());obj.data.vertices.foreach_get('co',values)
 v=values.reshape(-1,3)
 vs=[v[x] for x in parts]
 h=[mesh(vs[k],du[k]) for k in range(3)]
 hits=[h[0].overlap(h[2]),h[1].overlap(h[2]),h[0].overlap(h[1])]
 for k,pairs in enumerate(hits[:2]):
  if pairs:
   ids=np.asarray(pairs);v1=parts[k][np.array(du[k])[ids[:,0]]];v2=parts[2][np.array(du[2])[ids[:,1]]]
   print(n/sub,'RL'[k],'hits',len(pairs),np.unique(g[v1]),np.unique(g[v2]),np.unique(labels[k][ids[:,0]]),v[v1].mean((0,1)).round(2),flush=True)
print('fractional finished')