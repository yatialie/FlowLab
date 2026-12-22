"""Compose the same original frames and actual UE viewport videos, without editing any pose."""

import numpy as np
import subprocess as sp
from pathlib import Path
import sys, os, cv2, json
from PIL import Image, ImageDraw, ImageFont

old, new, target = map(Path, sys.argv[1:4])
target.mkdir(parents=True, exist_ok=True)
meta = json.loads((new / "summary.json").read_text())
n = meta["frames"]
rate = meta["fps"]
assert (n, rate) == (675, 30)
assert (old / "Performance.ahp").read_bytes() != (new / "Performance.ahp").read_bytes()
films = [
    old / "Performance-UE.mp4",
    new / "Performance-UE.mp4",
    new.parent / "constant.mp4",
    new / "Secondary.mp4",
]
for v in films:
    cap = cv2.VideoCapture(str(v))
    assert int(cap.get(7)) == n and abs(cap.get(5) - rate) < 0.001
    cap.release()
fontdir = Path(os.environ["WINDIR"]) / "Fonts"


def font(name, size):
    return ImageFont.truetype(str(fontdir / name), size)


bold = font("msyhbd.ttc", 40)
small = font("msyh.ttc", 31)
medium = font("msyhbd.ttc", 34)
number = font("consolab.ttf", 40)
ink = "#f4f7fb"
mute = "#afbfcc"
blue = "#8ed1f4"
mint = "#7de7bf"
gold = "#efbc82"


def tag(g, x, y, title, color):
    g.rounded_rectangle((x, y - 23, x + 7, y + 24), 3, fill=color)
    g.text((x + 26, y - 3), title, font=bold, fill=color, anchor="lm")


marks = meta["pair"]["tipFrames"]


def status(frame):
    today = marks.get(str(frame), [])
    text = []
    for a, b, contact in today:
        names = "拇食中环小"
        f = lambda k: names[int(k[1])] + "指"
        hand = "双手" if a[0] != b[0] else ("左手" if a[0] == "L" else "右手")
        text.append(
            (
                hand
                + " "
                + (f(a) if a[1] == b[1] else f(a) + "·" + f(b))
                + (" 接触" if contact else " 接近"),
                mint if contact else gold,
            )
        )
    return text


def header(frame, close):
    if close:
        h = 116
        w = 2560
        y = 58
    else:
        h = 192
        w = 3840
        y = 144
    im = Image.new("RGB", (w, h), "#101c28")
    g = ImageDraw.Draw(im)
    if not close:
        tag(g, 48, 48, "A    主机  /  iPhone LiDAR", blue)
        tag(g, 1968, 48, "B    副机  /  普通视频", blue)
        g.text(
            (1875, 48),
            f"{frame / rate:05.2f} s     F {frame:03} / {n - 1}",
            font=number,
            anchor="rm",
            fill=mute,
        )
        g.text(
            (3790, 48),
            "已对齐" if frame >= n - meta["pair"]["sync"]["pairs"] else "未进入重叠区间",
            font=small,
            anchor="rm",
            fill=mute,
        )
    tag(g, 48, y, "优化前  /  UE 双机", gold)
    tag(g, w // 2 + 48, y, "优化后  /  UE 双机", mint)
    g.text(
        (w // 2 - 44, y),
        f"0.25x    F {frame:03}" if close else "2026.12.22.2    同一手模",
        font=number if close else small,
        anchor="rm",
        fill=mute,
    )
    visible = status(frame)
    right = w - 36
    if not visible:
        visible = [("逐指校正", mute)]
    for caption, color in reversed(visible[:2]):
        size = g.textlength(caption, font=small)
        g.rounded_rectangle([right - size - 36, y - 30, right, y + 30], 10, fill="#233343")
        g.text((right - 18, y - 1), caption, fill=color, font=small, anchor="rm")
        right -= size + 50
    g.line((w // 2, 0, w // 2, h), fill="#385168", width=2)
    return im.tobytes()


def compose(close=False):
    name = "Contact-Slow.mp4" if close else "UE-Before-After.mp4"
    dest = target / name
    lo, hi = (607, 658) if close else (0, n)
    wh = "2560x116" if close else "3840x192"
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    streams = films[:2] if close else films
    for file in streams:
        cmd += ["-threads", "2", "-i", str(file)]
    if close:
        filt = "".join(
            f"[{i}:v]trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS,crop=1160:840:898:494,scale=1280:928:flags=lanczos,setsar=1,format=yuv420p[p{i}];"
            for i in range(2)
        )
        filt += "[2:v]format=yuv420p[bar];[p0][p1]hstack=shortest=1[b];[bar][b]vstack=shortest=1,setpts=4*PTS,fps=30,tpad=stop_mode=clone:stop_duration=0.2[v]"
    else:
        filt = "".join(
            f"[{i}:v]setpts=PTS-STARTPTS,scale=1920:984:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=1920:984:(ow-iw)/2:(oh-ih)/2:color=0x0b141c,setsar=1,format=yuv420p[p{i}];"
            for i in range(4)
        )
        filt += "[4:v]format=yuv420p,split=2[bar1][bar2];[bar1]crop=3840:96:0:0[t];[bar2]crop=3840:96:0:96[u];"
        filt += "[p2][p3]hstack=shortest=1[a];[p0][p1]hstack=shortest=1[b];[t][a][u][b]vstack=inputs=4:shortest=1[v]"
    count = (hi - lo) * (4 if close else 1)
    cmd += [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        wh,
        "-framerate",
        str(rate),
        "-i",
        "pipe:0",
        "-filter_complex_threads",
        "4",
        "-filter_complex",
        filt,
        "-map",
        "[v]",
        "-frames:v",
        str(count),
        "-an",
        "-pix_fmt",
        "yuv420p",
        "-g",
        "30",
    ]
    cmd += (
        ["-c:v", "libx264", "-threads", "5", "-crf", "15", "-preset", "veryfast"]
        if "--cpu" in sys.argv
        else ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-b:v", "0", "-cq", "16"]
    )
    cmd += ["-movflags", "+faststart", str(dest)]
    with sp.Popen(cmd, stdin=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as proc:
        for i in range(lo, hi):
            proc.stdin.write(header(i, close))
        proc.stdin.close()
        assert proc.wait() == 0
    cap = cv2.VideoCapture(str(dest), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    assert abs(cap.get(5) - 30) < 0.001
    means = []
    for i in range(count):
        ok, frame = cap.read()
        assert ok
        h, w = frame.shape[:2]
        assert (w, h) == ((2560, 1044) if close else (3840, 2160))
        means.append([frame[h // 2 :: 16, a : a + w // 2 : 16].mean() for a in [0, w // 2]])
    assert not cap.read()[0] and min(np.min(means, 0)) > 5
    cap.release()
    print("PASS", name, count, np.min(means, 0), flush=True)
    if close:
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-y",
                "-v",
                "error",
                "-i",
                str(dest),
                "-vf",
                f"select=eq(n\\,{(642 - lo) * 4 + 1}),scale=1600:-2",
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(target / "Contact.jpg"),
            ],
            check=True,
        )


if __name__ == "__main__":
    compose(True)
    compose()
