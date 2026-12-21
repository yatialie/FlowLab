"""Second-look detections on context-padded RGB. Measurements are not shown without temporal validation."""
from detect import *
from efficient import release_duplicate
def scan(video,root,mode='padded',output='supplemental.npz',version='fah-s',stride=None):
 video=Path(video);root=Path(root);dst=root/output
 raw=np.load(root/'observations.npz');ok=raw['obs'];scores=raw['score'];n=len(ok)
 w,h=map(int,raw['size']);fps=float(raw['fps']);focus=float(raw['focal'])
 skip=max(1,round(fps/14))if stride is None else int(stride)
 session={'mode':mode,'detector':version,'step':skip,'frames':n,'sha':sha(video),'focal':focus}
 if dst.is_file() and json.loads(str(np.load(dst)['settings']))==session:
  print('reuse',dst,flush=True);return
 print('RECHECK',session,flush=True)
 cv2.setNumThreads(2);start=time.time()
 m=fah.load(version,mode='image',device='cuda',mesh='none',det_conf=.055,presence_thresh=.17,side_thresh=.50,fuse_thresh=.038,verify=True,contact=False)
 release_duplicate(m,torch);m.reset()
 model_scale=min(1.,1328./max(w,h));W,H=round(w*model_scale),round(h*model_scale)
 dx=round(.085*W);dy=round(.26*H)
 if mode=='rotate':dx=round(.088*W);dy=round(.15*H)
 K=np.array([[focus*model_scale,0.,W*.5+dx],[0.,focus*model_scale,H*.5+dy],[0.,0.,1.]],'f')
 lut=np.uint8(np.clip(255*(np.arange(256)/255.)**.60,0,255));local=cv2.createCLAHE(2.3,(10,8))
 src=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 rows=[];target=np.zeros(n,bool)
 def clean(x):return np.asarray(x.detach().cpu().numpy() if torch.is_tensor(x) else x)
 with torch.inference_mode():
  for i in range(n):
   if not src.grab():raise ValueError(f'early end {i}')
   if i%skip:continue
   if np.all(ok[i]&(scores[i]>.46)):continue
   yes,img=src.retrieve();assert yes
   im=cv2.resize(img,(W,H),interpolation=cv2.INTER_AREA)
   gray=cv2.cvtColor(im,cv2.COLOR_BGR2YCrCb)
   luma=gray[:,:,0]
   if luma.mean()<85.:luma=cv2.LUT(luma,lut)
   gray[:,:,0]=cv2.addWeighted(luma,.37,local.apply(luma),.63,0.)
   im=cv2.cvtColor(gray,cv2.COLOR_YCrCb2BGR)
   pad=cv2.copyMakeBorder(im,dy,dy,dx,dx,cv2.BORDER_CONSTANT,value=tuple(int(q) for q in np.mean(im[::13,::13],(0,1))))
   if mode=='rotate':
    pad=cv2.rotate(pad,cv2.ROTATE_90_COUNTERCLOCKWISE);A=K.copy();A[0,2]=K[1,2];A[1,2]=K[0,2]
   else:A=K.copy()
   target[i]=True
   for a in m(pad,K=A):
    xyz=clean(a['joints3d']).reshape(21,3).copy()
    uv=clean(a['joints2d']).reshape(21,2).copy()
    if not np.isfinite(uv).all() or not np.isfinite(xyz).all():continue
    if mode=='rotate':
     uv=np.stack([W+2*dx-1-uv[:,1],uv[:,0]],1)
     xyz=np.stack([-xyz[:,1],xyz[:,0],xyz[:,2]],1)
    uv=(uv-[dx,dy])/model_scale
    h0=int(bool(a['is_right']))
    rows.append((i,h0,float(a['score']),xyz,uv))
   if i%(skip*240)==0:print('searched',i,n,int(target.sum()),'candidates',len(rows),round(time.time()-start,1),flush=True)
 src.release()
 values={key:np.array([r[j]for r in rows],dtype=t).reshape(-1,*shape)for j,(key,t,shape) in enumerate([('frame','i',()),('side','i',()),('score','f',()),('xyz','f',(21,3)),('uv','f',(21,2))])}
 np.savez_compressed(dst,**values,sampled=target,settings=json.dumps(session))
 print('RECHECKED',dst,int(target.sum()),len(rows),round(time.time()-start,1),flush=True)
if __name__=='__main__':scan(*sys.argv[1:])