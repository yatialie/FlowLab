"""Decode one Stray Scanner take. Preserve the camera clock and never extract archive-supplied paths."""

import csv
import io
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_FRAMES = 5400
MAX_TICKS = 6400
HEADER = b"\x89PNG\r\n\x1a\n"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def entries(archive):
    files = [s for s in archive.namelist() if not s.startswith("__MACOSX/") and not s.endswith("/")]
    check(len(files) <= 25000 and len(set(files)) == len(files), "ZIP 条目过多或文件名重复。")
    roots = [s[:-12] for s in files if s.split("/")[-1] == "odometry.csv"]
    check(len(roots) == 1, "请用 Stray Scanner 的 Share 导出单条完整记录，ZIP 内应有一个 odometry.csv。")
    root = roots[0]
    check(
        not root.startswith("/") and ".." not in root.split("/") and "\\" not in root,
        "ZIP 录制目录名无效。",
    )
    names = {p[len(root) :] for p in files if p.startswith(root)}
    for key in ("rgb.mp4", "camera_matrix.csv", "odometry.csv"):
        check(key in names, f"手机数据包缺少 {key}，请重新分享整条记录。")
    for sub in ("depth/", "confidence/"):
        check(
            any(p.startswith(sub) and p.endswith(".png") for p in names),
            f"未找到 {sub} 中的传感器图像。",
        )
    return root, names


def table(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), skipinitialspace=True)
    return [{k.strip(): v.strip() for k, v in row.items() if k and v} for row in reader]


def probe(path):
    data = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,nb_frames,codec_name",
            "-of",
            "json",
            str(path),
        ],
        creationflags=FLAGS,
        timeout=35,
    )
    s = json.loads(data)["streams"]
    check(bool(s), "rgb.mp4 中没有视频轨道。")
    return s[0]


def decode_info(src, n):
    meta = probe(src)
    w, h = int(meta["width"]), int(meta["height"])
    check(
        w * h <= 4096 * 3072 and abs(w / h - 4 / 3) < 0.01,
        "当前支持原始横向 4:3 RGB 画幅，不能使用裁剪或旋转过的视频。",
    )
    check(int(meta.get("nb_frames", n)) == n, "彩色视频与位姿的样本数不同，无法可靠对齐。")

    def stamps(p):
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "frame=best_effort_timestamp_time",
                "-of",
                "json",
                str(p),
            ],
            creationflags=FLAGS,
            timeout=600,
        )
        ts = np.array([float(x["best_effort_timestamp_time"]) for x in json.loads(out)["frames"]])
        check(len(ts) > 0 and np.all(np.diff(ts) > 0), "彩色视频没有可用的时间轴。")
        return ts - ts[0]

    pts = stamps(src)
    original_count = len(pts)
    if original_count != n:
        # iOS can mark the first coded frame as pre-roll. Keep the bitstream intact.
        fixed = src.parent / "all-frames.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-ignore_editlist",
                "1",
                "-i",
                str(src),
                "-map",
                "0:v:0",
                "-c:v",
                "copy",
                "-use_editlist",
                "0",
                str(fixed),
            ],
            check=True,
            creationflags=FLAGS,
            timeout=180,
        )
        src = fixed
        pts = stamps(fixed)
    check(len(pts) == n, "无法找齐全部 RGB 帧，已停止以免深度和手部错帧。")
    return src, w, h, original_count, pts


def timeline(t):
    dt = np.diff(t)
    check(len(t) >= 3 and np.isfinite(t).all() and np.all(dt > 0), "采集时间戳缺失、重复或倒序。")
    interval = float(np.median(dt))
    rate = min([5, 15, 24, 25, 30, 50, 60], key=lambda hz: abs(1 / interval - hz))
    check(4.0 <= 1 / interval <= 61.5, "当前支持 5–60 fps 的短录制，请分段录制。")
    ticks = np.rint(t * rate).astype(int)
    # Keep both samples when a variable-rate burst rounds onto a single 30 Hz tick.
    if rate < 60 and np.any(np.diff(ticks) <= 0):
        rate = 60
        ticks = np.rint(t * rate).astype(int)
    check(ticks[-1] < MAX_TICKS, "播放时间轴超过 6400 帧，请分段录制。")
    check(np.all(np.diff(ticks) > 0), "采样过于密集，无法在固定帧率时间轴上保留每个源帧。")
    slot = np.arange(ticks[-1] + 1)
    idx = np.searchsorted(ticks, slot, side="right") - 1
    direct = ticks[idx] == slot
    usable = (slot - ticks[idx]) / rate <= 0.10
    return rate, idx, direct, usable


