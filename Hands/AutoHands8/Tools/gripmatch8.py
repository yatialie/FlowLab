"""Find recurring hand appearances inside a single continuous point-of-view recording.
Inputs are estimated wrist/palm/finger projections, FAH proposals and the original pixels.
Accepting the match only licenses a rigid hypothesis, never a new measurement of a joint.
"""
from pathlib import Path
import numpy as np,cv2,time,json,sys
from record import ROOT as R,sha
from fusion import runs,norm,intervals
from bridge8 import angle
from joints import basis
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
def cache(video,root,store=True,hz=10):
 root=Path(root);key=sha(Path(video))
 q=np.load(root/'observations.npz');fps=float(q['fps']);wh=q['size'];n=len(q['valid'])
 step=max(1,int(round(fps/hz)));out=root/'align_bank.npy'
 size=np.maximum(1,np.rint(wh*min(1.,352./max(wh))).astype(int))
 shape=((n+step-1)//step,size[1],size[0],3)
 info=dict(video=key,height=int(size[1]),width=int(size[0]),step=step,count=int(shape[0]),version=1)
 check=root/'align_info.json'
 if store and check.exists() and out.exists() and json.loads(check.read_text())==info:
  return np.load(out,mmap_mode='r'),step
 if store:
  newfile=out.with_suffix('.working.npy')
  data=np.lib.format.open_memmap(newfile,mode='w+',dtype='u1',shape=shape)
 else:data=np.empty(shape,'u1')
 cap=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);cv2.setNumThreads(1);start=time.time()
 for i in range(n):
  if not cap.grab():raise RuntimeError(i)
  if i%step:continue
  ok,im=cap.retrieve()
  if not ok:raise RuntimeError(i)
  thumb=cv2.resize(im,tuple(size),interpolation=cv2.INTER_AREA)
  data[i//step]=cv2.cvtColor(thumb,cv2.COLOR_BGR2YCrCb)
  if i%3000==0:print('THUMBNAILS',i,n,round(time.time()-start,2),flush=True)
 cap.release()
 if store:
  data.flush();del data
  newfile.replace(out);check.write_text(json.dumps(info))
  data=np.load(out,mmap_mode='r')
 return data,step
def contains(x,wh):return ((x>=0)&(x<wh)).all(-1)
def gradient(y):
 im=y[...,0]
 return cv2.Sobel(im,cv2.CV_32F,1,0),cv2.Sobel(im,cv2.CV_32F,0,1)
def anchor(img,u):
 H,W=img.shape[:2];inside=contains(u,[W,H])
 if inside.sum()<7:return
 pts=u[inside];span=norm(np.ptp(pts,axis=0))
 if span<.052*W or span>W*.78:return
 z=.135*span
 lt=np.floor(np.maximum(pts.min(0)-z,0)).astype('i')
 rb=np.ceil(np.minimum(pts.max(0)+z,[W,H])).astype('i')
 if min(rb-lt)<11:return
 a,b=lt;x,y=rb
 clip=img[b:y,a:x]
 mask=np.zeros(clip.shape[:2],np.uint8)
 cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(u-lt).astype('i')),255)
 mask=cv2.dilate(mask,None,iterations=int(max(2,span*.079)))>0
 if mask.sum()<97:return
 var1=float(clip[...,0][mask].std())
 if var1<5.:return
 gx,gy=gradient(clip)
 w0=np.sqrt(gx*gx+gy*gy)
 if (w0[mask]>11).sum()<50:return
 cells=np.floor((np.argwhere(mask)+.5)/np.array(mask.shape)*4).astype(int)
 ids=cells[:,0]*4+cells[:,1]
 return dict(lt=lt,rb=rb,span=span,clip=clip,mask=mask,gx=gx[mask],gy=gy[mask],mag=w0[mask],pix=clip[mask].astype('f'),ids=ids)
def align(ref,img,center=None,wide=False):
 a,b=ref['lt'];x,y=ref['rb'];H,W=img.shape[:2]
 r=ref['span'];margin=int(min(W*.2,max(.05*W,.53*r))*(1.32 if wide else 1.))
 centre=np.zeros(2,'i')if center is None else np.rint(center).astype('i')
 L,T=np.maximum(0,ref['lt']+centre-margin)
 R0,B=np.minimum([W,H],ref['rb']+centre+margin)
 if R0-L<x-a or B-T<y-b:return
 left=ref['clip'];win=img[T:B,L:R0]
 # Find a rigid displacement, then independently verify the silhouette, gradients,
 # distributed cells and the chromatic residual specifically at the hand.
 match=cv2.matchTemplate(win[...,0],left[...,0],cv2.TM_CCOEFF_NORMED)
 _,peak,_,(j,i)=cv2.minMaxLoc(match)
 if peak<.51:return
 crop=win[i:i+y-b,j:j+x-a]
 mask=ref['mask'];rg=crop[mask].astype('f');origin=ref['pix']
 lo=origin[:,0];curr=rg[:,0]
 diff=curr-curr.mean();other=lo-lo.mean()
 lum=float(np.dot(diff,other)/max(1,np.sqrt(np.sum(diff**2)*np.sum(other**2))))
 if lum<.56:return
 g=gradient(crop)
 p,q=g[0][mask],g[1][mask]
 mag=np.sqrt(p*p+q*q)
 tx=ref['mag']
 dot=(p*ref['gx']+q*ref['gy'])/(8.+mag*tx)
 weight=np.sqrt(tx*mag).clip(0,50)
 matchgrad=float(np.dot(dot,weight)/(1.+weight.sum()))
 rich=(tx>10)&(mag>7)
 cover=float(np.mean(rich&(dot>.64)))
 # Strong evidence spread over the hand, rather than a single corner of the background.
 cnt=np.bincount(ref['ids'],weights=(rich&(dot>.57)).astype(float),minlength=16)
 total=np.bincount(ref['ids'],weights=(tx>10).astype(float),minlength=16)
 seen=int(((cnt>3)&(cnt>.33*total)).sum())
 labs=rg[:,1:]-origin[:,1:]
 chroma=float(np.median(norm(labs)))
 color=float(np.mean(norm(labs)<11))
 ldiff=float(abs(np.median(curr)-np.median(lo)))
 ratio=float(curr.std()/max(1.,lo.std()))
 move=np.array([L+j-a,T+i-b])
 good=(peak>.69 and lum>.70 and matchgrad>.34 and cover>.094 and color>.62 and chroma<10 and seen>=5 and ldiff<46 and .49<ratio<1.89)
 high=(good and matchgrad>.52 and min(peak,lum)>.805 and color>.75 and seen>=7)
 metric=.4*max(0,lum)+.35*matchgrad+.15*color+.10*min(1.,seen/10.)
 return dict(dx=int(move[0]),dy=int(move[1]),a=round(peak,3),b=round(lum,3),g=round(matchgrad,3),fg=round(cover,3),area=seen,color=round(color,3),median=round(chroma,2),brightness=round(ldiff,2),contrast=round(ratio,2),good=bool(good),high=bool(high),score=round(float(metric),4))
