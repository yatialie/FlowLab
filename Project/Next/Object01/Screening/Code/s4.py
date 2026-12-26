"""S4 review with an independent destination. --preview checks the standard runs and S4-Play.

--pack requires the four normal-clock replays and the separate S4-Play recording.
The only inputs from the earlier release are its approved RGB, replay and page link.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from package import DELIVERY, TEST, UE, movie, reel, require, s3_cues, url, verify_run

GRIP = UE.parent / "Grip"
VERSIONS = {"Normal": "标准杯", "Small": "小杯", "Offset": "改变摆位", "Both": "缩小移位"}
S3 = DELIVERY / "S3"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def rows(file, count=170):
    with file.open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    require([int(r["frame"]) for r in records] == list(range(count)), f"帧序不完整：{file.name}")
    return records


def boundaries():
    """Verify the two clocks separately. No source pose or reference events enter the page."""
    base = GRIP / "S4"
    meta = read_json(base / "manifest.json")
    prior = read_json(GRIP / "S3/manifest.json")
    require(meta["status"] == "generated" and meta["version"] == "S4"
            and meta["frames"] == 170 and meta["fps"] == 30, "S4 识别结果未就绪")
    require(all(meta["source"][k] == prior["source"][k] for k in ("pairHash", "viewHashes"))
            and meta["source"]["measured"]["rawHash"] == prior["source"]["measured"]["rawHash"],
            "S3、S4 识别输入不一致")
    require(meta["motionHash"] == digest(base / "Motion.csv")
            and meta["eventHash"] == digest(base / "motion_events.csv"), "动作或事件表已变化")
    motion = rows(base / "Motion.csv")
    owner = rows(base / "ownership.csv")
    with (base / "motion_events.csv").open(encoding="utf-8-sig", newline="") as f:
        marks = {r["event"]: int(r["frame"]) for r in csv.DictReader(f)}
    events = {name: int(row["frame"]) for row in owner for name in row["events"].split("|") if name}
    require(marks == meta["marks"] and all(events[k] == v for k, v in meta["ownership"].items())
            and events["return"] == events["detach"] == marks["land"]
            and events["departure"] == marks["lift"] and events["raised"] == meta["originalCandidates"]["lift"]
            and all(events[k] == marks[k] for k in ("grip", "release", "withdraw")),
            "持握、接管或放松标记不一致")
    attach = [events["attach"], events["detach"]]
    locked = [events["grip"], events["release"]]
    for i, (o, m) in enumerate(zip(owner, motion)):
        require(abs(float(o["time_s"])*30-i) < .001 and int(m["valid"]) == 1
                and int(o["attached"]) == (int(m["phase"]) == 2) == (attach[0] <= i < attach[1])
                and int(o["finger_locked"]) == (locked[0] <= i < locked[1]), f"F{i} 接管或手型状态不一致")
    peak = max(VERSIONS, key=lambda k: meta["variants"][k]["maxStepMm"])
    step = meta["variants"][peak]
    require(peak == "Both" and step["maxStepFrame"] == 153, "请复核撤手风险的帧号和档位")
    cues = [(marks["touch"], "初触候选"), (locked[0], "锁指"), (attach[0], "接管"),
            (events["departure"], "离桌"), (events["raised"], "抬高"), (marks["apex"], "最高点"),
            (attach[1], "落桌解绑"), (locked[1], "开始松指"), (events["withdraw"], "撤手"),
            (step["maxStepFrame"], "撤手加快")]
    require(marks["apex"] == 96 and len({n for n, _ in cues}) == len(cues), "请复核 S4 时间轴")
    return {"S4": dict(marks=cues, attach=attach, locked=locked, peakMm=round(step["maxStepMm"], 2)),
            "S3": dict(marks=s3_cues(), attach=[30, 145], locked=[30, 145])}


def check_replay(name, clip, clock, index):
    verify_run(name, clip, index)
    start, end = clock["attach"]
    for i, row in enumerate(rows(UE / name / "runtime.csv")):
        require(int(row["attached"]) == (start <= i < end), f"{name} F{i} 与接管时序不一致")


def check_interactive(clip):
    base = UE / "S4-Play"
    summary = read_json(base / "verified.json")
    home = read_json(base / "home.json")
    require(summary["tag"] == base.name and clip["frames"] == summary["frames"] == 897 and clip["fps"] == 30
            and (base / "UE-pose.bin").stat().st_size == 897*(4+66*28)
            and digest(base / "UE-pose.bin") == summary["raw"] and clip["sha256"] == summary["movie"],
            "S4 按键实录与实机记录不符")
    control = rows(base / "control.csv", 897)
    runtime = rows(base / "runtime.csv", 897)
    rows(base / "dock.csv", 897)
    with (base/"frames.csv").open(encoding="utf-8-sig", newline="") as f:
        require([int(r[0]) for r in csv.reader(f)] == list(range(897)), "按键实录缺帧")
    changes = [i for i in range(1, 897) if runtime[i]["attached"] != runtime[i-1]["attached"]]
    require(changes == summary["change_ids"] and len(changes) == 6
            and [int(control[i]["source_frame"]) for i in changes] == [36, 134]*3
            and changes[1::2] == home["landed_at"] and home["ue_cycles"] == 3,
            "请核对 S4 交互实录中的程序接管边界")


def build(preview):
    signatures = {p: digest(p) for p in S3.rglob("*") if p.is_file()}
    require(S3/"Review.html" in signatures, "未找到 S3 正式审片页")
    timelines = boundaries()
    if preview:
        TEST.mkdir(parents=True, exist_ok=True)
        dest = Path(tempfile.mkdtemp(prefix="S4-", dir=TEST))
    else:
        dest = DELIVERY / "S4"
    assets = dest / "ReviewAssets"
    for path in (dest, assets, dest/"Review.html", assets/"s4.css", assets/"s4.js"):
        require(path.resolve() == path and (not path.is_file() or path.stat().st_nlink == 1),
                "S4 审片页和资源路径不能使用链接")
    # Never probe or enumerate recording directories. Only --pack opens the remaining approved runs.
    names = [(f"S4-{key}", f"S4 · {label}", i) for i, (key, label) in enumerate(VERSIONS.items())
             if not preview or key == "Normal"]
    names.append(("S3-Normal", "S3 · 前版标准杯", 0))
    group = reel(dest, [(k+" 机", f"S3Source/Input/{k}.mp4") for k in "AB"],
                 [(label, name+"/UE.mp4") for name, label, _ in names], timelines["S4"]["marks"], 96)
    require((group["frames"], group["fps"]) == (170, 30)
            and all((t["width"], t["height"]) == (1920, 1440) for t in group["cameras"]+group["cases"]),
            "同帧组规格不符")
    for (name, _, index), clip in zip(names, group["cases"]):
        clip["edition"] = name[:2]
        check_replay(name, clip, timelines[clip["edition"]], index)
    demo = movie("S4-Play/UE.mp4", dest)
    check_interactive(demo)
    require(all(demo["sha256"] != clip["sha256"] for clip in group["cases"]), "交互视频与回放重复")
    del group["marks"]
    payload = json.dumps(dict(preview=preview, group=group, timelines=timelines, interactive=demo),
                         ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    page = (HERE / "s4.html").read_text(encoding="utf-8")
    page = page.replace("@@OLD@@", url(S3/"Review.html", dest)).replace("@@DATA@@", payload)
    assets.mkdir(parents=True, exist_ok=True)
    for p, content in [(assets/"s4.css", (HERE/"review.css").read_bytes()+b"\n"+(HERE/"s4.css").read_bytes()),
                       (assets/"s4.js", (HERE/"s4.js").read_bytes()), (dest/"Review.html", page.encode("utf-8"))]:
        with tempfile.NamedTemporaryFile(dir=assets, delete=False) as tmp:
            tmp.write(content)
        Path(tmp.name).replace(p)
    require(signatures == {p:digest(p) for p in S3.rglob("*") if p.is_file()}, "S3 正式包发生变化")
    return dest / "Review.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--pack", action="store_true")
    args = parser.parse_args()
    try:
        print(build(args.preview))
    except (OSError, ValueError, KeyError, IndexError) as exc:
        parser.error(str(exc))
