"""Playback of sightline occlusion, identical 110 degree lens and source hand tracks.
Originals and their reconstructions each remain independent. No per-frame modification to 3D."""
from films import *
def banner(text,sub,color):
 img=Image.new('RGB',(1792,88),'#101b23');g=ImageDraw.Draw(img)
 g.rounded_rectangle([25,21,32,67],radius=4,fill=color)
 g.text((58,43),text,font=font(37),fill='#e9eff5',anchor='lm')
 g.text((1758,43),sub,font=font(32,False),fill=color,anchor='rm')
 return cv2.cvtColor(np.array(img),cv2.COLOR_RGB2BGR)
def build():
 out=C/'ItemTest.mp4';width=1792;height=1008
 h=2*(height+88)+4;w=2*width+4;all0=sum([int(load(A/(k+'-view.json'))['n'])for k in MOVES])
 # 15 frames per second displays the input's 60 samples per second at one quarter rate. Every input frame displayed twice at 30.
 enc=stream(out,w,h,30,all0*2);refs=[]
 for k in MOVES:
  first=B/('Take'+k+'110');bare=B/('Bare'+k+'110');src=[first,B/('Aligned'+k+'110'),bare,B/('AlignedBare'+k+'110')]
  assert sha(first/'poses.bin')==sha(bare/'poses.bin')
  count=load(first/'complete.json')['actual']['samples']
  title='步枪换弹' if k=='Rifle'else '手枪换弹'
  img=np.full((h,w,3),7,'u1')
  for p in range(4):
   x=p%2*(width+4);y=p//2*(height+92)
   img[y:y+88,x:x+width]=banner(('原动作'if p%2==0 else '同骨架反推')+'   /   '+('道具在场' if p<2 else '隐藏道具'),(title+'    110°' if p%2==0 else '单机位     1/4 速'),'#f0bd79'if p%2==0 else'#74e0c9')
  for i in range(count):
   for j,d in enumerate(src):
    xx=j%2*(width+4);yy=j//2*(height+92)+88
    q=cv2.imread(str(d/('%06d.jpg'%i)));assert q is not None
    img[yy:yy+height,xx:xx+width]=cv2.resize(q,(width,height),interpolation=cv2.INTER_AREA)
   thumb=cv2.resize(img,(320,196),interpolation=cv2.INTER_AREA)
   for _ in range(2):
    enc.stdin.write(img.tobytes());refs.append(thumb)
  print('COMPOSED',k,count,flush=True)
 enc.stdin.close();assert not enc.wait()
 cap=cv2.VideoCapture(str(out),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,4]);diff=[]
 for x in refs:
  ok,img=cap.read();assert ok
  diff.append(float(np.abs(cv2.resize(img,(320,196),interpolation=cv2.INTER_AREA).astype('f')-x).mean()))
 assert max(diff)<4 and not cap.read()[0];cap.release()
 store(E/'ItemTest-decode.json',dict(n=len(refs),video=sha(out),metadata=probe(out),maxDelta=max(diff)))
 print('CONTROL verified',len(refs),max(diff),flush=True)
if __name__=='__main__':build()
