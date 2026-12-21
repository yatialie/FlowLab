import numpy as np
from scipy.signal import butter,sosfilt
from scipy.io.wavfile import write
from pathlib import Path
sr=48000; bpm=104.;b=60/bpm;dur=484/30
N=round(dur*sr);song=np.zeros((N,2));rng=np.random.default_rng(187);mix=np.zeros((N,2))
pi=np.pi
def filt(x,hz,typ="lowpass",order=2):return sosfilt(butter(order,hz,fs=sr,btype=typ,output='sos'),x)
def tvec(d):return np.arange(round(d*sr))/sr
def add(i,y,pan=0.,wet=0):
 start=round((.144+i*b)*sr);a=max(0,-start);z=min(len(y),N-start)
 if z<=a:return
 f=y[a:z,None]*np.sqrt(np.array([1-pan,1+pan]))
 song[start+a:start+z]+=f;mix[start+a:start+z]+=f*wet
def envelope(t,l,attack=.003,release=.018):return np.minimum(1,t/attack)*np.clip((l-t)/release,0,1)
def hz(note):return 440*2**((note-69)/12)
def kick(i,v=1):
 t=tvec(.4);p=2*pi*(49*t+2.4*(1-np.exp(-t*42))+.34*(1-np.exp(-t*145)))
 x=np.sin(p)*np.exp(-9*t)
 y=np.tanh(1.7*x)*envelope(t,.39,.0007,.06)+.18*rng.normal(size=len(t))*np.exp(-530*t)
 add(i,.78*y*v)
def clap(i,v=1):
 t=tvec(.24);r=rng.normal(size=len(t));noise=filt(filt(r,730,'highpass'),9600)
 gate=np.exp(-t*19)*.36+sum(np.exp(-np.maximum(0,t-s)*205)*(t>s) for s in [0,.011,.019,.032])
 x=(noise*gate*.62+np.sin(2*pi*(185*t+.35*(1-np.exp(-t*180))))*.53*np.exp(-29*t))*envelope(t,.24)
 add(i,v*x*.71,-.035,.21)
def hh(i,open,v=.17,pan=.14):
 t=tvec(.26);noise=filt(rng.normal(size=len(t)),6900,'highpass')
 x=(noise+.26*np.sign(np.sin(2*pi*5270*t))*np.sign(np.sin(2*pi*7357*t)))*np.exp(-(17 if open else 63)*t)
 add(i,v*x*envelope(t,.26,.001),pan,.15)
def conga(i,key,v=.26):
 t=tvec(.18);q=2*pi*(hz(key)*t+.18*(1-np.exp(-110*t)))
 add(i,v*(np.sin(q)+.34*np.sin(1.52*q)+.18*rng.normal(size=len(t))*np.exp(-50*t))*np.exp(-21*t)*envelope(t,.18,.0015),-.35,.25)
def bass(i,n,l,v=.52):
 t=tvec(l*b);p=2*pi*hz(n)*t
 x=(np.sin(p)+.36*np.sin(2*p+.2)+.16*np.sin(3*p)+.16*np.sin(4*p)*np.exp(-21*t))
 add(i,v*np.tanh(1.42*x)*envelope(t,l*b,.006,.048)*(.74+.26*np.exp(-t*9)))
def ch(i,notes,l,v,pan,lead=False):
 t=tvec(l*b);y=np.zeros_like(t)
 for note in notes:
  p=2*pi*hz(note)*t
  for det in [.997,1.004]:
   q=p*det+.06*np.sin(2*pi*5*t)
   y+=np.sin(q+(1.42 if lead else .74)*np.exp(-t*16)*np.sin(2*q))+.23*np.sin(2*q)+.18*np.sin(3*q)*np.exp(-t*14)
 y=filt(y,5800)*envelope(t,l*b,.008,.063)*np.exp(-t*(6.4 if lead else 3.3))
 add(i,v*y/(len(notes)**.6),pan,.55)
for bar in range(7):
 j=4*bar
 key=[30,30,26,28,30,26,28][bar]
 chord=[ [57,61,64,68],[57,61,64,68],[54,57,61,64],[56,59,62,66],[57,61,64,68],[54,57,61,64],[56,59,62,66] ][bar]
 for i in ([0,1.5,2,3.25] if bar in [1,3,6] else [0,1,2,3]):kick(j+i,.9 if i%1==0 else .68)
 for i in [1,3]:clap(j+i)
 for i in range(8):
  hh(j+i*.5+(.026 if i%2 else 0),i%4==3,.18 if i%2 else .078,(-1)**i*.29)
 for i in [1.77,3.77]:hh(j+i,False,.082,.31)
 for i,k in [(.76,61),(1.51,56),(2.77,61),(3.51,54)]:conga(j+i,k,.125 if bar<2 else .2)
 for i,n,l in [(0.04,0,.62),(.79,12,.21),(1.24,0,.43),(1.76,7,.22),(2.05,0,.42),(2.62,0,.61),(3.45,12,.38)]:bass(j+i,key+n,l,.45 if n==0 else .31)
 for i,l in [(0,.59),(.78,.38),(1.53,.36),(2.52,.67),(3.53,.3)]:ch(j+i,chord,l,.122,(-1)**bar*.19)
 melody=[(0.5,73),(.78,76),(1.52,78),(2.28,76),(2.76,73),(3.52,71)] if bar%2==0 else [(.25,69),(.78,73),(1.5,76),(2.03,73),(3,68),(3.51,69)]
 if bar!=3:
  for i,n in melody:ch(j+i,[n],.47,.135,.08,True)
 else:
  for k in range(4):clap(j+3+k*.25,.24+k*.13)
 if bar in [0,2,4,6]:
  t=tvec(1.08); add(j,.12*filt(rng.normal(size=len(t)),5500,'highpass')*np.exp(-4*t)*envelope(t,1.08),.35,.2)
for f in [4,8,16,24]:
 t=tvec(b*1.5)
 add(f-1.5,filt(rng.normal(size=len(t)),5700,'highpass')*.083*(t/t[-1])**2*envelope(t,t[-1],.16,.03),-.3,.4)
for delay in [.027,.037,.053,.071,.092,.138,.192,.231,.433,.65,.866]:
 k=round(sr*delay)
 song[k:]+=mix[:-k,::-1]*.165*np.exp(-delay*1.6)
song=np.tanh(song*1.12)
song*=envelope(tvec(dur),dur,.04,.44)[:,None]
write('C:/FlowLab/Dance/FBX/Neon104.wav',sr,np.int16(song*30700))
print(song.std(),song.min(),song.max())

