"""Post-fit 6-DoF metrics. Only the isolated sensor simulator and evaluation use UE scene camera readback."""
from dual import *
def norm(z):return np.linalg.norm(z,axis=-1)
def stats(x):
 y=x[np.isfinite(x)]
 return dict(n=len(y),median=float(np.median(y)),p90=float(np.percentile(y,90)),maximum=float(np.max(y))) if len(y) else None
def truth(k):
 a,b=B/(k+'-A'),B/(k+'-B')
 assert sha(a/'poses.bin')==sha(b/'poses.bin')
 for f in (a,b):assert load(f/'verified.json')['views']==sha(f/'views.bin')
 x,t=readcam(a/'views.bin');y,u=readcam(b/'views.bin')
 assert np.max(abs(u-u[0]))<1e-6 and np.max(abs(y-y[0]))<1e-6
 h=np.tile(np.eye(4),(len(x),1,1));h[:,:3,:3]=y.transpose(0,2,1)@x
 h[:,:3,3]=np.einsum('nji,nj->ni',y,t-u)
 return h
def errors(h,gt):
 out=np.full((len(gt),3),np.nan)
 valid=np.isfinite(h).all(axis=(1,2))
 r=h[valid,:3,:3];real=gt[valid,:3,:3];t=h[valid,:3,3]-gt[valid,:3,3]
 out[valid,0]=norm(t)*10;out[valid,1]=np.rad2deg(Rot.from_matrix(r@real.transpose(0,2,1)).magnitude())
 pts=np.array([[0,0,50],[10,0,50],[-10,0,50],[0,10,50],[0,-10,50]])
 out[valid,2]=np.sqrt((norm(pts@(r-real).transpose(0,2,1)+t[:,None])**2).mean(1))*10
 return out
def details(err):
 return {**{name:stats(err[:,j])for j,name in enumerate(['origin','deg','probe'])},'under10':int((err[:,2]<10).sum()),'total':len(err)}
def main():
 rows={}
 for k in SCENES:
  gt=truth(k);cases={}
  for level in ('ideal','base','stress'):
   p=np.load(E/f'{k}-{level}-poses.npz')
   for name in (['Wall','AR','Corrected','Aligned']if level=='base'else ['Aligned']):
    tag=level+'-'+name
    cases[tag]=errors(p[name],gt)
   if level=='base':
    for n in (-1,1):
     z=np.roll(p['Aligned'],n,0);z[0 if n>0 else -1]=np.nan
     cases['lag'+str(n)]=errors(z,gt)
    cases['First']=errors(np.repeat(p['Aligned'][:1],len(gt),axis=0),gt)
  rows[k]=cases
  np.savez_compressed(E/(k+'-spatial.npz'),**cases)
 for name,clips in [('actions',M),('all',SCENES)]:
  rows[name]={tag:np.concatenate([rows[k][tag] for k in clips])for tag in rows[M[0]]}
 result={k:{m:details(g)for m,g in d.items()}for k,d in rows.items()}
 save(E/'spatial.json',result)
 for key,z in result['all'].items():print(key,z['probe']['n'],round(z['origin']['median'],2),round(z['deg']['median'],3),round(z['probe']['median'],2),round(z['probe']['p90'],2),z['under10'])
if __name__=='__main__':main()

