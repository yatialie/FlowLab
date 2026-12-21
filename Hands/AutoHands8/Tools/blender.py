"""Bulk F-Curves to retain every source frame without the slow Blender insert loop."""
import bpy,numpy as np,sys,json,math,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Tools'))
from surface import names,par,rest
args=sys.argv[sys.argv.index('--')+1:]
src=Path(args[0]).resolve();target=Path(args[1]).resolve()
bpy.ops.wm.open_mainfile(filepath=str(root/'Assets/Contour8.blend'),load_ui=False)
data=dict(np.load(src));n=len(data['loc']);fps=float(data['fps']);s=bpy.context.scene
s.render.fps=max(1,round(fps));s.render.fps_base=s.render.fps/fps
s.render.resolution_x=int(data['res'][0]);s.render.resolution_y=int(data['res'][1]);s.render.resolution_percentage=100
s.frame_start=1;s.frame_end=n;s.camera.data.angle=math.radians(float(data['fov']))
s.camera.data.clip_start=1.5;s.camera.data.clip_end=2000
arm=bpy.data.objects['Armature'];obj=bpy.data.objects['Hands']
bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=arm;arm.select_set(True);obj.select_set(True)
arm.animation_data_create();act=bpy.data.actions.new('AutoHands | '+target.stem);arm.animation_data.action=act
frames=np.arange(1,n+1,dtype='f')
linear=bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items['LINEAR'].value
const=bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items['CONSTANT'].value
def animate(bone,channel,j,vals,breaks):
 f=act.fcurves.new(bone.path_from_id(channel),index=j,action_group=bone.name)
 f.keyframe_points.add(count=n)
 f.keyframe_points.foreach_set('co',np.column_stack((frames,vals.astype('f'))).ravel())
 mode=np.full(n,linear,dtype='i')
 if breaks is not None:mode[:-1][breaks]=const
 f.keyframe_points.foreach_set('interpolation',mode)
 f.update()
start=time.time()
for i,na in enumerate(names):
 b=arm.pose.bones[na];b.rotation_mode='QUATERNION'
 valid=data['valid'][:,int(na.endswith('_L'))]
 breaks=valid[:-1]!=valid[1:]
 for j in range(4):animate(b,'rotation_quaternion',j,data['quat'][:,i,j],breaks)
 if par[i]<0:
  for j in range(3):animate(b,'location',j,data['loc'][:,i,j],breaks)
arm.animation_data.action=None
arm.animation_data.action=act
if len(act.slots):arm.animation_data.action_slot=act.slots[0]
bpy.context.view_layer.update()
print('Keyed',len(act.fcurves),n,'took',round(time.time()-start,2),flush=True)
def points():
 sampled=np.unique(np.rint(np.linspace(0,n-1,min(31,n))).astype(int));worst=0
 for i in sampled:
  s.frame_set(int(i+1));bpy.context.view_layer.update()
  for j,na in enumerate(names):
   actual=np.array(arm.pose.bones[na].matrix_basis)
   q=np.array(arm.pose.bones[na].rotation_quaternion)
   err=np.linalg.norm(actual[:3,3]-data['loc'][i,j])
   angle=abs(abs(q@data['quat'][i,j])-1)
   worst=max(worst,err,angle)
 print('Sampled',len(sampled),'frames. Max basis delta',worst,flush=True)
 if worst>.002:raise RuntimeError('F-Curve evaluation mismatch')
points()
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   v=area.spaces.active;v.region_3d.view_perspective='CAMERA';v.overlay.show_overlays=False
   v.shading.type='SOLID';v.shading.color_type='MATERIAL';v.shading.light='STUDIO';v.shading.show_cavity=True
s.frame_set(1);arm.hide_render=False
target.parent.mkdir(exist_ok=True,parents=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
if '--fbx' in args:
 bpy.ops.export_scene.fbx(filepath=str(target.with_suffix('.fbx')),object_types={'ARMATURE','MESH'},use_selection=True,mesh_smooth_type='FACE',colors_type='LINEAR',axis_forward='-Z',axis_up='Y',use_custom_props=False,path_mode='STRIP',add_leaf_bones=False,bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.)
print('Exported',target,'seconds',round(time.time()-start,1),flush=True)