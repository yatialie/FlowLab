from contact8 import *
from clearance import directions
def twist(d,h,k,radians,pattern=(1.,.65,.35)):
 j=2+k*3
 for r,f in enumerate(pattern):
  axis=unit(d['kps'][:,h,2+4*k+r]-d['kps'][:,h,1+4*k+r])
  change=Rot.from_rotvec(axis*(f*radians)[:,None]).as_matrix()
  d['Q'][:,h,j+r]=change@d['Q'][:,h,j+r]
def explore(f):
 data=dict(np.load(f));ids=np.flatnonzero(data['intersections']>0)
 m=subset(data,ids);hm=check(m)
 for id0 in np.flatnonzero(hm[:,:56].max(0)):
  h,j,_,k=pairs0[id0];fr=int(np.argmax(hm[:,id0]));idx=int(ids[fr]);print('pair',h,j,k,'worst',idx)
  bank=options(j,k)
  for amp in [.0,.052,.096,.15,.202]:
   rot=np.linspace(-.36,.36,15)
   delta=np.tile(bank,(len(rot),1,1))*amp;rate=np.repeat(rot,len(bank))
   sig=norm(data['digitDelta'][idx,h]+delta).max(1)
   trial=subset(data,np.full(len(rate),idx,int))
   for g in np.flatnonzero(norm(delta).max(0)>0):rotate_digit(trial,h,g,delta[:,g])
   twist(trial,h,k,rate)
   imp=check(trial);poses=norm(trial['kps']-data['kps'][idx]).max((1,2))
   good=(imp.sum(1)==0)&(poses<1.5)&(sig<.32)
   best=np.argmin(imp.sum(1)+.02*abs(rate)+.003*poses)
   print(amp,(imp[:,id0]==0).sum(),good.sum(),float(imp[best].sum()),'delta',delta[best,k].round(3),round(rate[best],3),'mm',round(10*poses[best],2),flush=True)
if __name__=='__main__':explore(sys.argv[1])