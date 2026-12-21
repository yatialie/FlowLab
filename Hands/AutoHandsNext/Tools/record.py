"""Capture the actual standalone UE viewport and pair each frame, in order, with its RGB source."""
from pathlib import Path
import sys,os,math,time,subprocess as sp,json,hashlib,shutil,tempfile,re
from fractions import Fraction
from PIL import Image,ImageDraw,ImageFont
import numpy as np,cv2
from stream import validate
ROOT=Path(__file__).resolve().parents[1]
PLAYER=ROOT/'Player/Windows/NightShift/Binaries/Win64/NightShift.exe'
FLAGS=0x08000000 if os.name=='nt' else 0
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def probe(path,count=False):
 opt=['-count_frames'] if count else []
 x=sp.check_output(['ffprobe','-v','error',*opt,'-select_streams','v:0','-show_entries','stream=width,height,codec_name,nb_frames,nb_read_frames,avg_frame_rate,r_frame_rate,duration','-of','json',str(path)],creationflags=FLAGS)
 return json.loads(x)['streams'][0]
def even(x):return max(2,round(x*.5)*2)
def wh(w,h,edge):
 return (edge,even(h*edge/w)) if w>=h else (even(w*edge/h),edge)
def capture(rundir,track,root,tag,source='play',width=1920,exe=PLAYER):
 rundir,root,track,exe=map(Path,[rundir,root,track,exe])
 a=dict(np.load(rundir/(source+'.npz')));n=len(a['P']);fps=float(a['fps'])
 root=root.resolve();out=root/tag;log=root/(tag+'-ue.log');pose=out/'poses.bin'
 w,h=wh(*a['size'],width);root.mkdir(exist_ok=True,parents=True)
 receipt=root/(tag+'-proof.json')
 stamp=dict(file=sha(track),app=sha(exe),dimensions=[w,h],frames=n)
 if pose.exists() and receipt.exists() and json.loads(receipt.read_text())['capture']==stamp and len(list(out.glob('*.jpg')))==n:
  print('Reused verified capture',tag,n);return out
 if pose.exists():raise FileExistsError(f'Conflicting prior capture at {out}. Use a new folder.')
 args=[str(exe),'-game','-ReviewFrames',f'-Take={track.resolve()}',f'-ReviewRoot={root}',f'-ReviewGroup={tag}','-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK',f'-FPS={fps:.7f}',f'-BENCHMARKSECONDS={max(300,math.ceil(n/fps)+180)}','-RenderOffscreen','-ForceRes',f'-ResX={w}',f'-ResY={h}','-windowed','-NoSplash','-NoLiveCoding','-NoScreenMessages','-NoTextureStreaming','-nosound','-unattended','-NoErrorReport',f'-abslog={log}']
 print('UE GAME',n,w,h,'fps',fps,'exe',exe,flush=True)
 start=time.time()
 proc=sp.Popen(args,creationflags=FLAGS,cwd=exe.parent)
 prev=-1
 while proc.poll() is None:
  k=len(list(out.glob('*.jpg'))) if out.is_dir() else 0
  if k>=prev+150:
   print('viewport',k,'/',n,flush=True);prev=k
  time.sleep(.64)
 if proc.returncode or not pose.exists():raise RuntimeError(f'Capture {proc.returncode}, missing output or aborted. See {log}')
 files=sorted(out.glob('*.jpg'))
 assert [p.name for p in files]==['%06d.jpg'%i for i in range(n)],'Viewport missing a frame'
 result=validate(a,pose)
 if not result['allFrames'] or result['peakDeg']>.1 or result['peakMm']>.1:raise ValueError('Runtime verification error')
 report=dict(seconds=time.time()-start,capture=stamp,pose=result,firstBytes=files[0].stat().st_size,lastBytes=files[-1].stat().st_size)
 receipt.write_text(json.dumps(report,indent=2))
 return out
