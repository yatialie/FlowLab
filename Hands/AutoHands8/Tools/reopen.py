"""Reopen an AutoHands FBX in Blender 4.5.17 at its source rate, offset 0.
The importer's frame keys can be built using rounded render.fps while
the scene itself has fractional render.fps / render.fps_base. Normalize
only an observed 1.001 (or equivalent) first-key offset on these exports."""
from pathlib import Path
import bpy,numpy as np,sys
def restore(obj):
 if not obj.animation_data or not obj.animation_data.action:return
 action=obj.animation_data.action;rate=bpy.context.scene.render.fps_base
 if abs(rate-1.)<.000005 or abs(action.frame_range[0]-rate)>.00009:return
 # Incoming AutoHands sequences start at source frame 1.
 for f in action.fcurves:
  keys=f.keyframe_points
  data=np.empty((len(keys),2),dtype='f')
  for attr in ('co','handle_left','handle_right'):
   keys.foreach_get(attr,data.ravel());data[:,0]/=rate
   if attr=='co' and np.max(np.abs(data[:,0]-np.round(data[:,0])))<.004:data[:,0]=np.round(data[:,0])
   keys.foreach_set(attr,data.ravel())
  f.update()
def load(src):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 s=bpy.context.scene;s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
 bpy.ops.import_scene.fbx(filepath=str(src),use_anim=True,anim_offset=0.,use_image_search=False,ignore_leaf_bones=False,automatic_bone_orientation=False)
 a=next(x for x in s.objects if x.type=='ARMATURE')
 restore(a)
 s.frame_start=1;s.frame_end=int(round(a.animation_data.action.frame_range[1]))
 s.frame_set(1);bpy.context.view_layer.update()
 print('TIMING',s.render.fps/s.render.fps_base,s.frame_end)
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   region=area.spaces.active.region_3d
   area.spaces.active.overlay.show_overlays=False
   region.view_distance=79;region.view_location=(0.,32.,-5.)
   region.view_rotation=(.70710678,.70710678,0.,0.)
 return a
if __name__=='__main__':load(Path(sys.argv[sys.argv.index('--')+1]).resolve())