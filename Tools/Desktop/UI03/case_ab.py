"""Paired visual review of *one* source solve. Reuses neither an old video nor an old UE animation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'UI02'))
from pipeline import *

base=LAB/'Results/UI03'/sys.argv[1]
mmr=base/'Manny'
new=read(mmr/'complete.json')
out=base/'DirectUE'
solved=base/'Solve/input/input_seed0.npz'
assert read(mmr/'take.json')['sourceMotion']==digest(solved)
assert new['assetHash']==digest(Path(new['uasset']))
if not out.exists():
    spec=pack(out,solved,'body','AB'+base.name[:10])
    spec['base']='/Game/FlowLab/Control/'+spec['name']
    save(out/'take.json',spec)
    meta=bake(out,spec)
    meta.update(record(out,spec,meta))
    save(out/'comparison.json',dict(meta,sourceNPZ=digest(solved),target=new['asset']))
data=read(out/'comparison.json')
assert data['frames']==new['frames']
n=new['frames']
# Use equal front-view crops on the two 1920x1080 UE viewports.
f=r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc':fontsize=28:fontcolor=0xeaf1f7"
source=base/'Solve/input/input_30fps.mp4'
assert new['sourceStart']==0
g=("[0:v]fps=30,scale=500:1080,setsar=1,pad=540:1080:20:0:color=0x111921[a];"
   "[1:v]crop=960:1080:(iw-960)/2:0,setsar=1[b];"
   "[2:v]crop=960:1080:(iw-960)/2:0,setsar=1[c];"
   "[a][b][c]hstack=inputs=3:shortest=1,pad=2460:1160:0:80:color=0x131c25,"
   "drawbox=x=0:y=76:w=540:h=4:color=0x6386ac:t=fill,drawbox=x=540:y=76:w=960:h=4:color=0xba967a:t=fill,"
   "drawbox=x=1500:y=76:w=960:h=4:color=0x57c2aa:t=fill,"
   f"{f}:x=33:y=23:text='原始视频',{f}:x=574:y=23:text='旧版   /   UE 直接重定向',"
   f"{f}:x=1535:y=23:text='新版   /   Blender  MMR ＋ 足部防滑',{f}:x=2220:y=23:text='F %{{n}}   /   {n-1}',format=yuv420p[v]")
dest=LAB/'Project/Next/UI03/Case-AB.mp4'
sp.run(['ffmpeg','-nostdin','-loglevel','error','-threads','2','-i',str(source),
        '-framerate','30','-threads','2','-i',str(out/'Frames/%06d.jpg'),
        '-framerate','30','-threads','2','-i',str(mmr/'Frames/%06d.jpg'),'-i',str(base/'input.mp4'),
        '-filter_complex_threads','3','-filter_complex',g,'-map','[v]','-map','3:a:0?','-c:a','aac','-b:a','160k',
        '-c:v','libx264','-threads','5','-crf','16','-preset','veryfast','-g','30','-t',str(n/30),
        '-movflags','+faststart','-y',str(dest)],check=True)
import cv2
cv2.setNumThreads(2)
cap=cv2.VideoCapture(str(dest))
for i in range(n):
    ok,image=cap.read()
    assert ok and image.shape[:2]==(1160,2460)
    for x0,sub in ((540,out),(1500,mmr)):
        a=cv2.imread(str(sub/'Frames'/('%06d.jpg'%i)))
        assert cv2.absdiff(image[80:,x0:x0+960],a[:,480:1440]).mean()<8
assert not cap.read()[0]
cap.release()
from audit import ankle,stats
with np.load(solved,allow_pickle=False) as raw:
    mask=(raw['foot_contacts'][:-1].reshape(-1,2,2)>.9).all(2)
metrics=dict(frames=n,sha256=digest(dest),sourceNPZ=digest(solved),direct=stats(ankle(base,'DirectUE'),mask),
             blender=stats(ankle(base,'Manny'),mask))
save(dest.with_suffix('.json'),metrics)
print('PAIRED',metrics)
