from surface_lib import *
import sys,cv2
take=sys.argv[1]
hor=np.arange(len(g))>=ns
ds=dict(np.load(D/(take+'.npz')))
def evaluate(i,side,k):
 pos=skinned(ds,i,side)
 h=(pos-input0['p'][i])@input0['q'][i]
 x,y=h[:,0]/S,h[:,1]/S
 bu,bv,bc=input0['flex'][i]
 z=h[:,2]-4*bu*x*(1.-x)-4*bv*y*(1-y)-bc*x*y
 sideD=(x+y-1)*S*.70710678 if side==0 and k!=4 else -y*S if side==0 else -x*S
 ed=np.maximum.reduce([-x*S,-y*S,(x+y-1)*S*.70710678])
 npoints=[]
 for j in range(1,4):
  idx=(g==1+3*k+j)
  if j==3:npoints.append(np.stack([sideD[idx],z[idx],hor[idx]],1))
  else:npoints.append(np.stack([sideD[idx],z[idx],hor[idx]],1))
 return npoints
def img(n,side,k):
 canvas=np.zeros((270,344,3),np.uint8);canvas[:]=[38,30,27]
 def pt(x,y):return int(168+56*x),int(144-56*y)
 cv2.line(canvas,pt(-3,0),pt(0,0),(150,225,210),5)
 cv2.line(canvas,pt(0,-.17),pt(0,.17),(150,225,210),1)
 cv2.putText(canvas,f"{n}  "+'RL'[side]+'IMRPT'[k],(10,25),0,.53,(180,220,220),1,cv2.LINE_AA)
 for j,grp in enumerate(evaluate(n-422,side,k)):
  for x,y,isnail in grp[::2]:
   if abs(x)<3.2 and abs(y)<2.4:cv2.circle(canvas,pt(x,y),1,((250,170,100),(101,145,224),(116,204,252))[j] if not isnail else (235,250,250),-1)
 return canvas
samples=[(430,1,0),(453,0,0),(487,0,0),(509,0,0),
(515,0,0),(520,0,0),(538,0,0),(572,0,0),
(515,0,1),(527,0,1),(578,0,1),(590,0,1),
(512,0,4),(530,0,4),(570,0,4),(586,0,4),
(555,1,2),(569,1,2),(594,0,0),(601,0,4)]
cv2.imwrite(str(L/'Review'/(take+'-cross.jpg')),np.vstack([np.hstack([img(*a) for a in samples[k:k+4]]) for k in range(0,len(samples),4)]),[1,91])