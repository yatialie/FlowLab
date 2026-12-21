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
# Active set from full resolution triangle tests, including nail pieces.
from pathlib import Path
sname=sys.argv[2] if len(sys.argv)>=3 else "pass2"
active=np.load(D/('active-'+sname+'.npy'))
active|=np.load(D/'active-pass2.npy')
pads=[];prox=[]
size=min(1550,max(int(np.sum((g==4+3*i)&active&~hor)) for i in range(5)))
for j in range(5):
 group=(g==4+3*j)&~hor
 opt=np.flatnonzero(group&active)
 if len(opt)<size:opt=np.r_[opt,rng.choice(np.flatnonzero(group&~active),size-len(opt),replace=False)]
 if len(opt)>size:opt=rng.choice(opt,size,replace=False)
 pads.extend(opt.tolist());active[opt]=False
prox=np.flatnonzero(active).tolist()
pick=np.array(pads+prox);skin=projector(pick)
print('Dense fit',size,len(pick),flush=True)
# Anchors chosen on actual distal pads and measured in rest-sheet coordinates.
# Sliding and regrip windows intentionally fade out the tangential constraints.
anchor_ids=[5980,16391,4407,5923,16441,7633,14456]
lockproj=projector(np.array(anchor_ids))
lockside=index([1,1,0,0,0,1,1])
lockcol=torch.arange(len(anchor_ids),device=device)
fixed=to([[.45,13.38,.070],[.75,7.7,.064],[3.755,-.045,.040],[5.431,8.61,-.056],[6.874,7.17,-.065],[1.51,4.36,.065],[1.29,5.45,-.065]])
lockweights=to(np.stack([1-ease(500,513),1-ease(500,513),gate(517,524,574,581),gate(517,525,578,588),gate(519,525,577,588),ease(560,571),ease(562,572)],1))
def anchoring(Q,m,stage):
 pad=deform(lockproj,Q,m)
 uv,z,edge=relative(pad)
 uvh=torch.cat((uv[...,:2],z[...,None]),-1)
 points=uvh[:,lockside,lockcol]
 weight=to([[1.,1.,.67],[1.,1.,1],[1.,.72,.73],[1.,1.,.61],[1.,1.,.61],[1.,1.,1.],[1.,1.,1.]])
 return [26.,95.,183.,258.][stage]*sq((points-fixed)*lockweights[...,None]*weight)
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
# Stable clasp normals at the top and at the two independent paper rims.
# Tilt the supporting half-space as the finger wraps beneath the crease.
alpha=np.full((N,2,5),90.)
alpha[:,0,0]=90.-87*ease(499,516)-34*ease(516,529)-19*ease(574,595)
alpha[:,0,1]=90.-86*ease(501,515)-48*ease(515,530)-14*ease(570,590)
alpha[:,0,2:4]=90.
alpha[:,0,4]=90.-85*ease(500,515)+85*ease(576,588)
alpha[:,1,1:4]=90.-178*ease(539,556)[:,None]
cs=to(np.cos(np.radians(alpha)))[...,None];ss=to(np.sin(np.radians(alpha)))[...,None]
active2=np.zeros((N,2,5))
active2[:,0,0]=1.-gate(492,497,501,509)
active2[:,0,1]=ease(504,511)
active2[:,0,4]=gate(500,506,579,586)+ease(588,594)
active2[:,1,4]=1.-gate(530,540,559,566)
active2[:,1,0]=1.-ease(528,537)
active2[:,1,1]=.65*ease(555,565)
active2[:,1,2]=ease(557,564)
planew=to(active2)
shouldroll=to(gate(501,513,579,598))
low0=to(1.-ease(494,508))
steady0=to(1.-ease(502,514))
steady1=to(gate(517,525,571,580))
steady2=to(ease(562,572))
cbase=(weight.amax(-1)>0).float()
def nuanced(xyz,joint,ang,H,lc,loc,rn,pp,h1,z1,stage):
 losses={}
 # Avoid knuckle collision. Preserve anatomical finger order relative to the metacarpal arch.
 rel=(joint[:,:,:4,1:].reshape(N,2,12,3)-xyz[:,:,None])@(H@reflect)
 zz=rel[...,2].reshape(N,2,4,3)
 sep=zz[:,:,:3]-zz[:,:,1:]
 limits=to([[1.76,1.22,.72],[1.65,1.25,.78],[1.63,1.30,.88]])
 losses['arch']=123.*posloss(limits-sep)+90*posloss(.82-(zz[:,:,2,0]-zz[:,:,3,1]))
 losses['spread']=8.*posloss(.87-sep)
 # Prefer a curved index that cradles the paper instead of a hyperextended finger.
 a=ang[:,0,:4,:,0]
 corr=torch.stack([a[:,0,1]-.87,a[:,0,2]-1.89,a[:,1,1]-1.52,a[:,1,2]-2.07,a[:,2,1]-1.33,a[:,2,2]-1.91],1)
 losses['gather']=7.4*sq(corr*shouldroll[:,None])+8.3*sq((rn[:,0,0,2]+.49)*shouldroll)
 losses['raise']=1.34*sq(relu(xyz[:,0,2]-p[:,2]-6.11)*shouldroll)
 losses['brace']=sq((loc[:,1,[0,4],:]-to([[.46,13.1,.685],[.82,7.98,.77]]))*steady0[:,None,None])*31.
 losses['brace']+=sq((loc[:,0,[0,1,4],:]-to([[5.47,9.05,-.56],[7.12,7.23,-.64],[3.75,-.74,.12]]))*steady1[:,None,None])*12.
 losses['brace']+=sq((loc[:,1,[2,4],:]-to([[1.24,5.31,-.68],[1.32,4.18,.78]]))*steady2[:,None,None])*22.
 # Each finger faces a distinct rim. Near the corners, this also prevents the
 # triangle edge from going straight through between sampled surface vertices.
 u,vv=h1[...,0],h1[...,1]
 fedge=((u+vv-S)*.70710678)
 rim=torch.stack((torch.cat([fedge[:,0,:4],-vv[:,0,4:]],1),-u[:,1]),1)
 margin=(cs*rim+ss*z1-.035*ss.abs()).amin(-1)
 lossplane=(margin-.034)*planew
 losses['rim']=sq(lossplane)*[6.,49.,183.,754.][stage]
 # The thumb must rotate on the radial side of the hand during release.
 hc=to(gate(529,539,550,558))
 losses['leftbase']=hc.dot(relu(.30-ang[:,1,4,0,0])**2)*95.+sq((ang[:,1,4,0,0]-.59)*hc)*19.
 losses['leftbase']+=sq((loc[:,1,4]-to([-.3,7.,2.60]))*hc[:,None]*to([.65,.42,.62]))*2.1
 # Match velocity and spread while maintaining the fixed contacts.
 losses['temporal2']=2.2*sq(dd(ang))+30*sq(dd(xyz))+26.8*sq(dd(joint[:,:,:,3]))
 return losses

