"""Feasibility diagnostics for bimanual penetration constraints."""
from clearance import *
from rigid import cost_filter
def available(folder,key='continuous'):
 folder=Path(folder);m=dict(np.load(folder/(key+'.npz')));issues=read_json(folder/(key+'-between.json'))['intersections']
 for a,b,y in windows(m,issues):
  loc=localize(m,a,b);z,f,v=sample_matrices(loc,None,8);hits=collisions(z,v)
  if not hits.any():continue
  target=loc['kps'][:,:,::4].mean(2);axis=unit(target.mean((0,1)));dir=directions(target,400)
  amp=np.arange(.1,6.5,.15)
  bank=(dir[None]*amp[:,None,None]).reshape(-1,3);env=np.interp(f,np.arange(len(y)),y)
  ids=np.argsort(-hits)[:min(7,np.count_nonzero(hits))]
  k=query(z[ids],bank,env[ids])
  bank=bank[(k==0).all(0)]
  k=query(z,bank,env)
  bank=bank[(k==0).all(0)]
  if not len(bank):print('no full',a,b);continue
  rank=cost_filter(loc,bank,y,m['focal'],m['size'],m['fps'],4.35)
  print('samples',a,b,len(bank),len(rank))
  kp=loc['kps'][:,:,::4];base=project(kp,m['focal'],m['size'])
  for d in [np.argmin(norm(bank)),np.argmin(norm(np.cross(bank,axis))+.24*norm(bank))]:
   delta=bank[d]*y[:,None,None]*np.array([.5,-.5])[None,:,None]
   disp=norm(project(kp+delta[:,:,None],m['focal'],m['size'])-base)
   print(bank[d].round(3),'projection',np.percentile(disp,[50,95,100]).round(2),'v',norm(np.diff(delta,axis=0)).max()*m['fps'],'a',norm(np.diff(delta,n=2,axis=0)).max()*m['fps']**2)
if __name__=='__main__':available(*sys.argv[1:])