"""Official FlowHMR offline run. Use --reuse only for the three hash-matched local fixtures."""
from pathlib import Path
import os,sys,hashlib,json,time,shutil,argparse
L=Path('C:/FlowLab');D=L/'Official'
root=L/'FlowHMR'
os.chdir(root);sys.path.insert(0,str(root))
parser=argparse.ArgumentParser()
parser.add_argument('--body',choices=['female','male','neutral'],default=None)
parser.add_argument('--reuse',action='store_true')
parser.add_argument('video',nargs='+')
args=parser.parse_args()
from flowhmr.runtime_environments import RUNTIME
from flowhmr import model_files as mf,model_integrity as mi
RUNTIME.configure_process()
assert RUNTIME.summary()['ready'],RUNTIME.summary()
import torch,numpy as np
from flowhmr.pipeline.v2m_inference import V2MInferenceEngine
from flowhmr.core.bodymodels.smplh_data import validated_smplh_reference,load_smplh_data
from flowhmr.utils.runtime_hamer import hamer_available
from flowhmr.utils.runtime_video_processing import VideoProcessor
assert hamer_available('cuda')
ck,cfg=mf.flowhmr_paths()
paths=[ck,cfg,mf.resolve_model(mf.YOLOX),*mf.sam3d_paths(),mf.resolve_model(mf.JOINT_REGRESSOR),*map(mf.resolve_model,mf.HAMER_FILES)]
for p in paths:assert mf.file_present(p),p
assert not mi.unverified_torch_weights(paths)
ref,body=validated_smplh_reference(args.body)
assert ref in ('female','male','neutral')
print('BODY',ref,body,'GPU',torch.cuda.get_device_name(0),flush=True)
factory=V2MInferenceEngine.build
engine=factory(ckpt=str(ck),model_cfg_path=str(cfg),device='cuda',validation_steps=20,postprocess=True,smpl_model_path=str(body),body_reference=ref)

for file in args.video:
 v=Path(file).resolve(strict=True)
 with v.open('rb') as h:
  digest=hashlib.sha256()
  for buf in iter(lambda:h.read(1<<20),b''):digest.update(buf)
 sha=digest.hexdigest()
 outdir=D/'Takes'/ref/sha[:12]
 out=outdir/v.stem;out.mkdir(exist_ok=True,parents=True)
 if args.reuse:
  cache=L/'Takes'/'Lab52'/sha[:12]/v.stem
  saved=json.loads((cache/'capture.json').read_text())
  assert saved['sha256']==sha
  for s in ('_30fps.mp4','_bbox.npz','_static_camera.npz','_sam3d_feat_static.pt','_sam3d_feat_static.pt.batch.json','_sam3d_feat_static.pt.hands.npy','_sam3d_feat_static.pt.observations.npz'):
   f=cache/(v.stem+s)
   shutil.copyfile(f,out/f.name)
 details={}
 def record(d):
  for k in ['sam_batch','hamer_report','hand_stabilizer','hand_skip_report']:
   if k in d:details[k]=d[k]
 start=time.monotonic()
 engine.postprocess.configure(None,preset='normal',sole_fit_strength=.6)
 print('START',v,sha)
 engine.process_video(str(v),str(outdir),seed=0,cfg_scale=1.,static_camera=True,sam_chunk_size=3,smoothing_frames=.12,hamer=True,hamer_stride=1,hand_smooth_strength=15.,hand_smooth_preset='auto',details_callback=record,progress_callback=lambda s,n,t:print(str(s),n,t))
 p=out/(v.stem+'_seed0.npz');raw=out/(v.stem+'_seed0_origin.npz')
 with np.load(p,allow_pickle=False) as a,np.load(raw,allow_pickle=False) as b:
  poses=a['poses'].reshape(-1,52,3)
  assert np.isfinite(poses).all() and np.isfinite(a['trans']).all()
  diffs=np.max(np.abs(poses[:,22:]-b['poses'].reshape(-1,52,3)[:,22:]),axis=(1,2))
  report=dict(source=str(v),sha256=sha,body=ref,frames=len(poses),fps=30,output=str(p),seconds=round(time.monotonic()-start,2),reuse=args.reuse,changed_finger_frames=int(np.sum(diffs>1e-5)),**details)
 assert p.with_suffix('.fbx').stat().st_size>10000 and report['changed_finger_frames']>0 and details['hamer_report']['frames']==len(poses)
 (out/'capture.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf8')
 print('DONE',p,details['hamer_report'],report['changed_finger_frames'])


