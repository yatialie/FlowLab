"""Video-only detections, no labels, contact schedules or names. Original pixel frame + metric camera coordinates."""
import sys,os,json,time,hashlib,math,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];H=ROOT.parent;F=H.parent/'FlowHMR'
def env():
 sys.path[:0]=[str(H/'deps'),str(H/'FAH-main'),str(F/'runtime/environments/cu121/site-packages')]
 os.environ.update(TORCH_COMPILE_DISABLE='1',TORCHDYNAMO_DISABLE='1',FAH_HOME=str(H),FAH_SAM3D=str(F/'models/sam-3d-body-dinov3'),MANO_DIR=str(H/'mano'),FAH_WEIGHTS=str(H/'weights'))
env()
import numpy as np,cv2,torch,fah
def sha(p):
 a=hashlib.sha256()
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):a.update(chunk)
 return a.hexdigest()
def frames(v,n,reverse):
 if not reverse:
  while True:
   ok,im=v.read()
   if not ok:return
   yield im
 else:
  for end in range(n,0,-48):
   start=max(0,end-48)
   if not v.set(1,start):raise RuntimeError('Input does not support seeking')
   buf=[]
   for i in range(start,end):
    ok,im=v.read()
    if not ok:raise ValueError('frame mismatch')
    buf.append(im)
   yield from reversed(buf)
def take(vpath,dest,tag='base',model='fah-s',fov=None,reverse=False,flip=False,edge=1440,limit=0,enhance=False,contact=True,force=False):
 vpath=Path(vpath).resolve();dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
 v=cv2.VideoCapture(str(vpath));assert v.isOpened(),vpath
 fps=v.get(5);n=int(v.get(7));W,H0=int(v.get(3)),int(v.get(4))
 if fps<=0 or not max(W,H0) or fps>480:raise ValueError('Invalid fps or resolution')
 w,h=(np.array([W,H0])*min(1.,edge/max(W,H0))).round().astype(int)
 xy=np.array([W/w,H0/h])
 focal=math.hypot(w,h) if fov is None else .5*w/math.tan(math.radians(fov)/2)
 K=np.array([[focal,0,w/2],[0,focal,h/2],[0,0,1]],np.float32)
 n=min(limit,n) if limit else n
 cfg=dict(model=model,fov=fov,reverse=reverse,flip=flip,edge=edge,limit=limit,enhance=enhance,contact=contact,version=3,sha=sha(vpath))
 out=dest/(tag+'.npz')
 if not force and out.exists() and str(np.load(out)['config'])==json.dumps(cfg):print('reuse',out,flush=True);return out
 print('READ',vpath,fps,W,H0,n,cfg,flush=True)
 def clean(x):
  if torch.is_tensor(x):x=x.detach().cpu().numpy()
  return np.array(x)
 t=time.perf_counter()
 opts={'side_track':True,'edge_track':True,'refiner_fill_guard':True,'vd_low':0.01,'vd_hits':2,'vd_relax':0.1,'vd_weak':0.3,'vd_low_sep':1.5,'vd_min_px':24} if enhance else {}
 m=fah.load(model,mode='video',device='cuda',fps=fps,contact=contact,mesh='mano' if tag in ('base','camera') else 'none',**opts)
 from efficient import release_duplicate
 release_duplicate(m,torch)
 torch.cuda.reset_peak_memory_stats()
 m.reset()
 tt=time.perf_counter();print('MODEL',model,torch.cuda.get_device_name(0),'in',round(tt-t,2),flush=True)
 data=[];cnt=0;counts=[0,0];cv2.setNumThreads(3)
 with torch.inference_mode():
  for i,im in enumerate(frames(v,n,reverse)):
   if limit and i>=limit:break
   if (w,h)!=(W,H0):im=cv2.resize(im,(int(w),int(h)),interpolation=cv2.INTER_AREA)
   if flip:im=cv2.flip(im,1)
   hands=m(im,K=K.copy() if fov is not None else None)
   for q in hands:
    side=int(bool(q['is_right']))^int(flip)
    a=clean(q['joints3d']).reshape(21,3).copy();b=clean(q['joints2d']).reshape(21,2).copy()
    if not np.isfinite(a).all() or not np.isfinite(b).all():continue
    visibility=np.full(21,.5,np.float32)
    if 'surface_visible' in q and 'surface3d_head' in q:
     v0=clean(q['surface_visible']).reshape(-1);points=clean(q['surface3d_head']).reshape(-1,3)
     if len(points)==len(v0) and len(points)>=12:
      joint=clean(q.get('joints3d_head',a)).reshape(-1,3)
      if joint.shape!=(21,3):joint=a
      dist=np.sum((joint[:,None]-points[None])**2,-1)
      visibility=v0[np.argpartition(dist,11,axis=1)[:,:12]].mean(-1)
    if flip:a[:,0]*=-1;b[:,0]=w-1-b[:,0]
    flag=int('contact_fingers' in q) if contact else -1
    score=float(q['score']);ident=int(q.get('track_id',-1))
    cf=clean(q.get('contact_fingers',np.full(6,np.nan))).reshape(6)
    cs=float(q.get('contact_score_video',q.get('contact_score',np.nan)))
    data.append((n-i-1 if reverse else i,side,score,ident,flag,a,b*xy,cf,cs,visibility))
    counts[side]+=1
   cnt+=1
   if cnt%150==0:print('read',cnt,'/',n,'hands',counts,round(cnt/(time.perf_counter()-tt),2),'fps',flush=True)
 v.release()
 if not cnt:raise ValueError('Cannot decode video')
 if n>0 and cnt!=n:raise ValueError(f'Frame count mismatch {cnt}/{n}. Convert to constant frame rate.')
 def arrays():
  for k,(key,dt,extra) in enumerate(zip('frame side score track measured xyz uv fingers touch visibility'.split(),'iifii'+'fffff',[(),(),(),(),(),(21,3),(21,2),(6,),(),(21,)])):
   yield key,np.array([row[k] for row in data],dtype=dt).reshape((len(data),*extra))
 elapsed=time.perf_counter()-tt
 temp=out.with_suffix('.tmp.npz')
 np.savez(temp,**dict(arrays()),fps=fps,n=cnt,size=[W,H0],focal=focal*W/w,config=json.dumps(cfg),seconds=elapsed,peakMB=torch.cuda.max_memory_allocated()/1048576)
 temp.replace(out)
 print('SAVED',out,cnt,counts,'s',round(elapsed,3),'mem',round(torch.cuda.max_memory_allocated()/1048576),flush=True)
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('input');p.add_argument('dest');p.add_argument('tag',nargs='?',default='base')
 p.add_argument('--model',default='fah-s');p.add_argument('--fov',type=float);p.add_argument('--edge',type=int,default=1440);p.add_argument('--limit',type=int,default=0)
 for k in ('flip','reverse','enhance','force'):p.add_argument('--'+k,action='store_true')
 args=vars(p.parse_args());take(args.pop('input'),**args)