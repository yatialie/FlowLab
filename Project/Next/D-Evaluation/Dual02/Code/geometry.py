"""Screening only. All input here is evaluation-only and is never fed back into the solver."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[5]/'Hands/LensLab_Dual02/Scripts'))
import audit_rays as ar
from dual import *
pos=[[50,0,100],[-50,0,100],[0,-50,100],[63,-23,74]]
def span(x):
 i=np.flatnonzero(np.diff(np.r_[0,np.asarray(x,dtype=int),0])).reshape(-1,2)
 if not len(i): return None
 a,b=i[(i[:,1]-i[:,0]).argmax()]
 return [int(a),int(b-1),int(b-a)]
if __name__=='__main__':
 res={}
 for j,p in enumerate(pos[:3]):
  ar.POS=p
  result={}
  for k in M:
   m=np.load(BASE/'Checks'/(k+'110-same.npz'))
   mask=m['mask'][:,:,4::4]
   occ,b=ar.groups(k,m['ref'],mask,m['blocked'][:,:,4::4])
   inside=ar.view(m['ref'][:,:,4::4].reshape(-1,3),np.array(p)).reshape(mask.shape)
   assert (b<=inside).all()
   if j==0:
    a=np.load(D.parent.parent/'NightShift-Dual01/Checks'/(k+'-Dual.npz'))
    assert np.array_equal(a['occ'],occ) and np.array_equal(a['clearB'],b)
   result[k]=dict(points=int(mask.size),inB=int(inside.sum()),clear=int(b.sum()),denom=int(occ.sum()),saved=int((occ&b).sum()),outA=int((~mask).sum()),outSaved=int((~mask&b).sum()),index=int(b[:,1,1].sum()),blind={s+d:span((~b&(~mask|occ))[:,h,i])for h,s in enumerate('LR')for i,d in enumerate(['thumb','index','middle','ring','little'])},byFinger=(occ&b).sum(0).tolist())
  print(j,[sum(x[key]for x in result.values())for key in ['inB','clear','denom','saved','outA','outSaved']],result['Rifle']['index'],result['Rifle']['blind']['Rindex'])
  res['B'+str(j)]=result
 save(D.parent/'Checks/geometry.json',res)
