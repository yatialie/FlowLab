"""UE scene generation only. Do not import from photogrammetry or synchronization."""
from dual import *
G=np.array([[1.,0,0],[0,0,-1],[0,-1,0]])
def room(empty=False,seed=137):
 rng=np.random.default_rng(seed);rand=rng.uniform;pick=rng.choice
 lines=[]
 def box(x,y,z,w,h,d,col,ry=0,rz=0,tube=0,kind=1):
  r=Rot.from_euler('YZ',[ry,rz],degrees=True).as_matrix()
  p=G@[x,y,z];q=Rot.from_matrix(G@r@G).as_quat()
  # Cylinder axis is vertical unless it is the forward facing lens barrel.
  if tube and kind==1:q=Rot.from_matrix(G@r@G@Rot.from_euler('x',90,degrees=True).as_matrix()).as_quat()
  scale=[w,d,h] if not tube or kind==1 else [w,h,d]
  vals=[kind,int(col,16),*p,*q,*scale,tube]
  lines.append(' '.join('%.11g'%v for v in vals))
 # An ordinary matte, unprinted camera body. The geometry is not exported to the estimator.
 box(0,0,-2.3,6.4,4.7,3.5,'202229',kind=4)
 box(0,0,-5.9,14,3.6,4.4,'292b2e',kind=4)
 box(0,0,-.28,3.4,3.4,.85,'101216',tube=1,kind=4)
 box(0,0,.19,2.83,2.83,.12,'23333d',tube=1,kind=4)
 wall='998e7e' if not empty else 'acaeae'
 for z in [325,-258]:box(0,15,z,620,372,8,wall)
 for x in [-267,269]:box(x,15,25,8,372,612,wall)
 box(0,-142,28,580,6,600,'b8c4be')
 box(0,166,28,580,6,600,'6d5442')
 if empty:return lines
 covers='174452 8f3825 c17e44 26303d 526459 b0a379 355a68 603338 434e51 243537 375856 73412c 393545 54493d e1bd77 9ba49e 464031 735046'.split()
 paper='d9ceae c7bb96 f2e1c8 d1cbac d3b992 e9dec4 bdbca8'.split()
 wooden='613e29 49362d 574239 9b6544 6b4537'.split()
 def shelf(cx,cz,angle,w,rows,spacing,ground):
  col=pick(wooden)
  def part(dx,y,dz,sx,sy,sz,tint,twist=0,tip=0,tube=0):
   x,_,z=Rot.from_euler('y',angle,degrees=True).apply([dx,0,dz])
   box(cx+x,y,cz+z,sx,sy,sz,tint,angle+twist,tip,tube)
  height=spacing*rows+6
  part(0,ground-height/2,14,w,height,3,'302b29')
  for x in [-(w-3)/2,(w-3)/2]:part(x,ground-height/2,0,3,height,34,col)
  for rr in range(rows+1):
   y=ground-rr*spacing
   part(0,y,0,w,3.4,35,col)
   if rr==rows:break
   y-=1.9;x=-w/2+4
   while x<w/2-10:
    what=rand()
    if what<.16 and x<w/2-30:
     width=rand(19,27);h=rand(13,spacing-6)
     part(x+width/2,y-h/2,-4,width,h,22,pick(wooden))
     part(x+width/2,y-h,-4,width+1,2.1,24,pick(covers))
     part(x+width/2,y-h*.56,-15.3,width*.36,1.4,1.1,'221e1e')
     x+=width+rand(.8,3)
    elif what<.34 and x<w/2-30:
     for _ in range(int(rng.integers(2,6))):
      ht=rand(2.7,5.6);width=rand(16,27);z=rand(-9,-3)
      part(x+12,y-ht/2,z,width,ht,19,pick(covers),rand(-8,8))
      part(x+12,y-ht/2,z-7,width-2,ht*.68,5.8,pick(paper))
      y-=ht+.14
     y=ground-rr*spacing-1.9;x+=28
    elif what<.42 and x<w/2-19:
     dia=rand(7,13);hh=rand(10,22);col1=pick(covers)
     part(x+dia/2,y-hh/2,-8,dia,hh,dia,col1,tube=1)
     part(x+dia/2,y-hh,-8,dia+1,1.7,dia+1,pick(wooden),tube=1)
     x+=dia+rand(2,6)
    else:
     width=rand(2.6,6.1);h=rand(spacing*.49,spacing*.9);z=rand(-10,-4)
     tint=pick(covers);u=x+width/2;slant=rand(-1,1)
     part(u,y-h/2,z,width,h,17,tint,0,slant)
     if rand()<.63:
      part(u,y-h*.78,z-8.61,width*.76,rand(.37,1.1),.26,pick(paper))
     if rand()<.32:part(u,y-h*.25,z-8.7,width*.72,rand(2.8,5),.3,pick(paper))
     x+=width+rand(.05,1.15)
 for x,z,w,a in [(-183,252,104,3),(-67,295,110,0),(53,288,119,-3),(178,239,116,-9)]:
  shelf(x,z,a,w,5,39,108)
 shelf(216,72,-76,105,5,36,113)
 shelf(-196,73,69,102,5,38,96)
 shelf(-64,-220,178,125,5,37,110);shelf(102,-224,188,154,5,39,110)
 # Reading desks, paper stacks, small stools, box files at several depths.
 for x,z,w in [(-109,132,104),(111,152,102),(38,213,80),(-110,-146,92)]:
  box(x,61,z,w,5,56,'946241')
  for dx in (-w*.41,w*.41):
   for dz in (-20,20):box(x+dx,111,z+dz,5,100,5,'403830')
  for j in range(3):
   dx=x+(j-1)*w*.30
   for k in range(int(rng.integers(2,6))):
    box(dx+rand(-2,2),57-3.4*k,z+rand(-7,4),rand(17,26),3.4,rand(23,33),pick(covers if k%2==0 else paper),rand(-17,17))
  box(x+11,99,z-46,38,6,33,'5b483d')
  box(x+11,66,z-62,38,32,4,pick(covers))
  for dx in [-6,28]:box(x+dx,90,z-63,3.5,92,4,'5b483d')
 for dx in [-188,-64,52,183]:
  box(dx,-105,205,68,4,12,'e3cdae')
  for x in (dx-23,dx+23):box(x,-122,205,1.3,32,1.3,'3a3835')
 return lines
