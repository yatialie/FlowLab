"""Counterfactual only. Refit after granting the distance between the lenses once. Kept separate from every blind output."""
from hands import *
from judge import truth,stats
from hand_score import reference,norm,bend
def test(k):
 d=load(E/(k+'-fit.json'))
 assert sha(S/'hands.py')==d['script']
 f=J/k/'metric.npz';cal=dict(np.load(f))
 assert sha(f)==d['results']['Dynamic']['transforms']
 h=cal['h'].copy();valid=np.isfinite(h[:,0,0]);i=int(np.flatnonzero(valid)[0])
 # No other sample, rotation or direction is taken from the recorded cameras.
 gt=truth(k)
 separation=float(norm(gt[i,:3,3]))
 h[:,:3,3]*=separation/norm(h[i,:3,3])
 a=local(k,'A');b=local(k,'B')
 idx=cal['Bindex'].clip(0,len(h)-1)
 for name in ('x','obs','q','weights','rays','uv','center'):b[name]=b[name][idx]
 z,ok=transform_b(b,h)
 est=fit([a,z]);single=np.load(J/(k+'-A-fit')/'solution.npz')
 for name in ('valid','xyz'):est[name][~ok]=single[name][~ok]
 ref,inside,occ,clear=reference(k)
 p=est['xyz'].astype(float);v=est['valid']
 p[~v]=np.nan
 error=10*norm(((p-p[:,:,:1])-(ref-ref[:,:,:1]))[:,:,4::4])
 wrist=10*norm(p[:,:,0]-ref[:,:,0])
 summary=dict(firstFrame=i,firstSeparationCm=separation,wrist=stats(wrist),hits=int((error<20).sum()),occ=int(((error<20)&occ).sum()),samples=int(error.size),blocked=int(occ.sum()),n=int(v.sum()),flex=float(np.nanmean(abs(bend(p)-bend(ref)))),lock=sha(E/(k+'-fit.json')))
 print(k,summary);save(E/(k+'-distance-only.json'),summary)
if __name__=='__main__':
 for k in sys.argv[1:]:test(k)

