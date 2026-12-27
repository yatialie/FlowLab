"""Read-only discovery for UI09. Never import a solver or launch an existing job."""
import csv
import hashlib
import io
import json
import math
import os
import re
import stat
import struct
from datetime import datetime, timezone
from pathlib import Path


GAME = "Project/Next/D-Evaluation/Game01"
LEGACY = "Hands/AutoHands8/UserRuns"
IMPORTS = "Results/UI09/Imports"
SCENES = "Results/WorkflowReferences/Morning59"
OBJECT = "Results/Object01"
DELIVERY = "Deliveries/FlowLab-Object01"
S3_MANIFEST = IMPORTS + "/object01-s3.json"
S4_MANIFEST = IMPORTS + "/object01-s4.json"
CUP_CASES = {"Normal": "标准杯原位", "Small": "仅缩小杯径", "Offset": "仅改变摆位", "Both": "缩小并移位"}
S3_PLAY = ("Play", "Play2", "Play3")


def _cup_layout(version, play):
    """Build allowlists at import time, independent of all manifest values."""
    required = {
        "source.A": OBJECT + "/UE/S3Source/Input/A.mp4",
        "source.B": OBJECT + "/UE/S3Source/Input/B.mp4",
        "motion": f"{OBJECT}/Grip/{version}/Motion.csv",
        "events": f"{OBJECT}/Grip/{version}/motion_events.csv",
        "series": OBJECT + "/Capture/S3-AB/series.csv",
        "qa": f"{OBJECT}/QA/{version}/Review.md",
        "review": f"{DELIVERY}/{version}/Review.html",
    }
    extras = {"observations": f"{OBJECT}/Grip/{version}/evidence.csv"}
    for case in CUP_CASES:
        required["grip." + case] = f"{OBJECT}/Grip/{version}/{case}.ahp"
        extras["compare." + case] = f"{DELIVERY}/{version}/Clips/{case}.mp4"
    for case in (*CUP_CASES, *play):
        folder = f"{OBJECT}/UE/{version}-{case}/"
        videos = required if case in CUP_CASES or version == "S4" else extras
        videos["ue." + case] = folder + "UE.mp4"
        for key, file in (("runtime", "runtime.csv"), ("control", "control.csv"),
                          ("frames", "frames.csv"), ("bones", "bones.txt"), ("poses", "UE-pose.bin")):
            extras[f"{key}.{case}"] = folder + file
        if version == "S4":
            required["inputs." + case] = folder + "input.json"
            required["control." + case] = extras.pop("control." + case)
            extras["verified." + case] = folder + "verified.json"
    if version == "S4":
        required.update(captureIndex=OBJECT + "/Capture/S3-AB/summary.json",
                        gripIndex=OBJECT + "/Grip/S4/manifest.json", ownership=OBJECT + "/Grip/S4/ownership.csv")
        extras["dock.Play"] = OBJECT + "/UE/S4-Play/dock.csv"
        extras["qaPlay"] = OBJECT + "/QA/S3PlayS4Final01/S4.md"
        extras["qaFailure"] = OBJECT + "/QA/S3PlayS4Failed01/S4.md"
        for case in (*CUP_CASES, "Play"):
            extras["audit." + case] = f"{OBJECT}/QA/S4Full01/{case}.csv"
        extras["editIndex"] = OBJECT + "/Grip/Edit-S4/manifest.json"
        for case in (*CUP_CASES, "OriginalA", "OriginalB"):
            extras["edit." + case] = f"{OBJECT}/Grip/Edit-S4/{case}.blend"
        for case in CUP_CASES:
            extras["dynamics." + case] = f"{OBJECT}/Grip/S4-Dynamics/{case}.csv"
    else:
        extras["dock.Play3"] = OBJECT + "/UE/S3-Play3/dock.csv"
    return required, extras


S3_FILES, S3_EXTRAS = _cup_layout("S3", S3_PLAY)
S4_FILES, S4_EXTRAS = _cup_layout("S4", ("Play",))
OLD_RUN = r"(?:Near-)?[0-9]{8}-[0-9]{6}-(?:[0-9]{6}-)?[0-9a-f]{8}"
VIDEO = {".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi"}
STEPS = dict(plan="需求与拍摄要求", capture="UE 模拟或实采", solve="识别",
             retarget="角色适配", interaction="交互", ue="UE 实机", review="验收交付")
STATUS = ("待规划", "进行中", "已完成", "失败", "阻塞")
DECISIONS = ("未决", "待复验", "退回", "已通过")


