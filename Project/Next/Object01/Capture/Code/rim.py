"""Fit a visible, approximately upright circular rim in synchronized calibrated RGB.

The only manual input is one frame-zero rim rectangle in each camera. Endpoints
and dimensions are not read from the renderer. The base can be outside a frame.
"""
import argparse,csv,json,sys,time
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from extract import checksum


class Camera:
    def __init__(self,video,calibration,roi):
        self.video=video
        self.table=calibration
        self.roi=roi
        self.cap=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
        self.w,self.h=int(self.cap.get(3)),int(self.cap.get(4))
        self.fps=self.cap.get(5)
        self.n=int(self.cap.get(7))
        c=np.genfromtxt(calibration,delimiter=',',skip_header=1)
        if c.shape!=(self.n,9) or not np.array_equal(c[:,0],np.arange(self.n)) or not np.isfinite(c).all():
            raise ValueError('Camera metadata must match the video clock')
        if np.max(np.ptp(c[:,1:],axis=0))>.0001:
            raise ValueError('Fixed camera required')
        self.eye=c[0,1:4]
        self.R=Rotation.from_quat(c[0,4:8]).as_matrix()
        self.f=.5*self.w/np.tan(np.deg2rad(c[0,8]/2))
        self.mid=np.array([.5*self.w,.5*self.h])
        self.xy=np.array(roi[:2])+.5*np.array(roi[2:])
        if min(roi[2:])<=0 or min(roi[:2])<0 or np.any(np.array(roi[:2])+roi[2:]>[self.w,self.h]):
            raise ValueError('Invalid initial rectangle')
        self.previous=None

    def ray(self,xy):
        d=(xy-self.mid)/self.f
        r=self.R@np.array([1.,d[0],-d[1]])
        return r/np.linalg.norm(r)

    def project(self,world):
        local=(world-self.eye)@self.R
        return self.mid+local[...,1:]*[self.f,-self.f]/local[...,:1].clip(.001)

    def read(self):
        ok,im=self.cap.read()
        if not ok:
            raise RuntimeError('Unexpected EOF')
        self.gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)

    def propagate(self,ring):
        uv=self.project(ring)
        p=uv[::3].astype(np.float32).reshape(-1,1,2)
        if self.previous is None:
            return self.xy
        opts=dict(winSize=(23,23),maxLevel=3)
        q,k,_=cv2.calcOpticalFlowPyrLK(self.previous,self.gray,p,None,**opts)
        b,r,_=cv2.calcOpticalFlowPyrLK(self.gray,self.previous,q,None,**opts)
        mask=(k&r).ravel().astype(bool)&(np.linalg.norm(b-p,axis=2).ravel()<1.5)
        if mask.sum()<8:
            return None
        motion=np.median((q-p)[mask,0],axis=0)
        return self.project(ring.mean(0))+motion

    def edge(self,ring):
        pred=self.project(ring)
        lo=np.maximum(np.floor(pred.min(0))-50,0).astype(int)
        hi=np.minimum(np.ceil(pred.max(0))+50,[self.w,self.h]).astype(int)
        if np.min(hi-lo)<10:
            self.distance=None
            return
        roi=self.gray[lo[1]:hi[1],lo[0]:hi[0]]
        e=cv2.Canny(cv2.GaussianBlur(roi,(5,5),1.1),25,68)
        self.shift=lo
        self.distance=cv2.distanceTransform(255-e,cv2.DIST_L2,5)

    def residual(self,ring):
        if self.distance is None:
            return np.full(len(ring),100.)
        p=(self.project(ring)-self.shift).astype(np.float32)
        return cv2.remap(self.distance,p.reshape(-1,1,2),None,cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT,borderValue=100.).ravel().astype(float)


def xyz_from_rays(a,b,u,v):
    x,y=a.ray(u),b.ray(v)
    A=np.array([x,-y]).T
    if np.linalg.cond(A)>18.:
        raise ValueError('Insensitive ray pair')
    d=np.linalg.lstsq(A,b.eye-a.eye,rcond=None)[0]
    if min(d)<=0:
        raise ValueError('Intersection lies behind camera')
    return .5*(a.eye+x*d[0]+b.eye+y*d[1])


ANGLE=np.linspace(0,np.pi*2,128,endpoint=False)
CIRCLE=np.stack([np.cos(ANGLE),np.sin(ANGLE),np.zeros_like(ANGLE)],axis=1)


