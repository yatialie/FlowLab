"""Read back a UE-exported FBX in a clean, headless Blender scene. No retarget or export here."""
from pathlib import Path
import bpy,json,math,sys

for source in sys.argv[sys.argv.index('--')+1:]:
    file=Path(source).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(file),use_anim=True,use_image_search=False)
    arm=next(x for x in bpy.context.scene.objects if x.type=='ARMATURE')
    action=arm.animation_data.action
    fps=bpy.context.scene.render.fps/bpy.context.scene.render.fps_base
    start,end=map(float,action.frame_range)
    bones=['pelvis','hand_l','hand_r','index_03_l','index_03_r','foot_l','foot_r']
    matrices={k:[] for k in bones}
    for frame in range(int(start),int(end)+1):
        bpy.context.scene.frame_set(frame)
        for k in bones:
            v=arm.pose.bones[k].matrix
            matrices[k].append([float(u) for row in v for u in row])
    assert all(math.isfinite(x) for series in matrices.values() for mat in series for x in mat)
    active=[k for k in bones if any(abs(x-y)>1.e-4 for row in matrices[k] for x,y in zip(row,matrices[k][0]))]
    info=dict(name=file.name,bones=len(arm.data.bones),active=active,first=start,last=end,sceneFps=fps,
              duration=(end-start)/fps,animated=bool(active))
    meta=json.loads((file.parent/'bake.json').read_text(encoding='utf8'))
    assert active and len(arm.data.bones)>=80 and abs(info['duration']-meta['seconds'])<.05, info
    (file.parent/'fbx-readback.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print('FLOW_FBX_VALIDATED',info,flush=True)
