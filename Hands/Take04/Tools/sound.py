import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
from pathlib import Path
sr=48000
t=np.arange(3*sr)/sr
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
# Frame-locked, restrained paper and fabric foley. Original AAC track is silent.
rustle(0.,.54,.035,-.07,1650)
rustle(.48,.77,.045,.08,1790)
paper(.26,.315,.014,-.05,2100)
paper(.76,.39,.014,.12,2100)
tap(1.402,.040,.17,348)
paper(1.378,.282,.063,.12,1570)
paper(1.531,.198,.027,-.05,1870)
rustle(1.536,.31,.024,.09,1600)
rustle(1.78,.50,.023,-.21,1400)
paper(1.972,.353,.038,-.17,2300)
paper(2.26,.297,.033,-.22,2090)
paper(2.534,.396,.042,.19,1700)
rustle(2.62,.28,.016,.14,1160)
Y*=np.minimum(1,np.minimum(3-t,t)*20)[:,None]
Y=np.tanh(Y*2.76)
wavfile.write(str(Path(__file__).resolve().parents[1]/'Build/Slide.wav'),sr,(Y*26600).astype('int16'))