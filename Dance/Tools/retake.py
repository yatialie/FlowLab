import json
import unreal as u
from pathlib import Path
L=Path('C:/FlowLab/Dance')
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
d='/Game/Afterglow'
def prop(o,**kwargs):
 for k,v in kwargs.items():o.set_editor_property(k,v)
 return o
def imp(n,ext,opts=None):
 p=d+'/'+n
 if E.does_asset_exist(p):return u.load_asset(p)
 task=prop(u.AssetImportTask(),automated=True,filename=str(L/'FBX'/(n+ext)),destination_path=d,destination_name=n,replace_existing=False,save=True)
 if opts:
  task.options=opts;task.factory=u.FbxFactory()
 A.import_asset_tasks([task])
 print('IMPORT',n,task.imported_object_paths)
 asset=u.load_asset(p)
 assert asset
 return asset
m=u.load_asset(d+'/SK_Lyra')
opt=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=False,import_animations=True,import_materials=False,import_textures=False,import_as_skeletal=True,skeleton=m.get_editor_property('skeleton'),mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION)
prop(opt.anim_sequence_import_data,import_bone_tracks=True,use_default_sample_rate=False,custom_sample_rate=30,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
seq=imp('AN_Solar','.fbx',opt)
print('CLIP',seq.get_play_length())
ext=u.AnimPoseExtensions
bones=json.loads((L/'Review/bones.json').read_text())
frames=[]
for i in range(round(seq.get_play_length()*30)+1):
 pose=ext.get_anim_pose_at_frame(seq,i,u.AnimPoseEvaluationOptions())
 frame=[]
 for b in bones:
  q=ext.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD).translation
  frame.append([q.x,q.y,q.z])
 frames.append(frame)
(L/'Review/ue.json').write_text(json.dumps(frames))
print('FINAL',len(frames),frames[0][0])
print('TYPES',dir(u.CustomMaterialOutputType),dir(u.MaterialShadingModel))
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
for n in ['L_Afterglow','L_Vertical']:
 assert level.load_level(d+'/'+n)
 matches=[o for o in actors.get_all_level_actors() if isinstance(o,u.SkeletalMeshActor)]
 assert len(matches)==1
 obj=matches[0];obj.modify()
 comp=obj.skeletal_mesh_component;comp.modify()
 data=comp.get_editor_property('animation_data')
 prop(data,anim_to_play=seq,saved_looping=True,saved_playing=True,saved_play_rate=1.)
 prop(comp,animation_data=data)
 assert level.save_current_level()
 print('FINAL',n,comp.get_editor_property('animation_data').get_editor_property('anim_to_play'))

