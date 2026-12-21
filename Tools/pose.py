import unreal as u,json
from pathlib import Path
L=Path('C:/FlowLab')
def pose(n):
 seq=u.load_asset('/Game/Takes/'+n)
 opts=u.AnimPoseEvaluationOptions()
 print('OPTIONS',opts)
 ext=u.AnimPoseExtensions
 bones='pelvis spine_01 spine_03 spine_05 neck_01 head upperarm_l upperarm_r lowerarm_l lowerarm_r hand_l hand_r thigh_l thigh_r calf_l calf_r foot_l foot_r ball_l ball_r'.split()
 frames=[]
 for i in range(round(seq.get_play_length()*30)+1):
  p=ext.get_anim_pose_at_frame(seq,i,opts)
  row=[]
  for bone in bones:
   loc=ext.get_bone_pose(p,bone,u.AnimPoseSpaces.WORLD).translation
   row.append([loc.x,loc.y,loc.z])
  frames.append(row)
 (L/'Results'/n/'ue.json').write_text(json.dumps(dict(bones=bones,xyz=frames)))
 print('POSES',n,len(frames),frames[0][:2])
for n in (L/'Tools/clips.txt').read_text(encoding='utf-8-sig').split():pose(n)

