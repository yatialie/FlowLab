from pathlib import Path
import sys,time,subprocess as sp
D=Path("C:/FlowLab/Dance")
out=Path(sys.argv[1])
vert=sys.argv[2]=='tall'
label='upright' if vert else 'master'
root=(D/'Lyra' if vert else Path('C:/FlowLab/UE'))/'Saved/Screenshots/WindowsEditor'
start=int((D/'Logs'/(label+'.start')).read_text().strip())+3
name='Afterglow-Vertical' if vert else 'Afterglow'
duration=480
target=out/(name+'.mp4')
pipe=sp.Popen(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','image2pipe','-framerate','30','-vcodec','png','-threads','2','-i','pipe:0','-ss','0.0666667','-i',str(D/'FBX/Neon104.wav'),'-map','0:v:0','-map','1:a:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fade=t=out:st=15.77:d=0.23','-af','volume=-2.4dB,afade=t=out:st=15.73:d=0.26','-t','16','-c:a','aac','-b:a','256k','-c:v','libx264','-preset','fast','-crf','15','-threads','4','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(target)],stdin=sp.PIPE)
try:
 for i in range(duration):
  path=root/f'MovieFrame{start+i:05d}.png'
  deadline=time.monotonic()+240
  while time.monotonic()<deadline:
   if path.exists():
    try:
     with path.open('rb') as f:
      f.seek(-8,2)
      if f.read(4)==b'IEND':break
    except OSError:pass
   time.sleep(.25)
  else:raise TimeoutError(str(path))
  pipe.stdin.write(path.read_bytes())
  if i%30==0:print(name,i,flush=True)
finally:
 pipe.stdin.close()
 code=pipe.wait()
assert code==0,code
print('READY',target,flush=True)

