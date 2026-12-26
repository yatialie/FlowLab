"""Comparison film assembly only, no pose estimation. Playback frame -> original source ID stored for every frame."""
from dual import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import csv
bg='#071823';navy='#122935';mint='#72e5c9';gold='#ffcc77';blue='#99caff';rose='#ff9a9b';white='#f6faf9'
@lru_cache(None)
def font(n):return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',n)
def strip(name,color,detail='',right='',other=white):
 im=Image.new('RGB',(960,60),navy);g=ImageDraw.Draw(im)
 for x,label,col,align,sz in [(20,name,color,'lm',25),(385,detail,white,'lm',22),(937,right,other,'rm',22)]:
  g.text((x,28),label,font=font(sz),fill=col,anchor=align)
 return cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR)
def sheet():
 return np.full((1560,1920,3),[35,24,7],'u1')
def panel(s,j,head,img):
 y,x=divmod(j,2);y*=780;x*=960
 s[y:y+60,x:x+960]=head
 assert img is not None
 h,w=img.shape[:2];a=min(960/w,720/h);rw,rh=round(w*a),round(h*a)
 i,j=y+60+(720-rh)//2,x+(960-rw)//2
 s[i:i+rh,j:j+rw]=cv2.resize(img,(rw,rh),interpolation=cv2.INTER_AREA if a<1 else cv2.INTER_NEAREST)
def movie(path):
 v=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);assert v.isOpened()
 return v
def small(sh):
 return np.stack([cv2.resize(sh[y+60:y+780,x:x+960],(96,72),interpolation=cv2.INTER_AREA)for x,y in [(0,0),(960,0),(0,780),(960,780)]])
def paint_depth(raw,conf):
 cm=np.clip((1000.-raw.astype(float))/800,0,1)
 img=cv2.applyColorMap((cm*255).astype('uint8'),cv2.COLORMAP_TURBO)
 img[conf==0]=(img[conf==0]*.27).astype('u1');img[raw==0]=0
 return img
def real(k,fps):
 src=L/'Recordings'/k
 f=D/'Cases'/k
 z=np.load(src/'depth.npz');dep=z['z'];conf=z['conf']
 d=dict(np.load(f/'tracked.npz'));meta=load(f/'status.json');t=d['time']
 active='LR'.index(meta['primary']);valid=d['valid'][:,active]
 ids=np.rint(t*fps).astype(int)
 assert np.min(np.diff(ids))>=1
 replay=load(E/(k+'-comparison.json'))['tracks']['Mono']
 video=movie(src/load(src/'source.json')['inputFile']);s=sheet()
 for i in range(len(t)):
  ok,im=video.read();assert ok
  img=paint_depth(dep[i],conf[i])
  status=int(d['depth_state'][i,active])
  color=[blue,gold,mint][status] if valid[i]else rose
  state=['仅 RGB','邻帧深度','当帧深度'][status]if valid[i]else ('主体已切换' if i>=meta['endExclusive']else '证据不足')
  text='无轨迹'
  if valid[i]:
   palm=d['camera_m'][i,active,[0,5,9,13,17]].mean(0)
   text='掌部光轴深度 %.1f cm'%(palm[2]*100)
   px=d['K'][i]@palm;point=tuple(np.rint(px[:2]/px[2]*[256/im.shape[1],192/im.shape[0]]).astype(int))
   cv2.circle(img,point,4,(0,0,0),2,cv2.LINE_AA);cv2.circle(img,point,4,(255,255,255),1,cv2.LINE_AA)
  panel(s,0,strip('A    17 Pro Max 实录',gold,f'F {i:04d} / {len(t)-1:04d}',f'{t[i]:.3f} 秒'),im)
  panel(s,1,strip('LiDAR    场景深度',mint,'近暖远冷   ·   低置信调暗','256 × 192'),img)
  panel(s,2,strip('UE    仅 RGB',blue,'同一主体筛选','左手'if active==0 else '右手'),cv2.imread(str(B/(k+'-Comparison')/('%06d.jpg'%(i+replay['offset'])))))
  panel(s,3,strip('UE    掌部位置修正',mint,text,state,color),cv2.imread(str(B/(k+'-Stable')/('%06d.jpg'%i))))
  repeats=ids[i+1]-ids[i] if i+1<len(ids) else 1
  yield k,i,t[i],s,repeats
 assert not video.read()[0];video.release()
