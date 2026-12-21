import sys,subprocess as sp,os,shutil,time,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1])
for name,count,audio in [('Torch',720,'Build/Field.wav'),('Key',600,'Key/Build/KeySound.wav'),('Note',900,'Note/Build/Letter.wav')]:
 if name not in sys.argv[2:]:continue
 base=root/'NightShift/Saved/Proof'/name
 wait=time.monotonic()+240
 while time.monotonic()<wait and not (base/f'{count-1:05d}.jpg').exists():time.sleep(.35)
 files=[base/f'{f:05d}.jpg' for f in range(count)]
 assert all(p.is_file() and p.stat().st_size>40000 for p in files)
 sec=count//60
 sp.run(['ffmpeg','-v','error','-threads','4','-y','-framerate','60','-i',str(base/'%05d.jpg'),'-i',str(root/audio),'-t',str(sec),'-vf',f'scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,format=yuv420p,fade=out:st={sec-.23}:d=0.21','-af',f'afade=out:st={sec-.23}:d=0.21','-c:v','libx264','-threads','6','-crf','14','-preset','fast','-c:a','aac','-b:a','256k','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(out/(name+'.mp4'))],check=True)
 for i in {'Torch':[175,289,460],'Key':[112,319,466],'Note':[148,278,421,582,720,844]}[name]:shutil.copy2(files[i],out/f'{name}-{i}.jpg')
 print('OK',name,count,flush=True)
