"""Object01 只读入口。主线评分用 s1.py、s2.py。--materials 仅核对暂存的前置材料。"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import struct


PROJECT = Path(__file__).resolve().parents[2]
ROOT = PROJECT.parents[2]
RESULTS = ROOT / "Results/Object01"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def check_clip():
    """以 UI04 独立导出的时间表为准，区分播放序号与采集序号。"""
    take = (PROJECT.parent / "UI04/Runs/实测02-水瓶.txt").read_text(encoding="utf-8-sig").strip()
    require(re.fullmatch(r"[A-Za-z0-9_-]+", take), "UI04 任务指针无效")
    task = ROOT / "Results/UI01" / take
    export = task / "Run/Export"
    timeline = rows(export / "Timeline.csv")
    original = [r for r in timeline if r["original"] == "1"]
    require([int(r["sensor_frame"]) for r in original] == list(range(1182)), "采集帧断档或重复")
    require([int(r["output"]) for r in timeline] == list(range(1183)), "UI04 播放帧断档或重复")
    repeated = [i for i, r in enumerate(timeline) if r["original"] == "0"]
    require(len(repeated) == 1 and repeated[0] > 0, "多出的播放帧未标识")
    i = repeated[0]
    require(timeline[i]["sensor_frame"] == timeline[i-1]["sensor_frame"], "重复帧来源不符")
    valid = sum(r["validL"] == "1" for r in original)
    print(f"  UI04 水瓶左手有效 {valid}/1182，播放 {len(timeline)}，重复播放帧 {i}")

    clip = RESULTS / "Capture/R2-A"
    info = read_json(clip / "clip.json")
    require(info["source"] == take and info["side"] == "L" and info["units"] == "cm",
            "任务、手侧或单位不符")
    selected = [r for r in timeline if 840 <= int(r["sensor_frame"]) <= 1181]
    first, last = int(selected[0]["output"]), int(selected[-1]["output"])
    require((info["first"], info["last"], info["first_tick"], info["last_tick"], info["fps"])
            == (840, 1181, first, last, 30), "剪辑边界、时钟或帧率不符")
    require(len(selected) == info["frames"] == int(info["probe"]["nb_read_frames"]), "帧数记录不符")
    require(read_json(task / "Run/input.json")["hash"] == info["input_sha256"]["input.zip"],
            "UI04 原任务与展示段记录的输入签名不一致")
    for path in (task / "input.zip", task / "Run/constant.mp4", export / "Capture.npz"):
        require(digest(path) == info["input_sha256"][path.name], f"{path.name} 输入签名不符")
    for name in ("clock.csv", "hand.csv", "camera.csv", "Source.mp4"):
        require(digest(clip / name) == info["output_sha256"][name], f"{name} 输出签名不符")
    clock = rows(clip / "clock.csv")
    for k, (src, c, h, cam) in enumerate(zip(selected, clock, rows(clip / "hand.csv"),
                                            rows(clip / "camera.csv"), strict=True)):
        require(c["playback_frame"] == src["output"] and
                abs(float(c["sensor_time_s"]) - float(src["sensor_s"])) < 1e-6,
                f"剪辑帧 {k} 播放映射或采集时间不符")
        for r in (c, h, cam):
            require(int(r["frame"]) == k and abs(float(r["time_s"]) - k / 30) < 1e-6
                    and r["sensor_frame"] == src["sensor_frame"] and r["valid"] == src["validL"]
                    and r["depth_state"] == c["depth_state"], f"剪辑帧 {k} 时间轴或有效性不符")
    return f"签名和时钟一致，采集 F840–1181 → 播放 {first}–{last}，{len(clock)} 帧，仅展示"


def check_ue():
    project = read_json(PROJECT / "UE/CupLab.uproject")
    require(project["EngineAssociation"] == "5.9" and any(
        m["Name"] == "CupLab" and m["Type"] == "Runtime" for m in project["Modules"]),
        "工程版本或运行模块声明不符")
    return "CupLab 声明 UE 5.9 和 Runtime 模块，未启动引擎"


def check_ahp(data):
    """按 AutoHands8/Tools/stream.py 和 surface.py 独立读回 Contour8。"""
    require(len(data) == 32 + 32 * 66 + 31 * 463 * 4, "文件长度与 31 帧、66 骨不符")
    magic, version, n, bones, fps = struct.unpack_from("<4siiif", data)
    require((magic, version, n, bones) == (b"AHP1", 1, 31, 66), "AHP1 头部不符")
    require(math.isfinite(fps) and fps > 0, "帧率无效")
    fingers = [f"{f}0{k}" for f in ("Index", "Middle", "Ring", "Little", "Thumb") for k in (1, 2, 3)]
    arm = ["wrist", "forearm", *fingers] + ["arc_" + b for b in ["wrist", *fingers]]
    expected = [f"{b}_{side}".encode("ascii") for side in "RL" for b in arm]
    names = [s.rstrip(b"\0") for (s,) in struct.iter_unpack("32s", data[32:2144])]
    require(names == expected, "骨名或次序与 Contour8 不符")
    frames = list(struct.iter_unpack("<463f", data[2144:]))
    for k, row in enumerate(frames):
        require(all(map(math.isfinite, row)), f"F{k} 非有限数值")
        require(all(abs(math.hypot(*row[j:j+4]) - 1) < 1e-4 for j in range(4, 463, 7)),
                f"F{k} 四元数未归一")
        # stream.py 将无效手移出视区。用杯底到左右前臂根的相对距离筛查手侧。
        require(math.hypot(*row[8:11]) < math.hypot(*row[239:242]), f"F{k} 右手未更靠近杯底")
    require(frames[0][1:232] != frames[-1][1:232], "右手首末姿态数据完全相同")
    return fps


def check_grip(run):
    folder = RESULTS / "Grip"
    require(re.fullmatch(r"[\w-][\w.-]*", run), "请只填写 Grip 下的批次目录名")
    print(f"  Grip/{run}")
    normal, small = [(folder / run / name).read_bytes() for name in ("Normal.ahp", "Small.ahp")]
    require(check_ahp(normal) == check_ahp(small), "两套手势帧率不同")
    require(normal[2144:] != small[2144:], "两套手势的帧数据完全相同")
    return "Normal / Small 均为 31 帧、66 骨，骨序与数值已查，未测几何接触"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", action="store_true", help="只复核原 R1、R2 文件接口")
    parser.add_argument("--grip", help="复核暂存材料时指定 Grip 下的批次名，默认 R01")
    args = parser.parse_args()
    if not args.materials and not args.grip:
        print("未选择批次。用 s1.py 复核视频还原和独立 UE 回读，用 s2.py 复核握持条件。")
        print("完整命令见 QA/README.md。仅复查暂存材料用 --materials。")
        return 3
    print("仅检查暂存材料，不计入 S1 或 S2。")
    errors = missing = 0
    for title, check in (("A 展示段", check_clip), ("B 工程声明", check_ue),
                         ("C 右手 AHP1", lambda: check_grip(args.grip or "R01"))):
        try:
            print(f"[已核] {title} | {check()}")
        except FileNotFoundError as e:
            missing += 1
            print(f"[待测] {title} | 缺 {Path(e.filename).name}")
        except (ValueError, KeyError, TypeError, OverflowError, OSError, csv.Error, struct.error) as e:
            errors += 1
            print(f"[异常] {title} | {e}")
    print("[待测] 全片误触和反例、实机拿放与双视角、逐指贴合与穿插、实拍迁移和真实性")
    print("仅复核上述文件接口，不能据此判定任何一轮验收通过。")
    return 1 if errors else 3 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
