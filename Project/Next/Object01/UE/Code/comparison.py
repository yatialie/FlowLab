"""Join full-frame clean RGB to the independent 8.2 UE output, never hide missing detections."""
from pathlib import Path
import json,subprocess as sp,argparse,hashlib
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[5]
p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--run',default='Raw01');a=p.parse_args()
src=ROOT/'Results/Object01/Capture'/a.job/'input.mp4'
work=ROOT/'Results/Object01/UE'/a.run/a.job
meta=json.loads((work/'Verified.json').read_text('utf8'))
movie=work/'Compare.mp4'
flags=0x08000000
sp.run(['ffmpeg','-hide_banner','-loglevel','error','-n','-i',src,'-i',work/'UE.mp4','-filter_complex',
'[0:v]scale=1280:720:flags=lanczos,setsar=1[a];[1:v]scale=1280:720:flags=lanczos,setsar=1[b];[a][b]hstack=inputs=2:shortest=1[v]','-map','[v]','-an','-fps_mode','passthrough','-c:v','libx264','-threads','4','-crf','16','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',movie],check=True,creationflags=flags)
cv2.setNumThreads(1)
caps=[cv2.VideoCapture(str(x)) for x in [src,work/'UE.mp4',movie]]
errors=[];mins=[]
for i in range(meta['frames']):
    x,y,z=(c.read()[1] for c in caps)
    assert z.shape==(720,2560,3)
    avg=[float(cv2.absdiff(cv2.resize(v,(1280,720),interpolation=cv2.INTER_AREA),z[:,1280*k:1280*(k+1)]).mean()) for k,v in enumerate((x,y))]
    errors.append(avg)
    mins.append([float(t[::8,::8].mean()) for t in (x,y)])
for c in caps:
    assert not c.read()[0]
    c.release()
proof=dict(meta,paired_frames=len(errors),mae_max=np.max(errors,axis=0).tolist(),min_luma=np.min(mins,axis=0).tolist(),file_sha256=hashlib.sha256(movie.read_bytes()).hexdigest())
(work/'Compare.json').write_text(json.dumps(proof,indent=2),'utf8')
print(movie,len(errors),proof['mae_max'],proof['min_luma'])
assert max(proof['mae_max'])<6 and min(proof['min_luma'])>1

