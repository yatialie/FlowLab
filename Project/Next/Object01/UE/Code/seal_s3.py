"""Check the two UE captures against the pre-existing take. Publish only RGB + lens parameters."""
import csv,hashlib,json,shutil
from pathlib import Path
import cv2,numpy as np
from scipy.spatial.transform import Rotation
root=Path(__file__).resolve().parents[5]
base=root/'Results/Object01/UE'
batch=base/'S3Source'
ref=batch/'Reference'
n=170
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def runtime(folder):
    with (folder/'runtime.csv').open(encoding='utf8') as f:rows=list(csv.DictReader(f))
    return [{k:v for k,v in r.items() if not k.startswith('eye_')} for r in rows]
refbin=(base/'R1-Normal/UE-pose.bin').read_bytes()[:n*(4+28*66)]
old=runtime(base/'R1-Normal')[:n]
d={'n':n,'fps':30,'width':1920,'height':1440,'cameras':{}}
proof={'frames':n,'origin':'CupLab R1-Normal contiguous prefix','identical_bone_bytes':True,'identical_cup_and_input':True,'views':{}}
axes=[]
for label in 'AB':
    p=ref/label
    expected=(p/'UE-pose.bin').read_bytes()
    assert expected==refbin and old==runtime(p)
    assert (p/'bones.txt').read_bytes()==(base/'R1-Normal/bones.txt').read_bytes()
    raw=np.loadtxt(p/'measured.csv',delimiter=',')
    assert raw.shape==(n,9) and np.array_equal(raw[:,0],np.arange(n)) and np.all(np.ptp(raw[:,1:],axis=0)<1e-6)
    logs=(p/'Render.log').read_text('utf8',errors='ignore')
    assert 'O1 DONE frames=170' in logs and ': Error:' not in logs
    frames=np.loadtxt(p/'frames.csv',delimiter=',')
    assert np.array_equal(frames[:,0],np.arange(n)) and np.max(frames[:,5:7])<1.e-4
    assert (frames[:,2:4]==[1920,1440]).all()
    r=Rotation.from_quat(raw[0,4:8]).as_matrix()
    axes.append(r[:,0])
    focal=960/np.tan(np.deg2rad(raw[0,8])*.5)
    xyz=np.frombuffer(expected,'<f4').reshape(n,-1)[:,1:].reshape(n,66,7)[:,:17,:3]
    pts=(xyz-raw[0,1:4])@r
    uv=pts[:,:,1:3]*[1,-1]*focal/pts[:,:,:1]+[960,720]
    assert np.min(pts[:,:,0])>1 and np.min(uv)>0 and (uv<[1920,1440]).all()
    d['cameras'][label]=dict(position=raw[0,1:4].tolist(),xyzw=raw[0,4:8].tolist(),hfov=float(raw[0,8]),K=[[focal,0,960],[0,focal,720],[0,0,1]])
    cv2.setNumThreads(1)
    cap=cv2.VideoCapture(str(p/'View.mp4'))
    assert cap.get(cv2.CAP_PROP_FPS)==30
    delta=[]
    for i in range(n):
        image=cap.read()[1]
        assert image.shape==(1440,1920,3)
        delta.append(cv2.absdiff(image,cv2.imread(str(p/f'{i:06}.jpg'))).mean())
    assert not cap.read()[0] and max(delta)<6
    cap.release()
    proof['views'][label]=dict(rgb=digest(p/'View.mp4'),pose=digest(p/'UE-pose.bin'),runtime=digest(p/'runtime.csv'),mae_max=float(max(delta)),camera=digest(p/'measured.csv'),
         bounds_px=[uv.min(axis=(0,1)).tolist(),uv.max(axis=(0,1)).tolist()])
proof['angle_deg']=float(np.degrees(np.arccos(np.dot(*axes))))
for name in ['Input','Auxiliary']:(batch/name).mkdir(exist_ok=True)
for label in 'AB':
    p=ref/label
    dst=batch/'Input'/f'{label}.mp4'
    if not dst.exists():shutil.copyfile(p/'View.mp4',dst)
    assert digest(dst)==proof['views'][label]['rgb']
    (batch/'Auxiliary'/f'{label}.csv').write_text('frame,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov\n'+(p/'measured.csv').read_text('utf8'),'utf8')
(batch/'Auxiliary/cameras.json').write_text(json.dumps(d,indent=2),'utf8')
(ref/'verified.json').write_text(json.dumps(proof,indent=2),'utf8')
print(json.dumps(proof))

