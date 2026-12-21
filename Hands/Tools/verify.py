from pathlib import Path
import json,sys,time,hashlib,shutil,subprocess as sp
import numpy as np
root=Path(__file__).resolve().parents[1]
o=Path(sys.argv[1]);d=root/'Final'
for j in range(110):
 if 'FILM READY' in (root/'Logs/release_movie.log').read_text():break
 time.sleep(1)
else:raise TimeoutError('film')
def inspect(n,frames,w,h):
 p=d/n
 r=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,codec_name,duration,nb_frames,r_frame_rate','-of','json',str(p)]))
 print(n,r)
 s=r['streams'][0];assert int(s['nb_frames'])==frames and s['width']==w and s['height']==h
 sp.run(['ffmpeg','-v','error','-xerror','-threads','6','-i',str(p),'-f','null','-'],check=True)
 return p
p=inspect('NightShift-1440p60.mp4',720,2560,1440)
inspect('Hands-Slow.mp4',246,1280,720)
a=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(p),'-vn','-ac','1','-ar','48000','-f','f32le','-']),dtype='<f4')
print('audio length',len(a)/48000,'RMS',np.mean(a*a)**.5)
assert len(a)>=12*48000 and np.isfinite(a).all()
for t in [3.55,9.88]:
 k=int(t*48000)
 j=(np.abs(a[k-4800:k+4800]).argmax()+k-4800)/48000;print('event',t,'peak',j);assert abs(j-t)<.04
files=[p,d/'Hands-Slow.mp4',*d.glob('*.png')]
for src in files:
 dst=o/src.name
 shutil.copy2(src,dst)
 assert hashlib.sha256(dst.read_bytes()).digest()==hashlib.sha256(src.read_bytes()).digest()
print('READY',len(files),flush=True)

