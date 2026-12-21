from grids import *
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as filt
cv2.setNumThreads(3)
N=181
def curve(rows):
 r=np.asarray(rows,float)
 return PchipInterpolator(r[:,0],r[:,1:])(np.arange(N))
# Approximate landmarks in the independent overhead take. Refine the lower edge and side lines
# on white-paper silhouette; the inner card is segmented separately.
hint=curve([
[0,661,834,1070,673,562,555],[37,659,832,1070,673,562,555],[52,660,833,1069,677,559,554],[60,638,818,1058,684,555,541],
[70,618,808,1051,721,563,527],[78,596,778,1036,718,554,495],[82,574,719,1017,713,555,447],
[85,552,672,987,722,564,398],[90,514,647,959,716,558,378],[94,500,667,939,744,542,397],
[100,485,696,929,765,518,436],[110,463,727,902,780,483,469],[119,476,732,908,794,501,486],
[128,475,732,906,805,507,486],[134,473,733,903,820,513,498],[140,474,733,900,836,517,502],[151,474,738,896,842,518,508],[158,469,735,889,869,529,512],
[166,459,736,869,886,531,520],[175,438,734,837,910,504,521],[180,422,728,806,920,497,527]
]).reshape(N,3,2)
card_hint=curve([
[0,566,551,944,385],[40,565,556,943,385],[55,562,552,946,398],[60,557,537,951,397],
[70,567,524,977,456],[78,559,486,989,443],[82,557,444,986,437],[85,567,400,991,445],
[90,566,379,1001,458],[94,548,397,977,474],[99,536,424,964,489],
[110,493,465,928,524],[119,504,481,931,539],[125,511,461,940,534],
[130,527,447,950,523],[134,538,429,978,508],[140,562,383,1006,495],
[146,604,321,1041,472],[151,644,279,1050,462],[155,676,242,1077,440],[160,717,210,1108,431],
[166,792,165,1140,426],[173,880,118,1175,427],[180,962,67,1228,428]
]).reshape(N,2,2)
def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True)
def quarter(x):return np.stack([x[...,1],-x[...,0]],-1)
def get_uv(p,a,b):
 u=unit(b-a);v=quarter(u)
 return (p-a)@np.column_stack((u,v))
def xy_seg(bgr):
 b,g,r=cv2.split(cv2.GaussianBlur(bgr,(5,5),1.).astype('f'))
 # brightness and chroma, with the low-saturation insert and white envelope separated
 white=(b>191)&(r>202)&((r-b)<15.)&((g-b)<11)
 card=((r-b)>10.8)&((r-b)<26.2)&(b>145)&(b<223)&(r-g<12.7)&(g-b>=4.)
 return white.astype('uint8')*255,card.astype('uint8')*255
def fitline(a,b,pts,width=40,side=1,start=.02,end=.98,err=None):
 n=len(pts);l=np.linalg.norm(b-a);ua=unit(b-a);ub=quarter(ua);p=pts-a
 y=p@ub;x=p@ua
 sel=(x>=start*l)&(x<=l*end)&(abs(y)<width)
 if err is not None:sel&=(err@ub*side)>.63
 if sel.sum()<34:return a,b,0
 p=pts[sel];x=x[sel];y=y[sel]
 best=0;var=np.zeros(len(p))
 for slope in np.linspace(-.29,.29,39):
  r=y-(x-l*.5)*slope
  val=np.histogram(r,np.arange(-100,101,2))[0]
  win=np.convolve(val,[.7,1,.7],mode='same')
  j=np.argmax(win);k=j*2-99
  ok=abs(r-k)<5
  score=win[j]*np.exp(-.25*(k/width)**2)
  if score>best:best=score;var=ok
 if best<20 or np.ptp(x[var])<l*.22:return a,b,0
 for tol in (5.,3.4,2.8):
  slope,t=np.polyfit(x[var],y[var],1)
  if abs(slope)>.4: return a,b,0
  var=abs(y-x*slope-t)<tol
 return a+ub*t,b+ub*(t+l*slope),var.sum()
def getedges(mask):
 v=cv2.Canny(mask,48,98)
 pts=np.stack(np.where(v>0),axis=1)
 k=cv2.GaussianBlur(mask,(7,7),1.3)
 a=cv2.Sobel(k,cv2.CV_32F,1,0)[pts[:,0],pts[:,1]];b=cv2.Sobel(k,cv2.CV_32F,0,1)[pts[:,0],pts[:,1]]
 normal=np.stack([a,b],1)
 return pts[:,::-1],normal/np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),.001)
def intersect(a,b,c,d):
 m=np.column_stack([b-a,c-d]);z=np.linalg.solve(m,c-a)
 return a+z[0]*(b-a)
def extract():
 shell=[];card=[];cred=[]
 for i in range(N):
  w,m=xy_seg(src[i]);a,b,c=hint[i];p,q=card_hint[i]
  pts,n=getedges(w)
  a0,b0,n0=fitline(a,b,pts,62,1,.01,.99,n)
  a1,c1,n1=fitline(a,c,pts,36,-1,.0,.99,n)
  b2,d2,n2=fitline(b,b+c-a,pts,44,1,.0,.97,n)
  A=intersect(a0,b0,a1,c1);B=intersect(a0,b0,b2,d2)
  u=unit(b0-a0)
  if n2<45 or not 405<np.linalg.norm(A-B)<462:B=A+u*np.clip(np.linalg.norm(b-a),431,446)
  C=A+unit(c1-a1)*np.linalg.norm(c-a)
  pts,n=getedges(m)
  pp,qq,n3=fitline(p,q,pts,44,-1,.03,.93,n)
  # Intersect left side of card with the exposed upper edge where accessible.
  target=p+unit(c-a)*(-285)
  if i>=125:
   target=p-quarter(unit(q-p))*281
  p1,t1,n4=fitline(p,target,pts,43,1,.02,.97,n)
  if n4>45 and i>=128:
   pt=intersect(pp,qq,p1,t1)
   if np.linalg.norm(pt-pp)<44:pp=pt
  shell.append([A,B,C]);card.append([pp,qq]);cred.append([n0,n1,n2,n3,n4])
  if i%30==0:print(i,cred[-1],flush=True)
 shell=np.array(shell);card=np.array(card);cred=np.array(cred)
 np.savez(D/'track.npz',shell=shell,card=card,cred=cred,hint=hint,ch=card_hint)
 return shell,card,cred
def picture(shell,card,numbers=[0,46,64,73,77,81,85,93,100,110,119,125,131,137,142,147,152,158,163,171]):
 arr=[]
 for i in numbers:
  top=src[i].copy()
  A,B,C=shell[i]
  for pts,col in (([C,A,B],(0,52,250)),(card[i],(245,104,23))):
   cv2.polylines(top,[np.asarray(pts).astype('i')],False,col,3,cv2.LINE_AA)
  cv2.putText(top,str(i),(366,275),0,1.2,(60,100,250),3)
  arr.append(cv2.resize(top[50:978,325:1265],(332,328),interpolation=cv2.INTER_AREA))
 cv2.imwrite(str(L/'Review'/'lines.jpg'),np.vstack([np.hstack(arr[j:j+5]) for j in range(0,len(arr),5)]),[1,96])
if __name__=='__main__':
 s,c,o=extract();picture(s,c)
