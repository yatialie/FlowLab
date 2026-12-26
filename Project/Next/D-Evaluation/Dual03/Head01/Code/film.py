"""Synchronized evidence for the spatial experiment and the UE hand playback. Labels use separate readbacks."""
from evaluate import *
from functools import lru_cache
from PIL import Image,ImageFont,ImageDraw
clips=SCENES[1:]
names={'Rifle':'步枪换弹','Pistol':'手枪换弹','Turn':'转头与遮挡'}
statuses=['停用双机','短时插值','仅头戴标记','仅环境标记','两路一致']
dark='#071520';paper='#f1f7f7';muted='#b1c3ce';mint='#65e2c1';gold='#ffbf64';rose='#ff9090';blue='#7fb8ff';navy='#122735'
palette=[rose,'#c0a2ff',mint,gold,blue]
@lru_cache(None)
def font(size,bold=True,mono=False):
 return ImageFont.truetype('C:/Windows/Fonts/'+(('consolab.ttf' if bold else 'consola.ttf') if mono else ('msyhbd.ttc'if bold else 'msyh.ttc')),size)
def txt(g,xy,s,size=24,c=paper,anchor='lm',bold=True,mono=False):
 g.text(xy,s,font=font(size,bold,mono),fill=c,anchor=anchor)
def bgr(color):return tuple(bytes.fromhex(color[1:])[::-1])
def arr(im):return cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR)
def video(f):
 v=cv2.VideoCapture(str(f),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);assert v.isOpened()
 return v
def sample(sheet,spatial):
 if spatial:return np.stack([cv2.resize(sheet[136:658,i:i+928],(96,54),interpolation=cv2.INTER_AREA)for i in (24,968)])
 return np.stack([cv2.resize(sheet[j:j+990,i:i+1760],(96,54),interpolation=cv2.INTER_AREA)for i,j in [(80,90),(2000,90),(80,1170),(2000,1170)]])
