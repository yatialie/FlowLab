"""Blender-only armature inspection, independent of UI jobs."""
import bpy,sys
from pathlib import Path
lab=Path(__file__).resolve().parents[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(lab/'BlenderUser/scripts/addons'))
import mmr_motion_bridge as mm
mm.register()
print(mm.bl_info)
for filename in (lab/'Rig/Manny.fbx',Path(sys.argv[-1])):
    print('SOURCE',filename)
    items=set(bpy.data.objects)
    bpy.context.scene.render.fps=30
    bpy.ops.import_scene.fbx(filepath=str(filename),use_image_search=False)
    bpy.context.view_layer.update()
    for ob in set(bpy.data.objects)-items:
        if ob.type!='ARMATURE':
            print(ob.name,ob.type,ob.parent,ob.scale[:])
            continue
        print('RIG',ob.name,ob.matrix_world,ob.parent)
        if ob.animation_data and ob.animation_data.action:print('Action',ob.animation_data.action.frame_range[:])
        print('BONES',[b.name for b in ob.data.bones])
        for b in ob.data.bones:
            if b.name in ('root','pelvis','spine_01','spine_02','head','neck_01','upperarm_l','hand_l','index_03_l','thigh_l','calf_l','ball_l','foot_l','index_01_l','middle_01_l','pinky_01_l','LeftUpLeg','LeftLeg','LeftFoot','LeftToeBase','LeftArm','LeftHand','Hips','Head','LeftHandIndex3','LeftHandMiddle1','LeftHandIndex1','LeftHandPinky1'):
                print(b.name,b.parent.name if b.parent else '—',' '.join(str([round(x,4)for x in (ob.matrix_world@p)])for p in [b.head_local,b.tail_local]),'roll',round(b.length,3))
        print('MAP-MISSING',[k for k,v in mm.mapping.auto_map(ob).items()if not v])