class _Files:
    """Only constants and full-match directory names reach this reader.

    Cache stats for this scan only. Reject junctions as well as symlinks on
    Windows. Recheck the open handle before consuming bounded metadata.
    """
    def __init__(self, root):
        self.root = Path(root)
        self.stats = {}

    def info(self, name):
        if name not in self.stats:
            self.stats[name] = None
            parent, _, leaf = name.rpartition("/")
            if (leaf in ("", ".", "..") or ":" in leaf or "\\" in leaf
                    or parent and not self.directory(parent)):
                return None
            try:
                s = (self.root / name).lstat()
            except OSError:
                return None
            if (not stat.S_ISLNK(s.st_mode)
                    and not getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                self.stats[name] = s
        return self.stats[name]

    def directory(self, name):
        s = self.info(name)
        return bool(s and stat.S_ISDIR(s.st_mode))

    def exists(self, name):
        s = self.info(name)
        return bool(s and stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size)

    def folders(self, parent, pattern):
        if not self.directory(parent):
            return []
        try:
            return sorted(key for key in os.listdir(self.root / parent)
                          if re.fullmatch(pattern, key) and self.directory(f"{parent}/{key}"))
        except OSError:
            return []

    def read(self, name, limit=262144, *, tail=False):
        if not self.exists(name) or (not tail and self.info(name).st_size > limit):
            return b""
        try:
            with (self.root / name).open("rb") as src:
                s = os.fstat(src.fileno())
                if s.st_nlink == 1 and os.path.samestat(self.info(name), s):
                    if tail:
                        src.seek(max(0, s.st_size - limit))
                        return src.read(limit)
                    data = src.read(limit + 1)
                    if len(data) <= limit:
                        return data
        except OSError:
            pass
        return b""

    def load(self, name, limit=262144):
        try:
            obj = json.loads(self.read(name, limit).decode("utf-8-sig"))
            if isinstance(obj, dict):
                return obj
        except (ValueError, RecursionError):
            pass
        return {}

    def csv_rows(self, name):
        try:
            text = self.read(name).decode("utf-8-sig")
            yield from csv.DictReader(io.StringIO(text))
        except (UnicodeError, csv.Error):
            return

    def updated(self, name):
        s = self.info(name)
        if s:
            try:
                return datetime.fromtimestamp(s.st_mtime, timezone.utc).isoformat(timespec="seconds")
            except (ValueError, OSError, OverflowError):
                pass
        return ""


def _text(value, limit=600):
    if not isinstance(value, str) or re.search(r"[a-zA-Z]:[\\/]|\\\\|(?:^|\s)/[^\s/]+/", value):
        return ""
    return " ".join(value.encode("utf8", "replace").decode().split())[:limit]


def _key(item):
    key = item.get("id")
    return key if isinstance(key, str) and re.fullmatch(r"[\w.-]{1,100}", key) else ""


def _number(value, maximum):
    return type(value) in (float, int) and 0 <= value <= maximum


def _rows(value):
    if isinstance(value, list):
        for row in value:
            if isinstance(row, dict):
                yield row


def _pick(value, choices):
    return value if value in choices else choices[0]


class _Evidence:
    def __init__(self, fs, group, fps=None):
        self.fs, self.group, self.fps = fs, group, fps
        self.items = []
        self.issues = []

    def add(self, kind, title, name, *, compare=False, required=False, **attrs):
        if not required and not self.fs.exists(name):
            return
        group = attrs.pop("group", self.group)
        key = hashlib.sha256((group + "/" + name).encode()).hexdigest()[:20]
        item = dict(id="e-" + key, title=title, group=group, kind=kind, path=name, **attrs)
        if _number(self.fps, 1000) and self.fps:
            item["fps"] = self.fps
        if name.endswith(".ahp"):
            item["format"] = "ahp"
        if compare:
            item["compare"] = True
        self.items.append(item)


def _near_run(fs, folder, recorded=""):
    # Never follow the (historically absolute) folder field in a manifest.
    candidates = fs.folders(folder + "/UserRuns", OLD_RUN)
    if isinstance(recorded, str) and recorded:
        parts = recorded.replace("\\", "/").rstrip("/").split("/")
        if len(parts) >= 2 and parts[-1] == "Export" and parts[-2] in candidates:
            return folder + "/UserRuns/" + parts[-2]
        return ""
    if len(candidates) == 1:
        return folder + "/UserRuns/" + candidates[0]
    return ""


def _raw(fs, camera):
    group = "S1-" + camera
    base = f"{OBJECT}/Capture/{group}"
    check = fs.load(base + "/check.json")
    e = _Evidence(fs, group, check.get("fps"))
    run = _near_run(fs, base, check.get("folder"))
    name = {"A": "A 主视角", "B": "B 侧面", "C": "C 反侧", "Torch": "手电前 3 秒"}[camera]
    counts = _right_hand(check)
    e.add("source", name + " · 原片", base + "/input.mp4", required=True, note=counts)
    if run:
        export = run + "/Export/"
        e.add("skeleton", name + " · 识别骨骼", export + "Performance.ahp", required=True)
        for file, label in (("Performance.fbx", "动作 FBX"), ("Performance.blend", "识别工程"),
                            ("tracking.csv", "左右手逐帧跟踪"), ("review.csv", "待复查帧")):
            e.add("download", name + " · " + label, export + file)
    e.add("ue", name + " · 独立 UE 手模", f"{OBJECT}/UE/Raw01/{group}/UE.mp4", required=True)
    e.add("report", name + " · 同步对照", f"{DELIVERY}/Clips/{group}.mp4", compare=True)
    e.add("report", name + " · 直接、推算与缺失", base + "/timeline.csv")
    e.add("report", name + " · 候选事件", base + "/events.json")
    e.add("report", name + " · 问题抽帧", f"{OBJECT}/QA/S1_Frames_01/{group}.jpg")
    for file, label in (("runtime_errors", "实机逐帧误差"), ("source_motion", "原片位移"),
                        ("events", "事件复核")):
        e.add("report", name + " · " + label, f"{OBJECT}/QA/Raw01_{camera}/{file}.csv")
    e.add("download", name + " · 未调姿工程", f"{OBJECT}/Grip/Edit-{camera}/Original.blend")
    return e.items


def _right_hand(check):
    try:
        counts = [check["states"]["R"][key]["frames"] for key in ("detected", "inferred", "missing")]
    except (KeyError, TypeError):
        return ""
    if all(type(v) is int and v >= 0 for v in counts) and sum(counts) == check.get("frames"):
        return "右手直接检出 {} 帧，推算 {} 帧，缺失 {} 帧。".format(*counts)
    return ""


def _grip(fs, case, title, take, size, edit):
    group = "S2-" + case
    base = f"{OBJECT}/UE/{group}"
    grip = f"{OBJECT}/Grip"
    e = _Evidence(fs, group, fs.load(base + "/Verified.json").get("rate"))
    # In the paired experiment the published left-hand track is B.
    for camera in take:
        e.add("source", f"{title} · 原片 {camera}", f"{OBJECT}/Capture/S1-{camera}/input.mp4",
              required=True)
    e.add("skeleton", title + " · 杯底局部骨骼", f"{grip}/S2{take}/S2A_{size}.ahp", required=True)
    e.add("ue", title + " · 独立 UE", base + "/UE.mp4", required=True)
    e.add("report", title + " · 同步对照", f"{DELIVERY}/Clips/{group}.mp4", compare=True)
    e.add("report", title + " · 逐帧回读", base + "/runtime.csv")
    e.add("report", title + " · 实机抽帧", f"{OBJECT}/QA/S1_Frames_01/{group}.jpg")
    e.add("report", title + " · 握姿与观测", f"{grip}/S2{take}/{size}_evidence.csv")
    if edit:
        e.add("download", title + " · 手杯可编辑工程", f"{grip}/Edit-{edit}.blend")
    return e.items


def _object_evidence(fs, cup):
    items = []
    for camera in ("A", "B", "C") if cup else ("Torch",):
        items.extend(_raw(fs, camera))
    common = _Evidence(fs, "S1-A" if cup else "S1-Torch")
    common.add("report", "Object01 · 原审片页", DELIVERY + "/Review.html")
    common.add("report", "独立复核记录", OBJECT + "/QA/Review.md")
    if not cup:
        return items + common.items
    common.add("report", "A、B · 原片换握抽帧", OBJECT + "/QA/S1_Frames_01/AB_F044_F048_F049_F052_F067.jpg")
    for case, title, take, size, edit in (
            ("Normal", "A 标准杯", "A", "Normal", "A/Normal"),
            ("Small", "A 仅缩小", "A", "Small", "A-Controls/SmallOnly"),
            ("Offset", "A 仅移位", "A", "Normal", "A-Controls/OffsetOnly"),
            ("Both", "A 缩小并移位", "A", "Small", "A/Small"),
            ("B", "B 标准杯", "B", "Normal", "B/Normal"),
            ("BC", "B+C 辅助试验", "BC", "Normal", "BC/Normal"),
            ("Side", "A 侧面观察", "A", "Normal", ""),
            ("Reverse", "A 反面观察", "A", "Normal", "")):
        items.extend(_grip(fs, case, title, take, size, edit))
    for pair in ("AB", "AC", "BC"):
        common.add("report", pair + " · 双机候选与缺口", f"{OBJECT}/Capture/S1-{pair}/series.csv")
    for take in ("A", "B", "BC"):
        common.add("report", take + " · 道具运动", f"{OBJECT}/Grip/S2{take}/S2Motion.csv")
        if take != "A":
            common.add("download", take + " · 小杯偏移工程", f"{OBJECT}/Grip/Edit-{take}/Small.blend")
            common.add("download", take + " · 小杯适配骨骼", f"{OBJECT}/Grip/S2{take}/S2A_Small.ahp")
    # These independent scheduled controls have no source-aligned timeline.
    for size, title in (("Normal", "标准杯"), ("Small", "小杯偏移")):
        demo = _Evidence(fs, "R1-" + size)
        demo.add("report", title + " · 程序拿放演示", f"{DELIVERY}/Clips/R1-{size}.mp4")
        demo.add("download", title + " · 合握模板", f"{OBJECT}/Grip/R01/{size}.ahp")
        items.extend(demo.items)
    return items + common.items


def _mp4_box(data, kind):
    """Read one standard MP4 box from the fixed, non-fragmented exports."""
    at = 0
    while at + 8 <= len(data):
        size, tag = struct.unpack_from(">I4s", data, at)
        if size < 8 or at + size > len(data):
            break
        if tag == kind:
            return data[at + 8:at + size]
        at += size
    raise ValueError("缺少完整的视频轨道")


def _cup_video(data, frames, source):
    # A signed but truncated export, or a different clock, must not be paired.
    # Silent H.264 at a constant 30 Hz. Read tables, never run a decoder.
    view = memoryview(data)
    if data[4:8] != b"ftyp" or not _mp4_box(view, b"mdat"):
        return False
    media = _mp4_box(_mp4_box(_mp4_box(view, b"moov"), b"trak"), b"mdia")
    if _mp4_box(media, b"hdlr")[8:12] != b"vide":
        return False
    header = _mp4_box(media, b"mdhd")
    clock, = struct.unpack_from(">I", header, 20 if header[0] else 12)
    table = _mp4_box(_mp4_box(media, b"minf"), b"stbl")
    if source:
        description = _mp4_box(table, b"stsd")
        if struct.unpack_from(">HH", description, 40) != (1920, 1440):
            return False
    entries, count, delta = struct.unpack_from(">III", _mp4_box(table, b"stts"), 4)
    samples, = struct.unpack_from(">I", _mp4_box(table, b"stsz"), 8)
    return entries == 1 and samples == count == frames and clock == delta * 30 > 0


def _cup_csv(data, key, count):
    lines = data.splitlines()
    if not key.startswith("frames."):
        lines = lines[1:]
    if key == "events":  # Sparse markers, not a sample at every tick.
        markers = [line.partition(b",")[0] for line in lines]
        return bool(markers) and all(v.isdigit() and len(v) <= 7 and int(v) < count for v in markers)
    start = 1 if key.startswith("dynamics.") else 0  # displacement belongs to the interval end
    if len(lines) != count - start:
        return False
    for i, row in enumerate(lines, start):
        frame, _, rest = row.partition(b",")
        if frame != str(i).encode() or not rest:
            return False
        if key.startswith("control.") and key.partition(".")[2] in CUP_CASES and rest.partition(b",")[0] != frame:
            return False
    return True


def _s4_batch(data, hashes, frames, play_frames):
    """Confirm the released grip inputs, not scores or source animation truth."""
    def rows(key):
        return list(csv.DictReader(io.StringIO(data[key].decode("utf-8-sig"))))

    capture = json.loads(data["captureIndex"])
    grip = json.loads(data["gripIndex"])
    if (grip["version"] != "S4" or grip["status"] != "generated" or grip["frames"] != frames
            or grip["fps"] != 30 or grip["motionHash"] != hashes["motion"]
            or grip["eventHash"] != hashes["events"] or grip["source"]["pairHash"] != hashes["series"]
            or capture["artifacts"]["series.csv"] != hashes["series"]
            or any(capture["view_" + k.lower()]["input.mp4"] != hashes["source." + k] for k in "AB")):
        return False
    if any(grip["variants"][case]["sha256"] != hashes["grip." + case] for case in CUP_CASES):
        return False
    edit_keys = [k for k in hashes if k.startswith("edit.")]
    if edit_keys:
        edits = json.loads(data["editIndex"])
        for key in edit_keys:
            case = key.partition(".")[2]
            entry = edits[case]
            if entry["blend"] != hashes[key]:
                return False
            if case in CUP_CASES:
                if entry["ahp"] != hashes["grip." + case] or entry["motion"] != hashes["motion"]:
                    return False
            elif entry["inputSHA256"] != grip["source"]["viewHashes"]["AB".index(case[-1])]:
                return False
    # In S4 hand ownership is specifically phase 2. A locked finger shape can
    # precede attachment and continue after support returns to the table.
    owner = rows("ownership")
    motion = rows("motion")
    if len(owner) != frames or len(motion) != frames:
        return False
    for index, (event, pose) in enumerate(zip(owner, motion)):
        active = grip["ownership"]["attach"] <= index < grip["ownership"]["detach"]
        locked = grip["marks"]["grip"] <= index < grip["marks"]["release"]
        if (event["attached"] != str(int(active)) or (pose["phase"] == "2") != active
                or event["finger_locked"] != str(int(locked))):
            return False

    expected = {S4_FILES[k].rsplit("/", 1)[-1]: hashes[k] for k in hashes
                if k.startswith("grip.") or k in ("motion", "events", "ownership")}
    for index, case in enumerate((*CUP_CASES, "Play")):
        # Never open paths embedded in the UE receipt. Compare basenames and
        # byte signatures for all seven inputs to the same fixed batch.
        inputs = json.loads(data["inputs." + case])
        if not isinstance(inputs, list) or len(inputs) != len(expected):
            return False
        actual = {}
        for record in inputs:
            folder, _, name = record["Path"].replace("\\", "/").rpartition("/")
            if not folder.endswith("/Grip/S4"):
                return False
            actual[name] = record["Hash"].lower()
        if actual != expected:
            return False
        count = play_frames if case == "Play" else frames
        controls = rows("control." + case)
        if len(controls) != count:
            return False
        for i, entry in enumerate(controls):
            if case == "Play":
                if entry["mode"] == "REPLAY" or not 0 <= int(entry["source_frame"]) < frames:
                    return False
            elif (entry["mode"] != "REPLAY" or int(entry["take"]) != index
                  or entry["active"] != owner[i]["attached"]):
                return False
        if "verified." + case in data:
            proof = json.loads(data["verified." + case])
            if (proof["tag"] != "S4-" + case or proof["frames"] != count
                    or proof["movie"] != hashes["ue." + case] or proof["raw"] != hashes["poses." + case]):
                return False
    return True


def _cup_verified(fs, manifest, version, required, paths):
    frames = manifest.get("frames")
    hashes = manifest.get("sha256")
    if (set(manifest) - {"schema", "enabled", "fps", "frames", "playFrames", "sha256", "issues"}
            or manifest.get("schema") != f"Object01.{version}.1" or manifest.get("fps") != 30
            or type(frames) is not int or frames != 170
            or not isinstance(hashes, dict) or not required.keys() <= hashes.keys() <= paths.keys()
            or any(not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v) for v in hashes.values())):
        return False
    # Exactly one explicit video key selects the complete interactive take.
    # Do not search the disk for a replacement or mix telemetry across takes.
    play_frames = manifest.get("playFrames")
    selected = [case for case in S3_PLAY if "ue." + case in hashes]
    if selected:
        if len(selected) != 1 or type(play_frames) is not int or play_frames <= 0:
            return False
    elif "playFrames" in manifest:
        return False
    if {key.partition(".")[2] for key in hashes}.intersection(S3_PLAY) != set(selected):
        return False
    # Do not sign off on a repeated camera or a source copied to a replay slot.
    media = [v for k, v in hashes.items() if k.startswith(("source.", "ue."))]
    if len(set(media)) != len(media):
        return False
    if not all(fs.exists(paths[key]) for key in hashes):
        return False
    metadata = {}
    for key, digest in hashes.items():
        name = paths[key]
        count = play_frames if key.partition(".")[2] in S3_PLAY else frames
        video = name.endswith(".mp4")
        limit = (128 if video else 8) * 1024**2
        data = fs.read(name, min(limit, fs.info(name).st_size))
        if not data or hashlib.sha256(data).hexdigest() != digest:
            return False
        if video and not _cup_video(data, count, key.startswith("source.")):
            return False
        if name.endswith(".ahp"):
            if (struct.unpack_from("<4sIIIf", data) != (b"AHP1", 1, frames, 66, 30)
                    or len(data) != 67 * 32 + frames * (66 * 7 + 1) * 4):
                return False
        if key.startswith("poses."):  # UE readback is checked locally only, never exposed to the browser.
            stride = 4 + 66 * 28
            if len(data) != count * stride or any(struct.unpack_from("<I", data, i * stride)[0] != i
                                                  for i in range(count)):
                return False
        if name.endswith(".csv") and not _cup_csv(data, key, count):
            return False
        if version == "S4" and (name.endswith(".json") or key in ("motion", "ownership") or key.startswith("control.")):
            metadata[key] = data
    return version == "S3" or _s4_batch(metadata, hashes, frames, play_frames)


