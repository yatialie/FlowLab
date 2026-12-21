"""Isolated detector entry. Only a single piece of footage and lens metadata per run.
The evaluator and source animation are not imported by this process."""
import sys,os
from pathlib import Path
from datetime import datetime,timezone
import json
root=Path(__file__).resolve().parents[2]/'AutoHands8'
sys.path.insert(0,str(root/'Tools'))
from near_game82 import recognize,fit,publish
from record import sha,probe
from egofield82 import prepare
from engine8 import recover
def run(path,dest,angle,mode='full'):
 src=Path(path);dest=Path(dest)
 dest.mkdir(exist_ok=True,parents=True)
 work=dest/'Near'
 if mode=='full':work=recognize(src,dest,'full',float(angle))
 elif mode=='prepare':work=prepare(dest,'Near')
 if mode!='export':fit(src,work)
 publish(work,dest/'Export','Reconstruction')
 receipt=dict(utc=datetime.now(timezone.utc).isoformat(),input=sha(src),fov=float(angle),result=sha(dest/'Export/Reconstruction.ahp'),detection=sha(dest/'observations.npz'),rig=sha(work/'delivery.npz'),tracks=sha(work/'fusion.npz'),mode='Full, game, independently initialized, AutoHands 8.2. Only Lens metadata for the corresponding input supplied.')
 (dest/'receipt.json').write_text(json.dumps(receipt,indent=1))
 print('SOLVED',dest.name,flush=True)
if __name__=='__main__':run(*sys.argv[1:])
