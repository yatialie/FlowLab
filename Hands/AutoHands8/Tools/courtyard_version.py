"""Preserve the first blind run and publish a new, fully automatic software run separately."""
from courtyard_delivery import *
ref=E/'Initial';src81=D/'Cases/Courtyard';dest=D/'Cases/Foreground'
def backup():
 if (ref/'locked.json').exists():return
 ref.mkdir(exist_ok=True)
 for f in ('Assessment.json','counts.csv','positions.csv','audit.json','scenes-tracking.json','surface.json'):copy(E/f,ref/f)
 for f in ('Courtyard-blender.json','Courtyard-run.json','Courtyard-config.json'):copy(Q/f,ref/f)
 meta=read(ref/'Courtyard-run.json');assert sha(src81/'Courtyard.ahp')==meta['stream']
 writecmd(src81/'Play.cmd',r'start "" "%~dp0..\..\Windows\NightShift.exe" -game -Take="%~dp0Courtyard.ahp" -Info -LoopReel -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages')
 store(ref/'locked.json',dict(when=stamp(),files={f.name:sha(f)for f in ref.iterdir()if f.is_file()},case={f.name:sha(f)for f in src81.iterdir()if f.is_file()}))
 print('PRESERVED',meta['stream'])
def promote():
 backup();prior=read(ref/'locked.json')
 assert all(sha(src81/f)==digest for f,digest in prior['case'].items())
 w=root/'Near';x=w/'Export'
 assert (x/'Courtyard.blend').is_file()and (x/'Courtyard.fbx').is_file()
 d=read(x/'field-decisions.json');assert d['algorithm']==sha(R/'Tools/egofield82.py')
 assert sha(w/'fusion.npz')==read(w/'presence.json')['solverInput']
 assert np.array_equal(np.load(w/'delivery.npz')['valid'][:,::-1],np.load(x/'Hands.npz')['valid'])
 assert (np.load(x/'Hands.npz')['valid'].sum()==d['active'])
 for f in x.iterdir():
  if f.is_file():copy(f,dest/f.name)
 info=dict(time=stamp(),config=sha(Q/'Courtyard-config.json'),work=w.name,stream=sha(dest/'Courtyard.ahp'),rgb=sha(src),poses=sha(w/'delivery.npz'),observations=sha(root/'observations.npz'),hands=sha(dest/'Hands.npz'),previous=read(ref/'Courtyard-run.json')['stream'],algorithm={x:sha(R/'Tools'/(x+'.py'))for x in ('association8','palm82','damping8','egofield82','solve82')},rule='General foreground/depth gate and confirmation of short supported tracks, camera-only. Additional pass AFTER inspecting baseline. Same full uncut RGB. No manual pose keys.')
 assert info['observations']==read(ref/'Courtyard-run.json')['observations']
 assert info['rgb']==read(ref/'Courtyard-run.json')['rgb']
 store(Q/'Courtyard-field.json',info)
 writecmd(D/'03_OpenFBX.cmd','call "'+str(R/'OpenFBX.cmd')+r'" "%~dp0Cases\Foreground\Courtyard.fbx"')
 print('FIELD READY',info,flush=True)
if __name__=='__main__':
 for op in sys.argv[1:]:dict(backup=backup,select=promote)[op]()
