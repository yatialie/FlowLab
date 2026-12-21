"""Bidirectional camera-plane texture tracking at edges of sustained measured hand tracks.
A continuation changes only the rigid transform. Retain unknown gaps and never cross a cut."""
from pathlib import Path
import numpy as np,sys,json,cv2,time
from fusion import norm,unit,runs,intervals
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from follow import trace
def integrate(d,prior,raw,video):
 obs=d['obs'];ok=d['valid'];fps=float(d['fps']);size=d['size'];n=len(obs);f=float(d['focal'])
 candidates=[];window=max(2,int(.76*fps));extended=np.zeros_like(ok);confidence=d['confidence'].mean(-1)
 cv2.setNumThreads(2);cv2.setRNGSeed(237511)
 valid_before=ok.copy()
 for hand in (0,1):
  for i,j in intervals(ok[:,hand],d['cuts']):
   if j-i<max(4,round(.125*fps)):continue
   for sign,edge in ((-1,i),(1,j-1)):
    near=np.arange(edge,max(i-1,edge-max(3,round(.36*fps))) if sign>0 else min(j,edge+max(3,round(.36*fps))),-sign)
    anchors=near[obs[near,hand]&~d['abrupt'][near,hand]]
    if not len(anchors):continue
    t=anchors[0]
    if np.max(d['score'][anchors[:8],hand])<.23:continue
    end=edge;both=False
    for k in range(1,window+2):
     v=edge+sign*k
     if v<0 or v>=n or d['cuts'][max(v,v-sign)]:break
     if ok[v,hand]:both=True;break
     end=v
    if end==edge:continue
    stop=t+sign*min(abs(end-t),window)
    pts=d['uv'][t,hand];xy=pts/size
    if ((xy>=0)&(xy<1)).all(-1).sum()<8:continue
    # A rapid exit beyond the edge is not a reason to hold an arm on the screen.
    far=near[min(len(near)-1,max(abs(t-edge),round(.087*fps)))]
    delta=pts-d['uv'][far,hand]
    predict=(pts+.84*delta)/size;fraction=((predict>=0)&(predict<1.)).all(-1).mean()
    if fraction<.28:continue
    if sign*(stop-edge)<2:continue
    candidates.append((int(min(t,stop)),int(max(stop,t)),int(t),int(stop),hand,int(edge),int(sign),both))
 if not candidates:return d,[],0
 # Decode every requested frame at most once with overlapping windows.
 candidates.sort();vc=cv2.VideoCapture(str(video),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 scale0=min(.72,828/max(size));dim=np.rint(size*scale0).astype(int);scale=dim/size
 gamma=np.uint8(np.clip(255*(np.arange(256)/255.)**.62,0,255));images={};last=-1
 proposals={};probed=0
 for a,b,anchor,stop,h,edge,direction,has_end in candidates:
  if a>last+min(68,round(1.2*fps)):
   vc.set(cv2.CAP_PROP_POS_FRAMES,a);last=a-1
  images={k:p for k,p in images.items() if k>=a}
  for frame in range(last+1,b+1):
   if not vc.grab():raise RuntimeError('source changed during analysis')
   last=frame
   if frame<a:continue
   yes,img=vc.retrieve();assert yes
   images[frame]=cv2.LUT(cv2.cvtColor(cv2.resize(img,tuple(dim),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY),gamma)
  if anchor not in images:continue
  pts=d['uv'][anchor,h];shape=d['xyz'][anchor,h];middle=[0,5,9,13,17];c=shape[middle].mean(0)
  response=trace(images,anchor,stop+direction,direction,pts.astype(float)*scale,scale,window)
  probed+=1
  previous=shape.copy();last_supported=edge;group=[]
  for frame,(gain,alpha,uv,count,fraction) in response.items():
   midpoint=uv[middle].mean(0);z=c[2]/gain
   expected=(pts[middle].mean(0)-size*.5)*c[2]/f
   pos=np.r_[(midpoint-size*.5)*z/f,z]
   pos[:2]+=c[:2]-expected
   proposed=(shape-c)@Rotation.from_euler('z',alpha).as_matrix().T+pos
   if (frame-edge)*direction<=0:
    previous=d['xyz'][frame,h];continue
   change=norm(proposed[0]-previous[0])
   if change>max(.049,2.65/fps+.019) or proposed[:,2].min()<.045:break
   if ((uv>1)&(uv<size-2)).all(-1).sum()<7:break
   if ok[frame,1-h] and (norm(proposed[0]-d['xyz'][frame,1-h,0])<.052 or np.mean(norm(proposed-d['xyz'][frame,1-h]))<.068):break
   # A short occlusion can be carried by the image alone. Continuing longer
   # needs strong spatial coverage or renewed weak hand evidence.
   age=abs(frame-anchor)/fps
   reach=norm(np.ptp(uv,axis=0))
   matches=(prior['valid'][frame,h]and np.mean(norm(prior['uv'][frame,h]-uv))<.40*reach) or (raw['obs'][frame,h]and np.mean(norm(raw['uv'][frame,h]-uv))<.34*reach)
   if matches:last_supported=frame
   if age>.24 and (count<9 or fraction<.66) and not matches:break
   if age>.38 and (count<15 or fraction<.72)and abs(last_supported-frame)>.135*fps:break
   if age>.53 and abs(last_supported-frame)>.19*fps and not has_end:break
   if has_end and frame==stop and 0<=stop+direction<n and ok[stop+direction,h] and norm(proposed[0]-d['xyz'][stop+direction,h,0])>.085:break
   vote=float(min(count/28,1)*fraction+.55*matches-age*.68)
   if vote<-.05:break
   group.append((frame,h,proposed,uv,vote,anchor,count));previous=proposed
  if len(group)<2:continue
  for f0,h0,z,x,score,start,num in group:
   proposals.setdefault((f0,h0),[]).append((score,z,x,start,num))
 vc.release()
 results=[]
 for (i,h),opts in sorted(proposals.items()):
  if valid_before[i,h]:continue
  opts.sort(key=lambda x:-x[0]);wt,X,U,start,num=opts[0]
  if len(opts)>1 and norm(X[0]-opts[1][1][0])>.067 and abs(wt-opts[1][0])<.31:continue
  if ok[i,1-h] and norm(d['xyz'][i,1-h,0]-X[0])<.051:continue
  if ok[i-1,h]and i>0 and not d['cuts'][i] and norm(X[0]-d['xyz'][i-1,h,0])>max(.064,3.06/fps+.01):continue
  if i+1<n and ok[i+1,h] and not d['cuts'][i+1] and norm(X[0]-d['xyz'][i+1,h,0])>max(.064,3.06/fps+.01):continue
  extended[i,h]=True;ok[i,h]=True;d['xyz'][i,h]=X;d['uv'][i,h]=U
  results.append([int(i),int(h),int(start),int(num),round(wt,4)])
 # Retain only extensions connected to a previously accepted pose.
 for h in (0,1):
  for a,b in intervals(ok[:,h],d['cuts']):
   if not valid_before[a:b,h].any():ok[a:b,h]=False;extended[a:b,h]=False
 for k in ('xyz','uv'):d[k][~ok]=np.nan
 d['optical_extension']=d.get('optical_extension',np.zeros_like(ok))|extended;d['carried']=extended
 d['interpolated'][extended]=True;d['risk'][extended]=1.;d['score'][extended]=0.;d['source'][extended]=0
 d['confidence'][extended]=0;d['suppressed'][extended]=False;d['touch'][extended]=np.nan;d['fingers'][extended]=np.nan
 assert not np.any(extended&obs)
 return d,[e for e in results if extended[e[0],e[1]]],probed
def main(video,folder,key='joined',out='carried'):
 folder=Path(folder);t=time.time();src=folder/(key+'.npz')
 d=dict(np.load(src));prior=dict(np.load(folder/'prior.npz'));raw=dict(np.load(folder/'raw.npz'))
 d,log,n=integrate(d,prior,raw,video)
 np.savez(folder/(out+'.npz'),**d)
 (folder/(out+'.json')).write_text(json.dumps(dict(number=n,points=log,policy='textured image motion only, no new measured fingers')))
 print('TEXTURE',folder,len(log),'from',n,'anchors',d['valid'].sum(0),round(time.time()-t,1),flush=True)
if __name__=='__main__':main(*sys.argv[1:])