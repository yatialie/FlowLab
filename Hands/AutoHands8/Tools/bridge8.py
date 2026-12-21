"""Occlusion-aware pose transport. Operates on RGB-derived arrays only.
Replace a short, internally inconsistent estimate in palm-local coordinates, not in screen coordinates.
All replaced observations remain separate from true per-frame detections in exports.
"""
from pathlib import Path
import numpy as np,sys,shutil,json,os
from scipy.ndimage import gaussian_filter1d,maximum_filter1d,binary_closing
from scipy.spatial.transform import Rotation as Rot,Slerp
from fusion import norm,project,unit,intervals,runs
from skeleton import bones,rebuild,basis
from reconstruct import hermite,limit
from stages import R
def angle(A,B):
 return np.arccos(np.clip(((A*B).sum((-1,-2))-1)*.5,-1.,1.))
def blend_rot(a,b,t,side):
 signs=np.array([-1.,1.,1.])if side==0 else np.ones(3)
 left=Rot.from_matrix(a*signs);right=Rot.from_matrix(b*signs)
 return (left*Rot.from_rotvec((left.inv()*right).as_rotvec()*t[...,None])).as_matrix()*signs
def fill(d,h,a,b,w,flag,reason,trust):
 """Interpolate between two reliable guards. An uncertain wrist can use an image observation while its fingers borrow a prior."""
 if b<=a:return False
 l=a-1;r=b;fps=float(d['fps']);span=(b-a)/fps
 ok=d['valid'];seen=d['obs'];cuts=d['cuts'];x=d['xyz'];u=d['uv'];sz=d['size'];fo=float(d['focal'])
 if l<0 or r>=len(x) or cuts[a:r+1].any() or not(ok[l,h] and ok[r,h]):return False
 endpoints=x[[l,r],h];pix=u[[l,r],h]
 if not(np.isfinite(endpoints).all()and np.isfinite(pix).all()):return False
 alpha=np.arange(1,r-l,dtype=float)/(r-l);n=len(alpha)
 base=basis(x[[l,r]])[:,h]
 diff=norm(endpoints[0,0]-endpoints[1,0]);size=norm(pix[0,0]-pix[1,0])/sz[0]
 degrees=np.rad2deg(angle(*base))
 if not np.isfinite(degrees) or degrees>min(116.,41.+span*480.) or size>min(.38,.075+1.5*span) or diff>min(.39,.092+1.95*span):return False
 p=(endpoints-endpoints[:,:1])@base
 if norm(p[0,4::4]-p[1,4::4]).mean()>.098:return False
 missing=~ok[a:b,h]
 if missing.any():
  q=pix/sz;inside=((q>0)&(q<1)).all(-1)
  if span>1.24 or inside.mean(-1).min()<(.23 if span<.22 else .53):return False
  certified=flag=='palm'
  if not certified and span>.46 and (size>.205 or diff>.25 or degrees>61 or not np.all(inside[:,0])):return False
  if not certified and span>.78 and (size>.094 or diff>.125 or degrees>32 or inside.mean(-1).min()<.85):return False
  if not certified and span>.2 and ((q[:,0]<-.08)|(q[:,0]>1.08)).any():return False
  if not certified and (q[:,0,1]>.92).any() and span>.18:return False
  if min(float(trust[l,h]),float(trust[r,h]))<.048 and span>.22:return False
  # Respect true departures. Reject a hand approaching a border and coming back.
  left=max(0,l-max(2,round(.11*fps)));right=min(len(x)-1,r+max(2,round(.11*fps)))
  if not certified and span>.19 and l>left and r<right:
   if not (ok[left:l+1,h].all() and ok[r:right+1,h].all()):return False
   beyond0=(2.35*pix[0]-1.35*u[left,h])/sz;beyond1=(2.35*pix[1]-1.35*u[right,h])/sz
   if min(((beyond0>=0)&(beyond0<=1)).all(-1).mean(),((beyond1>=0)&(beyond1<=1)).all(-1).mean())<.56:return False
 if flag=='appear' and span>.95:return False
 # Estimate limited boundary velocity; avoid reverse travel and long extrapolations.
 k=max(2,round(.085*fps));pre=l;post=r
 while pre>0 and l-pre<k and ok[pre-1,h] and not cuts[pre] and seen[pre-1,h]:pre-=1
 while post<len(x)-1 and post-r<k and ok[post+1,h] and not cuts[post+1] and seen[post+1,h]:post+=1
 v=endpoints[1,0]-endpoints[0,0]
 v0=(endpoints[0,0]-x[pre,h,0])*(r-l)/max(1,l-pre) if pre!=l else v
 v1=(x[post,h,0]-endpoints[1,0])*(r-l)/max(1,post-r) if post!=r else v
 rate=.48 if span<.36 else .28
 t=alpha;tmp=hermite(endpoints[0,0],endpoints[1,0],v*(1-rate)+rate*limit(v0,diff*1.6+.015),v*(1-rate)+rate*limit(v1,diff*1.6+.015),t)
 # Interpolate shortest-arc finger rays, then enforce the original median phalanx length.
 B=blend_rot(base[0],base[1],alpha,h)
 bt=bones(p);u0=unit(bt[0]);u1=unit(bt[1]);f=alpha[:,None,None,None]
 q=unit((1-f)*u0+f*u1)*((1.-f)*norm(bt[0])[...,None]+f*norm(bt[1])[...,None])
 pts=rebuild(q,np.zeros((n,3)))@B.transpose(0,2,1)+tmp[:,None]
 if not np.isfinite(pts).all() or pts[...,2].min()<.04:return False
 cu=project(pts,fo,sz)
 offset=pix-project(endpoints,fo,sz);a2=t[:,None,None];cu+=(1-a2)*offset[0]+a2*offset[1]
 if missing.any() and ((cu>=0)&(cu<sz)).all(-1).mean(-1).min()<.18:return False
 section=np.s_[a:b,h]
 wx=np.broadcast_to(np.asarray(w,float),len(alpha)).copy();wx[missing]=1.
 if np.all(wx>=.999):
  out=pts;target=cu
 else:
  original=np.where(missing[:,None,None],pts,x[section])
  originaluv=np.where(missing[:,None,None],cu,u[section])
  localB=basis(np.repeat(original[:,None],2,axis=1))[:,h]
  before=bones((original-original[:,:1])@localB)
  after=bones((pts-pts[:,:1])@B)
  z=wx[:,None,None,None];q=unit((1-z)*unit(before)+z*unit(after))*((1-z)*norm(before)[...,None]+z*norm(after)[...,None])
  roll=blend_rot(localB,B,wx,h)
  root=original[:,0]+(tmp-original[:,0])*wx[:,None]
  out=rebuild(q,np.zeros_like(tmp))@roll.transpose(0,2,1)+root[:,None]
  target=originaluv+(cu-originaluv)*wx[:,None,None]
 if not np.isfinite(out).all():return False
 x[section]=out;u[section]=target
 change=wx>=.55;sel=np.arange(a,b)[change]
 d['temporal_refit'][section]=np.maximum(d['temporal_refit'][section],wx)
 d['borrowed'][sel,h]=True;seen[sel,h]=False;d['source'][sel,h]=0
 d['touch'][sel,h]=np.nan;d['fingers'][sel,h]=np.nan;d['score'][sel,h]=0.
 d['valid'][section]=True;d['interpolated'][sel,h]=True
 d['risk'][sel,h]=1.;d['confidence'][section]*=(1.-wx[:,None])
 if 'suppressed' in d:d['suppressed'][sel,h]=False
 if 'optical_extension'in d:d['optical_extension'][sel,h]=False
 reason.append((int(h),int(a),int(b),flag,int(change.sum()),int(missing.sum()),round(float(diff),4)))
 return True
