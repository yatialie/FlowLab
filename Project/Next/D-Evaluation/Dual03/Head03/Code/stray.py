"""Read-only Stray Scanner 1.4 importer. No extraction of arbitrary archive paths.
odometry.csv contains camera-to-world rotation in optical right/down/forward axes
(scanner's OdometryEncoder already multiplies q_WA by q_AC). Metres -> cm.
"""
from dual import *
import zipfile,io,csv
def label_ok(s):
 if not re.fullmatch('[A-Za-z0-9_-]{1,48}',s):raise ValueError('Invalid recording label')
 return s
def pts(video):
 q=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',str(video)],creationflags=FLAGS))
 p=np.array([float(x['best_effort_timestamp_time'])for x in q['frames']]);assert np.all(np.diff(p)>0)
 return p-p[0]
def csvrows(stream):
 return [{k.strip():v.strip() for k,v in row.items()if k and v} for row in csv.DictReader(io.StringIO(stream.decode('utf-8-sig')),skipinitialspace=True)]
def import_zip(src,k):
 k=label_ok(k);dst=L/'Recordings'/k;dst.mkdir(parents=True,exist_ok=True)
 if (dst/'source.json').exists() and load(dst/'source.json')['zip']!=sha(src):raise ValueError('Choose another recording label')
 with zipfile.ZipFile(src)as archive:
  roots=[z[:-len('odometry.csv')] for z in archive.namelist()if z.split('/')[-1]=='odometry.csv' and not z.startswith('__MACOSX/')]
  if len(roots)!=1:raise ValueError('Expect exactly one Stray Scanner take per archive')
  root=roots[0];entries=set(archive.namelist())
  def read(name,limit=12000000):
   f=archive.getinfo(root+name)
   if f.file_size>limit:raise ValueError('Entry too large for this stage')
   return archive.read(f)
  srcvideo=dst/'rgb.mp4'
  info=archive.getinfo(root+'rgb.mp4')
  if info.file_size>2**31:raise ValueError('Split long recordings at capture')
  if not srcvideo.exists():
   with archive.open(info)as fi,srcvideo.open('xb')as fo:shutil.copyfileobj(fi,fo)
  import zlib
  with srcvideo.open('rb')as f:
   crc=0
   for block in iter(lambda:f.read(1<<20),b''):crc=zlib.crc32(block,crc)
  assert crc==info.CRC
  meta=probe(srcvideo);w=meta['width'];h=meta['height']
  rows=csvrows(read('odometry.csv'));n=len(rows);assert n==int(meta['nb_frames']) and 1<n<=5400
  stamp=pts(srcvideo)
  original_count=len(stamp)
  if len(stamp)!=n:
   # A leading discard flag is common with the iOS edit list. Preserve every coded frame.
   extra=dst/'full-stream.mp4'
   run(['ffmpeg','-v','error','-y','-ignore_editlist','1','-i',srcvideo,'-map','0:v','-c:v','copy','-use_editlist','0',extra])
   stamp=pts(extra)
   if len(stamp)!=n:raise ValueError('Cannot associate frames with sensor rows, no silent padding')
   srcvideo=extra
  nums=np.array([int(r['frame'])for r in rows])
  assert np.all(np.diff(nums)>0)
  od=np.array([[float(r[key])for key in ('timestamp','x','y','z','qx','qy','qz','qw')]for r in rows])
  assert np.isfinite(od).all() and np.all(np.diff(od[:,0])>0) and abs(np.linalg.norm(od[:,4:],axis=1)-1).max()<.002
  t=od[:,0]-od[0,0];delta=np.diff(t);period=np.median(delta)
  K=np.tile(np.loadtxt(io.BytesIO(read('camera_matrix.csv')),delimiter=','),(n,1,1))
  for i,r in enumerate(rows):
   if all(r.get(j) for j in ('fx','fy','cx','cy')):
    fx,fy,cx,cy=map(float,[r[j] for j in ('fx','fy','cx','cy')]);K[i]=[[fx,0,cx],[0,fy,cy],[0,0,1]]
  assert np.isfinite(K).all() and min(K[:,0,0])>0 and min(K[:,1,1])>0
  imu=csvrows(read('imu.csv',32000000)) if root+'imu.csv' in entries else []
  samples=np.array([[float(r[j])for j in ('timestamp','a_x','a_y','a_z','alpha_x','alpha_y','alpha_z')]for r in imu])
  backwards=int(np.sum(np.diff(samples[:,0])<0)) if len(imu)else 0
  if len(imu):
   assert np.isfinite(samples).all()
   samples=samples[np.argsort(samples[:,0],kind='stable')]
  R=Rot.from_quat(od[:,4:]).as_matrix();p=100*od[:,1:4]
  # Use the native orientation and frame ordinal. Some MP4 PTS differ slightly from the original acquisition timestamps.
  depth=[];conf=[];lost=[];lostc=[]
  for i,j in enumerate(nums):
   for sub,arr,lst,tp in [('depth',depth,lost,np.uint16),('confidence',conf,lostc,np.uint8)]:
    name=f'{sub}/{j:06d}.png'
    if root+name in entries:
     a=cv2.imdecode(np.frombuffer(read(name,2000000),np.uint8),-1)
     if a is None or a.dtype!=tp or a.shape!=(192,256):raise ValueError('Unexpected depth/confidence type or size')
    else:a=np.zeros((192,256),tp);lst.append(int(j))
    arr.append(a)
  depth=np.stack(depth);conf=np.stack(conf)
  assert conf.max()<=2 and not (len(lost)==n)
  if abs(w/h-4/3)>.01:raise ValueError('Check RGB crop/orientation vs depth before fusion')
  warp=1000*(stamp-t)
  rot=np.degrees(Rot.from_matrix(R@R[0].T).magnitude())
  record=dict(zip=sha(src),originalRGB=sha(dst/'rgb.mp4'),decodableByDefault=original_count,inputFile=srcvideo.name,rgb=sha(srcvideo),format=meta,frames=n,elapsed=t[-1],medianHz=1/period,effectiveHz=(n-1)/t[-1],
    longGaps=int((delta>1.5*period).sum()),equivalentMissing=int(np.maximum(0,np.rint(delta/period)-1).sum()),maxGapMs=1000*delta.max(),
    ptsMinusClockMs=[float(warp.min()),float(warp.max())],fov=list(map(float,np.percentile(np.degrees(2*np.arctan(w/2/K[:,0,0])),[0,50,100]))),
    imu=len(imu),imuOutOfOrder=backwards,imuStartRel=float(samples[0,0]-od[0,0])if len(imu)else None,imuEndRel=float(samples[-1,0]-od[0,0])if len(imu)else None,
    imuRate=float(1/np.median(np.diff(samples[:,0])))if len(imu)>1 else None,accelMagnitude=float(np.median(np.linalg.norm(samples[:,1:4],axis=1)))if len(imu)else None,
    maxRotation=float(rot.max()),maxDisplacementCm=float(np.linalg.norm(p-p[0],axis=1).max()),confidence=np.bincount(conf.ravel(),minlength=3).tolist(),
    missingZ=lost,missingConf=lostc,distortionFiles=sum(x.startswith(root+'distortion/') and x.endswith('.bin') for x in entries),
    highPercent=float(100*(conf==2).mean()),nonzeroPercent=float((depth>0).mean()*100))
  np.savez_compressed(dst/'timing.npz',time=t,ids=nums,pts=stamp,K=K,R=R,center=p,width=w,height=h,imu=samples,epoch=od[0,0])
  np.savez_compressed(dst/'depth.npz',z=depth,conf=conf)
  save(dst/'source.json',record)
  print(json.dumps(record,indent=2))
  return record
if __name__=='__main__':import_zip(Path(sys.argv[1]),sys.argv[2])

