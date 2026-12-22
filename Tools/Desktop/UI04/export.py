"""Desktop/AHP timebase is constant. Keep the independent phone timebase for scientific exports."""

import csv
import numpy as np
from UI02.stream import save
from UI04.contour import retarget
from stream import pack
from fusion import project

STATE = ["RGB", "temporal-depth", "measured-depth"]


def masked(values, valid):
    result = np.asarray(values, float).copy()
    result[~valid] = np.nan
    return result


def export(data, obs, res, options, run, out, work, fov):
    idx = data["index"]
    n = len(idx)
    t = data["time"]
    fps = data["fps"]
    size = np.array([data["width"], data["height"]])
    focal = float(np.median(data["K"][:, 0, 0]))
    original = res["valid"]
    state = res["depth_state"]
    valid = original[idx] & data["usable"][:, None]
    auxiliary = res.get("secondary", np.zeros_like(original))
    direct = valid & data["direct"][:, None] & ~auxiliary[idx]
    uv = masked(obs["uv"][idx], valid)
    if auxiliary.any():
        rays = res["camera"] @ data["K"][:, None].swapaxes(-2, -1)
        pixels = rays[..., :2] / rays[..., 2:].clip(1.0e-6)
        uv[auxiliary[idx] & valid] = pixels[idx][auxiliary[idx] & valid]
    xyz = masked(res["pose"][idx] / 100, valid)
    depth = state[idx].copy()
    depth[~valid] = 0
    risks = np.where(direct, 1.0 - obs["q"][idx], 1.0).clip(0, 1)
    if "events" in res:
        from UI07.fit import preview_pose
        source_to_tick={int(k):i for i,k in enumerate(idx) if data["direct"][i]}
        events=[dict(e,t=source_to_tick[e["t"]]) for e in res["events"]]
        rig,res['previewScale']=preview_pose(res['pose'][idx],events,options,valid,direct,size,focal,fps,risks)
        # Repeated ticks must replay the original pose, not re-solve a contact with a new time.
        if not data["direct"].all():
            take=np.array([source_to_tick[int(k)] for k in idx])
            for key in ("P","Q","kps"):
                rig[key]=rig[key][take]
    else:
        rig = retarget(res["pose"][idx], valid, direct, size, focal, fps, risks)
    np.savez(work / "delivery.npz", **rig)
    pack(rig, out / "Performance.ahp", False, work / "animation.npz")
    fixed = masked(rig["kps"][:, ::-1][:, :, np.argsort(np.r_[0, 5:21, 1:5])], valid)
    np.savez_compressed(
        out / "RigTargets.npz",
        cm=fixed,
        pixels=project(fixed, focal, size),
        order="wrist,thumb,index,middle,ring,little",
        side="left,right",
        unit="centimetres",
    )
    empty = np.zeros_like(valid)
    np.savez_compressed(
        out / "Hands.npz",
        xyz=xyz,
        uv=uv,
        valid=valid,
        obs=direct,
        source=idx,
        score=obs["q"][idx],
        risk=risks,
        fps=fps,
        size=size,
        focal=focal,
        cuts=rig["cuts"],
        weak=empty,
        secondary=auxiliary[idx] & valid,
        optical=empty,
        withheld=empty,
        depth_state=depth,
    )
    world = masked(res["world"] / 100, original)
    camera = masked(res["camera"] / 100, original)
    np.savez_compressed(
        out / "Capture.npz",
        time=t,
        frameId=data["ids"],
        world_m=world,
        camera_m=camera,
        valid=original,
        wrist_inferred=auxiliary,
        depth_state=state,
        R=data["R"],
        camera_center_m=data["center"] / 100,
        K=data["K"],
        shift_mm=np.where(original, 10 * res["shift"], np.nan),
        playback_index=idx,
    )
    with (out / "Joints.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "frame,time_s,side,joint,source,world_x_m,world_y_m,world_z_m,camera_x_m,camera_y_m,camera_z_m".split(
                ","
            )
        )
        for i, sec in enumerate(t):
            for h, side in enumerate("LR"):
                if not original[:, h].any():
                    continue
                for j in range(21):
                    pts = (*world[i, h, j], *camera[i, h, j])
                    w.writerow(
                        [
                            data["ids"][i],
                            round(sec, 7),
                            side,
                            j,
                            "secondary-inferred-wrist"
                            if auxiliary[i, h]
                            else STATE[state[i, h]]
                            if original[i, h]
                            else "missing",
                            *[round(x, 7) if np.isfinite(x) else "" for x in pts],
                        ]
                    )
    with (out / "tracking.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "time_s", "side", "usable", "observed", "depth"])
        for i, h in np.ndindex(valid.shape):
            w.writerow(
                [
                    i,
                    round(i / fps, 7),
                    "LR"[h],
                    int(valid[i, h]),
                    int(direct[i, h]),
                    STATE[depth[i, h]]
                    if direct[i, h]
                    else "secondary-inferred-wrist"
                    if valid[i, h] and auxiliary[idx[i], h] and data["direct"][i]
                    else "held"
                    if valid[i, h]
                    else "missing",
                ]
            )
    with (out / "Timeline.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["output", "time_s", "sensor_frame", "sensor_s", "original", "validL", "validR"])
        for i, j in enumerate(idx):
            w.writerow(
                [
                    i,
                    round(i / fps, 7),
                    data["ids"][j],
                    round(t[j], 7),
                    int(data["direct"][i]),
                    *map(int, valid[i]),
                ]
            )
    with (out / "review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "time_s", "priority", "reason"])
        for i in np.flatnonzero(np.any(valid[1:] != valid[:-1], axis=1)) + 1:
            w.writerow([i, round(i / fps, 7), 1, "visibility_change"])
    counts = [int(((state == s) & original & ~auxiliary).sum()) for s in range(3)]
    info = dict(
        samples=len(t),
        elapsed=round(float(t[-1]), 5),
        hands=original.sum(0).tolist(),
        mode="首帧空间" if options["stabilize"] else "跟随相机",
        stops=res["stops"],
        recovered=data["recovered"],
        missingDepth=int(data["missing"].sum()),
        imu=len(data["imu"]),
        unsorted=data["unsorted"],
        repeated=int((~data["direct"]).sum()),
        measured=counts[2],
        temporal=counts[1],
        rgb=counts[0],
        wristInferred=int(auxiliary.sum()),
    )
    save(out / "Sensor.json", info)
    info["depth"] = {s: "".join(map(str, depth[:, h])) for h, s in enumerate("LR")}
    info["repeat"] = "".join(map(str, (~data["direct"]).astype(int)))
    save(
        out / "summary.json",
        dict(
            frames=n, fps=fps, width=int(size[0]), height=int(size[1]), camera=dict(fov=fov), lidar=info
        ),
    )
    (out / "说明.md").write_text(
        f"""# FlowLab · iPhone 单机 LiDAR

采集 {len(t)} 帧，播放 {n} 帧，{fps} fps。动画使用{info["mode"]}。原采样点有效手帧为左 {info["hands"][0]}，右 {info["hands"][1]}。
掌部修正有 {counts[2]} 个手帧采用当帧深度，{counts[1]} 个参考邻帧深度，{counts[0]} 个只用 RGB。深度不直接修改手指角度。
自动筛选会在明显跳变或长时间丢失时终止相应手的跟踪，无输出不补姿势。中断起始采样索引 {res["stops"]}。

Joints.csv 和 Capture.npz 保留原始时间和米制坐标。每手 21 点，0 为腕，随后按拇、食、中、环、小指各 4 点。世界原点属于本次 ARKit 会话。
空间变换使用相机位姿。IMU 原始读数仅检查，不重复积分。Depth.mp4 近暖远冷，暗部置信度低，颜色只供预览。
Timeline.csv 将固定时间轴对应到真实采集帧。采样间隙最多保留 100 ms 的前一帧，标为非直接观测。
可编辑手模使用固定骨长，前臂方向为显示估计。手、物体遮挡和镜面仍可能误判，本结果不提供抓握接触真值。
""",
        encoding="utf-8",
    )
