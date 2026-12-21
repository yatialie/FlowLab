from skincheck import *
from collections import Counter
def dig(dfile):
 path=Path(dfile);m=dict(np.load(path));a=dict(np.load(path.with_name(path.stem+'-skin.npz')))
 for idx in np.unique(a['pair']):
  mask=a['pair']==idx;cnt=a['cross'][mask,0];frames=a['frame'][mask];s,r,t,q=pairs0[idx]
  if len(frames)<15:continue
  cases=a['cross'][mask,1:].reshape(-1,8,2);cases=cases[(np.arange(8)[None]<cnt[:,None])]
  va=V[F[cases[:,0]]].mean(1);vb=V[F[cases[:,1]]].mean(1)
  f=frames[cnt.argmax()]
  print('Label',idx,'n',len(frames),'worst',f,'rest',np.round(va.mean(0),2),np.round(vb.mean(0),2),'dist',np.percentile(norm(va-vb),[10,50,90]).round(2))
  if s!=t:continue
  idxs=np.zeros(len(m['P']),bool);idxs[frames]=1
  ang=m['angles'][:,s,-1];maps=(('ok',~idxs),('hit',idxs))
  for key,ids in maps:print(key,np.degrees(np.median(ang[ids],0)).round().ravel().astype(int))
  print('worst',np.degrees(ang[f]).round().ravel().astype(int))
  p=m['kps'][:,s];B=m['Q'][:,s,0]*xflips[s]
  x=(p-p[:,0:1])@B
  for key,ids in maps:print(key,'thumb',np.median(x[ids,18:],0).round(1).ravel())
if __name__=='__main__':dig(sys.argv[1])