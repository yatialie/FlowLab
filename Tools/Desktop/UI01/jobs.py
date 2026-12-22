"""The hand editor owns its jobs. Other sessions' workspaces are never enumerated."""
import csv
import json
import os
import re
import runpy
import shutil
import subprocess
import threading
import time
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[2]
HANDS = LAB / "Hands/AutoHands8"
PYTHON = LAB / "FlowHMR/runtime/python.exe"
HOME = LAB / "Results/UI01"
LEGACY = HANDS / "UserRuns"
EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
PHONE = "lidar"
FILES = {
    "motion": "Performance.ahp", "fbx": "Performance.fbx", "blend": "Performance.blend",
    "ue": "Performance-UE.mp4", "compare": "Performance-Compare.mp4",
    "track": "tracking.csv", "review": "review.csv", "report": "说明.md",
    "fingers": "finger_evidence.csv", "npz": "Hands.npz",
    "depth": "Depth.mp4", "joints": "Joints.csv", "sensor": "Capture.npz",
    "timing": "Timeline.csv", "diagnostics": "Sensor.json",
    "secondary": "Secondary.mp4", "pairing": "Pair.json", "pairs": "PairFrames.csv",
    "single": "Primary.npz",
    "tips": "Fingertips.csv",
}
# Freeze the same host environment as 06/07, before the body runtime selects CUDA DLLs.
CHILD_ENV = {k: v for k, v in os.environ.items()
             if not k.startswith(("FLOWHMR_", "FLOWLAB_")) and k != "PYTHONPATH"}
CHILD_ENV.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="4",
                 OPENBLAS_NUM_THREADS="1", AUTO_DEVICE="cpu")
NEW_ID = re.compile("[a-f0-9]{32}")
OLD_ID = re.compile(r"(?:Near-)?\d{8}-\d{6}-(?:\d{6}-)?[0-9a-f]{8}")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_task(data):
    folder = HOME / data["id"]
    tmp = folder / "task.tmp"
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(folder / "task.json")


def local(path, base):
    try:
        return path.resolve().is_relative_to(base.resolve()) and path.is_file()
    except (OSError, ValueError):
        return False


def options(form):
    preset, quality = form.get("preset"), form.get("quality")
    if preset not in ("near", "real", "game", PHONE) or quality not in ("full", "fast"):
        raise ValueError("请选择有效的动作来源和识别精度。")
    if preset == PHONE:
        side = form.get("hand", "auto")
        if side not in ("auto", "left", "right", "both"):
            raise ValueError("请选择要跟踪的手。")
        return dict(preset=preset, quality=quality, fov=None, hand=side,
                    stabilize=form.get("stabilize") == "1", movie=form.get("movie") == "1",
                    blend=form.get("blend") == "1")
    try:
        fov = float(form["fov"]) if form.get("fov") else None
        if fov is not None and not 10 <= fov <= 155:
            raise ValueError
    except ValueError:
        raise ValueError("水平视角应在 10° 到 155° 之间，留空可自动估算。") from None
    return dict(preset=preset, quality=quality, fov=fov, movie=form.get("movie") == "1",
                blend=preset == "near" or form.get("blend") == "1")


def validate_source(preset, ext):
    if preset == PHONE and ext != ".zip":
        raise ValueError("LiDAR 需要 Stray Scanner 分享的完整 ZIP。普通视频请选择真人实录。")
    if preset != PHONE and ext not in EXTENSIONS:
        raise ValueError("请导入视频，手机深度包请在手部动捕中选择 LiDAR。")


def read_tracks(export, frames):
    # tracking.csv uses L,R. The AHP stream has the opposite order.
    tracks = {"L": bytearray(b"0" * frames), "R": bytearray(b"0" * frames)}
    with (export / "tracking.csv").open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            i = int(row["frame"])
            if 0 <= i < frames:
                tracks[row["side"]][i] = (48 if row["usable"] != "1" else
                                          49 if row["observed"] == "1" else 50)
    marks = []
    if (export / "review.csv").is_file():
        with (export / "review.csv").open(encoding="utf-8-sig", newline="") as src:
            marks = [int(row["frame"]) for row in csv.DictReader(src) if 0 <= int(row["frame"]) < frames]
    return {k: t.decode("ascii") for k, t in tracks.items()}, marks