def band(path,w,h,title):
 # Lettering is outside both images. In-game sphere and skeletal checks do not use this layer.
 H=even(np.clip(w/16,88,130));strip=Image.new('RGB',(w*2,H),'#111a21');g=ImageDraw.Draw(strip)
 prime='#78dfc6';bright='#eef3f6';soft='#afbec8'
 fontroot=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
 def font(size,bold=False):return ImageFont.truetype(str(fontroot/('msyhbd.ttc' if bold else 'msyh.ttc')),int(size))
 def txt(x,y,s,c,pt,bold=False,align='lm'):g.text((x,y),s,c,font(pt,bold),anchor=align)
 for i,lab in enumerate(('原始录像','UE 5.9  /  自动重定向')):
  x=w*i+int(H*.36);color=prime if i else '#ebba87'
  g.rounded_rectangle([x,H*.30,x+H*.048,H*.70],radius=2,fill=color)
  txt(x+H*.21,H*.49,lab,bright,H*.34,True)
 if title and len(title)<30 and w>850:txt(w-H*.42,H*.49,title,soft,H*.285,False,'rm')
 g.line((w,round(H*.26),w,round(H*.74)),fill='#32454e',width=2)
 strip.save(path);return H
def available():
 try:
  return sp.run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i','color=c=gray:s=640x360:r=30:d=0.1','-c:v','h264_nvenc','-f','null','-'],creationflags=FLAGS,stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
 except OSError:return False
def encode(video,imgs,folder,tag,title='',gpu=True,edge=1920,evidence=None):
 imgs,video,folder=map(Path,[imgs,video,folder]);folder.mkdir(exist_ok=True,parents=True)
 n=len(list(imgs.glob('*.jpg')))
 if not n:raise ValueError('No viewport frames')
 fps=probe(video)['avg_frame_rate']
 with Image.open(imgs/'000000.jpg') as start:rw,rh=start.size
 w,h=wh(rw,rh,edge)
 with tempfile.TemporaryDirectory(prefix='Band-',dir=folder) as suffix:
  file=Path(suffix)/'strip.png';H=band(file,w,h,title)
  font='C\\:/Windows/Fonts/consolab.ttf'
  number=int(H*.345);nx=2*w-int(H*3.1)
  from badges import status
  ev=Path(evidence) if evidence else folder/'Hands.npz';banner=Path(suffix)/'status.mp4'
  hud='';extra=[]
  if ev.is_file() and w/H>=13.6:
   ww,hh=status(ev,n,fps,banner,H)
   xpos=int(2*w-ww-3.74*H)//2*2
   hud=f'[base];[base][3:v]overlay=x={xpos}:y={(H-hh)//2}:repeatlast=1'
   extra=['-threads','1','-i',str(banner)]
  # The frame number counts the paired stream, starting at 0. No retiming or shot selection.
  graph=(f"[0:v]scale={w}:{h}:flags=lanczos,setsar=1,setpts=PTS-STARTPTS,format=yuv420p[real];"
    f"[1:v]setsar=1,setpts=PTS-STARTPTS,format=yuv420p,split=2[output][review];"
    f"[review]scale={w}:{h}:flags=lanczos,setsar=1[view];"
    f"[real][view]hstack=inputs=2:shortest=1,pad=iw:ih+{H}:0:{H}[mosaic];"
    f"[2:v]format=yuv420p[band];"
    f"[mosaic][band]overlay=0:0:repeatlast=1{hud},drawtext=fontfile='{font}':text='F %{{n}}':fontcolor=0x9adacb:fontsize={number}:x={nx}:y=({H}-text_h)/2[compare]")
  cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-stats_period','10','-threads','3','-i',str(video),'-threads','3','-framerate',fps,'-i',str(imgs/'%06d.jpg'),'-framerate',fps,'-i',str(file),*extra,'-filter_complex_threads','4','-filter_complex',graph]
  outputs=[]
  for mode,key in (('compare','Compare'),('output','UE')):
   name=folder/(tag+'-'+key+'.mp4')
   temp=folder/(tag+'-'+key+'.tmp.mp4');outputs.append((temp,name))
   cmd+=['-map','['+mode+']','-an','-frames:v',str(n),'-pix_fmt','yuv420p','-g','30','-fps_mode','passthrough']
   if gpu:cmd+=['-c:v','h264_nvenc','-preset','p4','-rc','vbr','-cq','17' if key=='Compare' else '16','-b:v','0','-spatial-aq','1','-aq-strength','7']
   else:cmd+=['-c:v','libx264','-crf','16','-threads','4','-preset','veryfast']
   cmd+=['-movflags','+faststart',str(temp)]
  print('ENCODE',tag,n,'pairs','fps',fps,'GPU',gpu,flush=True)
  result=sp.run(cmd,creationflags=FLAGS)
  if result.returncode:
   if gpu:return encode(video,imgs,folder,tag,title,False,edge,evidence)
   raise RuntimeError('FFmpeg encoding failed')
  for f,final in outputs:
   info=probe(f)
   if int(info['nb_frames'])!=n or abs(float(Fraction(info['avg_frame_rate']))-float(Fraction(fps)))>.005:raise ValueError(f'Frame count mismatch {info}')
   f.replace(final)
  return H

