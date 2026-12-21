import unreal as u,math,json
from pathlib import Path
L=Path('C:/FlowLab/Hands/Take03/Key')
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
stage=D+'L_Key'
u.EditorLoadingAndSavingUtils.new_blank_map(False)
sc=get('SM_Catalog');sk=get('SK_Tumbler');anim=get('AN_Tumbler')
for asset,k in [(sc,'static_materials'),(get('SM_Shutter'),'static_materials'),(sk,'materials')]:
 mats=asset.get_editor_property(k)
 for i,slot in enumerate(mats):
  name=str(slot.get_editor_property('material_slot_name'))
  if name=='Skin':name='Skin03'
  if name=='Gold':name='Tungsten'
  element=slot.copy();element.set_editor_property('material_interface',get('M_'+name));mats[i]=element
 asset.set_editor_property(k,mats);E.save_loaded_asset(asset,False)
obj=spawn(u.StaticMeshActor,'North Ridge | Watch station',0,0,0)
obj.static_mesh_component.set_static_mesh(sc)
leaf=spawn(u.StaticMeshActor,'Archive leaf',61,-38,0)
leaf.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
leaf.static_mesh_component.set_static_mesh(get('SM_Shutter'))
prop(leaf,tags=[u.Name('Leaf')])
actor=spawn(u.SkeletalMeshActor,'Night patrol | Hands and torch',0,0,0)
c=actor.skeletal_mesh_component;c.set_skeletal_mesh_asset(sk)
c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
data=c.get_editor_property('animation_data')
prop(data,anim_to_play=anim,saved_looping=False,saved_playing=False,saved_play_rate=1.)
prop(c,animation_data=data,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,bounds_scale=4.0)
def area(name,pos,target,val,rgb,w,h,casts=False):
 pitch,yaw=face(vec([b-a for a,b in zip(pos,target)]));o=spawn(u.RectLight,name,*vec(pos),yaw,pitch)
 lc=o.get_component_by_class(u.RectLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_width=w,source_height=h,attenuation_radius=340.,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=casts)
 return lc
def point(name,pos,val,rgb,radius,reach):
 o=spawn(u.PointLight,name,*vec(pos))
 lc=o.get_component_by_class(u.PointLightComponent);lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,source_radius=radius,attenuation_radius=reach,intensity=val*.115,light_color=u.Color(r=rgb[0],g=rgb[1],b=rgb[2],a=255),cast_shadows=False)
 return o
area('Kiosk',(-32,-17,43),(5,3,7),1.11,(255,187,113),28,21,True)
area('Ceiling',(3,21,66),(0,6,7),1.22,(151,214,255),29,26,True)
area('Bounce',(27,-21,24),(2,5,15),.62,(217,224,255),25,31)
area('Plunge',(-29,5,52),(-6,33,31),0.84,(255,207,152),22,26,True)
area('Sun',(55,10,60),(-4,36,31),1.39,(110,175,255),16,47,False)
jamb=point('Interlock',(-22,29.15,39),.095,(255,42,9),1,36)
prop(jamb,tags=[u.Name('Jamb')])
o=spawn(u.StaticMeshActor,'Unlocked',-22,-30.69,39)
c=o.static_mesh_component;c.set_mobility(u.ComponentMobility.MOVABLE)
c.set_static_mesh(u.load_asset('/Engine/BasicShapes/Sphere'));c.set_material(0,get('M_Mint'))
c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);prop(c,cast_shadow=False)
prop(o,tags=[u.Name('Unlocked')]);o.set_actor_scale3d(V(.023,.0051,.023))
area('Atrium',(17,203,115),(10,211,20),14.,(164,211,255),112,119,True)
area('West',(12,92,96),(-52,109,14),8.5,(255,167,84),72,48,True)
area('East',(25,110,90),(92,118,10),8.7,(255,177,88),74,42,True)
area('Haze',(16,316,62),(1,40,33),24.,(124,201,255),78,117)
point('Hallway',(18,118,18),3.,(253,182,99),12,160)
point('Small',(2,75,48),1.12,(255,165,68),6,94)
cam=spawn(u.CameraActor,'First person',-3,33,25,-81,-23)
cam.camera_component.set_mobility(u.ComponentMobility.MOVABLE)
prop(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0,tags=[u.Name('Eyes')])
prop(cam.camera_component,field_of_view=54.,constrain_aspect_ratio=False,aspect_ratio=1.777778)
spawn(u.PlayerStart,'Entry',0,157,82,-90)
audio=spawn(u.AmbientSound,'Lock, key and hinges',0,-5,14)
ac=audio.get_component_by_class(u.AudioComponent);ac.set_sound(get('KeySound'))
prop(ac,auto_activate=False,allow_spatialization=False,volume_multiplier=.8)
actors.select_nothing();world=worlds.get_editor_world()
worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
print('STAGE OK',stage)
