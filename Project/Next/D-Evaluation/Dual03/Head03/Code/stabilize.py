"""R3. Apply a continuous, evidence-weighted rigid shift at the palm, never transfer a surface measurement directly to a finger."""
from palm import *
from scipy.spatial.transform import Rotation
from hand_score import reference
def robust(k,base='A',coarse='depth'):
 sim=k in SCENES;root=L/'Recordings'/k
 meta=np.load(root/('base.npz'if sim else 'timing.npz'));t=meta['time']
 r=np.load(J/(k+'-'+base+'-fit/solution.npz'));p=r['xyz'].astype(float);v=r['valid']
 if coarse=='depth':
  z=np.load(J/(k+'-'+base+'-palm.npz'));first=z['xyz'];use=z['use']
 else:first,use=palm(k,base,coarse,False)
 s=p[:,:,palms].mean(2);ray=s/np.maximum(s[...,2:],1.)
 normal=unit(np.cross(p[:,:,5]-p[:,:,17],p[:,:,9]-p[:,:,0]))
 view=abs((normal*unit(s)).sum(2))
 extent=np.median(norm(p[:,:,8::4]-p[:,:,:1])/norm(p[:,:,5::4]-p[:,:,:1]).clip(2),2)
 delta=first[:,:,0,2]-p[:,:,0,2]
 # Reduce edge-on palms and avoid using a closed fist's finger surfaces as the palm.
 evidence=np.clip((view-.36)/.30,0,1)*np.clip((extent-1.10)/.4,0,1)*use
 evidence*=1/(1+(np.abs(delta)/6.)**4)
 # Short, timestamp-based offline filter. Window centers and cutoffs are common to all takes.
 out=np.zeros_like(delta);state=np.zeros_like(delta,dtype='u1')
 for h in (0,1):
  for start,end in spans(v[:,h]):
   for i in range(start,end):
    sl=slice(max(start,i-12),min(end,i+13))
    dt=np.abs(t[sl]-t[i])
    wt=np.exp(-.5*(dt/.074)**2)*(dt<.18)
    q=evidence[sl,h];x=delta[sl,h]
    val=wt*q
    if val.sum()<=1.e-7:continue
    # Robustly suppress isolated bad returns. Loss of confidence fades over real time.
    sort=np.argsort(x);ref=x[sort][np.searchsorted(np.cumsum(val[sort]),.5*val.sum())]
    a=val/(1+((x-ref)/1.8)**2)
    out[i,h]=np.average(x,weights=a)*min(1.,(val.sum()/wt.sum())/.72)
    if abs(out[i,h])>.03:state[i,h]=2 if evidence[i,h]>.05 else 1
    else:out[i,h]=0.
 if base=='Motion':
  out[r['direct'][1]]=0;state[r['direct'][1]]=0
 adjusted=p+ray[:,:,None,:]*out[...,None,None]
 assert np.abs((p-p[:,:,:1])-(adjusted-adjusted[:,:,:1])).max()<1.e-7
 return adjusted,state,out
def take(k):
 root=L/'Recordings'/k;od=np.load(root/'timing.npz');t=od['time']
 folder=D/'Cases'/k
 meta=load(folder/'status.json');s=0 if meta['primary']=='L'else 1
 primary=np.load(folder/'hand.npz')['valid']
 pp,st,delta=robust(k)
 # Keep the source solution unmasked for UE rebinding, use the primary mask for presentation and export.
 solution=J/(k+'-Stable');solution.mkdir(exist_ok=True)
 np.savez_compressed(solution/'solution.npz',xyz=pp,valid=primary)
 save(solution/'receipt.json',dict(solution=sha(solution/'solution.npz'),script=sha(Path(__file__)),inputs=[sha(J/(k+'-A-palm.npz')),sha(folder/'hand.npz')]))
 wp=world(pp,od);local=pp.copy();local[~primary]=np.nan;wp[~primary]=np.nan
 status=np.where(primary,st,0).astype('uint8')
 np.savez_compressed(folder/'tracked.npz',time=t,frameId=od['ids'],world_m=wp/100,camera_m=local/100,valid=primary,depth_state=status,R=od['R'],camera_center_m=od['center']/100,K=od['K'])
 with (folder/'tracked.csv').open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f);wr.writerow('frame,time_s,side,joint,source,world_x_m,world_y_m,world_z_m,camera_x_m,camera_y_m,camera_z_m'.split(','))
  for i in range(len(t)):
   for j in range(21):
    xyz=np.r_[wp[i,s,j],local[i,s,j]]/100
    wr.writerow([int(od['ids'][i]),round(t[i],7),'LR'[s],j,['RGB','temporal-depth','measured-depth'][st[i,s]]if primary[i,s]else 'missing',*[round(float(x),7)if np.isfinite(x)else '' for x in xyz]])
 active=primary[:,s];y=wp[:,s][:,palms].mean(1)
 u=np.load(J/(k+'-quality.npz'));vel={}
 for label,pos in [('A',u['worldRGB']),('R2',u['worldPalm']),('R3',y)]:
  vel[label]=summary(10*norm(np.diff(pos,axis=0))[active[1:]&active[:-1]])
 rec=dict(n=len(t),direct=int(((status==2)&primary).sum()),temporal=int(((status==1)&primary).sum()),rgb=int(((status==0)&primary).sum()),missing=int((~active).sum()),step=vel,source=sha(folder/'tracked.npz'),csv=sha(folder/'tracked.csv'))
 if k=='Cup':
  for a,b in [(0,400),(0,120),(120,360),(420,540)]:
   subset=y[a:b][active[a:b]]
   rec[str(a)+'-'+str(b)]=summary(10*norm(subset-np.median(subset,axis=0)))
 print(k,rec)
 save(folder/'tracked.json',rec)
def test():
 out={}
 for clip in SCENES:
  ref=reference(clip)[0];rows={}
  for method in ['A','Motion']:
   g=np.load(J/(clip+'-'+method+'-fit/solution.npz'));x=g['xyz'].astype(float);ok=g['valid']
   base=10*norm(x[:,:,0]-ref[:,:,0])
   for level in ['depth','rough']:
    u,state,_=robust(clip,method,level)
    err=10*norm(u[:,:,0]-ref[:,:,0])
    rows[method+'-'+level]=dict(n=int(ok.sum()),used=int((state>0).sum()),before=summary(base[ok]),after=summary(err[ok]),better=int(((err<base)&(state>0)).sum()),worse=int(((err>base)&(state>0)).sum()))
    print(clip,method,level,(state>0).sum(),np.median(base[ok]),np.median(err[ok]))
  out[clip]=rows
 save(E/'rigid-UE.json',out)
if __name__=='__main__':
 for k in sys.argv[1:]or ['Phone','Cup']:take(k)
 test()

