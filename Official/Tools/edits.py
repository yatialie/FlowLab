import subprocess as sp,sys,json,os
from pathlib import Path
D=Path('C:/FlowLab/Official/Results')
out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
def ff(*args):
 sp.run(['ffmpeg','-nostdin','-y','-loglevel','error',*map(str,args)],check=True)
cuts=[]
for name in ('Squat','Step','Tennis'):
 d=D/name
 label="drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':fontcolor=0xdbe4f0:fontsize=17:x=20:y=14:text="
 graph="[0:v]scale=out_range=tv:out_color_matrix=bt709,format=yuv420p[a];"
 for i,which in enumerate(('LEFT','RIGHT'),1):
  graph+=f"[{i}:v]scale=470:362:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,pad=480:404:5:42:color=0x101720,{label}'{which}   /   WRIST VIEW'[v{i}];"
 graph+="[v1][v2]vstack=inputs=2,pad=480:810:0:0:color=0x101720[b];[a][b]hstack=inputs=2:shortest=1[full]"
 cuts.append(d/'Hands.mp4')
 ff('-i',d/'Review.mp4','-framerate',30,'-start_number',1,'-i',d/'hand_l/%04d.jpg','-framerate',30,'-start_number',1,'-i',d/'hand_r/%04d.jpg','-filter_complex',graph,'-map','[full]','-c:v','libx264','-threads',6,'-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-colorspace','bt709','-color_range','tv',cuts[-1])
manifest=D/'clips.txt'
manifest.write_text(''.join("file '%s'\n"%c.as_posix() for c in cuts))
ff('-f','concat','-safe','0','-i',manifest,'-c','copy','-movflags','+faststart',out/'Blender-MANO.mp4')

