"""Two real views above two actual Contour8 UE renders, sharing an uncut primary timeline."""

from pathlib import Path
import numpy as np
import json, csv, sys, subprocess as sp, os
from PIL import Image, ImageFont, ImageDraw
import cv2

P = Path(__file__).resolve().parents[1] / "Runs"
out = Path(sys.argv[1]).resolve()
dest = Path(sys.argv[2]).resolve()
dest.mkdir(parents=True, exist_ok=True)
target = dest / "FlowLab-Dual-LiDAR.mp4"
inputs = [
    out.parent / "constant.mp4",
    out / "Secondary.mp4",
    P / "Primary/Export/Performance-UE.mp4",
    out / "Performance-UE.mp4",
]
meta = json.loads((out / "summary.json").read_text())
n, rate = meta["frames"], meta["fps"]
with (out / "PairFrames.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == n
valid = np.load(P / "Primary/Export/Hands.npz")["valid"]
assert len(valid) == n
for src in inputs:
    assert src.is_file(), src
    v = cv2.VideoCapture(str(src))
    assert int(v.get(7)) == n and abs(v.get(5) - rate) < 0.01
    v.release()
fontroot = Path(os.getenv("WINDIR")) / "Fonts"
font = ImageFont.truetype(str(fontroot / "msyhbd.ttc"), 39)
thin = ImageFont.truetype(str(fontroot / "msyh.ttc"), 32)
fixed = ImageFont.truetype(str(fontroot / "consolab.ttf"), 39)
colors = ["#82d9f4", "#f5d192", "#a7c5f2", "#7ff2c0"]
background = "#111a25"
static = Image.new("RGB", (3840, 192), background)
g = ImageDraw.Draw(static)
for i, title in enumerate(
    (
        "主机  ·  iPhone RGB + LiDAR",
        "副机  ·  普通视频",
        "UE 单机  ·  已筛选近景双手",
        "UE 双机  ·  深度与手型融合",
    )
):
    x, y = (i % 2) * 1920, (i // 2) * 96
    g.rounded_rectangle((x + 30, y + 18, x + 100, y + 77), 9, fill=colors[i])
    g.text((x + 65, y + 46), ("A", "B", "A", "AB")[i], font=fixed, anchor="mm", fill=background)
    g.text((x + 132, y + 45), title, font=font, anchor="lm", fill="#f1f6fa")
    g.line((x + 1919, y, x + 1919, y + 95), fill="#34475a", width=2)


def head(i):
    im = static.copy()
    g = ImageDraw.Draw(im)
    b = rows[i]["aux_frame"]
    g.text(
        (1880, 48), f"{i / rate:06.2f} s     F {i:03} / {n - 1}", font=fixed, fill=colors[0], anchor="rm"
    )
    if b:
        g.text((3800, 48), f"B    F {int(b):03}", font=fixed, fill=colors[1], anchor="rm")
    else:
        g.text((3800, 48), "未重叠", font=thin, fill="#b2bfcf", anchor="rm")
    badges = {
        "missing": ("无输出", "#9ca9b6"),
        "A": ("主机", "#a7c5f2"),
        "A+B": ("双机修正", "#7ff2c0"),
        "A-verified-by-B": ("双机确认", "#7ff2c0"),
        "B-inferred-wrist": ("副机 · 腕推算", "#ffd285"),
        "held": ("保留前帧", "#ffd285"),
    }
    for j, k in enumerate(("left", "right")):
        for off, tag in [(0, "A" if valid[i, j] else "missing"), (1920, rows[i][k])]:
            label, color = badges[tag]
            px = off + 1100 + j * 386
            g.rounded_rectangle((px, 111, px + 363, 174), 11, fill="#203142")
            g.text(
                (px + 15, 142), ("左手", "右手")[j] + "   " + label, font=thin, fill=color, anchor="lm"
            )
    return im.tobytes()


cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
for f in inputs:
    cmd += ["-threads", "2", "-i", str(f)]
graph = "".join(
    f"[{i}:v]setpts=PTS-STARTPTS,scale=1920:984:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=1920:984:(ow-iw)/2:(oh-ih)/2:color=0x0b1118,setsar=1,format=yuv420p[p{i}];"
    for i in range(4)
)
graph += "[4:v]format=yuv420p,split=2[up][down];[up]crop=3840:96:0:0[t];[down]crop=3840:96:0:96[u];"
graph += "[p0][p1]hstack=shortest=1[a];[p2][p3]hstack=shortest=1[b];[t][a][u][b]vstack=inputs=4:shortest=1[out]"
cmd += [
    "-f",
    "rawvideo",
    "-pix_fmt",
    "rgb24",
    "-s",
    "3840x192",
    "-framerate",
    str(rate),
    "-i",
    "pipe:0",
    "-filter_complex_threads",
    "4",
    "-filter_complex",
    graph,
    "-map",
    "[out]",
    "-an",
    "-frames:v",
    str(n),
]
if "--cpu" in sys.argv:
    cmd += ["-c:v", "libx264", "-threads", "5", "-crf", "16", "-preset", "veryfast"]
else:
    cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-b:v", "0", "-cq", "17"]
cmd += ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)]
with sp.Popen(cmd, stdin=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as p:
    for i in range(n):
        if i % 150 == 0:
            print("film", i, n, flush=True)
        p.stdin.write(head(i))
    p.stdin.close()
    assert p.wait() == 0
v = cv2.VideoCapture(str(target), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 3])
assert abs(v.get(5) - rate) < 0.01
means = []
while True:
    ok, img = v.read()
    if not ok:
        break
    assert img.shape[:2] == (2160, 3840)
    means.append(
        [float(img[y : y + 984 : 15, x : x + 1920 : 15].mean()) for y in [96, 1176] for x in [0, 1920]]
    )
v.release()
assert len(means) == n and np.min(means) > 3
print("PASS decode", len(means), np.min(means, 0), target)