def estimate(cams,seed,rad,allow_radius):
    """Robust finite-difference fit, equally weighted cameras and angular samples."""
    def costs(s):
        ring=s[:3]+CIRCLE*s[3]
        return np.concatenate([cam.residual(ring) for cam in cams])
    x=np.r_[seed,rad]
    for cam in cams:
        cam.edge(seed+rad*CIRCLE)
    dof=4 if allow_radius else 3
    eps=np.eye(4)[:dof]*.025
    for _ in range(12):
        r=costs(x)
        J=np.stack([(costs(x+d)-costs(x-d))/.05 for d in eps],axis=1)
        w=1/(1+(r/6)**2)
        delta=np.linalg.solve(J.T@(w[:,None]*J)+np.eye(dof)*.1,-J.T@(w*r))
        x[:dof]+=delta
        if np.linalg.norm(delta)<.003:
            break
    dist=costs(x).reshape(2,-1)
    return x[:3],float(x[3]),np.mean(dist<=4.,axis=1),np.median(dist,axis=1)


def run(args):
    cv2.setNumThreads(1)
    start=time.perf_counter()
    a,b=cams=[Camera(args.input/(s+'.mp4'),args.calibration/(s+'.csv'),roi)
              for s,roi in zip(['A','B'],[args.roi_a,args.roi_b])]
    if a.n!=b.n or abs(a.fps-b.fps)>.001:
        raise ValueError('Different input clocks')
    cen=xyz_from_rays(a,b,a.xy,b.xy)
    scales=[np.ptp(cam.project(cen+CIRCLE)[:,0]) for cam in cams]
    rad=float(np.median([cam.roi[2]/s for cam,s in zip(cams,scales)]))
    if not .5<rad<50:
        raise ValueError('Cannot initialize physical scale')
    initial=rad
    track=[[],[]]
    speed=np.zeros(3)
    raw=[]
    for i in range(a.n):
        for cam in cams:
            cam.read()
        predicted=cen+speed
        ring=cen+CIRCLE*rad
        pix=[cam.propagate(ring) for cam in cams]
        if all(x is not None for x in pix):
            temp=xyz_from_rays(a,b,*pix)
            if np.linalg.norm(temp-predicted)<rad:
                predicted=temp
        found,size,confidence,residual=estimate(cams,predicted,rad,i==0)
        accepted=bool(min(confidence)>=.32 and np.linalg.norm(found-predicted)<.7*rad and .75*initial<size<1.25*initial)
        if accepted:
            speed=.6*(found-cen)+.4*speed if i else np.zeros(3)
            cen=found
            rad=size
        else:
            cen=predicted
            speed*=.5
        raw.append([i,i/a.fps,*([*cen] if accepted else [None]*3),int(accepted),*confidence,*residual])
        for j,cam in enumerate(cams):
            cam.previous=cam.gray
            if accepted:
                uv=cam.project(cen)
                size_uv=np.ptp(cam.project(cen+rad*CIRCLE),axis=0)
                data=[*uv,*size_uv,confidence[j],0]
            else:
                data=[None]*4+[0,0]
            track[j].append([i,i/a.fps,*data])
    args.out.mkdir(parents=True,exist_ok=False)
    for cam,data,name in zip(cams,track,'AB'):
        cam.cap.release()
        folder=args.out/name
        folder.mkdir()
        with (folder/'track.csv').open('x',encoding='ascii',newline='') as f:
            w=csv.writer(f)
            w.writerow('frame time_s u v w h evidence edge'.split())
            w.writerows(data)
        info=dict(sha256=checksum(cam.video),calibration_sha256=checksum(cam.table),
                  frames=cam.n,fps=cam.fps,roi=cam.roi,estimated_radius_cm=rad,
                  method='Shared fit of horizontal rim. Centre pixel reprojected from stereo estimate.')
        (folder/'track.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    with (args.out/'circle.csv').open('x',encoding='ascii',newline='') as f:
        w=csv.writer(f)
        w.writerow('frame time_s x y z valid inliers_a inliers_b median_error_a median_error_b'.split())
        w.writerows(raw)
    summary=dict(frames=a.n,valid=sum(x[5] for x in raw),radius_cm=rad,initial_cm=initial,
                 command=sys.argv,algorithm=checksum(Path(__file__)),seconds=time.perf_counter()-start)
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('calibration',type=Path)
    p.add_argument('out',type=Path)
    for view in 'ab':
        p.add_argument('--roi-'+view,type=int,nargs=4,required=True)
    run(p.parse_args())
