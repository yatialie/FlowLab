"""Detect *new* occluding image surfaces which enter a tracked hand region.
Only images, accepted motion and confidence are read. No test mask, title, timestamps or count table.
"""
from pathlib import Path
import numpy as np,sys,cv2,json,time
from record import sha
from fusion import norm,intervals,runs
from bridge8 import angle,fill
from joints import basis
def image_bank(video,root):
 source=Path(video);root=Path(root)
 sig=sha(source);file=root/'tiles.npz'
 if file.exists():
  a=dict(np.load(file))
  if str(a['digest'])==sig:return a['appearance']
 cap=cv2.VideoCapture(str(source),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);cv2.setNumThreads(2)
 n=int(cap.get(7));y=np.empty((n,18,32,4),'u1');t=time.time()
 for i in range(n):
  ok,img=cap.read()
  if not ok:raise RuntimeError('missing video data')
  w=cv2.resize(img,(384,216),interpolation=cv2.INTER_LINEAR)
  small=cv2.resize(w,(32,18),interpolation=cv2.INTER_AREA)
  l=cv2.cvtColor(w,cv2.COLOR_BGR2GRAY);delta=cv2.absdiff(l,cv2.blur(l,(5,5)))
  texture=cv2.resize(delta.astype('f'),(32,18),interpolation=cv2.INTER_AREA)
  y[i,:,:,:3]=small;y[i,:,:,3]=np.rint(10*texture).clip(0,255)
  if i%3000==0:print('PATCHES',i,n,round(time.time()-t,1),flush=True)
 cap.release();np.savez_compressed(file,appearance=y,digest=sig)
 return y
def gap_observations(d):
 z=d['valid'];hits=d['obs'];n=len(z);fps=float(d['fps']);wh=d['size'];u=d['uv']/wh
 # Take clean anchors *outside* the gap, even if earlier tracking held the last pose by flow.
 for h in range(2):
  for a,b in runs(~z[:,h]):
   if a<2 or b>=n-2 or b-a>round(1.62*fps) or b-a<max(2,.15*fps) or d['cuts'][a:b+1].any():continue
   span=(b-a)/fps
   start=a-1;end=b
   def side(i,sign):
    take=[]
    while 0<=i<n and z[i,h] and len(take)<max(5,int(round(.27*fps))):
     if take and d['cuts'][max(i,i-sign)]:break
     take.append(i);i+=sign
    return np.array(take,dtype=int)
   l=side(start,-1);r=side(end,1)
   minimum=max(2,round(.08*fps))
   if min(len(l),len(r))<minimum or min(hits[l,h].sum(),hits[r,h].sum())<minimum:continue
   endpoints=u[[start,end],h];visible=((endpoints>=0)&(endpoints<1)).all(-1)
   if visible.sum(1).min()<6:continue
   centre=np.stack([p[v].mean(0)for p,v in zip(endpoints,visible)])
   if norm(centre[0]-centre[1])>min(.42,.17+span*.36):continue
   score=np.array([np.median(d['score'][s[hits[s,h]],h]) for s in (l,r)])
   if min(score)<.16 or score.mean()<.35:continue
   z0=d['xyz'][[start,end],h,0]
   if norm(z0[0]-z0[1])>.38 or abs(z0[0,2]-z0[1,2])>.33:continue
   # A tracked palm leaving the screen in both directions gives weak evidence.
   shift=np.array([endpoints[k].mean(0)-u[s[-1],h].mean(0)for k,s in enumerate((l,r))])
   follow=centre+.8*shift
   if (((follow<-.05)|(follow>1.05)).any(-1)).all():continue
   if norm(shift).min()>.23:continue
   yield h,int(a),int(b),centre,l,r,score
def descriptor(t):
 rgb=t[...,:3].astype('f')
 mid=rgb.mean(-1);chroma=(rgb-mid[...,None])/(55.+mid[...,None])
 text=np.log1p(t[...,3:4]*.1)*.084
 return np.concatenate((chroma,np.log(42.+mid[...,None])*.25,text),-1)
def assess(img,d):
 proof=np.zeros_like(d['score']);notes=[]
 for h,a,b,centre,l,r,confidence in gap_observations(d):
  # Look in a region around the hand. A large object in front of the hand alters its neighbours too.
  ids=np.arange(a,b);alpha=(ids-a+1)/(b-a+1)
  axis=centre[0][None,:]*(1.-alpha[:,None])+centre[1][None,:]*alpha[:,None]
  pattern=np.array([[x,y]for x in range(-4,5)for y in range(-3,4)],int)
  def window(indices,center):
   pos=np.int32(center[:,None]*[32,18])+pattern
   xx=pos[...,0].clip(0,31);yy=pos[...,1].clip(0,17)
   return img[indices[:,None],yy,xx]
  sub=window(ids,axis)
  ref0=np.median(descriptor(window(l,np.repeat(centre[0,None],len(l),0))),0)
  ref1=np.median(descriptor(window(r,np.repeat(centre[1,None],len(r),0))),0)
  col=descriptor(sub);mid=np.median(col,1)
  # Broad, sustained appearance replacement and appreciable new texture. A featureless background is not an occluder.
  delta0=norm(col-ref0);delta1=norm(col-ref1)
  dist0=np.median(delta0,1);dist1=np.median(delta1,1)
  texture=np.median(sub[:,:,3],1)/10.
  flat=np.median(norm(col-mid[:,None]),axis=1)
  near=np.mean((delta0>.108)&(delta1>.108),axis=1)
  concentrated=flat<.105
  changed=(np.minimum(dist0,dist1)>.13)&(near>.53)&(texture>2.35)&concentrated
  cover=float(changed.mean())
  longest=max([j-i for i,j in runs(changed)]+[0])
  n=b-a;share=longest/n
  order=.0
  if np.any(changed):
   # The changed surface should be more spatially coherent than the previous scene.
   refnoise=.5*(np.median(norm(ref0-np.median(ref0,0)))+np.median(norm(ref1-np.median(ref1,0))))
   order=float(np.median(flat[changed])/max(.006,refnoise))
  stable=share>=.28 and cover>=.33 and longest>=max(2,int(round(.086*float(d['fps'])))) and order<.8
  # Avoid reappearing through a cut or implausible hand rotation.
  rotated=np.degrees(angle(*basis(d['xyz'][[a-1,b]])[:,h]))
  strong=bool(stable and np.isfinite(rotated) and rotated<104.)
  if strong:proof[a:b,h]=cover
  notes.append([h,a,b,round(cover,3),round(share,3),round(order,3),round(float(rotated),2),strong])
 return proof,notes
def gather(video,root):
 root=Path(root);d=dict(np.load(root/'carried.npz'));patches=image_bank(video,root)
 proof,notes=assess(patches,d)
 np.save(root/'replacement.npy',proof)
 (root/'replacement.json').write_text(json.dumps(notes))
 print('SURFACE',len(notes),sum(s[-1]for s in notes),int((proof>0).sum()),flush=True)
if __name__=='__main__':gather(*sys.argv[1:])