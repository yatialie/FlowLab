from polish8 import *
from clearance import query,directions
def probe(path):
 folder=Path(path);m=dict(np.load(folder/'safe.npz'));issues=json.loads((folder/'delivery-between.json').read_text())['intersections']
 hot=np.array(sorted({i+t for i,t,k,c in issues if k>=56}));g0=np.split(hot,np.flatnonzero(np.diff(hot)>.95)+1)
 for window in g0:
  i=int(window[0]);j=int(window[-1]+1);ids=np.arange(i-13,j+14)
  sub=localize(m,int(ids[0]),int(ids[-1]+1))
  q,t,ok=sample_matrices(sub,None,8);k=collisions(q,ok)
  if not k.any():continue
  focus=(t+ids[0]>=window[0])&(t+ids[0]<=window[-1]);base=np.where((k>0)&focus)[0]
  if not len(base):continue
  dirs=directions(sub['kps'][:,:,::4].mean(2),240)
  options=(np.arange(.12,3.75,.12)[:,None,None]*dirs[None]).reshape(-1,3)
  print('window',i,j,len(base),flush=True)
  for width in (3,5,8,12):
   y=.5+.5*np.cos(np.pi*np.clip(np.maximum(i-ids,ids-j)/width,0.,1.))
   env=np.interp(t,np.arange(len(y)),y)
   keep=query(q[base],options,env[base]).sum(0)==0;more=options[keep]
   if not len(more):print('none');continue
   test=ok.all(1)&(env>.0001)&(focus|(k==0));feasible=query(q[test],more,env[test]).sum(0)==0
   if not feasible.any():print('infeasible');continue
   z=more[feasible];px=sub['kps'][:,:,::4];pix=project(px,m['focal'],m['size'])
   mv=z[:,None,None]*y[None,:,None,None]*np.array([.5,-.5])[None,None,:,None]
   uv=project(px[None]+mv[:,:,:,None],m['focal'],m['size']);dif=norm(uv-pix)
   peak=dif.max((1,2,3));speed=norm(np.diff(mv,axis=1)).max((1,2))*60.
   acc=norm(np.diff(mv,n=2,axis=1)).max((1,2))*3600
   z0=(peak+.2*speed).argmin()
   print(width,len(z),'best',z[z0].round(2),'mean',round(float(np.mean(dif[z0])),1),'peak PX',round(float(peak[z0]),2),'speed',round(float(speed[z0]),1),'acc',round(float(acc[z0]),1),'mm',round(float(5*norm(z[z0])),1),flush=True)
if __name__=='__main__':probe(sys.argv[1])