from surface_lib import *
from letter import W,H,CW,CH,lip,lid,models,seams
import sys
def run(name,delta=.225):
 data=dict(np.load(D/(name+'.npz')))
 flags=np.zeros(len(v),bool)
 for i in range(181):
  for hand in [0,1]:
   x=skinned(data,i,hand)
   flags|=x[:,2]<delta
   bb,ff,cc=[(x-P)@Q for P,Q in zip(input0['objects'][i],input0['framesQ'][i])]
   be=np.maximum.reduce([-bb[:,0],bb[:,0]-W,-bb[:,1],bb[:,1]-lid(bb[:,0])])
   fe=np.maximum.reduce([-ff[:,0],ff[:,0]-W,-ff[:,1],ff[:,1]-lip(ff[:,0])])
   ce=np.maximum.reduce([-cc[:,0],cc[:,0]-CW,-cc[:,1],cc[:,1]-CH])
   flags|=(be<delta+.06)&(abs(bb[:,2])<delta+.06)
   flags|=(fe<delta+.05)&(ff[:,2]<delta+.035)&(bb[:,2]>-delta-.035)
   flags|=(ce<delta+.035)&(abs(cc[:,2])<delta+.035)
 cand=D/(name+'-pairs.npz')
 if cand.is_file():
  ids=np.load(cand)['indices'].astype(int)
  flags[ids[:,2]]=True
 # add a ring of neighbors on the geometric features with detected overlap
 if cand.is_file() and len(ids):
  mask=np.zeros(len(g),bool);mask[ids[:,2]]=True
  flags[ft[mask[ft].any(1)].ravel()]=True
 np.save(D/('active-'+name+'.npy'),flags)
 print('kept',flags.sum(),'nails',flags[ns:].sum(),'per bone',np.bincount(g[flags]))
if __name__=='__main__':run(sys.argv[1],float(sys.argv[2]) if len(sys.argv)>2 else .225)
