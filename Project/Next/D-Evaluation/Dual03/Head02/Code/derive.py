"""Derive the retargeting and readback harness from Head01; isolated output locations."""
from dual import *
BASECODE=S.parents[1]/'Head01/Code'
def prior(p):return (BASECODE/p).read_text('utf8')
def emit(p,s):(S/p).write_text(s,encoding='utf8')
s=prior('hands.py')
s=s.replace('the four hand controls','marker-free controls').replace(' extract(k,cam)\n','')
s=s.replace("inputs},","inputs},")
s=s.replace("spec=dict(solution=sha(p),observations={tag:sha(J/(k+'-'+tag)/'rays.npz')for tag in inputs},", """spec=dict(solution=sha(p),observations={tag:sha(J/(k+('Solo' if mode=='Solo' else '')+'-'+tag)/'rays.npz')for tag in inputs},""")
s=s.replace('def solve(k):',"""def solve(k):
 solo=local(k+'Solo','A')
 soloResult=output(k,'Solo',fit([solo]),'A',None)""").replace("records={'A':","records={'Solo':soloResult,'A':")
a=s.index(" f=E/f'");b=s.index(" records['B']",a)
s=s[:a]+""" f=J/k/'metric.npz'
 cfg=load(J/k/'scale.json')
 assert cfg['metric']==sha(f) and cfg['accepted']
 cal=dict(np.load(f));h=cal['h']
 valid=np.isfinite(h[:,0,0])
 idx=cal['Bindex'].clip(0,len(h)-1)
 # All timelines are expressed in A sampling times. The lag is image-estimated.
 for name in ('x','obs','q','weights','rays','uv','center'):b[name]=b[name][idx]
 r=only.copy()
 r['xyz']=transform_b(dict(b,x=only['xyz'][idx]),h)[0]['x']
 r['valid']=only['valid'][idx]&valid[:,None]
 r['direct']=only['direct'][:,idx]&valid[None,:,None]
 first=h[np.flatnonzero(valid)[0]]
 static=np.repeat(first[None],len(h),axis=0);static[~valid]=np.nan
 cam={'static':static,'hybrid':h}
"""+s[b:]
s=s.replace("sys.argv[1:]or SCENES[1:]","sys.argv[1:] or ('Room','Other','Fast')")
emit('hands.py',s)
s=prior('play.py').replace("METHODS=('A','B','Static','Dynamic')","METHODS=('Solo','A','B','Static','Dynamic')\nCLIPS=('Room','Other','Fast')").replace("for k in SCENES[1:]:","for k in CLIPS:")
s=s.replace("if method=='A':","if method in ('A','Solo'):").replace("sha(E/(k+'-3840-calibration.npz'))","sha(J/k/'metric.npz')")
# Replay groups at their estimated lens width; no camera truth is passed through to the player.
s=s.replace('def create():','def create(clip):').replace('for k in CLIPS:','for k in [clip]:')
s=s.replace("T/'Replays.src'","T/(clip+'-Replays.src')").replace("E/'replay-lock.json'","E/(clip+'-replay-lock.json')").replace("E/'replayed.json'","E/(clip+'-replayed.json')")
s=s.replace('def play():','def play(clip):').replace('track,plan=create()','track,plan=create(clip)').replace("capture('Replays',track,None,0,1920,False)","capture(clip+'-Replays',track,None,0,1920,False,load(I/(clip+'.json'))['estimatedHFOV']['A'])")
s=s.replace("if __name__=='__main__':play()","if __name__=='__main__':\n for clip in sys.argv[1:] or CLIPS:play(clip)")
emit('play.py',s)
s=prior('hand_score.py').replace('from evaluate import get,metrics','from judge import stats as metrics,tests').replace('from track import intervals','''def get(k):
 return {'status':np.isfinite(np.load(J/k/'metric.npz')['h'][:,0,0]).astype(int)}''')
s=s.replace("stream_header(T/(k+'.src'))","stream_header(T/(tests[k][2]+'.src'))")
s=s.replace("source=k if k in M else 'Rifle'","source='Pistol' if k=='Other' else 'Rifle'").replace("k=='Turn'","k=='Fast'")
s=s.replace("np.radians(55)","np.radians(load(B/(k+'-'+cam)/'verified.json')['cfg']['fov']/2)")
s=s.replace("load(E/'replayed.json')","load(E/(k+'-replayed.json'))")
s=s.replace("if mode!='A'","if mode not in ('Solo','A')").replace("clips=SCENES[1:]","clips=CLIPS").replace("group=clips if k=='all'else M","group=clips if k=='all'else CLIPS[:2]")
s=s.replace("['A','Static','B']","['Solo','A','Static','B']")
emit('hand_score.py',s)

