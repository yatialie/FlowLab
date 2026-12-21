"""Export the same fully automatic, screened performance for every input."""
from pathlib import Path
from stages import *
from finish import finish
from presence import main as accept
import json,time
def convert(src,root,folder,label,with_blender=True,fbx=True):
 root=Path(root);folder=Path(folder)
 accept(root)
 d=root/'Playback'
 estimate=json.loads((d/'presence.json').read_text())
 if sum(estimate['after']['available'])==0:raise RuntimeError('没有足够连续的手部证据。已保留所有候选轨迹。')
 finish(src,d,folder,label,with_blender,fbx,steps=4)
 print('RETARGET',label,str(folder),flush=True)
def batch(key):
 d=R/'Runs'/key;src=R/'Data'/(key+'.mp4')
 if not src.is_file():src=R/'Bench/unseen'/(key+'.mp4')
 root=d/'Selected' if (d/'Selected/Active/fusion.npz').is_file() else d
 t=time.time();convert(src,root,d/'Result',key)
 print('EXPORTED',key,round(time.time()-t,1),flush=True)
if __name__=='__main__':
 for key in sys.argv[1:]:batch(key)