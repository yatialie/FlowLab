"""HD review. Captures from two independent UE passes. All labels live outside the measured frame."""
from lab import *
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(2)
def font(px,bold=True,en=False):return ImageFont.truetype('C:/Windows/Fonts/'+(('consolab.ttf'if bold else'consola.ttf')if en else ('msyhbd.ttc' if bold else 'msyh.ttc')),px)
F=(90,110,130)
def plate(k,f):
 key=k+str(f);title=('步枪' if k.endswith('Rifle')else'手枪')+(' · 隐藏道具' if k.startswith('Bare')else'')
 h=120;img=Image.new('RGB',(3840,h),'#0d1720');g=ImageDraw.Draw(img)
 for side,(color,text) in enumerate([('#ffc985','UE 原动作'),('#69e1c7','单机位反推  /  同骨架')]):
  x=1920*side+44;g.rounded_rectangle((x,34,x+7,86),3,fill=color)
  g.text((x+32,60),text,font=font(41),fill='#ecf1fa',anchor='lm')
 g.text((1872,60),title+'换弹    /    '+str(f)+'° 水平视野',font=font(36,False),fill='#b7c5d1',anchor='rm')
 g.text((3430,60),'UE 5.9     /     60 fps',font=font(34,True,True),fill='#99b7c8',anchor='rm')
 img.save(Q/(key+'-head.png'))
def pair(k,f):
 key=k+str(f);src=B/('Aligned'+key)
 final=C/(key+'-Same.mp4');n=load(src/'complete.json')['frames']
 plate(k,f)
 cmd=("[0:v]scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p[a];[1:v]scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p[b];"
  "[a][b]hstack=inputs=2:shortest=1,pad=iw:ih+120:0:120[t];[t][2:v]overlay=0:0:repeatlast=1,drawtext=fontfile='C\\:/Windows/Fonts/consolab.ttf':text='F %{n}':fontcolor=0x78e4cc:fontsize=42:x=3500:y=(120-text_h)/2[p]")
 ff('-threads','3','-i',D/'Original'/(key+'.mp4'),'-threads','3','-framerate','60','-start_number',0,'-i',src/'%06d.jpg','-framerate','60','-i',Q/(key+'-head.png'),'-filter_complex_threads','4','-filter_complex',cmd,'-map','[p]','-fps_mode','passthrough','-frames:v',n,'-an','-g','20','-pix_fmt','yuv420p','-c:v','h264_nvenc','-preset','p5','-cq','16','-b:v','0','-maxrate','76M','-bufsize','125M','-movflags','+faststart',final)
 print('PAIR',key,probe(final),flush=True)
def bar(k,mode,width,who):
 # Panel names printed in a dedicated row above the 16:9 pictures.
 title='步枪' if k=='Rifle'else'手枪';size=(width,88)
 text={'ref':'原动作    /    '+title+'换弹',90:'90°  录制',110:'110°  录制',130:'130°  录制'}[who]
 img=Image.new('RGB',size,'#0d1822');g=ImageDraw.Draw(img)
 if who=='ref':note='90° 游戏视野'
 else:note='自动还原    /    90° 游戏视野'
 v='#fdc779'if who=='ref'else'#6de1c6'
 g.rounded_rectangle((28,22,34,66),3,fill=v)
 g.text((60,43),text,anchor='lm',font=font(35),fill='#e6eff7')
 g.text((width-32,43),note,anchor='rm',font=font(28,False),fill='#b5c5d3')
 return cv2.cvtColor(np.array(img),cv2.COLOR_RGB2BGR)
def stream(filename,w,h,rate,n):
 return sp.Popen(['ffmpeg','-y','-nostdin','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',str(w)+'x'+str(h),'-r',str(rate),'-i','pipe:0','-filter_threads','3','-an','-frames:v',str(n),'-c:v','h264_nvenc','-preset','p5','-cq','16','-b:v','0','-maxrate','72M','-bufsize','128M','-g','24','-pix_fmt','yuv420p','-movflags','+faststart',str(filename)],stdin=sp.PIPE,creationflags=FLAGS)
