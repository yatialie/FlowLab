from diagnose8 import *
def inspect(dirname):
 folder=R/'Runs/Repeated'/dirname
 q=np.load(folder/'motion.npz');d=np.load(folder/'fusion.npz');ev=np.load(folder.parent/'appearance.npz');raw=np.load(folder.parent/'observations.npz')
 t,p,v,w,c,rows,polys=ground();inv=np.argsort(np.r_[0,5:21,1:5]);M=q['kps'][:,::-1][:,:,inv]/100
 def pangle(a,b):
  return np.rad2deg(np.arccos(np.clip(((a*b).sum((-1,-2))-1)*.5,-1.,1.)))
 tar=t-t[:,:,:1];meas=M-M[:,:,:1];err=norm(tar-meas)[:,:,4::4]*1000
 a=pangle(basis(t),basis(M))
 da=pangle(basis(M[:-1]),basis(M[1:]));dt=pangle(basis(t[:-1]),basis(t[1:]))
 cxy=norm((M[:,:,0]-t[:,:,0]))*1000
 from fusion import runs
 for h in (0,1):
  for s,e in runs((w&c)[:,h].any(-1)):
   if e-s<5 or (err[s:e,h][(w&c)[s:e,h]]<20).mean()>.60:continue
   print('episode',s,e,h,'captured masks')
   i=max(s-6,0);j=e+6
   for tag,x in [('rgb',ev['novelty']*100),('con',raw['confidence'].mean(-1)*100),('used',d['borrowed']),('angle',a),('true v',dt),('pred v',da),('PCK',err.mean(-1))]:
    print(tag,np.rint(np.nan_to_num(x[i:j,h])).astype(int))
if __name__=='__main__':inspect(sys.argv[1])