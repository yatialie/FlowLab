"""View every two seconds on a fixed, blank grid for visible-point checks. Never used for inference."""

from pathlib import Path
import numpy as np, sys, cv2

P = Path(__file__).resolve().parents[1] / "Runs"
samples = np.arange(90, 631, 60)
for v, file in [("A", P / "A/phone.mp4"), ("B", sys.argv[1])]:
    ids = samples if v == "A" else np.load(P / "mapping.npz")["aux_id"][samples]
    src = cv2.VideoCapture(str(file))
    imgs = []
    for i in range(max(ids) + 1):
        ok, im = src.read()
        assert ok
        if i not in ids:
            continue
        # Fixed central window, 640 × 400. Coordinates in this window are converted back in the scorer.
        arr = (
            cv2.resize(im, (960, 720), interpolation=cv2.INTER_AREA)[190:590, 160:800]
            if v == "A"
            else im[175:575, 320:960].copy()
        )
        over = arr.copy()
        for k in range(0, 640, 50):
            cv2.line(over, (k, 0), (k, 399), (255, 255, 255), 1)
            cv2.putText(over, str(k), (k + 1, 395), 0, 0.34, (10, 241, 255), 1, cv2.LINE_AA)
        for k in range(0, 400, 50):
            cv2.line(over, (0, k), (639, k), (255, 255, 255), 1)
            cv2.putText(over, str(k), (5, k - 1), 0, 0.35, (10, 241, 255), 1, cv2.LINE_AA)
        arr = cv2.addWeighted(arr, 0.72, over, 0.28, 0)
        cv2.putText(
            arr, v + "  F" + str(samples[len(imgs)]), (3, 21), 0, 0.55, (10, 245, 255), 2, cv2.LINE_AA
        )
        imgs.append(arr)
    src.release()
    for k in [0, 5]:
        cv2.imwrite(str(P / f"grid-{v}{k}.jpg"), np.vstack(imgs[k : k + 5]))
