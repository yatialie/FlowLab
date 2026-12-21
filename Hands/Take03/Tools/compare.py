import numpy as np,cv2,subprocess as sp,json,sys,time
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=Path(sys.argv[1])
orig=cv2.VideoCapture(str(root/'Source/Captured/preview.mp4'))
frame_map=np.loadtxt(root/'Note/Review/sources.csv',delimiter=',',skiprows=1)
base=root/'NightShift/Saved/Proof/Note'
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd' if b else 'msyh')+'.ttc',n)
def makebar(stage,ed):
 img=Image.new('RGB',(2240,772),(18,24,26));p=ImageDraw.Draw(img)
 p.text((33,38),'真人视频   /   FAH 手部跟踪',font=font(28,True),anchor='lm',fill=(236,238,225))
 p.text((1153,38),'UE 5.9   /   第一人称实机',font=font(28,True),anchor='lm',fill=(236,238,225))
 p.text((2199,38),stage,font=font(28,True),anchor='rm',fill=(234,194,117))
 p.text((34,734),'Yogendra Singh · Pexels 6364305',font=font(21),anchor='lm',fill=(179,188,181))
 p.text((1154,734),'原片剪辑点   ·   姿势过渡' if ed else '手腕与指节重定向   ·   纸面接触修正',font=font(22),anchor='lm',fill=(237,196,109) if ed else (179,188,181))
 return np.ascontiguousarray(np.array(img)[:,:,::-1])
stages=[(0,'01    取纸'),(158,'02    双手展开'),(241,'03    停留阅读'),(352,'04    沿折痕合拢'),(437,'05    压平'),(550,'06    捏起收拢'),(736,'07    放入收件盘')]
bar={(k,e):makebar(k,e) for f,k in stages for e in [0,1]}
pipe=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-video_size','2240x772','-r','60','-i','pipe:0','-i',str(root/'Note/Build/Letter.wav'),'-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-threads','5','-crf','16','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out/'Capture-vs-UE.mp4')],stdin=sp.PIPE)
cv2.setNumThreads(2);at=-1
try:
 for f in range(900):
  b=frame_map[f];k=round(b[2])-402
  while at<k:
   ok=orig.grab();at+=1
   assert ok
  ok,a=orig.retrieve();assert ok
  # Keep the overhead shot in frame, with no geometric warping.
  shot=base/f'{f:05d}.jpg'
  deadline=time.monotonic()+80
  while not shot.is_file():
   if time.monotonic()>=deadline:raise TimeoutError(shot)
   time.sleep(.15)
  u=cv2.imread(str(shot));assert u is not None
  stage=[n for frame,n in stages if frame<=f][-1]
  im=bar[stage,int(b[-1])].copy()
  im[76:706,:1120]=cv2.resize(a,(1120,630),interpolation=cv2.INTER_AREA)
  im[76:706,1120:]=cv2.resize(u,(1120,630),interpolation=cv2.INTER_AREA)
  im[76:706,1118:1122]=(26,24,18)
  cv2.putText(im,'SOURCE  %04d    %05.2fs'%(k+402,(k+402)*1001/60000),(787,744),cv2.FONT_HERSHEY_DUPLEX,.74,(208,214,208),1,cv2.LINE_AA)
  cv2.putText(im,'UE  %03d     %05.2fs'%(f,f/60),(1930,744),cv2.FONT_HERSHEY_DUPLEX,.74,(208,214,208),1,cv2.LINE_AA)
  im[-5:,:round(2240*(f+1)/900)]=(120,189,234)
  pipe.stdin.write(im.tobytes())
  if f%100==0:print(f,flush=True)
finally:
 pipe.stdin.close();ret=pipe.wait()
assert ret==0 and f==899
print('MATCH OK')
