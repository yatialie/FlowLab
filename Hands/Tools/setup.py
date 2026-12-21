import json
import unreal as u
from pathlib import Path
L=Path('C:/FlowLab/Hands')
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
d='/Game/Watch'
def prop(o,**kwargs):
 for k,v in kwargs.items():o.set_editor_property(k,v)
 return o
def imp(n,ext,opts=None):
 p=d+'/'+n
 if E.does_asset_exist(p):return u.load_asset(p)
 task=prop(u.AssetImportTask(),automated=True,filename=str(L/'Build'/(n+ext)),destination_path=d,destination_name=n,replace_existing=False,save=True)
 if opts:
  task.options=opts;task.factory=u.FbxFactory()
 A.import_asset_tasks([task])
 print('IMPORT',n,task.imported_object_paths)
 asset=u.load_asset(p)
 assert asset
 return asset
opts=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=True,import_animations=False,import_materials=False,import_textures=False,import_as_skeletal=True,create_physics_asset=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH)
prop(opts.skeletal_mesh_import_data,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS,vertex_color_import_option=u.VertexColorImportOption.REPLACE)
m=imp('SK_Watch','.fbx',opts);print('SKELETON',m.get_editor_property('skeleton'),m.get_bounds())
assert E.save_loaded_asset(m.get_editor_property('skeleton'),False)
assert E.save_loaded_asset(m,False)
opt=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=False,import_animations=True,import_materials=False,import_textures=False,import_as_skeletal=True,skeleton=m.get_editor_property('skeleton'),mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION)
prop(opt.anim_sequence_import_data,import_bone_tracks=True,use_default_sample_rate=False,custom_sample_rate=60,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
seq=imp('AN_Watch','.fbx',opt)
print('CLIP',seq.get_play_length())
ext=u.AnimPoseExtensions
bones=json.loads((L/'Build/bones.json').read_text())
frames=[]
for i in range(round(seq.get_play_length()*60)+1):
 pose=ext.get_anim_pose_at_frame(seq,i,u.AnimPoseEvaluationOptions())
 frame=[]
 for b in bones:
  q=ext.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD).translation
  frame.append([q.x,q.y,q.z])
 frames.append(frame)
(L/'Review/ue.json').write_text(json.dumps(frames))
print('FINAL',len(frames),frames[0][0])

print('SLOTS',[str(x.get_editor_property('material_slot_name')) for x in m.get_editor_property('materials')])

opts=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=True,import_animations=False,import_materials=False,import_textures=False,import_as_skeletal=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
prop(opts.static_mesh_import_data,combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
room=imp('SM_Lookout','.fbx',opts)
print('ROOM',room.get_bounds(),[str(x.get_editor_property('material_slot_name')) for x in room.get_editor_property('static_materials')])
wav=imp('Field','.wav');prop(wav,looping=True);E.save_loaded_asset(wav,False)
print('ROOM OK')

