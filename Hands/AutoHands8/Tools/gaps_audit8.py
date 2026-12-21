import numpy as np,sys,json,csv
from stages import R
from fusion import norm,intervals
from coverage_report8 import read
from bridge8 import angle
from joints import basis
def analyse(k):
 root,expected,at,t=read(k)
 d=dict(np.load(root/'Calibrated/fusion.npz'));ev=np.load(root/'extended_test.npy');s=np.load(root/'replacement.npy')
 q=np.load(root/'extended-audit.npz');count=(q['valid']&~q['withheld']).sum(1);n=len(count)
 fps=float(d['fps']); valid=d['valid'];basis0=basis(d['actor_xyz'])
 rows=[]
 for i,num,seconds in zip(at,expected,t):
  if count[i]>=num or num<1:continue
  r=[]
  for h in (0,1):
   if (q['valid']&~q['withheld'])[i,h]:continue
   left=np.flatnonzero(valid[:i,h]);right=np.flatnonzero(valid[i+1:,h])+i+1
   if not len(left)or not len(right):continue
   a=left[-1];b=right[0];z=[a,b]
   cen=d['uv'][z,h]/d['size']
   dist=norm(np.diff(cen.mean(1),axis=0))[0]
   world=norm(d['xyz'][a,h,0]-d['xyz'][b,h,0])
   rot=np.degrees(angle(*basis0[z,h]))
   cover=((cen>=0)&(cen<1)).all(-1).sum(-1).min()
   aa=int(np.round((b-a-1)/fps*100))
   code='E' if (ev[i,h]>0)else'V'if s[i,h]>0 else '-'
   quality=int(d['obs'][z,h].sum())
   r.append([aa,int(h),[round(x*100)for x in [dist,world]],int(rot),int(cover),code,quality])
  if r:rows.append((i,seconds,*min(r)))
 print(k,len(rows))
 for row in rows:print(*row)
if __name__=='__main__':
 for k in sys.argv[1:]:analyse(k)
