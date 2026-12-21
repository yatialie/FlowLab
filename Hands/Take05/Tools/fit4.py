import sys,time
from articulation import *
from torch.nn.functional import relu
from letter import W as width,H as height,CW,CH,BACK,FRONT,TH
from events4 import generate
events=generate();np.savez(D/'events.npz',**events)
aim,wt,press,table=[to(events[k]) for k in ('aim','weight','press','table')]
sname=sys.argv[2] if len(sys.argv)>2 else ''
rng=np.random.default_rng(12)
active=None
if sname and (D/('active-'+sname+'.npy')).exists():active=np.load(D/('active-'+sname+'.npy'))|np.load(D/'active-first.npy')
def pick(ids,k):
 if len(ids)<=k:return ids
 return rng.choice(ids,k,replace=False)
pads=[];prox=[]
if active is None:
 for k in range(5):
  j=4+k*3;pads.extend(pick(np.where((g==j)&~hor)[0],96))
  for b in (j-2,j-1):prox.extend(pick(np.where(g==b)[0],64))
  prox.extend(pick(np.where((g==j)&hor)[0],40))
 prox.extend(pick(np.where((g<=1)&(v[:,1]>-5.81))[0],215))
else:
 sz=max(int(np.sum((g==4+3*j)&active&~hor)) for j in range(5))
 for j in range(5):
  mask=(g==4+3*j)&~hor
  ii=np.where(mask&active)[0]
  if len(ii)<sz:ii=np.r_[ii,rng.choice(np.where(mask&~active)[0],sz-len(ii),replace=False)]
  pads.extend(ii);active[ii]=False
 prox=np.where(active)[0].tolist()
subset=np.array(pads+prox);skin=projector(subset)
print('samples',len(pads),len(prox),flush=True)
mats=to(np.load(D/'fine.npz')['B'][:,1])
LIM=np.array([[-.34,-.13,-.2],[1.72,1.79,1.24]])
comp=np.zeros((2,5,3))
comp[0,:4]=np.radians([[-23,-6,-17],[-23,-6,-17],[-23,-5,-15],[-24,-6,-14]])
comp[1,:4]=np.radians([[91,102,76]]*4)
comp[0,4]=np.radians([-26,-46,-36])
comp[1,4]=np.radians([95,63,77])
lo,hi=to(comp)
# All ray direction changes are bounded, with weaker limits for the thumb.
lateral=to(np.radians([[24,14,12],[22,13,12],[23,14,12],[26,16,14],[65,38,36]]))
twlim=to(np.radians([[14,12,13]]*4+[[35,30,30]]))
rel0=to([.59,.56,.54,.63,.57])
# Image confidence is reduced only on parts with significant occlusions.
vis=np.ones((N,2,21));vis[:,:,0]=1.12;vis[:,:,4::4]=1.48;vis[:,:,1::4]=.75
vis[:,0,1:17]*=1.-.45*ease(41,65)[:,None]
vis[:,1,5:17]*=1.-.55*ease(81,99)[:,None]
vis[:,1,0]*=1.2
vis=to(vis)
# spheres distributed along each bone, with tighter radii on the tip.
ratio=to([.16,.47,.76,1.])
radii=np.array([[.79,.72,.63,.62],[.84,.75,.65,.62],[.78,.71,.62,.605],[.67,.61,.53,.52],[1.05,.91,.81,.765]])
r=np.stack([(1-np.array([.16,.47,.76,1.]))*rr[i]+np.array([.16,.47,.76,1.])*rr[i+1] for rr in radii for i in range(3)]).reshape(5,12)
r[:,-1]*=.55;r[:,-2]*=.94
dists=r.ravel()[:,None]+r.ravel()[None,:]
fingerids=np.arange(60)//12
pair=dists*(fingerids[:,None]<fingerids[None,:])
pair[:,:]*=1.068
margin=to(pair)
crossmargin=to(dists*1.154)
mattt=to([1.,1.,.85,.93,1.06])
def sq(v):return (v*v).sum()
def soft(a):return (2.*(torch.sqrt(1.+a*a)-1.)).sum()
def posloss(v):return sq(relu(v))
def box(v,minval,maxval):return posloss(v-maxval)+posloss(minval-v)
def dd(v):return v[2:]+v[:-2]-2*v[1:-1]
def dv(v):return v[1:]-v[:-1]

objP=to(a['objects'])
objQ=to(a['framesQ'])
th=to([BACK,FRONT,TH]).reshape(1,3,1,1)
def transform(x):
 return (x[:,None]-objP[:,:,None,None])@objQ[:,:,None]