def restore(d,ev,extended=True):
 n=len(d['valid']);fps=float(d['fps']);trust=d['confidence'].mean(-1)
 d['temporal_refit']=np.zeros_like(d['score']);d['borrowed']=np.zeros_like(d['obs']);d['before_evidence']=d['obs'].copy()
 novel=ev['novelty'];pulse=ev['pulse'];palm=ev['palm']
 d['appearance_change']=novel;record=[]
 if extended:
  for h in (0,1):
   for i,j in runs(~d['valid'][:,h]):
    if i<2 or j>=n-1 or j-i>1.24*fps or d['cuts'][i:j+1].any():continue
    if not (d['obs'][i-2:i,h].all() and d['obs'][j:j+2,h].all()):continue
    # Long gaps require positive evidence that a hand could remain in view.
    witnessed=('boundary' in ev and ev['boundary'][i,h]>.0)
    if not witnessed and j-i>.42*fps and not (np.mean(novel[i:j,h])>.1 or np.any(d.get('suppressed',d['obs'])[i:j,h]) or d['valid'][i:j,1-h].mean()>.7):continue
    fill(d,h,i,j,1.,'palm' if witnessed else 'gap',record,trust)
 for h in (0,1):
  for st,en in intervals(d['valid'][:,h],d['cuts']):
   if en-st<6:continue
   sl=np.s_[st:en,h];k=novel[sl];q=trust[sl];p=palm[sl];r=pulse[sl]
   sig=.70*k+.30*p
   # Persistent changes of surface and a weak 3D solution indicate occlusion.
   hard=(sig>.38)&((q<.435)|(sig>.63))
   hard|=(sig>.245)&(q<.18)&(r>.22)
   hard|=~d['obs'][sl]&(k>.28)
   margin=max(1,round(fps*.077))
   close=maximum_filter1d(hard,size=2*margin+1,mode='constant')
   band=hard|(close&((sig>.154)|(q<.14)|(~d['obs'][sl])))
   for l,r0 in runs(band):
    if r0-l<2 or not hard[l:r0].any():continue
    a,b=l+st,r0+st
    # Reserve a clean anchor after a detector recovers but before its estimate settles.
    while a>st+1 and l+st-a<margin and trust[a-1,h]<.26 and novel[a-1,h]>.06:a-=1
    while b<en-1 and b-(st+r0)<margin and trust[b,h]<.26 and novel[b,h]>.06:b+=1
    if a<=st or b>=en or b-a>fps*.93:continue
    weights=np.where(hard[a-st:b-st],1.,np.minimum(.94,.35+3.1*k[a-st:b-st]))
    weights[~d['obs'][a:b,h]]=1.
    fill(d,h,a,b,weights,'appear',record,trust)
 return d,record
def main(folder,name='Transport',file='observations.npz'):
 folder=Path(folder);dest=folder/name;dest.mkdir(exist_ok=True,parents=True)
 d=dict(np.load(folder/file));ev=dict(np.load(folder/'appearance.npz'))
 d,record=restore(d,ev);assert np.isfinite(d['xyz'][d['valid']]).all()
 np.savez(dest/'fusion.npz',**d);shutil.copy2(folder/'optics.json',dest/'optics.json')
 (dest/'bridged.json').write_text(json.dumps(record))
 print(folder,'transport',len(record),d['borrowed'].sum(0),'newly shown',sum(s[5]for s in record),'valid',d['valid'].sum(0),flush=True)
 return dest
if __name__=='__main__':main(*sys.argv[1:])