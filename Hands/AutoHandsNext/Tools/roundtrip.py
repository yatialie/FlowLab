"""Reopen both exports in an empty Blender instance and compare component-space joint poses."""
import bpy,numpy as np,sys,json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'Tools'))
from surface import names
from reopen import restore
args=sys.argv[sys.argv.index('--')+1:]
def check(prefix,kind,ids):
 if kind=='blend':
  bpy.ops.wm.open_mainfile(filepath=str(prefix.with_suffix('.blend')),load_ui=False)
 else:
  bpy.ops.wm.read_factory_settings(use_empty=True)
  s=bpy.context.scene;s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
  bpy.ops.import_scene.fbx(filepath=str(prefix.with_suffix('.fbx')),use_anim=True,anim_offset=0.0,use_image_search=False,ignore_leaf_bones=False,automatic_bone_orientation=False)
 s=bpy.context.scene
 arm=next(o for o in s.objects if o.type=='ARMATURE')
 if kind=='fbx':restore(arm)
 assert all(k in arm.pose.bones for k in names)
 assert arm.animation_data and arm.animation_data.action
 print('READ',prefix.name,kind,arm.name,len(arm.data.bones),'frames',arm.animation_data.action.frame_range[:],'scale',arm.scale[:],flush=True)
 geo=[]
 ratio=(s.render.fps/s.render.fps_base)/source_rate
 print('RATE',source_rate,s.render.fps/s.render.fps_base,'ratio',ratio,flush=True)
 assert abs(arm.animation_data.action.frame_range[0]-ratio)<.02
 for i in ids:
  timeFrame=(i+1)*ratio
  rounded=round(timeFrame)
  if abs(timeFrame-rounded)<.0005:timeFrame=rounded
  s.frame_set(int(np.floor(timeFrame)),subframe=float(timeFrame%1));bpy.context.view_layer.update()
  geo.append([np.array(arm.matrix_world@arm.pose.bones[k].matrix) for k in names])
 return np.array(geo)
for a in args:
 p=Path(a).resolve();assert p.with_suffix('.ahp').exists()
 n=int(np.fromfile(p.with_suffix('.ahp'),np.int32,count=3)[2]);ids=np.unique(np.round(np.linspace(0,n-1,31)).astype(int))
 source_rate=float(np.fromfile(p.with_suffix('.ahp'),np.float32,count=5)[4])
 A=check(p,'blend',ids)
 B=check(p,'fbx',ids)
 x=A[:,:,:3,3];y=B[:,:,:3,3];mat=A[:,:,:3,:3];oth=B[:,:,:3,:3]
 dist=np.linalg.norm(x-y,axis=-1)*10.
 angle=np.arccos(np.clip(((mat*oth).sum((-1,-2))-1.)*.5,-1,1))*180/np.pi
 print('DELTA mm',np.percentile(dist,[50,95,100]),'deg',np.percentile(angle,[50,95,100]),x[0,1],y[0,1],flush=True)
 if np.max(dist)>1.:raise RuntimeError('FBX differs from the native action')
 (root/'Check'/(p.name+'-blender.json')).write_text(json.dumps(dict(samples=ids.tolist(),bones=len(names),sourceFps=source_rate,fbxImporter='Blender 4.5.17, offset zero, fractional keys normalized by OpenFBX.cmd',maxMm=float(dist.max()),p95Mm=float(np.percentile(dist,95)),maxDeg=float(angle.max())),indent=1))