cases={
 'Room':('Rifle',False,137,110,{'A':(0,110),'B':(8,110),'Front':(5,110),'Side':(9,110)}),
 'Bare':('Rifle',True,137,110,{'A':(0,110),'B':(8,110)}),
 'Other':('Pistol',False,659,96,{'A':(0,96),'B':(8,84)}),
 'Fast':('Turn',False,137,110,{'A':(0,110),'B':(8,110)})}
def shoot(name,cams=None):
 k,plain,seed,_,config=cases[name]
 track=T/(k+'.src')
 if not track.exists():shutil.copy2(PREV/'Tracks'/track.name,track)
 assert sha(track)==sha(PREV/'Tracks'/track.name)
 n,_=stream_header(track)
 poses=[s.split()for s in (PREV/'Inputs'/(k+'.scene')).read_text().splitlines() if s.startswith('pose ')]
 assert len(poses)==n
 scene=I/(name+'.scene')
 lines=room(plain,seed)+['pose 0 '+' '.join(v[2:]) for v in poses]
 txt='\n'.join(lines)+'\n'
 if scene.exists():assert scene.read_text()==txt
 else:scene.write_text(txt)
 print(name,n,len(lines)-n,'objects',utc(),flush=True)
 for cam in cams or config:
  mode,hfov=config[cam]
  label=name+'-'+cam
  folder=capture(label,track,scene,mode,3840,True,hfov)
  out=D/'Original'/(label+'.mp4')
  encode(folder,out,n)
  if cam!='A':assert sha(folder/'poses.bin')==sha(B/(name+'-A')/'poses.bin')
  print('ENCODE',label,utc(),flush=True)
if __name__=='__main__':
 for spec in sys.argv[1:]:
  name,*cams=spec.split(':')
  shoot(name,cams)

