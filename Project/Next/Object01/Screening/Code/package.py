"""Offline Object01 review. Use post-run Grip cues and UE output checks, never source truth.

--trial creates a new private test directory with old S1/S2 media only.
--preview [--play S3-Play|S3-Play2|S3-Play3] isolates the four S3 replays.
--pack uses S3Source/Input/{A,B}.mp4 and S3-{Normal,Small,Offset,Both,Play3}/UE.mp4.
Interactive playback has a separate clock. Always show complete videos with no trimming.
"""
import argparse
import csv
import hashlib
import json
import os
from fractions import Fraction
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
UE = ROOT / "Results/Object01/UE"
DELIVERY = ROOT / "Deliveries/FlowLab-Object01"
TEST = UE.parent / "Review/Test"
PLAY_DIRS = ("S3-Play", "S3-Play2", "S3-Play3")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def url(path, directory):
    return quote(Path(os.path.relpath(path, directory)).as_posix(), safe="/-_.")


def movie(name, directory):
    path = UE / name
    require(path.suffix.lower() == ".mp4" and path.is_file() and path.is_relative_to(UE)
            and path.resolve() == path and "reference" not in {p.lower() for p in path.parts},
            f"仅支持 UE 输出目录内现有的 RGB MP4：{name}")
    before = path.stat()
    result = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-threads", "1",
        "-select_streams", "v:0", "-show_entries",
        "stream=codec_name,avg_frame_rate,nb_frames,width,height,duration:frame=best_effort_timestamp_time",
        "-of", "json", str(path)
    ], capture_output=True, check=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    require(not result.stderr, f"解码存在错误：{name}")
    meta = json.loads(result.stdout)
    stream = meta["streams"][0]
    fps = Fraction(stream["avg_frame_rate"])
    n = len(meta["frames"])
    require(stream["codec_name"] == "h264" and fps > 0 and n > 1
            and n == int(stream["nb_frames"]), f"格式或帧数异常：{name}")
    require(abs(float(stream["duration"])*fps - n) < .01, f"时长异常：{name}")
    for i, frame in enumerate(meta["frames"]):
        stamp = float(frame["best_effort_timestamp_time"])
        require(abs(stamp*fps - i) < .01, f"F{i} 时间戳偏离固定帧率：{name}")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024*1024), b""):
            digest.update(block)
    after = path.stat()
    require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
            f"核对期间视频发生变化：{name}")
    return dict(url=url(path, directory), sha256=digest.hexdigest(), frames=n, fps=float(fps),
                width=stream["width"], height=stream["height"])


def reel(directory, cameras, cases, marks, start):
    def tracks(items):
        return [dict(label=label, **movie(name, directory)) for label, name in items]
    sources, replays = tracks(cameras), tracks(cases)
    all_tracks = sources + replays
    require(len({(t["frames"], t["fps"]) for t in all_tracks}) == 1, "原片与各路实机帧数或帧率不一致")
    require(len({t["sha256"] for t in all_tracks}) == len(all_tracks), "不同轨道重复使用了同一视频")
    n = sources[0]["frames"]
    require(0 <= start < n and all(0 <= f < n for f, _ in marks), "起始帧或关键帧超出视频范围")
    return dict(cameras=sources, cases=replays, marks=sorted(marks), start=start,
                frames=n, fps=sources[0]["fps"])


def s3_cues():
    approved = [(27, "touch", "初触候选"), (30, "grip", "约束握紧"), (40, "lift", "提起候选"),
                (96, "apex", "最高点"), (134, "land", "落桌候选"), (145, "release", "解除约束"),
                (151, "withdraw", "撤手")]
    events = UE.parent / "Grip/S3/motion_events.csv"
    require(events.resolve() == events, "事件表路径不能使用链接")
    with events.open(encoding="utf-8-sig", newline="") as f:
        actual = [(int(row["frame"]), row["event"]) for row in csv.DictReader(f)]
    require(actual == [(n, key) for n, key, _ in approved], "Grip 事件表已变化，请重新核对审片标记")
    return [(n, label) for n, _, label in approved]


