from surface_lib import *
import sys
def generate(name):
 ds=dict(np.load(D/(name+'.npz')))
 active=np.zeros(len(g),bool);plane=np.zeros(len(g),bool)
 c=np.zeros(len(g),bool)
 for i in range(len(F)):
  for hand in [0,1]:
   m=skinned(ds,i,hand)
   h=(m-input0['p'][i])@input0['q'][i]
   x,y=h[:,0]/S,h[:,1]/S;bu,bv,bc=input0['flex'][i]
   z=h[:,2]-4*bu*x*(1.-x)-4*bv*y*(1-y)-bc*x*y
   ed=np.maximum.reduce([-x*S,-y*S,(x+y-1)*S*.70710678])
   active|=m[:,2]<.215
   plane|=np.maximum(ed,np.abs(z)-.035)<.205
   c|=(ed<.46)&(abs(z)<.45)
 b=active|plane
 print('Active',b.sum(),active.sum(),plane.sum(),c.sum(),np.bincount(g[b]),flush=True)
 pin=np.load(D/(name+'-pairs.npz'))
 b[pin['indices'][:,2].astype(int)]=True
 np.save(D/('active-'+name+'.npy'),b)
if __name__=='__main__':generate(sys.argv[1])