"""Headless Blender 4.5 graph construction and transform round trip. Local use only."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


def action(obj,name):
    obj.animation_data_create()
    obj.animation_data.action=bpy.data.actions.new(name)
    return obj.animation_data.action


def link(obj,act):
    obj.animation_data.action=None
    obj.animation_data.action=act
    if len(act.slots):
        obj.animation_data.action_slot=act.slots[0]


def tracks(act,target,key,values,valid,discrete=False):
    ids=np.arange(1,len(values)+1,dtype="f")
    codes=bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items
    interp=np.full(len(ids),codes["LINEAR"].value,dtype="i")
    interp[:-1][np.diff(valid)]=codes["CONSTANT"].value
    if discrete:
        interp[:]=codes["CONSTANT"].value
    for i,series in enumerate(np.asarray(values).reshape(len(ids),-1).T):
        f=act.fcurves.new(target.path_from_id(key),index=i,action_group=target.name)
        f.keyframe_points.add(len(ids))
        f.keyframe_points.foreach_set("co",np.c_[ids,series].astype("f").ravel())
        f.keyframe_points.foreach_set("interpolation",interp)
        f.update()


def build(clip,src,folder):
    rig=Path(__file__).resolve().parents[5]/"Hands/AutoHands8/Assets/Contour8.blend"
    bpy.ops.wm.open_mainfile(filepath=str(rig),load_ui=False)
    scene=bpy.context.scene
    scene.frame_start,scene.frame_end=1,clip["frames"]
    scene.render.fps=round(clip["fps"])
    scene.render.fps_base=scene.render.fps/clip["fps"]
    scene["status"]=clip["status"]
    scene["limitations"]=" ".join(clip["reasons"])
    scene["clock"]="Video frame zero is Blender frame one. Pause markers do not retime keys."
    arm=bpy.data.objects["Armature"]
    act=action(arm,"Interaction | Both hands")
    for i,name in enumerate(src["names"]):
        b=arm.pose.bones[str(name)]
        valid=np.asarray(clip["hands"]["RL"[i//33]],bool)
        b.rotation_mode="QUATERNION"
        tracks(act,b,"rotation_quaternion",src["local"][:,i],valid)
        if name.startswith("forearm_"):
            tracks(act,b,"location",src["positions"][:,i]-src["rest"][i],valid)
    link(arm,act)
    spec=clip["object"]
    if spec["shape"]=="box":
        bpy.ops.mesh.primitive_cube_add(size=1.)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=.5,depth=1.)
    prop=bpy.context.object
    prop.name="Target"
    prop.data.name="Target surface"
    for v in prop.data.vertices:
        v.co=Vector(np.array(v.co)*np.asarray(spec["size_cm"]))
    prop.data.update()
    mat=bpy.data.materials.new("Target")
    mat.diffuse_color=(*((np.array(spec["color"])/255.)**2.2),1.)
    prop.data.materials.append(mat)
    prop.rotation_mode="QUATERNION"
    obj_action=action(prop,"Interaction | Rigid target")
    valid=np.asarray(spec["visible"],bool)
    tracks(obj_action,prop,"location",src["object_position"],valid)
    tracks(obj_action,prop,"rotation_quaternion",src["object_quat"],valid)
    for key in ("hide_viewport","hide_render"):
        tracks(obj_action,prop,key,~valid,valid,True)
    link(prop,obj_action)
    for i,owner in enumerate(spec["owner"]):
        if i==0 or owner!=spec["owner"][i-1]:
            scene.timeline_markers.new(("Bound "+owner) if owner else "Unbound",frame=i+1)
    for i in clip["controls"]["wait_frames"]:
        scene.timeline_markers.new("Wait for E",frame=i+1)
    valid_points=[src["object_position"][valid]]
    for j,s in enumerate("RL"):
        valid_points.append(src["positions"][np.asarray(clip["hands"][s]),33*j])
    points=np.vstack(valid_points)
    centre=.5*(points.min(0)+points.max(0))
    reach=max(np.linalg.norm(np.ptp(points,axis=0)),np.linalg.norm(spec["size_cm"]),25.)
    camera=scene.camera
    camera.location=Vector(centre+np.array([-1.36,.22,.64])*reach)
    camera.rotation_euler=(Vector(centre)-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.angle=math.radians(53.)
    camera.data.clip_start,camera.data.clip_end=.25,max(180.,reach*4.)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                view=area.spaces.active
                view.region_3d.view_perspective="CAMERA"
                view.overlay.show_overlays=False
                view.shading.type,view.shading.color_type="SOLID","MATERIAL"
    active=[i+1 for i,v in enumerate(spec["owner"]) if v]
    scene.frame_set(active[len(active)//2] if active else 1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Interaction.blend"),compress=True)


def check(clip,src,folder):
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Interaction.blend"),load_ui=False)
    scene=bpy.context.scene
    n=clip["frames"]
    arm=bpy.data.objects["Armature"]
    prop=bpy.data.objects["Target"]
    assert arm.animation_data.action!=prop.animation_data.action
    assert scene.frame_start==1 and scene.frame_end==n
    assert abs(scene.render.fps/scene.render.fps_base-clip["fps"])<.001
    bones=[arm.pose.bones[str(name)] for name in src["names"]]
    actual=np.empty((n,67,4,4))
    visible=np.asarray(clip["object"]["visible"],bool)
    for i in range(n):
        scene.frame_set(i+1)
        actual[i,:66]=np.asarray([b.matrix for b in bones])
        actual[i,66]=np.asarray(prop.matrix_world)
        assert prop.hide_render!=visible[i] and prop.hide_viewport!=visible[i]
    p=np.concatenate((src["positions"],src["object_position"][:,None]),axis=1)
    q=np.concatenate((src["rotations"],src["object_rotation"][:,None]),axis=1)
    metric=np.linalg.norm(actual[:,:,:3,3]-p,axis=-1)*10.
    delta=np.linalg.norm(actual[:,:,:3,:3]-q,axis=(-2,-1))
    angle=np.degrees(2.*np.arcsin(np.minimum(delta/np.sqrt(8.),1.)))
    # Blender skips matrix_world evaluation for an excluded object. Require
    # its visibility flags on every frame, and check its transform on every
    # visible frame, including the first sample after each gap.
    tested=np.ones((n,67),bool)
    tested[:,-1]=visible
    metric=metric[tested]
    angle=angle[tested]
    if not np.isfinite(metric+angle).all() or metric.max()>.02 or angle.max()>.01:
        raise ValueError(f"Round trip failed {metric.max()} mm, {angle.max()} deg")
    out=dict(frames=n,fps=clip["fps"],bones=66,actions=2,transforms=len(metric),
             propVisibleFrames=int(visible.sum()),propHiddenFrames=int((~visible).sum()),
             visibilityChecks=n,propRestores=int((visible[1:] & ~visible[:-1]).sum()),
             maxMm=float(metric.max()),maxDeg=float(angle.max()))
    (folder/"readback.json").write_text(json.dumps(out,indent=2),encoding="utf8")


path,folder=map(Path,sys.argv[sys.argv.index("--")+1:])
clip=json.loads(path.read_text(encoding="utf8"))
with np.load(folder/"channels.npz",allow_pickle=False) as f:
    src=dict(f)
build(clip,src,folder)
check(clip,src,folder)