def verify_run(tag, clip, variant=None):
    folder = UE / tag
    count = 897 if tag in PLAY_DIRS else 170
    summary = json.loads((folder / "verified.json").read_text(encoding="utf-8-sig"))
    require(clip["fps"] == 30 and clip["frames"] == count == summary["frames"]
            and tag == summary["tag"] and clip["sha256"] == summary["movie"], f"{tag} 视频与核查记录不符")
    pose = folder / "UE-pose.bin"
    require(pose.stat().st_size == count*(4+66*28)
            and hashlib.sha256(pose.read_bytes()).hexdigest() == summary["raw"]
            and len((folder/"bones.txt").read_text(encoding="utf-8-sig").splitlines()) == 66,
            f"{tag} 实机回读不完整")
    logs = ["runtime.csv", "frames.csv", "control.csv"]
    if tag == "S3-Play3":
        home = json.loads((folder / "home.json").read_text(encoding="utf-8-sig"))
        require(home["ue_cycles"] == len(summary["interactions"]) == 3 and
                home["measured_landing_xy_error_mm"] == [0, 0, 0], "交互版原位放回记录未通过")
        logs.append("dock.csv")
    for name in logs:
        with (folder/name).open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        if name != "frames.csv":
            rows = rows[1:]
        require([int(row[0]) for row in rows] == list(range(count)), f"{tag} {name} 帧序异常")
        if name == "control.csv" and variant is not None:
            require(summary["variant"] == variant and summary["input_frames_identical"]
                    and all(int(row[1]) == i and row[2] == "REPLAY" for i, row in enumerate(rows)),
                    f"{tag} 条件或原片时钟不符")


def build(args):
    play = args.play
    require(play is None or play in PLAY_DIRS, "交互目录不在允许列表")
    if args.trial or args.preview:
        require(not (args.trial and play), "旧素材试跑不加载 S3 实机")
        TEST.mkdir(exist_ok=True, parents=True)
        dest = Path(tempfile.mkdtemp(prefix="Web-", dir=TEST))
    else:
        require(play in (None, "S3-Play3"), "正式审片只接受 S3-Play3")
        play = "S3-Play3"
        dest = DELIVERY / "S3"
    folder = "S3Source/Input"
    if args.trial:
        folder = "S1/Input"
        marks = [(44, "搁板遮挡"), (48, "换握前"), (49, "原片跳位"), (56, "持握约束"),
                 (72, "检查握姿"), (77, "手部缺失")]
        start = 58
    else:
        marks = s3_cues()
        start = 96
    version = "S2" if args.trial else "S3"
    cases = [(label, f"{version}-{key}/UE.mp4") for key, label in (
        ("Normal", "标准杯"), ("Small", "小杯"), ("Offset", "改变摆位"), ("Both", "小杯换位"))]
    assets = dest / "ReviewAssets"
    for target in (dest, assets, dest/"Review.html", assets/"review.js", assets/"review.css"):
        require(target.resolve() == target, "审片输出目录不可使用链接")
    original = DELIVERY / "Review.html"
    require(original.is_file(), "缺少旧版审片页")
    current = reel(dest, [(k+" 机", f"{folder}/{k}.mp4") for k in "AB"], cases, marks, start)
    if not args.trial:
        require((current["frames"], current["fps"]) == (170, 30)
                and all((t["width"], t["height"]) == (1920, 1440)
                        for t in current["cameras"] + current["cases"]),
                "S3 输入规格已变化，请复核")
        for i, (_, name) in enumerate(cases):
            verify_run(Path(name).parts[0], current["cases"][i], i)
    interactive = None
    if args.trial or play:
        interactive = movie("R1-Normal/UE.mp4" if args.trial else f"{play}/UE.mp4", dest)
        if play:
            verify_run(play, interactive)
        require(interactive["sha256"] not in {t["sha256"] for t in current["cases"]},
                "独立交互实录与同帧回放重复")
    failure = reel(dest, [(k+" 机", f"S1/Input/{k}.mp4") for k in "BC"],
                   [("B + C 双机", "S2-BC/UE.mp4")],
                   [(44, "伸手偏低"), (48, "换握前"), (49, "原片跳位"),
                    (60, "持杯"), (78, "消失前"), (79, "杯子悬空")], 79)
    require((failure["frames"], failure["fps"]) == (174, 30), "旧失败片已变化，请复核")
    payload = json.dumps(dict(trial=args.trial, preview=args.preview, play=play, interactive=interactive,
                              reels=[current, failure]),
                         ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    page = (HERE / "review.html").read_text(encoding="utf-8")
    page = page.replace("@@OLD@@", url(original, dest)).replace("@@DATA@@", payload)
    assets.mkdir(exist_ok=True, parents=True)
    # Write the entry point last. Leave Play.cmd, other launchers and all videos alone.
    for name in ("review.js", "review.css"):
        (assets / name).write_bytes((HERE / name).read_bytes())
    with tempfile.NamedTemporaryFile(dir=assets, delete=False) as tmp:
        tmp.write(page.encode("utf-8"))
    Path(tmp.name).replace(dest / "Review.html")
    return dest / "Review.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--trial", action="store_true")
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--pack", action="store_true")
    parser.add_argument("--play", choices=PLAY_DIRS)
    try:
        print(build(parser.parse_args()))
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, IndexError) as exc:
        parser.error(str(exc))
