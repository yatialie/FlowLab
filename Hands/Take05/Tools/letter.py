"""Reconstruct a white open sleeve and a separate card from the second take. Units cm."""
from pathlib import Path
import numpy as np
L=Path(__file__).resolve().parents[1];D=L/'Build'
W=15.55;H=10.39;CW=14.55;CH=9.38
BACK=.023;FRONT=.022;TH=.026;BASE=.143;TOP=.256
GAP=.33
TAIL=.84  # additional lower stock inferred at the pocket crossing
def lip(x):return H-.32-3.77*np.minimum(1.,np.minimum(x,W-x)/4.95)
def lid(x):
 return H+np.interp(np.minimum(x,W-x),[0,.46,1.59,3.6,5.25,6.14,7.0,W/2],[0,.78,1.96,3.84,4.93,5.28,5.41,5.45])
def rotations(rx,ry,rz):
 cx,sx=np.cos(rx),np.sin(rx);cy,sy=np.cos(ry),np.sin(ry);cz,sz=np.cos(rz),np.sin(rz)
 return np.array([[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]])
def frame_pts(xy,p,q):
 return np.array(xy)@q.T+p
def grid(xaxis,low,high,ny):
 vs=[]
 for x in xaxis:
  for y in np.linspace(low(x),high(x),ny+1):
   vs.append([x,y,0])
 nx=len(xaxis)-1
 idx=lambda x,y:x*(ny+1)+y
 f=[]
 for i in range(nx):
  for j in range(ny):
   a=idx(i,j);b=idx(i+1,j)
   f.extend([[a,b,b+1],[a,b+1,a+1]])
 ring=[idx(j,0) for j in range(nx)]+[idx(nx,j) for j in range(ny)]+[idx(nx-j,ny) for j in range(nx)]+[idx(0,ny-j) for j in range(ny)]
 return np.array(vs),np.array(f,'i'),ring
def plate(g,h):
 v,f,r=g;n=len(v);sf=[]
 for j,b in enumerate(r):
  a=r[j-1];sf.extend([[a,a+n,b],[b,a+n,b+n]])
 return np.vstack([v+[0,0,h],v-[0,0,h]]),np.vstack([f,f[:,::-1]+n,sf]).astype('i')
def geom():
 xs=[0.,.55,1.78,3.56,4.95,6.4,W/2]
 xx=xs+[W-v for v in xs[-2::-1]]
 # Back sheet extends through the open rounded flap, independent front pocket.
 back=plate(grid(xx,lambda x:0,lid,3),BACK)
 pp=plate(grid(xx,lambda x:0,lip,3),FRONT)
 card=plate(grid(np.linspace(0,CW,9),lambda x:-TAIL,lambda x:CH,6),TH)
 return back,pp,card
parts=geom();ns=[len(v)//2 for v,f in parts]
def models(cal,i):
 # Back, front, insert, respectively. The front panel and insert lift around
 # the closed edge. The envelope side seams connect the quantized edges.
 if 'bodyP' in cal:
  key=cal['bodyP'][i];ori=cal['bodyQ'][i]
 else:key=cal['objects'][i];ori=cal['framesQ'][i]
 if len(key)==3:return [v@ori[j].T+key[j] for j,(v,f) in enumerate(parts)]
 rear,pocket=[v@ori[j].T+key[j] for j,(v,f) in enumerate(parts[:2])]
 card=parts[2][0];k=np.rint(card[:,0]*8/CW).astype(int)+2
 out=key[k]+ori[k,:,1]*card[:,1:2]+ori[k,:,2]*card[:,2:3]
 return [rear,pocket,out]
def seams(m):
 b,f=m[:2];n=4;xb=len(b)//2
 # two side folds and bottom seal. The interior, facing surfaces meet at a thin seam.
 outer=[3,2,1,0]+[k*n for k in range(1,13)]+[49,50,51]
 # End the left and right seals just below the edge of the lip.
 P=f[outer]
 l0=b[0];l1=b[48];l2=b[3]
 v=(l2-l0)/H
 floor=np.vstack([l0+v*min(H-.32,H*t/3) for t in (3,2,1)]+[b[k*n] for k in range(13)]+[l1+v*min(H-.32,H*t/3) for t in (1,2,3)])
 # Keep a crease line on both outer edges.
 p=np.vstack([floor,P])
 faces=[];n0=len(P)
 for i in range(n0-1):faces.extend([[i,i+1,i+n0],[i+1,i+n0+1,i+n0]])
 return p,np.asarray(faces,'i')
