"""Video-only stages for all inputs. The filename is only used for storage."""
from pathlib import Path
import sys,json,subprocess as sp,time
from stages import step,R
def estimates(path,dest,fov=None,baseline=False,quality='full'):
 path=Path(path).resolve();dest=Path(dest).resolve()
 dest.mkdir(parents=True,exist_ok=True)
 if baseline:step('detect',path,dest,'base')
 if fov is None:
  step('lens',path,dest)
  fov=json.loads((dest/'optics.json').read_text())['fov']
 else:
  (dest/'optics.json').write_text(json.dumps(dict(fov=fov,method='specified',uncertain=False)))
 if not 10<=fov<=155:raise ValueError('Invalid horizontal field of view')
 if baseline:step('detect',path,dest,'camera','--fov',fov)
 args=['--model','fah' if quality=='full' else 'fah-s','--fov',str(fov),'--edge','1920','--enhance']
 step('detect',path,dest,'ahead',*args)
 step('detect',path,dest,'return',*args,'--reverse','--flip')
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('input');p.add_argument('output')
 p.add_argument('--fov',type=float);p.add_argument('--baseline',action='store_true')
 p.add_argument('--quality',choices=['full','fast'],default='full')
 a=p.parse_args()
 estimates(a.input,a.output,a.fov,a.baseline,a.quality)