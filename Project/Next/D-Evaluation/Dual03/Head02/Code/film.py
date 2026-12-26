"""Diagnostic visuals drawn only after blind reconstruction. Points are visualization overlays."""
from judge import *
from functools import lru_cache
from PIL import Image,ImageFont,ImageDraw
clips=('Room','Other','Fast')
names={'Room':'步枪换弹','Other':'异焦距换弹','Fast':'快速转头'}
statuses=['停用双机','无标记定位']
dark='#071520';paper='#f1f7f7';muted='#b1c3ce';mint='#65e2c1';gold='#ffbf64';rose='#ff9090';blue='#7fb8ff';navy='#122735'
palette=[rose,mint]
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
 tracks=np.load(J/k/'tracks.npz');d=np.load(J/k/'blind.npz');gt=truth(k);h=d['h']
 stats=load(E/'spatial.json')[k];valid=np.isfinite(h[:,0,0]);n=len(gt)
 diagonal=np.full((n,5),np.nan)
 v=h[valid];g=gt[valid]
 diagonal[valid,0]=angle(v[:,:3,:3],g[:,:3,:3])
 diagonal[valid,1]=metric(v,g,stats['scalePrior'])[1]
 diagonal[valid,2]=metric(v,g,stats['firstLengthScale'])[1]
 diagonal[valid,3]=norm(v[:,:3,3])*stats['scalePrior']
 diagonal[valid,4]=norm(g[:,:3,3])
 obs=tracks['obs'];back=tracks['back'];inlier=d['inlier'];lens=stats['fov']
 def branch(i,images,rate):
  state=int(valid[i]);n=len(gt)
  panel=Image.new('RGB',(1920,1080),dark);dr=ImageDraw.Draw(panel)
  txt(dr,(25,42),'FLOWLAB    /    HEAD 02',29,mint,mono=True)
  txt(dr,(416,40),'无标记双机定位',33)
  txt(dr,(1160,40),names[k],28)
  txt(dr,(1488,42),f'F {i:03} / {n-1:03}',30,paper,mono=True)
  txt(dr,(1890,40),'原速'if rate==1 else '1/4 慢放',26,gold,'rm')
  for j,(label,col) in enumerate([('A   头戴主机',gold),('B   固定副机',mint)]):
   x=24+944*j
   dr.rectangle((x,82,x+927,136),fill=navy)
   txt(dr,(x+16,108),label,24,col)
   txt(dr,(x+905,108),f'自估水平视野   {lens[j]:.2f}°',23,muted,'rm')
  txt(dr,(25,693),'彩点是计算后叠加的背景匹配示例，两个视口的同色点相互对应。',22,muted,bold=False)
  counts=int(inlier[i].sum())
  txt(dr,(1890,692),f'当帧通过几何检查    {counts} 点'if state else '未定位    /    退回 A',24,mint if state else rose,'rm')
  err=diagonal[i]
  for x,label,val,col in [(25,'朝向误差',f'{err[0]:.2f}°',paper),(423,'机间距离  /  视频估计与 UE 真值',f'{err[3]:.1f}  /  {err[4]:.1f} cm',blue),(969,'操作区误差  /  只用两段视频',f'{err[1]:.1f} mm',rose),(1442,'额外给一次机间距离  /  仅对照',f'{err[2]:.1f} mm',mint)]:
   txt(dr,(x+5,748),label,23,muted,bold=False);txt(dr,(x+5,811),val if state else '无输出',40,col)
  # Fixed 0–150 mm range, with explicit missing intervals.
  tx=lambda q:round(92+1793*q/(n-1))
  for j in range(n):
   if not valid[j]:dr.rectangle((tx(max(0,j-.5)),857,tx(min(n-1,j+.5)),995),fill='#344653')
  for z in [0,75,150]:
   y=round(995-z*.92)
   dr.line([92,y,1885,y],fill='#284052',width=2);txt(dr,(73,y),str(z),18,muted,'rm',mono=True)
  for j,col in [(1,rose),(2,mint)]:
   for q in range(n-1):
    if valid[q:q+2].all():
     dr.line([tx(q),995-min(diagonal[q,j],150)*.92,tx(q+1),995-min(diagonal[q+1,j],150)*.92],fill=col,width=3)
  dr.line([tx(i),850,tx(i),1000],fill=paper,width=3)
  txt(dr,(28,1037),'纵轴为镜头前方 50 cm 的五点空间误差（mm）。灰色区间保留定位失败。绿色对照使用首个有效帧的真实机间距离。',21,muted,bold=False)
  sheet=arr(panel)
  pts=np.flatnonzero(inlier[i]);picks=[]
  for q in pts:
   if all(norm(back[q]-back[p])>135 and norm(obs[i,q]-obs[i,p])>100 for p in picks):picks.append(q)
   if len(picks)==8:break
  for j,image in enumerate(images):
   tile=cv2.resize(image,(928,522),interpolation=cv2.INTER_AREA)
   for q,color in zip(picks,[mint,gold,blue,rose,'#dcabff','#c0eb6c','#fcfcfc','#ff8656']):
    loc=tuple(np.rint((obs[i,q]if j==0 else back[q])*928/1920).astype(int))
    cv2.circle(tile,loc,7,(0,0,0),-1,cv2.LINE_AA)
    cv2.circle(tile,loc,5,bgr(color),-1,cv2.LINE_AA)
    cv2.circle(tile,loc,9,bgr(color),1,cv2.LINE_AA)
   sheet[136:658,24+944*j:952+944*j]=tile
  return sheet
 return branch


def four(k):
 d=np.load(E/(k+'-score.npz'))
 offsets={j['method']:j['offset']for j in load(E/(k+'-replay-lock.json'))['segments']if j['clip']==k}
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
    frame=cv2.imread(str(B/(k+'-Replays')/('%06d.jpg'%(i+offsets[mode]))))
    assert frame.shape==(1080,1920,3)
    txt(g,(28,44),'只用 A 手部' if j==2 else ('无标记双机  A+B' if state else '回退单机  A'),39,blue if j==2 else mint if state else rose)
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
  if r==1 and (k,i)in [('Room',12),('Other',20),('Fast',144),('Fast',199),('Fast',205)]:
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