def read_archive(src, work, event):
    work = Path(work)
    event(0.012, "检查 Stray Scanner 数据包")
    with zipfile.ZipFile(src) as z:
        prefix, names = entries(z)

        def read(key, limit=12000000):
            info = z.getinfo(prefix + key)
            check(info.file_size <= limit and not (info.flag_bits & 1), f"{key} 太大或已加密。")
            return z.read(info)

        rows = table(read("odometry.csv"))
        n = len(rows)
        check(3 <= n <= MAX_FRAMES, f"本版支持 3 至 {MAX_FRAMES} 个采集帧，请分段录制。")
        nums = np.array([int(r["frame"]) for r in rows])
        check(nums.min() >= 0 and np.all(np.diff(nums) > 0), "位姿帧号重复或倒序。")
        od = np.array(
            [[float(r[s]) for s in ("timestamp", "x", "y", "z", "qx", "qy", "qz", "qw")] for r in rows]
        )
        check(
            np.isfinite(od).all() and abs(np.linalg.norm(od[:, 4:], axis=1) - 1).max() < 0.01,
            "位姿表包含无效数值或旋转。",
        )
        t = od[:, 0] - od[0, 0]
        fps, index, direct, usable = timeline(t)
        raw_K = np.loadtxt(io.BytesIO(read("camera_matrix.csv", 4096)), delimiter=",")
        check(raw_K.shape == (3, 3), "相机内参应为 3 × 3 矩阵。")
        K = np.tile(raw_K, (n, 1, 1))
        for i, row in enumerate(rows):
            if all(row.get(j) for j in ("fx", "fy", "cx", "cy")):
                fx, fy, cx, cy = [float(row[j]) for j in ("fx", "fy", "cx", "cy")]
                K[i] = [[fx, 0, cx], [0, fy, cy], [0, 0, 1]]
        vid = work / "rgb.mp4"
        info = z.getinfo(prefix + vid.name)
        check(0 < info.file_size <= 2**31 and not info.flag_bits & 1, "压缩包内视频为空、过大或已加密。")
        with z.open(info) as stream, vid.open("xb") as dst:
            shutil.copyfileobj(stream, dst, 2**20)
        event(0.03, "校验视频时间轴与位姿序号")
        video, w, h, ordinary, pts = decode_info(vid, n)
        check(
            np.isfinite(K).all()
            and min(K[:, 0, 0]) > 0
            and min(K[:, 1, 1]) > 0
            and np.all((K[:, 0, 2] > 0) & (K[:, 0, 2] < w) & (K[:, 1, 2] > 0) & (K[:, 1, 2] < h)),
            "相机参数与视频画幅不匹配。",
        )
        check(
            shutil.disk_usage(work).free > w * h * 3 * n + 2**30,
            "反向识别需要更多临时空间，请腾出磁盘空间或换用较短录制。",
        )
        imu = table(read("imu.csv", 32000000)) if "imu.csv" in names else []
        samples = np.array(
            [
                [
                    float(r[j])
                    for j in ("timestamp", "a_x", "a_y", "a_z", "alpha_x", "alpha_y", "alpha_z")
                ]
                for r in imu
            ],
            float,
        ).reshape(-1, 7)
        check(np.isfinite(samples).all(), "IMU 表中含无效数值。")
        reversed_rows = int((np.diff(samples[:, 0]) < 0).sum())
        samples = samples[np.argsort(samples[:, 0], kind="stable")]
        shape = (n, 192, 256)
        depth = np.zeros(shape, np.uint16)
        conf = np.zeros(shape, np.uint8)
        for i, num in enumerate(nums):
            if i % 120 == 0:
                event(0.05 + 0.05 * i / n, f"校验深度图与置信度  {i} / {n}")
            for sub, arr in (("depth", depth), ("confidence", conf)):
                key = f"{sub}/{num:06d}.png"
                if key not in names:
                    continue
                data = read(key, 2**20)
                check(
                    data[:8] == HEADER and data[16:24] == b"\x00\x00\x01\x00\x00\x00\x00\xc0",
                    "需要原始 256 × 192 深度图及配套置信图。",
                )
                a = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
                check(
                    a is not None and a.shape == (192, 256) and a.dtype == arr.dtype,
                    f"深度或置信图格式有误，帧号 {num}。",
                )
                arr[i] = a
        check(conf.max() <= 2, "深度置信度应为 0、1、2。")
        missing = ~((depth > 0) & (conf > 0)).any((1, 2))
        check(not missing.all(), "整段没有可信 LiDAR 深度，请检查录制模式和导出文件。")
    # Stray Scanner odometry is optical camera-to-world, including the optical axis conversion.
    return dict(
        video=video,
        time=t,
        ids=nums,
        pts=pts,
        K=K,
        R=Rotation.from_quat(od[:, 4:]).as_matrix(),
        center=100 * od[:, 1:4],
        width=w,
        height=h,
        fps=fps,
        index=index,
        direct=direct,
        usable=usable,
        depth=depth,
        conf=conf,
        samples=n,
        imu=samples,
        epoch=od[0, 0],
        missing=missing,
        recovered=n - ordinary,
        unsorted=reversed_rows,
    )


