"""Paired diagnostic. Repeat the existing motion at 110 degrees with the prop actor absent.
This is separate from the precommitted three-lens run and never affects its scores."""
from lab import *
import take,process_all,rebind
def record():
 plan=Q/'control.json'
 if not plan.exists():store(plan,dict(start=now(),variable='remove prop actor only',comparison=sha(E/'Rebound.json'),camera=110,step=1,n=252,cfg=take.guard()))
 assert load(plan)['cfg']==take.guard()
 for k in MOVES:
  key='Bare'+k+'110'
  folder=capture(k,110,mode='Bare',w=3840,matte=True,hide=True)
  info=load(folder/'complete.json')
  assert sha(folder/'poses.bin')==sha(B/('Take'+k+'110')/'poses.bin')
  out=D/'Original'/(key+'.mp4');n=info['actual']['samples']
  if not out.exists():
   part=out.with_suffix('.part.mp4')
   ff('-threads','3','-framerate','60','-start_number','0','-i',folder/'%06d.jpg','-map','0:v','-vf','setsar=1','-frames:v',n,'-c:v','libx264','-crf','11','-threads','6','-preset','veryfast','-an','-g','30','-pix_fmt','yuv420p','-movflags','+faststart',part)
   part.replace(out)
  assert int(probe(out)['nb_frames'])==n
  store(Q/(key+'-input.json'),dict(utc=now(),input=sha(out),video=probe(out),fixture=info['config']['track'],frameReadback=info['actual'],truth=info['poses'],plan=take.guard(),fov=110,identicalTo=sha(B/('Take'+k+'110')/'poses.bin'),prop=False))
  print('CONTROL INPUT',key,flush=True)
def calculate():
 for k in MOVES:
  key='Bare'+k
  process_all.infer(key,110)
  process_all.movie(key,110)
  rebind.play(key+'110',110)
if __name__=='__main__':
 for op in sys.argv[1:]:dict(capture=record,infer=calculate)[op]()
