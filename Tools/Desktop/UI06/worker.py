"""Optional second camera. Primary estimates survive missing or inconsistent evidence."""

import csv
import subprocess
import traceback
import numpy as np
import cv2
from UI02.stream import digest, save, read
from UI04.sensor import FLAGS, frame_stream
from .auxiliary import inspect, detect
from .fusion_pair import combine
from .sync import UnsupportedPair


def encode_aux(aux, data, mapping, out):
    """A strictly sequential VFR decoder. Leave nonoverlap blank rather than freeze time."""
    ids = mapping["aux_id"][data["index"]]
    overlap = mapping["common"][data["index"]]
    fps = data["fps"]
    w, h = aux["width"], aux["height"]
    ratio = min(1.0, 1920 / max(w, h))
    width, height = (max(2, int(x * ratio / 2) * 2) for x in (w, h))
    blank = np.full((height, width, 3), 27, np.uint8)
    cv2.putText(
        blank,
        "Outside shared interval",
        (width // 10, height // 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        width / 1550.0,
        (187, 187, 187),
        2,
        cv2.LINE_AA,
    )
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-pixel_format",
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
        "16",
        "-threads",
        "3",
        "-preset",
        "veryfast",
        "-g",
        str(fps),
        "-movflags",
        "+faststart",
        str(out / "Secondary.mp4"),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=FLAGS) as p:
        count = 0
        for j, image in enumerate(frame_stream(aux["video"], aux["samples"])):
            if image.shape[:2] != (height, width):
                image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
            while count < len(ids) and ids[count] == j:
                p.stdin.write(memoryview(image if overlap[count] else blank))
                count += 1
        p.stdin.close()
        if p.wait() != 0 or count != len(ids):
            raise ValueError("副机预览解码帧数不符。")


def solve(data, obs, fitted, mono, task, work, out, options, event):
    folder = work / "auxiliary"
    folder.mkdir()
    src = task / ("secondary" + options["auxExt"])
    meta = read(task / "Run/input.json")
    meta.update(secondaryHash=digest(src))
    save(task / "Run/input.json", meta)
    base = dict(enabled=False, primary=mono["valid"].sum(0).tolist(), used=[0, 0])
    try:
        event(0.64, "副机 · 校验原片时间戳")
        aux = inspect(src, folder)
        b = detect(aux, folder, options["quality"], event)
        event(0.79, "双机 · 根据手势校时，检查掌部和相机几何关系")
        result, info, mapping = combine(data, obs, fitted, mono, aux, b, options)
    except (
        ValueError,
        RuntimeError,
        KeyError,
        IndexError,
        OSError,
        subprocess.SubprocessError,
        np.linalg.LinAlgError,
        AssertionError,
        FloatingPointError,
    ) as exc:
        traceback.print_exc()
        why = (
            str(exc)
            if isinstance(exc, UnsupportedPair)
            else "无法验证副机数据或识别质量，请检查副机视频和任务日志。"
        )
        event(0.80, "副机未通过检查，使用主机 LiDAR")
        return mono, dict(base, reason=why), None, None
    # Keep the accepted dual-camera solution if optional tip verification cannot complete.
    try:
        from UI07 import refine
        result=refine(data,obs,aux,b,result,info,mapping,options,event)
    except (ValueError,RuntimeError,OSError,cv2.error,np.linalg.LinAlgError):
        traceback.print_exc()
        info["tipWarning"]="指尖核对失败，保留原双机结果。"
    return result, info, mapping, aux


def report(data, out, primary, info, mapping, aux):
    valid = primary["valid"]
    idx = data["index"]
    info["separation"] = data.get("separation", [])
    accepted = np.zeros((len(valid), 2), bool) if mapping is None else mapping["accepted"]
    if aux is not None:
        try:
            encode_aux(aux, data, mapping, out)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            traceback.print_exc()
            (out / "Secondary.mp4").unlink(missing_ok=True)
            info["previewError"] = "副机同步预览编码失败，逐帧对应见 PairFrames.csv。"
    save(out / "Pair.json", info)
    np.savez_compressed(
        out / "Primary.npz",
        time=data["time"],
        valid=valid,
        camera_m=np.where(valid[..., None, None], primary["camera"] / 100, np.nan),
        world_m=np.where(valid[..., None, None], primary["world"] / 100, np.nan),
        accepted=accepted,
        **(
            {k: mapping[k] for k in ("aux_id", "common", "drift_px", "rot", "center", "dt")}
            if mapping
            else {}
        ),
    )
    with (out / "PairFrames.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "tick",
                "time_s",
                "primary_frame",
                "sensor_s",
                "aux_frame",
                "aux_s",
                "grid_delta_ms",
                "left",
                "right",
            ]
        )
        for i, k in enumerate(idx):

            def tag(h):
                if not data["usable"][i] or not (valid[k, h] or accepted[k, h]):
                    return "missing"
                if not data["direct"][i]:
                    return "held"
                if mapping and mapping["inferred"][k, h]:
                    return "B-inferred-wrist"
                if mapping and mapping["resumed"][k, h]:
                    return "A-verified-by-B"
                return "A+B" if accepted[k, h] else "A"

            match = ["", "", ""]
            if mapping and mapping["common"][k]:
                j = mapping["aux_id"][k]
                match = [j, round(aux["time"][j], 7), round(1000 * mapping["dt"][k], 4)]
            writer.writerow(
                [
                    i,
                    round(i / data["fps"], 7),
                    int(data["ids"][k]),
                    round(data["time"][k], 7),
                    *match,
                    tag(0),
                    tag(1),
                ]
            )
    meta = read(out / "summary.json")
    meta["pair"] = dict(info)
    if mapping:
        for tag in ("accepted", "resumed", "inferred"):
            meta["pair"][tag + "Frames"] = {
                k: "".join(map(str, mapping[tag][idx, h].astype(int))) for h, k in enumerate("LR")
            }
    save(out / "summary.json", meta)
    file = out / "说明.md"
    txt = file.read_text(encoding="utf-8").replace("iPhone 单机 LiDAR", "iPhone LiDAR 与普通副机")
    if info["enabled"]:
        s = info["sync"]
        detail = (
            f"副机秒数 = {s['rate']:.7f} × 主机秒数 + ({s['offset']:.5f})。共同区间 {s['pairs']} 个采集帧。"
            f"左手 {info['used'][0]} 帧、右手 {info['used'][1]} 帧用到副机。左、右手中有 {info['inferred'][0]}、{info['inferred'][1]} 帧以副机手型配合推算的手腕。"
            "逐帧对应见 PairFrames.csv。A+B 表示修正手型，A-verified-by-B 表示副机确认重新接入主机，B-inferred-wrist 表示副机观测手型和推算手腕。"
            "双机不保证所有指尖可见。自动校时和掌部配准均为估计值。"
        )
        txt = txt.replace(
            "终止相应手的跟踪，无输出不补姿势",
            "停止主机单独跟踪。双机复核通过后可接续，未通过时保留缺失",
        )
    else:
        detail = "本次回退到主机。" + info["reason"]
    file.write_text(
        txt
        + "\n## 双机检查\n\n"
        + detail
        + "\n\nPrimary.npz 保存近景筛选后的单机对照，诊断见 Pair.json。\n",
        encoding="utf-8",
    )
