"""Offline UI03 acceptance checks against the saved raw inputs and final renders."""
from pathlib import Path
import sys,json,subprocess
import numpy as np
import cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'UI02'))
from stream import LAB,digest,save,read

def ankle(base,sub):
    csv=np.loadtxt(base/sub/'Frames/runtime.csv',delimiter=',')
    assert np.array_equal(csv[:,0],np.arange(len(csv)))
    return csv[:,1:].reshape(-1,7,7)[:,5:7,:2]*10.

def stats(p,mask):
    delta=np.linalg.norm(np.diff(p,axis=0),axis=-1)[mask]
    return dict(samples=len(delta),medianMm=float(np.median(delta)),p95Mm=float(np.percentile(delta,95)),
                maxMm=float(delta.max()),sumMm=float(delta.sum()),maxRangeMm=[float(np.linalg.norm(x[:,None]-x[None,:],axis=2).max()) for x in p.transpose(1,0,2)])

def check(key,ref):
    base=LAB/'Results/UI03'/key
    task=read(base/'task.json')
    out=base/'Manny'
    result=read(out/'complete.json')
    n=result['frames']
    assert result['mode']=='body' and task['status']=='done' and result['route']=='MMR'
    assert digest(ref)==digest(base/('input'+task['ext']))==result['inputHash']
    assert digest(Path(result['uasset']))==result['assetHash'] and Path(result['mapFile']).is_file()
    assert digest(out/result['fbx'])==result['fbxHash']
    assert result['engineErrors']==0 and result['previewChangeError']==0
    assert digest(out/'Compare.mp4')==result['videoHash']
    assert result['runtimeFrames']==n==result['videoFrames']
    assert read(out/'fbx-readback.json')['animated'] and read(out/'blend-reload.json')['independent']
    assert read(out/'Blender/mmr.json')['sourceHash']==digest(base/'Solve/input/input_seed0.fbx')
    video=cv2.VideoCapture(str(out/'Compare.mp4'))
    assert abs(video.get(cv2.CAP_PROP_FPS)-30)<.001
    different=[]
    for frame in range(n):
        ok,bgr=video.read(); assert ok and bgr.shape[:2]==(1160,result['dimensions'][0])
        expected=cv2.imread(str(out/'Frames'/('%06d.jpg'%frame)))
        diff=cv2.absdiff(bgr[80:,-1920:],expected).mean()
        different.append(float(diff))
    assert not video.read()[0] and max(different)<8
    video.release()
    with np.load(base/'Solve/input/input_seed0.npz') as a:
        mask=(a['foot_contacts'][:-1].reshape(-1,2,2)>.9).all(2)
    xy=ankle(base,'Manny')
    metrics=dict(name=ref.name,asset=result['asset'],sha256=result['inputHash'],frames=n,
                 maxFrameMeanDifference=max(different),support=stats(xy,mask),groundedBothFeet=int(mask.all(axis=1).sum()),
                 blenderToEditorPeakMm=result['blenderToUEPeakMm'],editorToGamePeakMm=result['peakMm'])
    if task.get('ab'):
        old=LAB/'Results/UI02'/sys.argv[1]
        assert digest(old/'Solve/input/input_seed0.fbx')==digest(base/'Solve/input/input_seed0.fbx')
        prev=ankle(old,'Replay');metrics['previous']=stats(prev,mask)
        # Previously reported reference window. Evaluation only, never used for inference.
        assert np.all(mask[61:76,0])
        metrics['F61_F76_left_net_mm']=[float(np.linalg.norm(y[61,0]-y[76,0])) for y in (prev,xy)]
    return metrics

if __name__=='__main__':
    cv2.setNumThreads(2)
    old,step,case,quick,userfile=sys.argv[1:]
    status=[check(step,LAB/'Video/Step.mp4'),check(case,Path(userfile)),check(quick,LAB/'Video/QuickCheck.mp4')]
    save(LAB/'Project/Next/UI03/verification.json',status)
    for data in status:print(data['name'],data['frames'],data['support'],data.get('F61_F76_left_net_mm',''))
