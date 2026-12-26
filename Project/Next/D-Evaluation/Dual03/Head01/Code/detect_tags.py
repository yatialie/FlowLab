"""Image-only detector for the specified rigid objects. No views.bin, skeleton, camera path or mask access."""
from dual import *
geometry=load(I/'geometry.json')
dic=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
settings=cv2.aruco.DetectorParameters()
settings.minMarkerPerimeterRate=.012
settings.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
detector=cv2.aruco.ArucoDetector(dic,settings)
def tags(gray,cam):
 corners,ids,_=detector.detectMarkers(gray)
 table=geometry['room' if cam=='A' else 'cap']
 obs={}
 if ids is not None:
  for tag,uv in zip(ids.ravel(),corners):
   key=str(tag)
   if key not in table:continue
   xyz=np.array(table[key]);pix=uv[0]
   edges=np.linalg.norm(pix-np.roll(pix,1,axis=0),axis=1)
   if min(edges)<7 or np.any(pix<3) or np.any(pix>np.array(gray.shape[::-1])-4):continue
   if key in obs:continue
   obs[key]=pix.tolist()
 return obs
def read(k,cam,w=3840):
 stem=k+'-'+cam
 f=D/'Original'/(stem+'.mp4');info=load(I/(k+'.json'));assert sha(f)==info[cam]
 dst=J/(stem+'-'+str(w)+'-pixels.json')
 spec=dict(source=info[cam],size=w,detection=sha(Path(__file__)),shape=sha(I/'geometry.json'))
 if dst.exists():
  record=load(dst);assert record['cfg']==spec
  return record['pixels']
 st=time.monotonic()
 cap=cv2.VideoCapture(str(f),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 found=[]
 while True:
  ok,bgr=cap.read()
  if not ok:break
  im=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
  if w!=3840:im=cv2.resize(im,(w,w*9//16),interpolation=cv2.INTER_AREA)
  found.append(tags(im,cam))
 cap.release()
 assert len(found)==info['frames']
 sec=time.monotonic()-st
 save(dst,dict(cfg=spec,pixels=found,seconds=sec))
 print(w,stem,'counts',np.bincount([len(x)for x in found]),round(sec,1),utc(),flush=True)
 return found
if __name__=='__main__':
 for k in sys.argv[1:] or SCENES:
  for cam in 'AB':
   for w in (3840,1920):read(k,cam,w)

