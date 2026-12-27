"""Read-only checks for the Interaction01 v1 data boundaries."""
import csv
import hashlib
import json
import math
import shutil
import stat
import struct
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, f"重复字段 {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda _: require(False, "JSON 含非有限值"))


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def regular(path):
    require(path.resolve(strict=True) == path.absolute() and path.is_file()
            and not getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"文件不可用或指向链接：{path.name}")
    return path


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False,
                                      separators=(",", ":")).encode()).hexdigest()


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def vector(v, n):
    return isinstance(v, list) and len(v) == n and all(number(x) for x in v)


def pose(v):
    return vector(v, 7) and abs(math.hypot(*v[3:])-1) < .002


def geometry(obj, color=False):
    require(isinstance(obj, dict) and obj.get("shape") in ("box", "cylinder"), "道具形状须为 box 或 cylinder")
    size = obj.get("size_cm")
    require(vector(size, 3) and min(size) > 0, "尺寸须为三个正数，单位厘米")
    require(obj["shape"] != "cylinder" or math.isclose(size[0], size[1]), "圆柱 X/Y 应为相同直径")
    if color:
        rgb = obj.get("color")
        require(vector(rgb, 3) and all(type(i) is int and 0 <= i <= 255 for i in rgb), "颜色须为 0 到 255 的整数")


def media(path):
    """Decode timestamps, not just nominal container rate. Preserve the original clock."""
    regular(path)
    before = path.stat()
    result = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-threads", "1",
        "-select_streams", "v:0", "-show_entries",
        "stream=avg_frame_rate,codec_name,width,height:frame=best_effort_timestamp_time",
        "-of", "json", str(path)
    ], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    require(result.returncode == 0 and not result.stderr, f"视频无法完整解码：{path.name}")
    info = json.loads(result.stdout)
    require(info.get("streams") and info.get("frames"), "没有视频帧")
    stream = info["streams"][0]
    fps = float(Fraction(stream["avg_frame_rate"]))
    pts = [float(f["best_effort_timestamp_time"]) for f in info["frames"]]
    require(fps > 0 and len(pts) > 1 and all(abs((t-pts[0])*fps-i) < .1 for i, t in enumerate(pts)),
            "输入无有效固定帧率，不能按 v1 同帧对照")
    checksum = sha(path)
    after = path.stat()
    require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns), "读取期间视频发生变化")
    return dict(frames=len(pts), fps=fps, start=pts[0], width=stream["width"], height=stream["height"],
                codec=stream["codec_name"], sha256=checksum)


def clock(info, source):
    require(type(info.get("frames")) is int and info["frames"] == source["frames"]
            and number(info.get("fps")) and info["fps"] > 0
            and abs(info["fps"] - source["fps"]) < .002
            and abs(info["fps"]/source["fps"]-1)*source["frames"] < .1,
            "帧数或帧率与输入视频不符")