def _add_cup_batch(fs, cup, warnings):
    # Publishing is opt-in and all-or-nothing. No manifest field can authorize
    # a filesystem path, change production state or promote a decision.
    if fs.info(S4_MANIFEST) is not None:
        version, filename, required, extras = "S4", S4_MANIFEST, S4_FILES, S4_EXTRAS
    elif fs.info(S3_MANIFEST) is not None:
        version, filename, required, extras = "S3", S3_MANIFEST, S3_FILES, S3_EXTRAS
    else:
        return
    paths = {**required, **extras}
    manifest = fs.load(filename)
    if manifest.get("enabled") is False:
        return
    try:
        valid = manifest.get("enabled") is True and _cup_verified(fs, manifest, version, required, paths)
    except (ValueError, TypeError, IndexError, KeyError, AttributeError, RecursionError, csv.Error, struct.error):
        valid = False
    if not valid:
        warnings.append(f"{version} 受控复验资料缺失、批次、时钟或签名不符，已隐藏新组。旧版证据仍可查看。")
        return
    clocks = dict.fromkeys(CUP_CASES, manifest["frames"])
    for case in S3_PLAY:
        if "ue." + case in manifest["sha256"]:
            clocks[case] = manifest["playFrames"]
    records = []
    for case, frames in clocks.items():
        group = version + "-" + case
        e = _Evidence(fs, group, 30)
        label = "按 E 交互" if version == "S4" or case == "Play3" else "旧版失败留档"
        title = f"{version} 受控 · " + CUP_CASES.get(case, f"{case} {label}（独立时钟）")

        def add(kind, label, key, **attrs):
            if key in manifest["sha256"]:
                e.add(kind, title + " · " + label, paths[key],
                      groupTitle=title, reference=True, **attrs)

        clock = dict(frames=frames, duration=frames / 30, startFrame=0)
        if case in S3_PLAY:
            add("ue", "独立 UE 交互录像", "ue." + case, **clock,
                note="按键改变动作时序，不能与原片按帧对齐。E 拿放，V 换视角，1/2 换尺寸，T 换位置，空格暂停，R 重来。")
            add("report", "原位放回修正量", "dock." + case, note="按游戏锚点修正落点，双机识别轨迹另行保留。")
            add("report", "按键交互独立终验", "qaPlay")
            add("report", "首录中断留档", "qaFailure")
        else:
            for camera in ("A", "B"):
                add("source", "原片 " + camera, "source." + camera,
                    note="已有 CupLab R1 程序拿放，仅供受控复验。剧情成品与真人效果另验。", **clock)
            add("skeleton", "适配骨骼", "grip." + case, **clock)
            add("ue", "独立 UE 回放", "ue." + case, **clock)
            add("report", "同步对照", "compare." + case, compare=True, **clock)
            add("download", "可编辑手杯工程", "edit." + case)
            add("report", "腕部位移分解", "dynamics." + case, note="以结束帧编号，F153 对应 F152 到 F153。")
        add("report", "逐帧回读", "runtime." + case)
        add("report", "逐帧独立复核", "audit." + case)
        add("report", "控制记录", "control." + case)
        add("report", "实机帧序", "frames." + case)
        add("report", "骨骼名称", "bones." + case)
        if case == "Normal":
            add("report", "四档独立复核", "qa")
            add("report", "四档审片页", "review", note="同目录 Play.cmd 按 E 拿放，Replay.cmd 按原时钟回放。")
            add("report", "共用道具轨迹", "motion")
            add("report", "手杯绑定与指形", "ownership",
                note="绑定从 F36 持续至 F133，F134 解除。手指 F30 握紧，F145 开始松开。")
            add("report", "动作事件", "events")
            add("report", "逐帧观测与约束", "observations")
            add("report", "双机观测与缺口", "series")
            for camera in ("A", "B"):
                add("download", camera + " 机未调姿工程", "edit.Original" + camera)
        records.extend(e.items)
    issues = []
    for row in _rows(manifest.get("issues")):
        case, frame = row.get("case"), row.get("frame")
        title = _text(row.get("title"), 100)
        if (isinstance(case, str) and case in clocks and type(frame) is int
                and 0 <= frame < clocks[case] and title):
            issues.append(dict(id=f"{version}-{case}-{frame}-{len(issues)}", group=version + "-" + case,
                               frame=frame, seconds=frame / 30, title=title, note=_text(row.get("note"))))
    cup["evidence"][:0] = records
    cup["issues"][:0] = issues


