"""Calibrated two-view checks on immutable 8.2 hand tracks and independent prop masks.

All output is separate from single-view results. Optical centres and quaternions
are camera metadata; the program has no read path for poses or reference events.
"""
import argparse
import csv
import json
from pathlib import Path
import time
import numpy as np
from scipy.spatial.transform import Rotation

from audit import export_folder,segment
from events import classify,image_signals,read_track,Signals
from extract import checksum


class View:
    def __init__(self, job, track_folder, camera, side):
        h='LR'.index(side)
        folder=export_folder(job)
        hand=folder/'Hands.npz'
        self.d=np.load(hand,allow_pickle=False)
        n=len(self.d['obs'])
        self.track=read_track(track_folder,job/'input.mp4',n)
        self.sig={p.name:checksum(p) for p in (hand,job/'input.mp4',track_folder/'track.csv',camera)}
        m=np.genfromtxt(camera,delimiter=',',skip_header=1)
        if m.shape!=(n,9) or not np.array_equal(m[:,0],np.arange(n)) or not np.isfinite(m).all():
            raise ValueError('Invalid calibrated frames')
        self.R=Rotation.from_quat(m[:,4:8]).as_matrix()
        self.pos=m[:,1:4]
        self.size=self.d['size'].astype(float)
        self.f=self.size[0]/(2*np.tan(np.deg2rad(m[:,8]/2)))
        self.obs=self.d['obs'][:,h]
        self.uv=self.d['uv'][:,h]
        self.ray=self.rays(self.uv)
        self.obj=self.rays(self.track[:,None,2:4])
        self.good=(self.track[:,6]>=.30)&(self.track[:,7]==0)
        self.sig2d=image_signals(self.d,self.track,h)[0]

    def rays(self,uv):
        xy=(uv-self.size/2)/self.f[:,None,None]
        v=np.stack([np.ones_like(xy[...,0]),xy[...,0],-xy[...,1]],axis=-1)
        return np.einsum('nij,nkj->nki',self.R,v)/np.linalg.norm(v,axis=-1,keepdims=True)

    def project(self,p):
        xyz=np.einsum('nji,nkj->nki',self.R,p-self.pos[:,None,:])
        return self.size/2 + xyz[...,1:]*[1,-1]*self.f[:,None,None]/xyz[...,:1].clip(1e-6)


def intersect(a,b,prop=False):
    x,y=(a.obj,b.obj) if prop else (a.ray,b.ray)
    ok=(a.good&b.good) if prop else (a.obs&b.obs)
    diff=(b.pos-a.pos)[:,None,:]
    cosine=(x*y).sum(-1)
    den=1-cosine*cosine
    m=(x*diff).sum(-1)
    n=(y*diff).sum(-1)
    u=(m-cosine*n)/den.clip(1e-8)
    v=(cosine*m-n)/den.clip(1e-8)
    p=a.pos[:,None]+u[...,None]*x
    q=b.pos[:,None]+v[...,None]*y
    middle=(p+q)*.5
    mismatch=np.linalg.norm(p-q,axis=-1)
    reliable=ok[:,None]&(u>0)&(v>0)&(den>.02)&(mismatch<4.0)&np.isfinite(middle).all(-1)
    for cam in (a,b):
        measured=cam.track[:,None,2:4] if prop else cam.uv
        err=np.linalg.norm(cam.project(middle)-measured,axis=-1)
        reliable &= err <= (.35*cam.track[:,5:6] if prop else .04*cam.size[0])
    middle[~reliable]=np.nan
    mismatch[~ok]=np.nan
    return middle,mismatch


