"""Independent Blender reload. Verify the native Manny action with the control solver unloaded."""
from pathlib import Path
import sys,json,bpy
import numpy as np

for name in sys.argv[sys.argv.index('--')+1:]:
    folder=Path(name).resolve()
    f=folder/'Blender/Manny.blend'
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    arm=next(a for a in scene.objects if a.type=='ARMATURE' and 'ik_hand_gun' in a.pose.bones)
    rig=next(a for a in scene.objects if a.type=='ARMATURE' and 'spine_fk' in a.pose.bones)
    controls=rig.animation_data.action
    act=arm.animation_data.action
    a=np.load(folder/'Blender/retarget.npz',allow_pickle=False)
    xyz=[]
    for t in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(t)
        xyz.append([list(arm.matrix_world@arm.pose.bones[k].head) for k in a['bones'].tolist()])
    xyz=np.asarray(xyz)
    mm=np.linalg.norm(xyz-a['xyz'],axis=2)*1000
    result=dict(frames=len(xyz),target=arm.name,baked=act.name,controls=controls.name,
                vertexCount=sum(len(o.data.vertices) for o in scene.objects if o.type=='MESH' and not o.hide_get()),
                maxReloadMm=float(mm.max()),independent=not any(len(b.constraints) for b in arm.pose.bones))
    print('BLEND_CHECK',result)
    assert result['independent'] and result['vertexCount']>0 and mm.max()<.5
    (folder/'blend-reload.json').write_text(json.dumps(result,indent=2),encoding='utf8')