def sdf(h):
 x,y,z=h.unbind(-1)
 # Open rear lid, V-cut pocket, card. The sleeve below its opening is solid for hand collisions.
 r=torch.minimum(x[:,0],width-x[:,0])
 lid=height+5.45*(1.-(1.-r.clamp(0,width*.5)/(width*.5)).pow(1.88))
 s=torch.minimum(x[:,1],width-x[:,1])
 lip=height-.32-3.77*(s/4.95).clamp(0,1)
 bound=to([width,width,CW]).reshape(1,3,1,1)
 px=torch.maximum(-x,x-bound)
 upper=torch.stack((y[:,0]-lid,y[:,1]-lip,y[:,2]-CH),1)
 e=torch.maximum(px,torch.maximum(-y,upper))
 return z,e
gx=np.zeros((N,3,2,5));gy=np.zeros_like(gx)
# '+' side is above a leaf and '-' is below. Non-contacting digits still have to clear every layer.
for h in [0,1]:gx[:,:,h,4]=1
gx[:,0,0,:2]=1
gx[:,1,0,:2]=1
gx[:,2,0,0]=1-ease(38,50)
gy[:,2,0,0]=ease(48,61)
gy[:,2,0,1:4]=ease(50,65)[:,None]
gx[:,0,0,2:4]=(1-ease(52,65)+ease(120,135))[:,None]
gy[:,0,0,2:4]=gate(63,76,111,125)[:,None]
gx[:,1,0,2:4]=(1-ease(49,60)+ease(120,133))[:,None]
gy[:,1,0,2:4]=gate(61,74,111,123)[:,None]
gx[:,:,1,:4]=(1-ease(65,78))[:,None,None]
gy[:,:,1,:4]=ease(75,90)[:,None,None]
positive=to(gx);negative=to(gy)
anorm=np.zeros((N,3,2,5,3))
anorm[...,2]=events['press'][...,0]-events['press'][...,1]
anorm[...,0]=events['press'][...,3]-events['press'][...,2]
normal=to(anorm)
leftlate=to(ease(97,106));rightlate=to(ease(60,69))
straight=to(gate(14,27,68,75))
rightbend=to(gate(32,51,71,88))
holdR=to(gate(82,89,110,118))
# Protect the particular load-bearing patches on the two objects.
# Distal phalanges and the nail plate are sampled separately.
maskG=g[subset]
last=np.array([np.where(maskG==4+k*3)[0] for k in range(5)],dtype=object)
order=index(np.stack([np.resize(a0.astype(int),max(map(len,last))) for a0 in last]))
axrisk=to(gate(13,22,74,85));lx=to(gate(70,78,87,95))
rightunder=to(ease(55,65));lun=to(ease(87,99))
wrap=to(gate(69,79,110,120));around=to(gate(54,61,67,75)+gate(113,122,126,132))
mid=to(gate(24,42,110,127))
opp=to(ease(61,70))
safeback=to(gate(40,55,127,145));sm=to(gate(8,14,31,37))
import holds
handid=index([i[0]for i in holds.items])
layer=index([i[2]for i in holds.items])
digits=index([i[1]for i in holds.items])
coord=to([i[6:9] for i in holds.items])
sub=index(np.arange(len(holds.items)))
refpatch=projector([i[5] for i in holds.items])
period=to(np.stack([i[-1]*gate(i[3]-6,i[3],i[4],i[4]+6)for i in holds.items],1))
def fixation(Q,m,h1,edge,z,stage):
 x0=transform(deform(refpatch,Q,m))[:,layer,handid,sub]
 reg=(x0-coord)*period[...,None]
 loss=sq(reg*to([1.,1.,1.46]))*[20.,108.,245.,404.][stage]
 u=h1[:,layer,handid,digits]
 dz=z[:,layer,handid,digits]
 nearest=edge[:,layer,handid,digits]
 sep=torch.sqrt(relu(nearest)**2+relu(dz.abs()-.025)**2+1.e-7)
 weights=torch.softmax(-sep*40,dim=-1)
 center=(weights[...,None]*u[...,:2]).sum(-2)
 offset=to([[1.03,.195],[10.775,8.74],[11.53,9.27],[14.01,10.51],[15.10,8.88],[4.405,2.059],[4.09,2.28],[4.525,.699],[10.46,8.615],[11.054,9.238]])
 loss+=sq((center-offset)*period[...,None])*[3.,22.,67.,114.][stage]
 loss+=[2.,24.,96.,171.][stage]*sq((dv(center))*torch.minimum(period[1:],period[:-1])[...,None])
 return loss
