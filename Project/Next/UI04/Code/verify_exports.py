"""Open the editable hand projects and reimport their FBX exports in clean Blender scenes."""

import bpy
import json
import math
from pathlib import Path
import sys

for folder in sys.argv[sys.argv.index("--") + 1 :]:
    out = Path(folder).resolve()
    info = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    for ext in ("blend", "fbx"):
        path = out / ("Performance." + ext)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext == "blend":
            bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
        else:
            bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, use_image_search=False)
        scene = bpy.context.scene
        fps = scene.render.fps / scene.render.fps_base
        rigs = [
            o
            for o in scene.objects
            if o.type == "ARMATURE" and o.animation_data and o.animation_data.action
        ]
        bones = sum(len(r.pose.bones) for r in rigs)
        intervals = [r.animation_data.action.frame_range for r in rigs]
        print("READBACK", ext, bones, fps, [list(x) for x in intervals], flush=True)
        assert bones >= 66
        seconds = (info["frames"] - 1) / info["fps"]
        assert all(abs((end - start) / fps - seconds) < 0.05 for start, end in intervals)
        changed = False
        for r in rigs:
            base = None
            start, end = r.animation_data.action.frame_range
            for k in range(20):
                scene.frame_set(round(start + (end - start) * k / 19))
                values = [v for b in r.pose.bones for row in b.matrix for v in row]
                assert all(math.isfinite(v) for v in values)
                if base is None:
                    base = values
                changed |= any(abs(v - b) > 1.0e-5 for v, b in zip(values, base))
        assert changed
        print("PASS", out.parent.parent.name, ext, bones, seconds, flush=True)