def verify(video,imgs,folder,tag):
 # Decode every frame. Compare thumbnails against both inputs, including the
 # unlabelled UE plate, rather than inferring synchrony from the file duration.
 imgs,folder=Path(imgs),Path(folder);files=sorted(imgs.glob('*.jpg'))
 a=folder/(tag+'-Compare.mp4');b=folder/(tag+'-UE.mp4')
 ai,bi=probe(a),probe(b);n=len(files)
 w=int(ai['width'])//2;h=even(w*bi['height']/bi['width']);margin=int(ai['height'])-h
 if margin<0 or margin>300:raise RuntimeError('picture size mismatch')
 caps=[]
 for f in (video,a,b):
  c=cv2.VideoCapture(str(f),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);assert c.isOpened(),f;caps.append(c)
 def thumb(x):
  y=cv2.resize(x,(112,64),interpolation=cv2.INTER_AREA)
  return cv2.cvtColor(y,cv2.COLOR_BGR2GRAY).astype('f')
 def mae(a,b):return np.mean(np.abs(a-b))
 start=time.time();cv2.setNumThreads(2);rows=[]
 for i,jpeg in enumerate(files):
  x,y,z=[q.read()[1] for q in caps]
  if any(q is None for q in [x,y,z]):raise RuntimeError('Video cut off at frame '+str(i))
  raw=cv2.imdecode(np.fromfile(jpeg,'u1'),cv2.IMREAD_REDUCED_COLOR_4)
  src,ue,compA,compB,game=map(thumb,[x,raw,y[margin:,:w],y[margin:,w:],z])
  rows.append([mae(src,compA),mae(ue,compB),mae(ue,game),float(game.mean()),float(game.std()),float(game.max())])
  if i%450==0:print('verify frame',i,'/',n,flush=True)
 for c in caps:
  if c.read()[0]:raise RuntimeError('Extra frames in video')
  c.release()
 errs=np.array(rows);med=np.median(errs,0);maximum=errs.max(0)
 check=dict(total=n,fullDecode=True,seconds=round(time.time()-start,2),maxMeanAbsoluteLumaDelta=maximum[:3].tolist(),medianMeanAbsoluteLumaDelta=med[:3].tolist(),darkestFrameMean=float(errs[:,3].min()),blackFrames=int((errs[:,5]<20).sum()),bandHeight=margin,video=ai,ue=bi)
 (folder/(tag+'-sync.json')).write_text(json.dumps(check,indent=2));np.savetxt(imgs.parent/(tag+'-luma.csv'),errs,delimiter=',',header='compareSource,compareUE,cleanUE,mean,sd,max',fmt='%.4f',comments='')
 if maximum[:3].max()>6 or check['blackFrames']:raise RuntimeError('Inspect paired video. '+str(check))
 print('VERIFIED',tag,n,maximum[:3].round(2),'black',check['blackFrames'],flush=True)
 return check
if __name__=='__main__':
 mode=sys.argv[1];args=sys.argv[2:]
 if mode=='capture':capture(*args[:4],args[4],int(args[5]))
 elif mode=='encode':encode(*args)
 elif mode=='verify':verify(*args)
