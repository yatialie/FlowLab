import unreal as u,math,json
from pathlib import Path
L=Path('C:/FlowLab/Hands')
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
sc=get('SM_Lookout');sk=get('SK_Beacon');anim=get('AN_Beacon')
for asset,k in [(sc,'static_materials'),(sk,'materials')]:
 mats=asset.get_editor_property(k)
 for i,slot in enumerate(mats):
  name=str(slot.get_editor_property('material_slot_name'))
  if name=='Skin':name='Dermis'
  element=slot.copy();element.set_editor_property('material_interface',get('M_'+name));mats[i]=element
 asset.set_editor_property(k,mats);E.save_loaded_asset(asset,False)
obj=spawn(u.StaticMeshActor,'North Ridge | Watch station',0,0,0)
obj.static_mesh_component.set_static_mesh(sc)
actor=spawn(u.SkeletalMeshActor,'Night patrol | Hands and torch',0,0,0)
c=actor.skeletal_mesh_component;c.set_skeletal_mesh_asset(sk)
c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
data=c.get_editor_property('animation_data')
prop(data,anim_to_play=anim,saved_looping=True,saved_playing=True,saved_play_rate=1.)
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
area('Cool moon',(-53,-22,62),(1,1,10),1.88,(137,207,255),32,54,True)
area('Softbox',(8,-52,49),(0,0,14),.82,(255,217,183),38,28)
area('Amber silk',(46,-12,56),(0,8,12),1.35,(255,164,91),22,33,True)
area('Cyan edge',(-12,58,47),(0,0,17),2.39,(87,176,243),57,26,True)
area('Lift cold bar',(0,101,119),(0,144,54),1.12,(106,184,255),54,11,True)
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
prop(ac,auto_activate=True,allow_spatialization=False,volume_multiplier=.84)
spots=[]
for name,angle,inner,power,shade in [('Reflector',15.,6.,14.3,True),('Spill',32.,12.,1.85,False)]:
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
world=worlds.get_editor_world()
assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
seqid='LS_Watch'
if E.does_asset_exist(D+seqid):
 seq=get(seqid)
 while seq.get_bindings():seq.get_bindings()[-1].remove()
else:seq=A.create_asset(seqid,D[:-1],u.LevelSequence,u.LevelSequenceFactoryNew())
seq.set_display_rate(u.FrameRate(60,1));seq.set_playback_start(0);seq.set_playback_end(720)
def track(o):
 bind=seq.add_possessable(o);tr=bind.add_track(u.MovieScene3DTransformTrack)
 sec=tr.add_section();sec.set_range(0,721)
 return bind,sec.get_all_channels()
def key(c,i,v):c.add_key(u.FrameNumber(i),float(v),interpolation=u.MovieSceneKeyInterpolation.LINEAR)
def xf(ch,i,v):
 for c,x in zip(ch,v+[1.,1.,1.]):key(c,i,x)
data=json.loads((L/'Build/camera.json').read_text())
bc,cc=track(cam)
fob=seq.add_possessable(cam.camera_component);fob.set_parent(bc)
ft=fob.add_track(u.MovieSceneFloatTrack);ft.set_property_name_and_path('FieldOfView','FieldOfView')
fs=ft.add_section();fs.set_range(0,721);fc=fs.get_all_channels()[0]
sl=[track(s)[1] for s in spots];gl=track(glow)[1]
di=track(status)[1];lens=track(lampFace)[1];points=json.loads((L/'Build/status.json').read_text())
last=None
for i,row in enumerate(data):
 pos=vec(row[:3]);target=vec(row[3:6]);p,y=face([b-a for a,b in zip(pos,target)])
 xf(cc,i,pos+[row[7],p,y]);key(fc,i,row[6])
 lamp=vec(row[8:11]);axis=vec(row[-3:]);p,y=face(axis)
 if last!=None:y+=round((last-y)/360.)*360.
 last=y
 for ch,dist in zip(sl+[gl],[13.66,13.72,14.2]):
  loc=[v+dist*d for v,d in zip(lamp,axis)] if i>=213 else [0.,0.,-790.]
  xf(ch,i,loc+[0.,p,y])
 on=1. if i>=213 else .001
 for ch,val in zip(di,vec(points[i])+[0,0,0]+[.0033*on]*3):key(ch,i,val)
 tip=[v+13.11*d for v,d in zip(lamp,axis)]
 for ch,val in zip(lens,tip+[0.,p-90.,y,.0565*on,.0565*on,.0029*on]):key(ch,i,val)
E.save_loaded_asset(seq,False)
director=spawn(u.LevelSequenceActor,'Lens and illumination',0,0,0)
director.set_sequence(seq)
cfg=director.get_editor_property('playback_settings')
loops=u.MovieSceneSequenceLoopCount();loops.set_editor_property('value',-1)
prop(cfg,auto_play=True,loop_count=loops)
director.set_editor_property('playback_settings',cfg)
actors.select_nothing();world=worlds.get_editor_world()
if hasattr(worlds,'set_level_viewport_camera_info'):worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
assert level.save_current_level()
print('STAGE OK',stage)