def inputs(path):
    job = read(regular(path))
    require(isinstance(job, dict) and type(job.get("version")) is int and job["version"] == 1
            and not job.keys() - {"version", "views", "source", "target"}, "任务版本或字段不符合 v1")
    for key in ("source", "target"):
        if key == "target" and key not in job:
            continue
        geometry(job.get(key), key == "target")
        allowed = {"shape", "size_cm"} | ({"color"} if key == "target" else set())
        require(not job[key].keys() - allowed, f"{key} 仅接受静态几何参数")
    views = job.get("views")
    require(isinstance(views, list) and len(views) in (1, 2), "需提供一个或两个机位")
    sources = []
    for view in views:
        require(isinstance(view, dict) and not view.keys()-{"video","roi","pose","hfov"}, "机位字段不符合 v1")
        name = view.get("video")
        require(isinstance(name, str) and name.strip() == name and name and name not in (".", "..")
                and not any(x in name for x in "/\\:\x00") and Path(name).name == name
                and Path(name).suffix.lower() in {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"},
                "视频只能使用任务同目录内的视频文件名")
        if "hfov" in view:
            require(number(view["hfov"]) and 10 <= view["hfov"] <= 155, "8.2 的水平视场角须在 10 到 155 度之间")
        if "pose" in view:
            require(pose(view["pose"]), "相机位姿须为 XYZ 与归一化四元数 XYZW")
        rgb = media(path.parent/name)
        roi = view.get("roi")
        require(vector(roi, 4) and min(roi[:2]) >= 0 and min(roi[2:]) >= 6
                and roi[0]+roi[2] <= rgb["width"] and roi[1]+roi[3] <= rgb["height"],
                "首帧矩形须在画内，当前视觉接口要求宽高均至少 6 像素")
        if sources:
            clock(rgb, sources[0])
            require(sources[0]["sha256"] != rgb["sha256"], "双机不能重复使用同一视频")
        sources.append(rgb)
    return job, sources


def skeleton(file, source):
    with regular(file).open("rb") as f:
        magic, version, n, count, fps, fov, aspect, _ = struct.unpack("<4siiiffff", f.read(32))
        require((magic, version, count) == (b"AHP1", 1, 66), "需要 AHP1 v1 的 66 骨文件")
        clock(dict(frames=n, fps=fps), source)
        names = [f.read(32).split(b"\0")[0].decode("ascii") for _ in range(count)]
        require(len(set(names)) == count and all(names) and names[0]=="wrist_R" and names[33]=="wrist_L",
                "8.2 骨骼表缺失、重复或手侧顺序错误")
        values = np.fromfile(f, "<f4")
    require(file.stat().st_size == 32+32*count+n*(1+count*7)*4
            and np.isfinite(values).all(), "AHP 骨骼数据不完整或包含非有限值")
    quats = values.reshape(n,-1)[:,1:].reshape(n,count,7)[:,:,3:]
    require(np.max(np.abs(np.linalg.norm(quats,axis=-1)-1)) < .002, "AHP 四元数异常")
    return names, fov, aspect


def hands(folder, source, view, versions):
    """Never follow paths embedded in run.json. Compare against the supplied media bytes."""
    run = read(regular(folder/"run.json"))
    require(run.get("exit") == 0 and run.get("fresh") is True and run.get("frames_from_start") is None,
            "8.2 任务未成功完成全片")
    require(run.get("source_sha256") == run.get("input_sha256") == source["sha256"]
            == sha(regular(folder/"input.mp4")), "8.2 输入签名不匹配")
    require(all(run.get(k) == versions[k] for k in ("worker","engine")), "8.2 worker 或引擎版本不匹配")
    cfg = run.get("config", {})
    expected = dict(mode="hands",ext=".mp4",quality="full",preset="near",movie=False,fov=view.get("hfov"))
    require(all(k in cfg and cfg[k] == v for k,v in expected.items()), "8.2 质量、预设或视角与任务不符")
    exports = list((folder/"UserRuns").glob("Near-*/Export"))
    require(len(exports) == 1, "每机位需要唯一的 Near-*/Export")
    export = exports[0]
    meta_path = regular(export.parent/"input.json")
    info = read(meta_path)
    rgb_path = regular(export.parent/"input-rgb.json")
    measured_path = regular(export/"measured.json")
    rgb, measured = read(rgb_path), read(measured_path)
    require(info.get("hash") == rgb.get("sha256") == measured.get("sha256") == source["sha256"]
            and str(info.get("build", "")).startswith("8.2 ") and info.get("normalized") is False
            and info.get("quality") == rgb.get("quality") == measured.get("quality") == "full",
            "8.2 导出来源、媒体摘要或版本无效")
    clock(info, source)
    clock(dict(frames=info["frames"],fps=measured["fps"]),source)
    require(rgb["cameraOverride"] == measured["cameraOverride"] == view.get("hfov"),
            "8.2 原始测量的视角覆盖设置不符")
    require((info["width"],info["height"])==(source["width"],source["height"]), "8.2 尺寸不匹配")
    ahp = export/"Performance.ahp"
    names, fov, aspect = skeleton(ahp, source)
    require(abs(aspect-source["width"]/source["height"]) < .01, "8.2 输出宽高比不符")
    if "hfov" in view:
        require(abs(fov-view["hfov"]) < .05, "8.2 导出视角不符")
    hand_file = regular(export/"Hands.npz")
    with np.load(hand_file, allow_pickle=False) as a:
        valid, obs = a["valid"], a["obs"]
        clock(dict(frames=len(valid),fps=float(a["fps"])), source)
        require(valid.shape == obs.shape == (source["frames"],2) and
                np.isin(valid,[0,1]).all() and np.isin(obs,[0,1]).all() and not (obs>valid).any(),
                "Hands.npz 手部证据或时钟不一致")
        require(tuple(a["size"])==(source["width"],source["height"]), "Hands.npz 分辨率不一致")
        for key, dim in (("uv",2),("xyz",3)):
            x = a[key]
            require(x.shape==(*valid.shape,21,dim) and np.isfinite(x[valid.astype(bool)]).all(),
                    f"Hands.npz 有效点异常：{key}")
        states = (valid.astype(int)+obs.astype(int)).tolist()
    files = [folder/"run.json",folder/"input.mp4",meta_path,rgb_path,measured_path,ahp,hand_file]
    for item in (folder/"task.json", export/"RigTargets.npz", folder/"timeline.csv", folder/"check.json"):
        if item.exists():
            files.append(regular(item))
    if (folder/"check.json").exists():
        audit = read(folder/"check.json")
        clock(audit, source)
        require(audit["input_sha256"] == audit["source_sha256"] == source["sha256"] and
                all(audit["algorithm"][k] == versions[k] for k in ("engine","worker")), "原审核摘要不符")
        for item in (ahp, hand_file, export/"RigTargets.npz"):
            require(audit["artifacts"][item.name] == sha(regular(item)), "8.2 产物签名不匹配")
    return files, states, names


def import_hands(src, dest, source, view, versions):
    files, _, _ = hands(src,source,view,versions)
    dest.mkdir(parents=True,exist_ok=False)
    for item in files:
        target = dest/item.relative_to(src)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(item, target)
        require(sha(item) == sha(target), "复用期间源文件发生变化")


def stage_result(obj):
    require(isinstance(obj,dict) and type(obj.get("version")) is int and obj["version"] == 1,
            "阶段文件不符合 v1")
    status, reasons = obj.get("status"), obj.get("reasons")
    require(status in ("ok","partial","rejected") and isinstance(reasons,list)
            and all(isinstance(s,str) and s.strip() for s in reasons)
            and (status=="ok" or reasons), "阶段状态或原因不完整")
    return status, reasons


def vision(obj, source, mono, hand_masks=None):
    status, reasons = stage_result(obj)
    if status == "rejected":
        return status, reasons
    clock(obj,source)
    require(obj.get("space") in ("world","estimated") and (not mono or obj["space"]=="estimated"),
            "单机只能标为 estimated，双机需要声明坐标空间")
    require(isinstance(obj["samples"],list) and len(obj["samples"]) == source["frames"], "视觉时钟不完整")
    confidence = ("observed","estimated","missing")
    jointly_visible = False
    sparse = False
    for i,sample in enumerate(obj["samples"]):
        p = sample["pose"]
        require(sample["prop"] in confidence and (p is None if sample["prop"] == "missing" else pose(p)),
                f"F{i} 道具位姿与来源不一致")
        for h,side in enumerate("LR"):
            row = sample[side]
            pts = row["points"]
            require(row["hand"] in confidence and type(row["phase"]) is int and row["phase"] in range(-1,5),
                    f"F{i} {side} 手部状态无效")
            require(pts is None or (isinstance(pts,list) and len(pts) == 21 and
                                    all(p is None or vector(p,3) for p in pts)), f"F{i} {side} 手关键点异常")
            present = row["hand"]!="missing"
            has_points = any(point is not None for point in (pts or []))
            if present!=has_points:
                return "rejected", [f"F{i} {side} 手来源与可用点集不符"]
            if present and len({tuple(point) for point in pts if point is not None}) < 2:
                if row["phase"] in (1,2,3):
                    return "rejected", [f"F{i} {side} 手部点集不足以支持交互"]
                sparse = True
            if row["phase"] in (1,2,3) and (not present or p is None):
                return "rejected", [f"F{i} {side} 手物证据不全，不能声明触碰、持有或释放"]
            if present and hand_masks is not None:
                level = max(mask[i][h] for mask in hand_masks)
                if level==0 or (row["hand"]=="observed" and level<2):
                    return "rejected", [f"F{i} {side} 手缺少对应的 8.2 观测或有效解"]
            jointly_visible |= present and p is not None
    if not jointly_visible:
        return "rejected", ["没有任何手与道具同帧可测，停止交互适配"]
    if sparse:
        return "partial", [*reasons,"部分帧的手点不足以确定手型，仅供诊断。"]
    return status, reasons


def compare_clip(obj, solve):
    """A visible negative example can legitimately contain no transfer of ownership."""
    prop = obj["object"]
    for i,sample in enumerate(solve["samples"]):
        require(not prop["visible"][i] or sample["pose"] is not None, f"F{i} 不得显示缺失道具")
        for side in "LR":
            require(not obj["hands"][side][i] or sample[side]["hand"]!="missing",
                    f"F{i} {side} 不得显示缺失手")
            if side in (prop["owner"][i] or ""):
                require(sample[side]["phase"]==2, f"F{i} {side} 缺少持有候选，不能接管")


def transfer(obj, file, source, job, names):
    status, reasons = stage_result(obj)
    if status == "rejected":
        require(not file.exists(), "拒绝的适配不能带有成功骨骼流")
        return status, reasons
    clock(obj, source)
    require(obj["rig"]["ahp"] == "Performance.ahp" and obj["rig"]["space"]=="world", "骨骼流位置或空间错误")
    require(skeleton(file,source)[0] == names, "适配骨序与 8.2 不一致")
    prop, n = obj["object"], source["frames"]
    geometry(prop, True)
    target = job.get("target",job["source"])
    require(prop["shape"]==target["shape"] and np.allclose(prop["size_cm"],target["size_cm"])
            and ("color" not in target or prop["color"]==target["color"]), "目标道具与任务不符")
    flags = obj["hands"]
    for values in (prop["visible"], flags["L"], flags["R"]):
        require(isinstance(values,list) and len(values)==n and all(type(b) is bool for b in values),
                "手或物体可见性数组不完整")
    require(len(prop["owner"])==len(prop["pose"])==n, "目标时钟不完整")
    for i,(owner,p) in enumerate(zip(prop["owner"],prop["pose"])):
        require(pose(p) and owner in (None,"L","R","LR"), f"F{i} 目标位姿或控制权无效")
        if owner:
            require(prop["visible"][i] and all(flags[s][i] for s in owner), f"F{i} 隐藏的手或道具不能接管")
    waits = obj["controls"]["wait_frames"]
    require(isinstance(waits,list) and all(type(f) is int and 0<=f<n for f in waits)
            and waits==sorted(set(waits)), "等待帧超出范围或无序")
    return status, reasons


def runtime(folder, source, independent=False):
    require(read(regular(folder/"exit.json"))["exit_code"]==0, "UE 未正常退出")
    proof = read(regular(folder/"verified.json"))
    info = read(regular(folder/"input.json"))
    mode = "controller" if independent else "replay"
    require(proof["mode"] == info["mode"] == mode, "UE 回放模式不符")
    clip_dir = folder.parent/"transfer"
    inputs = {name:sha(regular(clip_dir/name)) for name in ("clip.json","Performance.ahp")}
    require(proof["inputs"]==info["sha256"]==inputs,"UE 引用的输入与本次适配结果不同")
    names = ("UE.mp4","runtime.csv","UE-pose.bin","frames.csv","bones.txt","Render.log","input.json","exit.json")
    for name in names:
        require(proof["sha256"][name]==sha(regular(folder/name)), f"UE 签名不符：{name}")
    video = media(folder/"UE.mp4")
    clock(proof,video)
    clock(info,source)
    require(proof["source_frames"]==source["frames"] and abs(video["fps"]-source["fps"])<.002,
            "UE 来源帧数或速率不符")
    if not independent:
        clock(video,source)
    n = video["frames"]
    with regular(folder/"runtime.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    require([int(row["frame"]) for row in rows] == list(range(n)), "UE 回读帧序错误")
    clip = read(clip_dir/"clip.json")
    for i,r in enumerate(rows):
        source_frame = int(r["source_frame"])
        require(0 <= source_frame < source["frames"] and (independent or source_frame==i)
                and abs(float(r["clock_s"])*source["fps"]-i)<.001
                and abs(float(r["source_s"])*source["fps"]-source_frame)<.001, f"UE F{i} 时钟不符")
        require(r["owner"]==(clip["object"]["owner"][source_frame] or "-")
                and int(r["visible"])==clip["object"]["visible"][source_frame]
                and all(int(r[s])==clip["hands"][s][source_frame] for s in "LR"), f"UE F{i} 可见性或接管不符")
    dt = np.dtype([("frame","<i4"),("pose","<f4",(66,7))])
    file = regular(folder/"UE-pose.bin")
    require(file.stat().st_size == n*dt.itemsize, "UE 骨骼回读文件长度不符")
    a = np.fromfile(file, dtype=dt)
    require(np.array_equal(a["frame"],np.arange(n)) and np.isfinite(a["pose"]).all(), "UE 骨骼回读缺帧或异常")
    return video
