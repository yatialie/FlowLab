"""Read actual presentation times and estimate both views using the same FAH models."""

import json
import shutil
from pathlib import Path
import subprocess
import sys
import numpy as np
from UI04.sensor import FLAGS, MAX_FRAMES
from .sync import need

ROOT = Path(__file__).resolve().parents[3]
PRIOR_FOV = 65.0


def inspect(src, folder):
    p = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,nb_frames:stream_side_data=rotation:frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(src),
        ],
        creationflags=FLAGS,
        timeout=300,
    )
    info = json.loads(p)
    need(info.get("streams"), "副机视频没有可读取的图像。")
    meta = info["streams"][0]
    w, h = int(meta["width"]), int(meta["height"])
    need(120 <= min(w, h) and max(w, h) <= 4096, "副机分辨率不支持。")
    ts = np.array([float(q["best_effort_timestamp_time"]) for q in info.get("frames", [])])
    need(
        3 <= len(ts) <= MAX_FRAMES and np.isfinite(ts).all() and np.all(np.diff(ts) > 0),
        "副机时间轴有误或超过 5400 帧。",
    )
    need(shutil.disk_usage(folder).free > w * h * 3 * len(ts) + 2**30, "请缩短副机录像或释放临时空间。")
    rotation = next(
        (int(it["rotation"]) for it in meta.get("side_data_list", []) if "rotation" in it), 0
    )
    if rotation or int(meta.get("nb_frames", 0)) != len(ts):
        dest = folder / "aux-normalized.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-i",
                str(src),
                "-map",
                "0:v:0",
                "-an",
                "-fps_mode",
                "passthrough",
                "-threads",
                "3",
                "-c:v",
                "libx264",
                "-crf",
                "12",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                str(dest),
            ],
            check=True,
            creationflags=FLAGS,
            timeout=600,
        )
        src = dest
        if rotation % 180:
            w, h = h, w
    f = w * 0.5 / np.tan(np.deg2rad(PRIOR_FOV * 0.5))
    K = np.tile([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1.0]], (len(ts), 1, 1))
    return dict(video=src, time=ts - ts[0], K=K, width=w, height=h, samples=len(ts))


def extract_aux(data, folder):
    from fusion import boundaries
    from UI04.observations import extract

    video = data["video"]
    return extract(folder, video, data, boundaries(video, data["samples"]))


def detect(aux, folder, quality, event):
    detector = ROOT / "Tools/Desktop/UI04/detect_local.py"
    for tag, percent, note in [("ahead", 0.655, "副机 · 正向识别"), ("return", 0.72, "副机 · 反向复核")]:
        event(percent, note)
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-u",
                str(detector),
                str(aux["video"]),
                str(folder),
                tag,
                str(PRIOR_FOV),
                quality,
            ],
            cwd=ROOT / "Hands/AutoHands8",
            check=True,
            creationflags=FLAGS,
            stdin=subprocess.DEVNULL,
        )
    return extract_aux(aux, folder)