def locator(k):
 pix=[load(J/f'{k}-{c}-3840-pixels.json')['pixels']for c in 'AB']
 d=get(k);gt=truth(k);full=err(d['hybrid'],gt);static=err(d['static'],gt)
 def branch(i,images,rate):
  state=int(d['status'][i]);n=len(gt)
  panel=Image.new('RGB',(1920,1080),dark);g=ImageDraw.Draw(panel)
  txt(g,(26,40),'FLOWLAB     /     HEAD 01',28,mint,mono=True)
  txt(g,(440,39),'头戴主机动态标定',33)
  txt(g,(1185,39),names[k],28)
  txt(g,(1480,39),f'F {i:03} / {n-1:03}',30,paper,mono=True)
  txt(g,(1890,39),'原速'if rate==1 else '1/4 慢放',26,gold,'rm')
  for j,(label,col) in enumerate([('A   头戴主机    /    固定环境标记',gold),('B   固定副机    /    头戴标记，局部放大',mint)]):
   x=24+944*j
   g.rectangle((x,82,x+927,136),fill=navy)
   txt(g,(x+16,108),label,23,col)
   txt(g,(x+905,108),f'检出 {len(pix[j][i])} 个',22,muted,'rm')
  txt(g,(26,690),'彩框表示当帧读到的码。下方色带标明定位依据。',22,muted,bold=False)
  for x,s,c in [(984,'沿用开头',rose),(1248,'逐帧更新',mint),(1500,'UE 真值点',paper)]:
   if c==paper:g.ellipse((x,681,x+17,698),outline=c,width=3)
   else:g.line((x,690,x+32,690),fill=c,width=4)
   txt(g,(x+44,690),s,22,c)
  for x,label,val,col in [(24,'本帧定位',statuses[state],palette[state]),(505,'前方 50 cm 处偏差   /   首帧固定','%.1f mm'%static[i,2],rose),(966,'前方 50 cm 处偏差   /   逐帧更新','%.1f mm'%full[i,2] if state else '无输出',mint if state else rose),(1440,'朝向偏差   /   逐帧更新','%.2f°'%full[i,1]if state else '无输出',paper)]:
   txt(g,(x+6,756),label,23,muted,bold=False)
   txt(g,(x+6,822),val,43,col)
  for j,u in enumerate(d['status']):
   left=round(j*1864/n)+28;right=round((j+1)*1864/n)+28
   g.rectangle((left,889,right,918),fill=palette[u])
  pos=round((i+.5)*1864/n)+28
  g.rectangle((pos-2,880,pos+2,929),fill=paper)
  for j,u in enumerate([4,3,2,1,0]):
   x=32+386*j
   g.rectangle((x,961,x+16,977),fill=palette[u]);txt(g,(x+29,968),statuses[u],22,muted)
  txt(g,(30,1035),'线段指向镜头前方 50 cm 的中心点。数值为中心与周围四点的三维均方根误差，未衡量手指精度。',22,muted,bold=False)
  sheet=arr(panel)
  for j,image in enumerate(images):
   left,top,width=(0,0,3840) if j==0 else (1200,490,1856)
   sy=522/(width*9/16);sx=928/width
   tile=cv2.resize(image[top:top+width*9//16,left:left+width],(928,522),interpolation=cv2.INTER_AREA)
   def pt(x):return np.round((np.asarray(x)-[left,top])*[sx,sy]).astype('i')
   for p in pix[j][i].values():
    cv2.polylines(tile,[pt(p)],True,bgr((gold,mint)[j]),2,cv2.LINE_AA)
   if j==1:
    def endpoints(h):
     z=np.stack([h[:3,3],h[:3,3]+50*h[:3,2]])
     return pt(z[:,:2]/z[:,2:]*kf()+[1919.5,1079.5])
    for h,col in [(d['static'][i],rose),(d['hybrid'][i],mint)]:
     if not np.isfinite(h).all():continue
     a,b=endpoints(h)
     cv2.line(tile,a,b,bgr(col),3,cv2.LINE_AA)
     cv2.circle(tile,b,5,bgr(col),-1,cv2.LINE_AA)
    cv2.circle(tile,endpoints(gt[i])[1],10,bgr(paper),2,cv2.LINE_AA)
   sheet[136:658,24+944*j:952+944*j]=tile
  return sheet
 return branch
def four(k):
 d=np.load(E/(k+'-score.npz'))
 offsets={j['method']:j['offset']for j in load(E/'replay-lock.json')['segments']if j['clip']==k}
 def branch(i,images,rate):
  state=int(d['status'][i]);n=len(d['status'])
  sheet=np.full((2160,3840,3),bgr(dark),'u1')
  for j in range(4):
   y=1080*(j//2);x=80+1920*(j%2)
   im=Image.new('RGB',(1760,90),navy);g=ImageDraw.Draw(im)
   if j<2:
    frame=images[j]
    txt(g,(28,44),['A   头戴主机','B   固定副机'][j],39,gold)
    if j==0:
     txt(g,(502,45),names[k],36)
     txt(g,(1033,46),f'F {i:03} / {n-1:03}',38,mono=True)
     txt(g,(1715,45),'原速' if rate==1 else '1/4 慢放',35,mint,'rm')
    else:
     txt(g,(735,44),'空间定位',33,muted)
     txt(g,(948,44),statuses[state],36,palette[state])
     txt(g,(1715,45),'UE 5.9',34,muted,'rm')
   else:
    mode='A' if j==2 else 'Dynamic'
    frame=cv2.imread(str(B/'Replays'/('%06d.jpg'%(i+offsets[mode]))))
    assert frame.shape==(1080,1920,3)
    txt(g,(28,44),'单机还原  A' if j==2 else ('动态双机  A + B' if state else '回退单机  A'),39,blue if j==2 else mint if state else rose)
    for h,side in enumerate('左右'):
     a,b,ok=[d[mode+'_'+name][i,h]for name in ('a','b','valid')]
     source='双路' if a and b else '主机' if a else '副机' if b else '推算' if ok else '缺失'
     txt(g,(600+258*h,44),side+'  '+source,34,paper if a or b else gold if ok else rose)
    txt(g,(1236,44),'指尖达标',32,muted)
    txt(g,(1715,45),'%2d / 10'%int(d[mode+'_hit'][i].sum()),44,paper,'rm',mono=True)
   sheet[y:y+90,x:x+1760]=arr(im)
   sheet[y+90:y+1080,x:x+1760]=cv2.resize(frame,(1760,990),interpolation=cv2.INTER_AREA)
  return sheet
 return branch
def build(spatial):
 dest='Spatial'if spatial else 'Hands'
 w,h=(1920,1080)if spatial else (3840,2160)
 final=C/(dest+'.mp4');tmp=final.with_suffix('.part.mp4')
 args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','bgr24','-framerate','60','-i','pipe:0','-filter_threads','4','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-an','-c:v','libx264' if spatial else 'h264_nvenc']
 args+=(['-threads','5','-crf','14','-preset','veryfast']if spatial else ['-preset','p5','-cq','15','-b:v','0','-maxrate','90M','-bufsize','135M'])
 args+=['-g','30','-bf','2','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',str(tmp)]
 enc=sp.Popen(args,stdin=sp.PIPE,creationflags=FLAGS)
 table=[];reference={}
 try:
  for rate in [1,4]:
   for k in clips:
    print('FILM',dest,k,rate,utc(),flush=True)
    compose=(locator if spatial else four)(k)
    vids=[video(D/'Original'/(k+'-'+c+'.mp4'))for c in 'AB']
    n=load(I/(k+'.json'))['frames']
    for i in range(n):
     images=[]
     for v in vids:
      ok,frame=v.read()
      assert ok and round(v.get(1))==i+1
      images.append(frame)
     sheet=compose(i,images,rate)
     if rate==1:reference[k,i]=sample(sheet,spatial)
     else:assert np.array_equal(reference[k,i],sample(sheet,spatial))
     for j in range(rate):
      enc.stdin.write(memoryview(sheet).cast('B'))
      table.append([len(table),k,i,1/rate,j])
    for v in vids:assert not v.read()[0];v.release()
 finally:
  enc.stdin.close();rc=enc.wait()
 assert rc==0 and len(table)==2400
 print('AUDIT',dest,utc(),flush=True)
 v=video(tmp);diff=[]
 for idx,k,i,r,j in table:
  ok,im=v.read()
  assert ok and im.shape==(h,w,3)
  diff.append(abs(sample(im,spatial).astype(float)-reference[k,i]).mean((1,2,3)))
  if r==1 and (k,i)in [('Pistol',20),('Turn',80),('Turn',185),('Turn',197)]:
   cv2.imwrite(str(D/'Proof'/(dest+'-'+k+str(i)+'.jpg')),cv2.resize(im,(1920,1080),interpolation=cv2.INTER_AREA),[1,97])
 assert not v.read()[0];v.release()
 print(dest,'peak MAE',np.max(diff,axis=0),flush=True)
 assert np.max(diff)<5
 tmp.replace(final)
 f=E/(dest+'-frames.csv')
 with f.open('w',newline='',encoding='utf-8-sig')as file:
  wr=csv.writer(file);wr.writerow(['output','clip','frame','speed','repeat']+['panel'+str(i) for i in range(len(diff[0]))])
  for row,x in zip(table,diff):wr.writerow(row+list(np.round(x,5)))
 save(E/(dest+'-verified.json'),dict(video=sha(final),probe=probe(final),sourceFrames=len(reference),maxMAE=np.max(diff,axis=0).tolist(),csv=sha(f),script=sha(Path(__file__)),result=sha(E/('spatial.json'if spatial else 'hands.json'))))
if __name__=='__main__':build(sys.argv[1]=='Spatial')

