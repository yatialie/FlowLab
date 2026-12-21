"""Blender 4.5: use FlowHMR 2 MMR's live solver and baker, then bind its FK controls to Manny.
No source clip, timecode, character performance or gesture is hard-coded.
"""
import os
import sys
import json
import hashlib
import time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

LAB=Path(__file__).resolve().parents[3]
ADDONS=LAB/'BlenderUser/scripts/addons'
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contact
sys.path.insert(0,str(ADDONS))
import mmr_motion_bridge as mmr
from mmr_motion_bridge import runtime, mapping, baking, math_core as geom

if not hasattr(bpy.types.Scene,'mmrb'):
    mmr.register()
if Path(mmr.__file__).resolve().parent != ADDONS/'mmr_motion_bridge':
    raise RuntimeError('FlowHMR 2 MMR addon path mismatch')
if tuple(mmr.bl_info['version']) != (1,3,1):
    raise RuntimeError('Validated for FlowHMR 2 MMR 1.3.1')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.
scene.render.fps=30
scene.render.fps_base=1.
options=sys.argv[sys.argv.index('--')+1:]
source_file,out=map(lambda x: Path(x).resolve(),options[:2])
out.mkdir(parents=True,exist_ok=True)
clock=time.perf_counter()
def log(*a):print('FLOW_MMR',*a,flush=True)
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()

def load(file,animated):
    old=set(scene.objects)
    result=bpy.ops.import_scene.fbx(filepath=str(file),use_anim=animated,use_image_search=False,
                                    use_custom_props=False,anim_offset=1.)
    if 'FINISHED' not in result:raise ValueError('FBX import failed')
    bpy.context.view_layer.update()
    objects=list(set(scene.objects)-old)
    arm,=[ob for ob in objects if ob.type=='ARMATURE']
    mesh=next((ob for ob in objects if ob.type=='MESH'),None)
    return arm,mesh,objects

man_file=LAB/'Rig/Manny.fbx'
man,skin,group=load(man_file,False)
for ob in (man,skin):
    if ob.parent and ob.parent.type=='EMPTY':
        matrix=ob.matrix_world.copy();ob.parent=None;ob.matrix_world=matrix
for ob in group:
    if ob.type=='EMPTY':bpy.data.objects.remove(ob,do_unlink=True)
src,source_skin,source_objects=load(source_file,True)
first,last=(int(round(x)) for x in src.animation_data.action.frame_range)
scene.frame_start=first;scene.frame_end=last;scene.render.fps=30;scene.render.fps_base=1.
scene.frame_set(first)
n=last-first+1
if n<2:raise ValueError('No animation on source')
B=man.data.bones
scale=man.matrix_world.to_scale()
assert max(scale)-min(scale)<.00001
loc={b.name:man.matrix_world@b.head_local for b in B}
basis={b.name:(man.matrix_world@b.matrix_local).to_quaternion() for b in B}
log('plugin',mmr.bl_info['name'],mmr.bl_info['version'],'frames',first,last,'unit',tuple(scale))
# A purpose-built, native FK control rig with the MMR control convention.
# Bone heads are the actual Unreal deformation joints. FBX bone tails are
# roll helpers in UE; infer anatomical axes from joint pairs instead.
link={'spine_fk':'pelvis','spine_fk.001':'spine_02','spine_fk.002':'spine_03',
      'spine_fk.003':'spine_05','neck':'neck_02','head':'head'}
target_end={'pelvis':'spine_01','spine_02':'spine_03','spine_03':'spine_04','spine_05':'neck_01','neck_02':'head'}
parent_link={'spine_fk':'torso','spine_fk.001':'spine_fk','spine_fk.002':'spine_fk.001',
             'spine_fk.003':'spine_fk.002','neck':'spine_fk.003','head':'neck'}
for side in 'LR':
    s='_'+side.lower()
    for ctrl,name,end,parent in [
        ('shoulder','clavicle','upperarm','spine_fk.003'),
        ('upper_arm_fk','upperarm','lowerarm','upper_arm_parent.'+side),
        ('forearm_fk','lowerarm','hand','upper_arm_fk.'+side),
        ('hand_fk','hand','middle_01','forearm_fk.'+side),
        ('thigh_fk','thigh','calf','thigh_parent.'+side),
        ('shin_fk','calf','foot','thigh_fk.'+side),
        ('foot_fk','foot','ball','shin_fk.'+side),
        ('toe','ball',None,'foot_fk.'+side)]:
        code=ctrl+'.'+side;link[code]=name+s;parent_link[code]=parent
        if end:target_end[name+s]=end+s
    for control,joint in [('thumb','thumb'),('f_index','index'),('f_middle','middle'),('f_ring','ring'),('f_pinky','pinky')]:
        parent='hand_fk.'+side
        for j in range(1,4):
            key=f'{control}.{j:02d}.{side}'
            bone=f'{joint}_{j:02d}'+s
            link[key]=bone;parent_link[key]=parent
            if j<3:target_end[bone]=f'{joint}_{j+1:02d}'+s
            parent=key
