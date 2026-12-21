import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
from pathlib import Path
sr=48000
t=np.arange(6*sr)/sr
rng=np.random.default_rng(8154)
Y=np.zeros((len(t),2))
def noise(n,l,h):
 a=sosfilt(butter(3,[l,h],btype='bandpass',fs=sr,output='sos'),rng.standard_normal(n))
 return a/np.std(a)
def mix(at,x,pan=0):
 start=round(at*sr)
 Y[start:start+len(x)]+=x[:,None]*np.sqrt([[1-pan,1+pan]])
# Distant ventilation, rain and a barely audible radio oscillator
for i in range(2):
 Y[:,i]=noise(len(t),75,260)*.0023+noise(len(t),1600,6200)*.0008
mix(0,.0020*np.sin(2*np.pi*59*t)+.0009*np.sin(2*np.pi*116*t))
def rustle(a,b,loud,pan,band=1160):
 u=np.arange(round(sr*b))/sr;w=np.sin(np.pi*u/b)**2
 mix(a,loud*w*(.75+.22*np.sin(46*u)+.15*np.sin(83*u))*(.84*noise(len(u),330,band)+.29*noise(len(u),2300,5340)),pan)
def tap(a,amp,pan,pitch):
 u=np.arange(round(.38*sr))/sr
 f=sum((np.sin(u*2*np.pi*pitch*k)*np.exp(-u*(19+3*k))/k for k in [1,1.55,2.76,4.88,7.2,13.37]))
 mix(a,amp*(f+.93*noise(len(u),1250,7960)*np.exp(-u*130)),pan)
def paper(t0,dur,v,pan,f=2000):
 u=np.arange(round(sr*dur))/sr
 g=np.sin(u*np.pi/dur)**1.7
 n=noise(len(u),240,1050)*.64+noise(len(u),f,7350)*.55
 flex=(.87+.14*np.sin(66*u)+.23*np.sin(138*u)+.21*np.sin(185*u))
 mix(t0,g*v*n*flex,pan)
 for k in range(int(6+dur*50)):
  at=t0+dur*rng.uniform(.05,.83);b=np.arange(1080)/sr
  mix(at,noise(len(b),2350,10520)*np.exp(-b*260)*rng.uniform(.07,1.04)*v*2.4,pan)
# Original paper and sleeve foley, aligned to the captured events.
for timing in [(.085,.61,.024,-.14),(.48,.67,.026,.12),(1.12,.75,.018,.23),(2.12,.65,.022,.18),(2.67,.54,.018,-.23),(3.36,.61,.019,.07),(4.18,.74,.022,.23),(5.32,.53,.017,-.1)]:
 rustle(*timing)
for timing in [(.70,.28,.025,-.22),(.94,.31,.021,.14),(1.33,.76,.043,.21),(1.96,.29,.047,.2),(2.29,.46,.034,.19),(2.52,.65,.051,.1),(3.04,.34,.031,-.17),(3.34,.33,.032,-.10),(3.81,.45,.029,.08),(4.11,.61,.046,.13),(4.58,.50,.058,.18),(4.96,.34,.036,.28),(5.39,.36,.026,.35)]:
 paper(*timing)
tap(.764,.038,-.3,385)
tap(2.344,.026,.15,520)
tap(3.475,.027,-.12,330)
Y*=np.minimum(1,np.minimum(6-t,t)*20)[:,None]
Y=np.tanh(Y*2.81)
wavfile.write(str(Path(__file__).resolve().parents[1]/'Build/Folio.wav'),sr,(Y*26500).astype('int16'))