"""One private, single-camera LiDAR job. All derived data stays inside this job."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
import zipfile

import cv2
import numpy as np

from UI04.sensor import FLAGS, check, prepare_review, read_archive

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOLS = ROOT / "Hands/AutoHands8/Tools"


def event(fraction, label):
    print(f"@@ {fraction:.3f} {label}", flush=True)


def fit_take(task, options, work):
    from UI02.stream import digest, save

    paired = bool(options.get("paired"))

    def progress(fraction, label):
        event(fraction * 0.88 if paired else fraction, label)

    sys.path.insert(0, str(TOOLS))
    from fusion import boundaries

    run = task / "Run"
    out = run / "Export"
    out.mkdir(parents=True)
    src = task / "input.zip"
    data = read_archive(src, work, progress)
    video = data["video"]
    fov = round(float(np.degrees(2 * np.arctan(data["width"] / 2 / np.median(data["K"][:, 0, 0])))), 5)
    check(10 <= fov <= 155, "内参换算出的水平视野不在支持范围内。")
    prepared = prepare_review(data, run, out, progress)
    save(
        run / "input.json",
        dict(
            hash=digest(src),
            prepared=str(prepared),
            profile="lidar",
            originalFrames=data["samples"],
            frames=len(data["index"]),
            fps=data["fps"],
        ),
    )
    for tag, fraction, caption in [
        ("ahead", 0.21, "正向识别近景手部"),
        ("return", 0.43, "反向复核遮挡和出画"),
    ]:
        progress(fraction, caption)
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-u",
                str(HERE / "detect_local.py"),
                str(video),
                str(work),
                tag,
                str(fov),
                options["quality"],
            ],
            cwd=TOOLS.parent,
            check=True,
            creationflags=FLAGS,
            stdin=subprocess.DEVNULL,
        )
    progress(0.62, "拟合手型，核对左右手与相机参数")
    from UI04.observations import extract
    from UI04.solver import fit
    from UI04.palm import calibrate

    cuts = boundaries(video, data["samples"])
    cuts[1:] |= np.diff(data["time"]) > 0.15
    selector = None
    if paired:
        from UI06.foreground import select

        selector = select
    obs = extract(work, video, data, cuts, selector=selector)
    progress(0.66, "求解腕部和指节")
    fitted = fit([obs])
    progress(0.72, "融合掌部深度，转换到 ARKit 世界坐标")
    result = calibrate(data, obs, fitted, options)
    if paired:
        from UI06.worker import solve, report

        primary = result
        result, info, mapping, aux = solve(data, obs, fitted, primary, task, work, out, options, event)
    from UI04.export import export

    event(0.805 if paired else 0.76, "生成手模、传感器轨迹与时间轴")
    export(data, obs, result, options, run, out, work, fov)
    if paired:
        report(data, out, primary, info, mapping, aux)
        if 'events' in result:
            from UI07 import save_evidence
            from UI02.stream import read
            save_evidence(data, result, info, out)
            save(out/'Pair.json', info)
            meta=read(out/'summary.json')
            meta['pair'].update(info)
            save(out/'summary.json',meta)
    if options["blend"]:
        event(0.81, "导出可编辑 Blender 工程和 FBX")
        from post import bake

        bake(work, out, "Performance", True)
    if options["movie"]:
        event(0.86, "录制独立 UE 手部视口与同步对照")
        from live8 import perform, certify

        dest = perform(prepared, work, out, work / "Viewport", out, "Performance", check=False)
        event(0.95, "检查 UE 骨骼和画面时序")
        certify(prepared, work, out, dest, out, "Performance")
    event(1.0, "双机检查完成" if paired else "单机 LiDAR 识别完成")


def run_job(task, options):
    cv2.setNumThreads(3)
    os.environ["CUDA_VISIBLE_DEVICES"] = os.environ.get("CUDA_VISIBLE_DEVICES", "0")
    try:
        check(options["ext"] == ".zip", "请选择完整的 Stray Scanner ZIP。")
        with tempfile.TemporaryDirectory(prefix="Sensor-", dir=task) as tmp:
            fit_take(task, options, Path(tmp))
    except Exception as exc:
        if isinstance(exc, (zipfile.BadZipFile, zipfile.LargeZipFile)):
            note = "不是完整的 ZIP 或校验失败，请从 Stray Scanner 重新分享。"
        elif isinstance(exc, (UnicodeError, KeyError, IndexError)):
            note = "缺少有效的位姿、相机内参或传感器记录，请使用 Stray Scanner 的 Share 导出。"
        elif isinstance(exc, ValueError):
            note = (
                str(exc)
                if any("\u4e00" <= c <= "\u9fff" for c in str(exc))
                else "无法解析录制数据，请检查文件和手部是否清晰入画。"
            )
        elif isinstance(exc, subprocess.CalledProcessError):
            note = "处理未完成，请查看任务目录的 run.log，检查可用磁盘空间、显卡或导出工具。"
        else:
            note = "LiDAR 处理未完成，请打开任务目录查看 run.log。"
        print("LIDAR_ERROR " + note.replace("\n", " "), flush=True)
        raise