def available(d,step):
 valid=d['valid'];cuts=d['cuts'];obs=d['obs'];n=len(obs);fps=float(d['fps']);wh=d['size'];seq=np.cumsum(cuts)
 active=obs&(d['score']>.24)
 visible=contains(d['uv'],wh)
 active&=(visible.sum(2)>=7)
 density=gaussian_filter1d(active.astype(float),max(1.,.098*fps),axis=0)
 # Eligible source poses must exist independently and have local support.
 active&=(density>.365)
 side=round(.58*fps);window=max(2,round(fps*1.1))
 for h in [0,1]:
  for lo,hi in intervals(~valid[:,h],cuts):
   if hi-lo<max(2,step-1):continue
   # Search both sides. The anchor must be wholly inside a single established track.
   for start,sign in [(lo-1,1),(hi,-1)]:
    if start<0 or start>=n or not valid[start,h]or seq[start]!=seq[lo]:continue
    ids=np.arange(start,start-side*sign,-sign);ids=ids[(ids>=0)&(ids<n)]
    permitted=np.logical_and.accumulate(valid[ids,h]&(seq[ids]==seq[lo]))
    ids=ids[permitted&active[ids,h]&(ids%step==0)]
    if not len(ids):continue
    test=np.arange((lo+step-1)//step*step,hi,step)[::sign]
    test=test[abs(test-start)<max(3*step,round(3.1*fps))]
    if not len(test):continue
    yield h,lo,hi,sign,ids[:3],test
def search(d,bank,step):
 wh=np.array([bank.shape[2],bank.shape[1]]); scale=wh/d['size']
 proposals=[];n=len(d['valid']);start=time.time();k=0
 for h,a,b,sign,ids,targets in available(d,step):
  k+=1
  if k%200==0:print('ALIGN',k,len(proposals),round(time.time()-start,1),flush=True)
  options=[]
  for refid in ids:
   u=d['uv'][refid,h]*scale
   patch=anchor(bank[refid//step],u)
   if patch is None:continue
   offset=np.zeros(2);predictions=[];skipped=0
   for m,i in enumerate(targets):
    res=align(patch,bank[i//step],offset)
    if res is None or not res['good']:
     skipped+=1
     if skipped>1:break
     continue
    delta=np.array([res['dx'],res['dy']])
    if norm(delta-offset)>.55*patch['span']+.033*wh[0]or norm(delta)>.245*wh[0]:break
    if d['valid'][i,1-h]:
     competitor=d['uv'][i,1-h]*scale
     other=norm(np.ptp(competitor,axis=0))
     same=norm((u+delta).mean(0)-competitor.mean(0))<.46*(patch['span']+other)*.5
     if same:break
    skipped=0;offset=delta
    predictions.append(dict(frame=int(i),**res))
   if not predictions:continue
   good=sum(u0['high']for u0 in predictions)
   rank=np.sum([r['score'] for r in predictions])*(1.+.14*good)
   options.append((rank,int(refid),predictions))
  if not options:continue
  _,refid,rows=max(options,key=lambda x:x[0])
  proposals.append(dict(hand=int(h),begin=int(a),end=int(b),direction=int(sign),ref=refid,rows=rows))
 return proposals
def test(video,root):
 root=Path(root);src=root/('Screened' if (root/'screening-applied.txt').is_file()else 'Calibrated')/'fusion.npz'
 d=dict(np.load(src))
 bank,step=cache(video,root,True)
 ps=search(d,bank,step)
 (root/'align.json').write_text(json.dumps(dict(source=sha(src),step=step,scale=[bank.shape[2],bank.shape[1]],estimates=ps),indent=1))
 print('TEMPLATES',root,len(ps),sum(len(x['rows'])for x in ps),sum(len(x['rows'])>1 for x in ps),flush=True)
if __name__=='__main__':test(*sys.argv[1:])
