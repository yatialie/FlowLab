from lock import *
def release_hash():
 return {**files(),**{f:sha(R/'Tools'/f)for f in ('continuity.py','flow.py','occlusion_score.py')}}
def seal():
 check();p=R/'Check/active_lock.json'
 if not p.exists():
  p.write_text(json.dumps(dict(time=now(),software=release_hash(),mask_input=sha(R/'Data/Sweep.mp4'),game_inputs={k:sha(R/'Data'/(k+'.mp4'))for k in ('Arcade','Lab')},blind_audit=sha(R/'Bench/game_audit.json')),indent=1))
 cfg=json.loads(p.read_text())
 assert cfg['software']==release_hash() and cfg['mask_input']==sha(R/'Data/Sweep.mp4')
 print('Active prediction frozen',cfg['time'])
 return cfg
if __name__=='__main__':seal()