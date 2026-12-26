"""Bake the native Manny tracks unchanged. Move the constant viewer basis to the otherwise absent root track for the stock Deck actor."""
from pathlib import Path
import sys,json,hashlib,math
import unreal as u
root=Path(__file__).resolve().parents[1]
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==root/'Stage'
old=root/'Reference/Game01Old'
sys.path.insert(0,str(old))
from ue_motion import import_character
keys=['pelvis','hand_l','hand_r','index_03_l','index_03_r','foot_l','foot_r','head','upperarm_l','upperarm_r','lowerarm_l','lowerarm_r','thigh_l','thigh_r','calf_l','calf_r','ball_l','ball_r']
ext=u.AnimPoseExtensions
opts=u.AnimPoseEvaluationOptions()
basis0=None
for i in range(1,17):
    d=old/('B%02d'%i)
    result=json.loads((d/'result.json').read_text(encoding='utf-8'))
    assert result['stage']=='ok'
    raw=(d/'Manny.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==result['trackHash']
    a=json.loads(raw)
    assert 'root' not in a['tracks'] and a['rate']==120 and a['frames']==(result['frames']-1)*4
    if basis0 is None:basis0=a['basis']
    assert a['basis']==basis0
    a['tracks']['root']=[[0.,0.,0.,*a['basis']]]*(a['frames']+1)
    a['basis']=[0.,0.,0.,1.]
    deck=d/'Deck.json'
    data=json.dumps(a,separators=(',',':')).encode('utf8')
    if deck.exists():assert deck.read_bytes()==data
    else:deck.write_bytes(data)
    mesh,clip,basis=import_character(deck,'/Game/LegacyCompare')
    assert abs(clip.get_play_length()-(result['frames']-1)/30)<.0001
    rows=[]
    for f in range(result['frames']):
        pose=ext.get_anim_pose_at_frame(clip,f*4,opts)
        points=[]
        for k in keys:
            p=ext.get_bone_pose(pose,k,u.AnimPoseSpaces.WORLD).translation
            assert all(math.isfinite(v) for v in (p.x,p.y,p.z))
            points.append([p.x,p.y,p.z])
        rows.append(points)
    proof=dict(asset=clip.get_path_name().split('.')[0],track=result['trackHash'],rootRotation=basis0,keys=keys,cm=rows)
    (d/'editor.json').write_text(json.dumps(proof,separators=(',',':')),encoding='utf8')
    print('MF01_BAKE',d.name,proof['asset'],len(rows))
print('MF01_BAKE_OK')
