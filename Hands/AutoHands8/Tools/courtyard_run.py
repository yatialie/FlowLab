"""Single-camera, unmodified, automatic AutoHands 8.1 run. No grading code is imported."""
from stages import R,step
from record import sha,probe
from freeze8 import verify
from pathlib import Path
from datetime import datetime,timezone
import sys,json
from final8 import complete,export
from motion_review8 import inspect
def now():return datetime.now(timezone.utc).isoformat()
Q=R/'Check';src=R/'Data/Courtyard.mp4';root=R/'Full/Courtyard'
D=Path((R/'Outlast.txt').read_text(encoding='utf-8').strip());dest=D/'Cases/Courtyard'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def lock():
 verify()
 sealed=read(Q/'extension_lock.json')['settings']['files']
 for k,h in sealed.items():assert sha(R/'Tools'/(k+'.py'))==h,k
 assert sha(src)==read(Q/'Courtyard-source.json')['sha256']
 assert probe(src)['nb_frames']=='6300'
 packet=dict(source=sha(src),engine=sha(Q/'locked8.json'),tracking=sha(Q/'extension_lock.json'),controller=sha(Path(__file__)),profile='game',quality='full',fps=30,frames=6300,manualTransforms=0,manualTrackEdits=0)
 path=Q/'Courtyard-config.json'
 if not path.exists():path.write_text(json.dumps(dict(start=now(),frozen=packet),indent=2))
 assert read(path)['frozen']==packet
def seal(work):
 inspect(work,dest)
 receipt=dict(time=now(),config=sha(Q/'Courtyard-config.json'),work=work.name,stream=sha(dest/'Courtyard.ahp'),rgb=sha(src),poses=sha(work/'delivery.npz'),observations=sha(root/'observations.npz'),hands=sha(dest/'Hands.npz'))
 (Q/'Courtyard-run.json').write_text(json.dumps(receipt,indent=1))
 print('POSE READY',receipt,flush=True)
def run():
 lock();root.mkdir(exist_ok=True);dest.mkdir(exist_ok=True,parents=True)
 out=complete(src,root,dest,'Courtyard',quality='full',fov=None,profile='game')
 lock();seal(out)
if __name__=='__main__':run()
