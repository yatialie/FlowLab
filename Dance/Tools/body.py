import bpy,math,numpy as np,os,json
from pathlib import Path
from mathutils import Matrix,Vector
L=Path('C:/FlowLab/Dance')
bpy.ops.wm.open_mainfile(filepath=str(L/'Bind.blend'))
m=next(o for o in bpy.context.scene.objects if o.type=='MESH')
a=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
print('mesh',m.name,m.matrix_world,a.matrix_world,m.dimensions)
t=np.load(L/'RigData.npz')
w=np.load(L/'bindweights.npy')
for i,k in enumerate(t['groups'].tolist()):
 g=m.vertex_groups.new(name=k)
 levels=np.rint(w[:,i]*2000).astype(int)
 ix=np.argsort(levels)
 for row in np.split(ix,np.flatnonzero(np.diff(levels[ix]))+1):
  q=levels[row[0]]
  if q:g.add(row.tolist(),q/2000,'REPLACE')
print('Groups',list(m.vertex_groups.keys()))
v=t['verts']; mesh=m.data
mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
# Separate the fabric zone from skin by sampling the original base color.
c=next(t.image for t in m.data.materials[0].node_tree.nodes if t.type=='TEX_IMAGE' and t.image.colorspace_settings.name=='sRGB')
carr=np.empty(c.size[0]*c.size[1]*4,dtype=np.float32)
c.pixels.foreach_get(carr);carr=carr.reshape(c.size[1],c.size[0],4)
uv=np.empty(len(mesh.loops)*2,dtype='f');mesh.uv_layers.active.data.foreach_get('uv',uv);uv=uv.reshape(-1,2)
iv=np.empty(len(mesh.loops),dtype='i');mesh.loops.foreach_get('vertex_index',iv)
rgb=carr[(uv[:,1]*c.size[1]).astype(int)%c.size[1],(uv[:,0]*c.size[0]).astype(int)%c.size[0],:3]
zone=(v[iv,2]>1.033)&(v[iv,2]<1.413)&(abs(v[iv,0])<.226)
rel=(rgb[:,0]-rgb[:,1])/(rgb[:,0]+.004)
fa=zone&(rel<.142)&(rgb[:,0]<.735)
col=mesh.color_attributes.new(name='Fabric',type='BYTE_COLOR',domain='CORNER')
cols=np.zeros((len(iv),4),dtype='f');cols[:,0]=fa.astype(float);cols[:,1]=(v[iv,2]<1.03)&(v[iv,2]>.66)&(abs(v[iv,0])<.25)&(rgb[:,0]<.37);cols[:,3]=1
col.data.foreach_set('color',cols.ravel())
print('Fabric',fa.sum(),cols[:,1].sum(),'colors',np.median(rgb[fa],axis=0))
bpy.context.view_layer.objects.active=a
bpy.ops.object.select_all(action='DESELECT');a.select_set(True);m.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(L/'FBX'/'SK_Lyra.fbx'),use_selection=True,object_types={'ARMATURE','MESH'},use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',bake_anim=False,use_custom_props=False,mesh_smooth_type='FACE',use_tspace=True,colors_type='LINEAR',path_mode='STRIP')
bpy.ops.wm.save_as_mainfile(filepath=str(L/'Body.blend'))


