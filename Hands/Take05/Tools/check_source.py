from letter import *
from grids import src,cv2
data=dict(np.load(D/'cal.npz'))
p,q=data['objects'],data['framesQ']; uv=data['uv']
def xy(p):return p[...,:2]*[1,-1]*data['foc']/(data['dist']-p[...,2:])+data['princip']
def intersect(uv,p,q):
 d=np.c_[(uv-data['princip'])*[1,-1]/data['foc'],-np.ones(len(uv))]
 org=np.array([0.,0.,data['dist']])
 t=((p-org)@q[:,2])/(d@q[:,2])
 return ((org-p)+t[:,None]*d)@q
def check(i):
 thumb=intersect(uv[i,0,[4,8,12,16]],p[i,2],q[i,2])
 left=intersect(uv[i,1,[4,8,12,16]],p[i,1],q[i,1])
 if i in [0,15,24,36,52,59,66,74,84,90,103,113,123,128,135,142,149,154,161,170,179]:
  print(i,'R insert',np.round(thumb[:,:2],1).tolist(),'L shell',np.round(left[:,:2],1).tolist())
def frames(ids):
 imgs=[]
 for i in ids:
  im=src[i].copy();pieces=models(data,i)
  for k in (0,2,1):
   pts=pieces[k];cut=4 if k<2 else 7
   lo=pts[:len(pts)//2:cut];hi=pts[cut-1:len(pts)//2:cut]
   cv2.polylines(im,[xy(np.vstack((lo,hi[::-1]))).round().astype('i')],True,[(202,142,0),(22,203,115),(43,32,219)][k],3,cv2.LINE_AA)
  cv2.putText(im,str(i),(320,270),0,1.16,(30,65,216),2,cv2.LINE_AA)
  imgs.append(cv2.resize(im[35:1030,265:1308],(383,364),interpolation=cv2.INTER_AREA))
 cv2.imwrite(str(L/'Review'/'project.jpg'),np.vstack([np.hstack(imgs[k:k+4]) for k in range(0,len(ids),4)]),[1,95])
for i in range(len(p)):check(i)
frames([0,51,64,74,81,88,102,119,127,134,140,148,152,157,163,178])