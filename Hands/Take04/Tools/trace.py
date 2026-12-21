"""Four synchronized views. Two diagnostic views are independent mesh projections, not additional UE recordings."""
from preview import *
from PIL import Image, ImageDraw, ImageFont
import subprocess as sp
out=Path(sys.argv[1])
direct=dict(np.load(D/'direct.npz'));after=dict(np.load(D/'pass10.npz'))
cam=np.load(D/'cameras.npy')
source=cv2.VideoCapture(str(L/'Source'/'Singh-6364305-720.mp4'))
source.set(1,422)
proof=L/'NightShift/Saved/Proof'
# Add diagnostic sleeves above the cut at the arm.
def cuff():
 pts=[];tri=[];shade=[]
 for j,dy in enumerate([2.7,2.85,3.05,3.28,3.52,3.77,4.01,5.1,5.3,6.6,8.8,12.5,17.8,20.1,25.6,36.]):
  r=2.37+.086*min(dy,18)
  for k in range(64):
   u=k*np.pi/32.
   pts.append([r*np.cos(u),-dy,r*np.sin(u)-.74])
   shade.append([183.,178.,139.] if j in (3,7) else [56.,88.,99.])
   if j:
    p=64*(j-1)+k;q=64*(j-1)+(k+1)%64;tri.extend([[p,q,q+64],[p,q+64,p+64]])
 return np.asarray(pts),np.asarray(tri),np.asarray(shade)
V,T,W=cuff()
# Reuse calibrated folded triangular paper; before and after share the same surface.
base=2*len(v)+len(t)
mesh=np.vstack((allf,T+base,T+base+len(V)))
shade=np.vstack((col,W,W))
def view(dd,i):
 ends=V@dd['Q'][i,:,1].transpose(0,2,1)+dd['P'][i,:,1,None]
 vert=np.vstack((skinned(dd,i,0),skinned(dd,i,1),Rpaper(i,t),*ends))
 p=vert@input0['C'].T
 uv=p[:,:2]*[1.,-1.]*input0['foc']/(input0['dist']-p[:,2:])+input0['princip']
 px=uv@cam[i,:2,:2].T+cam[i,:2,2]
 return render(vert,mesh,shade,1280,720,np.c_[px,p[:,2]])
font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',32)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',25)
fig=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',27)
def strip(i,a,b):
 frame=Image.new('RGB',(2560,78),(16,26,30));q=ImageDraw.Draw(frame)
 for k,(n,lab) in enumerate((a,b)):
  x0=1280*k
  q.text((x0+38,38),n,anchor='lm',font=font,fill=(233,236,227))
  q.text((x0+1240,38),lab,anchor='rm',font=small,fill=(162,205,196))
 return np.asarray(frame)[:,:,::-1]
page=np.empty((1596,2560,3),np.uint8)
p=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-s','2560x1596','-r','60000/1001','-pix_fmt','bgr24','-i','pipe:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','16','-preset','veryfast','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-threads','4','-movflags','+faststart',str(out/'Pickup-Process.mp4')],stdin=sp.PIPE)
for i in range(180):
 ok,orig=source.read();assert ok and int(source.get(1))==423+i
 h=strip(i,('01    真人原片','Yogendra Singh    /    第 %03d 帧'%(422+i)),('02    基础重定向','手部跟踪    /    未做接触修正'))
 m=strip(i,('03    校正后网格','同机位投影    /    指腹与折边'),('04    UE 5.9 第一人称','游戏实录    /    %.3f 秒'%(i*1001/60000)))
 page[:78]=h;page[798:876]=m
 page[78:798,:1280]=orig;page[78:798,1280:]=view(direct,i)
 page[876:,:1280]=view(after,i);a=cv2.imread(str(proof/'Player'/('%05d.jpg'%i)))
 page[876:,1280:]=cv2.resize(a,(1280,720),interpolation=cv2.INTER_AREA)
 page[:,1278:1282]=[30,26,16]
 if i in [0,54,99,125,145,179]:
  cv2.imwrite(str(L/'Review'/('comp'+str(i)+'.jpg')),cv2.resize(page,(1216,758),interpolation=cv2.INTER_AREA),[1,93])
 p.stdin.write(page.tobytes())
 if i%30==0:print('TRACE',i,flush=True)
p.stdin.close();assert p.wait()==0
print('PROCESS VERIFIED',flush=True)