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
opts=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=True,import_animations=False,import_materials=False,import_textures=False,import_as_skeletal=True,create_physics_asset=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH)
prop(opts.skeletal_mesh_import_data,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS,vertex_color_import_option=u.VertexColorImportOption.REPLACE)
m=imp('SK_Aster','.fbx',opts);print('SKELETON',m.get_editor_property('skeleton'),m.get_bounds())
for n in ('T_Aster','T_Aster_N'):
 tex=imp(n,'.jpg')
 if n.endswith('_N'):
  prop(tex,compression_settings=u.TextureCompressionSettings.TC_NORMALMAP,srgb=False,flip_green_channel=True)
 else:prop(tex,srgb=True)
 E.save_loaded_asset(tex,False)
 print('TEXTURE',n,tex.blueprint_get_size_x())
print('DONE')

