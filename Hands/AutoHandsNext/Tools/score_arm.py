from score import *
def degrees(x,y):return np.rad2deg(np.arccos(np.sum((x/norm(x).clip(1.e-7)[...,None])*(y/norm(y).clip(1.e-7)[...,None]),-1).clip(-1,1)))
for name in sys.argv[1:]:
 root=ROOT/'Runs'/name
 a=h5py.File(ROOT/'Bench'/(name+'.hdf5'));T=a['transforms'];camera=np.linalg.inv(T['camera'][:])
 t,u,o,v,s,d=read(root/'fusion.npz');data=np.load(root/'forearm.npz')
 def hands(k):
  return np.stack([(camera@T[h+k][:])[:,:3,3] for h in ('left','right')],1)
 elbow=hands('Forearm');w=hands('Hand')
 use=np.stack([a['confidences'][h+'Forearm'][:]>.5 for h in ['left','right']],1)&v
 print(name,use.sum())
 def proj(z):return z[...,:2]/z[...,2:].clip(.05)
 for k in ('priority','towardElbow'):
  v0=data[k];D=degrees(v0,elbow-w);pix=degrees(proj(t[:,:,0]+.1*v0)-proj(t[:,:,0]),proj(elbow)-proj(w))
  print(k,'deg',np.percentile(D[use],[25,50,95,100]).round(2),'screen',np.percentile(pix[use],[25,50,95,100]).round(2))
  print('err>40',np.sum(D[use]>40))
 a.close()