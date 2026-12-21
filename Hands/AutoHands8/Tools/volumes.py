"""Generate reusable finger-pad sphere chains from the actual neutral skin surface."""
import numpy as np
from surface import Wold,skin,A0,unit,input0
def volumes():
 v=skin['V'];g=Wold.argmax(1)
 ids=[];loc=[];rads=[];digits=[];order=[]
 for j in range(5):
  for k in range(3):
   bone=j*3+2+k
   axis=input0['E'][j,k];along=unit(axis)
   d=v[(g>=2+j*3)&(g<=4+j*3)]-A0[bone]
   up=unit(np.cross(along,[0,0,1] if j!=4 else [1,0,0]));across=np.cross(up,along)
   B=np.stack([up,across],-1)
   shifts=([.33,.61,.87] if k==0 else [.13,.50,.88] if k==1 else [.22,.52,.78])
   for i,s in enumerate(shifts):
    p=axis*s
    slice0=d[np.abs((d-p)@along)<.20]@B
    if len(slice0)>=8:
     lo,hi=np.percentile(slice0,[2,98],0)
     offset=np.clip((lo+hi)*.5,-.27,.27)
     radius=np.percentile(np.linalg.norm(slice0-offset,axis=1),80)
    else:radius=.58;offset=np.zeros(2)
    a=(.83,.69,.61)[k]*([1,1.02,.99,.88,1.18][j])
    if k==2 and i==2:a*=.85
    loc.append(p+offset@B.T);ids.append(bone)
    rads.append(np.clip(radius+.015,a*.89,a*1.13))
    digits.append(j);order.append(i+3*k)
 # Palm cushions. Forearm spheres sit under the knitted sleeve.
 for x,y,z,rad in [(-.45,2.2,-.6,1.8),(-.6,3.1,1.65,1.38),(-.61,3.8,-1.98,1.38),(-.21,4.93,.18,1.5),(-.43,5.6,-2.24,1.21),(-.48,5.9,2.1,1.3),(-.33,6.15,-.17,1.25),(-.3,0,-.38,1.98)]:
  ids.append(0);loc.append([x,y,z]);rads.append(rad);digits.append(5);order.append(0)
 for i in range(8):
  ids.append(1);loc.append([0.,-3.15-2.5*i,-.6]);rads.append(2.36+.25*i);digits.append(6);order.append(i)
 return (np.array(x) for x in (ids,loc,rads,digits,order))
def pairs():
 b,c,r,j,k=volumes();a,d=np.triu_indices(len(j),k=1);different=j[a]!=j[d]
 ok=different&(((j[d]<5)&((j[d]!=4)|(k[d]>=2)|(k[a]>=3)))|((j[d]==5)&(k[a]>=3))|((j[d]==6)&(j[a]<5)&(k[a]>=3)))
 return b,c,r,j,k,a[ok],d[ok]
if __name__=='__main__':
 b,c,r,j,k,a,d=pairs()
 print(len(b),len(a),r[:45].reshape(5,9).round(2))
