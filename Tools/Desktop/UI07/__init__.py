"""Dual-camera per-finger fitting. These functions never modify the single-view path."""

import csv
import numpy as np
from UI02.stream import save


def refine(data, a, aux, b, result, info, mapping, options, event):
    from UI04.palm import world
    from .fit import bundle, constrain
    from .evidence import contacts

    event(0.796, "双机 · 逐指核对两路轮廓和指尖间距")
    events = contacts(data, a, aux, b, mapping, result)
    guide, changed = bundle(data, a, aux, b, mapping, result, info)
    camera = constrain(guide, events)
    supported = mapping["eligible"] | mapping["resumed"]
    camera[~supported] = result["camera"][~supported]
    active = result["valid"]
    if not np.isfinite(camera[active]).all() or not np.array_equal(
        camera[:, :, 0][active], result["camera"][:, :, 0][active]
    ):
        raise ValueError("腕部保护检查未通过。")
    wp = world(camera, data)
    pose = (wp - data["center"][0]) @ data["R"][0] if options["stabilize"] else camera
    # Keep sensor clocks and raw observations intact. Preview follows its own bind dimensions.
    result_before = result["camera"]
    result = {**result, "camera": camera, "pose": pose, "world": wp, "events": events}
    used = np.any(np.abs(camera - result_before) > 1.0e-5, axis=(2, 3)) & supported
    mapping["adjusted"] |= used & ~mapping["resumed"]
    mapping["accepted"] |= used
    info.update(
        adjusted=mapping["adjusted"].sum(0).tolist(),
        used=mapping["accepted"].sum(0).tolist(),
        refinement=dict(
            version=1,
            tips=changed.sum((0, 1)).tolist(),
            nearPairs=len(events),
            touchPairs=sum(e["closed"] for e in events),
            touchFrames=len(set(e["t"] for e in events if e["closed"])),
        ),
    )
    return result


def save_evidence(data, result, info, folder):
    marks = result["events"]
    info["refinement"]["previewScale"] = result["previewScale"]
    index = {}
    events = []
    with (folder / "Fingertips.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(
            [
                "sample",
                "time_s",
                "finger1",
                "finger2",
                "state",
                "primary_gap_px",
                "secondary_gap_px",
                "surface_target_mm",
            ]
        )
        for e in marks:
            audit = dict(e)
            events.append(audit)
            left = "LR"[e["h"]] + str(e["u"])
            right = "LR"[e["k"]] + str(e["v"])
            state = "contact" if e["closed"] else "approach"
            t = e["t"]
            w.writerow(
                [
                    int(data["ids"][t]),
                    round(data["time"][t], 7),
                    left,
                    right,
                    state,
                    e["a"],
                    e["b"],
                    round(10 * e["gap"], 3),
                ]
            )
            index.setdefault(t, []).append([left, right, int(e["closed"])])
    save(folder / "Fingertips.json", dict(events=events, scale=result["previewScale"]))
    info["tipFrames"] = {
        str(i): index[int(t)]
        for i, t in enumerate(data["index"])
        if int(t) in index and data["direct"][i]
    }
    with (folder / "说明.md").open("a", encoding="utf-8") as f:
        f.write(f"""
## 双机指尖复核

已逐指核对两路投影。{info["refinement"]["touchFrames"]} 个采集帧符合双视角接触条件。Fingertips.csv 用 L、R 表示手侧，0 至 4 依次为拇、食、中、环、小指。contact 为两路轮廓支持接触，approach 为接近或仅一路证据。图像距离和动画约束目标都无法代替真人三维测量。
Capture.npz 与 Joints.csv 保留米制轨迹，手腕位置不变。Contour8 预览、AHP 与对应 Blender 手模按绑定骨长使用 {result["previewScale"]:.5f} 倍场景比例，保留视角，手模本身骨长不变。Manny 读取米制数据，角色指尖表面和预览手模有所不同。
""")
