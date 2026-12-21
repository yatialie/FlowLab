"""Run the unchanged local pipeline once per single-camera input."""
from lab import *
from take import guard
import traceback
K=[k+str(f)for f in FOVS for k in MOVES]
def infer(k,f,force='full'):
 key=k+str(f);path=D/'Original'/(key+'.mp4')
 meta=load(Q/(key+'-input.json'));assert sha(path)==meta['input']and meta['plan']==guard()
 job=J/key;port=job/'Export'
 if not(job/'receipt.json').exists():
  print('SOLVING',key,now(),flush=True)
  execute([sys.executable,'-u',L/'Scripts/process_clip.py',path,job,f,force],R,timeout=1300)
 rc=load(job/'receipt.json')
 assert rc['input']==meta['input']and rc['fov']==f and rc['result']==sha(port/'Reconstruction.ahp')
 dst=D/'Cases'/key;dst.mkdir(exist_ok=True,parents=True)
 for p in port.iterdir():
  if p.is_file():cp(p,dst/((key+p.suffix)if p.stem=='Reconstruction'else p.name))
 cp(job/'receipt.json',dst/'receipt.json')
 cp(Q/(key+'-input.json'),dst/'recording.json')
 assert sha(dst/(key+'.ahp'))==rc['result']
 print('POSE DONE',key,flush=True)
def movie(k,f):
 from live8 import perform,certify
 from runtime_pose8 import fk
 key=k+str(f);job=J/key;work=job/'Near';dst=D/'Cases'/key;path=D/'Original'/(key+'.mp4')
 rc=load(job/'receipt.json');assert rc['rig']==sha(work/'delivery.npz') and rc['result']==sha(dst/(key+'.ahp'))
 store(dst/'video-settings.json',dict(input=sha(path),angle=f,anim=key))
 temp=perform(path,work,dst,B/'Predicted',C,key,f'{k.upper()}   /   HFOV {f}   /   60 fps',check=False)
 if not (dst/'verified.json').is_file():
  certify(path,work,dst,temp,C,key)
  poses=fk(dst/'UE-pose.bin');on=np.load(dst/'Hands.npz')['valid'];goals=np.load(dst/'RigTargets.npz')['cm']
  err=mag(poses[on]-goals[on])*10
  assert np.isfinite(poses).all()and err.max(initial=0)<.01
  for sfx in ['-proof.json','-viewport.json','-viewport.csv','-luma.csv']:cp(temp/(key+sfx),E/(key+sfx))
  sync=load(C/(key+'-sync.json'));assert sync['total']==len(poses)and sync['fullDecode']
  store(dst/'verified.json',dict(frames=len(poses),activeHands=int(on.sum()),peakMm=float(err.max(initial=0)),movie=sha(C/(key+'-Compare.mp4')),readback=sha(dst/'UE-pose.bin')))
 print('FILMED',key,flush=True)
def main():
 requested=sys.argv[1] if len(sys.argv)>1 else 'all'
 ids=sys.argv[2:]or K
 if not(Q/'inputs-ready.json').is_file():
  for _ in range(140):
   if(Q/'inputs-ready.json').is_file():break
   time.sleep(3)
 assert (Q/'inputs-ready.json').is_file()
 errors=[]
 for key in ids:
  f=next(v for v in FOVS if key.endswith(str(v)));k=key[:-len(str(f))]
  try:
   if requested!='render':infer(k,f,requested if requested in ('export','prepare','pose')else 'full')
   if requested in ('all','render'):movie(k,f)
  except Exception as e:
   errors.append(key);traceback.print_exc()
   print('CHECK',key,str(e)[:120],flush=True)
 print('DONE',len(ids)-len(errors),'need attention',errors,flush=True)
 if errors:raise SystemExit(1)
if __name__=='__main__':main()
