"""Collect automatically labelled local calibration examples from independent UE renders."""
from detect import *
from efficient import release_duplicate
def generate(tag):
 root=ROOT/'Tune';folder=root/tag
 imgdir=root/'Images'/tag
 a=np.load(folder/'delivery.npz');cuts=a['cuts'];n=len(cuts);w,h=a['size']
 print('SYNTHETIC VIDEO OBSERVATIONS',tag,n,flush=True)
 xyz=np.full((n,2,21,3),np.nan,'f');uv=xyz[...,:2].copy();visible=np.full((n,2,21),.55,'f')
 scores=np.zeros((n,2),'f');focal=np.zeros(n,'f');measured=np.zeros((n,2),bool)
 rng=np.random.default_rng(81951);cv2.setNumThreads(2)
 m=fah.load('fah',mode='video',device='cuda',fps=30,contact=True,mesh='none',side_track=True,edge_track=True,refiner_fill_guard=True,vd_low=.01,vd_hits=2,vd_relax=.1,vd_weak=.3,vd_low_sep=1.5,vd_min_px=24)
 release_duplicate(m,torch);m.reset()
 def clean(x):
  return np.asarray(x.detach().cpu().numpy()if torch.is_tensor(x)else x)
 start=time.time()
 with torch.inference_mode():
  for i in range(n):
   if not i or cuts[i]:
    m.reset();fov=float(rng.uniform(50.,112.))
    fx=.5*w/np.tan(np.deg2rad(.5*fov));K=np.array([[fx,0.,.5*w],[0.,fx,.5*h],[0.,0.,1.]],np.float32)
    gain=float(rng.uniform(.67,1.38));tone=float(rng.uniform(-14.,12.));flip=bool(rng.uniform()<.45)
    blur=int(rng.choice([1,1,1,3,5]));gamma=float(rng.uniform(.8,1.35))
    map0=np.uint8(np.clip(255*gain*(np.arange(256)/255)**gamma+tone,0,255))
   focal[i]=fx
   target=imgdir/('%06d.jpg'%i);im=None
   for retry in range(280):
    if target.exists()and target.stat().st_size>15000:im=cv2.imread(str(target))
    if im is not None:break
    time.sleep(.2)
   if im is None:raise RuntimeError(str(target))
   im=cv2.LUT(im,map0)
   if blur>1:im=cv2.GaussianBlur(im,(blur,blur),.95)
   if flip:im=cv2.flip(im,1)
   for q in m(im,K=K.copy()):
    s=int(bool(q['is_right']))^int(flip)
    if scores[i,s]>=float(q['score']):continue
    x=clean(q['joints3d']).reshape(21,3).copy();y=clean(q['joints2d']).reshape(21,2).copy()
    if not np.isfinite(x).all() or not np.isfinite(y).all():continue
    if 'surface_visible' in q and 'surface3d_head' in q:
     vs=clean(q['surface_visible']).reshape(-1);u=clean(q['surface3d_head']).reshape(-1,3)
     joint=clean(q.get('joints3d_head',x)).reshape(-1,3)
     if len(vs)==len(u) and len(vs)>=12 and len(joint)==21:
      dist=np.sum((joint[:,None]-u[None])**2,-1)
      visible[i,s]=vs[np.argpartition(dist,11,axis=1)[:,:12]].mean(-1)
    if flip:x[:,0]*=-1;y[:,0]=w-1-y[:,0]
    xyz[i,s]=x;uv[i,s]=y;scores[i,s]=float(q['score']);measured[i,s]='contact_fingers'in q
   if i%250==0:print('positions',i,n,measured.sum(0),'s',round(time.time()-start,2),flush=True)
   if i+1 in (3000,6600,n):
    np.savez(folder/('inputs'+str(i+1)+'.npz'),xyz=xyz,uv=uv,score=scores,measured=measured,visibility=visible,focal=focal,size=a['size'])
 print('DONE',measured.sum(0),time.time()-start,flush=True)
if __name__=='__main__':generate(sys.argv[1])