"""Assemble the native game capture and synchronized reference. No synthesised in-between video."""
from pathlib import Path
import sys,json,subprocess as sp,numpy as np,cv2,time,os
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(2)
L=Path(__file__).resolve().parents[1];D=L/'Build';out=Path(sys.argv[1])
source=L/'Source'/'Singh-6364305-720.mp4'
proof=L/'NightShift'/'Saved'/'Proof'
fps='60000/1001'
read=lambda i:cv2.imread(str(proof/'Player'/('%05d.jpg'%i)))
speed=60000/1001
options=['-loglevel','error','-y','-hide_banner']
def enc(crf=15):
 return ['-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf',str(crf),'-preset','fast','-threads','6','-profile:v','high','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-g','60','-movflags','+faststart']
def audio():
 return ['-i',str(D/'Slide.wav'),'-map','0:v','-map','1:a','-af','apad=pad_dur=0.003','-c:a','aac','-ar','48000','-b:a','192k']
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
 p=pipe('Pickup-UE-4K.mp4',3840,2160,14)
 for i in range(180):
  frame=read(i);assert frame.shape==(2160,3840,3)
  p.stdin.write(frame.tobytes())
  if i in [0,33,67,90,117,132,148,158,177]:cv2.imwrite(str(out/'Checks'/f'UE-{i:03d}.jpg'),frame,[1,97])
  if i%40==0:print('game',i,flush=True)
 done(p);print('UE finished',flush=True)
def font(n,b=False,m=False):
 file='consolab.ttf' if m and b else 'consola.ttf' if m else 'msyhbd.ttc' if b else 'msyh.ttc'
 return ImageFont.truetype('C:/Windows/Fonts/'+file,n)
fonts=[font(44,True),font(30),font(34,True),font(31,False,True),font(34,True,True),font(25)]
ivory=(238,238,228);dim=(184,195,192);gold=(241,201,137);mint=(149,216,199);dark=(16,27,29)
def bar(stage,i,speedlabel='1.00x',sw=False):
 hdr=Image.new('RGB',(3840,112),dark);foot=Image.new('RGB',(3840,88),dark)
 h=ImageDraw.Draw(hdr);b=ImageDraw.Draw(foot)
 h.rectangle((51,37,60,78),fill=mint);h.rectangle((1971,37,1980,78),fill=gold)
 h.text((88,56),'真人原片',fill=ivory,font=fonts[0],anchor='lm')
 h.text((325,58),'连续俯拍   /   局部放大',fill=dim,font=fonts[1],anchor='lm')
 h.text((1863,58),'Yogendra Singh    /    6364305',fill=dim,font=fonts[3],anchor='rm')
 h.text((2008,56),'UE 5.9',fill=ivory,font=fonts[0],anchor='lm')
 h.text((2212,58),'第一人称实机',fill=dim,font=fonts[1],anchor='lm')
 h.text((3784,56),stage,fill=gold,font=fonts[2],anchor='rm')
 b.text((53,40),'SOURCE   %04d     %05.2f s'%(422+i,(422+i)/speed),fill=mint,font=fonts[3],anchor='lm')
 b.text((1863,40),'原片静音    /    纸张与袖口为拟音' if not sw else '慢放复查    /    无补帧',fill=dim,font=fonts[1],anchor='rm')
 b.text((1973,40),'GAME   %03d    /    180'%(i+1),fill=gold,font=fonts[3],anchor='lm')
 b.text((3784,40),'%s         %.3f s'%(speedlabel,i/speed),fill=ivory,font=fonts[4],anchor='rm')
 b.rectangle((0,81,round(3840*(i+1)/180.),87),fill=gold)
 return np.array(hdr)[:,:,::-1],np.array(foot)[:,:,::-1]
actions=[(0,'01    压住纸角'),(36,'02    顺折边抹平'),(73,'03    右手收指'),(93,'04    挑起纸边'),(120,'05    左手接住'),(159,'06    双手捏稳')]
def scene(i):return [n for f,n in actions if f<=i][-1]
def sync():
 cap=cv2.VideoCapture(str(source));cap.set(1,422)
 p=pipe('Pickup-Compare.mp4',3840,1280,15)
 page=np.empty((1280,3840,3),'uint8')
 for i in range(180):
  ok,orig=cap.read();assert ok and abs(cap.get(1)-423-i)<.2
  hdr,foot=bar(scene(i),i)
  page[:112]=hdr;page[-88:]=foot
  page[112:1192,:1920]=cv2.resize(orig[216:720,192:1088],(1920,1080),interpolation=cv2.INTER_LANCZOS4)
  page[112:1192,1920:]=cv2.resize(read(i),(1920,1080),interpolation=cv2.INTER_AREA)
  page[112:1192,1918:1922]=(29,27,16)
  p.stdin.write(page.tobytes())
  if i in [0,35,68,89,116,132,146,179]:
   cv2.imwrite(str(out/'Checks'/f'Sync-{i:03d}.jpg'),page,[1,95])
  if i%40==0:print('pair',i,flush=True)
 cap.release();done(p);print('pair finished',flush=True)
def review():
 stream=cv2.VideoCapture(str(out/'Pickup-Compare.mp4'))
 h=832;w=2496
 p=sp.Popen(['ffmpeg']+options+['-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',fps,'-i','pipe:0','-i',str(D/'Slide.wav'),'-map','0:v','-map','1:a','-af','apad=pad_dur=12.015','-c:a','aac','-b:a','192k']+enc(16)+[str(out/'Pickup-Review.mp4')],stdin=sp.PIPE)
 for r in range(2):
  stream.set(1,0)
  for i in range(180):
   ok,page=stream.read();assert ok
   if r:page[:112],page[-88:]=bar(scene(i),i,'0.25x',True)
   outim=cv2.resize(page,(w,h),interpolation=cv2.INTER_AREA).tobytes()
   for j in range(4 if r else 1):p.stdin.write(outim)
   if i%60==0:print('review',r,i,flush=True)
 stream.release();done(p);print('slow finished',flush=True)
if __name__=='__main__':
 for target in sys.argv[2:]:dict(movie=clean,sync=sync,review=review)[target]()