def panel(k):
 labels=['ref',90,110,130];key=k+'90'
 folders=[B/('Take'+key),B/('Aligned'+key),B/('Game'+k+'110'),B/('Game'+k+'130')]
 count=load(folders[0]/'complete.json')['actual']['samples']
 config=[load(p/'complete.json') for p in folders]
 w,h=1792,1008;shape=(2*(h+88)+4,w*2+4)
 art=np.full((*shape,3),9,'u1');file=C/(k+'-Game90.mp4')
 poly=[(i//2*(h+92),i%2*(w+4))for i in range(4)]
 for i,(r,c) in enumerate(poly):art[r:r+88,c:c+w]=bar(k,90,w,labels[i])
 enc=stream(file,shape[1],shape[0],60,count)
 thumbs=[]
 for index in range(count):
  for i,(r,c) in enumerate(poly):
   im=cv2.imread(str(folders[i]/('%06d.jpg'%index)));assert im is not None
   art[r+88:r+88+h,c:c+w]=cv2.resize(im,(w,h),interpolation=cv2.INTER_AREA)
  enc.stdin.write(art.tobytes())
  thumbs.append(cv2.resize(art,(320,196),interpolation=cv2.INTER_AREA))
 enc.stdin.close();assert enc.wait()==0
 np.save(Q/(k+'-montage.npy'),np.stack(thumbs))
 print('GAME LENS',file,probe(file),flush=True)
def overview():
 # Native game view at normal playback, followed by the same two actions with all frames held for 4x longer.
 items=[C/(k+'-Game90.mp4') for k in MOVES]
 out=C/'GameView.mp4'
 blocks=[]
 for k in MOVES:
  for slow in [False,True]:
   s=Image.new('RGBA',(3588,103),(0,0,0,0));g=ImageDraw.Draw(s)
   g.rectangle([0,0,3588,102],fill='#08121a')
   title='步枪换弹'if k=='Rifle'else'手枪换弹'
   g.text((38,51),title+'      /      原动作与三档反推',anchor='lm',font=font(40),fill='#ecf2f6')
   g.text((3550,51),'固定 90° 回放     ·     '+('四分之一速' if slow else '正常速度'),anchor='rm',font=font(37),fill='#6be2ca')
   blocks.append(cv2.cvtColor(np.array(s),cv2.COLOR_RGBA2BGR))
 h,w=2224,3588
 # Review at 30 fps, full 60 Hz source for slow motion.
 b=stream(out,w,h+104,30,630)
 full=np.full((h+104,w,3),9,'u1');count=0;truth=[]
 for slow in [False,True]:
  for j,item in enumerate(items):
   cap=cv2.VideoCapture(str(item),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);n=int(cap.get(7))
   full[:103]=blocks[2*j+int(slow)]
   for i in range(n):
    ok,im=cap.read();assert ok and im.shape==(2196,3588,3)
    if not slow and i%2:continue
    full[104:2300]=im
    cv2.rectangle(full,(0,2300),(3587,2327),(29,25,21),-1)
    cv2.rectangle(full,(0,2306),(int(w*(i+1)/n),2318),(187,209,82),-1)
    for _ in range(2 if slow else 1):
     b.stdin.write(full.tobytes());truth.append(cv2.resize(full,(320,208),interpolation=cv2.INTER_AREA));count+=1
   cap.release()
 assert count==630
 b.stdin.close();assert b.wait()==0
 np.save(Q/'game-thumbs.npy',np.stack(truth));print('REEL',probe(out),flush=True)
def verify(k,f):
 key=k+str(f);final=C/(key+'-Same.mp4')
 readers=[cv2.VideoCapture(str(file),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]) for file in [D/'Original'/(key+'.mp4'),final]]
 y=load(B/('Aligned'+key)/'complete.json');n=y['frames']
 for a in readers:assert a.isOpened()and abs(a.get(5)-60)<.001 and a.get(7)==n
 matrix=[]
 def thumb(z):return cv2.resize(z,(144,81),interpolation=cv2.INTER_AREA).astype('f')
 for i in range(n):
  x,z=[u.read()[1]for u in readers];assert x is not None and z is not None
  y0=cv2.imread(str(B/('Aligned'+key)/('%06d.jpg'%i)),cv2.IMREAD_REDUCED_COLOR_2)
  row=[float(np.abs(thumb(x)-thumb(z[120:,:1920])).mean()),float(np.abs(thumb(y0)-thumb(z[120:,1920:])).mean())]
  matrix.append(row)
 assert not any(a.read()[0] for a in readers)
 for a in readers:a.release()
 mx=np.max(matrix,0)
 assert max(mx)<4
 store(E/(key+'-same-decode.json'),dict(video=sha(final),n=n,metadata=probe(final),maxDifference=mx.tolist(),medianDifference=np.median(matrix,0).tolist()))
 print('PAIRED',key,n,mx,flush=True)
def check_overview():
 for k in ['Rifle','Pistol','GameView']:
  file=C/((k+'-Game90'if k!='GameView'else k)+'.mp4');ref=np.load(Q/((k+'-montage'if k!='GameView'else'game-thumbs')+'.npy'))
  v=cv2.VideoCapture(str(file),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,4]);assert v.isOpened()and int(v.get(7))==len(ref)
  vals=[]
  for source in ref:
   ok,im=v.read();assert ok
   vals.append(float(np.abs(cv2.resize(im,source.shape[:2][::-1],interpolation=cv2.INTER_AREA).astype('f')-source).mean()))
  assert not v.read()[0];v.release();assert max(vals)<5
  store(E/(k+'-game-decode.json'),dict(n=len(ref),video=sha(file),metadata=probe(file),maxDelta=max(vals)))
  print('QUAD',k,len(vals),max(vals),flush=True)
if __name__=='__main__':
 for op in sys.argv[1:]:
  if op=='pair':
   for k in MOVES:
    for f in FOVS:pair(k,f)
  if op=='game':
   for k in MOVES:panel(k)
   overview()
  if op=='verify':
   for k in MOVES:
    for f in FOVS:verify(k,f)
   check_overview()