def _action(raw):
    action = {k: _text(raw.get(k)) for k in ("title", "owner", "blocker", "next", "input",
                                            "updatedAt", "blockedSince")}
    action.update(id=_key(raw), stage=_pick(raw.get("stage"), tuple(STEPS)),
                  status=_pick(raw.get("status"), STATUS), source="catalog",
                  acceptance=_pick(raw.get("acceptance"), DECISIONS[:-1]), version=1,
                  history=[], jobIds=[], steps=[], evidence=[], issues=[], conditions=[])
    steps = {_key(step): step for step in _rows(raw.get("steps"))}
    for key, title in STEPS.items():
        step = steps.get(key, {})
        note = _text(step.get("note"))
        statuses = STATUS + ("已跳过",) if key == "interaction" and note else STATUS
        action["steps"].append(dict(id=key, title=title, note=note,
                                    status=_pick(step.get("status"), statuses),
                                    acceptance=_pick(step.get("acceptance"), DECISIONS)))
    for kind in ("conditions", "issues"):
        seen = set()
        for row in _rows(raw.get(kind)):
            item = dict(id=_key(row), title=_text(row.get("title")), note=_text(row.get("note")))
            if not item["id"] or not item["title"] or item["id"] in seen:
                continue
            seen.add(item["id"])
            if kind == "conditions":
                item["acceptance"] = _pick(row.get("acceptance"), DECISIONS)
            else:
                item["group"] = _text(row.get("group"), 100)
                for field in ("frame", "seconds"):
                    if _number(row.get(field), 10000000):
                        item[field] = row[field]
            action[kind].append(item)
    return action


def _morning_reference(fs, requirement, action, raw, scenes):
    # Bind to the documented scene key and action prefix, never the path
    # or a free-form number contained in an imported description.
    key = requirement["id"]
    code = "08" if key == "object01-cup" else key.removeprefix("morning-")
    if (not re.fullmatch(r"0[1-9]|[1-3][0-9]|4[0-4]", code)
            or key != ("object01-cup" if code == "08" else "morning-" + code)
            or not requirement["scene"].startswith(code + " · ")):
        return
    if not (key == "object01-cup" and action["id"] == "object01-cup-take"
            or re.fullmatch(f"morning-{code}-[0-9]{{2}}", action["id"])):
        return
    group = "morning-" + code
    path = f"{SCENES}/Scene{code}.mp4"
    if not fs.exists(path):
        return
    note = next((_text(e.get("note")) for e in _rows(raw.get("evidence"))
                 if e.get("group") == group and e.get("kind") == "report"), "")
    ref = dict(id=group + "-reference", kind="report", group=group, fps=60, path=path,
               reference=True, title=f"第{code}场 · 原有UE试玩参考",
               note=note or "原有场次参考，静音。整场范围不等于动作起止。")
    scene = scenes.get(code, {})
    frames = scene.get("frames")
    if type(frames) is int and 0 < frames < 10000000 and scene.get("bytes") == fs.info(path).st_size:
        ref.update(frames=frames, duration=frames / 60)
    action["evidence"].append(ref)


