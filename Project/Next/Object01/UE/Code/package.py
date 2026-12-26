"""Prepare locally linked, silent comparisons. Exact source frame count is preserved."""
import argparse,csv,json,subprocess as sp,hashlib,shutil
from pathlib import Path
import cv2,numpy as np
p=argparse.ArgumentParser()
p.add_argument('--case',nargs='+',required=True,help='S1-A S1-B S1-C S1-Torch S2-Normal S2-Small S2-B R1-Normal R1-Small')
a=p.parse_args()
root=Path(__file__).resolve().parents[5]
work=root/'Results/Object01'
dst=root/'Deliveries/FlowLab-Object01'
clips=dst/'Clips'
clips.mkdir(exist_ok=True,parents=True)
raw=work/'UE/Raw01'
def run(args):
    sp.run(['ffmpeg','-loglevel','error','-hide_banner','-nostdin','-n',*args],creationflags=0x08000000,check=True)
def encode(images,output,count,rate):
    run(['-framerate',str(rate),'-i',images/'%06d.jpg','-frames:v',str(count),*opts,output])
def rows(file):
    return list(csv.DictReader(file.open(encoding='utf-8-sig')))
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
opts=['-c:v','libx264','-crf','16','-preset','veryfast','-g','15','-threads','3','-an','-pix_fmt','yuv420p','-movflags','+faststart']
cv2.setNumThreads(1)
for key in a.case:
    folder=work/'UE'/key
    out=clips/(key+'.mp4')
    assert not out.exists(),f'{out} already exists'
    rec={}
    if key.startswith('S1-'):
        folder=raw/key
        same=folder/'Compare.mp4'
        rec=json.loads((folder/'Compare.json').read_text('utf8'))
        assert sha(same)==rec['file_sha256']
        shutil.copyfile(same,out)
        print(key,rec['frames'],flush=True);continue
    pose=rows(folder/'runtime.csv')
    n=len(pose)
    assert [int(q['frame']) for q in pose]==list(range(n))
    assert (folder/'UE-pose.bin').stat().st_size==n*(66*28+4)
    proxy=folder/'UE.mp4'
    if not proxy.exists():encode(folder,proxy,n,30)
    left=None
    if key.startswith('S2-'):
        left=work/'UE/S1/Input'/('B.mp4' if key in ('S2-B','S2-BC') else 'A.mp4')
        run(['-i',left,'-i',proxy,'-filter_complex','[0:v]scale=1280:720:flags=lanczos,setsar=1[a];[1:v]scale=1280:720:flags=lanczos,setsar=1[b];[a][b]hstack=inputs=2:shortest=1[v]','-map','[v]','-fps_mode','passthrough',*opts,out])
    else:shutil.copyfile(proxy,out)
    video=cv2.VideoCapture(str(out))
    if left:source=cv2.VideoCapture(str(left))
    errors=[];bright=[]
    for i in range(n):
        rgb=video.read()[1]
        image=cv2.imread(str(folder/f'{i:06}.jpg'))
        assert rgb is not None and image is not None
        bright.append(image[180:720:5,280:1320:5].mean())
        if left:
            l=source.read()[1]
            errs=[cv2.absdiff(cv2.resize(v,(1280,720),interpolation=cv2.INTER_AREA),rgb[:,k*1280:(k+1)*1280]).mean() for k,v in enumerate((l,image))]
        else:errs=[cv2.absdiff(rgb,image).mean()]
        errors.append(errs)
    assert not video.read()[0]
    video.release()
    if left:source.release()
    assert np.max(errors)<8 and min(bright)>8
    d=np.array([[float(x[k]) for k in ('relx','rely','relz')] for x in pose if int(x['attached'])])
    transitions=[i for i in range(1,n) if pose[i]['attached']!=pose[i-1]['attached']]
    rec=dict(frames=n,rate=30,sha256=sha(out),attached_frames=len(d),switches=transitions,hold_relative_span_mm=float(np.linalg.norm(np.ptp(d,axis=0))*10) if len(d) else None,
             worst_pair_mae_rgb_255=np.max(errors,axis=0).tolist(),min_center_brightness_255=float(min(bright)),
             input_log={x['frame']:x['key'] for x in pose if x['key']!='-'},
             engine_errors=sum(': Error:' in line for line in (folder/'Render.log').read_text('utf8',errors='ignore').splitlines()))
    (folder/'Verified.json').write_text(json.dumps(rec,indent=2),'utf8')
    print(key,rec,flush=True)

