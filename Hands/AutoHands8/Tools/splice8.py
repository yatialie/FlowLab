"""Place a re-acquired sequence at the established camera depth.
Reject conflicting palms. Fit a continuous translation on the new segment only.
"""
import numpy as np
from joints import basis
from bridge8 import angle,limit
from fusion import intervals,norm,project
def translate(d,raw,before,report):
 fps=float(d['fps']);wh=d['size'];cuts=d['cuts']
 x=d['xyz'];p=d['uv'];v=d['valid'];B=basis(x)
 introduced=(~before['valid'])&v;adjustments=[];refused=[];delta=np.zeros_like(x[:,:,0])
 for h in (0,1):
  for a,b in intervals(introduced[:,h],cuts):
   m=b-a
   adjacent=[];reject=False
   if m<max(2,round(.045*fps)):reject=True
   for near,sign in [(a,-1),(b-1,1)]:
    guard=near+sign
    if guard<0 or guard>=len(x) or not before['valid'][guard,h] or cuts[max(near,guard)]:continue
    gates=[near,guard];u=p[gates,h];t=x[gates,h];w=norm(np.ptp(u,axis=1));avg=norm(u[0].mean(0)-u[1].mean(0))/wh[0]
    rot=angle(*B[gates,h]);ratio=w[0]/max(w[1],.01)
    pix=norm(u[0,0]-u[1,0])/wh[0]
    scale=t[0,0,2]/max(.01,t[1,0,2])
    if rot>1.04 or not .55<=ratio<=1.87 or avg>.075 or pix>.072 or not .52<=scale<=1.89:
     reject=True;continue
    # Estimate the last observed camera velocity, then bound the change of depth.
    j=guard
    while 0<=j+sign<len(x) and abs(j-guard)<round(.064*fps)and before['valid'][j+sign,h] and not cuts[max(j,j+sign)]:j+=sign
    slope=(x[guard,h,0]-x[j,h,0])/max(1,abs(guard-j))
    slope=limit(slope,.91/fps)
    diff=t[1,0]-t[0,0]+slope
    if norm(diff)>.40:reject=True;continue
    # A depth correction follows the optical ray, not a uniform screen displacement.
    radius=int(np.ceil(fps*np.clip(.115+norm(diff)*.75,.14,.43)))
    ids=np.arange(a,b);s=np.minimum(np.abs(ids-near)/max(2,radius),1)
    weight=(.5+.5*np.cos(np.pi*s))
    if norm(diff)>.028:
     adjacent.append((weight,diff))
   if not reject and adjacent:
    local=np.zeros((m,3));weight=np.zeros(m)
    for y,shift in adjacent:weight+=y;local+=y[:,None]*shift
    local/=np.maximum(1.,weight[:,None])
    # For a very short hole with two guards, impose a smooth centreline directly.
    if len(adjacent)==2 and m<.24*fps:
     w=np.arange(1,m+1)/(m+1.)
     chord=x[a-1,h,0]*(1.-w[:,None])+x[b,h,0]*w[:,None]
     local=chord-x[a:b,h,0]
    probe=x[a:b,h]+local[:,None]
    shift=norm(project(probe,d['focal'],wh)-project(x[a:b,h],d['focal'],wh))
    if probe[...,2].min()<.055 or np.percentile(shift,92)>.085*wh[0]:reject=True
    else:delta[a:b,h]=local
   if not reject:
    start=a-int(a>0 and v[a-1,h] and not cuts[a]);end=b+int(b<len(x) and v[b,h] and not cuts[b])
    test=x[start:end,h,0]+delta[start:end,h]
    if len(test)>1:
     maxspeed=norm(np.diff(test,axis=0)).max()*fps
     maxturn=np.max(angle(B[start+1:end,h],B[start:end-1,h]))
     if maxspeed>4.4 or maxturn>np.deg2rad(max(49,1900/fps)):reject=True
   if reject:
    refused.append([int(a),int(b),h]);delta[a:b,h]=0
    for k in ('xyz','uv','source','obs','valid','score','fingers','touch','confidence','interpolated','risk','suppressed','rescue','domain_weak','optical_extension'):
     if k in d and k in before:d[k][a:b,h]=before[k][a:b,h]
    for k in ('supplemental','borrowed','recovered_gap','temporal_refit'):
     if k in d:d[k][a:b,h]=0
   else:
    adjustments.append([int(a),int(b),h,round(float(norm(delta[a:b,h]).max())*1000.,3)])
 x+=delta[:,:,None];raw['xyz']+=delta[:,:,None]
 d['depth_adjustment']=delta
 report.update(continuityAccepted=adjustments,continuityRejected=refused,afterDepth=int((~before['valid']&v).sum()))
 return d,raw,report