"""A separate, procedurally posed opening/curling test, never used by the tracker."""
from dual import *
from scipy.interpolate import CubicSpline
def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True).clip(1e-9)
def basis(x,y):
 y=unit(y);z=unit(np.cross(x,y));return np.stack([np.cross(y,z),y,z],axis=-1)
def align(x,y):
 x=unit(x);y=unit(y);a=np.cross(x,y)
 return Rot.from_rotvec(unit(a)*np.arctan2(np.linalg.norm(a),x@y)).as_matrix()
def head(n):
 q=np.linspace(0,1,n)
 angles=CubicSpline([0,.16,.45,.66,.82,1],[[0,0,0],[3,-2,1],[-17,2,-4],[22,-4,5],[7,2,3],[0,0,0]],bc_type='clamped')(q)
 return ['pose 0 '+' '.join('%.9g'%a for a in [4*np.sin(2*np.pi*x),0,0,*r])for x,r in zip(q,Rot.from_euler('ZXY',angles,degrees=True).as_quat())]
def make(track):
 n=108
 f=PREV/'Tracks/Rifle.src';size,names=stream_header(f);raw=f.read_bytes();start=20+32*len(names)
 body=np.repeat(np.frombuffer(raw[start:],'<f4').reshape(size,len(names)+1,7)[:1],n,0).copy()
 neutral=load(Q/'neutral.json');m=np.array(neutral['transforms']);idx=neutral['bones'].index
 p=m[:,:3];r=Rot.from_quat(m[:,3:]).as_matrix()
 for h,side in enumerate(['l','r']):
  sign=1-2*h
  def id(j):return idx(j+'_'+side)
  palm=basis(p[id('index_01')]-p[id('pinky_01')],p[id('middle_01')]-p[id('hand')])
  for i,t in enumerate(np.linspace(0,1,n)):
   def setb(s,loc,delta):
    b=names.index(s+'_'+side)+1;body[i,b,:3]=loc;body[i,b,3:]=Rot.from_matrix(delta@r[id(s)]).as_quat()
   q=t*2*np.pi;z=np.sin(q+1.4*h)
   w=np.array([-sign*(13+1.5*z),-43-6*np.sin(q+2.1*h),-11+3*np.cos(q+.5*h)])
   elev=.48+.12*z
   forward=unit(np.array([sign*.09,-np.cos(elev),np.sin(elev)]))
   thumb=Rot.from_rotvec(forward*(.65*np.sin(q+h)) ).apply([sign,0,0])
   sideaxis,forward,no=basis(thumb,forward).T
   down=sign*no
   twist=basis(thumb,forward)@palm.T
   setb('hand',w,twist)
   curl=.5-.5*np.cos(q+.72*h)
   for d,s in enumerate(['thumb','index','middle','ring','pinky']):
    if d:setb(s+'_metacarpal',w+twist@(p[id(s+'_metacarpal')]-p[id('hand')]),twist)
    loc=w+twist@(p[id(s+'_01')]-p[id('hand')])
    for j in range(3):
     tag=s+'_0'+str(j+1)
     v=p[id(s+'_0'+str(j+2))]-p[id(tag)] if j<2 else sign*r[id(tag),:,0]
     ang=[.05,.10,.13][j]+curl*[1.,2.22,2.95][j]
     ray=unit(forward*np.cos(ang)+down*np.sin(ang)+sideaxis*(2.5-d)*.12*(1-curl))
     if d==0:ray=unit(forward*.8+sideaxis*([.86,.56,.38][j]-curl*[.35,.8,1.22][j])+down*(.3+curl*.75))
     setb(tag,loc,align(twist@v,ray)@twist);loc=loc+ray*np.linalg.norm(v)
   sh=body[i,names.index('upperarm_'+side)+1,:3].astype(float)
   a=np.linalg.norm(p[id('lowerarm')]-p[id('upperarm')]);b=np.linalg.norm(p[id('hand')]-p[id('lowerarm')])
   ax=unit(w-sh);dist=np.linalg.norm(w-sh);l=(dist*dist+a*a-b*b)/(2*dist)
   hint=np.array([-sign*.7,0,-1.]);el=sh+ax*l+unit(hint-ax*(ax@hint))*np.sqrt(max(0,a*a-l*l))
   for tag,last,origin,end in [('upperarm','lowerarm',sh,el),('lowerarm','hand',el,w)]:
    v=p[id(last)]-p[id(tag)]
    base=twist if tag=='lowerarm' else np.diag([-1.,-1.,1.])
    delta=align(base@v,end-origin)@base
    setb(tag,origin,delta)
    for j in (1,2):
     sub=tag+'_twist_0'+str(j)
     setb(sub,origin+delta@(p[id(sub)]-p[id(tag)]),delta)
 track.write_bytes(raw[:4]+struct.pack('<i',n)+raw[8:start]+body.astype('<f4').tobytes())

