from pathlib import Path
import subprocess as sp,sys,json
L=Path('C:/FlowLab/Official')
for i,name in enumerate(('Squat','Step','Tennis'),1):
 if sys.argv[1:] and name not in sys.argv[1:]:continue
 d=L/'Results'/name
 inp=Path(json.loads((d/'check.json').read_text())['input']).parent/(name+'_30fps.mp4')
 n=json.loads((d/'check.json').read_text())['frames']
 frames=[d/'render'/f'{f:04d}.jpg' for f in range(1,n+1,1)]
 assert all(p.exists() for p in frames)
 (d/'frames.txt').write_text(''.join("file '%s'\n"%f.as_posix() for f in frames))
 # Repeat or sample against the 30 Hz source timebase. Each image holds for one tick.
 txt="drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':fontcolor=0xe2e8f0:fontsize=23"
 g="[0:v]fps=30,scale=710:680:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=720:720:(ow-iw)/2:(oh-ih)/2:color=0x141c24,setsar=1[a];[1:v]settb=1/30,setpts=N,fps=30,tpad=stop=2:stop_mode=clone,scale=576:720,pad=720:720:72:0:color=0x3c4956,setsar=1[b];[a][b]hstack=shortest=1,pad=1440:810:0:68:color=0x101720,"+txt+":x=28:y=21:text='0%d   /   %s     +     SOURCE'"%(i,name.upper())+","+txt+":x=750:y=21:text='BLENDER   /   MANNY     +     FLOWHMR + MANO',drawbox=0:800:1440:5:color=0x273647:t=fill,format=yuv420p[v]"
 sp.run(['ffmpeg','-loglevel','error','-y','-i',str(inp),'-f','concat','-safe','0','-i',str(d/'frames.txt'),'-filter_complex',g,'-map','[v]','-frames:v',str(n),'-an','-c:v','libx264','-preset','fast','-crf','17','-threads','5','-movflags','+faststart',str(d/'Review.mp4')],check=True)
