"""Assemble the native game capture and synchronized reference. No synthesised in-between video."""
from pathlib import Path
import sys,json,subprocess as sp,numpy as np,cv2,time,os
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(2)
L=Path(__file__).resolve().parents[1];D=L/'Build';out=Path(sys.argv[1])
source=L/'Source'/'6787193.mp4'
proof=L/'NightShift'/'Saved'/'Proof'
fps='30'
read=lambda i:cv2.imread(str(proof/'Player'/('%05d.jpg'%i)))
speed=30
options=['-loglevel','error','-y','-hide_banner']
def enc(crf=15):
 return ['-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf',str(crf),'-preset','fast','-threads','6','-profile:v','high','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-g','60','-movflags','+faststart']
def audio():
 return ['-i',str(D/'Folio.wav'),'-map','0:v','-map','1:a','-c:a','aac','-ar','48000','-b:a','192k']
def pipe(dest,w,h,crf=16,sound=True):
 args=['ffmpeg']+options+['-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',fps,'-i','pipe:0']
 return sp.Popen(args+(audio() if sound else ['-an'])+enc(crf)+[str(out/dest)],stdin=sp.PIPE)
def done(p):
 p.stdin.close()
 if p.wait()!=0:raise ValueError('encode')
def clean():
 frames=sorted((proof/'Player').glob('*.jpg'))
 assert len(frames)==180 and all(path.stem==f'{n:05d}' for n,path in enumerate(frames))
 assert read(0).shape==(2160,3840,3)
 # Decoded full-resolution RGB JPEG, converted once to Rec.709 limited-range.
 p=pipe('Letter-UE-4K.mp4',3840,2160,14)
 for i in range(180):
  frame=read(i);assert frame.shape==(2160,3840,3)
  p.stdin.write(frame.tobytes())
  if i in [0,32,64,76,86,104,121,141,149,158,165,176]:cv2.imwrite(str(out/'Checks'/f'UE-{i:03d}.jpg'),frame,[1,97])
  if i%40==0:print('game',i,flush=True)
 done(p);print('UE finished',flush=True)
def font(n,b=False,m=False):
 file='consolab.ttf' if m and b else 'consola.ttf' if m else 'msyhbd.ttc' if b else 'msyh.ttc'
 return ImageFont.truetype('C:/Windows/Fonts/'+file,n)
fonts=[font(44,True),font(30),font(34,True),font(31,False,True),font(34,True,True),font(25)]
ivory=(238,238,228);dim=(184,195,192);gold=(241,201,137);mint=(149,216,199);dark=(16,27,29)
def bar(i,core=False,slow=False):
 start=75 if core else 0
 hdr=Image.new('RGB',(3840,112),dark);foot=Image.new('RGB',(3840,88),dark)
 h=ImageDraw.Draw(hdr);b=ImageDraw.Draw(foot)
 h.rectangle((51,37,60,78),fill=mint);h.rectangle((1971,37,1980,78),fill=gold)
 h.text((88,56),'真人原片',fill=ivory,font=fonts[0],anchor='lm')
 h.text((325,58),'连续俯拍   /   手部特写',fill=dim,font=fonts[1],anchor='lm')
 h.text((1863,58),'Artem Podrez    /    6787193',fill=dim,font=fonts[3],anchor='rm')
 h.text((2008,56),'UE 5.9',fill=ivory,font=fonts[0],anchor='lm')
 h.text((2212,58),'第一人称实机',fill=dim,font=fonts[1],anchor='lm')
 h.text((3784,56),scene(i),fill=gold,font=fonts[2],anchor='rm')
 b.text((53,40),'SOURCE   %03d      %05.2f s'%(i,i/30),fill=mint,font=fonts[3],anchor='lm')
 b.text((1863,40),'原片无声    /    纸张与袖口为拟音' if not slow else '逐帧慢放    /    无补帧',fill=dim,font=fonts[1],anchor='rm')
 b.text((1973,40),'GAME   %03d      %05.2f s'%(i,i/30),fill=gold,font=fonts[3],anchor='lm')
 b.text((3784,40),'%s      %03d  /  %03d'%('0.25x' if slow else '1.00x',i-start+1,90 if core else 180),fill=ivory,font=fonts[4],anchor='rm')
 b.rectangle((0,81,round(3840*(i-start+1)/(90 if core else 180)),87),fill=gold)
 return np.array(hdr)[:,:,::-1],np.array(foot)[:,:,::-1]
