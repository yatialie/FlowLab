"""CPU-only Blender 4.5 script. Build separate armature and rigid-prop actions."""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

RIG = Path(__file__).resolve().parents[5]/"Hands/AutoHands8/Assets/Contour8.blend"


def clip(owner, name):
    owner.animation_data_create()
    action = bpy.data.actions.new(name)
    owner.animation_data.action = action
    return action


def channels(action, target, attr, matrix, jumps=None):
    keys = np.arange(1, 1+len(matrix), dtype="f")
    linear = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value
    modes = np.full(len(keys), linear, dtype="i")
    if jumps is not None:
        modes[:-1][jumps] = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["CONSTANT"].value
    for j, values in enumerate(matrix.T):
        f = action.fcurves.new(target.path_from_id(attr), index=j, action_group=target.name)
        f.keyframe_points.add(count=len(keys))
        f.keyframe_points.foreach_set("co", np.column_stack([keys, values.astype("f")]).ravel())
        f.keyframe_points.foreach_set("interpolation", modes)
        f.update()


def assign(owner, action):
    owner.animation_data.action = None
    owner.animation_data.action = action
    if len(action.slots):
        owner.animation_data.action_slot = action.slots[0]


def prop(scene, g):
    # Right-hand target. Blender +Y corresponds to UE -Y, i.e. handle side.
    mat = bpy.data.materials.new("Cup enamel")
    mat.diffuse_color = (.024,.38,.33,1) if g == 1. else (.65,.21,.055,1)
    points, faces = [], []
    previous = None

    def ring(row):
        nonlocal previous
        n, start = len(row), len(points)
        points.extend(row)
        if previous is not None:
            for i in range(n):
                j = (i+1)%n
                faces.append((previous+i, previous+j, start+j, start+i))
        previous = start

    for z, radius in [(0,3.8), (10.6,4.34), (10.6,4.06), (.55,3.53)]:
        ring([(g*radius*math.cos(t), g*radius*math.sin(t), z)
              for t in np.arange(80)*math.tau/80.])
    faces.append(tuple(range(79,-1,-1)))
    faces.append(tuple(range(previous, previous+80)))
    previous = None
    for a in np.linspace(math.radians(-92), math.radians(92), 55):
        y, z = g*(4.1+3.5*math.cos(a)), 5.6+3.47*math.sin(a)
        ring([(.55*g*math.sin(t), y+.55*g*math.cos(t)*math.cos(a), z+.55*g*math.cos(t)*math.sin(a))
              for t in np.arange(18)*math.tau/18.])
    mesh = bpy.data.meshes.new("Body and handle")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    ob = bpy.data.objects.new("Cup", mesh)
    scene.collection.objects.link(ob)
    ob.rotation_mode = "QUATERNION"
    return ob


