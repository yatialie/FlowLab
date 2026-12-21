"""The pre-existing Step solve and its two independent game recordings. No retiming."""
from pathlib import Path
import sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'UI02'))
from stream import LAB,read,digest
a,b=(LAB/'Results'/k/n for k,n in zip(('UI02','UI03'),sys.argv[1:3]))
assert digest(a/'Solve/input/input_seed0.fbx')==digest(b/'Solve/input/input_seed0.fbx')
assert read(a/'Manny/complete.json')['frames']==read(b/'Manny/complete.json')['frames']==151
orig=b/'Solve/input/input_30fps.mp4'
dest=LAB/'Project/Next/UI03/Step-AB.mp4'
fn=r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc':fontsize=30:fontcolor=0xeaf1f7"
graph=("[0:v]fps=30,scale=780:1080,setsar=1[a];[1:v]crop=1120:1080:(iw-1120)/2:0,setsar=1[b];"
       "[2:v]crop=1120:1080:(iw-1120)/2:0,setsar=1[c];[a][b][c]hstack=inputs=3:shortest=1,pad=3020:1160:0:80:color=0x131c25,"
       "drawbox=x=0:y=76:w=780:h=4:color=0x6386ac:t=fill,drawbox=x=780:y=76:w=1120:h=4:color=0xba967a:t=fill,"
       "drawbox=x=1900:y=76:w=1120:h=4:color=0x57c2aa:t=fill,"
       f"{fn}:x=32:y=22:text='舞步原片',{fn}:x=815:y=22:text='旧版   /   UE 直接重定向',"
       f"{fn}:x=1934:y=22:text='新版   /   Blender  MMR ＋ 足部防滑',{fn}:x=2770:y=22:text='F %{{n}}   /   150',format=yuv420p[v]")
subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-threads','2','-i',str(orig),
                '-framerate','30','-threads','2','-i',str(a/'Replay/Frames/%06d.jpg'),
                '-framerate','30','-threads','2','-i',str(b/'Manny/Frames/%06d.jpg'),
                '-filter_complex_threads','3','-filter_complex',graph,'-map','[v]','-map','0:a?','-c:v','libx264',
                '-threads','5','-crf','16','-preset','veryfast','-g','30','-frames:v','151','-movflags','+faststart','-y',str(dest)],check=True)
