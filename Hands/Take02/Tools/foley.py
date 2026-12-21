import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
from pathlib import Path
sr=48000
t=np.arange(12*sr)/sr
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
 Y[:,i]=noise(len(t),75,260)*.011+noise(len(t),1600,6200)*.003
mix(0,.013*np.sin(2*np.pi*59*t)+.007*np.sin(2*np.pi*116*t))
def rustle(a,b,loud,pan,band=1160):
 u=np.arange(round(sr*b))/sr;w=np.sin(np.pi*u/b)**2
 mix(a,loud*w*(.75+.22*np.sin(46*u)+.15*np.sin(83*u))*(.84*noise(len(u),330,band)+.29*noise(len(u),2300,5340)),pan)
def tap(a,amp,pan,pitch):
 u=np.arange(round(.38*sr))/sr
 f=sum((np.sin(u*2*np.pi*pitch*k)*np.exp(-u*(19+3*k))/k for k in [1,1.55,2.76,4.88,7.2,13.37]))
 mix(a,amp*(f+.93*noise(len(u),1250,7960)*np.exp(-u*130)),pan)
for a,b,vol,pan in [(.33,1.05,.039,.52),(1.1,.43,.029,.24),(1.34,1.13,.031,.38),(2.49,.39,.017,.09),(3.16,.79,.03,.4),(5.19,.69,.014,.5),(6.32,1.16,.032,-.3),(6.91,.56,.018,-.24),(7.5,.84,.037,.1),(8.1,.94,.025,.46),(8.97,1.1,.031,-.38),(10.1,.57,.022,-.15),(10.47,.95,.027,-.4)]:rustle(a,b,vol,pan)
for a,vol,pan,hz in [(1.02,.06,.15,380),(1.167,.075,.1,615),(1.218,.10,.13,124),(1.438,.052,.21,245),(2.845,.10,.04,1130),(2.948,.29,.08,1420),(2.978,.135,.03,620),(3.184,.108,.04,1714),(7.2,.074,-.095,286),(7.405,.101,-.1,136),(7.63,.051,.075,524),(8.05,.049,.22,802),(9.86,.31,-.14,97),(9.9,.119,-.15,344),(9.963,.081,-.15,110),(10.22,.048,-.26,476)]:tap(a,vol,pan,hz)
Y*=np.minimum(1,np.minimum(12-t,t)*7)[:,None]
wavfile.write(str(Path(__file__).resolve().parents[1]/'Build/Field.wav'),sr,(Y/np.max(abs(Y))*29500).astype('int16'))


