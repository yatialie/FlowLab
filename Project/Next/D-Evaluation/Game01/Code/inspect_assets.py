"""Query the private UE project's animation sequences and their sample bounds."""
import unreal as u
import json
from pathlib import Path
here=Path(__file__).resolve().parents[1]
root='/Game/Characters/Mannequins/Anims'
ext=u.AnimPoseExtensions
opts=u.AnimPoseEvaluationOptions()
index={}
for path in sorted(u.EditorAssetLibrary.list_assets(root,True,False)):
    name=path.split('.')[-1]
    if not name.startswith(('MM_','MF_')) or 'AO_' in name or 'Montage' in name: continue
    asset=u.load_asset(path)
    if not isinstance(asset,u.AnimSequence):continue
    length=asset.get_play_length()
    keys=['root','pelvis','foot_l','foot_r','hand_l','hand_r','head','ball_l','ball_r','weapon_r']
    samples=[]
    for i in range(11):
        pose=ext.get_anim_pose_at_time(asset,i*length/10.,opts)
        names=list(map(str,ext.get_bone_names(pose)))
        row={}
        for k in keys:
            if k not in names:continue
            v=ext.get_bone_pose(pose,k,u.AnimPoseSpaces.WORLD).translation
            row[k]=[round(x,3) for x in (v.x,v.y,v.z)]
        samples.append(row)
    if name in ['MM_Rifle_Reload','MM_Pistol_Reload','MM_Pistol_Equip','MM_Rifle_Equip']:
        folder=here/'Stage/Sockets'
        folder.mkdir(exist_ok=True)
        with (folder/(name+'.csv')).open('w',encoding='ascii') as f:
            for frame in range(round(length*30)):
                p=ext.get_anim_pose_at_time(asset,frame/30.,opts)
                t=ext.get_bone_pose(p,'weapon_r',u.AnimPoseSpaces.WORLD)
                x=t.translation;q=t.rotation
                f.write(','.join(str(z) for z in (x.x,x.y,x.z,q.x,q.y,q.z,q.w))+'\n')
    index[name]=dict(path=path.split('.')[0],type=str(asset.get_editor_property('additive_anim_type')),seconds=length,samples=samples)
(here/'Audit/assets.json').write_text(json.dumps(index),encoding='utf8')
print('ASSETS_INDEXED',len(index))

