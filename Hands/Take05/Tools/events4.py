"""The grasp and release intervals are annotated on source indices, at 30 Hz.
0 = folded back, 1 = front pocket, 2 = separate insert. Positions in cm.
"""
import numpy as np
from pathlib import Path
from scipy.interpolate import PchipInterpolator
L=Path(__file__).resolve().parents[1];D=L/'Build'
d=np.load(D/'cal.npz');n=len(d['F']);F=d['F']
def ease(a,b):
 t=np.clip((F-a)/(b-a),0,1)
 return t*t*(3.-2.*t)
def gate(a,b,c,e):return ease(a,b)*(1-ease(c,e))
def curve(a):return PchipInterpolator(np.array(a)[:,0],np.array(a)[:,1:])(F)
def generate():
 aim=np.zeros((n,3,2,5,3));wt=np.zeros_like(aim)
 # side is selected by the physical contact (above, below, left rim, right rim).
 press=np.zeros((n,3,2,5,4));table=np.zeros((n,2,5))
 def add(o,h,k,u,v,z,weight,w=(1.,1.,1.),mode=None,force=1.):
  region=(slice(None),o,h,k)
  center=np.array([np.broadcast_to(t,(n,)) for t in (u,v,z)]).T
  fac=np.array(w)[None,:]*weight[:,None]
  total=wt[region]+fac
  aim[region]=(aim[region]*wt[region]+fac*center)/np.maximum(total,1.e-6)
  wt[region]=total
  if mode is not None:press[:,o,h,k,mode]+=weight*force
 # Initial rest. Both hands remain free to move as they approach the letter.
 table[:,:]=.55*(1-ease(4,15))[:,None,None]
 table[:,1,1:4]=np.array([.73,.77,.64])*(1-ease(69,81))[:,None]
 # Left index braces the outside of the mouth; the thumb presses near lower-left corner.
 b=gate(11,23,75,82)
 add(1,1,4,1.31+.41*ease(38,73),.39+.21*ease(46,73),.83,b,(1.35,1.31,1.26),0)
 add(0,1,0,-.55,10.45-.28*ease(48,72),.69,gate(10,21,66,78),(1.5,.68,1.02),2,.70)
 # Right hand follows the upper seam until the insert lifts sufficiently to take a pinch.
 w=gate(15,32,49,67)
 add(2,0,4,11.95-.87*ease(25,51),7.31+.68*ease(24,54),.81,w,(1.26,1.0,1.49),0,.92)
 add(0,0,0,13.28-1.69*ease(25,51),11.53,1.00,gate(17,32,48,58),(1.13,.89,1.04))
 # Thumb stays on the front, index pad rolls from the top of the card to its reverse.
 slide=ease(96,121);release=ease(143,174)
 U=11.05-.52*slide-.36*release
 add(2,0,4,U,8.50-.065*slide,.86,ease(43,63),(1.52,1.6,1.44),0)
 edge=ease(51,69)
 add(2,0,0,U+.39,10.3-1.54*edge,-.35-.31*edge,ease(46,58),(1.1,1.67,1.58))
 press[:,2,0,0,1]=ease(59,68)
 # Middle finger props the far lip. Ring and little fingers curl around the outside
 # of the sleeve, then open to allow the free card to move away.
 u,v,z=curve([[0,15.3,13.4,1.45],[47,14.63,13.1,1.1],[60,14.,13.24,.94],[72,14.26,13.05,.82],[86,13.51,12.76,.78],[108,13.34,12.6,.81],[123,13.48,13.15,1.27],[138,14,15.,2.27],[180,15,16,4.]]).T
 add(0,0,1,u,v,z,gate(19,36,114,130),(.72,.78,1.02))
 press[:,0,0,1,0]=gate(42,54,81,96)*.75
 for k in (2,3):
  u,v,z=curve([[0,19.,10.,3.],[43,16.33,10.6,1.4],[58,16.38,10.84,1.23],[65,16.4,10.7,.59],[71,16.07,10.4,-.17],[79,15.05,10.27,-.74],[101,14.79,10.03,-.74],[112,15.03,10.59,-.74],[120,15.93,11.31,-.33],[126,16.66,12.38,.34],[137,16.86,13.8,2.],[180,17.,14,2.6]]).T
  if k==3:u=u+.24;v=v-2.06;z=z+.11-.35*gate(74,82,111,121)
  add(0,0,k,u,v,z,gate(26,45,125,142),(.99,.71,1.19))
  press[:,0,0,k,1]=gate(69,77,110,122)*(.9 if k==2 else .66)
 # Once the card clears the mouth the free fingers naturally trail the back.
 for k in (1,2,3):
  x=[0,11.82,12.68,13.16][k]-.75*ease(151,179)
  y=[0,8.01,6.79,5.55][k]
  add(2,0,k,x,y,-.95-.16*(k-1),ease(133,158),(.5,.53,.95))
 # Receiving left palm turns under the unsupported corner. Four fingertips remain below.
 for k in range(4):
  add(0,1,k,[-1.92,-1.65,-1.63,-2.02][k],[7.9,6.26,4.27,2.45][k],[.93,-.64,-1.71,-2.16][k],gate(69,82,89,100),(.83,.51,.81))
  add(0,1,k,[2.46,3.68,4.0,3.22][k],[4.89,2.31,.75,-1.18][k],[-.96,-.72,-.69,-1.14][k],ease(87,105),(.82,1.02,1.3),1 if k in (1,2) else None,1. if k==1 else .73)
 add(1,1,4,2.58,-1.21,1.18,gate(74,86,92,103),(.71,.82,.65))
 add(1,1,4,3.97,1.51,.83,ease(90,103),(1.65,1.46,1.44),0)
 # FAH per-digit contact likelihood is secondary to visible contact intervals.
 conf=d['contact'][:,:,[2,3,4,5,1]]
 press*=.91+.09*conf[:,None,:,:,None]
 return dict(aim=aim,weight=wt,press=press,table=table)
if __name__=='__main__':np.savez(D/'events.npz',**generate())