def display_states(path):
    # Reuse the existing UE comparison strip's classification, including weak
    # detections. This is presentation metadata, independent of the three counts.
    import numpy as np
    classify = runpy.run_path(str(HANDS / "Tools/badges.py"))["states"]
    with np.load(path, allow_pickle=False) as data:
        states = classify(data)
    return {key: (row.astype("uint8") + 48).tobytes().decode("ascii")
            for key, row in zip("LR", states.T)}


class Take:
    """Known exports only. A client never supplies a filesystem path."""
    def __init__(self, key, live=None):
        self.key = key
        self.old = bool(OLD_ID.fullmatch(key))
        if self.old:
            self.folder = self.run = LEGACY / key
            if self.folder.resolve().parent != LEGACY.resolve():
                raise FileNotFoundError
            original = load(self.folder / "input.json")
            if not original or not local(self.folder / "Export/说明.md", self.folder):
                raise FileNotFoundError
            self.source = Path(original["source"])
            self.source_base = LAB
            self.data = dict(id=key, name=self.source.name, status="done", message="已完成",
                             preset="near" if key.startswith("Near-") else original.get("profile", "game"),
                             quality=original.get("quality", "full"), fov=None, progress=100,
                             created=self.folder.stat().st_mtime, movie=False, blend=False)
        elif NEW_ID.fullmatch(key):
            self.folder = HOME / key
            if self.folder.resolve().parent != HOME.resolve():
                raise FileNotFoundError
            self.data = live or load(self.folder / "task.json")
            if self.data.get("id") != key or self.data.get("ext") not in EXTENSIONS | {".zip"}:
                raise FileNotFoundError
            validate_source(self.data.get("preset"), self.data["ext"])
            self.source = self.folder / ("input" + self.data["ext"])
            self.source_base = self.folder
            self.run = self.folder / "Run"
            if self.data["preset"] == "near":
                self.run = next((self.folder / "UserRuns").glob("Near-*"), self.run)
            if not live and self.data["status"] in ("running", "stopping"):
                self.data.update(status="interrupted", message="上次处理未完成，可重新识别")
        else:
            raise FileNotFoundError
        self.export = self.run / "Export"
        self.done = self.data["status"] == "done"
        if self.old:
            self.data.update(movie=self.has("ue"), blend=self.has("blend"))

    def has(self, kind):
        return self.done and local(self.export / FILES[kind], self.folder)

    def file(self, kind):
        if kind == "source":
            # A normalized constant-rate input, if present, has the same timebase as AHP.
            norm = self.run / "constant.mp4"
            if self.done and local(norm, self.folder):
                return norm
            if self.source.suffix.lower() in EXTENSIONS and local(self.source, self.source_base):
                return self.source
        elif kind in FILES and self.has(kind):
            return self.export / FILES[kind]
        raise FileNotFoundError

    def info(self, full=False):
        d = dict(self.data, legacy=self.old)
        d["source"] = (self.source.suffix.lower() in EXTENSIONS | {".zip"}
                       and local(self.source, self.source_base))
        d["preview"] = (d["source"] if self.source.suffix.lower() != ".zip"
                        else self.done and local(self.run / "constant.mp4", self.folder))
        if self.done:
            meta = load(self.export / "summary.json")
            d.update(frames=int(meta.get("frames", 0)), fps=meta.get("fps", 0),
                     width=meta.get("width"), height=meta.get("height"),
                     angle=meta.get("camera", {}).get("fov"))
            if full:
                if self.data["preset"] == PHONE:
                    d["lidar"] = meta.get("lidar", {})
                    if self.data.get("paired"):
                        d["pairInfo"] = meta.get("pair", {})
                d["files"] = [k for k in FILES if self.has(k)]
                if self.has("track"):
                    d["tracks"], d["marks"] = read_tracks(self.export, d["frames"])
                if self.has("npz"):
                    try:
                        d["states"] = display_states(self.file("npz"))
                    except (OSError, KeyError, ValueError, IndexError):
                        # Older exports may only have the three tracking states.
                        pass
        return d


def progress(line, d):
    if line.startswith("@@ "):
        _, fraction, message = line.split(" ", 2)
        d.update(progress=max(d["progress"], min(99, round(100 * float(fraction)))), message=message)
    match = re.match(r"^(read|viewport|verify frame) (\d+) / (\d+)", line)
    if match:
        d["detail"] = f"{match[2]} / {match[3]} 帧"
    elif line.startswith("@@ "):
        d["detail"] = ""


