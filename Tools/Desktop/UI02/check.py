"""Independent end-to-end check, run with a task id and its original movie path."""
from pathlib import Path
import sys
import json
import cv2
import numpy as np
from stream import LAB, ROOT, digest, read, save


def validate(key,original):
    root=LAB/'Results/UI02'/key
    task=read(root/'task.json')
    out=root/'Manny'
    done=read(out/'complete.json')
    src=read(root/'source.json')
    assert done['inputHash']==src['sha256']==digest(original)==digest(root/('input'+task['ext']))
    assert not done['reuse'] and not src['reuse'] and task['status']=='done'
    assert (out/'input.flm').stat().st_mtime_ns>=(root/'source.json').stat().st_mtime_ns
    assert Path(done['uasset']).resolve().is_relative_to(ROOT/'Content/FlowLab')
    assert digest(Path(done['uasset']))==done['assetHash'] and Path(done['mapFile']).is_file()
    assert digest(out/done['fbx'])==done['fbxHash'] and digest(out/'Compare.mp4')==done['videoHash']
    assert 'FLOWPLAY '+done['asset'] in (out/'play.log').read_text(encoding='utf8',errors='replace')
    assert done['engineErrors']==0
    fbx=read(out/'fbx-readback.json')
    assert fbx['animated'] and abs(fbx['duration']-done['frames']/done['fps'])<.05
    assert done['frames']==done['runtimeFrames']==done['videoFrames']
    cap=cv2.VideoCapture(str(out/'Compare.mp4'))
    assert abs(cap.get(cv2.CAP_PROP_FPS)-done['fps'])<.01
    diffs=[]
    cv2.setNumThreads(2)
    for i in range(done['frames']):
        ok,frame=cap.read()
        assert ok and frame.shape[:2]==(1160,3840)
        real=cv2.imread(str(out/'Frames'/('%06d.jpg'%i)))
        assert real is not None and real.shape[:2]==(1080,1920)
        diffs.append(cv2.absdiff(frame[80:,1920:],real).mean())
    assert not cap.read()[0] and max(diffs)<8
    cap.release()
    stats=dict(source=original.name,sourceHash=src['sha256'],mode=task['mode'],asset=done['asset'],
               level=done['level'],ueFrames=len(diffs),fps=done['fps'],fbxChannels=fbx['active'],
               maxMeanPixelDifference=max(diffs),readback=read(out/'readback.json'))
    if task['mode']=='hands':
        stream=np.fromfile(out/'input.flm',dtype='<f4',offset=20).reshape(-1,2,68)
        seen=stream[:,:,0]>0
        input_data=next(root.glob('UserRuns/*/Export/Hands.npz')) if task['preset']=='near' else root/'Run/Export/Hands.npz'
        with np.load(input_data,allow_pickle=False) as d:
            assert np.array_equal(seen,d['valid'])
            assert np.array_equal(stream[:,:,0]==2,d['obs'])
        stats.update(usable=seen.sum(0).tolist(),estimated=(stream[:,:,0]==1).sum(0).tolist(),
                     missing=(~seen).sum(0).tolist(),neither=int((~seen.any(1)).sum()),reachClamped=done['reachClamped'])
    save(out/'verification.json',stats)
    print(json.dumps(stats,ensure_ascii=False))


if __name__=='__main__':
    validate(sys.argv[1],Path(sys.argv[2]))
