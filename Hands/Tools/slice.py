import bpy,numpy as np,bmesh
from mathutils import Matrix
from pathlib import Path
L=Path('C:/FlowLab/Hands')
bpy.ops.wm.open_mainfile(filepath=str(L/'Build/Template.blend'))
s=bpy.context.scene
a=next(o for o in s.objects if o.type=='ARMATURE')
o=next(o for o in s.objects if o.type=='MESH')
B=a.data.bones
def bone(n):return np.array(B[n+'_r'].head_local)
def norm(v):return v/np.linalg.norm(v)
w=bone('hand');y=norm((bone('middle_01')+bone('ring_01'))*.5-w)
x=norm(np.cross(y,bone('index_01')-bone('pinky_01')));z=np.cross(x,y)
U=np.array([x,y,z]).T
J=np.array([(bone(d+'_0'+str(i))-w)@U for d in ['index','middle','ring','pinky','thumb'] for i in range(1,4)])
print(J.round(2),'elbow',((bone('lowerarm')-w)@U).round(2))
mesh=o.data
o.modifiers.clear();o.parent=None;o.matrix_world=Matrix.Identity(4)
if mesh.shape_keys:o.shape_key_clear()
bm=bmesh.new();bm.from_mesh(mesh)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.001)
for v in bm.verts:v.co=(np.array(v.co)-w)@U
bad=[v for v in bm.verts if v.co.y<-15 or abs(v.co.z)>11 or abs(v.co.x)>9]
bmesh.ops.delete(bm,geom=bad,context='VERTS')
bm.to_mesh(mesh);bm.free()
if mesh.has_custom_normals:
 bpy.context.view_layer.objects.active=o
 bpy.ops.mesh.customdata_custom_splitnormals_clear()
pos=np.array([v.co[:] for v in mesh.vertices])
print('COUNT',len(pos),pos.min(0),pos.max(0))
W=np.zeros((len(pos),17))
labels=['index','middle','ring','pinky','thumb']
for v in mesh.vertices:
 for g in v.groups:
  k=o.vertex_groups[g.group].name
  t=k.split('_')
  idx=0
  if t[0]=='lowerarm':idx=1
  if t[0] in labels and t[1] in ['01','02','03']:
   idx=2+3*labels.index(t[0])+int(t[1])-1
   if 'half' in k or '_in_' in k or '_mcp_' in k:
    W[v.index,idx]+=.5*g.weight
    idx=idx-1 if t[1]!='01' else 0
  W[v.index,idx]+=g.weight
for i in range(5):
 p=pos[W[:,4+i*3]>.85]
 print('TIP',i,p.shape,p.mean(0).round(2),p.min(0).round(2),p.max(0).round(2))
print('sum',np.min(W.sum(1)),np.max(W.sum(1)))
P=[list(f.vertices) for f in mesh.polygons]
import json
(L/'Build/faces.json').write_text(json.dumps(P))
np.savez(L/'Build/slice.npz',V=pos,J=J,W=W)

