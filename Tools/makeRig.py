# Original Lab52 fixed-proportion fitting proxy, Y-up. No licensed body arrays.
import bpy,bmesh,numpy as np,math
from mathutils import Vector
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
P=[-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19]
J=np.zeros((52,3))
J[3]=[0,.105,-.022];J[6]=[0,.244,-.024];J[9]=[0,.394,-.005];J[12]=[0,.555,-.022];J[15]=[0,.647,.006]
for i,s in enumerate((1,-1)):
 for a,x,y,z in [(1,.096,-.043,0),(4,.098,-.459,.019),(7,.1,-.878,-.024),(10,.105,-.942,.119),(13,.065,.482,-.015),(16,.19,.492,-.017),(18,.468,.485,-.027),(20,.729,.486,-.002)]:
  J[a+i]=[s*x,y,z]
 for d in range(5):
  p=20+i
  for l in range(3):
   k=len(P);P.append(p);p=k
   x=[.82,.825,.804,.817,.771][d]+l*[.027,.03,.022,.025,.027][d]
   J[k]=[x*s,.485-(.015 if d==4 else 0),[.026,.006,-.032,-.013,.042+.015*l][d]]
V=[];F=[]
def ell(c,r,d=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=14,location=c)
 o=bpy.context.object
 if d is not None:o.rotation_euler=Vector((0,0,1)).rotation_difference(Vector(d)).to_euler()
 o.scale=r
def limb(a,b,r,w=None):
 v=J[b]-J[a];ell((J[a]+J[b])/2,(r,w or r,np.linalg.norm(v)/2+r*.7),v)
ell((0,.01,-.004),(.164,.15,.11));ell((0,.19,-.01),(.136,.225,.097))
ell((0,.373,.002),(.184,.188,.116));limb(9,12,.06);ell((0,.687,.006),(.09,.122,.099))
for i,s in enumerate((1,-1)):
 for a,b,r in [(1,4,.084),(4,7,.059),(13,16,.066),(16,18,.058),(18,20,.045)]:
  limb(a+i,b+i,r)
 ell(J[4+i],(.056,.064,.058));ell(J[7+i],(.047,.068,.054))
 ell((s*.101,-.923,.046),(.054,.046,.141));ell((s*.103,-.933,.107),(.057,.035,.098))
 ell(J[18+i],(.04,.04,.04));ell((s*.793,.485,0),(.097,.026,.047))
 for digit in range(5):
  k=22+i*15+digit*3
  limb(k,k+2,.0115 if digit!=4 else .016)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.join()
o=bpy.context.object;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
o.data.remesh_voxel_size=.009
bpy.ops.object.voxel_remesh()
mod=o.modifiers.new('polish','SMOOTH');mod.factor=.5;mod.iterations=4
bpy.ops.object.modifier_apply(modifier=mod.name)
mod=o.modifiers.new('tri','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=mod.name)
print('voxel',len(o.data.vertices),len(o.data.polygons))
bm=bmesh.new();bm.from_mesh(o.data)
assert len(bm.verts)*2-4==len(bm.faces)
bm.free()
mod=o.modifiers.new('reduce','DECIMATE');mod.ratio=13776/len(o.data.polygons)
bpy.ops.object.modifier_apply(modifier=mod.name)
print('final',len(o.data.vertices),len(o.data.polygons))
v=np.array([list(t.co) for t in o.data.vertices],np.float32)
f=np.array([list(t.vertices) for t in o.data.polygons],np.int32)
assert v.shape==(6890,3) and f.shape==(13776,3)
reg=np.zeros((52,len(v)),np.float32)
D=[]
for k,p in enumerate(P):
 ids=np.argsort(np.linalg.norm(v-J[k],axis=1))[:88]
 reg[k,ids]=np.linalg.lstsq(np.column_stack([v[ids],np.ones(len(ids))]).T,np.r_[J[k],1],rcond=None)[0]
 rad=.047 if k<22 else .010
 children=[idx for idx,par in enumerate(P) if par==k]
 if k in (0,9):children=[3 if k==0 else 12]
 ends=[J[c] for c in children] or [J[k]+(J[k]-J[p])*.65]
 if k==15:ends=[J[k]+(0,.135,0)]
 if k in (10,11):ends=[J[k]+(0,0,.086)]
 ds=[]
 for end in ends:
  vec=end-J[k]
  u=np.clip((v-J[k])@vec/(vec@vec),0,1)
  dist=np.linalg.norm(v-J[k]-u[:,None]*vec,axis=1)
  ds.append(dist**2)
 D.append(np.min(ds,0))
D=np.stack(D,1)
sigma=np.where(abs(v[:,0])>.755,.009,np.where(abs(v[:,0])>.26,.024,.041))
sigma[v[:,1]<-.81]=.023
w=np.exp(-(D-D.min(1)[:,None])/(2*sigma[:,None]**2))
w[w<.002]=0;w/=w.sum(1)[:,None]
np.savez('C:/FlowLab/Rig/Lab52.npz',v_template=v,f=f,weights=w.astype('f'),J_regressor=reg,posedirs=np.zeros((6890,3,459),'f'),shapedirs=np.zeros((6890,3,16),'f'),kintree_table=np.array([P,range(52)],np.int32),origin='FlowLab Lab52 procedural test mannequin (fixed shape)')
print('REST ERROR',np.max(abs(reg@v-J)))