class Jobs:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = None
        self.process = None

    def get(self, key):
        with self.lock:
            active = self.active.copy() if self.active and self.active["id"] == key else None
        return Take(key, active)

    def history(self):
        entries = []
        for root, pattern in ((HOME, NEW_ID), (LEGACY, OLD_ID)):
            if not root.is_dir():
                continue
            for folder in root.iterdir():
                if pattern.fullmatch(folder.name):
                    try:
                        entries.append(self.get(folder.name).info())
                    except (OSError, KeyError, ValueError):
                        continue
        return sorted(entries, key=lambda row: row["created"], reverse=True)

    def start(self, form, video, secondary=None):
        from UI06.inputs import configure
        settings = options(form)
        old = None
        if video and video.filename:
            name = Path(video.filename).name
            origin = None
        elif form.get("reuse"):
            old = self.get(form["reuse"])
            name = old.data["name"]
            origin = old.source
            if not local(origin, old.source_base):
                raise ValueError("原片已移走，请重新选择素材。")
        else:
            raise ValueError("请先选择视频。")
        ext = Path(name).suffix.lower()
        validate_source(settings["preset"], ext)
        add_secondary = configure(settings, form, secondary, old)
        with self.lock:
            if self.active:
                raise ValueError("已有手部任务在运行。")
            key = uuid4().hex
            folder = HOME / key
            folder.mkdir(parents=True)
            path = folder / ("input" + ext)
            if origin:
                shutil.copyfile(origin, path)
            else:
                video.save(path)
            if not path.stat().st_size:
                path.unlink()
                folder.rmdir()
                raise ValueError("视频是空文件。")
            if add_secondary:
                try:
                    add_secondary(folder)
                except Exception:
                    (folder / ("secondary" + settings["auxExt"])).unlink(missing_ok=True)
                    path.unlink()
                    folder.rmdir()
                    raise
            task = dict(id=key, name=name, ext=ext, created=time.time(), status="running",
                        message="正在检查手机数据包" if ext == ".zip" else "正在检查视频",
                        progress=0, **settings)
            write_task(task)
            self.active = task
            threading.Thread(target=self._run, args=(task,), daemon=True).start()
            return key

    def _run(self, d):
        folder = HOME / d["id"]
        passed = False
        try:
            with (folder / "run.log").open("w", encoding="utf-8") as log:
                with self.lock:
                    if d["status"] == "stopping":
                        return
                    self.process = p = subprocess.Popen(
                        [str(PYTHON), "-B", "-u", str(HERE / "worker.py"), str(folder)],
                        cwd=HANDS, env=CHILD_ENV, creationflags=NO_WINDOW,
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        encoding="utf-8", errors="replace")
                with p.stdout:
                    for line in p.stdout:
                        log.write(line)
                        log.flush()
                        with self.lock:
                            if d["status"] == "running":
                                progress(line.strip(), d)
                                if line.startswith("LIDAR_ERROR "):
                                    d["failure"] = line[12:].strip()[:240]
                passed = p.wait() == 0
        except Exception as exc:
            with (folder / "run.log").open("a", encoding="utf-8") as log:
                print(exc, file=log)
        finally:
            with self.lock:
                self.process = None
                d["elapsed"] = round(time.time() - d["created"], 2)
                d["detail"] = ""
                if d["status"] == "stopping":
                    d.update(status="cancelled", message="已停止")
                elif passed and (Take(d["id"], d).export / "Performance.ahp").is_file():
                    d.update(status="done", message="已完成", progress=100)
                else:
                    d.update(status="failed", message=d.pop("failure", "识别未完成，请在任务目录查看 run.log"))
                self.active = None
                write_task(d)

    def cancel(self, key):
        with self.lock:
            if not self.active or self.active["id"] != key or self.active["status"] != "running":
                raise ValueError("当前任务已结束。")
            p = self.process
            if p and p.poll() is None:
                # Only this server's own worker tree. Never target a process by name.
                result = subprocess.run(["taskkill.exe", "/PID", str(p.pid), "/T", "/F"],
                                        creationflags=NO_WINDOW, capture_output=True)
                if result.returncode:
                    raise ValueError("任务正在退出或无法停止，请刷新。")
            self.active.update(status="stopping", message="正在停止")
