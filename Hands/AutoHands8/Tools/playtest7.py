"""Normal-clock tests of the same packaged game, tracks and runtime used for the fixed-step recordings."""
from record import *
R=ROOT
D=Path((R/'Release.txt').read_text(encoding='utf8').strip())
T=R/'Revision';Q=T/'Checks'
def verify_player(k,n):
 launcher=D/'Windows/NightShift.exe'
 track=T/'Cases'/k/(k+'.ahp')
 exe=D/'Windows/NightShift/Binaries/Win64/NightShift.exe'
 assert sha(exe)==sha(PLAYER)
 log=R/'Logs'/('LiveFinal'+k+'.log')
 tags=[str(launcher),'-game','-RenderOffscreen','-AutoCheck',f'-Take={track}','-windowed','-ResX=1600','-ResY=900','-ExecCmds=t.MaxFPS 60','-NoSplash','-NoScreenMessages','-nosound','-unattended',f'-abslog={log}']
 s=time.time()
 r=sp.run(tags,cwd=launcher.parent,creationflags=FLAGS,timeout=n/60+120)
 lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 lines=[q for q in lines if any(x in q for x in ['HANDS: loaded','HANDS: played','t.MaxFPS =','LogExit: Exiting.'])]
 for line in lines:print(line,flush=True)
 assert r.returncode==0
 assert any(f'{n} frames' in q and 'HANDS: loaded' in q for q in lines)
 assert any(f'through {n/60:.4f}' in q and 'HANDS: played' in q for q in lines)
 assert any('LogExit: Exiting.' in q for q in lines)
 return dict(seconds=n/60,elapsed=time.time()-s,frames=n,exe=sha(exe),clip=sha(track),messages=lines)
if __name__=='__main__':
 stats={}
 for k,n in [('Arcade',10800),('Lab',7200)]:
  stats[k]=verify_player(k,n)
  (Q/'Running.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf8')
 print('PLAYBACK PASS',flush=True)