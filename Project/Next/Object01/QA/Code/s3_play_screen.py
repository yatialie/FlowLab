"""Whole-run checks, with zero-based frame numbers. No trim, alignment search or rendering."""
from itertools import product
import subprocess

from qa_common import cols, matrices, norm, np, require, spans, stats


def brush_margin(runtime, frames, stage):
    # CupScene.cpp defines a head box and eight bristle boxes in bottom-centred UE cm.
    scene = (stage/"CupScene.cpp").read_text("utf8")
    require("b=Z*16.8+side*3.24+X*1.9" in scene and "Box(b+Z*1.1,V(.67,1.18,2.65))" in scene
            and "Box(b+V(-.74,0,.14+.275*i),V(.94,.95,.235))" in scene, "牙刷几何已变，需重查投影")
    corners = np.array(list(product((-.5, .5), repeat=3)))
    points = [corners*[.67, 1.18, 2.65]+[0, 0, 1.1]]
    points += [corners*[.94, .95, .235]+[-.74, 0, .14+.275*i] for i in range(8)]
    local = np.concatenate(points) + [1.9, -3.24, 16.8]
    eyes = cols(runtime, "eye_")
    lens = (stage/"CupMode.cpp").read_text("utf8").split("void ACupMode::Camera()", 1)[1].split(
        "void ACupMode::Show()", 1)[0]
    targets = [[-9., 10., 11.]]*3
    require("center(-9,10,11)" in lens, "初始视角已变")
    if "center=FVector" in lens:
        require("center=FVector(-6,4,13)" in lens and "center=FVector(-7,6,13)" in lens, "观察视角已变")
        targets = [targets[0], [-6., 4., 13.], [-7., 6., 13.]]
    forward = np.array(targets)[runtime["view"].astype(int)]-eyes
    forward /= norm(forward)[:, None]
    side = np.cross([0, 0, 1], forward)
    side /= norm(side)[:, None]
    basis = np.stack([forward, side, np.cross(forward, side)], axis=-1)
    points = local @ matrices(cols(runtime, "cq", "xyzw")).swapaxes(-1, -2)
    camera = (points+(cols(runtime, "c")-eyes)[:, None]) @ basis
    require(camera[:, :, 0].min() > 0, "牙刷在相机后")
    f = .5*frames[:, 2]/np.tan(np.deg2rad(frames[:, 7])*.5)
    return .5*frames[:, 3] - f*np.max(camera[:, :, 2]/camera[:, :, 0], axis=1)


def check_screen(folder, runtime, frames, stage):
    """Check the encoded movie against every corresponding viewport screenshot at 160 x 90."""
    import cv2
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    top = brush_margin(runtime, frames, stage)
    n = len(runtime)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-threads", "1", "-hwaccel", "none",
           "-i", str(folder/"UE.mp4"), "-an", "-vf", "scale=160:90:flags=area,format=gray",
           "-fps_mode", "passthrough", "-threads", "1", "-f", "rawvideo", "pipe:1"]
    movie = np.frombuffer(subprocess.check_output(cmd), dtype=np.uint8).reshape(-1, 90, 160)
    require(len(movie) == n, "成片解码缺帧")
    diffs = np.zeros(n)
    for i in range(n):
        image = cv2.imdecode(np.fromfile(folder/f"{i:06}.jpg", dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        require(image is not None and image.shape == tuple(frames[i, 2:4][::-1]), f"F{i} 视口图像尺寸异常")
        thumb = cv2.resize(image, (160, 90), interpolation=cv2.INTER_AREA)
        diffs[i] = cv2.absdiff(thumb, movie[i]).mean()
    # A border diagnostic for open scenery. Dark areas within the image are not black bars.
    border = np.concatenate([movie[:, 0], movie[:, -1], movie[:, 1:-1, 0], movie[:, 1:-1, -1]], axis=1)
    dark = (border <= 4).mean(axis=1)
    views = {}
    for view in np.unique(runtime["view"]):
        mask = runtime["view"] == view
        views[int(view)] = dict(minTopPx=float(top[mask].min()), maxDarkBorder=float(dark[mask].max()),
                                topClipped=spans(mask & (top < 0)), darkOver5Percent=spans(mask & (dark > .05)))
    return dict(frames=n, views=views, meanAbsoluteLumaError=stats(diffs),
                highDifference=spans(diffs > 3)), [
        dict(brushMarginPx=top[i], darkBorderFraction=dark[i], thumbnailLumaDelta=diffs[i]) for i in range(n)]
