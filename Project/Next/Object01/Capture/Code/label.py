"""Independent 2-D observations from a single initialized patch, with no hand inputs.

Input uv coordinates are normalized to the source dimensions. Frame ids refer to
sensor samples, never CFR playback ticks. No appearance updates from weak matches.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from extract import checksum


class Label:
    def __init__(self, gray, spec):
        self.sift = cv2.SIFT_create(contrastThreshold=.018)
        self.bf = cv2.BFMatcher()
        wh = np.asarray(gray.shape[::-1])
        points = np.asarray(spec['landmarks'], float) * wh
        self.landmarks = np.column_stack((points, np.ones(len(points))))
        mask = np.zeros_like(gray)
        polygon = (np.asarray(spec['polygon'])*wh).astype(np.int32)
        cv2.fillPoly(mask, [polygon], 255)
        keys, self.desc = self.sift.detectAndCompute(gray, mask)
        if len(keys) < 8:
            raise ValueError('Not enough reference texture on the selected object')
        self.pts = np.array([k.pt for k in keys], dtype=np.float32)
        self.extent = np.linalg.norm(np.ptp(polygon, axis=0))

    def locate(self, gray):
        keys, desc = self.sift.detectAndCompute(gray, None)
        if len(keys) < 2:
            return [], 0, 0
        pairs = self.bf.knnMatch(self.desc, desc, k=2)
        # Unique correspondences. Prevent repeated glyphs voting multiple times.
        best = {}
        for u,v in pairs:
            if u.distance < .76*v.distance and (u.trainIdx not in best or u.distance < best[u.trainIdx].distance):
                best[u.trainIdx] = u
        if len(best) < 4:
            return [], len(best), 0
        a = self.pts[[m.queryIdx for m in best.values()]]
        b = np.array([keys[k].pt for k in best], np.float32)
        A, ok = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=.006*gray.shape[1])
        if A is None:
            return [], len(best), 0
        ok = ok.ravel().astype(bool)
        n = int(ok.sum())
        if n < 4 or n < len(best)*.6 or not .5 < np.linalg.norm(A[:,0]) < 2:
            return [], len(best), n
        if np.linalg.norm(np.ptp(a[ok], axis=0)) < .18*self.extent:
            return [], len(best), n
        err = np.linalg.norm(a[ok]@A[:,:2].T + A[:,2] - b[ok], axis=1)
        if np.median(err) > .003*gray.shape[1]:
            return [], len(best), n
        result = (self.landmarks@A.T)/gray.shape[::-1]
        if not np.all((result >= 0) & (result <= 1)):
            return [], len(best), n
        return result.ravel().tolist(), len(best), n


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('task', type=Path)
    p.add_argument('init', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    run = a.task/'Run'
    src = run/'Export'/'Capture.npz'
    movie = run/'constant.mp4'
    spec = json.loads(a.init.read_text('utf-8-sig'))
    sig = {f.name:checksum(f) for f in (a.task/'input.zip', src, movie, a.init)}
    if sig['input.zip'] != json.loads((run/'input.json').read_text('utf-8-sig'))['hash']:
        raise ValueError('UI04 origin signature mismatch')
    d = np.load(src, allow_pickle=False)
    ids = d['frameId']
    ticks = d['playback_index']
    cv2.setNumThreads(2)
    cv2.setRNGSeed(0)
    cap = cv2.VideoCapture(str(movie))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    size = (640, round(height*640/width))
    a.out.mkdir(parents=True, exist_ok=False)
    matches = {}
    model = None
    for tick, i in enumerate(ticks):
        if not cap.grab():
            raise RuntimeError('Missing playback image')
        if i in matches:
            continue
        gray = cv2.resize(cv2.cvtColor(cap.retrieve()[1], cv2.COLOR_BGR2GRAY), size)
        if model is None:
            model = Label(gray, spec)
        matches[i] = model.locate(gray)
    cap.release()
    detected = 0
    with (a.out/'observations.csv').open('x', newline='', encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow(['sensor_frame','time_s','uv_source','matches','inliers','top_x','top_y','bottom_x','bottom_y'])
        for i, fi in enumerate(ids):
            uv, k, n = matches.get(i, ([],0,0))
            detected += bool(uv)
            w.writerow([fi, d['time'][i], 'label-fit' if uv else 'missing', k, n] +
                       ([round(v,4) for v in np.asarray(uv)*([width,height]*2)] if uv else ['']*4))
    summary = dict(detected=detected, total=len(ids), input_sha256=sig, init=spec,
                   matcher='SIFT+2D similarity', opencv=cv2.__version__, descriptor_count=len(model.pts),
                   note='Only matching pixels observed. Endpoints and axis are 2-D estimates. No metric depth or lift.')
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(detected,len(ids))


if __name__=='__main__':
    main()