def interpret(a,b,points,prop):
    # The first stationary interval estimates the support level. If the clip
    # starts with a held object or no usable baseline, height remains unknown.
    sa,sb=a.sig2d,b.sig2d
    t=sa.t
    if not np.allclose(t,sb.t,atol=.0001):
        raise ValueError('Video clocks differ')
    source=np.isfinite(prop).all(1)
    pair=sa.evidence|sb.evidence
    touch=(sa.touch&sa.evidence)|(sb.touch&sb.evidence)
    near=(sa.near&sa.evidence)|(sb.near&sb.evidence)
    wrap=(sa.wrap&sa.evidence)|(sb.wrap&sb.evidence)
    early=(t-t[0]<.45)&source
    base=np.zeros(len(t),bool)
    clear=np.zeros_like(base)
    motion=np.zeros_like(base)
    support=None
    # X,Y,Z are UE world centimetres. The vertical object axis is not measured.
    # Keep centre movement as a proxy. Never infer support when a hand is present initially.
    if early.sum()>=5 and not touch[early].any() and not a.obs[early].any() and not b.obs[early].any():
        p0=np.median(prop[early],axis=0)
        mad=np.median(np.linalg.norm(prop[early]-p0,axis=1))
        if mad<=2.5:
            support=p0.tolist()
            dz=prop[:,2]-p0[2]
            base=source & (np.abs(dz)<1.5)
            clear=source & (dz>max(2.,3*mad))
            motion=source & (np.linalg.norm(prop-p0,axis=1)>max(3.,4*mad))
    # Maintain separate evidence for displacement, even if initial contact
    # was occluded. A moving centre by itself cannot establish physical lift.
    grip=classify(Signals(t,pair,near,touch,wrap,np.zeros_like(base),clear,base))
    phase,weight,notes,bridged=grip
    lift_proxy=clear&motion&(phase==2)&~bridged
    lift_runs=[(i,j) for i,j in segment(lift_proxy) if t[j]-t[i]>=.033]
    return phase,weight,notes,bridged,support,lift_runs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['job_a','track_a','camera_a','job_b','track_b','camera_b','out']:
        p.add_argument(key,type=Path)
    p.add_argument('--side',choices=['L','R'],required=True)
    args=p.parse_args()
    start=time.perf_counter()
    a=View(args.job_a,args.track_a,args.camera_a,args.side)
    b=View(args.job_b,args.track_b,args.camera_b,args.side)
    pos,gap=intersect(a,b)
    obj,ogap=intersect(a,b,True)
    obj=obj[:,0]
    phase,weight,notes,bridged,support,lift=interpret(a,b,pos,obj)
    out=args.out
    out.mkdir(exist_ok=False,parents=True)
    np.savez_compressed(out/'rays.npz',joints_cm=pos,object_cm=obj,hand_ray_gap_cm=gap,
                        object_ray_gap_cm=ogap[:,0],time=a.sig2d.t,observed_a=a.obs,observed_b=b.obs)
    with (out/'series.csv').open('x',newline='',encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow('frame time_s direct_a direct_b paired_joints object_x_cm object_y_cm object_z_cm object_ray_gap_cm phase grip inferred events'.split())
        for i,t in enumerate(a.sig2d.t):
            xyz=['' if not np.isfinite(x) else round(float(x),5) for x in [*obj[i],ogap[i,0]]]
            w.writerow([i,t,int(a.obs[i]),int(b.obs[i]),np.isfinite(pos[i,:,0]).sum(),*xyz,phase[i],weight[i],
                        int(bridged[i]),'|'.join(notes[i])])
    result=dict(frames=len(pos),side=args.side,view_a=a.sig,view_b=b.sig,
                direct_a=int(a.obs.sum()),direct_b=int(b.obs.sum()),
                any_direct=int((a.obs|b.obs).sum()),both_direct=int((a.obs&b.obs).sum()),
                accepted_joints=int(np.isfinite(pos[:,:,0]).sum()),
                accepted_wrist=segment(np.isfinite(pos[:,0,0])),accepted_object=segment(np.isfinite(obj[:,0])),
                grip=segment(phase==2),phase_missing=segment(phase<0),support_center_cm=support,
                high_center_candidates=lift,events=[(i,s) for i,row in enumerate(notes) for s in row],
                note='2D contact union. Triangulation is independent. Raised centre is not contact-force or lift truth.',
                elapsed_s=time.perf_counter()-start,algorithm=checksum(Path(__file__)))
    (out/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
