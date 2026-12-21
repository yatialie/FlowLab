from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import numpy as np,math
L=Path(__file__).resolve().parents[1];D=L/'Build'
n=2048
rng=np.random.default_rng(2442)
u,v=np.meshgrid(np.arange(n,dtype='f')/n,1-np.arange(n,dtype='f')/n)
x,y=u-.48,v-.48
pth=np.minimum.reduce((u,v,1.-u,1.-v))
fold=np.abs(u+v-1)*.707
noise=np.zeros_like(v)
for grid,gain in [(7,.037),(25,.038),(86,.026),(245,.016),(1250,.056),(1950,.034)]:
 f=Image.fromarray(rng.standard_normal((grid,grid)).astype('f'))
 noise+=np.asarray(f.resize((n,n),Image.Resampling.BICUBIC))*gain
def bell(a):return np.exp(-a*a)
# An original repeating block print on the outer leaf.
a=(u-v)*9;b=(u+v)*9
ex=np.cos(2*np.pi*a);ey=np.cos(2*np.pi*b)
z=np.sin(2*np.pi*(a+b));w=np.sin(2*np.pi*(a-b))
flower=bell((ex+ey+z*w*.24-.53)*7.0)+.72*bell((ex+ey+z*w*.24+.53)*8.4)
seed=bell((ex*ey-.82)*17)
line=.094*flower+.142*seed+.041*np.cos(2*np.pi*a)*np.cos(2*np.pi*b)
stain=bell((pth-.02)*21)*.088+bell(fold/.014)*.11+bell((u-.212)/.05)*bell((v-.09)/.014)*.093
dye=np.array([194,177,123],'f')+np.dstack([noise*174,noise*178,noise*140])
dye-=line[...,None]*[148.,118.,64.]+stain[...,None]*[124.,158.,132.]
dye+=(.30*bell((fold-.012)/.003))[...,None]*[35,41,45]
for t in [.042,.054]:
 dye-=bell((pth-t)/.0015)[...,None]*[58,68,52]
surf=Image.fromarray(np.clip(dye,0,255).astype('uint8'))
g=ImageDraw.Draw(surf,'RGBA')
for _ in range(7900):
 h,k=rng.integers(0,n,2);sx,sy=rng.normal(0,4,2)
 g.line((h,k,h+sx,k+sy),(64,54,32,int(rng.integers(9,48))),1)
def ty(x,y,t,font,sz,ink):
 ft=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',sz)
 g.text((int(x),int(y)),t,font=ft,fill=ink,anchor='mm')
ink=(120,38,24,210)
center=(467,1383)
for rr,th in ((225,7),(211,3),(155,4),(148,1)):
 x,y=center
 g.ellipse((x-rr,y-rr,x+rr,y+rr),outline=ink,width=th)
for i in range(68):
 a=i*math.pi/34
 xy=[(x+int(r*math.cos(a)),y+int(r*math.sin(a))) for r in (190,202)]
 g.line(xy,ink,3)
ty(x,y-15,'07','arialbd',171,ink)
ty(x,y+83,'北 岭','simkai',45,ink)
ty(1010,1840,'档  案  室     ·     夜  班','simkai',55,(91,50,31,193))
g.line((746,1788,1302,1788),(76,48,27,130),4)
for j in range(2350):
 i,k=rng.integers(-230,231,2)
 if i*i+k*k<228*228:
  g.ellipse((x+i,y+k,x+i+int(rng.integers(1,8)),y+k+3),fill=(202,176,129,int(rng.integers(40,202))))
surf.save(D/'T_Ginkgo.png')