def bake(folder, name, src):
    bpy.ops.wm.open_mainfile(filepath=str(RIG), load_ui=False)
    scene = bpy.context.scene
    arm = bpy.data.objects["Armature"]
    n = len(src["loc"])
    g = float(src["scale"])
    scene.render.fps = int(round(float(src["fps"])))
    scene.render.fps_base = scene.render.fps / float(src["fps"])
    scene.frame_start, scene.frame_end = 1, n
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene["input_manifest"] = str(src["lineage"])
    scene["notes"] = ("Controlled mesh grip. Prop is an editable preview, without trim or brush."
                      if g else "Unadjusted video input. Out-of-view bones are parked.")
    act = clip(arm, "FlowLab | "+name)
    # The source stores absent hands several metres out of the camera.
    # Keep these discontinuities constant so the scrubber never sweeps
    # a distant hand through the prop in between two samples.
    valid = np.linalg.norm(src["pos"][:, [0, 33]], axis=-1) < 250.
    for j, bone in enumerate(src["names"]):
        joint = arm.pose.bones[str(bone)]
        joint.rotation_mode = "QUATERNION"
        mask = valid[:, j//33]
        jumps = mask[:-1] != mask[1:]
        channels(act, joint, "rotation_quaternion", src["curves"][:, j], jumps)
        if str(bone).startswith("forearm_"):
            channels(act, joint, "location", src["loc"][:, j], jumps)
    assign(arm, act)
    cam = scene.camera
    cam.data.clip_start, cam.data.clip_end = .5, 180.
    if g:
        cup = prop(scene,g)
        action = clip(cup, "Object01 | Cup")
        channels(action, cup, "rotation_quaternion", src["prop_q"])
        channels(action, cup, "location", src["prop"])
        assign(cup, action)
        cam.location = (-47., 4., 37.5)
        cam.rotation_euler = (Vector((-2., 0., 8.))-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.data.angle = math.radians(46.)
        labels = {-1:"Unknown",0:"Approach",1:"Touch",2:"Hold",3:"Release",4:"Free"}
        for k, phase in enumerate(src["phase"]):
            if k == 0 or phase != src["phase"][k-1]:
                scene.timeline_markers.new(labels[int(phase)], frame=k+1)
    else:
        cam.location = (0., 0., 0.)
        cam.rotation_euler = (math.pi/2,0.,0.)
        cam.data.angle = math.radians(float(src["fov"]))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.shading.type, space.shading.color_type = "SOLID", "MATERIAL"
                space.overlay.show_overlays = False
    active = np.flatnonzero(valid.any(1))
    hold = np.flatnonzero(valid.any(1) & (src["phase"] == 2))
    display = hold if len(hold) else active
    scene.frame_set(int(display[len(display)//2])+1 if len(display) else 1)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(name+".blend")), compress=True)


def verify(folder, name, src):
    bpy.ops.wm.open_mainfile(filepath=str(folder/(name+".blend")), load_ui=False)
    scene = bpy.context.scene
    fps = scene.render.fps/scene.render.fps_base
    n = scene.frame_end - scene.frame_start + 1
    assert scene.frame_start == 1 and n == len(src["loc"]) and abs(fps - float(src["fps"])) < .001
    arm = bpy.data.objects["Armature"]
    pose = [arm.pose.bones[str(k)] for k in src["names"]]
    items = [*pose]
    p, q = src["pos"], src["rot"]
    if float(src["scale"]):
        prop = bpy.data.objects["Cup"]
        assert prop.animation_data.action != arm.animation_data.action
        items.append(prop)
        p = np.concatenate((p, src["prop"][:,None]), axis=1)
        q = np.concatenate((q, src["prop_rot"][:,None]), axis=1)
    actual = np.empty((n,len(items),4,4))
    for k in range(n):
        scene.frame_set(k+1)
        actual[k,:len(pose)] = np.array([b.matrix for b in pose])
        if len(items)>len(pose):
            actual[k,-1] = np.asarray(prop.matrix_world)
    position = np.linalg.norm(actual[:,:,:3,3]-p,axis=-1)*10.
    # The norm of the difference of two rotation matrices is sqrt(8) sin(theta/2).
    err = np.linalg.norm(actual[:,:,:3,:3]-q,axis=(-2,-1))
    angle = np.rad2deg(2*np.arcsin(np.minimum(err/np.sqrt(8.),1.)))
    if not np.isfinite(position+angle).all() or position.max()>.02 or angle.max()>.01:
        raise ValueError(f"Transform validation failed: {position.max()}, {angle.max()}")
    summary = dict(frames=n, fps=fps, firstLastSeconds=(n-1)/fps, videoSeconds=n/fps, bones=len(pose),
                   samples=n*len(items), peakMm=float(position.max()), peakDeg=float(angle.max()))
    for j, item in enumerate(items):
        if item.name.startswith(("wrist_", "Index03_", "Thumb03_", "Cup")):
            usable = np.ones(n, dtype=bool) if item.name == "Cup" else np.linalg.norm(p[:,(j//33)*33],axis=-1)<250.
            p1 = actual[usable,j,:3,3]
            summary[item.name] = dict(peakMm=float(position[:,j].max()),
                                      visibleOrInferred=len(p1),
                                      excursionFromFirstValidCm=float(np.linalg.norm(p1-p1[0],axis=1).max()) if len(p1) else None)
    (folder/(name+".json")).write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf8")
    print("verified",name,summary)


arguments = sys.argv[sys.argv.index("--")+1:]
dest = Path(arguments[0])
for stem in arguments[1:]:
    with np.load(dest/(stem+".npz")) as data:
        payload = dict(data)
    bake(dest, stem, payload)
    verify(dest, stem, payload)
