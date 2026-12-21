from diagnose8 import *
from bind8 import features,forward
from fusion import intervals
base=R/'Runs/Repeated';d=np.load(base/'observations.npz');raw=np.load(base/'raw.npz')
t,u,v,w,c,rows,p=ground();ref=t-t[:,:,:1]
feature,q,B=features(raw['xyz'],raw['uv'],d['focal'],d['size'])
test=w&c
probe=w&(rows[:,1,None,None]==0)
paired=probe.copy();paired[:]=False;paired[np.where((rows[:,0]>=0)&(rows[:,1]==0))[0]]=test[np.where((rows[:,0]>=0)&(rows[:,1]==1))[0]]
for key in ['3000','6600','12239']:
 out,_=forward(feature,q,np.load(R/'Models'/('bind'+key+'.npz')))
 y=out@B.swapaxes(-1,-2)
 delta=norm((ref-y)[:,:,4::4])*1000.
 print(key,'all',np.sum((delta<20)&probe&d['obs'][...,None]),'paired',np.sum((delta<20)&paired&d['obs'][...,None]))
 if key!='12239':continue
 from fusion import runs
 for h in (0,1):
  for a,b in runs(test[:,h].any(1)):
   if b-a<5:continue
   before=np.arange(max(0,a-4),a);after=np.arange(b,min(len(y),b+4))
   print('sample',a,h,'n',test[a:b,h].sum())
   for n in (1,2,3,4):
    d0=ref[a:b,h]-((1-np.linspace(0,1,b-a+2)[1:-1,None,None])*y[a-n,h]+np.linspace(0,1,b-a+2)[1:-1,None,None]*y[b-1+n,h])
    e=1000*norm(d0[:,4::4])[test[a:b,h]]
    print(n,int((e<20).sum()),round(float(np.median(e)),1),end=' ')
   print()