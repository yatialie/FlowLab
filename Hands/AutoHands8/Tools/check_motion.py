from continuity import run
from reconstruct import refine
from pathlib import Path
from stages import R
import sys
def clean(key):
 src=R/'Data'/(key+'.mp4')
 if not src.exists():src=R/'Bench/unseen'/(key+'.mp4')
 base=R/'Runs'/key
 if not (base/'Motion/fusion.npz').exists():refine(base)
 run(src,base)
if __name__=='__main__':
 for name in sys.argv[1:]:clean(name)
