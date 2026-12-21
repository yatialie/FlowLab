import time,sys,shutil
from articulation import *
import targets as annotation
from torch.nn.functional import relu
events=annotation.obj()
aim,weight,tags,desk,norm=[to(events[k]) for k in ('aim','weight','tags','desk','norm')]
np.savez(D/'events.npz',**events)
# proxy sampling. Every final pass is then checked on the full triangulated mesh.
rng=np.random.default_rng(27)
def pickids(ids,n):
 return rng.choice(ids,n,replace=False)
pads=[];prox=[]
for j in range(5):
 k=4+3*j
 pads.extend(pickids(np.where((g==k)&~hor)[0],156))
 for b in [k-2,k-1]:
  prox.extend(pickids(np.where(g==b)[0],92))
 prox.extend(pickids(np.where((g==k)&hor)[0],64))
prox.extend(pickids(np.where((g<2)&(v[:,1]>-6.2))[0],305))
pick=np.array(pads+prox);skin=projector(pick)
mats=to(np.load(D/'fine.npz')['B'][:,1])
LIM=np.array([[-.34,-.13,-.2],[1.72,1.79,1.24]])
comp=np.zeros((2,5,3))
comp[0,:4]=np.radians([[-23,-6,-17],[-23,-6,-17],[-23,-5,-15],[-24,-6,-14]])
comp[1,:4]=np.radians([[91,102,76]]*4)
comp[0,4]=np.radians([-26,-46,-36])
comp[1,4]=np.radians([95,63,77])
lo,hi=to(comp)
# All ray direction changes are bounded, with weaker limits for the thumb.
lateral=to(np.radians([[35,20,13],[27,17,13],[26,18,14],[35,19,17],[65,38,36]]))
twlim=to(np.radians([[14,12,13]]*4+[[35,30,30]]))
rel0=to([.59,.56,.54,.63,.57])
# Image confidence is reduced only on parts with significant occlusions.
vis=np.ones((N,2,21));vis[:,:,0]=1.12;vis[:,:,4::4]=1.48;vis[:,:,1::4]=.75
vis[:,0,1:17]*=1.-.52*ease(499,516)[:,None]
vis[:,1,5:17]*=1.-.58*ease(535,557)[:,None]
vis[:,1,0]*=1.2
vis=to(vis)
# Stick to the correct side of the paper; the rolling grip enters from an edge.
upper=np.zeros((N,2,5))
upper[:,0,:4]=(1-ease(493,502))[:,None];upper[:,0,4]=1-ease(492,501)+ease(580,586)
upper[:,1,:4]=(1-ease(530,540))[:,None];upper[:,1,4]=1
lower=np.zeros_like(upper);lower[:,0,:3]=ease(514,524)[:,None];lower[:,1,1:]=ease(546,558)[:,None];lower[:,1,4]=0
upper=to(upper);lower=to(lower)
# spheres distributed along each bone, with tighter radii on the tip.
ratio=to([.16,.47,.76,1.])
radii=np.array([[.79,.72,.63,.62],[.84,.75,.65,.62],[.78,.71,.62,.605],[.67,.61,.53,.52],[1.05,.91,.81,.765]])
r=np.stack([(1-np.array([.16,.47,.76,1.]))*rr[i]+np.array([.16,.47,.76,1.])*rr[i+1] for rr in radii for i in range(3)]).reshape(5,12)
r[:,-1]*=.55;r[:,-2]*=.94
dists=r.ravel()[:,None]+r.ravel()[None,:]
fingerids=np.arange(60)//12
pair=dists*(fingerids[:,None]<fingerids[None,:])
pair[:,:]*=1.033
margin=to(pair)
crossmargin=to(dists*1.035)
mattt=to([1.,1.,.85,.93,1.06])
def sq(v):return (v*v).sum()
def soft(a):return (2.*(torch.sqrt(1.+a*a)-1.)).sum()
def posloss(v):return sq(relu(v))
def box(v,minval,maxval):return posloss(v-maxval)+posloss(minval-v)
def dd(v):return v[2:]+v[:-2]-2*v[1:-1]
def dv(v):return v[1:]-v[:-1]
def info(u,stage,diagnose=False):
 xyz,H,joint,ang,tw,b,Q,m=forward(u)
 points=torch.cat([xyz[:,:,None],joint.reshape(N,2,20,3)],2)
 delta=(project(points)-observed)*vis[...,None]/17.4
 losses={}
 losses['xy']=soft(delta)*1.42
 losses['prior']=.11*sq(u[...,3:6])+.054*sq(u[...,6:36])+.064*sq(u[...,36:])+.106*sq(u[...,2])
 # Anatomical limits for MCP/PIP/DIP flexion and relative side deviation.
 foo=torch.cat((ang[:,:,:,:1,:],ang[:,:,:,1:,:]-ang[:,:,:,:-1,:]),3)
 turn=torch.cat((tw[:,:,:,:1],tw[:,:,:,1:]-tw[:,:,:,:-1]),3)
 losses['bounds']=440*box(foo[...,0],lo,hi)+580*posloss(foo[...,1].abs()-lateral)+290*posloss(turn.abs()-twlim)
 losses['curl']=4.4*sq(foo[:,:,:4,1:,1])+1.24*sq(foo[:,:,:4,2,0]-.6*foo[:,:,:4,1,0])+.95*sq(turn[:,:,:,1:])
 # Opposed contact zones. The nearest skin patch is solved against the bent sheet geometry.
 mesh=deform(skin,Q,m)
 pp=mesh[:,:,:len(pads)].reshape(N,2,5,-1,3)
 samples=joint[:,:,:,-2]+(joint[:,:,:,-1]-joint[:,:,:,-2])*rel0[:,None]
 lc,height,edge=relative(samples)
 loc=torch.cat([lc[...,:2],height[...,None]],-1)
 rn=(Q[:,:,[4,7,10,13,16]]@mats[...,None])[...,0]@q[:,None]
 losses['roll']=7.8*posloss(.48-(rn*norm).sum(-1))*1.
 e=(aim-loc)*weight
 losses['aim']=sq(e*to([1.52,1.66,2.22]))
 # Keep rigid patches from sliding across a fixed grip. Explicit sliding phases exempted.
 residual=loc-aim
 rigid=weight.amin(-1,keepdim=True)
 losses['slip']=sq(dv(residual)*torch.minimum(rigid[1:],rigid[:-1]))*32.
 cu=(joint[:,:,:,1:]-joint[:,:,:,:-1])[:,:,:,:,None]*ratio[:,None]+joint[:,:,:,:-1,None,:]
 centers=cu.reshape(N,2,60,3)
 ds=torch.cdist(centers,centers,compute_mode='donot_use_mm_for_euclid_dist')
 cp=torch.cdist(centers[:,0],centers[:,1],compute_mode='donot_use_mm_for_euclid_dist')
 losses['self']=(9.,42.,120.,155.)[stage]*(posloss(margin-ds)+posloss(crossmargin-cp))
 h,z,ed=relative(mesh)
 h1=h[:,:,:len(pads)].reshape(N,2,5,-1,3)
 z1=z[:,:,:len(pads)].reshape(N,2,5,-1)
 e1=ed[:,:,:len(pads)].reshape(N,2,5,-1)
 sl=torch.maximum(e1,z1-.035)
 sd=torch.maximum(e1,-z1-.035)
 se=torch.maximum(e1,z1.abs()-.035)
 close=torch.stack([sl.amin(-1),se.amin(-1),se.amin(-1),sd.amin(-1)],-1)
 losses['touch']=(6.,54.,230.,1100.)[stage]*sq((close-.029)*tags)
 losses['side']=(1.5,9.,25.,48.)[stage]*(posloss((.063-sl.amin(-1))*upper)+posloss((.063-sd.amin(-1))*lower))
 losses['gap']=(1.,4.,28.,85.)[stage]*posloss(.038-torch.maximum(ed,z.abs()-.035))
 losses['table']=(2.,8.,40.,120.)[stage]*posloss(.047-mesh[...,2])
 losses['rest']=(2.,20.,42.,55.)[stage]*sq((pp[...,2].amin(-1)-.073)*desk)
 losses['wrist']=6.*posloss(3.27-xyz[...,2])
 losses['temporal']=.26*sq(dv(u))+2.1*sq(dd(u))+7.6*sq(dd(points))+2.95*sq(dd(loc))
 if diagnose:
  return dict(loc=npv(loc),close=npv(close),meshmin=npv(mesh[...,2].amin(-1)),normal=npv(rn),ds=npv((ds-margin).amin((-1,-2))),cp=npv((cp-crossmargin).amin((-1,-2))),uv=npv(project(points)),rad=npv(centers),points=npv(points),maximum=npv(torch.maximum(ed,z.abs()-.035).amin(-1)))
 return losses
def run(name='pass1',prior='',stages=None):
 u=initial() if not prior else to(np.load(D/(prior+'.npz'))['u'])
 u.requires_grad_(True);start=time.perf_counter();record=[]
 for phase,loops in (stages or [(0,115),(1,145),(2,180),(3,205)]):
  train=torch.optim.LBFGS([u],lr=.95,max_iter=loops,history_size=35,line_search_fn='strong_wolfe',tolerance_change=1.e-6,tolerance_grad=1.e-7)
  def step():
   train.zero_grad(set_to_none=True)
   costs=info(u,phase);total=sum(costs.values())/N
   total.backward()
   if len(record)%45==0:
    print('step',phase,len(record),round(time.perf_counter()-start,2),'loss',round(float(total.detach()),4), {k:round(float(v.detach())/N,3) for k,v in costs.items()},flush=True)
   record.append(1)
   return total
  train.step(step)
  export(u,name+'s'+str(phase))
  with torch.no_grad():np.savez(D/(name+'diag.npz'),**info(u,phase,True))
 export(u,name)
 print('elapsed',time.perf_counter()-start,flush=True)
if __name__=='__main__':run(*sys.argv[1:])