def _requirements(fs, warnings):
    requirements, actions = {}, set()
    mapping = fs.load(SCENES + "/mapping.json")
    scenes = {s["scene"]: s for s in _rows(mapping.get("scenes"))
              if mapping.get("fps") == 60 and isinstance(s.get("scene"), str)}
    for source in ("object01", "morning"):
        doc = fs.load(f"{IMPORTS}/{source}.json", 4194304)
        if source == "object01":
            review = fs.read(OBJECT + "/QA/Review.md")
            current = review and hashlib.sha256(review).hexdigest() == doc.get("reviewSha256")
        for row in _rows(doc.get("requirements")):
            key = _key(row)
            if not key or not _text(row.get("title")):
                continue
            if key not in requirements:
                requirements[key] = dict(id=key, source="catalog", actions=[],
                                         priority=_pick(row.get("priority"), ("", "高", "中", "低")),
                                         **{k: _text(row.get(k)) for k in ("project", "scene", "title")})
            elif not requirements[key]["priority"] and row.get("priority") in ("高", "中", "低"):
                requirements[key]["priority"] = row["priority"]
            for raw in _rows(row.get("actions")):
                aid = _key(raw)
                if not aid or aid in actions or not _text(raw.get("title")):
                    continue
                item = _action(raw)
                if source == "object01" and aid in ("object01-cup-take", "object01-torch-focus"):
                    item.update(module="Object01", mode="hands")
                    cup = aid == "object01-cup-take"
                    item["evidence"] = _object_evidence(fs, cup)
                    counts = [e["note"] for e in item["evidence"] if e.get("note")]
                    if cup and len(counts) == 3:
                        item["steps"][2]["note"] += " " + " ".join(
                            camera + " " + note for camera, note in zip("ABC", counts))
                    if cup and key == "object01-cup":
                        _add_cup_batch(fs, item, warnings)
                    if not current:
                        for stage in item["steps"] + item["conditions"]:
                            if stage["acceptance"] == "已通过":
                                stage["acceptance"] = "待复验"
                        item.update(acceptance="待复验", next="独立复核记录变化或缺失，请复查裁定。")
                _morning_reference(fs, requirements[key], item, raw, scenes)
                requirements[key]["actions"].append(item)
                actions.add(aid)
    return list(requirements.values())


def _job(e, module, title, mode, status, record, category="历史作业"):
    for item in e.items:
        item.setdefault("groupTitle", title)
        if category == "参考基准":
            item["reference"] = True
    return dict(id=e.group, title=title, module=module, mode=mode, status=status,
                category=category, updatedAt=e.fs.updated(record), evidence=e.items,
                statusLabel=status, issues=e.issues)


def _state(job, task):
    status = _text(task.get("status"), 40)
    job["status"] = status
    job["statusLabel"] = {
        "done": "已完成", "running": "进行中", "stopping": "正在停止", "failed": "失败",
        "cancelled": "已停止", "interrupted": "已中断", "queued": "排队中",
        "pending": "等待中", "error": "失败", "processing": "处理中",
    }.get(status, status or "状态未知")
    if _number(task.get("progress"), 100):
        job["progress"] = min(task["progress"], 99 if status == "running" else 100)
    return job


def _live_progress(fs, job, folder, origin):
    # UI01/02 persist the task on launch and exit. While running, only take
    # the numeric progress markers emitted by the original workers.
    if job["status"] != "running":
        return
    log = folder + "/run.log"
    body = fs.read(log, 32768, tail=True)
    if origin == "UI01":
        values = [round(100 * float(v)) for v in re.findall(rb"(?m)^@@ ([01](?:\.[0-9]{1,9})?) ", body)]
    else:
        values = [int(v) for v in re.findall(rb"(?m)^UE_STEP ([0-9]{1,3}) ", body)]
    if values:
        job["progress"] = max(job.get("progress", 0), min(99, max(values)))
        job["updatedAt"] = max(job["updatedAt"], fs.updated(log))


def _source(e, folder, task, prepared):
    if prepared and e.fs.exists(prepared):
        e.add("source", "识别输入", prepared)
    elif isinstance(task.get("ext"), str) and task["ext"] in VIDEO:
        e.add("source", "原片", folder + "/input" + task["ext"])


def _review_marks(e, path):
    labels = dict(visibility_change="可见性变化", screen_delta="画面位移", views_disagree="视角不一致",
                  interpolated="插值推算", limited_support="观测不足", occlusion_refit="遮挡后重新拟合",
                  unstable_position="位置不稳", withheld="保留缺失", optical_motion="光流运动",
                  finger_offset="手指偏移", loss_boundary="跟踪中断边界", mesh_offset="网格偏移",
                  between_frames="帧间变化")
    seen = set()
    for row in e.fs.csv_rows(path):
        value = row.get("frame") or ""
        if not re.fullmatch(r"[0-9]{1,7}", value) or int(value) in seen:
            continue
        frame = int(value)
        seen.add(frame)
        reasons = [labels[k] for k in (row.get("reason") or "").split("|") if k in labels]
        issue = dict(id=f"{e.group}-{frame}", group=e.group, frame=frame,
                     title="、".join(reasons) or "待复查帧", note="历史作业自动标记，需对照画面确认。")
        if _number(e.fps, 1000) and e.fps:
            issue["seconds"] = frame / e.fps
        e.issues.append(issue)
        if len(seen) == 100:  # The full set remains downloadable as review.csv.
            break


def _hand_files(e, run):
    if not run:
        return
    base = run + "/Export/"
    _review_marks(e, base + "review.csv")
    e.add("skeleton", "动作骨骼", base + "Performance.ahp")
    e.add("ue", "独立 UE 手模", base + "Performance-UE.mp4")
    e.add("report", "原片与手模对照", base + "Performance-Compare.mp4", compare=True)
    for file, label in (("Performance.fbx", "手部 FBX"), ("Performance.blend", "可编辑工程"),
                        ("Hands.npz", "手部轨迹"), ("RigTargets.npz", "目标骨骼")):
        e.add("download", label, base + file)
    for file, label in (("tracking.csv", "逐帧跟踪"), ("review.csv", "待复查帧"),
                        ("Timeline.csv", "采集时钟"), ("Joints.csv", "逐帧关节"),
                        ("Depth.mp4", "深度图"), ("Secondary.mp4", "副机画面"),
                        ("PairFrames.csv", "双机逐帧来源"), ("Fingertips.csv", "指尖接触候选"),
                        ("finger_evidence.csv", "手指证据"), ("Review.html", "本机审片页")):
        e.add("report", label, base + file)


