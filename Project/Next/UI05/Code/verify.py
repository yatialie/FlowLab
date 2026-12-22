"""Blender background check for the 66-frame character FBX exported from the UI."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils import Vector


def bind_meshes(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False, use_image_search=False)
    data = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        uv = np.empty(2 * len(mesh.loops), dtype=np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        coords = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        data[obj.name] = (coords, uv, len(mesh.polygons), [m.name for m in mesh.materials])
    return data, sorted(image.filepath for image in bpy.data.images)


def center(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return evaluated.matrix_world @ (sum(map(Vector, evaluated.bound_box), Vector()) / 8)


source, adapted, path = [Path(p) for p in sys.argv[sys.argv.index("--")+1:]]
original, textures = bind_meshes(source)
bound, references = bind_meshes(adapted)
assert textures == references and original.keys() == bound.keys()
for name, (vertices, uv, polygons, mats) in original.items():
    current, uvs, n, slots = bound[name]
    assert (n, slots) == (polygons, mats)
    assert np.allclose(uv, uvs, rtol=0, atol=1e-6)
    if name == "body":
        peak = float(np.max(np.abs(vertices * .01 - current)))
        assert peak < 0.000001
    else:
        assert len(current) == len(vertices)
print("PASS bind geometry and UV, material slots, texture references", peak)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, use_image_search=False, ignore_leaf_bones=False)
rig, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
assert len(rig.data.bones) == 52 and tuple(rig.animation_data.action.frame_range) == (1., 66.)
meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
assert len(meshes) == 4 and all(obj.find_armature() == rig for obj in meshes)
assert len(bpy.data.objects["body"].data.vertices) == 78405
parts = {name: [] for name in ("eyes", "HG_TeethLower", "HG_TeethUpper")}
joints = {name: [] for name in ("Hips", "LeftHand", "RightHand", "LeftFoot", "RightFoot")}
for frame in range(1,67):
    bpy.context.scene.frame_set(frame)
    head = rig.matrix_world @ rig.pose.bones["Head"].matrix
    for name in parts:
        parts[name].append(tuple(head.inverted() @ center(bpy.data.objects[name])))
    for name in joints:
        joints[name].append(tuple(rig.matrix_world @ rig.pose.bones[name].head))
    assert all(np.isfinite(tuple(center(obj))).all() for obj in meshes)
    for b in rig.pose.bones:
        assert np.isfinite(np.asarray(b.matrix)).all()
distances = {k: np.linalg.norm(v, axis=1) for k,v in parts.items()}
ranges = {k: np.ptp(v, axis=0).tolist() for k,v in joints.items()}
for d in distances.values():
    assert .02 < d.min() and d.max() < .17 and np.ptp(d) < .02
assert ranges["Hips"][2] > .15 and all(np.linalg.norm(ranges[s+"Hand"]) > .25 for s in ("Left","Right"))
report = dict(frames=66, bones=len(rig.data.bones), meshes=len(meshes), position_span_m=ranges,
              body_bind_max_component_error_m=peak, texture_references=len(references), matched_uv=True,
              head_to_mesh_bbox_center_m={k:[float(d.min()),float(d.max())] for k,d in distances.items()})
print(json.dumps(report))
path.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
