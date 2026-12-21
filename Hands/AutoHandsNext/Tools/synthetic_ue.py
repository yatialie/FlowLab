"""Evaluation-only, exact-pose self-consistency check from the packaged UE viewport.
Never trains a model or edits either game take. The synthesis process gets no joint data."""
from pathlib import Path
from record import ROOT as R,sha,probe,validate
from independent import snapshot,now
from stages import step
from fusion import norm,project
from observe import estimate
from rescue import ingest
from articulation import select,solve
import numpy as np,cv2,json,os,sys,subprocess as sp
Q=R/'Check';D=Q/'Reprojection7';V=R/'Revision/Viewport';OUT=D/'Test.mp4'
def load(p):return json.loads(p.read_text())
def tracks():
 return {**snapshot(),**{k:sha(R/'Tools'/k)for k in ['articulation.py','rigid.py','clearance.cpp','clearance.py','release_contact.py','synthetic_ue.py']},'Build/clearance.dll':sha(R/'Build/clearance.dll')}
def build():
 D.mkdir(exist_ok=True,parents=True)
 spec=dict(created=now(),seed=240183,pipeline=tracks(),frameSelection='3 s centered in each non-overlapping 15 s bin, every other frame, in original order. 15 grey separation frames per block. Camera pose and labels not inputs.',title='Arcade',greys=15,steps=[6,10,14],starts=list(range(360,10800,900)),templateUsesSameRig=True)
 lock=Q/'reprojection_lock.json'
 if not lock.exists():lock.write_text(json.dumps(spec,indent=2))
 assert load(lock)['pipeline']==tracks()
 p=load(V/'Arcade-proof.json')
 assert p['capture']['frames']==10800 and p['pose']['allFrames']
 args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','30','-i','-','-filter_threads','1','-an','-c:v','libx264','-crf','14','-threads','4','-g','30','-preset','veryfast','-pix_fmt','yuv420p',str(OUT)]
 rng=np.random.default_rng(spec['seed']);rows=[];polys=[];cv2.setNumThreads(2)
 out=sp.Popen(args,stdin=sp.PIPE)
 grey=np.full((1080,1920,3),84,np.uint8);empty=np.full((4,2),-1,np.int32)
 for mode in (0,1):
  for group,s in enumerate(spec['starts']):
   for j,i in enumerate(range(s,s+180,2)):
    img=cv2.imread(str(V/'Arcade'/('%06d.jpg'%i)))
    assert img.shape==(1440,2560,3)
    im=cv2.resize(img,(1920,1080),interpolation=cv2.INTER_AREA)
    q=empty
    phase=j%30
    if mode and phase==0:
     center=rng.uniform([470.,430.],[1450.,970.]);vel=rng.uniform(-20.,20.,2);yaw=rng.uniform(-39.,39.)
     side=rng.uniform([430.,420.],[770.,850.]);duration=spec['steps'][(group+j//30)%3]
     tone=rng.uniform(60,157)
     surface=cv2.resize(rng.normal(0.,15.,(73,142)).astype('f'),(1920,1080))
     shape=(np.sin(np.linspace(0,137,1920))*9.)[None,:]
     mat=np.clip(tone+surface+shape,0,255).astype('u1')
     mat=cv2.merge((mat,mat,mat))
    if mode and 8<=phase<8+duration:
     q=cv2.boxPoints((tuple(center+vel*(phase-8-duration*.5)),tuple(side),float(yaw+phase*.4))).round().astype('i')
     mask=np.zeros((1080,1920),'u1');cv2.fillConvexPoly(mask,q,255)
     cv2.copyTo(mat,mask,im)
    out.stdin.write(im.tobytes());rows.append((i,mode,group));polys.append(q)
   for _ in range(spec['greys']):
    out.stdin.write(grey.tobytes());rows.append((-1,mode,group));polys.append(empty)
   print('INPUT',mode,group+1,flush=True)
 out.stdin.close();assert out.wait()==0
 assert int(probe(OUT)['nb_frames'])==len(rows)==2520
 np.savez(D/'panels.npz',rows=np.array(rows),polys=np.array(polys))
 (Q/'reprojection_input.json').write_text(json.dumps(dict(video=sha(OUT),geometry=sha(D/'panels.npz'),source=p['capture']['file'],samples=len(rows)),indent=2))
def run():
 os.environ['AUTO_DEVICE']='cpu'
 spec=load(Q/'reprojection_lock.json');assert tracks()==spec['pipeline']
 assert sha(OUT)==load(Q/'reprojection_input.json')['video']
 root=D/'Run'
 estimate(OUT,root)
 base=ingest(OUT,root);step('reconstruct',base);step('continuity',OUT,base)
 path=select(OUT,base);solve(OUT,path)
 assert tracks()==spec['pipeline']
 (Q/'reprojection_end.json').write_text(json.dumps(dict(end=now(),stream=sha(path/'fusion.npz'),rig=sha(path/'delivery.npz'),leaf=path.name),indent=2))
 print('SOLVED NO LABELS',flush=True)
def measure():
 lock=load(Q/'reprojection_lock.json');end=load(Q/'reprojection_end.json');sig=load(Q/'reprojection_input.json')
 assert lock['pipeline']==tracks() and sig['geometry']==sha(D/'panels.npz')
 parent=D/'Run';path=parent/'Selected'/end['leaf']
 assert sha(path/'fusion.npz')==end['stream'] and sha(path/'delivery.npz')==end['rig']
 x=dict(np.load(R/'Runs/Arcade/Selected/Rechecked/delivery.npz'));p=load(V/'Arcade-proof.json')
 assert validate(x,V/'Arcade/poses.bin')==p['pose'] and p['capture']['file']==sig['source']
 perm=np.argsort(np.r_[0,5:21,1:5]);tips=[4,8,12,16,20]
 def values(q):return q['kps'][:,::-1][:,:,perm]/100.
 panel=np.load(D/'panels.npz');rows=panel['rows'];polys=panel['polys']
 real=rows[:,0]>=0;i0,i1=[np.flatnonzero(real&(rows[:,1]==k)) for k in [0,1]]
 assert np.array_equal(rows[i0,0],rows[i1,0])
 refs=rows[i0,0];t=values(x)[refs];vis=x['valid'][refs,::-1];wh=x['size'];assert np.all(wh==[1920,1080])
 pix=project(t,x['focal'],wh);inside=((pix>=0)&(pix<wh)).all(-1)&(t[...,2]>.05)&vis[...,None]
 mask=(inside.sum(-1)>=8)[...,None]&inside[:,:,tips]
 primary=mask&inside[:,:,:1]
 covered=np.zeros_like(mask)
 for i,j in enumerate(i1):
  if (polys[j]==-1).all():continue
  for h in (0,1):
   covered[i,h]=[cv2.pointPolygonTest(polys[j].astype('f'),tuple(pt.astype('f')),True)>4. for pt in pix[i,h,tips]]
 methods={}
 for kind,file in [('initial',parent/'fusion.npz'),('display',path/'fusion.npz'),('retarget',path/'delivery.npz')]:
  q=dict(np.load(file));post=kind=='retarget'
  y=values(q)if post else q['xyz'];valid=q['valid'][:,::-1]if post else q['valid']
  obs=q['obs'][:,::-1]if post else q['obs']
  methods[kind]={}
  for name,region in [('projected',primary),('extraPanel',primary&covered),('withCroppedWrist',mask),('panelWithCroppedWrist',mask&covered)]:
   methods[kind][name]={}
   for tag,index in [('original',i0),('panelTest',i1)]:
    a=y[index];err=1000*norm((t-t[:,:,:1])-(a-a[:,:,:1]))[:,:,tips]
    n=int(region.sum());seen=region&valid[index,...,None]
    hits=seen&(err<20.)
    hit=int(hits.sum());direct=int((hits&obs[index,...,None]).sum())
    vals=err[seen]
    methods[kind][name][tag]=dict(eligible=n,available=int(seen.sum()),hit20=hit,directHits=direct,pct20=round(100*hit/n,3) if n else None,medianMm=float(np.median(vals))if vals.size else None)
  print(kind,methods[kind]['extraPanel'],flush=True)
 out=dict(scope='Synthetic consistency only, same avatar. Player image input. No original game joint labels. Identical time and joint masks for both conditions. No fitted scale or post-hoc alignment.',observations=methods,sourceFov=float(np.degrees(2*np.arctan(wh[0]*.5/x['focal']))),estimatedFov=load(parent/'optics.json')['fov'],bins=len(lock['starts']),framesPerCondition=len(i0))
 (Q/'reprojection_results.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
 for act in sys.argv[1:]:dict(build=build,run=run,measure=measure)[act]()