"""Annotations on the single source take, specified in sheet centimetres.
Each event drives a patch of the actual animated digit, not a canned grip.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'Build'
d=np.load(D/'cal.npz');F=d['F'];n=len(F);S=float(d['S'])
def ease(a,b):
 t=np.clip((F-a)/(b-a),0,1)
 return t*t*(3-2*t)
def gate(a,b,c,e):return ease(a,b)*(1-ease(c,e))
def curve(a):return PchipInterpolator(np.array(a)[:,0],np.array(a)[:,1:],axis=0)(F)
def from_uv(uv,Z):
 C=d['C'];t=(uv-d['princip'])*[1,-1]/float(d['foc'])
 b=(float(d['dist'])*C[2,2]-Z)/(C[2,2]-t[:,1]*C[1,2])
 w=np.c_[t*b[:,None],float(d['dist'])-b]@C
 return ((w-d['p'])[:,None]@d['q'])[:,0]
def obj():
 # Annotation order: hands RL, index middle ring little thumb. h=height above neutral paper.
 aim=np.zeros((n,2,5,3));weight=np.zeros_like(aim);tags=np.zeros((n,2,5,4));norm=np.zeros_like(aim)
 desk=np.zeros((n,2,5));center=np.zeros((n,2,5))
 def setgoal(side,k,x,y,h,w,strength=(1.,1.,1.),mode=None,force=1.,normal=None):
  goal=np.stack([np.broadcast_to(a,(n,)) for a in [x,y,h]],-1)
  u=np.array(w,float)[:,None]*np.array(strength)[None]
  q=weight[:,side,k]
  aim[:,side,k]=(aim[:,side,k]*q+u*goal)/np.maximum(1e-7,u+q)
  weight[:,side,k]+=u
  if mode!=None:
   tags[:,side,k,mode]+=w*force
  if normal is not None:norm[:,side,k]+=np.asarray(normal)*w[:,None]
 # Sweep visibly traverses the folded edge. Use the observed index coordinate along it.
 ri=from_uv(d['uv'][:,0,8],.68)
 t=gaussian_filter1d(((ri[:,0]-ri[:,1]+S)*.5),1.2).clip(1.7,12.52)
 press=1-ease(491,498)
 setgoal(0,0,t-.35,S-t-.50,.686,press,(1.05,1.05,.85),0,normal=[0,0,1])
 desk[:,0,1]=.56*press
 desk[:,0,2]=.44*press
 desk[:,0,3]=.32*press
 # Left index and thumb brace the sheet. They let go as the palm turns under.
 lt=1-ease(531,541);li=1-ease(529,538)
 setgoal(1,4,1.01+.25*ease(510,525),8.07+.24*ease(510,529),.745,lt,(1.3,1.3,1.),0,normal=[0,0,1])
 setgoal(1,0,.43,12.85,.69,li,(1.34,1.34,1.1),0,normal=[0,0,1])
 desk[:,1,1]=.74*(1-ease(518,533));desk[:,1,2]=.81*(1-ease(513,530));desk[:,1,3]=.69*(1-ease(509,527))
 # Right thumb loads the short edge while curled fingers catch the long edge.
 # Normals point toward the centre of the pulp.
 w=gate(500,508,578,584)
 setgoal(0,4,3.32-.52*ease(502,511)+.97*ease(511,521),-.695,.33-.24*ease(510,520),w,(.86,2.8,2.1),1,normal=[0,-.79,.45])
 # Right fingertips first roll under the outer lip before the object rises.
 for k in [0,1,2,3]:
  wrap=ease(510+k,525+k)
  slide=ease(570,593)
  x=[5.06,6.60,8.19,9.71][k]+np.array([.48,.4,.37,.25])[k]*wrap-.68*slide
  margin=[.81,.86,1.03,1.3][k]-(np.array([.61,1.42,.87,.47])[k])*wrap - (.86 if k==0 else .25)*slide
  ht=[.6,.7,.74,.7][k]-(1.185 if k!=3 else 1.01)*wrap-(.19 if k==0 else .15)*slide
  y=S-x+margin*1.414
  w=ease(500,509)
  strength=np.array([1.,.84,.54,.43])[k]
  setgoal(0,k,x,y,ht,w,(.86*strength,1.28*strength,1.73*strength))
  if k<=1:
   tags[:,0,k,2]=ease(506+k,511+k)*(1-ease(517+k,525+k))*[1.,.82][k]
   tags[:,0,k,3]=ease(517+k,525+k)*[1.,1.][k]
   norm[:,0,k,0]=w*(1.-wrap)*.71;norm[:,0,k,1]=w*(1.-wrap)*.71;norm[:,0,k,2]=-wrap
 # At the regrip right thumb traverses the top while the left pinch supports A.
 re=ease(576,585);late=ease(583,599)
 setgoal(0,4,3.85+1.7*late,.74+6.15*late,1.09-.30*late,re,(1.1,.93,.9),normal=[0,0,1])
 tags[:,0,4,0]=ease(587,596)
 # The left hand reappears from below, rolling over the radial edge.
 spin=gate(530,543,555,566)
 for k in (0,1,2,3):
  setgoal(1,k,[-2.4,-1.42,-1.35,-1.34][k],[11.,10.,8.,6.4][k],[2.36,.12,-.85,-1.36][k],spin,(1.28,.33,.38))
 for k in [1,2,3]:
  enter=ease(552+k,564+k)
  m=ease(570,599)
  tx=[0,.81,1.43,.68][k]-.06*m
  ty=[0,7.54,5.18,3.03][k]-.74*m
  setgoal(1,k,tx,ty,[-.6,-.70,-.617,-.78][k],enter,(1.2,.96,1.57),3 if k in (1,2) else None,force=.7 if k==1 else 1.,normal=[0,0,-1])
 w=ease(546,570)
 setgoal(1,4,1.54+.20*ease(571,597),5.03-.74*ease(570,599),1.23-.48*ease(556,570),w,(1.37,1.1,1.3),normal=[0,0,1])
 tags[:,1,4,0]+=ease(560,569)
 # Assign relative confidence only to contact proposals compatible with the observed event.
 conf=d['contact'][:,:,[2,3,4,5,1]]
 tags*=.89+.11*conf[...,None]
 return dict(aim=aim,weight=weight,tags=tags,desk=desk,norm=norm)
if __name__=='__main__':np.savez(D/'events.npz',**obj())
