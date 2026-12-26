"""Publish the effective calibrated FOV from FSceneViewProjectionData, never using hand/object annotations."""
from pathlib import Path
import numpy as np, json
from scipy.spatial.transform import Rotation
base=Path(__file__).resolve().parents[5]/'Results/Object01/UE'
stage=base/'S3Lens02/Reference'
out=base/'S3Source/Auxiliary/v2'
out.mkdir(parents=True,exist_ok=True)
cameras={}
for tag in ('A','B','Bwide'):
    p=stage/tag
    if not (p/'projection.csv').is_file():continue
    m=np.loadtxt(p/'projection.csv',delimiter=',')
    pose=np.loadtxt(p/'measured.csv',delimiter=',')
    if len(m)!=170 or len(pose)!=170:continue
    assert np.array_equal(m[:,0],np.arange(len(m))) and np.all(m[:,1:5]==[0,0,1920,1440])
    assert np.max(np.ptp(m[:,1:],axis=0))<1e-9
    assert np.max(abs(pose[:,1:4]-m[:,5:8]))<1e-7
    if tag!='Bwide':assert (p/'measured.csv').read_bytes()==(base/'S3Source/Reference'/tag/'measured.csv').read_bytes()
    mat,rot,vp=m[0,8:].reshape(3,4,4)
    assert np.max(np.abs(rot[:3,:3]-Rotation.from_quat(pose[0,4:8]).as_matrix()[:,[1,2,0]]))<1e-5
    fx=960*mat[0,0];fy=720*mat[1,1];hfov=np.degrees(2*np.arctan(960/fx))
    assert abs(fx-fy)<.001 and np.max(abs(mat[2,:2]))<1e-6
    cameras[tag]=dict(position=pose[0,1:4].tolist(),xyzw=pose[0,4:8].tolist(),hfov=hfov,K=[[fx,0,960],[0,fy,720],[0,0,1]],
                      nominal_hfov=pose[0,-1],projection=mat.tolist(),world_to_clip=vp.tolist())
    pose[:,-1]=hfov
    file=out/(tag+'.csv')
    if file.exists():assert np.allclose(pose,np.loadtxt(file,delimiter=',',skiprows=1),atol=1e-8,rtol=0)
    else:np.savetxt(file,pose,fmt=['%d']+['%.10f']*8,delimiter=',',header='frame,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov',comments='')
    print(tag,fx,fy,hfov)
if 'B' in cameras:
    data=dict(n=len(m),fps=30,width=1920,height=1440,cameras={k:cameras[k] for k in ('A','B')})
    file=out/'cameras.json'
    if not file.exists():file.write_text(json.dumps(data,indent=2),'utf8')
    else:assert data==json.loads(file.read_text('utf8'))
if 'Bwide' in cameras:
    (out/'Bwide.json').write_text(json.dumps(cameras['Bwide'],indent=2),'utf8')

