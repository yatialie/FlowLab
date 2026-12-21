"""Check the local UE launchers using regular game time without recording flags."""
from dual import *
def test(k):
 args=command(T/(k+'-Dual.src'),0,1920,False)
 assert sp.list2cmdline([str(x)for x in args]+['-LoopReel']) in (D/('UE-'+k+'.cmd')).read_text('ascii')
 meta=load(I/(k+'.json'));n=meta['frames']
 log=L/'Logs'/('normal-'+k+'.ue.log')
 now=time.monotonic();run(args+['-AutoCheck','-unattended','-RenderOffscreen','-ExecCmds=t.MaxFPS 60','-abslog='+str(log)],UE.parent,timeout=180)
 lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 facts=[x for x in lines if any(t in x for t in ('RELOAD SOURCE','HANDS: played','LogExit: Exiting.'))]
 print(k,facts,flush=True)
 assert any(f'frames={n} 'in x and 'native=1 item=0'in x for x in facts)
 assert any('through %.4f'%(n/60) in x for x in facts)and any('LogExit: Exiting.'in x for x in facts)
 return dict(clip=k,record=facts,elapsedWithStartup=time.monotonic()-now,source=sha(T/(k+'-Dual.src')))
if __name__=='__main__':save(E/'normal-play.json',[test(k)for k in M])
