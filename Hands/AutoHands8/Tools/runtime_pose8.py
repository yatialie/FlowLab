"""Recover wrist anchors, MCP/PIP/DIP and tips directly from the UE component-space readback."""
from stream import *
from stages import R
from record import sha
import json
def fk(binary):
 dt=np.dtype([('frame','<i4'),('pose','<f4',(len(names),7))])
 track=np.fromfile(binary,dtype=dt);assert np.array_equal(track['frame'],np.arange(len(track)))
 comp=track['pose'].reshape(-1,2,per_arm,7).astype(float)
 p=comp[...,:3]@Y@C
 maps=comp[:,:,[4,7,10,13,16],3:]
 rot=Rot.from_quat(maps.reshape(-1,4)).as_matrix().reshape(len(p),2,5,3,3)
 Q=(C.T@Y@rot@Y)*xflips[None,:,None,None,:]
 tips=p[:,:,[4,7,10,13,16]]+(Q@input0['E'][:,2,:,None])[...,0]
 finger=p[:,:,2:17].reshape(len(p),2,5,3,3)
 tips2=np.concatenate([finger,tips[:,:,:,None]],axis=3).reshape(len(p),2,20,3)
 all0=np.concatenate([p[:,:,0:1],tips2],axis=2)
 return all0[:,::-1][:,:,np.argsort(np.r_[0,5:21,1:5])]
def validate(k):
 root=Path((R/'Release.txt').read_text(encoding='utf8').strip())
 f=root/'Cases'/k if k!='Probe'else root/'Checks/Occlusion'
 d=dict(np.load(f/'Hands.npz'));m=np.load(f/'RigTargets.npz')
 y=fk(f/'UE-pose.bin');ok=d['valid']
 err=norm(y[ok]-m['cm'][ok])*10
 assert np.all(np.isfinite(y))and err.max(initial=0)<.01
 print(k,len(y),len(err),'peak mm',err.max(initial=0))
 stats=dict(frames=int(len(y)),activeHandFrames=int(ok.sum()),tips=int(ok.sum()*5),joints=int(ok.sum()*21),peakJointDifferenceMm=float(err.max(initial=0)),sha256=sha(f/'UE-pose.bin'))
 (R/'Check'/(k+'-runtime-fingers.json')).write_text(json.dumps(stats,indent=2))
if __name__=='__main__':
 for key in sys.argv[1:]:validate(key)