def _manny_files(e, folder, key, body):
    base = folder + "/Manny/"
    # Compare embeds the real game viewport and the input. There is no
    # standalone UE video in these directories. Never pass it off as one.
    e.add("report", "原片与 UE 角色对照", base + "Compare.mp4", compare=True)
    e.add("report", "实机逐帧回读", base + "Frames/runtime.csv")
    e.add("report", "动画逐帧记录", base + "editor.csv")
    stem = "Body" if body else "Hands"
    e.add("download", "UE 动画 FBX", base + f"A_{stem}_{key[:12]}.fbx")
    if body:
        e.add("download", "源动作 FBX", folder + "/Solve/input/input_seed0.fbx")
        e.add("download", "全身轨迹", folder + "/Solve/input/input_seed0.npz")
        e.add("download", "防滑可编辑工程", base + "Blender/Manny.blend")
        e.add("download", "重定向 FBX", base + "Blender/Manny.fbx")
        e.add("report", "骨骼传输检查", base + "transfer.json")


def _desktop(fs):
    for origin in ("UI01", "UI02", "UI03"):
        base = "Results/" + origin
        for key in fs.folders(base, r"[0-9a-f]{32}"):
            folder = f"{base}/{key}"
            record = folder + "/task.json"
            task = fs.load(record)
            if task.get("id") != key or not isinstance(task.get("status"), str):
                continue
            body = task.get("mode") == "body"
            lidar = task.get("preset") == "lidar"
            mode = "body" if body else "lidar" if lidar else "hands"
            run = _near_run(fs, folder) if task.get("preset") == "near" else folder + "/Run"
            summary = fs.load(run + "/Export/summary.json") if run and not body else {}
            e = _Evidence(fs, origin + "-" + key, task.get("fps") or summary.get("fps"))
            module = origin
            label = "全身" if body else "手部"
            if lidar:
                pair = fs.load(run + "/Export/Pair.json")
                if pair.get("refinement") or fs.exists(run + "/Export/Fingertips.csv"):
                    module, label = "UI07", "双机指尖"
                elif task.get("paired") or pair:
                    module = "UI06"
                    fallback = task.get("pairFallback") or pair.get("enabled") is False
                    label = "双机回退主机" if fallback else "双机"
                else:
                    module, label = "UI04", "单机深度"
            if origin != "UI01":
                label += " · 防滑转 UE" if origin == "UI03" else " · 转 UE"
                if module != origin:
                    module += " / " + origin
            elif module != origin:
                module += " / UI01"
            prepared = folder + "/Solve/input/input_30fps.mp4" if body else run + "/constant.mp4" if run else ""
            _source(e, folder, task, prepared)
            if task["status"] == "done":
                if not body:
                    _hand_files(e, run)
                if origin != "UI01":
                    _manny_files(e, folder, key, body)
            title = " · ".join(t for t in (module, label, _text(task.get("name"), 96), key[:8]) if t)
            job = _state(_job(e, module, title, mode, "", record), task)
            _live_progress(fs, job, folder, origin)
            yield job


def _other_jobs(fs):
    base = "FlowHMR/output/web_jobs"
    for key in fs.folders(base, r"[0-9]{8}_[0-9]{6}_[0-9a-f]{6}"):
        folder = f"{base}/{key}"
        record = folder + "/job.json"
        task = fs.load(record)
        if task.get("id") != key or not isinstance(task.get("status"), str):
            continue
        e = _Evidence(fs, "body-" + key, task.get("fps"))
        _source(e, folder, task, folder + "/input.mp4")
        if task["status"] == "done":
            e.add("download", "全身动作 FBX", folder + "/motion.fbx")
            e.add("download", "全身轨迹", folder + "/motion.npz")
            e.add("download", "关键帧", folder + "/keyframes.npz")
        title = " · ".join(t for t in ("UI01 全身", _text(task.get("filename"), 96), key) if t)
        yield _state(_job(e, "UI01", title, "body", "", record), task)
    for key in fs.folders(LEGACY, OLD_RUN):
        run = LEGACY + "/" + key
        meta = fs.load(run + "/input.json")
        record = run + "/Export/说明.md"
        if not meta or not fs.exists(record):
            continue
        e = _Evidence(fs, "hands-" + key, meta.get("fps"))
        # No dereferencing external source paths from legacy input.json.
        e.add("source", "识别输入", run + "/constant.mp4")
        _hand_files(e, run)
        yield _job(e, "UI01", "UI01 手部历史 · " + key, "hands", "已导出", record)


def _reviews(fs):
    # A review is a separate record. Never guess which job it belongs to
    # from a matching filename, source duration, or a character name.
    for module, title, folder, movie, files in (
        ("UI05", "全身角色适配", "Results/UI05/R03", "FlowLab-Compare.mp4",
         (("Checks/Retarget.fbx", "角色动作 FBX"), ("Checks/Motion.png", "工作台预览"))),
        ("UI06", "双机实测", "Deliveries/FlowLab-UI06", "FlowLab-Dual-LiDAR.mp4",
         (("PairFrames.csv", "双机逐帧来源"),)),
        ("UI07", "双机指尖复验", "Deliveries/FlowLab-UI07", "UE-Before-After.mp4",
         (("Contact-Slow.mp4", "接触慢放"), ("Fingertips.csv", "指尖候选"),
          ("Gaps.csv", "逐帧间距"), ("Thumb-Audit.html", "拇指复核"), ("Thumb-F642.png", "拇指抽帧"))),
    ):
        video = folder + "/" + movie
        if not fs.exists(video):
            continue
        e = _Evidence(fs, module + "-review")
        e.add("report", title + " · 同步对照", video, compare=True)
        e.add("report", "UE 角色对照", folder + "/Manny.mp4", compare=True)
        e.add("report", "原审片页", folder + "/Review.html")
        for file, label in files:
            e.add("download" if file.endswith(".fbx") else "report", label, folder + "/" + file)
        yield _job(e, module, module + " · " + title, "body" if module == "UI05" else "lidar",
                   "有审片记录", video, "审片记录")


def _game(fs):
    library = fs.load(GAME + "/Library/library.json")
    report = GAME + "/Report"
    verified = fs.load(report + "/verified.json")
    checked = {_key(row): row for row in _rows(verified.get("cases"))}
    events = {}
    for row in fs.csv_rows(report + "/events.csv"):
        frame = row.get("start") or ""
        if re.fullmatch("[0-9]{1,7}", frame):
            events.setdefault(row.get("id"), []).append((int(frame), row))
    seen = set()
    for case in _rows(library.get("cases")):
        key = _key(case)
        if key in seen or not re.fullmatch("[BH][0-9]{2}", key):
            continue
        seen.add(key)
        mode = "body" if key.startswith("B") else "hands"
        run = GAME + "/Runs/R01/" + key
        e = _Evidence(fs, "game01-r01-" + key, case.get("fps"))
        clip = f"{report}/Clips/{key}.mp4"
        e.add("report", key + " · 逐帧同步对照", clip, compare=True)
        original = f"{GAME}/Library/{key}"
        e.add("source", key + " · 原动作", original + "/rgb.mp4")
        # A delayed solve has no matching first frame. Only the precomposed
        # comparison includes the missing lead-in. Do not start both at F0.
        verification = checked.get(key, {})
        first = verification.get("first")
        count = case.get("frames")
        aligned = (type(first) is int and first == 0 and type(count) is int and count > 0
                   and count == verification.get("source") == verification.get("output"))
        replay = f"{GAME}/Runs/R01/Play/{key}"
        label = f" · 从原片 F{first} 开始" if _number(first, 1000000) and first else ""
        e.add("ue" if aligned else "report", key + " · 独立 UE" + label, replay + "/rgb.mp4")
        preview = {}
        if mode == "body" and aligned and fs.exists(original + "/rgb.mp4") and fs.exists(replay + "/rgb.mp4"):
            take = fs.load(run + "/Manny/take.json")
            if (take.get("mode") == mode and take.get("fps") == e.fps == 30
                    and count == take.get("frames") == fs.load(replay + "/proof.json").get("n")
                    == fs.load(original + "/proof.json").get("n")):
                preview = dict(format="ue-poses-csv", role="skeleton", frames=count, startFrame=0)
        pose_title = "实机逐帧骨骼" if preview or mode == "hands" else "骨骼回读（独立时钟）"
        e.add("report", key + " · " + pose_title, replay + "/poses.csv", **preview)
        if mode == "hands":
            near = _near_run(fs, run)
            if near:
                e.add("skeleton", "手部骨骼", near + "/Export/Performance.ahp")
        else:
            e.add("download", "可编辑工程", run + "/Manny/Blender/Manny.blend")
        stem = "Body" if mode == "body" else "Hands"
        e.add("download", "UE 动画 FBX", run + f"/Manny/A_{stem}_R01_{key}.fbx")
        e.add("report", "全库逐帧审片", report + "/Review.html")
        e.add("report", "全库问题帧", report + "/events.csv")
        title = f"Game01 · R01 · {key} " + _text(case.get("title"), 96)
        status = "有复核记录" if key in checked else "参考样本"
        e.issues = [dict(id=f"{key}-{i}", title=_text(row.get("alert")), frame=frame,
                         group=e.group, note=_text(row.get("first_detail")))
                    for i, (frame, row) in enumerate(events.get(key, ()))]
        yield _job(e, "Game01", title.strip(), mode, status, clip, "参考基准")


