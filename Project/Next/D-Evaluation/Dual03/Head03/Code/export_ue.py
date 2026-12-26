"""R3 delivery streams with sample times stored separately; no reordering or gap removal."""
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from bind import rebind
from joints_eval import joints
def export(k):
 folder=D/'Cases'/k
 meta=load(folder/'tracked.json');d=np.load(folder/'tracked.npz')
 seq=rebind(k,'Stable');n,names=stream_header(seq)
 assert n==meta['n'] and meta['source']==sha(folder/'tracked.npz')
 shot=capture(k+'-Stable',seq,None,0,1920,False,load(I/(k+'.json'))['estimatedHFOV']['A'])
 y=joints(shot/'poses.bin',names)[0]
 z=d['camera_m']*100;v=d['valid']
 diff=10*np.linalg.norm(z[v]-y[v],axis=-1)
 print(k,n,'peak',diff.max(),flush=True)
 assert diff.max()<.02
 save(E/(k+'-stable-ue.json'),dict(peak=float(diff.max()),n=n,track=sha(seq),poses=sha(shot/'poses.bin'),receipt=sha(shot/'verified.json'),source=meta['source']))
if __name__=='__main__':
 for k in sys.argv[1:]:export(k)

