from evidence import *
def joints(p,names):
 v=readback(p,names)
 ids=[names.index(tag+'_'+s) for s in ('l','r')for tag in ['hand']+[d+'_0'+str(i)for d in DIGITS for i in range(1,4)]]
 lengths=load(Q/'lengths.json')
 ends=np.array([[lengths[d+'_03_'+s][0]*100 for d in DIGITS]for s in ('l','r')])
 x=v[:,ids,:3].reshape(-1,2,16,3)
 z=Rot.from_quat(v[:,ids,3:].reshape(-1,4)).as_matrix().reshape(len(x),2,16,3,3)
 tips=x[:,:,3::3]+z[:,:,3::3,:,0]*np.array([1.,-1.])[None,:,None,None]*ends[None,:,:,None]
 fingers=np.concatenate((x[:,:,1:].reshape(len(x),2,5,3,3),tips[:,:,:,None]),3)
 return np.concatenate([x[:,:,:1],fingers.reshape(len(x),2,20,3)],2)@G,z
def bend(x):
 a=unit(np.diff(x[:,:,1:].reshape(len(x),2,5,4,3),axis=3))
 return np.degrees(np.arccos((a[:,:,:,:-1]*a[:,:,:,1:]).sum(-1).clip(-1,1)))
