"""Long-form game capture in chronological order. The UE player renders every frame.
Temporary viewport JPEGs are fed losslessly as files to ffmpeg and released immediately.
The original source, verified transforms, frame hashes and downsampled readback remain.
"""
from record import *
from scipy.ndimage import maximum_filter1d
from fusion import norm,project
from viewport import audit
def keep_set(a):
 n=len(a['P']);uv=project(a['kps'],a['focal'],a['size'])
 speed=norm(uv[2:]-uv[:-2]).mean(-1)*a['valid'][1:-1]
 speed=np.r_[0.,speed.max(1),0.] if n>2 else np.zeros(n)
 speed[~a['valid'].all(1)]=0
 idx=np.arange(n)
 good=(maximum_filter1d(speed,size=17)==speed)&(idx>=2)&(idx<n-2)&(speed>12)
 fast=idx[good][np.argsort(-speed[good])][:42]
 uniform=np.linspace(0,n-1,min(n,36)).round().astype(int)
 return set(map(int,np.r_[uniform,fast]))
def thumbnail(buf):
 raw=cv2.imdecode(np.frombuffer(buf,dtype='u1'),cv2.IMREAD_REDUCED_COLOR_4)
 if raw is None:return None
 return cv2.cvtColor(cv2.resize(raw,(112,64),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
def stream_once(video,rundir,track,root,folder,tag,evidence,title,gpu=True,edge=1920,exe=PLAYER):
 video,rundir,track,root,folder,evidence,exe=map(Path,(video,rundir,track,root,folder,evidence,exe))
 root=root.resolve();folder=folder.resolve();folder.mkdir(exist_ok=True,parents=True)
 if not re.fullmatch('[a-zA-Z0-9_]+',tag):raise ValueError('Bad file prefix')
 a=dict(np.load(rundir/'delivery.npz'));n=len(a['P']);rate=float(a['fps'])
 root.mkdir(exist_ok=True,parents=True)
 cv2.setNumThreads(2);keep=keep_set(a)
 log=root/(tag+'-ue.log');receipt=root/(tag+'-proof.json');imgs=root/tag
 imgs.mkdir(exist_ok=True)
 pose=imgs/'poses.bin';sig=dict(file=sha(track),app=sha(exe),frames=n,dimensions=list(wh(*a['size'],2560)),input=sha(video),evidence=sha(evidence))
 if receipt.is_file() and pose.is_file() and (imgs/'frames.npz').is_file() and all((folder/(tag+'-'+s+'.mp4')).is_file()for s in ['Compare','UE']):
  if json.loads(receipt.read_text())['capture']==sig:return
  raise FileExistsError('Please choose a fresh capture directory')
 if pose.exists() or list(imgs.glob('*.jpg')):raise FileExistsError('The prior run has evidence files here. Choose a new capture root.')
 fps=probe(video)['avg_frame_rate']
 rw,rh=wh(*a['size'],2560)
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
  cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-stats_period','10','-threads','3','-i',str(video),'-threads','3','-f','image2pipe','-framerate',fps,'-vcodec','mjpeg','-i','pipe:0','-framerate',fps,'-i',str(file),*extra,'-filter_complex_threads','4','-filter_complex',graph]
  outputs=[]
  for mode,key in (('compare','Compare'),('output','UE')):
   name=folder/(tag+'-'+key+'.mp4')
   temp=folder/(tag+'-'+key+'.tmp.mp4');outputs.append((temp,name))
   cmd+=['-map','['+mode+']','-an','-frames:v',str(n),'-pix_fmt','yuv420p','-g','30','-fps_mode','passthrough']
   if gpu:cmd+=['-c:v','h264_nvenc','-preset','p4','-rc','vbr','-cq','18' if key=='Compare' else '17','-b:v','0','-spatial-aq','1','-aq-strength','7']
   else:cmd+=['-c:v','libx264','-crf','16','-threads','4','-preset','veryfast']
   # Bound storage on long-form clips. The 1440p view and side-by-side frames are not downscaled.
   if n/rate>210:
    cmd+=['-maxrate','58M' if key=='Compare' else '30M','-bufsize','116M' if key=='Compare' else '60M']
   cmd+=['-movflags','+faststart',str(temp)]
  print('ENCODE',tag,n,'pairs','fps',fps,'GPU',gpu,flush=True)

  args=[str(exe),'-game','-ReviewFrames',f'-Take={track.resolve()}',f'-ReviewRoot={root}',f'-ReviewGroup={tag}','-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK',f'-FPS={rate:.7f}',f'-BENCHMARKSECONDS={max(300,math.ceil(n/rate)+180)}','-RenderOffscreen','-ForceRes',f'-ResX={rw}',f'-ResY={rh}','-windowed','-NoSplash','-NoLiveCoding','-NoScreenMessages','-NoTextureStreaming','-nosound','-unattended','-NoErrorReport',f'-abslog={log}']
  encoder=sp.Popen(cmd,stdin=sp.PIPE,creationflags=FLAGS,cwd=ROOT)
  stamps=np.zeros((n,64,112),'u1');digests=[];sizes=[]
  start=time.time();player=None
  try:
   player=sp.Popen(args,creationflags=FLAGS,cwd=exe.parent);deadline=time.monotonic()+225
   for i in range(n):
    filename=imgs/('%06d.jpg'%i);buf=b''
    while True:
     if filename.exists():
      try:buf=filename.read_bytes()
      except PermissionError:pass
      if len(buf)>512 and buf[-2:]==b'\xff\xd9':break
     if player.poll() is not None:
      if filename.is_file() and not buf and time.monotonic()<deadline:
       time.sleep(.035)
       continue
      raise RuntimeError(f'UE capture stopped at {i} of {n}, see {log}')
     if time.monotonic()>deadline:raise TimeoutError(f'No UE output for frame {i}')
     time.sleep(.013)
    if len(buf)>30_000_000:raise ValueError('Unexpected capture size')
    img=thumbnail(buf)
    if img is None:raise RuntimeError('bad viewport frame '+str(i))
    stamps[i]=img;sizes.append(len(buf));digests.append(hashlib.sha256(buf).digest())
    if encoder.poll() is not None:raise BrokenPipeError('encoder stopped')
    encoder.stdin.write(buf)
    if i not in keep:
     # This is a newly created single frame in our own private capture directory, never an input.
     if filename.resolve().parent!=imgs.resolve() or filename.is_symlink():raise OSError('Unsafe capture frame')
     try:filename.unlink()
     except PermissionError:pass
    deadline=time.monotonic()+90
    if i%300==0:print('viewport',i,'/',n,'seconds',round(time.time()-start,1),flush=True)
   encoder.stdin.close()
   if encoder.wait(timeout=240):raise BrokenPipeError('encoding failed')
   if player.wait(timeout=120) or not pose.exists():raise RuntimeError('Unreal did not save the pose readback')
  finally:
   for proc in (encoder,player):
    if proc is not None and proc.poll() is None:
     proc.terminate();proc.wait(timeout=35)
  for temp,final in outputs:
   info=probe(temp)
   if int(info['nb_frames'])!=n or abs(float(Fraction(info['avg_frame_rate']))-rate)>.003:raise ValueError('frame count or rate differs')
   temp.replace(final)
  result=validate(a,pose)
  assert result['allFrames'] and result['peakMm']<.1 and result['peakDeg']<.1
  np.savez_compressed(imgs/'frames.npz',thumbs=stamps,digests=np.frombuffer(b''.join(digests),'u1').reshape(n,32),bytes=sizes)
  data=dict(capture=sig,pose=result,jpegs=n,index=sha(imgs/'frames.npz'),screenSamples=len(keep),seconds=round(time.time()-start,2),encoder='nvenc' if gpu else 'libx264')
  receipt.write_text(json.dumps(data,indent=2))
  print('CAPTURED',tag,n,'samples',len(keep),flush=True)
def perform(video,work,target,root,folder,tag,title='',check=True):
 target,root,folder=map(Path,(target,root,folder))
 track=target/(tag+'.ahp');evidence=target/'Hands.npz'
 try:stream_once(video,work,track,root,folder,tag,evidence,title,available())
 except BrokenPipeError:
  retry=root/'software-encode'
  print('Software encode retry',flush=True)
  stream_once(video,work,track,retry,folder,tag,evidence,title,False);root=retry
 if check:certify(video,work,target,root,folder,tag)
 return root
def certify(video,work,target,root,folder,tag):
 root,target,folder=map(Path,(root,target,folder));stamp=json.loads((root/(tag+'-proof.json')).read_text())
 assert sha(target/(tag+'.ahp'))==stamp['capture']['file'] and sha(PLAYER)==stamp['capture']['app']
 assert sha(root/tag/'frames.npz')==stamp['index'] and stamp['capture']['input']==sha(Path(video))
 verify(video,root/tag,folder,tag)
 audit(tag,'delivery',Path(work),root/tag,root)
 shutil.copyfile(root/tag/'poses.bin',target/'UE-pose.bin')
 print('DECODED',tag,flush=True)
def verify(video,imgs,folder,tag):
 # Decode every frame. Compare thumbnails against both inputs, including the
 # unlabelled UE plate, rather than inferring synchrony from the file duration.
 imgs,folder=Path(imgs),Path(folder);files=np.load(imgs/'frames.npz')['thumbs']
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
  ue=jpeg.astype('f')
  src,compA,compB,game=map(thumb,[x,y[margin:,:w],y[margin:,w:],z])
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
 if mode=='full':perform(*args)
 elif mode=='check':certify(*args)
 elif mode=='capture':perform(*args,check=False)
 else:raise ValueError(mode)