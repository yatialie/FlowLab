import unreal as u,math,json
from pathlib import Path
L=Path('C:/FlowLab/Hands/Take05')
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
lab=(L/'Build'/'load.txt').read_text(encoding='utf-8-sig').strip()
stage=D+'L_Letter'
if not E.does_asset_exist(D+'Folio'):
 task=prop(u.AssetImportTask(),automated=True,filename=str(L/'Build/Folio.wav'),destination_path='/Game/Watch',destination_name='Folio',replace_existing=False,save=True)
 A.import_asset_tasks([task])
 wav=get('Folio');prop(wav,looping=False);E.save_loaded_asset(wav,False)
u.EditorLoadingAndSavingUtils.new_blank_map(False)
sc=get('SM_Post');sk=get('SK_'+lab);anim=get('AN_'+lab)
for asset,k in [(sc,'static_materials'),(sk,'materials')]:
 mats=asset.get_editor_property(k)
 for i,slot in enumerate(mats):
  name=str(slot.get_editor_property('material_slot_name'))
  print('Mat slot',name)
  element=slot.copy();element.set_editor_property('material_interface',get('M_'+name));mats[i]=element
 asset.set_editor_property(k,mats);E.save_loaded_asset(asset,False)
obj=spawn(u.StaticMeshActor,'Night clerk',0,0,0)
obj.static_mesh_component.set_static_mesh(sc)
actor=spawn(u.SkeletalMeshActor,'Archive letter | performance',0,0,0)
c=actor.skeletal_mesh_component;c.set_skeletal_mesh_asset(sk)
c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
data=c.get_editor_property('animation_data')
prop(data,anim_to_play=anim,saved_looping=False,saved_playing=False,saved_play_rate=1.)
prop(c,animation_data=data,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,bounds_scale=4.0)
def area(name,pos,target,val,rgb,w,h,casts=False):
 pitch,yaw=face(vec([b-a for a,b in zip(pos,target)]));o=spawn(u.RectLight,name,*vec(pos),yaw,pitch)
 lc=o.get_component_by_class(u.RectLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_width=w,source_height=h,attenuation_radius=340.,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=casts)
 if casts:
  prop(lc,shadow_bias=.18,shadow_slope_bias=.40,contact_shadow_length=.011)
 return lc
def point(name,pos,val,rgb,radius,reach):
 o=spawn(u.PointLight,name,*vec(pos))
 lc=o.get_component_by_class(u.PointLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_radius=radius,attenuation_radius=reach,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=False)
 return o

area('Lamp',(32,9,41),(1,2,0),.95,(255,202,153),24,26,True)
area('Top silk',(-24,-9,60),(0,0,0),1.19,(207,222,255),32,42,True)
area('Camera fill',(0,-40,36),(0,1,7),.56,(255,221,193),24,27)
area('Cold rim',(-22,43,41),(-4,0,13),1.04,(147,195,255),41,21,True)
area('Raking light',(-48,2,21),(0,3,2),.55,(147,193,231),19,15)
area('Clerk',(0,23,35),(2,42,11),.62,(255,182,105),44,12)
point('Filament',(28.5,17.5,12),1.04,(255,136,57),4,95)
cam=spawn(u.CameraActor,'First person',0,34.4,44.8,-89,-53)
cam.camera_component.set_mobility(u.ComponentMobility.MOVABLE)
prop(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0,tags=[u.Name('Eyes')])
prop(cam.camera_component,field_of_view=51.,constrain_aspect_ratio=False,aspect_ratio=1.777778)
spawn(u.PlayerStart,'Entry',0,157,82,-90)
audio=spawn(u.AmbientSound,'Cloth and paper',0,-5,14)
ac=audio.get_component_by_class(u.AudioComponent);ac.set_sound(get('Folio'))
prop(ac,auto_activate=False,allow_spatialization=False,volume_multiplier=.72)
actors.select_nothing();world=worlds.get_editor_world()
worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
print('STAGE OK',stage)
