"""Detect covered intervals with a visible palm on each side, even when the wrist is clipped.
Uses only the image, measured candidate arrays and motion. A proposed path is never a detection."""
from pathlib import Path
from fusion import runs,unit,norm
from joints import basis
import numpy as np,cv2,json,sys
def features(img,uv,wh):
 h,w=img.shape[:2]
 p=uv*[w,h]/wh
 size=norm(np.ptp(p,axis=0))
 s=np.array([(x,y)for x in (-1.,0.,1.)for y in (-1.,0.,1.)])
 pts=p[:,None]+np.clip(size*.03,1.5,5.5)*s
 a=np.rint(pts).astype('i')
 valid=((a>=0)&(a<[w,h])).all(2).sum(1)>4
 cols=img[a[:,:,1].clip(0,h-1),a[:,:,0].clip(0,w-1)].astype('f')
 col=np.median(cols,axis=1);texture=np.mean(norm(cols-col[:,None]),1)
 value=col.mean(1)
 return np.c_[(col-value[:,None])/(45+value[:,None]),np.log(35+value)*.28,np.log(5+texture)*.103],valid
def evaluate(src,d):
 n=len(d['valid']);sz=d['size'];fps=float(d['fps']);required=max(3,round(.1*fps))
 proof=np.zeros_like(d['score']);info=[];times={};groups=[]
 for hand in (0,1):
  ok=d['valid'][:,hand]
  for i,j in runs(~ok):
   span=(j-i)/fps
   if span>1.3 or j-i<2 or i<required or j>n-required:continue
   if d['cuts'][i-required+1:j+required].any():continue
   anchor=np.r_[i-required:i,j:j+required]
   if d['obs'][anchor,hand].mean()<.80 or not d['obs'][[i-1,j],hand].all():continue
   xy=d['uv'][anchor,hand];xyz=d['xyz'][anchor,hand]
   if not np.isfinite(xy).all():continue
   # Screen tests on fingers and centres, no individual wrist requirement.
   p=xy/sz;inside=((p>0)&(p<1.)).all(-1);coverage=inside.mean(-1)
   endpoints=[required-1,required]
   center=p[:,1:].mean(1)
   if min(coverage[endpoints])<.52 or np.median(coverage)<.58:continue
   if not ((center[endpoints]>.014)&(center[endpoints]<.986)).all():continue
   xp=xyz[:,[0,5,9,13,17]].mean(1)
   cu=norm(center[required]-center[required-1]);cx=norm(xp[required]-xp[required-1])
   if cu>.23 or cx>.237:continue
   if span>.66 and (np.min(coverage[endpoints])<.70 or cu>.114 or cx>.116):continue
   motion=np.max(norm(center[[0,-1]]-center[endpoints]))
   if motion>.106 or (span>.47 and motion>.074):continue
   # Avoid hidden identity switches when the same hand is reclassified as its opposite side.
   idx=np.r_[i-2,i-1,np.rint(np.linspace(i,j-1,min(13,j-i))).astype('i'),j,j+1]
   # The first and last two samples must be genuine observations, independent of gap length.
   c0=xy[required-1];c1=xy[required];masks=[]
   for frame in np.unique(idx):
    frac=np.clip((frame-i+1)/(j-i+1),0.,1.)
    pts=(1.-frac)*c0+frac*c1
    # When tracking fails, probe the hypothetical trajectory for a surface substitution.
    times.setdefault(int(frame),[]).append((len(groups),pts))
   groups.append((int(i),int(j),int(hand),float(cu),float(cx),float(motion),float(np.median(d['score'][anchor,hand]))))
 if not groups:return proof,info
 snapshots=[[]for _ in groups]
 cv2.setNumThreads(2)
 cap=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);last=-1
 target=np.rint(sz*min(1.,720/max(sz))).astype('i')
 for i,items in sorted(times.items()):
  if i>last+max(54,round(fps*1.1)):
   cap.set(1,int(i));last=i-1
  for _ in range(last+1,i+1):
   if not cap.grab():raise RuntimeError('cannot read boundary')
  last=i;ok,img=cap.retrieve();assert ok
  img=cv2.resize(img,tuple(target),interpolation=cv2.INTER_AREA)
  for id0,pts in items:snapshots[id0].append((i,*features(img,pts,sz)))
 cap.release()
 for number,(i,j,h,du,dx,motion,mean) in enumerate(groups):
  rows=snapshots[number];start,stop=rows[1],rows[-2]
  assert start[0]==i-1 and stop[0]==j
  support=start[2]&stop[2]
  if support.sum()<9:continue
  original=norm(start[1]-stop[1]);dif=[];texture=[]
  for t,c,valid in rows:
   if t<i or t>=j:continue
   test=valid&support
   if test.sum()<8:continue
   delta=np.minimum(norm(c-start[1]),norm(c-stop[1]))
   ratio=(delta-.038-.36*original)/(.094+original*.62)
   dif.append(float(np.mean(np.clip(ratio[test],0.,1.))))
   # A uniform patch resembling the bare background gives no confirmation
   # that another object actually occupies the missing hand's image area.
   contrast=np.exp(c[test,-1]/.103)-5.
   texture.append(float(np.mean(contrast>4.5)))
  if not dif:continue
  score=np.median(dif)*.55+.45*np.mean(np.array(dif)>.40)
  continuous=(du<.095 and dx<.115 and motion<.060 and mean>.41 and score>.37)
  clear=(score>.605 and du<.20 and dx<.19 and mean>.255)
  amount=float(np.median(texture))
  passed=bool((continuous or clear) and amount>.32)
  if passed:proof[i:j,h]=score
  info.append([int(i),int(j),int(h),round(score,3),round(mean,3),round(amount,3),passed])
 return proof,info
def main(src,folder,tag='carried'):
 folder=Path(folder);d=dict(np.load(folder/(tag+'.npz')))
 proof,info=evaluate(src,d)
 np.save(folder/'extended_test.npy',proof);(folder/'extended_test.json').write_text(json.dumps(info))
 print('BOUNDARY',folder,len(info),int((proof>0).sum()),flush=True)
if __name__=='__main__':main(*sys.argv[1:])