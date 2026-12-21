from pathlib import Path
import numpy as np,math,json
L=Path(__file__).resolve().parents[1];D=L/'Build'
input0=dict(np.load(D/'cal.npz'));S=float(input0['S']);F=input0['F']
nail=dict(np.load(D/'nails.npz'));skin=dict(np.load(D/'fine.npz'))
# Below the cuff's inner return the hidden forearm cap follows the inner
# sleeve radius. Preserve the wrist silhouette and all exposed skin.
a0=skin['V'].copy()
k=np.clip((-a0[:,1]-2.64)/1.9,0,1)
shrink=1.-.315*k*k*(3.-2.*k)
a0[:,0]*=shrink
a0[:,2]=-.70+(a0[:,2]+.70)*shrink
skin['V']=a0
v=np.vstack((skin['V'],nail['V']));w=np.vstack((skin['W'],nail['W']))
ns=len(skin['V']);g=np.argmax(w,1)
A=np.vstack((np.zeros((2,3)),input0['J'].reshape(-1,3)))
Mx=np.array([1,-1])
xflips=np.array([[1.,1.,1.],[-1.,1.,1.]])
faces=json.loads((D/'surface.json').read_text())+(nail['faces']+ns).tolist()
def tris(faces):return np.array([[f[0],f[j],f[j+1]] for f in faces for j in range(1,len(f)-1)],'i')
ft=tris(faces)
def unit(v):return v/np.linalg.norm(v,axis=-1,keepdims=True).clip(1.e-7)
def skinned(data,i,j):
 Q=data['Q'][i,j];P=data['P'][i,j]
 m=Q*xflips[j]
 return ((w@m.reshape(17,9)).reshape(-1,3,3)@v[:,:,None])[:,:,0]+w@(P-(m@A[...,None])[...,0])
def create_sheet(num=18,full=True):
 t=[];f=[];idd={};sz=0
 for i in range(num+1):
  for j in range(num+1-i):
   idd[i,j]=sz;t.append((i*S/num,j*S/num,0.));sz+=1
 for i in range(num):
  for j in range(num-i):
   f.append([idd[i,j],idd[i+1,j],idd[i,j+1]])
   if i+j<num-1:f.append([idd[i+1,j],idd[i+1,j+1],idd[i,j+1]])
 t=np.array(t);f=np.array(f,'i')
 r=t.copy();r[:,2]=.035
 if not full:return r,f
 t[:,2]=-.035
 edge=[idd[i,0] for i in range(num)]+[idd[num-i,i] for i in range(num)]+[idd[0,num-i] for i in range(num)]
 side=[]
 for i,b in enumerate(edge):
  a=edge[i-1];side.extend([[a,a+sz,b],[b,a+sz,b+sz]])
 return np.vstack((r,t)),np.vstack((f,f[:,::-1]+sz,side)).astype('i')
def Rpaper(i,verts,cal=None):
 h=verts.copy()
 if cal is None:cal=input0
 bu,bv,bc=cal['flex'][i]
 x,y=h[:,0]/S,h[:,1]/S
 h[:,2]+=4*bu*x*(1.-x)+4*bv*y*(1.-y)+bc*x*y
 return h@cal['q'][i].T+cal['p'][i]
def get_colors():
 k=np.array([[232.,185.,150.]])*(1-skin['col'][:,1:2]*.09)
 ker=np.array([[247.,182.,157.]])+nail['col'][:,0:1]*[2.,38.,57.]
 return np.vstack((k,ker))
