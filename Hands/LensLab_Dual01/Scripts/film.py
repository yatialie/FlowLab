"""Only after the benchmark is locked: synchronize UE game images, draw header strips, and audit output frames."""
from dual import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from scipy.ndimage import gaussian_filter1d
import csv
cv2.setNumThreads(3)
DARK='#08121C';SLATE='#101F2C';INK='#F1F6F8';SOFT='#AEBFCE';MINT='#70E5CB';GOLD='#F7C47B';BLUE='#8DC2FD';ROSE='#FF9090'
W=1760;H=990
@lru_cache(None)
def font(n,bold=True,mono=False):
 return ImageFont.truetype('C:/Windows/Fonts/'+(('consolab.ttf' if bold else 'consola.ttf') if mono else ('msyhbd.ttc' if bold else 'msyh.ttc')),n)
def video(p):
 v=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);assert v.isOpened()and v.get(5)==60
 return v
def state(x,i,h):
 if not x['valid'][i,h]:return '缺失',ROSE
 a,b=x['A'][i,h],x['B'][i,h]
 return ('双路',MINT) if a and b else ('主机',BLUE) if a else ('副机',GOLD) if b else ('推算',GOLD)
def header(k,kind,i,n,speed,detail,data):
 pic=Image.new('RGB',(W,90),SLATE);g=ImageDraw.Draw(pic)
 def txt(x,y,s,f,c=INK,anchor='lm'):
  g.text((x,y),s,font=f,fill=c,anchor=anchor)
 def bar(c):g.rounded_rectangle((26,21,34,68),3,fill=c)
 def sep(x):g.line((x,23,x,67),fill='#3B5366',width=2)
 motion='步枪换弹' if k=='Rifle' else '手枪换弹'
 if kind in ('A','Bare'):
  bar(GOLD)
  txt(60,43,motion,font(41))
  sep(265)
  txt(295,44,'A    第一人称' if kind=='A' else '原动作    隐藏道具',font(40),GOLD)
  txt(1070,44,'110°   /   UE 5.9' if kind=='A' else '右手近景    ×2',font(33,False),SOFT,'rm')
  txt(1150,45,'F %03d / %03d'%(i,n-1),font(38,True,True))
  txt(W-30,45,'原速' if speed==1 else '1/4  慢放',font(36),MINT,'rm')
 elif kind=='B':
  bar(GOLD);txt(60,43,'B    右前方回拍',font(41),GOLD)
  txt(850,44,'画面放大 1.43 倍',font(32,False),SOFT,'rm')
  txt(W-30,44,'指尖达标    腕相对误差 < 20 mm',font(33,False),INK,'rm')
 else:
  g1=data[kind]
  c={'Mono':GOLD,'Single':BLUE,'Dual':MINT}[kind]
  bar(c)
  txt(60,43,{'Mono':'8.2 单机还原','Single':'单机还原    A','Dual':'双机还原    A + B'}[kind],font(41),c)
  j=1 if detail else slice(None)
  hits=int(g1['hit'][i,j].sum())
  if detail:
   val,col=state(g1,i,1)
   txt(730,44,'右手',font(33,False),SOFT);txt(825,44,val,font(35),col)
   txt(1478,44,'右手指尖达标',font(33,False),SOFT,'rm')
  else:
   for h,side in enumerate('左右'):
    val,col=state(g1,i,h);x=656+252*h
    txt(x,44,side,font(34,False),SOFT);txt(x+66,44,val,font(36),col)
   txt(1470,44,'指尖达标',font(33,False),SOFT,'rm')
  sep(1520)
  txt(W-32,46,('%d / 5'%hits if detail else '%2d / 10'%hits),font(43,True,True),INK,'rm')
 return cv2.cvtColor(np.asarray(pic),cv2.COLOR_RGB2BGR)
def centers(g):
 # All close-up panels use exactly one common window per source frame,
 # computed from the original only in this display-only step.
 r=g['ref'][:,1];p=r[...,:2]/r[...,2:]*kf()/[3840.,2160.]+.5
 m=(p.min(1)+p.max(1))*.5
 return np.clip(gaussian_filter1d(m,2,axis=0),.25,.75)
def crop(im,ctr,portion):
 h,w=im.shape[:2];hh,ww=round(h*portion),round(w*portion)
 x=min(w-ww,max(0,round(w*ctr[0]-ww*.5)));y=min(h-hh,max(0,round(h*ctr[1]-hh*.5)))
 sub=im[y:y+hh,x:x+ww]
 assert sub.shape[0]==hh and sub.shape[1]==ww
 return cv2.resize(sub,(W,H),interpolation=cv2.INTER_AREA if ww>=W else cv2.INTER_CUBIC)
def subframe(i,j):
 y=i*1080;x=80+j*1920
 return np.s_[y+90:y+1080,x:x+W]
def tiny(p):
 return cv2.resize(p,(128,72),interpolation=cv2.INTER_AREA)
