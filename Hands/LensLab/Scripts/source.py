from pathlib import Path
import unreal as u,json
L=Path(__file__).resolve().parents[1]
opts=u.AnimPoseEvaluationOptions()
ext=u.AnimPoseExtensions
print('FUNCTIONS',dir(ext),opts)
def vec(t):return [t.x,t.y,t.z]
def arr(t):return [*vec(t.translation),*vec(t.rotation),t.rotation.w,*vec(t.scale3d)]
for kind in ['Rifle','Pistol']:
 name=f'/Game/Characters/Mannequins/Anims/{kind}/MM_{kind}_Reload'
 seq=u.load_asset(name);assert seq,name
 print('SEQUENCE',name,seq.get_play_length(),seq.get_editor_property('skeleton'))
 p=ext.get_anim_pose_at_time(seq,0.,opts)
 bones=list(map(str,ext.get_bone_names(p)))
 print('BONES',bones)
 fps=60;duration=seq.get_play_length();steps=round(duration*fps)
 frames=[]
 for i in range(steps+1):
  p=ext.get_anim_pose_at_time(seq,min(i/fps,duration),opts)
  frames.append([arr(ext.get_bone_pose(p,bone,u.AnimPoseSpaces.WORLD))for bone in bones])
 (L/'Reference'/(kind+'.json')).write_text(json.dumps(dict(source=name,length=duration,bones=bones,fps=fps,sequence=frames),separators=(',',':')))
 print('OK',kind,len(bones),len(frames))
print('SOURCES READY')
