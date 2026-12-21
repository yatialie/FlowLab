"""Update the preview mesh of only the initial UI03 assets, checking all saved joint samples."""
from pathlib import Path
import json, os, hashlib
import unreal as u
home=Path(__file__).resolve().parents[3]/'Results/UI03'
mesh=u.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
ext=u.AnimPoseExtensions
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for key in os.environ['FLOW_UI03_PREVIEW'].split(','):
    assert len(key)==32 and key.isalnum()
    out=home/key/'Manny'
    read=lambda name:json.loads((out/name).read_text(encoding='utf8'))
    meta=read('complete.json')
    assert meta['route']=='MMR' and meta['asset'].startswith('/Game/FlowLab/Body/') and meta['asset'].endswith(key[:12])
    physical=Path(meta['uasset'])
    assert sha(physical)==meta['assetHash']
    seq=u.load_asset(meta['asset'])
    assert seq.get_editor_property('skeleton')==mesh.get_editor_property('skeleton')
    seq.set_preview_skeletal_mesh(mesh)
    pose=read('poses.json')
    opts=u.AnimPoseEvaluationOptions()
    error=0.
    for i,row in enumerate(pose['frames']):
        p=ext.get_anim_pose_at_frame(seq,i,opts)
        for bone,value in zip(pose['keys'],row):
            x=ext.get_bone_pose(p,bone,u.AnimPoseSpaces.WORLD)
            v=x.translation;q=x.rotation
            delta=max(abs(a-b) for a,b in zip((v.x,v.y,v.z,q.x,q.y,q.z,q.w),value))
            error=max(error,delta)
    assert error<.0001,error
    assert u.EditorAssetLibrary.save_loaded_asset(seq,False)
    h=sha(physical)
    for name in ('assets.json','complete.json'):
        d=read(name)
        d.update(assetBeforePreview=d['assetHash'],assetHash=h,previewMesh=mesh.get_path_name(),previewChangeError=error)
        (out/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
    print('FLOW_PREVIEW',key,mesh.get_path_name(),len(pose['frames']),error)