def controlled():
 s=sheet();names={'Rifle':'步枪换弹','Pistol':'手枪换弹','Free':'空手张合'}
 for rate in [1,4]:
  for k in SCENES:
   z=dict(np.load(E/(k+'-score.npz')));v=[movie(D/'Original'/(k+'-'+cam+'.mp4'))for cam in 'AB']
   info=load(E/(k+'-replay-lock.json'))
   segments={x['method']:x['offset']for x in info['segments']}
   for i in range(len(z['status'])):
    ims=[c.read()[1]for c in v]
    panel(s,0,strip('A   模拟头戴主机',gold,names[k],f"F {i:03d}   ·   "+('原速' if rate==1 else '1/4 慢放')),ims[0])
    panel(s,1,strip('B   固定副机',gold,'深度与位姿均为模拟','UE 5.9'),ims[1])
    for j,mode in enumerate(['Wall','Motion']):
     states=[]
     for hand in [0,1]:
      a,b,x=[z[mode+'_'+name][i,hand] for name in ('a','b','valid')]
      states.append('双路'if a and b else '主机'if a else '副机'if b else '推算'if x else '缺失')
     hdr=strip('UE   双机＋墙码'if not j else 'UE   双机＋墙码＋位姿',blue if not j else mint,'左 '+states[0]+'   右 '+states[1],f"指尖达标   {z[mode+'_hit'][i].sum()} / 10")
     panel(s,2+j,hdr,cv2.imread(str(B/(k+'-Replays')/('%06d.jpg'%(i+segments[mode])))))
    yield k,i,i/60,s,rate
   for c in v:assert not c.read()[0];c.release()
def build(label):
 fps=30 if label=='Cup'else 60;tmp=C/(label+'.part.mp4');dest=C/(label+'.mp4')
 source=controlled() if label=='Pose'else real(label,fps)
 args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','1920x1560','-pix_fmt','bgr24','-framerate',str(fps),'-i','pipe:0','-filter_threads','3','-vf','scale=out_color_matrix=bt601:out_range=tv,format=yuv420p','-an','-c:v','libx264','-threads','5','-crf','14','-preset','veryfast','-g','30','-bf','2','-color_primaries','bt709','-color_trc','bt709','-colorspace','smpte170m','-movflags','+faststart',str(tmp)]
 enc=sp.Popen(args,stdin=sp.PIPE,creationflags=FLAGS);rows=[];samples={}
 print('FILM',label,utc(),flush=True)
 try:
  for k,i,t,sheet0,repeat in source:
   samples[k,i]=small(sheet0)
   for j in range(repeat):
    enc.stdin.write(memoryview(sheet0).cast('B'))
    rows.append([len(rows),k,i,round(float(t),7),j])
 finally:enc.stdin.close();rc=enc.wait()
 assert rc==0
 print('AUDIT',label,len(rows),utc(),flush=True)
 cap=movie(tmp);err=[]
 for j,k,i,t,rep in rows:
  ok,img=cap.read();assert ok
  err.append(np.mean(abs(small(img).astype(float)-samples[k,i]),axis=(1,2,3)))
  if rep==0 and ((label=='Pose' and k=='Free'and i==0)or(k=='Phone'and i in [50,195,280])or(k=='Cup'and i in [80,482,550,700,950,1040])):
   cv2.imwrite(str(D/'Proof'/(label+str(i)+'.jpg')),cv2.resize(img,(960,780),interpolation=cv2.INTER_AREA),[1,95])
 assert not cap.read()[0];cap.release()
 peaks=np.max(err,0);print(label,peaks,utc(),flush=True);assert max(peaks)<6
 tmp.replace(dest);mapping=E/(label+'-frames.csv')
 with mapping.open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow('output,clip,source,seconds,repeat,mae1,mae2,mae3,mae4'.split(','))
  for line,delta in zip(rows,err):w.writerow(line+list(np.round(delta,5)))
 save(E/(label+'-verified.json'),dict(file=sha(dest),meta=probe(dest),frames=len(rows),unique=len(samples),map=sha(mapping),maxMAE=peaks.tolist(),script=sha(Path(__file__))))
if __name__=='__main__':
 for k in sys.argv[1:]:build(k)

