from contact8 import *
from clearance import directions
def analyze(path):
 data=dict(np.load(Path(path)));ids=np.flatnonzero(data['intersections']>0)
 m=subset(data,ids);hm=check(m)
 for id0 in np.flatnonzero(hm[:,:56].max(0)):
  h,j,_,k=pairs0[id0];fr=int(np.argmax(hm[:,id0]));idx=int(ids[fr])
  print('pair',h,j,k,'worst',idx)
  for a in [.05,.107,.16,.203,.255,.31,.35,.47]:
   q=options(j,k)*a
   r=timed_pose(m,fr,0.,np.repeat(q[:,None],2,axis=1),h)
   ac=r[:,id0]==0;clear=r[:,:56].sum(-1)==0;free=r.sum(-1)==0
   rejected=norm(data['digitDelta'][idx,h]+q).max(1)
   disp=norm(data['kps'][idx,h,1::4]-data['kps'][idx,h,4::4])
   print(a,int(ac.sum()),int(clear.sum()),int(free.sum()),int((free&(rejected<.315)).sum()),int(r.sum(1).min()),'best',q[r.sum(1).argmin(),k].round(2),flush=True)
if __name__=='__main__':analyze(sys.argv[1])