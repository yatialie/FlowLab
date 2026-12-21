"""Generate the physical paper maps, typography and inkwork for the in-game props."""
from pathlib import Path
import numpy as np, math
from PIL import Image,ImageDraw,ImageFont
L=Path(__file__).resolve().parents[1];D=L/'Build'
r=np.random.default_rng(1048)
def font(f,z):
 path='C:/Windows/Fonts/'+f+('.ttc' if f.startswith('msy') else '.ttf')
 return ImageFont.truetype(path,z)
def draw(label,color,spec):
 w=2048;h=2048
 x,y=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(0,1,h,dtype='f'))
 tex=np.zeros_like(x)
 for n,a in [(6,.014),(13,.015),(89,.009),(287,.014),(1972,.037)]:
  grain=r.normal(size=(n,n)).astype('f')
  tex+=np.asarray(Image.fromarray(grain).resize((w,h),Image.Resampling.BICUBIC))*a
 def bell(k):return np.exp(-k*k)
 edge=np.minimum.reduce([x,y,1-x,1-y]);tex-=.082*bell(edge/.022)
 if label=='Pocket':
  # The folded corners meet the bottom and the die-cut lip.
  d=np.abs(x-.5);d=.50-d
  crease=y-(1.-d*2.00)
  tex-=.256*bell(crease/.0029)+.067*bell(crease/.012)
  tex+=.073*bell((crease-.006)/.004)
  t=1.-(10.07-3.77*np.minimum(1,d*15.55/4.95))/10.39
  tex-=.089*bell((y-t)/.018)
 elif label=='Liner':
  tex-=.162*bell((y-.343)/.0055)+.043*bell((y-.343)/.02)
  tex+=.061*bell((y-.334)/.004)
  tex+=.018*np.sin(2*math.pi*(x-y)*76)
  damask=bell((np.cos(x*131)+np.cos(y*128))/.11)
  tex-=damask*.051
 else:
  tex-=.053*bell((edge-.036)/.0015)
  tex-=.062*bell((edge-.043)/.001)
  tex+=.032*np.sin(x*296+y*88)*bell((y-.903)/.024)
 base=np.clip(np.array(color,'f')*(1+tex[:,:,None]),0,255).astype('uint8')
 im=Image.fromarray(base);d0=ImageDraw.Draw(im,'RGBA')
 for _ in range(7700):
  a,b=r.integers(0,2048,2)
  d0.line((a,b,a+int(r.normal()*2),b+int(r.normal()*4)),(67,46,22,int(r.integers(10,44))),1)
 def tx(x,y,s,n,sz,ink,loc='mm'):
  d0.text((x,y),s,font=font(n,sz),fill=ink,anchor=loc)
 red=(140,41,24,229);dark=(70,51,29,238);grey=(41,63,69,203);gold=(153,105,52,180)
 def stamp(x,y,rx,ry):
  for i,th in ((1.,7),(.916,3),(.675,2)):
   d0.ellipse((x-rx*i,y-ry*i,x+rx*i,y+ry*i),outline=red,width=th)
  for a in np.arange(48)*math.pi/24:
   p=[(x+rx*s*math.cos(a),y+ry*s*math.sin(a))for s in [.785,.87]];d0.line(p,red,3)
  tx(x,y-15,'07','arialbd',int(rx*.74),red)
  tx(x,y+int(.38*ry),'北 岭','simkai',int(rx*.205),red)
  for _ in range(620):
   a,b=r.integers(-rx,rx),r.integers(-ry,ry)
   if (a/rx)**2+(b/ry)**2<1:d0.ellipse((x+a,y+b,x+a+int(r.integers(1,6)),y+b+3),fill=(*color,int(r.integers(60,220))))
 if label=='Pocket':
  tx(1024,1210,'北 岭 档 案 室','simkai',100,grey)
  for k in [1291,1299]:d0.line((673,k,1375,k),grey,2)
  tx(1024,1406,'N O R T H    R I D G E     /     A R C H I V E','consola',29,grey)
  tx(1024,1675,'值 夜 人   收','simkai',81,dark)
  for i in range(7):d0.line((732+i*92,1801,732+i*92+33,1801),gold,3)
 elif label=='Card':
  for k in range(3):
   d0.rounded_rectangle((94+12*k,115+15*k,1954-12*k,1933-15*k),radius=17,outline=gold,width=(3 if k!=1 else 1))
  for j in range(5):
   y=671+j*220;d0.line((233,y,1820,y),(127,100,54,76),2)
  tx(242,248,'夜 班 交 接 单','simkai',84,dark,'lm')
  tx(1790,260,'Nº  0 7  /  B','consola',57,dark,'rm')
  d0.line((223,374,1828,374),dark,5)
  d0.line((223,388,1828,388),dark,1)
  tx(1024,740,'零点以后','simkai',172,dark)
  tx(1024,1160,'不要开门','simkai',244,red)
  d0.line([(532,1358),(974,1344),(1560,1333)],red,10)
  d0.line([(588,1375),(987,1362),(1482,1354)],(159,69,43,164),4)
  tx(260,1745,'北 岭 档 案 室','simkai',60,grey,'lm')
  stamp(1658,1626,146,214)
 im.save(D/('T_'+label+'.png'))
 print('map',label,flush=True)
for k,c in [('Card',(225,197,144)),('Pocket',(220,225,209)),('Liner',(163,186,176))]:draw(k,c,None)
