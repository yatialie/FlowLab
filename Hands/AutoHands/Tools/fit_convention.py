"""Development only. Fit a small robust style-independent correspondence between joint definitions.
Run after detecting development clips. No temporal model, clips, filenames or poses saved into align.npz.
"""
from joints import *
from score import read,target,score,tips
def dataset(name,det):
 t,u,obs,ok,s,d=read(R/'Runs'/name/(det+'.npz'))
 p,uv,c,K=target(R/'Bench'/(name+'.hdf5'))
 keep=(c[:,:,0]>.6)&obs&(norm(u[:,:,0]-uv[:,:,0])<.11*d['size'][0])
 X,B=features(t)
 err=(p-p[:,:,:1]-(t-t[:,:,:1]))@B
 y=err[:,:,1:].reshape(*err.shape[:2],5,4,3)
 c=c[:,:,1:].reshape(*c.shape[:2],5,4)
 return X[keep],y[keep],c[keep]
def fit(names,det):
 x,y,c=[np.concatenate(k,axis=0) for k in zip(*[dataset(name,det) for name in names])]
 w=np.zeros((5,10,4,3));m=np.array([.005]+[.095]*9)
 for j in range(5):
  for b in range(4):
   X=x[:,j];Y=y[:,j,b]
   trust=np.clip((c[:,j,b]-.08)/.54,0,1)**1.25
   robust=trust
   for k in range(5):
    A=X.T*robust
    z=np.linalg.solve(A@X+np.diag(m)*(max(.25*len(X),trust.sum())),A@Y)
    robust=trust/np.sqrt(1+(norm(X@z-Y)/.010)**2)
   w[j,:,b]=z
 return w
def check(train,test,det):
 w=fit(train,det)
 folder=R/'Runs'/test
 t,u,obs,ok,s,d=read(folder/(det+'.npz'))
 a=map_joints(t,w)
 new=folder/('cross_'+det+'.npz')
 np.savez(new,xyz=a,uv=u+project(a,float(d['focal']),d['size'])-project(t,float(d['focal']),d['size']),obs=obs,valid=ok,score=s,**{k:d[k] for k in ['focal','fps','size']})
 print('trained only',train,'tested',test)
 score(new,R/'Bench'/(test+'.hdf5'))
if __name__=='__main__':
 det=sys.argv[1]
 dev=['Tiles','Staple']
 for name in dev:check([a for a in dev if a!=name],name,det)
 np.savez(R/'Assets'/('align.npz' if det=='fusion' else 'proto_align.npz'),weights=fit(dev,det))