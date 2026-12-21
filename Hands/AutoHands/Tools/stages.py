"""Child processes give VRAM back between different backbones."""
from pathlib import Path
import sys,subprocess as sp,os
R=Path(__file__).resolve().parents[1]
def step(name,*args):
 env={**os.environ,'PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'4','MKL_NUM_THREADS':'2','NUMEXPR_MAX_THREADS':'4'}
 call=[sys.executable,'-u',str(R/'Tools'/(name+'.py'))]+[str(a) for a in args]
 print('>>',sp.list2cmdline(call),flush=True)
 sp.run(call,env=env,check=True,cwd=R)
if __name__=='__main__':
 for cmd in sys.argv[1:]:
  parts=cmd.split(',')
  step(parts[0],*parts[1:])