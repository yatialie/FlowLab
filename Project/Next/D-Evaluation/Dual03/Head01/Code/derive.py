"""Reproduce the hand solver edits in the Head01 staging directory only."""
from dual import *
def base(name):return (PREV/'Scripts'/name).read_text(encoding='utf8')
def emit(name,text):(L/'Scripts'/name).write_text(text,encoding='utf8')
s=base('evidence.py').replace(' C0,R0=optics(cal,cam)',' C0,R0=np.zeros(3),np.eye(3)')
s=s[:s.index('def optics(')]+s[s.index('def appearance('):]
emit('evidence.py',s[:s.index("if __name__=='__main__'")])
s=base('recover.py')
s=s[:s.index('def solve(')]
s=s.replace("  H+=P;rhs+=P@r['center']","  H+=P;rhs+=np.einsum('nhij,nj->nhi',P,r['center'])")
s=s.replace("center=ft(r['center'])","center=ft(r['center'])[:,None,None,:]")
emit('recover.py',s)
s=base('bind.py')
s='"""Wrist-relative retargeting from the earlier hand solver. Forearm is a display-only direction."""\n'+s[s.index('from evidence import'):s.index('def lock()')]
s=s[:s.index(' if mode=="OnlyB":')]+''' elbow=np.broadcast_to(np.array([[[-.50,.80,-.30],[.50,.80,-.30]]]),(len(active),2,3))
'''+s[s.index(' goal=prediction'):]
s=s.replace("# The sleeve is visualization only. Its axis comes from the measured UE forearm.","# A constant forearm direction is used identically for all displays.").replace("forearmOnly='fixed B display' if mode=='OnlyB' else sha(case/'UE-pose.bin')","forearmOnly='fixed visualization'")
emit('bind.py',s)
s=base('score.py')
emit('joints_eval.py','from evidence import *\n'+s[s.index('def joints('):s.index('def local(')])
s=base('audit_rays.py').replace('from dual import OLD,np,POS','from dual import OLD,np')
emit('ray_eval.py',s[:s.index('def view(')])