# Interaction01 is an opt-in release area. The directory index never visits
# working material. The Desk publisher shares this contract and these checks.
INTERACTION_HOME = "Results/Interaction01/Published"
INTERACTION_ID = r"[0-9a-f]{32}"
INTERACTION_SCHEMA = "Interaction01.1"
INTERACTION_FILES = {
    "input.mp4": ("source", "原片"),
    "input2.mp4": ("source", "副机原片"),
    "Performance.ahp": ("skeleton", "手部骨骼"),
    "UE.mp4": ("ue", "独立 UE 实机"),
    "compare.mp4": ("report", "同步对照"),
    "review.json": ("report", "复核数据"),
    "review.md": ("report", "复核说明"),
    "reference.mp4": ("report", "独立参考片"),
}
INTERACTION_STATUS = {
    "running": "进行中", "failed": "失败", "partial": "局部结果",
    "review": "待核", "reference": "只读参考",
}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def interaction_json(data):
    """Reject ambiguous duplicate JSON fields, including repeated file slots."""
    def unique(pairs):
        result = dict(pairs)
        _require(len(result) == len(pairs), "清单包含重复键")
        return result

    def reject(_):
        raise ValueError("无效的数值")

    obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=reject)
    _require(isinstance(obj, dict), "需要 JSON 对象")
    return obj


def _public_text(value, limit):
    _require(isinstance(value, str) and 0 < len(value) <= limit and value.strip()
             and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\\]|(?:[a-z]{1,16}:|\.{1,2})/"
                               r"|(?:^|\s)/[^\s/]+/|\b(?:private|blind|source|intake)/"
                               r"|(?:javascript|data|file):|<\s*(?:script|iframe)|\]\s*\(", value, re.I),
             "公开说明为空、过长或包含路径或链接")
    return value.strip()


def _review_text(data, name):
    if name == "review.md":
        _public_text(data.decode("utf-8-sig"), 262144)
        return

    def check(value):
        if isinstance(value, dict):
            for key, item in value.items():
                _public_text(key, 96)
                _require(not re.search(r"path|filename|directory|url|token|password|command|secret", key, re.I),
                         "请移除复核数据中的内部字段")
                check(item)
        elif isinstance(value, list):
            for item in value:
                check(item)
        elif isinstance(value, str) and value:
            _public_text(value, 8192)
        elif isinstance(value, float):
            _require(math.isfinite(value), "复核数据含无效数值")

    check(interaction_json(data))


def _subboxes(data, name):
    pos = 0
    while pos < len(data):
        size, tag = struct.unpack_from(">I4s", data, pos)
        _require(8 <= size <= len(data) - pos, "视频索引已截断")
        if tag == name:
            yield data[pos + 8:pos + size]
        pos += size


def _video_clock(stream, length):
    """Inspect a self-contained constant-rate MP4 without decoding or running a worker."""
    movie, payload, pos = None, 0, 0
    while pos < length:
        stream.seek(pos)
        size, tag = struct.unpack(">I4s", stream.read(8))
        header = 8
        if size == 1:
            size, = struct.unpack(">Q", stream.read(8))
            header = 16
        _require(header <= size <= length - pos and (pos or tag == b"ftyp"), "视频封装不完整")
        if tag == b"moov":
            _require(movie is None and size <= 16 * 1024**2, "无效的视频索引")
            movie = memoryview(stream.read(size - header))
        elif tag == b"mdat":
            payload += size - header
        pos += size
    _require(movie is not None and payload, "视频缺少索引或数据")
    tracks = list(_subboxes(movie, b"trak"))
    _require(len(tracks) == 1, "请使用单视频轨、无音频的公开审片副本")
    track = tracks[0]
    media = _mp4_box(track, b"mdia")
    _require(_mp4_box(media, b"hdlr")[8:12] == b"vide", "缺少主视频轨道")
    header = _mp4_box(media, b"mdhd")
    _require(header[0] in (0, 1), "无效的视频时钟")
    clock, duration = (struct.unpack_from(">IQ", header, 20) if header[0] else
                       struct.unpack_from(">II", header, 12))
    info = _mp4_box(media, b"minf")
    refs = _mp4_box(_mp4_box(info, b"dinf"), b"dref")
    _require(struct.unpack_from(">I", refs, 4)[0] == 1 and refs[12:16] == b"url "
             and struct.unpack_from(">I", refs, 16)[0] == 1, "禁止引用外部媒体文件")
    table = _mp4_box(info, b"stbl")
    # A B-frame composition offset is allowed only when the container edits
    # it back to zero. Empty edits would silently offset the shared timeline.
    edit = next(_subboxes(track, b"edts"), None)
    start = 0
    if edit is not None:
        elst = _mp4_box(edit, b"elst")
        _require(struct.unpack_from(">I", elst, 4)[0] == 1, "视频含多段时移")
        start, speed = (struct.unpack_from(">qI", elst, 16) if elst[0] else
                        struct.unpack_from(">iI", elst, 12))
        _require(start >= 0 and speed == 65536, "不支持延时或变速轨道")
    offsets = next(_subboxes(table, b"ctts"), None)
    first = struct.unpack_from(">I", offsets, 12)[0] if offsets is not None else 0
    _require(first == start, "视频起始时钟不为零")
    timing = _mp4_box(table, b"stts")
    entries, frames, delta = struct.unpack_from(">III", timing, 4)
    _require(entries == 1 and frames > 0 and clock > 0 and delta > 0 and duration == frames * delta,
             "请提供完整的恒定帧率视频")
    sizes = _mp4_box(table, b"stsz")
    fixed, count = struct.unpack_from(">II", sizes, 4)
    _require(count == frames and (fixed or len(sizes) == 12 + count * 4), "视频帧数不符")
    total = fixed * count if fixed else sum(n for n, in struct.iter_unpack(">I", sizes[12:]))
    _require(0 < total == payload, "视频载荷不完整")
    desc = _mp4_box(table, b"stsd")
    _require(desc[12:16] in (b"avc1", b"avc3", b"hvc1", b"hev1", b"vp09", b"av01"),
             "不支持的视频编码")
    width, height = struct.unpack_from(">HH", desc, 40)
    _require(width and height and clock <= delta * 480, "画幅或帧率无效")
    return dict(frames=frames, fps=clock / delta)