def frame_stream(src, n):
    v = cv2.VideoCapture(str(src), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 3])
    v.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    try:
        for i in range(n):
            ok, image = v.read()
            check(ok, f"无法读取彩色帧 {i}。")
            yield image
        check(not v.read()[0], "存在未配对的多余彩色帧。")
    finally:
        v.release()


def prepare_review(data, run, export, event):
    """H.264 source and depth share the same time map as the editor and UE."""
    w, h, fps = data["width"], data["height"], data["fps"]

    def encoder(file, width, height):
        cmd = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-s",
            f"{width}x{height}",
            "-pix_fmt",
            "bgr24",
            "-framerate",
            str(fps),
            "-i",
            "pipe:0",
            "-an",
            "-filter_threads",
            "2",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "15",
            "-preset",
            "veryfast",
            "-g",
            str(fps),
            "-threads",
            "4",
            "-movflags",
            "+faststart",
            str(file),
        ]
        return subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=FLAGS)

    outputs = [run / "constant.mp4", export / "Depth.mp4"]
    encoders = []
    try:
        encoders.append(encoder(outputs[0], w, h))
        encoders.append(encoder(outputs[1], 256, 192))
        counts = np.bincount(data["index"])
        for i, image in enumerate(frame_stream(data["video"], data["samples"])):
            if i % 150 == 0:
                event(0.12 + 0.08 * i / data["samples"], f"对齐原片与深度  {i} / {data['samples']}")
            z, c = data["depth"][i], data["conf"][i]
            rgb = cv2.applyColorMap(
                np.clip((1200.0 - z) * 0.255, 0, 255).astype("uint8"), cv2.COLORMAP_TURBO
            )
            rgb[c == 0] //= 4
            rgb[z == 0] = 0
            for _ in range(counts[i]):
                encoders[0].stdin.write(memoryview(image))
                encoders[1].stdin.write(memoryview(rgb))
    finally:
        for p in encoders:
            if p.stdin and not p.stdin.closed:
                p.stdin.close()
        codes = [p.wait() for p in encoders]
    check(
        not any(codes) and all(int(probe(p)["nb_frames"]) == len(data["index"]) for p in outputs),
        "原片或深度回放帧数异常。",
    )
    return outputs[0]