def auxiliary(stage,h,z,edge,mesh,Q,m,joint,ang):
 # Use a continuous tangent around the card edge: as the finger rolls inside the opening,
 # the separating normal changes from outward to the lower face.
 x=h[:,:,:,:,0];y=h[:,:,:,:,1]
 xu=x[:,:,:,order];yu=y[:,:,:,order];zu=z[:,:,:,order]
 pad=mesh[:,:,order]
 eb=edge[:,:,:,order]
 loss={}
 k=(7.,29.,103.,340.)[stage]
 # The left index initially stabilizes the side seam. A short clearance ramp
 # lets the digit slide below the envelope only after it moves around the edge.
 a=-xu[:,0,1,0].amax(-1)
 loss['leftedge']=k*sq((a-.047)*axrisk)
 loss['leftedge']+=k*posloss((.105+xu[:,0,1,:4].amax(-1))*lx[:,None])
 loss['leftedge']+=k*posloss((.084-torch.maximum(eb[:,0,1,:4],-zu[:,0,1,:4]).amin(-1))*lun[:,None])
 # Prevent thumb and fingernail penetration into the flap.
 loss['under']=k*(posloss((.093-zu[:,2,0,4].amin(-1))*opp)+posloss((.082+zu[:,2,0,0].amax(-1))*rightunder))
 loss['under']+=k*posloss((.100-zu[:,0,0,0].amin(-1))*safeback)
 # Middle finger stays on top of the lid until the card is withdrawn.
 loss['mid']=k*posloss((.092-torch.maximum(eb[:,0,0,1]-.125,zu[:,0,0,1]).amin(-1))*mid)
 # The other two fingertips pass over the right edge, not through it.
 loss['hook']=k*(posloss((.075-(xu[:,0,0,2:4]-width).amin(-1))*around[:,None])+posloss((.088+zu[:,0,0,2:4].amax(-1))*wrap[:,None]))
 loss['zone']=k*posloss((.09-zu[:,1,0].amin(-1))*sm[:,None])
 loss['zone']+=k*posloss((.09-zu[:,1,1,4].amin(-1))*lun)
 # Stabilize the thumb-index pinch once purchased, but allow its observed regrip.
 return loss

