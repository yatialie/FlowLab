"""Check whether the changes survive retarget onto a fixed-size rig. Compare on paired frames."""
import sys,os,time
from pathlib import Path
import numpy as np
from stages import R,step
def run(key):
 d=R/'Runs'/key;active=d/'Active';v=R/'Data'/(key+'.mp4')
 if not v.exists():v=R/'Bench/unseen'/(key+'.mp4')
 print('RIG',key,flush=True)
 step('sleeve',v,active);step('solve',active,'motion');step('separate',active,'motion','play')
 step('stabilize',active)
 step('subcheck',4,active/'final.npz')
 step('strain7',str(active/'final.npz'))
 print('COMPLETE',key,flush=True)
if __name__=='__main__':
 for k in sys.argv[1:]:run(k)
