"""UE-only simulation inputs. Never imported by the visual estimator."""
from dual import *
from scipy.interpolate import CubicSpline
G=np.array([[1.,0,0],[0,0,-1],[0,-1,0]])
def yaw(a):return Rot.from_euler('y',a,degrees=True).as_matrix()
def rigid(p,r):
 return [*(G@p),*Rot.from_matrix(G@r@G).as_quat()]
def write(vals):return ' '.join('%.10g'%x for x in vals)
def make_targets():
 lines=[];spec={'room':{},'cap':{}}
 def block(kind,tint,p,size,r=np.eye(3),tube=False):
  lines.append(write([kind,tint,*rigid(p,r),*np.abs(G@size),int(tube)]))
 dic=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
 # The estimator knows each printed object's dimensions in its OWN frame only.
 # The simulated mounting and room position are deliberately not identity transforms.
 mounts={1:(np.array([2.,-1.,96.]),Rot.from_euler('xyz',[1,1,-1],degrees=True).as_matrix()),
         2:(np.array([.55,-8.15,-1.25]),Rot.from_euler('xyz',[-4,3,2.4],degrees=True).as_matrix())}
 def tag(kind,num,c,r,w):
  t,u=mounts[kind]
  def part(tint,x,y,z,ww,hh,th):
   block(kind,tint,t+u@(c+r@[x,y,z]),[ww,hh,th],u@r)
  border=w*1.26
  part(2,0,0,.255,border+.14,border+.14,.19)
  part(1,0,0,.095,border,border,.15)
  mask=cv2.aruco.generateImageMarker(dic,num,6)
  for j in range(6):
   edges=np.flatnonzero(np.diff(np.r_[0,(mask[j]==0)*1,0])).reshape(-1,2)
   for l,h in edges:
    part(0,((l+h)/2-3)*w/6,(j-2.5)*w/6,.01,(h-l)*w/6,w/6,.02)
  pts=np.array([[x,y,0]for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]])*w*.5
  spec['room' if kind==1 else 'cap'][num]=(pts@r.T+c).tolist()
 room=[(-63,-31),(0,-31),(63,-31),(-63,0),(63,0),(-63,31),(0,31),(63,31)]
 for idx,(x,y) in enumerate(room):tag(1,idx,np.array([x,y,0]),np.eye(3),11.)
 # Local printed assembly: three 64 mm tags with returned wings.
 for j,sign in enumerate([-1,0,1]):
  wing=yaw(sign*48.)
  ctr=np.array([sign*4.18,0,0])+wing@[sign*4.18,0,0]
  tag(2,20+j,ctr,wing@yaw(180),6.4)
 # Camera, mounting base, lens barrel and green alignment strip, seen from B only.
 block(4,2,[0,0,-2.1],[6.4,4.8,3.2])
 block(4,2,[0,-3.7,-2.9],[2,5,1.6])
 block(4,2,[0,-1.1,-5.2],[13,3.5,3.3])
 block(4,3,[0,-1.1,-3.45],[12,.42,.18])
 block(4,0,[0,0,-.35],[3.4,3.4,.85],tube=True)
 block(4,4,[0,0,.13],[2.85,2.85,.2],tube=True)
 block(4,3,[2.45,-1.5,-.43],[.56,.32,.18])
 return lines,spec