# A patch rolls on curved skin. In addition to tracking the same material point,
# regularize the centre of pressure of the participating patch.
targetcenter=to([[.456,13.46],[.745,7.69],[3.803,-.05],[5.458,8.595],[6.90,7.182],[1.512,4.40],[1.34,5.44]])
ctype=index([0,4,4,0,1,4,2])
def patchloss(h1,z1,e1,stage):
 # tangential slip is restricted only within annotated stable windows
 pts=h1[:,lockside,ctype]
 edge=e1[:,lockside,ctype];off=z1[:,lockside,ctype]
 close=torch.sqrt(relu(edge).square()+relu(off.abs()-.035).square()+1.e-7)
 mask=torch.softmax(-close*35.,dim=-1)
 centroid=(mask[...,None]*pts[...,:2]).sum(-2)
 return sq((centroid-targetcenter)*lockweights[...,None])*[2.,6.,24.,54.][stage]
def info(u,stage,diagnose=False):
 xyz,H,joint,ang,tw,b,Q,m=forward(u)
 points=torch.cat([xyz[:,:,None],joint.reshape(N,2,20,3)],2)
 delta=(project(points)-observed)*vis[...,None]/17.4
 losses={}
 losses['xy']=soft(delta)*1.83
 losses['prior']=.11*sq(u[...,3:6])+.054*sq(u[...,6:36])+.064*sq(u[...,36:])+.106*sq(u[...,2])
 # Anatomical limits for MCP/PIP/DIP flexion and relative side deviation.
 foo=torch.cat((ang[:,:,:,:1,:],ang[:,:,:,1:,:]-ang[:,:,:,:-1,:]),3)
 turn=torch.cat((tw[:,:,:,:1],tw[:,:,:,1:]-tw[:,:,:,:-1]),3)
 losses['bounds']=440*box(foo[...,0],lo,hi)+580*posloss(foo[...,1].abs()-lateral)+290*posloss(turn.abs()-twlim)
 losses['curl']=4.4*sq(foo[:,:,:4,1:,1])+2.84*sq(foo[:,:,:4,2,0]-.6*foo[:,:,:4,1,0])+.95*sq(turn[:,:,:,1:])
 # Opposed contact zones. The nearest skin patch is solved against the bent sheet geometry.
 mesh=deform(skin,Q,m)
 pp=mesh[:,:,:len(pads)].reshape(N,2,5,-1,3)
 samples=joint[:,:,:,-2]+(joint[:,:,:,-1]-joint[:,:,:,-2])*rel0[:,None]
 lc,height,edge=relative(samples)
 loc=torch.cat([lc[...,:2],height[...,None]],-1)
 rn=(Q[:,:,[4,7,10,13,16]]@mats[...,None])[...,0]@q[:,None]
 losses['roll']=7.8*posloss(.56*length(norm)-(rn*norm).sum(-1))*1.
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
 losses['touch']=(20.,140.,350.,900.)[stage]*sq((close-.034)*tags)
 losses['side']=(1.5,9.,25.,48.)[stage]*(posloss((.049-sl.amin(-1))*upper)+posloss((.049-sd.amin(-1))*lower))
 losses['gap']=(12.,27.,90.,300.)[stage]*posloss(.058-torch.maximum(ed,z.abs()-.035))
 losses['table']=(10.,42.,145.,480.)[stage]*posloss(.048-mesh[...,2])
 losses['rest']=(2.,20.,42.,55.)[stage]*sq((pp[...,2].amin(-1)-.073)*desk)
 losses['wrist']=6.*posloss(3.27-xyz[...,2])
 losses['temporal']=.26*sq(dv(u))+2.1*sq(dd(u))+7.6*sq(dd(points))+2.95*sq(dd(loc))
 losses['anchors']=anchoring(Q,m,stage)+patchloss(h1,z1,e1,stage)
 losses['fore']=3.9*sq(dd(H))+5.3*sq(dd(tw))+5.6*sq(dv(ang))+.9*sq(dv(xyz))
 losses.update(nuanced(xyz,joint,ang,H,lc,loc,rn,pp,h1,z1,stage))
 # Maintain the nearly flat pose at the start, then follow the closure in the take.
 spreadhold=to(1-ease(515,535))
 clear=to(1-ease(488,501))
 midz=joint[:,1,0,1,2]-joint[:,1,0,3,2]
 lefti=ang[:,1,0,:,0]
 losses['knuckles']=9.*sq((midz-.61)*spreadhold)+30.*sq((lefti[:,1]-lefti[:,0]-.21)*spreadhold)+7.*sq((lefti[:,2]-lefti[:,1]+.054)*spreadhold)
 losses['knuckles']+=14.*sq((ang[:,0,0,1,0]-ang[:,0,0,0,0]-.27)*clear)
 losses['knuckles']+=10.*sq((ang[:,1,0,1,0]-ang[:,1,0,0,0]-.43)*steady2)
 losses['knuckles']+=8.*sq((ang[:,1,0,0,1]-.345)*spreadhold)
 losses['knuckles']+=20.*sq(relu(ang[:,1,3,0,1]-.307))
 losses['kinetics']=.42*sq(dv(joint))+.65*sq(dv(joint[:,:,:,3]))+32*sq(dd(joint[:,:,:,3]))
 # Thumb pad rolls under the short edge; favor the facing of the visible nail,
 # including during partial occlusion in the overhead reference.
 braceT=to(gate(504,517,574,587))
 nt=(Q[:,0,16]@mats[4,:,None])[...,0]
 vt=unit(joint[:,0,4,3]-joint[:,0,4,2])
 losses['tipview']=17.5*sq((nt-to([-.48,-.365,.794]))*braceT[:,None])+10.*sq((vt-to([-.755,-.255,-.6]))*braceT[:,None])
 losses['twistR']=3.1*sq(dv(nt))+19.*sq(dd(nt))
 if diagnose:
  return dict(loc=npv(loc),close=npv(close),meshmin=npv(mesh[...,2].amin(-1)),normal=npv(rn),ds=npv((ds-margin).amin((-1,-2))),cp=npv((cp-crossmargin).amin((-1,-2))),uv=npv(project(points)),rad=npv(centers),points=npv(points),maximum=npv(torch.maximum(ed,z.abs()-.035).amin(-1)))
 return losses
def run(name='pass1',prior='',stages=None):
 u=initial() if not prior else to(np.load(D/(prior+'.npz'))['u'])
 u.requires_grad_(True);start=time.perf_counter();record=[]
 for phase,loops in (stages or [(0,125),(1,160),(2,175),(3,265)]):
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
