"""UE-only fixture creation. Hand and camera reference streams are never imported by reconstruction."""
from dual import *
G=np.array([[1.,0,0],[0,0,-1],[0,-1,0]])
def layout():
 return {31:(-35,-7),32:(-35,7),33:(35,-7),34:(35,7)}
def wall():
 lines=[]
 def box(x,y,z,w,h,d,col):
  lines.append(' '.join('%.11g'%v for v in [1,int(col,16),x,-z,-y,0,0,0,1,w,d,h,0]))
 box(0,-6,108.6,440,310,1,'80786d')
 for x in [-35,35]:box(x,-6,108.05,21,29.7,.09,'ffffff')
 dic=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
 for idx,(x,y)in layout().items():
  mask=cv2.aruco.generateImageMarker(dic,idx,6)
  for j in range(6):
   for l,r in np.flatnonzero(np.diff(np.r_[0,(mask[j]==0)*1,0])).reshape(-1,2):
    box(x+((l+r)/2-3)*11/6,y-6+(j-2.5)*11/6,107.994,(r-l)*11/6,11/6,.012,'010101')
 return lines
def shoot(k):
 folder=PREV/'Inputs'
 base={'Rifle':'Room','Pistol':'Other','Free':'Fast'}[k]
 track=T/(k+'.src')
 if k=='Free':
  from gesture import make
  make(track)
 elif not track.exists():shutil.copy2(PREV/'Tracks'/track.name,track)
 if k!='Free':assert sha(track)==sha(PREV/'Tracks'/track.name)
 n,names=stream_header(track)
 lines=(folder/(base+'.scene')).read_text().splitlines()
 poses=[s for s in lines if s.startswith('pose ')]
 if k=='Free':
  # New 108-frame trajectory independent of initialization, includes a brief turn away.
  from gesture import head
  poses=head(n)
 assert n==len(poses)
 # Plain shell only plus an actual fixed wall with printed codes; room props behind that wall are omitted.
 keep=[s for s in lines if s.startswith('4 ') or (s.startswith('1 ')and float(s.split()[3])>-90 and float(s.split()[4])!=0)]
 scene=I/(k+'.scene')
 text='\n'.join(keep+wall()+poses)+'\n'
 if scene.exists():assert scene.read_text()==text
 else:scene.write_text(text)
 cfg=dict(clip=k,frames=n,fps=60)
 for cam,mode,w,angle in [('A',0,1920,74.),('B',11,2560,86.)]:
  label=k+'-'+cam
  raw=capture(label,track,scene,mode,w,k!='Free',angle,wide=cam=='B',depth=cam=='A')
  if cam=='A':
   paths=sorted(raw.glob('*.z16'));assert len(paths)==n and all(x.stat().st_size==512*384*2 for x in paths)
   z=np.stack([np.fromfile(p,dtype='<u2').reshape(384,512)for p in paths])
   assert all((row>0).mean()>.5 for row in z)
   print('Z in mm',np.percentile(z,[0,10,20,50,90,100]),flush=True)
   save(Q/(k+'-raw-z.json'),[sha(p)for p in paths])
  else:assert sha(raw/'poses.bin')==sha(B/(k+'-A')/'poses.bin')
  out=D/'Original'/(label+'.mp4')
  encode(raw,out,n,hevc=cam=='A')
  cfg[cam]=sha(out)
  print('VIDEO',k,cam,utc(),flush=True)
 save(I/(k+'-capture.json'),cfg)
if __name__=='__main__':
 for k in sys.argv[1:]or SCENES:shoot(k)

