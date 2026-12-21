import unreal as u,math,json
from pathlib import Path
L=Path('C:/FlowLab/Hands/Take03')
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
stage=D+'L_NightShift'
u.EditorLoadingAndSavingUtils.new_blank_map(False)
sc=get('SM_Lookout');sk=get('SK_Focus');anim=get('AN_Focus')
for asset,k in [(sc,'static_materials'),(sk,'materials')]:
 mats=asset.get_editor_property(k)
 for i,slot in enumerate(mats):
  name=str(slot.get_editor_property('material_slot_name'))
  if name=='Skin':name='Skin03'
  element=slot.copy();element.set_editor_property('material_interface',get('M_'+name));mats[i]=element
 asset.set_editor_property(k,mats);E.save_loaded_asset(asset,False)
obj=spawn(u.StaticMeshActor,'North Ridge | Watch station',0,0,0)
obj.static_mesh_component.set_static_mesh(sc)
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
area('Cool moon',(-53,-22,62),(1,1,10),1.54,(152,206,255),48,68,True)
area('Softbox',(8,-52,49),(0,0,14),1.13,(255,224,198),48,41)
area('Amber silk',(46,-12,56),(0,8,12),1.14,(255,178,117),24,41,True)
area('Cyan edge',(-12,58,47),(0,0,17),2.18,(104,177,228),57,26,True)
area('Lift cold bar',(0,101,119),(0,144,54),1.46,(106,184,255),54,11,True)
area('Left window',(-135,104,79),(0,145,47),3.6,(92,154,220),55,86)
area('Right window',(135,113,59),(0,140,29),2.4,(88,144,203),68,64)
point('Cage filament',(24.5,22,12),.81,(255,137,53),4,97)
point('Red interlock',(-67,129,48),.29,(255,27,5),1.8,29)
point('Radio',(-12,20,11),.045,(54,255,182),1.6,19)
cam=spawn(u.CameraActor,'First person',0,51,48,-90,-30)
cam.camera_component.set_mobility(u.ComponentMobility.MOVABLE)
prop(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0)
prop(cam.camera_component,field_of_view=60.,constrain_aspect_ratio=False,aspect_ratio=1.777778)
spawn(u.PlayerStart,'Entry',0,200,82,-90)
audio=spawn(u.AmbientSound,'Foley | Night Shift',0,5,14)
ac=audio.get_component_by_class(u.AudioComponent);ac.set_sound(get('Field'))
prop(ac,auto_activate=False,allow_spatialization=False,volume_multiplier=.84)
spots=[]
for name,angle,inner,power,shade in [('Reflector',15.,6.,11.75,True),('Spill',32.,12.,1.85,False)]:
 o=spawn(u.SpotLight,name,0,0,-700)
 lc=o.get_component_by_class(u.SpotLightComponent)
 lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,intensity_units=u.LightUnits.CANDELAS,source_radius=1.5,inner_cone_angle=inner,outer_cone_angle=angle,intensity=power,attenuation_radius=670.,cast_shadows=shade,light_color=u.Color(r=226,g=241,b=255,a=255),volumetric_scattering_intensity=1.5)
 spots.append(o)
glow=point('LED bounce',(0,0,-700),.089,(206,238,255),2.65,39)
def emitter(name,mat):
 o=spawn(u.StaticMeshActor,name,0,0,-500)
 c=o.static_mesh_component;c.set_mobility(u.ComponentMobility.MOVABLE)
 c.set_static_mesh(u.load_asset('/Engine/BasicShapes/Sphere'));c.set_material(0,get('M_'+mat))
 c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);prop(c,cast_shadow=False)
 return o
lampFace=emitter('Collimator','Lens')
status=emitter('Power LED','Diode')
print('ACTORS')

for ob,tag in zip([cam,spots[0],spots[1],glow,lampFace,status],['Eyes','SpotA','SpotB','Bloom','Lens','Power']):
 prop(ob,tags=[u.Name(tag)])
actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
data=json.loads((L/'Build/camera.json').read_text())
points=json.loads((L/'Build/status.json').read_text())
(L/'NightShift/Content/Timing/Lamp.csv').write_text(''.join(','.join('%.7f'%x for x in (r+pt))+'\n' for r,pt in zip(data,points)))
actors.select_nothing();world=worlds.get_editor_world()
worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
print('STAGE OK',stage)


