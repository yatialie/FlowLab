"""Optional independent CPU annotations, never imported by UI06 or used during fitting."""

from pathlib import Path
import sys
import numpy as np
import cv2

P = Path(__file__).resolve().parents[1] / "Runs"
sys.path.insert(0, str(P / "ref/pkgs"))
from mediapipe.tasks.python import vision, BaseOptions
from mediapipe import Image, ImageFormat


def infer(src, target):
    v = cv2.VideoCapture(str(src))
    fps = v.get(5)
    # IMAGE mode: every chosen frame independently re-detected, no tracking from our solver.
    opts = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(P / "ref/hand.task")),
        num_hands=4,
        min_hand_detection_confidence=0.42,
        min_hand_presence_confidence=0.48,
    )
    rows = []
    n = 0
    with vision.HandLandmarker.create_from_options(opts) as land:
        while True:
            ok, img = v.read()
            if not ok:
                break
            h, w = img.shape[:2]
            shrink = min(1, 1152 / w)
            if shrink < 1:
                img = cv2.resize(img, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA)
            hands = land.detect(
                Image(image_format=ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            )
            for l, c in zip(hands.hand_landmarks, hands.handedness):
                rows.append(
                    [
                        n,
                        float(c[0].category_name == "Right"),
                        c[0].score,
                        *[v for p in l for v in (p.x * w, p.y * h)],
                    ]
                )
            n += 1
            if n % 180 == 0:
                print(target.stem, n, len(rows), flush=True)
    v.release()
    np.savez_compressed(target, raw=np.array(rows), frames=n, size=[w, h], fps=fps)
    print(target.stem, n, len(rows), flush=True)


if __name__ == "__main__":
    cv2.setNumThreads(2)
    infer(Path(sys.argv[1]), P / "ref/B.npz")
    infer(P / "A/phone.mp4", P / "ref/A.npz")