assert set(link)==set(mapping.DEFAULT)
def endpoint(bone):
    if bone in target_end:return loc[target_end[bone]]
    if bone=='head':return loc[bone]+Vector((0,0,.16))
    if bone.startswith('ball_'):
        axis=loc[bone]-loc['foot_'+bone[-1]];axis.z=0
        return loc[bone]+axis.normalized()*.09
    return loc[bone]+(loc[bone]-loc[bone.replace('_03_','_02_')])*.82

def controls():
    arm=bpy.data.armatures.new('Manny | MMR FK')
    rig=bpy.data.objects.new('Manny_MMR_Controls',arm)
    scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True);bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    edit=arm.edit_bones
    def make(name,p,v):
        b=edit.new(name);b.head=p;b.tail=v;b.use_deform=False
    make('root',Vector(),Vector((0,.16,0)))
    hip=loc['pelvis']
    make('torso',hip,hip+Vector((0,0,.12)))
    edit['torso'].parent=edit['root']
    for name,bone in link.items():make(name,loc[bone],endpoint(bone))
    for side in 'LR':
        for k,pivot,parent in [('upper_arm_parent','upperarm','shoulder.'+side),('thigh_parent','thigh','spine_fk')]:
            q=loc[pivot+'_'+side.lower()]
            make(k+'.'+side,q,q+Vector((0,.03,0)))
            edit[k+'.'+side].parent=edit[parent]
    for child,parent in parent_link.items():edit[child].parent=edit[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones:b.rotation_mode='QUATERNION'
    for k in mapping.SWITCHES:
        rig.pose.bones[k]['IK_FK']=1.
        rig.pose.bones[k]['IK_Stretch']=0.
    rig.animation_data_create()
    bpy.context.view_layer.update()
    return rig

def soles(session):
    # Sample target shoe geometry where the MMD-specific mesh lookup in the
    # addon would otherwise fall back to an estimated ankle/toe depth.
    for side in 'LR':
        s=side.lower()
        groups={skin.vertex_groups[name+'_'+s].index for name in ('foot','ball')}
        pts=[skin.matrix_world@v.co for v in skin.data.vertices if sum(g.weight for g in v.groups if g.group in groups)>.5]
        z0=min(p.z for p in pts)
        pts=[p for p in pts if p.z<z0+.021]
        assert len(pts)>8
        inv=geom.rest(session.rig,'foot_fk.'+side).inverted()
        session.sole[side]=np.array([list(inv@v) for v in pts])
        log('sole',side,len(pts),z0)

rig=controls()
cfg=scene.mmrb
cfg.mode='SOURCE';cfg.source=src;cfg.target=rig
mmr.fill_map(cfg)
assert all(e.source in src.pose.bones for e in cfg.bone_map)
cfg.frame_start=first;cfg.frame_end=last;cfg.bake_step=1
cfg.head_axis=0.;cfg.height_cm=0.;cfg.auto_fk=True
cfg.leg_position=True;cfg.ground=True;cfg.foot_lock=True
cfg.action_name='MMR | Source to Manny'
cfg.hand_pair_strength=.85
runtime.start(scene,cfg)
session=runtime.get_session(scene,cfg)
soles(session)
floor_delta=contact.calibrate(session)
runtime.update(scene,True,cfg)
log('mapped',len(session.map),'legRatio',session.scale,'locks',session.cache['segments'][:16])
control_action=baking.bake(scene,cfg)
assert cfg.status=='BAKED' and control_action==rig.animation_data.action
log('baked',control_action.name,'error',cfg.last_bake_error)
control_rest={k:geom.rest(rig,k).to_quaternion() for k in link}
inv_link={v:k for k,v in link.items()}
extra={'spine_01':('pelvis','spine_02'),'spine_04':('spine_03','spine_05'),'neck_01':('spine_05','neck_02')}
targets=['pelvis','hand_l','hand_r','index_03_l','index_03_r','foot_l','foot_r','ball_l','ball_r','lowerarm_l','lowerarm_r','calf_l','calf_r','head']
IK={'ik_foot_l':'foot_l','ik_foot_r':'foot_r','ik_hand_l':'hand_l','ik_hand_r':'hand_r','ik_hand_gun':'hand_r','center_of_mass':'pelvis'}
man.animation_data_clear()
bones=list(man.pose.bones)
for pb in bones:pb.rotation_mode='QUATERNION'
previous={}
def key_rot(pb,q,t):
    if pb.name in previous and q.dot(previous[pb.name])<0:q.negate()
    pb.rotation_quaternion=q;previous[pb.name]=q.copy()
    pb.keyframe_insert('rotation_quaternion',frame=t,group=pb.name)
def key_loc(pb,p,t):
    pb.location=p;pb.keyframe_insert('location',frame=t,group=pb.name)
def measure(t):
    scene.frame_set(t)
    w=man.matrix_world
    return np.asarray([list(w@man.pose.bones[k].head) for k in targets])
def write_manny():
    ref=Quaternion()
    inv_obj=man.matrix_world.inverted()
    poses=[]
    for t in range(first,last+1):
        scene.frame_set(t)
        ctrl=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        g={name:ctrl.matrix_world@ctrl.pose.bones[k].matrix for k,name in link.items()}
        poses.append(g)
    correction=contact.correct(poses,session,source_file.with_suffix('.npz'),geom)
    log('foot alignment',floor_delta,correction['maximumHipDropCm'],correction['maxReachErrorMm'])
    for t,g in enumerate(poses,first):
        delta={name:mat.to_quaternion()@control_rest[inv_link[name]].inverted() for name,mat in g.items()}
        for k,(a,b) in extra.items():delta[k]=delta[a].slerp(delta[b],.5)
        for pb in bones:
            k=pb.name
            parent=delta.get(pb.parent.name,ref) if pb.parent else ref
            if k not in delta:
                delta[k]=parent
                continue
            q=basis[k].inverted()@parent.inverted()@delta[k]@basis[k]
            key_rot(pb,q.normalized(),t)
            if k=='pelvis':
                offset=inv_obj@g[k].translation-B[k].head_local
                key_loc(pb,B[k].matrix_local.to_quaternion().inverted()@offset,t)
    log('deform keys',n)
    return correction

def write_ik():
    for t in range(first,last+1):
        scene.frame_set(t)
        for k,v in IK.items():
            pb=man.pose.bones[k];target=man.pose.bones[v].matrix.copy()
            if k in ('ik_hand_l','ik_hand_r'):
                parent=man.pose.bones['hand_r'].matrix
            else:parent=pb.parent.matrix if pb.parent else Matrix.Identity(4)
            local=pb.bone.matrix_local.inverted()
            if pb.parent:local=local@pb.parent.bone.matrix_local@parent.inverted()
            loc,q,_=(local@target).decompose()
            key_rot(pb,q,t);key_loc(pb,loc,t)
correction=write_manny()
write_ik()
action=man.animation_data.action
action.name='Manny | FlowHMR 2 MMR'
xyz=np.stack([measure(t) for t in range(first,last+1)])
assert np.isfinite(xyz).all()
np.savez_compressed(out/'retarget.npz',xyz=xyz,bones=targets)
log('height',xyz[:,[5,6],2].min(0).tolist(),'max step',np.max(np.linalg.norm(np.diff(xyz,axis=0),axis=-1),axis=0).round(3))
# Keep the untouched source and the actual baked control action for inspection.
# Export only the final Unreal armature with its own native local channels.
for ob in source_objects+[rig]:
    ob.hide_set(True);ob.hide_render=True
for i,slot in enumerate(skin.material_slots):
    mat=bpy.data.materials.new('Manny | '+str(i))
    mat.diffuse_color=[(.62,.73,.81,1.),(.09,.17,.22,1.)][i%2];slot.material=mat
bpy.ops.object.select_all(action='DESELECT')
man.select_set(True);bpy.context.view_layer.objects.active=man
scene.frame_set(first)
bpy.ops.export_scene.fbx(filepath=str(out/'Manny.fbx'),use_selection=True,object_types={'ARMATURE'},
    use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',bake_anim_use_all_actions=False,
    bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0.,bake_anim_step=1.,use_custom_props=False)
man.show_in_front=False;man.data.display_type='STICK'
for area in bpy.context.screen.areas:
    if area.type!='VIEW_3D':continue
    space=area.spaces.active
    space.overlay.show_overlays=False;space.shading.color_type='MATERIAL';space.shading.show_cavity=True
    r=space.region_3d
    r.view_location=Vector(np.mean(xyz[:,0],axis=0).tolist());r.view_distance=3.1
    r.view_rotation=Vector((.05,1.,-.045)).to_track_quat('-Z','Y')
    r.view_perspective='ORTHO'
scene.render.fps=30
scene['retarget_engine']='FlowHMR 2 MMR 1.3.1 on Manny FK controls'
scene['mmr_input']=sha(source_file)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Manny.blend'),compress=True)
info=dict(plugin=mmr.bl_info['name'],version=list(mmr.bl_info['version']),blender=bpy.app.version_string,
          target='SKM_Manny_Simple',sourceHash=sha(source_file),fbxHash=sha(out/'Manny.fbx'),
          controls=link,pluginAction=control_action.name,deformAction=action.name,
          first=first,last=last,frames=n,scale=session.scale,contacts=session.cache['segments'],
          sourceFloorOffset=floor_delta,stance=correction,
          footLock=cfg.foot_lock,legPosition=cfg.leg_position,ground=cfg.ground,bakeError=cfg.last_bake_error,
          seconds=time.perf_counter()-clock)
(out/'mmr.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
log('COMPLETE',n,'frames',info['seconds'])
