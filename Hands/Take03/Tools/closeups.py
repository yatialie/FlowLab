import sys,time,subprocess as sp
from pathlib import Path
base=Path(__file__).resolve().parents[1]
o=Path(sys.argv[1])
p=base/'Review'
shots=[
('hero',126,96,1568,720,158,'01   拇指按键'),
('hero',399,114,1952,326,186,'02   双手交接'),
('vault',46,84,1664,610,235,'03   对捏取钥匙'),
('vault',211,90,1728,420,205,'04   插入锁芯'),
('vault',300,74,1632,425,230,'05   旋转解锁'),
('vault',404,108,2048,240,89,'06   推门松手')]
paths=[]
for i,(key,fr,count,w,x,y,label) in enumerate(shots):
 h=w*9//16; x=min(2560-w,x);y=min(1440-h,y)
 fld=base/('Screen' if key=='hero' else 'Delivery')/'NightShift/Saved/Screenshots/WindowsEditor'
 start=int((base/f'Logs/{key}.start').read_text())+fr+2
 deadline=time.monotonic()+210
 while not (fld/('MovieFrame%05d.png'%(start+count+1))).is_file():
  if time.monotonic()>deadline:raise TimeoutError(i)
  time.sleep(.5)
 font='C\\:/Windows/Fonts/msyhbd.ttc'
 text=p/'caption.txt';text.write_text(label,encoding='utf8')
 vf=f"crop={w}:{h}:{x}:{y},scale=1536:864:flags=lanczos:out_color_matrix=bt709,format=yuv420p,drawtext=fontfile='{font}':textfile=caption.txt:fontsize=28:x=44:y=788:fontcolor=white:box=1:boxcolor=black@0.60:boxborderw=13"
 path=p/('Detail%d.mp4'%i)
 sp.run(['ffmpeg','-hide_banner','-v','error','-threads','3','-y','-framerate','30','-start_number',str(start),'-i',str(fld/'MovieFrame%05d.png'),'-frames:v',str(count),'-vf',vf,'-an','-c:v','libx264','-preset','fast','-crf','15','-threads','5','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',str(path)],check=True,cwd=p)
 print('done',i);paths.append(path)
edl=p/'cut.txt';edl.write_text(''.join("file '"+path.name+"'\n" for path in paths))
sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(edl),'-c','copy','-movflags','+faststart',str(o/'Hands-Detail.mp4')],check=True)
print('DONE',sum(s[2] for s in shots))
