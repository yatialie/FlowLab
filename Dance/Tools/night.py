import unreal as u,os,math,json
from pathlib import Path
L=Path('C:/FlowLab/Dance');D='/Game/Afterglow/'
V=u.Vector;R=u.Rotator
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
worlds=u.get_editor_subsystem(u.UnrealEditorSubsystem)
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
def prop(o,**kw):
 for k,v in kw.items():o.set_editor_property(k,v)
 return o
def spawn(cls,name,x,y,z,yaw=0,pitch=0,roll=0):
 obj=actors.spawn_actor_from_class(cls,V(x,y,z),R(roll=roll,pitch=pitch,yaw=yaw))
 obj.set_actor_label(name);return obj
def get(n):
 a=u.load_asset(D+n);assert a,n;return a
anim=get('AN_Afterglow');sk=get('SK_Lyra')
mat={n:get('M_'+n) for n in ['Lyra','Rose','Mango','Ice','Dusk','Bar','Brushed','Smoke','Eclipse','Mirror']}
cube=u.load_asset('/Engine/BasicShapes/Cube')
for portrait in (False,True):
 stage=D+('L_Vertical' if portrait else 'L_Afterglow')
 u.EditorLoadingAndSavingUtils.new_blank_map(False)
 def panel(name,x,y,z,w,d,h,material,yaw=0,tilt=0,collide=False):
  obj=spawn(u.StaticMeshActor,name,x,y,z,yaw,tilt);c=obj.static_mesh_component
  c.set_static_mesh(cube);c.set_material(0,mat[material]);obj.set_actor_scale3d(V(w/100.,d/100.,h/100.))
  if not collide:c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
  return obj
 panel('Basalt dance floor',0,0,-6,2700,2900,12,'Mirror',collide=True)
 panel('Solar array',0,369,290,3200,14,950,'Eclipse')
 for sign in [-1,1]:
  hue='Ice' if sign==1 else 'Rose'
  for j in range(6):
   px=sign*(211+32*j);py=326-64*j;dz=270+68*math.cos(.95*j)
   panel('Fin',px,py,dz*.5,47,38,dz,'Brushed',sign*24)
   panel('Strip',px-sign*11,py-25,dz*.5,2.3,2,dz-18,hue)
   panel('Reflector',px+sign*4,py-26,dz*.5,4,2,dz-7,'Smoke')
   panel('Edge',px+sign*8,py-26,dz*.5,.65,2,dz-3,'Mango' if sign==-1 else 'Ice')
   panel('Footlight',sign*(189+10*j),py-34,13,17.,20.,26.,'Smoke')
   panel('Footlight glass',sign*(189+10*j),py-45,15,11.,1.,10.,hue)
  for j in range(3):
   panel('Runway',sign*(145+25*j),24,.055,1.05 if j==0 else .29,568,.06,hue if j==0 else 'Dusk')
  for j in range(3):
   yy=195+40*j
   panel('Riser',0,yy,3.8*(j+1),401,39,7.6*(j+1),'Smoke') if sign==1 else None
   panel('Cove',sign*100,yy-19.9,7.6*(j+1)-2,199.95,.45,.7,hue if j!=1 else 'Mango')
  for j in range(14):
   x=sign*(73.+j*8.15);z=23+7.5*(math.sin(j*1.23)**2)+.49*j
   panel('Foot lamp body',x,299,z,5.,9.,2*z-38,'Brushed')
   panel('Foot lamp lens',x,293.8,z,2.3,1.2,2*z-42,'Mango' if j%3==0 else hue)
 actor=spawn(u.SkeletalMeshActor,'Lyra  •  Afterglow',0,0,0,180)
 c=actor.skeletal_mesh_component;c.set_skeletal_mesh_asset(sk);c.set_material(0,mat['Lyra'])
 c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
 data=c.get_editor_property('animation_data')
 prop(data,anim_to_play=anim,saved_looping=True,saved_playing=True,saved_play_rate=1.)
 prop(c,animation_data=data,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,bounds_scale=2.0)
 def area(name,x,y,z,strength,color,w,h,casts=False):
  v=V(-x,-y,96.-z); fade=math.hypot(x,y)
  obj=spawn(u.RectLight,name,x,y,z,math.degrees(math.atan2(-y,-x)),math.degrees(math.atan2(96-z,fade)))
  lc=obj.get_component_by_class(u.RectLightComponent)
  lc.set_mobility(u.ComponentMobility.MOVABLE)
  prop(lc,source_width=w,source_height=h,attenuation_radius=960.,intensity=strength,light_color=u.Color(*color,255),cast_shadows=casts)
  return lc
 area('Silk key',148,-237,245,11.,(255,232,211),164,170,True)
 area('Eye light',-72,-269,167,4.8,(225,230,255),183,110)
 area('Rim • pink',-144,97,175,26.,(255,56,97),40,246)
 area('Rim • blue',142,83,179,22.,(54,177,255),40,224)
 area('Crown',0,98,300,14.,(255,142,80),128,96)
 sun=spawn(u.DirectionalLight,'Hard shadow',0,0,300,65,-59)
 sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
 prop(sun.light_component,intensity=.83,light_color=u.Color(237,226,255,255),light_source_angle=3.5)
 cam=spawn(u.CameraActor,'Master',0,-455,101,90,-1.7)
 cam.camera_component.set_mobility(u.ComponentMobility.MOVABLE)
 prop(cam,auto_activate_for_player=u.AutoReceiveInput.PLAYER0)
 prop(cam.camera_component,field_of_view=21.0 if portrait else 49.3,constrain_aspect_ratio=False,aspect_ratio=.5625 if portrait else 1.777778)
 spawn(u.PlayerStart,'Entry',0,-727,100,90)
 actors.select_nothing(); world=worlds.get_editor_world()
 if hasattr(worlds,'set_level_viewport_camera_info'):worlds.set_level_viewport_camera_info(cam.get_actor_location(),cam.get_actor_rotation())
 assert u.EditorLoadingAndSavingUtils.save_map(world,stage)
 print('STAGE',stage,anim.get_play_length())

