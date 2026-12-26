"""Post-fit 6DoF evaluation, using separately recorded player camera vectors per UE game frame."""
from dual import *
from track import intervals,pose
import csv
tags=['static','one','cap','wall','direct','hybrid','delay-4','delay-2','delay-1','delay+1','delay+2','delay+4']
def truth(k):
 out=[]
 for cam in 'AB':
  folder=B/(k+'-'+cam);receipt=load(folder/'verified.json')
  assert receipt['views']==sha(folder/'views.bin') and receipt['poses']==sha(folder/'poses.bin')
  out.append(readcam(folder/'views.bin'))
 (a,pa),(b,pb)=out
 assert sha(B/(k+'-A')/'poses.bin')==sha(B/(k+'-B')/'poses.bin')
 assert abs(pb-pb[:1]).max()<1.e-8 and abs(b-b[:1]).max()<1.e-8
 bt=b.transpose(0,2,1)
 T=np.repeat(np.eye(4)[None],len(a),0)
 T[:,:3,:3]=bt@a;T[:,:3,3]=np.einsum('nij,nj->ni',bt,pa-pb)
 return T
def get(k,w=3840):
 path=E/f'{k}-{w}-calibration.npz'
 stamp=load(path.with_suffix('.json'))
 assert sha(path)==stamp['output'] and stamp['registration']['solver']==sha(S/'track.py')
 for c in 'AB':
  assert sha(D/'Original'/(k+'-'+c+'.mp4'))==load(I/(k+'.json'))[c]
  assert stamp['test']['AB'.index(c)]==sha(J/f'{k}-{c}-{w}-pixels.json')
 return dict(np.load(path))
def norm(z):return np.linalg.norm(z,axis=-1)
def err(h,gt):
 valid=np.isfinite(h).all((1,2))
 out=np.full((len(h),3),np.nan)
 if not valid.any():return out
 r=h[valid,:3,:3];real=gt[valid,:3,:3]
 t=h[valid,:3,3]-gt[valid,:3,3]
 out[valid,0]=10*norm(t)
 out[valid,1]=np.degrees(Rot.from_matrix(r@real.transpose(0,2,1)).magnitude())
 # Five validation probes in the moving camera, 50 cm ahead. This does not score hand reconstruction.
 pts=np.array([[0,0,50],[-10,0,50],[10,0,50],[0,-10,50],[0,10,50]],float)
 diff=pts@(r-real).transpose(0,2,1)+t[:,None,:]
 out[valid,2]=10*np.sqrt(np.mean(norm(diff)**2,axis=1))
 return out
def metrics(data):
 x=data[np.isfinite(data)]
 if not len(x):return None
 return dict(n=len(x),median=float(np.median(x)),p90=float(np.percentile(x,90)),max=float(np.max(x)),mean=float(np.mean(x)))
def summary(z):
 ok=np.isfinite(z[:,0])
 return dict(directOrInterpolated=int(ok.sum()),n=len(z),missing=int((~ok).sum()),within10=int((z[:,2]<10).sum()),origin=metrics(z[:,0]),angle=metrics(z[:,1]),probe=metrics(z[:,2]))
def motion(gt):
 x=gt[:,:3,3];m=gt[:,:3,:3]
 a=Rot.from_matrix(m@m[0].T).magnitude()
 v=Rot.from_matrix(m[1:]@m[:-1].transpose(0,2,1)).magnitude()
 return dict(travelCm=float(norm(np.diff(x,axis=0)).sum()),speedCmS=float(norm(np.diff(x,axis=0)).max()*60),offsetCm=float(norm(x-x[0]).max()),rotationDeg=float(np.degrees(a.max())),speedDegS=float(np.degrees(v.max())*60))
def label(z):
 return [round(float(t),6) if np.isfinite(t) else '' for t in z]
def review(clips):
 db={}
 for w in [3840,1920]:
  bank={};allstates=[];results={}
  with (E/f'camera-{w}.csv').open('w',newline='',encoding='utf-8-sig')as file:
   wr=csv.writer(file)
   wr.writerow(['clip','frame','seconds','wallCodes','headCodes','wallRms','headRms','originDisagreeMm','rotationDisagreeDeg','state','reason']+[k+'_'+m for k in tags for m in ['positionMm','angleDeg','probeRmsMm']])
   for k in clips:
    gt=truth(k);d=get(k,w);s=d['status'];allstates.append(s)
    assert len(s)==len(gt)
    errors={tag:err(d[tag],gt) for tag in tags}
    stats={tag:summary(z)for tag,z in errors.items()}
    stats['motion']=motion(gt);stats['states']=np.bincount(s,minlength=5).tolist()
    stats['intervals']={str(i):[[int(a),int(b-1)] for a,b in intervals(s==i)]for i in range(5)}
    stats['conflict']=int((d['reason']=='conflict').sum())
    bank[k]=errors
    for i in range(len(gt)):
     wr.writerow([k,i,round(i/60,6),*d['counts'][i],*label(d['rms'][i]),*label(d['agree'][i]),int(s[i]),d['reason'][i],*[v for tag in tags for v in label(errors[tag][i])]])
    results[k]=stats
    print(w,k,stats['states'],stats['motion'])
   for title,which in [('actions',[k for k in clips if k in M]),('all',clips)]:
    if not which:continue
    results[title]={tag:summary(np.concatenate([bank[k][tag]for k in which]))for tag in tags}
    results[title]['states']=np.sum([results[k]['states'] for k in which],0).tolist()
  db[str(w)]=results
  for tag in tags:
   x=results['all'][tag]
   print(w,tag,x['directOrInterpolated'],x['within10'],[round(x[m][stat],3)if x[m] else None for m in ('origin','angle','probe')for stat in ('median','p90','max')])
 if list(clips)==list(SCENES[1:]):save(E/'spatial.json',db)
if __name__=='__main__':review(sys.argv[1:] or SCENES[1:])

