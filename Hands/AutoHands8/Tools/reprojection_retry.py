"""Only for the self-consistency test. Run the full desktop worker with automatic camera fallback.
Previously, the stripped-down benchmark driver stopped during OpenCV feature matching, before detection.
"""
from synthetic_ue import D,OUT,Q,sha,load,tracks,measure,now,R
from pipeline import process
import os,json,numpy as np,sys
def run():
 root=D/'Run';os.environ['AUTO_DEVICE']='cpu'
 spec=load(Q/'reprojection_lock.json');assert tracks()==spec['pipeline']
 assert sha(OUT)==load(Q/'reprojection_input.json')['video']
 assert not root.exists() or not any(root.iterdir())
 job=dict(created=now(),input=sha(OUT),reason='OpenCV degeneracy in two-view matching before the first hand detection. Use standard desktop automatic camera fallback.',extra={n:sha(R/'Tools'/n)for n in ['pipeline.py','reprojection_retry.py','stages.py']})
 (Q/'reprojection_retry.json').write_text(json.dumps(job,indent=2))
 folder=process(OUT,quality='full',fov=None,with_blender=False,fbx=False,make_video=False,work=root)
 q=dict(np.load(folder/'Hands.npz'))
 path=root/'Selected'/('Tracked' if q['optical'].any() else 'Playback')
 assert tracks()==spec['pipeline']
 for n,digest in job['extra'].items():assert sha(R/'Tools'/n)==digest
 (Q/'reprojection_end.json').write_text(json.dumps(dict(end=now(),stream=sha(path/'fusion.npz'),rig=sha(path/'delivery.npz'),leaf=path.name,worker='pipeline.process',camera=load(root/'optics.json')['method']),indent=2))
 print('SOLVED WITHOUT REFERENCE',flush=True)
if __name__=='__main__':
 run()
 measure()