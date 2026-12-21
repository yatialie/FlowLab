"""Matched post-hoc comparison of the old and new fixed rigs. All three axes use centimetres."""
from synthetic_ue import *
import shutil
from scipy.stats import binned_statistic
def prior():
 old=R.parent/'AutoHands';work=D/'Before';work.mkdir(exist_ok=True)
 for f in ['fusion.npz','optics.json']:shutil.copyfile(D/'Run'/f,work/f)
 for script,args in [('sleeve',[OUT,work]),('solve',[work,'motion']),('separate',[work,'motion','play']),('stabilize',[work]),('subcheck',[4,work/'final.npz'])]:
  print('BASELINE',script,flush=True)
  sp.run([sys.executable,'-u',str(old/'Tools'/(script+'.py')),*map(str,args)],cwd=old,env={**os.environ,'AUTO_DEVICE':'cpu'},check=True)
def read_scores():
 leaf=load(Q/'reprojection_end.json')['leaf'];current=D/'Run/Selected'/leaf;before=D/'Before';source=R/'Runs/Arcade/Selected/Rechecked'
 assert sha(before/'fusion.npz')==sha(D/'Run/fusion.npz')
 assert sha(current/'delivery.npz')==load(Q/'reprojection_end.json')['rig']
 # Both versions have the same geometry for the fingertip anchors.
 for name in ('J','E'):
  assert np.allclose(np.load(R/'Assets/template.npz')[name],np.load(R.parent/'AutoHands/Assets/template.npz')[name])
 panel=np.load(D/'panels.npz');rows,polys=panel['rows'],panel['polys']
 clean,hidden=[np.flatnonzero((rows[:,0]>=0)&(rows[:,1]==k))for k in (0,1)]
 ref=rows[clean,0];assert np.array_equal(ref,rows[hidden,0])
 x=dict(np.load(source/'delivery.npz'))
 perm=np.argsort(np.r_[0,5:21,1:5]);tips=[4,8,12,16,20]
 def points(q):return q['kps'][:,::-1][:,:,perm]/100.
 def angle(y):
  tips0=y[:,:,4::4]-y[:,:,1::4]
  return tips0/norm(tips0)[...,None].clip(1.e-7)
 t=points(x)[ref];wh=x['size']
 uv=project(t,x['focal'],wh)
 inside=(uv>=0).all(-1)&(uv<wh).all(-1)&(t[...,2]>.05)&x['valid'][ref,::-1,None]
 mask=(inside.sum(-1)>=8)[...,None]&inside[:,:,tips]
 relevant=mask&inside[:,:,:1]
 cover=np.zeros_like(mask)
 for i,j in enumerate(hidden):
  if np.all(polys[j]==-1):continue
  for h in range(2):
   cover[i,h]=[cv2.pointPolygonTest(polys[j].astype('f'),tuple(k.astype('f')),True)>4. for k in uv[i,h,tips]]
 truth=load(Q/'reprojection_results.json')['observations']['retarget']
 out={}
 def stat(x):return round(float(np.median(x)),3)if len(x) else None
 for name,file in [('v6',before/'final.npz'),('v7',current/'delivery.npz')]:
  q=dict(np.load(file));a=points(q);ok=q['valid'][:,::-1];obs=q['obs'][:,::-1]
  report=dict(kinematicScale=float(q['scale']),framesIntersections=int((q['intersections']>0).sum()),outputSha256=sha(file))
  for k,scope in [('projected',relevant),('extraPanel',relevant&cover),('withCroppedWrist',mask),('panelWithCroppedWrist',mask&cover)]:
   group={}
   for tag,index in [('original',clean),('panelTest',hidden)]:
    y=a[index]
    errors=1000*norm((t-t[:,:,:1])-(y-y[:,:,:1]))[:,:,tips]
    projection=norm(uv-project(y,q['focal'],q['size']))[:,:,tips]
    deg=np.rad2deg(np.arccos((angle(y)*angle(t)).sum(-1).clip(-1,1)))
    active=scope&ok[index,:,None];hits=(errors<20)&active
    group[tag]=dict(eligible=int(scope.sum()),localized=int(active.sum()),hits=int(hits.sum()),candidateHits=int((hits&obs[index,:,None]).sum()),pct20=round(float(100*hits.sum()/max(1,scope.sum())),3),p50mm=stat(errors[active]),p50px=stat(projection[active]),p50degrees=stat(deg[active]))
    if name=='v7':assert group[tag]['hits']==truth[k][tag]['hit20'] and group[tag]['eligible']==truth[k][tag]['eligible']
   report[k]=group
  print(name,report['extraPanel'],flush=True)
  out[name]=report
 (Q/'reprojection_rigs.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
 if 'measure' not in sys.argv:prior()
 read_scores()