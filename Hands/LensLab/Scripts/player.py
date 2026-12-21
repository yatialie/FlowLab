"""Run the lab independently in UE 5.9 game mode. No external motion model during playback."""
from lab import *
def batch(path,args):
 path.parent.mkdir(exist_ok=True,parents=True)
 line='@echo off\r\nstart "" '+sp.list2cmdline([str(x) for x in args])+'\r\n'
 path.write_bytes(line.encode('ascii'))
def args(key,source=False,view=90,automatic=False):
 key=key.removeprefix('Bare') if source and not key.startswith('Bare') else key
 bare=key.startswith('Bare');k='Rifle'if 'Rifle'in key else 'Pistol'
 track=A/(k+'.src')if source else Q/(key+'-same.src')
 command=[UE,Proj,'-game','-NativeArms','-Matte',f'-LensTrack={track}',f'-HFOV={view}','-windowed','-ForceRes','-ResX=1920','-ResY=1080','-nosound','-NoLiveCoding','-NoSplash','-NoScreenMessages','-nop4','-NoErrorReport','-NoTextureStreaming','-ModelContextProtocolPort=8984']
 if not source or bare:command.append('-NoItem')
 if automatic:
  log=L/'Logs'/('launch-'+key+str(source)+'.log')
  command+=['-RenderOffscreen','-AutoCheck','-unattended','-ExecCmds=t.MaxFPS 60','-abslog='+str(log)]
 else:command+=['-LoopReel']
 return command
def all_cmds():
 for name in (D/'Cases').iterdir():
  key=name.name;f=next(y for y in FOVS if key.endswith(str(y)))
  batch(name/'UE-Source.cmd',args(key,True,f))
  batch(name/'UE-Reconstruction.cmd',args(key,False,f))
  batch(name/'UE-Game90.cmd',args(key,False,90))
  path=R/'Player/Windows/NightShift.exe'
  batch(name/'AutoHands.cmd',[path,'-Take='+str(name/(key+'.ahp')),'-LoopReel','-Info','-windowed','-ResX=1920','-ResY=1080','-NoSplash','-NoScreenMessages'])
 batch(D/'01_Review.cmd',[D/'Review.html'])
 batch(D/'02_UE.cmd',args('Rifle110',False,90))
 batch(D/'03_UE-Source.cmd',args('Rifle110',True,90))
def confirm(key,orig):
 command=args(key,orig,90,True)
 log=L/'Logs'/('launch-'+key+str(orig)+'.log')
 t=time.time();execute(command,UE.parent,timeout=160)
 facts=[x for x in log.read_text(encoding='utf8',errors='replace').splitlines()if ('RELOAD SOURCE' in x or 'HANDS: played' in x or 'LogExit: Exiting.' in x)]
 assert any('RELOAD SOURCE' in x and 'native=1' in x for x in facts)
 assert any('through 2.2000' in x for x in facts) and any('LogExit: Exiting.' in x for x in facts)
 store(E/('launch-source.json'if orig else 'launch-playback.json'),dict(utc=now(),seconds=time.time()-t,proof=facts))
 print('UE PLAY OK',key,orig,flush=True)
if __name__=='__main__':
 all_cmds()
 if 'run'in sys.argv:
  confirm('Rifle110',False);confirm('Rifle110',True)
