"""Render every recovered performance at game HFOV 90, independent of capture lens.
No ground-truth motion or prop stream is passed to the output renderer."""
from lab import *
def fixed(k,f):
 label='Game'+k+str(f);folder=B/label;key=k+str(f)
 base=B/('Aligned'+key);item=Q/(key+'-same.src')
 meta=load(base/'complete.json');n=meta['frames'];log=L/'Logs'/(label+'.ue.log')
 if f==90:return
 assert sha(item)==meta['input']
 if not(folder/'poses.bin').is_file():
  args=[UE,Proj,'-game','-NativeArms','-Matte','-NoItem',f'-LensTrack={item}','-HFOV=90','-ReviewFrames',f'-ReviewRoot={B}','-ReviewGroup='+label,'-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK','-FPS=60','-BENCHMARKSECONDS=120','-RenderOffscreen','-ForceRes','-ResX=2560','-ResY=1440','-windowed','-NoSplash','-NoScreenMessages','-nosound','-NoLiveCoding','-NoTextureStreaming','-unattended','-NoErrorReport','-nop4','-ModelContextProtocolPort=8983',f'-abslog={log}']
  execute(args,UE.parent)
 assert sha(folder/'poses.bin')==meta['file']
 assert len(list(folder.glob('*.jpg')))==n
 store(folder/'complete.json',dict(frames=n,sourceLens=f,displayLens=90,unchangedReadback=meta['file']))
 print('NORMALIZED VIEW OK',key,n,flush=True)
if __name__=='__main__':
 for k in MOVES:
  for f in FOVS:fixed(k,f)
