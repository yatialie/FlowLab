"""Additional locked, non-development task after error handling revisions."""
from batch import *
from pipeline import process
def updated():
 return {**version(),**model(),**{f:signature(R/'Tools'/f) for f in ['guard.py','stabilize.py','finish.py','pipeline.py']}}
if __name__=='__main__':
 name='Cases';src=R/'Data'/(name+'.mp4');root=R/'Runs'/name
 lock=R/'Check/challenge.json'
 if not lock.exists():lock.write_text(json.dumps(dict(files=updated(),start=stamp(),source=signature(src)),indent=2))
 data=json.loads(lock.read_text());assert updated()==data['files']
 process(src,baseline=True,work=root,label=name,make_video=False)
 assert updated()==data['files']
 (root/'unseen.json').write_text(json.dumps(dict(lock=signature(lock),end=stamp(),files={p.name:signature(p) for p in root.glob('*.npz')}),indent=2))
 print('CHALLENGE READY',stamp())