def movement(k):
 if k=='Setup':
  rng=np.random.default_rng(54219)
  params=rng.uniform(-1,1,(36,6))*[27.,19.,15.,6.,4.,5.]
  params[0]=0
 elif k=='Turn':
  idx=[0,22,52,82,112,144,173,203,227]
  values=[[0,0,0,0,0,0],[-25,-9,-6,-3,-2,1],[22,16,9,3,2,2],[6,-12,5,-2,-2,-3],[-27,9,-8,-5,1,3],[61,12,13,6,3,4],[12,-5,-2,2,0,0],[-26,-13,-9,-4,-3,1],[0,0,0,0,0,0]]
  params=CubicSpline(idx,values,bc_type='clamped')(np.arange(228))
 elif k=='Rifle':
  idx=[0,26,55,83,111,131]
  values=[[0,0,0,0,0,0],[-12,-7,-5,-1,1,1],[-4,4,4,2,-1,3],[15,7,6,3,0,-1],[5,-4,-3,1,1,1],[0,0,0,0,0,0]]
  params=CubicSpline(idx,values,bc_type='clamped')(np.arange(132))
 elif k=='Pistol':
  idx=[0,22,47,67,95,119]
  values=[[0,0,0,0,0,0],[15,-6,5,2,1,0],[-19,-10,-6,-3,1,2],[-10,6,-7,-2,-1,4],[14,-5,6,3,-2,0],[0,0,0,0,0,0]]
  params=CubicSpline(idx,values,bc_type='clamped')(np.arange(120))
 else:raise KeyError(k)
 n=len(params)
 mask=np.full(n,3)
 if k=='Turn':
  # Disabling targets in the UE renderer tests source loss. No decisions in inference use this timing.
  mask[25:48]=1;mask[68:94]=2;mask[106:110]=0;mask[179:197]=0
 rot=Rot.from_euler('YXZ',params[:,:3],degrees=True).as_matrix()
 offset=np.array([0,-7.,13.])
 pos=params[:,3:]+rot@offset-offset
 return pos,rot,mask
def fixture(k):
 lines,layout=make_targets()
 save(I/'geometry.json',layout)
 pos,rot,mask=movement(k)
 n=len(pos)
 for p,r,m in zip(pos,rot,mask):lines.append('pose '+write([m,*rigid(p,r)]))
 scene=I/(k+'.scene');scene.write_text('\n'.join(lines)+'\n')
 base=k if k in M else 'Rifle'
 template=OLD/'Reference'/(base+'.src')
 assert sha(template)==sha(PREV/'Tracks/B1'/(base+'-Source.src'))
 size,names=stream_header(template)
 data=template.read_bytes()
 head=20+32*len(names)
 body=np.frombuffer(data[head:],'<f4').reshape(size,len(names)+1,7)
 if k=='Setup':take=np.repeat(body[:1],n,0)
 elif k=='Turn':take=body[np.minimum(np.arange(n),2*size-1-np.arange(n))].copy()
 else:take=body.copy()
 # Place a neutral Manny head under the moving head mount, blended into the upper spine.
 # Only the fixture controls the neck. Both hand chains and prop stay bit-identical.
 neutral=load(Q/'neutral.json');q=np.array(neutral['transforms']);ref=neutral['bones']
 first=ref.index('head')
 origin=np.array([0.,5.8,-16.0])
 for bone,ratio in [('spine_02',.14),('spine_03',.32),('spine_04',.57),('spine_05',.78),('neck_01',.9),('neck_02',.96),('head',1)]:
  j=names.index(bone)+1;b=ref.index(bone)
  v=np.diag([-1.,-1.,1.])
  rest=origin+G@v@(q[b,:3]-q[first,:3])
  target=G@(pos+rot@rest).T
  take[:,j,:3]=take[:,j,:3]*(1-ratio)+target.T*ratio
  if bone.startswith('neck') or bone=='head':
   take[:,j,3:]=Rot.from_matrix(G@rot@G@v@Rot.from_quat(q[b,3:]).as_matrix()).as_quat()
 if k in M:
  for i,name in enumerate(names):
   if name.startswith(('hand','thumb','index','middle','ring','pinky')):assert np.array_equal(take[:,i+1],body[:,i+1])
  assert np.array_equal(take[:,0],body[:,0])
 track=T/(k+'.src')
 track.write_bytes(data[:4]+struct.pack('<i',n)+data[8:head]+take.astype('<f4').tobytes())
 return scene,track,n
def shoot(k):
 scene,track,n=fixture(k)
 info=dict(frames=n,hfov=HFOV,FPS=60,K=[[kf(),0.,1920],[0.,kf(),1080],[0.,0.,1.]])
 dirs=[]
 for cam,mode in [('A',0),('B',5)]:
  name=k+'-'+cam;folder=capture(name,track,scene,mode,item=(k!='Setup'))
  dirs.append(folder);out=D/'Original'/(name+'.mp4')
  encode(folder,out,n);info[cam]=sha(out)
 assert sha(dirs[0]/'poses.bin')==sha(dirs[1]/'poses.bin')
 save(I/(k+'.json'),info)
 print('SYNC',k,n,utc(),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:] or SCENES:shoot(k)

