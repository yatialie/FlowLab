"""Ingest a new Stray Scanner phone take. New local label only. Optional AR wall alignment and -game review."""
from dual import *
from stray import label_ok,import_zip
import argparse
def wall_data(k):
 from anchors import fuse,tags
 src=L/'Recordings'/k
 od=np.load(src/'timing.npz')
 vid=src/load(src/'source.json')['inputFile']
 observations=tags(vid,J/(k+'-wall-image.json'))
 T_aw,age,inliers=fuse(od,observations,od['K'])
 d=np.load(D/'Cases'/k/'tracked.npz')
 if len(T_aw)!=len(d['time']):raise ValueError('Wall time mismatch')
 # Wall origin lies midway between the two A4 centers. Output in metres, x right, y down.
 r=T_aw[:,:3,:3];t=T_aw[:,:3,3]/100
 pts=np.einsum('nhpj,nji->nhpi',d['camera_m']-t[:,None,None],r)
 valid=d['valid']&(age[:,None]<.8);pts[~valid]=np.nan
 np.savez_compressed(D/'Cases'/k/'wall.npz',time=d['time'],valid=valid,wall_m=pts,nearestAnchorSeconds=age,anchorFrames=inliers)
def new(src,name,wall,review):
 label_ok(name)
 if name.lower()in {x.lower()for x in SCENES} or any(p.exists()for p in [J/(name+'-A'),L/'Recordings'/name,D/'Cases'/name]):
  raise ValueError('Use a fresh label; previous results are never overwritten')
 meta=import_zip(src,name)
 source=L/'Recordings'/name
 angle=np.median(np.load(source/'timing.npz')['K'][:,0,0])
 print('Estimated horizontal FOV',np.degrees(2*np.arctan(meta['format']['width']/2/angle)),flush=True)
 for module in ['observe','solve','palm','crosscheck']:
  run([sys.executable,'-B','-u',S/(module+'.py'),name],L,L/'Logs'/(name+'.pipeline.log'),timeout=3600)
 from quality import eval_phone
 from stabilize import take
 eval_phone(name)
 take(name)
 if wall:wall_data(name)
 if review:
  for module in ['realplay','export_ue','films']:
   run([sys.executable,'-B','-u',S/(module+'.py'),name],L,L/'Logs'/(name+'.pipeline.log'),timeout=3600)
 print('Finished:',D/'Cases'/name/'tracked.csv')
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('archive',type=Path);ap.add_argument('label');ap.add_argument('--wall',action='store_true');ap.add_argument('--ue',action='store_true')
 args=ap.parse_args()
 new(args.archive,args.label,args.wall,args.ue)

