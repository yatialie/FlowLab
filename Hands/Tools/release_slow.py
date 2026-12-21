from pathlib import Path
import sys,subprocess as sp,time
out=Path(sys.argv[1]);root=Path(__file__).resolve().parents[1]
base=int((root/'Logs/release.start').read_text())+2
shots=root/'Final/NightShift/Saved/Screenshots/WindowsEditor'
pieces=[]
for first,count,rect,name in [(156,84,'1280:720:765:213','Switch'),(381,162,'1856:1044:366:221','Transfer')]:
 p=root/('Review/Slow'+name+'.mp4')
 until=time.monotonic()+390
 while not (shots/('MovieFrame%05d.png'%(first+count+base+1))).exists() and time.monotonic()<until: time.sleep(.4)
 sp.run(['ffmpeg','-v','error','-y','-threads','3','-framerate','30','-start_number',str(first+base),'-i',str(shots/'MovieFrame%05d.png'),'-frames:v',str(count),'-an','-vf','crop='+rect+',scale=1280:720:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-threads','4','-preset','fast','-crf','14','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',str(p)],check=True)
 print(name,flush=True);pieces.append(p)
a=root/'Review/edl.txt';a.write_text(''.join("file '"+p.name+"'\n" for p in pieces))
sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(a),'-c','copy','-movflags','+faststart',str(out/'Hands-Slow.mp4')],check=True)
print('DETAIL OK')