def info(u,stage,show=False):
 xyz,H,joint,ang,tw,b,Q,m=forward(u)
 losses={}
 points=torch.cat([xyz[:,:,None],joint.reshape(N,2,20,3)],2)
 delta=(project(points)-observed)*vis[...,None]/28.
 losses['image']=soft(delta)*1.57
 losses['capture']=.116*sq(u[...,3:6])+.056*sq(u[...,6:36])+.068*sq(u[...,36:])+.061*sq(u[...,2])
 foo=torch.cat((ang[:,:,:,:1,:],ang[:,:,:,1:,:]-ang[:,:,:,:-1,:]),3)
 turn=torch.cat((tw[:,:,:,:1],tw[:,:,:,1:]-tw[:,:,:,:-1]),3)
 losses['angles']=440*box(foo[...,0],lo,hi)+580*posloss(foo[...,1].abs()-lateral)+260*posloss(turn.abs()-twlim)
 losses['curl']=4.5*sq(foo[:,:,:4,1:,1])+2.3*sq(foo[:,:,:4,2,0]-.63*foo[:,:,:4,1,0])+.88*sq(turn[:,:,:,1:])
 rel=(joint[:,:,:4,1:].reshape(N,2,12,3)-xyz[:,:,None])@(H@reflect)
 zz=rel[...,2].reshape(N,2,4,3)
 sep=zz[:,:,:3]-zz[:,:,1:]
 limits=to([[1.73,1.25,.73],[1.67,1.21,.79],[1.62,1.29,.87]])
 losses['arch']=116.*posloss(limits-sep)+67.*posloss(.81-(zz[:,:,2,0]-zz[:,:,3,1]))
 cu=(joint[:,:,:,1:]-joint[:,:,:,:-1])[:,:,:,:,None]*ratio[:,None]+joint[:,:,:,:-1,None,:]
 centers=cu.reshape(N,2,60,3)
 ds=torch.cdist(centers,centers,compute_mode='donot_use_mm_for_euclid_dist')
 cp=torch.cdist(centers[:,0],centers[:,1],compute_mode='donot_use_mm_for_euclid_dist')
 losses['self']=(10.,55.,120.,180.)[stage]*(posloss(margin-ds)+posloss(crossmargin-cp))
 tips=joint[:,:,:,-2]+(joint[:,:,:,-1]-joint[:,:,:,-2])*rel0[:,None]
 loc=transform(tips)
 rn=((Q[:,:,[4,7,10,13,16]]@mats[...,None])[...,0])[:,None]@objQ[:,:,None]
 losses['nails']=8.*posloss(.55*length(normal)-(rn*normal).sum(-1))
 losses['target']=sq((loc-aim)*wt*to([1.67,1.65,2.25]))
 rigid=wt.amin(-1,keepdim=True)
 losses['slide']=sq(dv(loc-aim)*torch.minimum(rigid[1:],rigid[:-1]))*11.
 losses['static']=11.*sq((loc[:,1,1,4]-to([3.96,1.49,.83]))*leftlate[:,None])+7.*sq((loc[:,0,1,1]-to([3.79,2.36,-.72]))*leftlate[:,None])
 losses['static']+=7.*sq((loc[:,2,0,4]-aim[:,2,0,4])*rightlate[:,None])+6.*sq((loc[:,2,0,0]-aim[:,2,0,0])*rightlate[:,None])
 losses['stance']=2.8*sq((ang[:,1,0,1,0]-ang[:,1,0,0,0]-.24)*straight)+1.75*sq((ang[:,0,0,1,0]-ang[:,0,0,0,0]-1.11)*rightbend)
 mesh=deform(skin,Q,m)
 pp=mesh[:,:,:len(pads)].reshape(N,2,5,-1,3)
 h=transform(mesh);z,edge=sdf(h)
 z1=z[:,:,:,:len(pads)].reshape(N,3,2,5,-1)
 e1=edge[:,:,:,:len(pads)].reshape(N,3,2,5,-1)
 dz=th.unsqueeze(-1)
 above=torch.maximum(e1,z1-dz);below=torch.maximum(e1,-z1-dz)
 neutral=torch.maximum(e1,z1.abs()-dz)
 near=torch.stack([above.amin(-1),below.amin(-1),neutral.amin(-1),neutral.amin(-1)],-1)
 losses['touch']=(15.,62.,220.,765.)[stage]*sq((near-.04)*press)
 losses['sides']=(7.,26.,96.,162.)[stage]*(posloss((.061-above.amin(-1))*positive)+posloss((.061-below.amin(-1))*negative))
 sep0=torch.maximum(edge,z.abs()-th)
 # Block entry through the closed side seams and the volume between front and back.
 solid=torch.maximum(edge[:,1],torch.maximum(-z[:,0]-BACK,z[:,1]-FRONT))
 losses['collision']=(4.,12.,39.,140.)[stage]*(posloss(.067-sep0)+posloss(.085-solid))
 losses['table']=(6.,24.,90.,235.)[stage]*posloss(.054-mesh[...,2])+(1.,7.,18.,38.)[stage]*sq((pp[...,2].amin(-1)-.085)*table)
 losses['wrist']=6.*posloss(3.37-xyz[...,2])
 losses['smooth']=.22*sq(dv(u))+.92*sq(dd(u))+3.06*sq(dd(points))+1.9*sq(dd(loc))+.19*sq(dv(joint))
 losses['anchor']=fixation(Q,m,h[:,:,:,:len(pads)].reshape(N,3,2,5,-1,3),e1,z1,stage)
 losses['smoothing']=.86*sq(dd(u))+.53*sq(dv(ang))+3.*sq(dd(joint[:,:,:,3]))
 losses.update(auxiliary(stage,h,z,edge,mesh,Q,m,joint,ang))
 if show:
  return dict(loc=npv(loc),near=npv(near),normal=npv(rn),minZ=npv(mesh[...,2].amin(-1)),outside=npv(sep0.amin(-1)),solid=npv(solid.amin(-1)))
 return losses
def run(name,prior='',stages=None):
 u=initial() if not prior else to(np.load(D/(prior+'.npz'))['u'])
 u.requires_grad_(True);start=time.perf_counter();log=[]
 stages=stages or [(1,107),(2,159),(3,238)]
 for phase,loops in stages:
  train=torch.optim.LBFGS([u],lr=.95,max_iter=loops,history_size=38,line_search_fn='strong_wolfe',tolerance_change=1.e-6,tolerance_grad=1.e-7)
  def step():
   train.zero_grad(set_to_none=True)
   costs=info(u,phase);total=sum(costs.values())/N
   total.backward()
   if len(log)%65==0:
    print('step',phase,len(log),round(time.perf_counter()-start,2),'loss',round(float(total.detach()),4), {k:round(float(v.detach())/N,2) for k,v in costs.items() if k in ['image','anchor','self','sides','target','touch','collision','table','slide']},flush=True)
   log.append(1)
   return total
  train.step(step)
  export(u,name+'s'+str(phase))
  with torch.no_grad():np.savez(D/(name+'diag.npz'),**info(u,phase,True))
 export(u,name)
 print('elapsed',time.perf_counter()-start,flush=True)
if __name__=='__main__':run(*sys.argv[1:])
