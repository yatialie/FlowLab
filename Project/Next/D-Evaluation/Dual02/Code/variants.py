"""Keep all per-camera products isolated, including the generated versions of frozen Dual01 modules."""
from setup import *
def source(name):
 return (old/'Scripts'/(name+'.py')).read_text(encoding='utf8')
def emit(name,s):
 (S/(name+'.py')).write_text(s,encoding='utf8')
s=source('dual').replace('Dual01','Dual02').replace("D=ROOT/'Deliveries/NightShift-Dual02'",'''V=int(os.getenv("VIEW","0"))
assert V in range(3)
keyV="B"+str(V)
POS=([50,0,100],[-50,0,100],[0,-50,100])[V]
D=ROOT/'Deliveries/NightShift-Dual02'/keyV''')
s=s.replace("J=L/'Jobs';B=L/'Render';Q=L/'QA';S=L/'Scripts';I=L/'Inputs';T=L/'Tracks';", """J=L/'Jobs'/keyV;B=L/'Render'/keyV;Q=L/'QA'/keyV;S=L/'Scripts';I=L/'Inputs'/keyV;T=L/'Tracks'/keyV;""")
s=s.replace("M=('Rifle'", """for path in (J,B,Q,I,T,E,C,D/'Cases',D/'Original'):path.mkdir(parents=True,exist_ok=True)
for file in ['lengths.json','neutral.json']:
 if not (Q/file).exists():shutil.copy2(L/'QA'/file,Q/file)
 assert (Q/file).read_bytes()==(L/'QA'/file).read_bytes()
M=('Rifle'""")
s=s.replace("log=L/'Logs'/(name+", "log=L/'Logs'/(keyV+name+").replace('DUAL01 CAMERA','DUAL02 CAMERA')
s=s.replace('[50,-100,0,0,135,0,HFOV] if mode==4 else','{4:[50,-100,0,0,135,0,HFOV],5:[-50,-100,0,0,45,0,HFOV],6:[0,-100,50,-45,90,0,HFOV]}[mode] if mode else')
s=s.replace('4,3840,True','4+V,3840,True').replace('centreBcm=[50,0,100]','centreBcm=POS').replace("L/'Logs'/(k+", "L/'Logs'/(keyV+k+")
emit('dual',s)
emit('evidence',source('evidence'))
emit('recover',source('recover').replace("'Single':'A','Dual':'AB'","'Single':'A','Dual':'AB','OnlyB':'B'"))
s=source('bind').replace("('Single','Dual')","('Single','OnlyB','Dual')").replace('main plus right-front','main plus '+ "'+keyV+'")
s=s.replace(" data=np.fromfile", " data=np.fromfile")
a=s.index(" case=BASE/");b=s.index(" goal=prediction",a)
s=s[:a]+' if mode=="OnlyB":\n  elbow=np.broadcast_to(np.array([[[-.5,.8,-.3],[.5,.8,-.3]]]),(len(active),2,3))\n else:\n'+''.join(' '+line+'\n' for line in s[a:b].splitlines())+s[b:]
emit('bind',s.replace("forearmOnly=sha(case","forearmOnly='fixed B display' if mode=='OnlyB' else sha(case"))
emit('play',source('play').replace('track,0,2560','track,0,1920'))
emit('audit_rays',source('audit_rays').replace('from dual import OLD,np','from dual import OLD,np,POS').replace('pos=np.array([50.,0.,100.])','pos=np.array(POS,dtype=float)'))
s=source('score').replace("MODES=('Mono','Single','Dual')","MODES=('Single','OnlyB','Dual')").replace("A=direct[0],B=direct[1]","A=direct[0] if mode!='OnlyB' else np.zeros_like(v),B=direct[0] if mode=='OnlyB' else direct[1]")
a=s.index(" assert results['All']['Mono']");b=s.index(" save(E/'scores.json'",a)
s=s[:a]+""" assert results['All']['Single']['allTips']['hits']==1013 and results['All']['Single']['occluded']['hits']==148 and results['All']['Single']['occluded']['n']==930
 if V==0:assert results['All']['Dual']['newLineOfSight']['n']==530
"""+s[b:]
emit('score',s)

