import bpy,numpy as np,sys,math,mathutils,json
from pathlib import Path
from mathutils import Vector,Matrix
L=Path('C:/FlowLab/Dance');S=L/'Source'; o=L/'FBX'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def glb(path):
 old=set(scene.objects)
 bpy.ops.import_scene.gltf(filepath=str(path))
 return list(set(scene.objects)-old)
objs=glb(S/'Aster.glb')
arm=next(a for a in objs if a.type=='ARMATURE')
old=next(a for a in objs if a.type=='MESH' and len(a.data.vertices)>5000)
for a in objs:
 a.animation_data_clear()
 if a not in (arm,old):bpy.data.objects.remove(a,do_unlink=True)
arm.data.pose_position='REST'
bpy.context.view_layer.update()
# Rebind the original 4K geometry to the published skeleton.
full=glb(S/'Aster4K.glb')
new=next(a for a in full if a.type=='MESH' and len(a.data.vertices)>5000)
def xyz(obj):
 v=np.empty(len(obj.data.vertices)*3,dtype='f')
 obj.data.vertices.foreach_get('co',v);v=v.reshape(-1,3)
 m=np.array(obj.matrix_world);return v@m[:3,:3].T+m[:3,3]
p=xyz(old);v=xyz(new)
print('mesh bounds',p.min(0),p.max(0),v.min(0),v.max(0))
print('ARM',arm.matrix_world)
groups=[g.name for g in old.vertex_groups]; print(groups)
w=np.zeros((len(p),len(groups)),dtype='f')
for point in old.data.vertices:
 for g in point.groups:w[point.index,g.group]=g.weight
for i,k in enumerate(groups):
 a=p[w[:,i]>.4]
 if len(a):print(k,len(a),np.round(a.min(0),3),np.round(a.max(0),3))
np.savez(L/'RigData.npz',groups=groups,old=p,verts=v,weights=w)
new.name='Aster';arm.name='Root'
for a in full:
 if a!=new:bpy.data.objects.remove(a,do_unlink=True)
bpy.data.objects.remove(old,do_unlink=True)
for a in list(bpy.data.actions):bpy.data.actions.remove(a)
new.data.name='Aster'
mat=new.data.materials[0];mat.name='M_Aster'
for t in mat.node_tree.nodes:
 if t.type=='TEX_IMAGE':
  print(t.image.name,t.image.colorspace_settings.name)
  if t.image.colorspace_settings.name=='sRGB':
   t.select=True;mat.node_tree.nodes.active=t
# Place the skeleton frame in centimeters. Keep original rest positions in model space.
new.data.transform(Matrix.Scale(100.,4)@new.matrix_world)
arm.data.pose_position='POSE'
arm.data.transform(Matrix.Scale(100.,4)@arm.matrix_world)
for obj in (new,arm):
 obj.parent=None;obj.matrix_world=Matrix.Identity(4)
new.parent=arm
mod=new.modifiers.new('Aster deformation','ARMATURE');mod.object=arm
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
scene.render.fps=30;scene.render.fps_base=1.
bpy.ops.wm.save_as_mainfile(filepath=str(L/'Bind.blend'))

