"""Build a source-timed status strip independently of the two pictures."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np,subprocess as sp,os
def states(d):
 observed=d['obs'];valid=d['valid']
 inside=((d['uv'][:,:,0]>=0)&(d['uv'][:,:,0]<d['size'])).all(-1)
 weak=d['weak']|(d['score']<.5)|~inside|(d['risk']>=.65)
 out=np.where(valid,np.where(observed,1,3),0)
 out[weak&observed]=2
 out[d['secondary']&observed]=4
 out[d['optical']&valid]=5
 out[d['withheld']&~valid]=6
 out[d.get('supplemental',np.zeros_like(valid))&observed]=7
 out[d.get('occlusion',np.zeros_like(valid))&valid&~observed]=8
 return out.astype('i')
def status(file,n,fps,target,H):
 seq=states(dict(np.load(file)))
 if len(seq)!=n:raise ValueError('Status timing differs from video')
 h=int(H*.74)//2*2;b=int(H*2.75)//2*2
 fontdir=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
 bold=ImageFont.truetype(str(fontdir/'msyhbd.ttc'),int(H*.261))
 light=ImageFont.truetype(str(fontdir/'msyh.ttc'),int(H*.235))
 def mark(side,k):
  labels=['未跟踪','画面检出','弱证据','时序推算','暗部补检','光流推算','暂不显示','边缘补检','遮挡推算']
  colors=['#a6b7c3','#79e6c9','#ffbb86','#f6d27f','#e0bdff','#96ccff','#f1a9a0','#9acdf6','#ffb184']
  m=Image.new('RGB',(b,h),'#111a21');d=ImageDraw.Draw(m);left=int(H*.09)
  d.rounded_rectangle((left,4,b-left,h-4),radius=int(.09*H),fill='#1b2932')
  d.text((left+H*.17,h*.48),side,fill='#e8eef1',font=light,anchor='lm')
  x=H*.95;r=int(H*.036)
  d.ellipse((x-r,h/2-r,x+r,h/2+r),fill=colors[k])
  d.text((H*1.12,h*.485),labels[k],font=bold,fill=colors[k],anchor='lm')
  return np.array(m)
 cache=[[mark(s,i)for i in range(9)] for s in ('左手','右手')]
 images={}
 cmd=['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{2*b}x{h}','-r',str(fps),'-i','-','-threads','2','-pix_fmt','yuv420p','-c:v','libx264','-preset','ultrafast','-crf','11','-g','120',str(target)]
 process=sp.Popen(cmd,stdin=sp.PIPE,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 try:
  for a,z in seq:
   k=int(a)*16+int(z)
   if k not in images:images[k]=np.ascontiguousarray(np.hstack([cache[0][a],cache[1][z]])).tobytes()
   process.stdin.write(images[k])
 finally:process.stdin.close()
 if process.wait():raise RuntimeError('Status strip failed')
 return b*2,h