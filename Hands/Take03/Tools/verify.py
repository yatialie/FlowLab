import os,sys,json,hashlib,time,zipfile,subprocess as sp
from pathlib import Path
import numpy as np
d=Path(__file__).resolve().parents[1];out=Path(sys.argv[1])
def verify(file,n,w,h,rate,beats=[]):
 p=out/file
 meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=duration,width,height,nb_frames,r_frame_rate,codec_name','-of','json',str(p)]))
 print(file,meta,flush=True)
 v=meta['streams'][0]
 assert int(v['nb_frames'])==n and v['width']==w and v['height']==h and v['r_frame_rate']==f'{rate}/1'
 sp.run(['ffmpeg','-hide_banner','-v','error','-xerror','-threads','4','-i',str(p),'-f','null','-'],check=True)
 if beats:
  buf=sp.check_output(['ffmpeg','-v','error','-i',str(p),'-vn','-ac','1','-ar','48000','-f','f32le','-'])
  audio=np.frombuffer(buf,dtype='<f4')
  assert len(audio)>=n*48000/rate and np.isfinite(audio).all()
  for event in beats:
   i=round(event*48000)
   target=(np.argmax(abs(audio[i-3800:i+3800]))+i-3800)/48000.
   print('event',event,'peak',round(target,4),flush=True)
   assert abs(target-event)<.055
with zipfile.ZipFile(out/'NightShift02-UE59.zip') as z:
 assert not z.testzip()
 for name in z.namelist():
  if '/Config/' not in name:assert (out/name).read_bytes()==z.read(name),name
 print('ZIP verified',len(z.namelist()))
for name in ['verifyLamp','verifyKey']:
 t=(d/f'Logs/{name}.log').read_text(encoding='utf8',errors='ignore')
 lines=[v for v in t.splitlines() if 'WATCH:' in v]
 assert t.count('WATCH: stopped')==5 and 'Log file closed' in t and ': Error:' not in t
 (out/f'Checks/{name}.txt').write_text('\n'.join(lines))
 print(name,'OK')
verify('Watch02.mp4',720,2560,1440,60,[2.95,9.86])
for i in range(140):
 if 'DONE 566' in (d/'Logs/closeups.log').read_text():break
 time.sleep(1)
verify('Hands-Detail.mp4',566,1536,864,30)
for i in range(120):
 if 'FILM READY' in (d/'Logs/encodeKey.log').read_text():break
 time.sleep(1)
verify('Key.mp4',600,2560,1440,60,[4.64,5.46,7.37,9.56])
print('ALL OK')
