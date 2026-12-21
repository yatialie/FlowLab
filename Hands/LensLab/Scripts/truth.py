"""Scoring branch only. Read the transforms measured by the actual UE viewport.
Use terminal markers with fixed lengths measured from the distal vertex groups of Manny Simple.
"""
from lab import *
def landmarks(k,f):
 folder=B/('Take'+k+str(f));m=load(A/(k+'-view.json'));index=m['skeleton'].index
 frame,x,r,stats=readback(k,folder)
 assert np.array_equal(frame,np.arange(m['n']))
 pos=x[:,[[index(name)for name in side]for side in components(k)]]
 rot=r.reshape(len(frame),2,16,3,3)
 ext=load(Q/'lengths.json')
 lengths=np.array([[100*ext[name][0] for name in side[3::3]]for side in components(k)])
 direction=rot[:,:,3::3,:,0]*np.array([1.,-1.])[None,:,None,None]
 tips=pos[:,:,3::3]+direction*lengths[None,:,:,None]
 joints=pos[:,:,1:].reshape(len(frame),2,5,3,3)
 relative=mag(joints[:,:,:,2]-joints[:,:,:,1])
 calibration=np.array([[100*ext[name][1]for name in side[3::3]]for side in components(k)])
 assert np.percentile(np.abs(relative-calibration),95)<.06, np.percentile(np.abs(relative-calibration),[5,50,95])
 world=np.concatenate([pos[:,:,:1],np.concatenate([joints,tips[:,:,:,None]],3).reshape(len(frame),2,20,3)],2)
 camera=world[...,[0,2,1]]*[1,-1,-1]
 return camera,world,rot,lengths
def prepare(k):
 x,w,q,l=landmarks(k,90)
 assert np.isfinite(x).all()
 item=np.load(A/(k+'-points.npz'))['item']
 # Transform rays into the coordinate frame of the rigid test object.
 H=Rot.from_quat(item[:,3:]).as_matrix()
 org=np.einsum('bi,bij->bj',-item[:,:3],H)
 target=np.einsum('bhpi,bij->bhpj',w-item[:,None,None,:3],H)
 for f in FOVS:
  cam,_,ori,_=landmarks(k,f)
  assert np.max(mag(cam-x))<1.e-4 and np.max(np.abs(ori-q))<1.e-5
  y=project(cam,f)
  visible=((y>=0)&(y<[3840,2160])).all(-1)&(cam[...,2]>1.5)
  print(k,f,'both42',visible.all((1,2)).sum(),'all21',visible.all(2).sum(0),'in-frame (%)',round(100*visible.mean(),2),'wrist',visible[:,:,0].sum(0),flush=True)
 np.savez(Q/(k+'-rays.npz'),origin=org,target=target)
 np.savez_compressed(Q/(k+'-truth.npz'),cm=x,angles=q,lengths=l)
 cp(Q/(k+'-truth.npz'),E/(k+'-reference.npz'))
 store(E/(k+'-camera.json'),dict(view=load(A/(k+'-view.json')),notes='positions in cm, image camera +X right +Y down +Z forward. Hands L,R and wrist,thumb,index,middle,ring,little. Each digit is represented by 3 true joint centres and a terminal marker. Marker is at 98th percentile radius of skin vertices with >51% weight assigned to the native third bone, along local +X (L) or -X (R); not a separate UE bone. Rotations are the native 16 frames/hand in stage axes. No per-frame fitting to predictions.',cmMarkers=l.tolist(),camera=[load(Q/(k+str(f)+'-input.json'))for f in FOVS]))
if __name__=='__main__':
 for k in MOVES:prepare(k)
