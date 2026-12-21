"""Between-frame validation using the same local quaternion interpolation as PoseableMesh playback."""
from skincheck import *
def intr(m,alpha,meshthreads=4):
 _,_,p,q=resolve(m)
 valid=m['valid'];q=Rot.from_matrix(q.reshape(-1,3,3)).as_quat().reshape(len(p),-1,4)
 q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1,keepdims=True)<0,-1.,1.),axis=0)
 if alpha==0:ii=np.arange(len(p));valid=valid[ii]
 else:ii=np.flatnonzero(~m['cuts'][1:]);valid=valid[1:][ii]&valid[:-1][ii]
 if len(ii)==0:return [],[]
 a=(1.-alpha)*q[ii]+alpha*q[np.minimum(ii+1,len(q)-1)]
 P=(1.-alpha)*p[ii]+alpha*p[np.minimum(ii+1,len(q)-1)]
 Q=Rot.from_quat(a.reshape(-1,4)).as_matrix().reshape(len(a),len(names),3,3)
 for j in [1,0,*range(2,per_arm),per_arm+1,per_arm,*range(per_arm+2,len(names))]:
  pa=par[j]
  if pa<0:continue
  P[:,j]=P[:,pa]+(Q[:,pa]@P[:,j,:,None])[...,0]
  Q[:,j]=Q[:,pa]@Q[:,j]
 chk=run(mtx(P,Q),valid,threads=meshthreads)[:,:,0]
 f,pair=np.nonzero(chk)
 data=np.stack([ii[f],pair,chk[f,pair]],1)
 return data,len(ii)
def main(file,steps=2):
 file=Path(file);m=dict(np.load(file));res=[];errors=[]
 for alpha in np.arange(steps)/steps:
  result,n=intr(m,alpha)
  if not n:continue
  res.append(dict(offset=float(alpha),tested=int(n),hitFrames=len(np.unique(result[:,0])),peakPairs=int(result[:,2].max(initial=0))))
  print(file, res[-1],flush=True)
  errors.extend([[int(i),float(alpha),int(a),int(b)] for i,a,b in result])
 (file.parent/(file.stem+'-between.json')).write_text(json.dumps(dict(samples=res,intersections=errors),indent=1))
if __name__=='__main__':
 for f in sys.argv[2:]:main(f,int(sys.argv[1]))