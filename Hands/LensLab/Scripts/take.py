"""One fixed camera, one capture per lens. Native first-person arms from the UE template."""
from lab import *
def guard(make=False):
 path=Q/'plan.json'
 algo=['egofield82','association8','palm82','damping8','solve82','near_game82','measurement8','final8','sustain8','outside8','veil8','identity8','engine8','calibrate8','bind8','splice8','detect','fusion','guard','presence','periphery','carry8','bridge8','blender','articulation','quality','sleeve','surface','skincheck','record','live8']
 signatures={p:sha(R/'Tools'/(p+'.py'))for p in algo}
 cfg=dict(width=3840,height=2160,fps=60,profile='game',version='AutoHands 8.2 Near',quality='full',angles=list(FOVS),assetHashes={k:sha(A/(k+'.src'))for k in MOVES},camera=[-6.,2.,166.,102.,-30.,0.],model=sha(R/'Models/bind12239.npz'),modules=signatures,policy='Unmodified native arm tracks at 60 Hz. Constant camera transform across both actions. Static item mesh follows weapon_r. Same neutral surface on arms. No separate magazine track. Model receives only one video and its true horizontal field of view, not labels, second views, timings or ground truth. No temporal offsets or per-shot editing. Respect missing hands in the denominator.',primary='Wrist-relative fingertip error <20 mm in the corresponding anatomical hand. Denominator includes every frame, 5 digits and both hands. Also report visible and common matched frames separately. Raw third-joint and wrist metrics are independent of virtual tips. Position is measured in cm in UE then converted to mm.')
 if make and not path.exists():store(path,dict(start=now(),spec=cfg))
 assert load(path)['spec']==cfg
 return sha(path)
def run(k,f):
 guard();key=k+str(f);p=capture(k,f,mode='Take',w=3840,matte=True)
 video=D/'Original'/f'{key}.mp4';video.parent.mkdir(exist_ok=True)
 info=load(A/(k+'-view.json'));n=info['n']
 if not video.is_file():
  part=video.with_suffix('.part.mp4')
  ff('-threads','3','-framerate','60','-start_number','0','-i',p/'%06d.jpg','-map','0:v','-vf','setsar=1','-frames:v',n,'-c:v','libx264','-crf','11','-threads','6','-preset','veryfast','-an','-g','30','-pix_fmt','yuv420p','-movflags','+faststart',part)
  part.replace(video)
 m=probe(video)
 assert (m['width'],m['height'],int(m['nb_frames']),m['avg_frame_rate'])==(3840,2160,n,'60/1')
 meta=load(p/'complete.json')
 rec=dict(utc=now(),input=sha(video),video=m,fixture=meta['config']['track'],frameReadback=meta['actual'],truth=meta['poses'],plan=guard(),fov=f,calibration=dict(fx=hf(f),fy=hf(f),cx=1920.,cy=1080.,projection='rectilinear'))
 store(Q/(key+'-input.json'),rec);print('TRANSFERRED',key,rec['input'],flush=True)
def audit():
 total=0
 for k in MOVES:
  dat=[]
  for f in FOVS:
   folder=B/('Take'+k+str(f));frame,pts,angles,qa=readback(k,folder)
   total+=len(frame);dat.append((frame,pts,angles))
  a,b,c=dat[0]
  for i,x,q in dat[1:]:
   assert np.array_equal(i,a)
   assert np.allclose(b,x,atol=1.e-4,rtol=0)
   assert np.allclose(c,q,atol=1.e-5,rtol=0)
  print('IDENTICAL FRAME BY FRAME',k,len(a),flush=True)
 assert total==756;store(Q/'inputs-ready.json',dict(utc=now(),verifiedFrames=total,sameTimeAndPose=True,config=guard()))
if __name__=='__main__':
 guard(True)
 for k in MOVES:
  for f in FOVS:run(k,f)
 audit()
