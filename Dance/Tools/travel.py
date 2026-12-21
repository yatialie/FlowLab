import unreal as u,math,json
from pathlib import Path
L=Path('C:/FlowLab/Dance');D='/Game/Afterglow/'
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
def prop(o,**kw):
 for k,v in kw.items():o.set_editor_property(k,v)
 return o
snd=D+'Neon104'
if not E.does_asset_exist(snd):
 t=prop(u.AssetImportTask(),automated=True,filename=str(L/'FBX/Neon104.wav'),destination_path='/Game/Afterglow',destination_name='Neon104',replace_existing=False,save=True)
 A.import_asset_tasks([t])
sound=u.load_asset(snd);assert sound
sound.set_editor_property('looping',True)
E.save_loaded_asset(sound,False)
print('DATA',sound.get_duration() if hasattr(sound,'get_duration') else sound)
for vertical in [False,True]:
 name='L_Vertical' if vertical else 'L_Afterglow'
 assert level.load_level(D+name)
 objs={o.get_actor_label():o for o in actors.get_all_level_actors()}
 cam=objs['Master']
 pp=cam.camera_component.get_editor_property('post_process_settings')
 prop(pp,override_bloom_intensity=True,bloom_intensity=.51,override_vignette_intensity=True,vignette_intensity=.32,override_motion_blur_amount=True,motion_blur_amount=.0,override_scene_fringe_intensity=True,scene_fringe_intensity=0.)
 prop(cam.camera_component,post_process_settings=pp,aspect_ratio=.75 if vertical else 16./9.,field_of_view=21.4 if vertical else 48.8)
 audio=objs.get('104 BPM')
 if not audio:
  audio=actors.spawn_actor_from_class(u.AmbientSound,u.Vector(0,0,98));audio.set_actor_label('104 BPM')
 ac=audio.get_component_by_class(u.AudioComponent);ac.set_sound(sound)
 prop(ac,auto_activate=True,allow_spatialization=False,volume_multiplier=.69)
 assert level.save_current_level()
 print('DATA audio saved')
 trackid='LS_'+name[2:]+'Cam'
 if E.does_asset_exist(D+trackid):
  seq=u.load_asset(D+trackid)
  for old in seq.get_bindings():old.remove()
 else:seq=A.create_asset(trackid,'/Game/Afterglow',u.LevelSequence,u.LevelSequenceFactoryNew())
 seq.set_display_rate(u.FrameRate(30,1));seq.set_playback_start(0);seq.set_playback_end(483)
 bind=seq.add_possessable(cam)
 track=bind.add_track(u.MovieScene3DTransformTrack);sec=track.add_section();sec.set_range(0,484)
 channels=sec.get_all_channels()
 print('KEYS',len(channels),[str(c.get_name()) for c in channels])
 data=json.loads((L/'Review/ue.json').read_text())
 def focus(t):
  weights=[math.exp(-.5*((k-t)/13)**2) for k in range(len(data))]
  x=sum(-v[0][0]*w for v,w in zip(data,weights))/sum(weights)
  y=sum(-v[0][1]*w for v,w in zip(data,weights))/sum(weights)
  return x,y
 for i in range(0,485,4):
  t=i/483;fi=2*math.pi*t
  fx,fy=focus(i)
  az=math.sin(fi+.22)*.113-math.sin(2*fi)*.031
  if vertical:az*=.60
  radius=(439 if vertical else 448)+11*math.sin(2*fi+.7)+9*math.cos(fi+.2)
  tx=fx*(.83 if vertical else .53);ty=fy*.68
  z=107+21*math.cos(fi-.12)-14*math.sin(2*fi)
  at=89.+3.*math.cos(fi-.35)
  x=tx+radius*math.sin(az);y=ty-radius*math.cos(az)
  values=[x,y,z,0.,math.degrees(math.atan2(at-z,radius)),90+math.degrees(az),1.,1.,1.]
  for c,v in zip(channels,values):c.add_key(u.FrameNumber(i),float(v),interpolation=u.MovieSceneKeyInterpolation.LINEAR)
 E.save_loaded_asset(seq,False)
 director=objs.get('Camera motion')
 if not director:
  director=actors.spawn_actor_from_class(u.LevelSequenceActor,u.Vector(0,-440,0))
  director.set_actor_label('Camera motion')
 director.set_sequence(seq)
 cfg=director.get_editor_property('playback_settings')
 loops=u.MovieSceneSequenceLoopCount();loops.set_editor_property('value',-1)
 prop(cfg,auto_play=True,loop_count=loops)
 director.set_editor_property('playback_settings',cfg)
 actors.select_nothing()
 assert level.save_current_level()
 print('SEQ',name,seq)

