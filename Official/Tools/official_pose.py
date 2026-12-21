import unreal as u,json
from pathlib import Path
L=Path('C:/FlowLab/Official')
def pose(n):
 seq=u.load_asset('/Game/OfficialTakes/'+n)
 opts=u.AnimPoseEvaluationOptions()
 print('OPTIONS',opts)
 ext=u.AnimPoseExtensions
 bones='pelvis spine_01 spine_03 spine_05 neck_01 head upperarm_l upperarm_r lowerarm_l lowerarm_r hand_l hand_r thigh_l thigh_r calf_l calf_r foot_l foot_r ball_l ball_r'.split()
 bones += [f'{f}_0{i}_{s}' for s in ('l','r') for f in ('thumb','index','middle','ring','pinky') for i in (1,2,3)]
 frames=[];axes=[]
 for i in range(round(seq.get_play_length()*30)+1):
  p=ext.get_anim_pose_at_frame(seq,i,opts)
  row=[];r=[]
  for bone in bones:
   ts=ext.get_bone_pose(p,bone,u.AnimPoseSpaces.WORLD)
   loc=ts.translation
   q=ts.rotation
   r.append([q.x,q.y,q.z,q.w])
   row.append([loc.x,loc.y,loc.z])
  frames.append(row);axes.append(r)
 (L/'Results'/n/'ue.json').write_text(json.dumps(dict(bones=bones,xyz=frames,axes=axes)))
 print('POSES',n,len(frames),frames[0][:2])
for n in (L/'Tools/clips.txt').read_text(encoding='utf-8-sig').split():pose(n)
