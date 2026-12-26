"""Independent, CPU-only file readers for Object01 QA. Never load a producer module."""
import csv
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from fractions import Fraction

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from scipy.spatial.transform import Rotation
from check import ROOT, PROJECT, RESULTS, digest, read_json, require


ASSETS = ROOT / "Hands/AutoHands8/Assets"
DIGITS = ("thumb", "index", "middle", "ring", "little")
TIPS = (4, 8, 12, 16, 20)
FLIP = np.array([1., -1., 1.])
SIDES = "LR"


def norm(x):
    return np.linalg.norm(x, axis=-1)


def matrices(q):
    require(np.isfinite(q).all() and np.allclose(norm(q), 1., atol=1e-4), "无效四元数")
    return Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(*q.shape[:-1], 3, 3)


def stats(x):
    a = np.asarray(x, dtype=float).ravel()
    keep = np.flatnonzero(np.isfinite(a))
    if not len(keep):
        return {"count": 0}
    m = keep[np.argmax(a[keep])]
    return dict(count=len(keep), median=float(np.median(a[keep])),
                p90=float(np.percentile(a[keep], 90)), max=float(a[m]),
                worstFrame=int(m // (a.size // len(x))))


def spans(mask):
    return (np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2) - [0, 1]).tolist()


def named_dir(base, name):
    require(re.fullmatch(r"[\w-][\w.-]*", name), "批次必须为单层目录名")
    p = base / name
    require(p.resolve() == p.absolute(), "批次目录不能重定向")
    return p


def write_report(save, result, tables):
    def encode(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.generic):
            return obj.item()
        raise TypeError(type(obj))

    result["qaCode"] = {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    raw = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=encode)
    if save:
        out = named_dir(RESULTS / "QA", save)
        out.mkdir(parents=True, exist_ok=False)
        for name, records in tables.items():
            if records:
                with (out / name).open("x", encoding="utf-8-sig", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(records[0]))
                    w.writeheader()
                    w.writerows(records)
        with (out / "report.json").open("x", encoding="utf8") as f:
            f.write(raw + "\n")
        print(out / "report.json")
    else:
        print(raw)


def video(path):
    require(path.is_file(), f"缺视频 {path.name}")
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-threads", "1", "-select_streams", "v:0",
                                   "-show_entries", "stream=width,height,avg_frame_rate,time_base,nb_frames,"
                                   "pix_fmt:packet=pts,duration", "-of", "json", str(path)])
    probe = json.loads(raw)
    s, = probe["streams"]
    fps = float(Fraction(s["avg_frame_rate"]))
    ticks = float(Fraction(s["time_base"]))
    pts = np.sort([int(p["pts"]) for p in probe["packets"]]) * ticks
    n = len(pts)
    require(n == int(s["nb_frames"]) and n > 0 and fps > 0, "视频包数与帧数不符")
    delta = abs(pts - np.arange(n) / fps).max()
    require(delta <= ticks * .51, "非零起点或变帧率，需另提供时间映射")
    return dict(name=path.name, sha256=digest(path), fps=fps, frames=n,
                size=[s["width"], s["height"]], pixelFormat=s["pix_fmt"], maxPtsErrorMs=delta*1000)


def decoded_hashes(path, n):
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-hwaccel", "none",
                                   "-threads", "1", "-i", str(path), "-map", "0:v:0", "-frames:v", str(n),
                                   "-an", "-fps_mode", "passthrough", "-threads", "1", "-f", "framehash",
                                   "-hash", "sha256", "-"], text=True)
    hashes = [r.split(",")[-1].strip() for r in raw.splitlines() if r and not r.startswith("#")]
    require(len(hashes) == n, "逐帧解码不完整")
    return hashes


def table(path, count=None):
    a = np.atleast_1d(np.genfromtxt(path, delimiter=",", names=True, encoding="utf-8-sig",
                                    dtype=float, autostrip=True))
    if count is not None:
        require(len(a) == count, f"{path.name} 行数不符")
    require(len(a) and np.array_equal(a["frame"], np.arange(len(a))), f"{path.name} 帧序错误")
    return a


def cols(a, prefix, suffix="xyz"):
    v = np.stack([a[prefix + col] for col in suffix], axis=-1)
    require(np.isfinite(v).all(), f"{prefix} 非有限值")
    return v


def ahp(path):
    """Read the 66 local transforms; compose in UE component space, right then left."""
    raw = path.read_bytes()
    magic, version, n, bones, fps, fov, aspect, _ = struct.unpack_from("<4siiiffff", raw)
    require((magic, version, bones) == (b"AHP1", 1, 66) and n > 0 and fps > 0, "AHP1 文件头")
    require(len(raw) == 2144 + n*463*4, "AHP1 长度不符")
    names = ["wrist", "forearm"] + [d.title()+f"0{k}" for d in (*DIGITS[1:], DIGITS[0]) for k in (1,2,3)]
    names += ["arc_"+names[i] for i in (0, *range(2,17))]
    expected = [(b+"_"+s).encode("ascii") for s in "RL" for b in names]
    require([r[0].rstrip(b"\0") for r in struct.iter_unpack("32s", raw[32:2144])] == expected, "AHP 骨序")
    a = np.frombuffer(raw, "<f4", offset=2144).reshape(n, 463)
    require(np.isfinite(a).all(), "AHP 非有限值")
    data = a[:, 1:].reshape(n, 2, 33, 7).astype(float)
    p, r = data[..., :3], matrices(data[..., 3:])
    parent = [1, -1] + [0 if (i-2)%3 == 0 else i-1 for i in range(2,17)]
    parent += [parent[i] for i in (0, *range(2,17))]
    for b, j in enumerate(parent):
        if j >= 0:
            p[:, :, b] = p[:, :, j] + (r[:, :, j] @ p[:, :, b, :, None])[..., 0]
            r[:, :, b] = r[:, :, j] @ r[:, :, b]
    return p, r, dict(fps=fps, frames=n, hfov=fov, aspect=aspect, sha256=digest(path))


def landmarks(p, r):
    """Contour8 component poses in UE cm -> LR wrist + five chains in camera cm."""
    with np.load(ASSETS/"template.npz", allow_pickle=False) as z:
        ends = z["E"][[4,0,1,2,3], 2] * FLIP
    idx = [14, 2, 5, 8, 11]
    chains = p[:, :, [i+j for i in idx for j in range(3)]].reshape(len(p), 2, 5, 3, 3)
    tips = r[:, :, np.array(idx)+2] @ (ends * np.array([[1,1,1],[-1,1,1]])[:,None,:])[...,None]
    digits = np.concatenate([chains, chains[..., -1:, :] + tips.swapaxes(-2, -1)], axis=3)
    hand = np.concatenate([p[:, :, :1], digits.reshape(len(p), 2, 20, 3)], axis=2)
    return hand[:, ::-1, :, :][..., [0,2,1]] * [1,-1,-1]


def runtime_pose(path, count):
    dtype = np.dtype([("frame", "<i4"), ("values", "<f4", (2, 33, 7))])
    require(path.stat().st_size == count * dtype.itemsize, "UE 回读长度不符")
    data = np.fromfile(path, dtype=dtype)
    require(np.array_equal(data["frame"], np.arange(count)), "UE 回读帧序")
    a = data["values"].astype(float)
    require(np.isfinite(a).all(), "UE 回读非有限值")
    return landmarks(a[..., :3], matrices(a[..., 3:]))
