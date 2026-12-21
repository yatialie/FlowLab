import unreal as u,math,json
from pathlib import Path
L=Path(__file__).resolve().parents[1]
D='/Game/Watch/'
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
worlds=u.get_editor_subsystem(u.UnrealEditorSubsystem)
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
V=u.Vector;R=u.Rotator
def prop(o,**kw):
 for k,v in kw.items():o.set_editor_property(k,v)
 return o
def spawn(cls,name,x,y,z,yaw=0,pitch=0,roll=0):
 obj=actors.spawn_actor_from_class(cls,V(x,y,z),R(roll=roll,pitch=pitch,yaw=yaw))
 obj.set_actor_label(name);return obj
def get(n):
 a=u.load_asset(D+n);assert a,n;return a
def vec(a):return [a[0],-a[1],a[2]]
def face(a):return [math.degrees(math.atan2(a[2],math.hypot(a[0],a[1]))),math.degrees(math.atan2(a[1],a[0]))]
lab='Contour8'
d='/Game/Watch'
def imp(n,ext,opts=None):
 p=d+'/'+n
 if E.does_asset_exist(p):return u.load_asset(p)
 task=prop(u.AssetImportTask(),automated=True,filename=str(L/'Assets'/(n+ext)),destination_path=d,destination_name=n,replace_existing=False,save=True)
 if opts:
  task.options=opts;task.factory=u.FbxFactory()
 A.import_asset_tasks([task])
 print('IMPORT',n,task.imported_object_paths)
 asset=u.load_asset(p)
 assert asset
 return asset
opts=prop(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=True,import_animations=False,import_materials=False,import_textures=False,import_as_skeletal=True,create_physics_asset=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH)
prop(opts.skeletal_mesh_import_data,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS,vertex_color_import_option=u.VertexColorImportOption.REPLACE)
m=imp('SK_'+lab,'.fbx',opts);print('SKELETON',m.get_editor_property('skeleton'),m.get_bounds())
assert E.save_loaded_asset(m.get_editor_property('skeleton'),False)
assert E.save_loaded_asset(m,False)

stage=D+'L_Ego'
u.EditorLoadingAndSavingUtils.new_blank_map(False)
sk=get('SK_'+lab);mats=sk.get_editor_property('materials')
for i,slot in enumerate(mats):
 name=str(slot.get_editor_property('material_slot_name'))
 print('Mat slot',name)
 element=slot.copy();element.set_editor_property('material_interface',get('M_'+name));mats[i]=element
sk.set_editor_property('materials',mats);E.save_loaded_asset(sk,False)
actor=spawn(u.SkeletalMeshActor,'Hands | live pose stream',0,0,0)
prop(actor,tags=[u.Name('Performer')])
c=actor.skeletal_mesh_component;c.set_skeletal_mesh_asset(sk)
prop(c,bounds_scale=10.0)
cube=u.load_asset('/Engine/BasicShapes/Cube')
def box(name,x,y,z,w,d,h,mat):
 b=spawn(u.StaticMeshActor,name,x,-y,z)
 t=b.static_mesh_component;t.set_static_mesh(cube)
 t.set_material(0,get(mat));t.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
 b.set_actor_scale3d(V(w*.01,d*.01,h*.01));return b
# Neutral distance grid, independent of the source scene and hand poses. 10 cm spacing.
box('Bench | depth reference',0,104,0,516,6,342,'M_Measure')
def area(name,pos,target,val,rgb,w,h,casts=False):
 pitch,yaw=face(vec([b-a for a,b in zip(pos,target)]));o=spawn(u.RectLight,name,*vec(pos),yaw,pitch)
 lc=o.get_component_by_class(u.RectLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_width=w,source_height=h,attenuation_radius=340.,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=casts)
 if casts:
  prop(lc,shadow_bias=.18,shadow_slope_bias=.40,contact_shadow_length=0.)
 return lc
def point(name,pos,val,rgb,radius,reach):
 o=spawn(u.PointLight,name,*vec(pos))
 lc=o.get_component_by_class(u.PointLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_radius=radius,attenuation_radius=reach,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=False)
 return o


area('Large softbox',(-42,12,53),(0,38,0),3.16,(249,225,208),46,32,True)
area('Soft return',(44,16,21),(0,44,-4),1.91,(212,229,255),38,41)
area('Edge',(-23,89,23),(2,47,-8),2.85,(144,202,250),68,18,True)
area('Apron',(8,11,-49),(2,51,1),1.15,(254,186,135),33,35)
area('Top strip',(16,40,69),(1,53,-2),1.7,(209,229,248),67,28)
point('Studio back',(-37,70,41),1.65,(111,192,241),20,93)
point('Studio gold',(64,72,-14),.56,(250,183,113),12,58)
cam=spawn(u.CameraActor,'First person',0,0,0,-90,0)
cam.camera_component.set_mobility(u.ComponentMobility.MOVABLE)
prop(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0,tags=[u.Name('Eyes')])
prop(cam.camera_component,field_of_view=95.,constrain_aspect_ratio=True,aspect_ratio=1.777778)
spawn(u.PlayerStart,'Viewer',0,86,54,-90)
actors.select_nothing();world=worlds.get_editor_world()
worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
print('STAGE OK',stage)