actions=[(0,'01    伸手取信'),(23,'02    固定信封'),(52,'03    捏住纸边'),(75,'04    提起信封'),(96,'05    左手接稳'),(125,'06    抽出卡片'),(153,'07    分开两手')]
def scene(i):return [n for f,n in actions if f<=i][-1]
def sync():
 cap=cv2.VideoCapture(str(source))
 p=pipe('Letter-Full.mp4',3840,1280,15)
 page=np.empty((1280,3840,3),'uint8')
 for i in range(180):
  ok,orig=cap.read();assert ok and abs(cap.get(1)-1-i)<.2
  page[:112],page[1192:]=bar(i)
  page[112:1192,:1920]=orig[168:1248,320:2240]
  page[112:1192,1920:]=cv2.resize(read(i),(1920,1080),interpolation=cv2.INTER_AREA)
  page[112:1192,1918:1922]=(29,27,16)
  p.stdin.write(page.tobytes())
  if i in [0,30,66,82,94,104,128,141,149,158,164,179]:cv2.imwrite(str(out/'Checks'/f'Sync-{i:03d}.jpg'),page,[1,95])
  if i%40==0:print('full',i,flush=True)
 cap.release();done(p);print('FULL DONE',flush=True)
def core():
 cap=cv2.VideoCapture(str(source));cap.set(1,75)
 cmd=['ffmpeg']+options+['-f','rawvideo','-pix_fmt','bgr24','-s','3840x1280','-r',fps,'-i','pipe:0','-ss','2.5','-t','3.0','-i',str(D/'Folio.wav'),'-map','0:v','-map','1:a','-af','afade=t=in:d=0.045,afade=t=out:st=2.925:d=0.075','-c:a','aac','-b:a','192k']+enc(15)+[str(out/'Letter-3s.mp4')]
 p=sp.Popen(cmd,stdin=sp.PIPE)
 page=np.empty((1280,3840,3),'uint8')
 for i in range(75,165):
  ok,orig=cap.read();assert ok and abs(cap.get(1)-1-i)<.2
  page[:112],page[1192:]=bar(i,True)
  page[112:1192,:1920]=orig[168:1248,320:2240]
  page[112:1192,1920:]=cv2.resize(read(i),(1920,1080),interpolation=cv2.INTER_AREA)
  page[112:1192,1918:1922]=(29,27,16)
  p.stdin.write(page.tobytes())
  if i%30==0:print('core',i,flush=True)
 cap.release();done(p);print('CORE DONE',flush=True)
def review():
 stream=cv2.VideoCapture(str(out/'Letter-3s.mp4'))
 h=832;w=2496
 p=sp.Popen(['ffmpeg']+options+['-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',fps,'-i','pipe:0','-i',str(out/'Letter-3s.mp4'),'-map','0:v','-map','1:a','-af','atrim=duration=3,apad=whole_dur=15','-c:a','aac','-b:a','192k']+enc(16)+[str(out/'Letter-Slow.mp4')],stdin=sp.PIPE)
 for r in range(2):
  stream.set(1,0)
  for i in range(90):
   ok,page=stream.read();assert ok
   if r:page[:112],page[-88:]=bar(i+75,True,True)
   im=cv2.resize(page,(w,h),interpolation=cv2.INTER_AREA).tobytes()
   for j in range(4 if r else 1):p.stdin.write(im)
   if i%45==0:print('review',r,i,flush=True)
 stream.release();done(p);print('SLOW DONE',flush=True)
if __name__=='__main__':
 for target in sys.argv[2:]:dict(movie=clean,sync=sync,core=core,review=review)[target]()
