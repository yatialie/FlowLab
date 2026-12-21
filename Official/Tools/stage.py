import unreal as u,os,json,math
from pathlib import Path
L=Path('C:/FlowLab/Official')
V=u.Vector;R=u.Rotator
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
def setp(o,**props):
 for k,v in props.items():o.set_editor_property(k,v)
 return o
def spawn(cls,label,x,y,z,yaw=0,pitch=0):
 obj=actors.spawn_actor_from_class(cls,V(x,y,z),R(roll=0,pitch=pitch,yaw=yaw))
 obj.set_actor_label(label)
 return obj
sk=u.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
skeleton=sk.get_editor_property('skeleton')
def animation(name):
 path='/Game/OfficialTakes/'+name
 if E.does_asset_exist(path) and not (L/('Tools/'+name+'.replace')).exists():return u.load_asset(path)
 f=str(L/'Results'/name/(name+'.fbx'))
 opt=setp(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=False,import_animations=True,import_materials=False,import_textures=False,import_as_skeletal=True,skeleton=skeleton,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION)
 data=opt.anim_sequence_import_data
 setp(data,import_bone_tracks=True,use_default_sample_rate=False,custom_sample_rate=30,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
 task=setp(u.AssetImportTask(),automated=True,filename=f,destination_path='/Game/OfficialTakes',destination_name=name,replace_existing=True,save=True,options=opt)
 task.factory=u.FbxFactory()
 A.import_asset_tasks([task])
 print('IMPORTED',name,task.imported_object_paths)
 seq=next(o for o in task.get_objects() if isinstance(o,u.AnimSequence))
 print('LENGTH',name,seq.get_play_length())
 return seq
names=(L/'Tools/clips.txt').read_text(encoding='utf-8-sig').split()
seqs=[animation(n) for n in names]
u.EditorLoadingAndSavingUtils.new_blank_map(False)
cube=u.load_asset('/Engine/BasicShapes/Cube')
base=u.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
def material(name,c):
 path='/Game/StageMaterials/'+name
 if E.does_asset_exist(path):return u.load_asset(path)
 mat=A.create_asset(name,'/Game/StageMaterials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 u.MaterialEditingLibrary.set_material_instance_parent(mat,base)
 print('color',name,u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mat,'Color',u.LinearColor(*c,1.)))
 E.save_loaded_asset(mat)
 return mat
floor=material('Slate',(.079,.104,.14))
dark=material('Midnight',(.023,.035,.056))
pale=material('Silver',(.33,.42,.53))
palette=[material('Glacier',(.07,.67,.82)),material('Melon',(.96,.36,.12)),material('Mint',(.11,.75,.48))]
def box(label,xyz,dims,mat):
 a=spawn(u.StaticMeshActor,label,*xyz)
 c=a.static_mesh_component
 c.set_static_mesh(cube);c.set_material(0,mat);a.set_actor_scale3d(V(*[v/100 for v in dims]))
 return a
def lettering(msg,xyz,size,col):
 a=spawn(u.TextRenderActor,msg,*xyz,-90)
 c=a.get_component_by_class(u.TextRenderComponent)
 c.set_text(msg);c.set_world_size(size);c.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
 c.set_text_render_color(u.Color(*col,255))
 return a
box('Ground',(0,0,-10),(3000,2400,18),dark)
box('Wall',(0,344,220),(2800,18,760),dark)
for i,(n,seq) in enumerate(zip(names,seqs)):
 a=((len(names)-1)/2-i)*388
 box('Stage '+n,(a,0,-1.55),(384,640,3),floor)
 for j in range(-3,4):
  box('grid',(a+j*50,0,.03),(.65,640,.06),dark)
 for j in range(-6,7):box('grid',(a,j*50,.03),(384,.65,.06),dark)
 box('Edge',(a,-178,.01),(343,2,.1),palette[i])
 box('Back',(a,328,158),(378,10,320),floor)
 box('Stripe',(a,321,221),(352,3,2.5),palette[i])
 lettering('FLOWHMR    +    MANO', (a,317,299),14,(180,227,237))
 lettering('%02d   /   %s'%(i+1,n.upper()),(a,317,264),38,(235,245,255))
 info=json.loads((L/'Results'/n/'check.json').read_text())
 center=[(lo+hi)*50 for lo,hi in zip(info['min'],info['max'])]
 rig=spawn(u.SkeletalMeshActor,n,a*.876+center[0],-center[1],0,160 if n=='Squat' else 180)
 c=rig.skeletal_mesh_component
 c.set_skeletal_mesh_asset(sk)
 c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
 ad=c.get_editor_property('animation_data')
 setp(ad,anim_to_play=seq,saved_looping=True,saved_playing=True,saved_play_rate=1.)
 c.set_editor_property('animation_data',ad)
 c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
 print('CLIP',n,seq.get_play_length(),ad)
sun=spawn(u.DirectionalLight,'Key',0,-650,600,62,-50)
sun.light_component.set_editor_property('intensity',2.65)
for j,(x,y,z,yaw,pitch,intensity,co) in enumerate([(-480,-350,310,47,-25,400000,(213,231,255)),(470,-320,300,135,-25,335000,(255,227,198)),(0,250,375,-90,-41,390000,(121,210,255))]):
 light=spawn(u.RectLight,'Softbox '+str(j),x,y,z,yaw,pitch)
 lc=light.get_component_by_class(u.RectLightComponent)
 setp(lc,source_width=380.,source_height=200.,attenuation_radius=1350.,intensity=float(intensity)/23500,light_color=u.Color(*co,255),cast_shadows=False)
cam=spawn(u.CameraActor,'Front view',0,-902 if len(names)>1 else -520,159,90,-2.45 if len(names)>1 else -8.5)
setp(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0)
setp(cam.camera_component,field_of_view=60.0 if len(names)>1 else 48.0,constrain_aspect_ratio=False)
spawn(u.PlayerStart,'Start',0,-1110,126,90)
actors.select_nothing()
level.set_current_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation()) if hasattr(level,'set_current_level_viewport_camera_info') else None
stage='/Game/Stages/'+('L_OfficialHands' if len(names)>1 else 'L_'+names[0])
assert u.EditorLoadingAndSavingUtils.save_map(u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world(),stage)
print('STAGE READY',stage)
exec((L/'Tools/pose.py').read_text(encoding='utf8'))
