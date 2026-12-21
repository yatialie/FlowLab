"""Optional second-stage duplicate check. Motion-only data in, binary trust decision out.
Protect both established tracks. Only withhold an added episode if its projected support is
mostly already explained by the other established hand. Do not move, edit or relabel landmarks.
"""
from pathlib import Path
from fusion import norm,runs,intervals,unit
import numpy as np,sys,json,cv2
from record import sha
def conflict(left,right,wh):
 # Distance to the projected skeleton is invariant to a flipped anatomical label.
 inside=lambda y:((y>=0)&(y<wh)).all(-1)
 p1=inside(left);p2=inside(right)
 if p1.sum()<4 or p2.sum()<5:return (False,0.,0.,1.)
 extent0=norm(np.ptp(left[p1],axis=0));extent1=norm(np.ptp(right[p2],axis=0))
 if min(extent0,extent1)<.027*max(wh):return (False,0.,0.,1.)
 cen=norm(left[p1].mean(0)-right[p2].mean(0))
 scale=.5*(extent0+extent1)
 if cen>.64*scale:return (False,0.,0.,float(cen/scale))
 p0=np.r_[0,0,1,2,3,0,5,6,7,0,9,10,11,0,13,14,15,0,17,18,19]
 b=right;neighbours=np.concatenate([b,b[p0]*.5+b*.5,b[p0]*.25+b*.75,b[p0]*.75+b*.25],axis=0)
 distance=norm(left[:,None]-neighbours[None]).min(-1)
 # A palm is filled. Use its convex area to avoid treating its blank interior as a new hand.
 palm=np.float32(right[[0,1,5,9,13,17]]);hull=cv2.convexHull(palm)
 occupied=np.asarray([cv2.pointPolygonTest(hull,tuple(q.astype('f')),True)>=0 for q in left])
 width=np.clip(.156*extent1,wh[0]*.012,wh[0]*.062)
 found=(distance<=width)|occupied
 fraction=found[p1].mean()
 tips=(~found[4::4]&p1[4::4]).sum()
 trans=cen/scale
 decision=(fraction>=.65 and trans<.49 and tips<3)
 return bool(decision),float(fraction),float(tips),float(trans)
def evaluate(d,original):
 ref=original['valid'];ok=d['valid'];fps=float(d['fps']);wh=d['size'];n=len(ok)
 extended=ok&~ref
 source=d['supplemental']|d['recovered_gap']
 remove=np.zeros_like(ok);info=[]
 for side in [0,1]:
  for lo,hi in intervals(extended[:,side],d['cuts']):
   if not source[lo:hi,side].any():continue
   if (ref[lo:hi,1-side]&ok[lo:hi,1-side]).mean()<.72:continue
   contacts=[]
   for i in range(lo,hi):
    if not ref[i,1-side]:continue
    contacts.append(conflict(d['uv'][i,side],d['uv'][i,1-side],wh))
   if not contacts:continue
   flags,fraction,tips,ratio=np.asarray(contacts).T
   # A short real overlap between two independent tracks is not a duplicate.
   confirmed=flags.mean()>=.55 and np.median(fraction)>=.65
   context=round(.14*fps)
   left=ref[max(0,lo-context):lo,side];right=ref[hi:min(hi+context,n),side]
   # During a single established grasp preserve short connections through self-occlusion.
   bracket=bool(len(left) and len(right) and left[-1] and right[0]and min(left.mean(),right.mean())>.53)
   drop=bool(confirmed and not(bracket and hi-lo<.235*fps))
   if drop:remove[lo:hi,side]=True
   info.append(dict(hand=int(side),first=int(lo),end=int(hi),duplicate=drop,supportOverlap=round(float(np.median(fraction)),3),consistentFrames=round(float(flags.mean()),3),distinctTips=round(float(np.median(tips)),2),relativeCentreDistance=round(float(np.median(ratio)),3),bracket=bracket))
 assert not np.any(remove&ref)
 return remove,info
def inspect(root):
 root=Path(root)
 d=dict(np.load(root/'Calibrated/fusion.npz'));base=dict(np.load(root/'observations.npz'))
 removed,info=evaluate(d,base);dest=root/'Candidate';dest.mkdir(exist_ok=True)
 new=dict(valid=d['valid']&~removed,obs=d['obs']&~removed,fps=d['fps'],removed=removed)
 np.savez_compressed(dest/'decision.npz',**new)
 stats=dict(detector='identity8',script=sha(Path(__file__)),input=sha(root/'Calibrated/fusion.npz'),original=sha(root/'observations.npz'),changed=int(removed.sum()),cases=info)
 (dest/'report.json').write_text(json.dumps(stats,indent=2))
 print('EXCLUSIVE SUPPORT',root.name,int(removed.sum()),sum(r['duplicate']for r in info),'episodes out of',len(info),flush=True)
if __name__=='__main__':
 for folder in sys.argv[1:]:inspect(Path(folder))