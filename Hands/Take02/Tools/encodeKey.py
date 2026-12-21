import os,subprocess as sp,time,sys,shutil,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]);shots=D/'Delivery/NightShift/Saved/Screenshots/WindowsEditor'
base=int((D/'Logs/vault.start').read_text())+2
cmd=['ffmpeg','-hide_banner','-v','error','-y','-threads','3','-f','image2pipe','-framerate','60','-vcodec','png','-i','pipe:0','-i',str(D/'Key/Build/KeySound.wav'),'-t','10','-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fade=out:st=9.76:d=.215'.replace('d=.','d=0.'),'-af','afade=out:st=9.76:d=0.22','-c:a','aac','-b:a','256k','-c:v','libx264','-pix_fmt','yuv420p','-preset','medium','-crf','15','-threads','5','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',str(out/'Key.mp4')]
pipe=sp.Popen(cmd,stdin=sp.PIPE)
images={118:'TakeKey',209:'Align',250:'Insert',326:'Turning',465:'Push',563:'Open'}
thumbs=[]
try:
 for f in range(600):
  path=shots/('MovieFrame%05d.png'%(f+base))
  limit=time.monotonic()+225
  while time.monotonic()<limit:
   if path.is_file():
    try:
     with path.open('rb') as p:
      p.seek(-8,2)
      if p.read(4)==b'IEND':break
    except OSError:pass
   time.sleep(.20)
  else:raise TimeoutError(path)
  buf=path.read_bytes();pipe.stdin.write(buf)
  thumbs.append([path.name,hashlib.sha256(buf).hexdigest()])
  if f in images:shutil.copyfile(path,out/(images[f]+'.png'))
  if f%30==0:print('Captured',f+1,flush=True)
finally:
 pipe.stdin.close()
 ret=pipe.wait()
assert ret==0 and len(thumbs)==600
(D/'Review/vault_hashes.txt').write_text(''.join(h+'  '+f+'\n' for f,h in thumbs))
print('FILM READY')



