from pathlib import Path
import unreal as u,json
L=Path(__file__).resolve().parents[1]
e=u.AnimPoseExtensions
print('REST DEF',e.get_ref_bone_pose.__doc__)
seq=u.load_asset('/Game/Characters/Mannequins/Anims/Rifle/MM_Rifle_Reload')
p=e.get_anim_pose_at_time(seq,0.,u.AnimPoseEvaluationOptions())
def data(t):
 pos=t.translation;q=t.rotation
 return [pos.x,pos.y,pos.z,q.x,q.y,q.z,q.w]
names=['root']+json.loads((L/'QA/names.json').read_text())
bones=[data(e.get_ref_bone_pose(p,k,u.AnimPoseSpaces.WORLD)) for k in names]
(L/'QA/neutral.json').write_text(json.dumps(dict(bones=names,transforms=bones)))
print('BIND POSE READY',len(bones))