def _hand_clock(stream, length):
    magic, version, frames, bones, fps = struct.unpack("<4sIIIf", stream.read(20))
    _require(magic == b"AHP1" and version == 1 and bones == 66 and frames > 0 and 0 < fps <= 480
             and length == (bones + 1) * 32 + frames * (bones * 7 + 1) * 4, "AHP1 头或长度不符")
    stream.seek(32)
    names = [stream.read(32).rstrip(b"\0").decode("ascii") for _ in range(bones)]
    shown = ["wrist", "forearm"] + [f"{finger}0{i}" for finger in ("Index", "Middle", "Ring", "Little", "Thumb")
                                    for i in (1, 2, 3)]
    for start, side in ((0, "_R"), (33, "_L")):
        _require(names[start:start + len(shown)] == [part + side for part in shown], "骨骼顺序与审片器不符")
    return dict(frames=frames, fps=fps)


def interaction_asset(fs, path, name, expected, output=None):
    """Read exactly the approved file. An optional writer is used offline only."""
    _require(name in INTERACTION_FILES and isinstance(expected, str) and
             re.fullmatch("[0-9a-f]{64}", expected), "文件名或签名无效")
    _require(fs.exists(path), "文件缺失或不允许读取")
    before = fs.info(path)
    limit = 1024**3 if name.endswith(".mp4") else 120 * 1024**2 if name.endswith(".ahp") else 262144
    _require(before.st_size <= limit, "文件超出审片限制")
    digest = hashlib.sha256()
    with (fs.root / path).open("rb") as src:
        current = os.fstat(src.fileno())
        _require(os.path.samestat(current, before) and current.st_nlink == 1, "文件已替换")
        while chunk := src.read(1024**2):
            _require(src.tell() <= before.st_size, "文件长度已变化")
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
        _require(digest.hexdigest() == expected and src.tell() == before.st_size, "文件签名不符")
        src.seek(0)
        meta = dict(sha256=expected, bytes=before.st_size)
        if name.endswith(".mp4"):
            meta.update(_video_clock(src, before.st_size))
        elif name.endswith(".ahp"):
            meta.update(_hand_clock(src, before.st_size))
        else:
            _review_text(src.read(limit + 1), name)
        final = os.fstat(src.fileno())
        _require(final.st_mtime_ns == before.st_mtime_ns and final.st_size == before.st_size
                 and final.st_nlink == 1, "文件正在变化")
    return meta


def interaction_job(fs, folder, key, manifest):
    """One opaque publication = one reference-only job, never a requirement."""
    _require(re.fullmatch(INTERACTION_ID, key) and manifest.get("id") == key and
             manifest.get("schema") == INTERACTION_SCHEMA and
             not manifest.keys() - {"schema", "id", "status", "mode", "files", "issues", "progress", "note", "label"},
             "作业编号、版本或字段无效")
    status, mode = manifest.get("status"), manifest.get("mode", "hands")
    _require(status in tuple(INTERACTION_STATUS) and mode in ("body", "hands", "lidar"), "任务类型或状态无效")
    files = manifest.get("files")
    _require(isinstance(files, dict) and files and files.keys() <= INTERACTION_FILES.keys(), "资料列表无效")
    _require("input2.mp4" not in files or "input.mp4" in files, "副机缺少配对原片")
    _require("Performance.ahp" not in files or mode != "body", "全身任务不能使用手部骨骼预览")
    job_id = "interaction01-" + key
    e = _Evidence(fs, job_id)
    clocks, movies = {}, set()
    for name, (kind, title) in INTERACTION_FILES.items():
        if name not in files:
            continue
        path = folder + "/" + name
        record = files[name]
        _require(isinstance(record, dict), "文件记录无效")
        actual = interaction_asset(fs, path, name, record.get("sha256"))
        _require(actual == record, "文件头与清单不一致")
        group = "reference" if name == "reference.mp4" else "main"
        attrs = dict(reference=True)
        if "fps" in actual:
            frames, fps = actual["frames"], actual["fps"]
            count, rate = clocks.setdefault(group, (frames, fps))
            _require(count == frames and math.isclose(rate, fps, rel_tol=1e-6), "同组媒体时钟不一致")
            attrs.update(frames=frames, fps=fps, duration=frames / fps, startFrame=0)
        if name.endswith(".mp4"):
            _require(actual["sha256"] not in movies, "同一段视频重复占用轨道")
            movies.add(actual["sha256"])
        if group == "reference":
            attrs.update(group=job_id + "-ref", groupTitle=key[:12] + " · 独立参考")
        e.add(kind, title, path, compare=name == "compare.mp4", **attrs)
    issues = manifest.get("issues", [])
    _require(isinstance(issues, list) and len(issues) <= 200, "问题列表无效")
    for i, row in enumerate(issues):
        _require(isinstance(row, dict) and not row.keys() - {"group", "frame", "title", "note"}, "问题字段无效")
        group, frame = row.get("group", "main"), row.get("frame")
        _require(group in ("main", "reference") and group in clocks and type(frame) is int
                 and 0 <= frame < clocks[group][0], "问题帧超出指定时钟")
        e.issues.append(dict(id=f"{job_id}-{i}", group=job_id + ("-ref" if group == "reference" else ""),
                             frame=frame, seconds=frame / clocks[group][1], title=_public_text(row.get("title"), 72),
                             note=_public_text(row["note"], 400) if row.get("note") else ""))
    view = "双机" if "input2.mp4" in files else "单机" if "input.mp4" in files else "资料"
    label = INTERACTION_STATUS[status]
    category = "参考基准" if status == "reference" else "交互动画"
    caption = _public_text(manifest["label"], 48) if "label" in manifest else view
    job = _job(e, "Interaction01", f"交互动画 · {caption} · {key[:12]}", mode, status,
               folder + "/manifest.json", category)
    job["statusLabel"] = label
    if "note" in manifest:
        job["note"] = _public_text(manifest["note"], 400)
        job["evidence"][0]["note"] = job["note"]
    if "progress" in manifest:
        _require(_number(manifest["progress"], 100), "进度必须为 0 到 100 的数值")
        job["progress"] = manifest["progress"]
    return job


def _interaction_jobs(fs, warnings):
    rejected = 0
    for key in fs.folders(INTERACTION_HOME, INTERACTION_ID):
        folder = INTERACTION_HOME + "/" + key
        try:
            manifest = interaction_json(fs.read(folder + "/manifest.json"))
            yield interaction_job(fs, folder, key, manifest)
        except (OSError, ValueError, IndexError, struct.error, RecursionError):
            rejected += 1
    if rejected:
        warnings.append(f"{rejected} 条交互动画资料未通过清单、签名或时钟检查，已跳过。")


def collect(root):
    """Return a fresh snapshot. Backend owns revisions, user edits and URLs."""
    fs = _Files(root)
    warnings = []
    jobs = [*_desktop(fs), *_other_jobs(fs), *_reviews(fs), *_interaction_jobs(fs, warnings)]
    jobs.sort(key=lambda job: job["updatedAt"], reverse=True)
    jobs.extend(_game(fs))
    result = {"requirements": _requirements(fs, warnings), "jobs": jobs}
    if warnings:
        result["warnings"] = warnings
    return result
