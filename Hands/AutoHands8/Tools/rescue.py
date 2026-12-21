"""Photometric re-detection with a conservative temporal acceptance test.
The display images, pose targets from strong detections, and RGB source are never overwritten.
"""
from pathlib import Path
from shadow import describe
from stages import *
from fusion import *
from guard import deduplicate
from record import sha
import subprocess as sp,shutil,time
def alternate(src,path,frac):
 # Mild lift and local contrast on luminance only, preserving edges and the actual FOV.
 lut=255*np.power(np.arange(256,dtype=np.float32)/255.,np.clip(.56+.18*(.6-frac),.51,.69))
 lut=np.uint8(np.clip(lut,0,255))
 cap=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 n=int(cap.get(7));fps=cap.get(5);W,H=int(cap.get(3)),int(cap.get(4))
 import fractions
 proc=sp.Popen(['ffmpeg','-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(fractions.Fraction(fps).limit_denominator(1001)),'-i','-','-filter_threads','1','-c:v','libx264','-profile:v','high','-threads','4','-preset','ultrafast','-crf','13','-pix_fmt','yuv420p','-g','48',str(path)],stdin=sp.PIPE)
 cv2.setNumThreads(3);clahe=cv2.createCLAHE(1.75,(10,7))
 try:
  for i in range(n):
   ok,im=cap.read()
   if not ok:raise RuntimeError('short exposure decode')
   cc=cv2.cvtColor(cv2.LUT(im,lut),cv2.COLOR_BGR2YCrCb)
   y=cc[:,:,0];cc[:,:,0]=cv2.addWeighted(y,.32,clahe.apply(y),.68,0.)
   proc.stdin.write(cv2.cvtColor(cc,cv2.COLOR_YCrCb2BGR).tobytes())
   if i%900==0:print('lift',i,n,flush=True)
 finally:proc.stdin.close();cap.release()
 if proc.wait():raise RuntimeError('secondary exposure encoding failed')
def supplement(d,alt,ev):
 cuts=d['cuts'];ix0=path_indices(alt,cuts);sz=d['size'];fps=float(d['fps']);ok=ix0>=0
 if not ok.any():return d,ev
 def read(key):
  a=alt[key];z=np.zeros((*ix0.shape,*a.shape[1:]),float);z[ok]=a[ix0[ok]];return z
 x=read('xyz');u=read('uv');s=read('score');c=read('touch');f=read('fingers');vis=read('visibility')
 inside=((u>=0)&(u<sz)).all(-1).mean(-1)
 spread=norm(u.max(2)-u.min(2))/sz[0]
 permitted=ok&(inside>.28)&(spread>.034)&(spread<1.25)&(s>.24)
 dst=np.zeros_like(permitted)
 for h in (0,1):
  for i,j in intervals(permitted[:,h],cuts):
   # Small detection bursts on lights, reflections or signage are unreliable.
   if j-i<max(3,round(fps*.07)) or np.mean(s[i:j,h])<.45:continue
   velocity=norm(np.diff(u[i:j,h,0],axis=0))*fps/sz[0]
   if np.median(velocity)>2.95:continue
   dst[i:j,h]=True
 duplicate=np.mean(norm(x-d['xyz'][:,::-1]),axis=-1)<.048
 keep=dst&~duplicate&(~d['obs'])&(s>.33)
 for key,arr in [('xyz',x),('uv',u),('score',s*.85),('touch',c),('fingers',f)]:
  d[key][keep]=arr[keep]
 for key in ('observed','obs','valid'):
  if key in d:d[key][keep]=True
 d['source'][keep]=1;d['risk'][keep]=.8
 if 'ahead_visibility' in ev:ev['ahead_visibility'][keep]=vis[keep]
 d['rescue']=keep
 return deduplicate(d),ev
def ingest(src,d,quality='full'):
 d=Path(d);src=Path(src);raw=dict(np.load(d/'fusion.npz'));ev=dict(np.load(d/'evidence.npz'))
 rule=describe(src)
 rule['coverage']=float(raw['obs'].any(-1).mean())
 rule['required']=bool(rule['use_rescue'] and (rule['high']<108 or rule['coverage']<.74))
 print('EXPOSURE',rule,flush=True)
 target=d/'Selected';target.mkdir(exist_ok=True)
 raw['rescue']=np.zeros_like(raw['obs'])
 if rule['required']:
  tmp=d/'light.mp4';file=d/'auxiliary.npz'
  sig=sha(src)+f'-{quality}-{float(raw["focal"]):.5f}';check=d/'light.txt'
  if not file.exists() or not check.exists() or check.read_text()!=sig:
   alternate(src,tmp,rule['shadowFraction'])
   hfov=np.rad2deg(2*np.arctan2(float(raw['size'][0])*.5,float(raw['focal'])))
   step('detect',tmp,d,'auxiliary','--model','fah' if quality=='full' else 'fah-s','--fov',hfov,'--edge',1920,'--enhance')
   check.write_text(sig)
  alt=dict(np.load(file));assert alt['n']==raw['n']
  raw,ev=supplement(raw,alt,ev)
 rule['supplement']=raw['rescue'].sum(0).tolist()
 (target/'exposure.json').write_text(json.dumps(rule,indent=2))
 np.savez(target/'fusion.npz',**raw);np.savez(target/'evidence.npz',**ev)
 shutil.copy2(d/'optics.json',target/'optics.json')
 return target
if __name__=='__main__':ingest(*sys.argv[1:])
