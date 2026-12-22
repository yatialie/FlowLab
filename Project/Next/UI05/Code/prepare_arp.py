"""Blender 4.5, offline. Convert the supplied split deform rig to a motion rig without changing the mesh or materials.

Run in a factory-startup background process with -- input.fbx new-output.fbx.
All positions are from the bind pose. This script does not read any motion.
"""
from collections import defaultdict
from pathlib import Path
import json
from hashlib import sha256
import sys

import bpy
from mathutils import Matrix

source, target = [Path(arg).resolve() for arg in sys.argv[sys.argv.index("--") + 1:]]
if source == target or target.exists() or target.suffix.lower() != ".fbx":
    raise ValueError("Choose a new FBX destination")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False, use_image_search=False, ignore_leaf_bones=True)
body = bpy.data.objects["body"]
old = body.find_armature()
assert old and 150 < body.dimensions.z < 170
scale = Matrix.Scale(.01, 4)
bones = old.data.bones


def point(name, end=False):
    bone = bones[name]
    return scale @ old.matrix_world @ (bone.tail_local if end else bone.head_local)


mapping = {}
layout = {}


def link(name, parent, groups, start=None, end=None):
    layout[name] = (parent, start if start is not None else point(groups[0]),
                    end if end is not None else point(groups[-1], True))
    for group in groups:
        assert group not in mapping
        mapping[group] = name


pelvis = (point("thigh_twist.l") + point("thigh_twist.r")) * .5
link("Hips", None, ["root.x"], pelvis, point("spine_01.x"))
link("Spine", "Hips", ["spine_01.x"])
link("Spine1", "Spine", ["spine_02.x"])
link("Spine2", "Spine1", ["spine_03.x"])
link("Neck", "Spine2", ["neck.x"])
link("Head", "Neck", ["head.x"])
for suffix, side in [(".l", "Left"), (".r", "Right")]:
    link(side+"UpLeg", "Hips", ["thigh_twist"+suffix, "thigh_stretch"+suffix])
    link(side+"Leg", side+"UpLeg", ["leg_stretch"+suffix, "leg_twist"+suffix])
    link(side+"Foot", side+"Leg", ["foot"+suffix])
    link(side+"ToeBase", side+"Foot", ["toes_01"+suffix])
    link(side+"Shoulder", "Spine2", ["shoulder"+suffix])
    link(side+"Arm", side+"Shoulder", ["c_arm_twist_offset"+suffix, "arm_stretch"+suffix])
    link(side+"ForeArm", side+"Arm", ["forearm_stretch"+suffix, "forearm_twist"+suffix])
    link(side+"Hand", side+"ForeArm", ["hand"+suffix])
    for digit in ("index", "middle", "ring", "pinky", "thumb"):
        prefix = side + "Hand" + digit.capitalize()
        if digit != "thumb":
            mapping["c_"+digit+"1_base"+suffix] = side+"Hand"
        for part in range(1, 4):
            group = ("" if part == 1 else "c_") + digit + str(part) + suffix
            link(prefix+str(part), side+"Hand" if part == 1 else prefix+str(part-1), [group])
assert len(layout) == 52 and set(mapping) == set(body.vertex_groups.keys())

rig = bpy.data.objects.new("FlowLab", bpy.data.armatures.new("Humanoid52"))
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, (parent, start, end) in layout.items():
    bone = rig.data.edit_bones.new(name)
    bone.head, bone.tail = start, end
    if parent:
        bone.parent = rig.data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")


def bind(obj):
    obj.parent = rig
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = Matrix.Identity(4)
    obj.modifiers.clear()
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    obj.select_set(True)


bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
geometry = [o for o in bpy.context.scene.objects if o.type == "MESH"]
assert len(geometry) == 4
matrices = {obj: obj.matrix_world.copy() for obj in geometry}
# These rigid attachments share a redundant c_head.x parent transform. The eye
# mesh already has bind-space coordinates. Keep the teeth relative to that space.
eye = bpy.data.objects["eyes"]
assert 145 < sum(v.co.z for v in eye.data.vertices) / len(eye.data.vertices) < 150
attachment_space = matrices[eye].inverted()
for obj in geometry:
    if obj != body:
        assert obj.parent_bone == "c_head.x"
        matrices[obj] = attachment_space @ matrices[obj]
        center = sum((matrices[obj] @ v.co).z for v in obj.data.vertices) / len(obj.data.vertices)
        assert 138 < center < 150
groups = [mapping[g.name] for g in body.vertex_groups]
weights = []
max_influences = 0
for vertex in body.data.vertices:
    combined = defaultdict(float)
    for entry in vertex.groups:
        if entry.weight > 0:
            combined[groups[entry.group]] += entry.weight
    max_influences = max(max_influences, len(combined))
    used = sorted(combined.items(), key=lambda p: -p[1])[:4]
    total = sum(w for _, w in used)
    assert total > 0
    weights.append([(name, w / total) for name, w in used])
for obj in geometry:
    obj.parent = None
    obj.parent_type = "OBJECT"
    obj.data.transform(scale @ matrices[obj])
    obj.vertex_groups.clear()
    bind(obj)
    if obj != body:
        obj.vertex_groups.new(name="Head").add(list(range(len(obj.data.vertices))), 1., "REPLACE")
        continue
    dest = {name: obj.vertex_groups.new(name=name) for name in layout}
    for index, items in enumerate(weights):
        for name, weight in items:
            dest[name].add([index], weight, "REPLACE")
bpy.context.view_layer.update()
target.parent.mkdir(parents=True, exist_ok=True)
assert set(bpy.context.selected_objects) == {*geometry, rig}
bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True, bake_anim=False, add_leaf_bones=False,
                         object_types={"ARMATURE", "MESH"}, path_mode="ABSOLUTE", use_armature_deform_only=True,
                         axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_NONE")
report = dict(source_sha256=sha256(source.read_bytes()).hexdigest(), rig_sha256=sha256(target.read_bytes()).hexdigest(),
              mesh_info={o.name:dict(vertices=len(o.data.vertices), polygons=len(o.data.polygons),
                                     materials=[m.name for m in o.data.materials],uv=[u.name for u in o.data.uv_layers])
                         for o in geometry},
              groups=len(mapping), body_vertices=len(weights), max_influences=max_influences,
              height_m=body.dimensions.z, bones=len(layout), mapping=mapping)
target.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("Created test copy", len(layout), body.dimensions, max_influences)
