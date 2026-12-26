"""Read-only with respect to RGB, project and raw observed data. Metrics never leave Reference/."""
import numpy as np, csv, cv2, json, hashlib
from pathlib import Path
from scipy.spatial.transform import Rotation
ROOT=Path(__file__).resolve().parents[5]
base=ROOT/'Results/Object01/UE'
ref=base/'S1/Reference'
def rows(p):return np.loadtxt(p,delimiter=',',skiprows=1)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pose=rows(ref/'A/Pose.csv')
n=len(pose)
assert np.array_equal(pose[:,0],np.arange(n))
bones=rows(ref/'A/Hand.csv')[:,1:].reshape(n,16,7)
bind=np.fromfile(ref/'A/Bind.f32','<f4').reshape(-1,14)
vertices=np.fromfile(ref/'A/HandMesh.f32','<f4').reshape(n,len(bind),3).astype(np.float64)
assert np.isfinite(vertices).all() and np.isfinite(bones).all()
points=np.empty((n,21,3))
points[:,0]=pose[:,14:17]
tipids=[]
for digit in range(5):
    d=(digit+1)*3
    points[:,1+digit*4:4+digit*4]=bones[:,d-2:d+1,:3]
    # Five most distal skin vertices relative to the last joint; select the same IDs across the take.
    ids=np.nonzero(((bind[:,8:11]==d)&(bind[:,11:]>.66)).any(axis=1))[0]
    distance=np.linalg.norm(vertices[:,ids]-bones[:,d,None,:3],axis=2)
    chosen=ids[np.argsort(np.median(distance,axis=0))[-5:]]
    tipids.append(chosen.tolist())
    points[:,4+digit*4]=vertices[:,chosen].mean(axis=1)
result={'frame':np.arange(n),'world_cm':points,'skin_vertex_indices':np.array(tipids)}
events=np.where(np.diff(pose[:,5])!=0)[0]+1
moving=np.where(np.linalg.norm(pose[:,7:10]-pose[0,7:10],axis=1)>0.01)[0]
report=dict(frames=n,observed_carry_change=events.tolist(),first_motion_over_0_1mm=int(moving[0]),wrist_step_at_carry_mm=(10*np.linalg.norm(points[events,0]-points[events-1,0],axis=1)).tolist(),cameras={})
def inspect(folder,tag):
    folder=folder/tag
    for name in ('Pose.csv','Hand.csv','Bind.f32'):
        assert sha(folder/name)==sha(ref/'A'/name),name
    a=rows(folder/'Camera.csv')
    proj=rows(folder/'Projection.csv')
    assert (proj[:,1:3]==[1920,1080]).all() and len(proj)==len(a)==n
    assert np.abs(proj[:,3:]).max()<.0001
    cam=(points-a[:,None,1:4])@Rotation.from_quat(a[:,4:8]).as_matrix()
    uv=cam[:,:,[1,2]]*np.array([1,-1])/cam[:,:,0:1]*(960/np.tan(np.deg2rad(a[:,8])*.5))[:,None,None]+np.array([960,540])
    result['Cam'+tag+'_cm']=cam
    result['uv'+tag+'_px']=uv
    result['hfov'+tag+'_deg']=a[:,8]
    f=cv2.VideoCapture(str(folder/'View.mp4'));count=0;brightness=[]
    while True:
        ok,rgb=f.read()
        if not ok:break
        count+=1
        assert rgb.shape==(1080,1920,3)
        brightness.append(float(rgb[::20,::20].mean()))
    f.release()
    assert count==n and min(brightness)>2
    assert sha(folder/'View.mp4')==sha(folder.parent.parent/'Input'/f'{tag}.mp4')
    errors=[x for x in (folder/'Render.log').read_text('utf8',errors='ignore').splitlines() if ': Error:' in x]
    report['cameras'][tag]=dict(capture_frames=count,brightness_min=min(brightness),sha256=sha(folder/'View.mp4'),minhfov=float(a[:,8].min()),maxhfov=float(a[:,8].max()),projection_error_max_cm_deg=np.abs(proj[:,3:]).max(axis=0).tolist(),error_lines=errors)
for k in 'ABC':
    if (ref.parent/'Input'/f'{k}.mp4').is_file():inspect(ref,k)
rerun=base/'S1Repeat/Reference/A'
if (rerun.parent.parent/'Input/A.mp4').is_file():
    report['repeat']={f:sha(rerun/f)==sha(ref/'A'/f) for f in ('Hand.csv','Pose.csv','Camera.csv','HandMesh.f32','View.mp4')}
    report['repeat']['errors']=sum(': Error:' in x for x in (rerun/'Render.log').read_text('utf8',errors='ignore').splitlines())
    aa,bb=(cv2.VideoCapture(str(p/'View.mp4')) for p in (rerun,ref/'A'))
    delta=[]
    for _ in range(n):
        x,y=aa.read()[1],bb.read()[1]
        delta.append(float(cv2.absdiff(x,y).mean()))
    aa.release();bb.release()
    report['repeat']['mean_rgb_255']=float(np.mean(delta))
    report['repeat']['worst_frame_mean_rgb_255']=float(np.max(delta))
np.savez_compressed(ref/'Right21.npz',**result)
(ref/'verification.json').write_text(json.dumps(report,indent=2),'utf8')
print(json.dumps(report))