def board_frames(k,detail,speed,sample=None):
 modes=['Bare','Mono','Single','Dual']if detail else ['A','B','Single','Dual']
 data={name:dict(np.load(E/(k+'-'+name+'.npz')))for name in ('Mono','Single','Dual')}
 count=len(data['Dual']['hit']);at=centers(data['Dual'])
 inputs={}
 for tag in modes:
  if tag in ('A','B','Bare'):
   if tag=='Bare':
    bare='Bare'+k+'110'
    assert sha(BASE/'Cases'/bare/'template.bin')==sha(B/('Side'+k)/'poses.bin')
    path=BASE/'Original'/(bare+'.mp4')
    assert sha(path)==load(BASE/'Cases'/bare/'receipt.json')['input']
   else:
    path=D/'Original'/(k+'-'+tag+'.mp4')
    assert sha(path)==load(I/(k+'.json'))[tag]
   inputs[tag]=video(path)
   if sample is not None:inputs[tag].set(1,sample)
  else:
   check=load(E/(k+'-'+tag+'-ue.json'))['ue']
   assert check['readback']==sha(B/(tag+k)/'poses.bin') and check['cfg']['frames']==count
 sheet=np.empty((2160,3840,3),'u1');sheet[:]=[28,18,8]
 for idx in (range(count) if sample is None else [sample]):
  for slot,mode in enumerate(modes):
   row,col=divmod(slot,2);x=80+col*1920;y=1080*row
   if mode in inputs:
    ok,im=inputs[mode].read()
    assert ok and im.shape[:2]==(2160,3840)and round(inputs[mode].get(1))==idx+1
   else:
    im=cv2.imread(str(B/(mode+k)/('%06d.jpg'%idx)))
    assert im is not None and im.shape[:2]==(1440,2560)
   if detail:tile=crop(im,at[idx],.5)
   elif mode=='B':tile=crop(im,(.5,.585),.7)
   else:tile=crop(im,(.5,.5),1.)
   sheet[subframe(row,col)]=tile
   sheet[y:y+90,x:x+W]=header(k,mode,idx,count,speed,detail,data)
  sheet[0:5,80:1840]=[60,45,28]
  sheet[0:5,80:80+round(W*(idx+1)/count)]=[203,229,112]
  yield idx,sheet
 for v in inputs.values():
  if sample is None:assert not v.read()[0]
  v.release()
def panels(sheet):
 return np.stack([tiny(sheet[subframe(*divmod(s,2))])for s in range(4)])
def build(label):
 detail=label=='Grip'
 total=sum(load(I/(k+'.json'))['frames']for k in M)*5
 tmp=C/(label+'.part.mp4');dest=C/(label+'.mp4')
 args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','3840x2160','-pix_fmt','bgr24','-framerate','60','-i','pipe:0','-filter_threads','4','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-an','-frames:v',str(total),'-c:v','h264_nvenc','-preset','p5','-cq','15','-b:v','0','-maxrate','90M','-bufsize','135M','-g','30','-bf','2','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',str(tmp)]
 enc=sp.Popen(args,stdin=sp.PIPE,creationflags=FLAGS)
 truth={};table=[];fnum=0
 try:
  for speed in [1,4]:
   for k in M:
    print('COMPOSE',label,speed,k,utc(),flush=True)
    for i,sheet in board_frames(k,detail,speed):
     if speed==1:truth[(k,i)]=panels(sheet)
     else:assert np.max(np.abs(truth[(k,i)].astype(float)-panels(sheet)))<1
     buf=memoryview(sheet).cast('B')
     for j in range(speed):
      enc.stdin.write(buf)
      table.append([fnum,round(fnum/60,7),k,i,round(i/60,7),1/speed,j]);fnum+=1
 finally:
  enc.stdin.close();rc=enc.wait()
 assert rc==0 and fnum==total
 print('DECODE CHECK',label,utc(),flush=True)
 meta=probe(tmp);assert int(meta['nb_frames'])==total and meta['avg_frame_rate']=='60/1'
 v=video(tmp);diff=[]
 for idx,t,k,i,src,rate,sub in table:
  ok,frame=v.read();assert ok and frame.shape==(2160,3840,3)
  diff.append(np.mean(abs(panels(frame).astype(float)-truth[(k,i)]),axis=(1,2,3)))
  if k=='Rifle' and i==12 and rate==1:
   full=cv2.resize(frame,(1920,1080),interpolation=cv2.INTER_AREA)
   cv2.imwrite(str(D/(label+'.jpg')),full,[1,97])
 assert not v.read()[0];v.release()
 metrics=np.max(diff,axis=0)
 print(label,meta,'maximum panel MAE',metrics,flush=True)
 assert max(metrics)<3.5
 with (E/(label+'-frames.csv')).open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f);wr.writerow('frame,seconds,source,original,source_time,speed,repeat,mae_tl,mae_tr,mae_bl,mae_br'.split(','))
  for row,deltas in zip(table,diff):wr.writerow(row+list(np.round(deltas,4)))
 tmp.replace(dest)
 save(E/(label+'-verified.json'),dict(date=utc(),meta=meta,sha=sha(dest),frames=total,panels=total*4,uniqueFrames=len(truth),maxThumbMAE=metrics.tolist(),meanThumbMAE=np.mean(diff,axis=0).tolist(),map=sha(E/(label+'-frames.csv')),layout='Bare, Mono, Single, Dual; 2x common right-hand crop' if detail else 'A, B (central 70% in both dimensions, Y centre 58.5%), Single, Dual',scores=sha(E/'scores.json'),lock=sha(E/'lock.json')))
if __name__=='__main__':
 for op in sys.argv[1:]:
  if op=='test':
   for detail in (False,True):
    for k,i in zip(M,(12,68)):
     _,im=next(board_frames(k,detail,4,sample=i))
     cv2.imwrite(str(Q/(k+str(int(detail))+'.jpg')),cv2.resize(im,(1600,900),interpolation=cv2.INTER_AREA),[1,96])
  else:build(op)
