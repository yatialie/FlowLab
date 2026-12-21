import os,sys,time,hashlib,shutil,json,traceback
from pathlib import Path
L=Path('C:/FlowLab')
root=L/'FlowHMR'
os.chdir(root);sys.path.insert(0,str(root))
from flowhmr.runtime_environments import RUNTIME
from flowhmr import model_files as mf,model_integrity as mi
RUNTIME.configure_process()
assert RUNTIME.summary()['ready'],RUNTIME.summary()
import torch,numpy as np
from flowhmr.pipeline.v2m_inference import V2MInferenceEngine
from flowhmr.core.bodymodels.smplh_data import validated_smplh_reference,load_smplh_data
ck,cfg=mf.flowhmr_paths()
paths=[ck,cfg,mf.resolve_model(mf.YOLOX),*mf.sam3d_paths(),mf.resolve_model(mf.JOINT_REGRESSOR)]
for p in paths:assert mf.file_present(p),p
assert not mi.unverified_torch_weights(paths)
ref=mf.smplh_reference()
if ref:ref,body=validated_smplh_reference(ref)
else:ref,body='Lab52',L/'Rig/Lab52.npz'
load_smplh_data(body)
print('Body:',ref,body)
print('Device:',torch.cuda.get_device_name(0))
engine=V2MInferenceEngine.build(ckpt=str(ck),model_cfg_path=str(cfg),device='cuda',validation_steps=20,postprocess=True,smpl_model_path=str(body),body_reference=ref)
failed=[]
for file in sys.argv[1:]:
 try:
  v=Path(file).absolute()
  assert v.is_file(),v
  sha=hashlib.sha256(v.read_bytes()).hexdigest()
  outdir=L/'Takes'/ref/sha[:12]
  start=time.monotonic()
  torch.cuda.reset_peak_memory_stats()
  print('START',v,sha)
  out=Path(engine.process_video(str(v),str(outdir),seed=0,cfg_scale=1.,static_camera=True,sam_chunk_size=3,smoothing_frames=.12,progress_callback=lambda s,n,t:print(str(s),n,t)))
  p=out/(v.stem+'_seed0.npz')
  with np.load(p,allow_pickle=False) as a:
   assert np.isfinite(a['poses']).all() and np.isfinite(a['trans']).all()
   report=dict(source=str(v),sha256=sha,body=ref,frames=len(a['poses']),fps=30,output=str(p),seconds=round(time.monotonic()-start,2),peakGiB=round(torch.cuda.max_memory_allocated()/1024**3,3))
  assert p.with_suffix('.fbx').stat().st_size>10000
  (out/'capture.json').write_text(json.dumps(report,indent=2),encoding='utf8')
  print('DONE',report)
 except Exception:
  traceback.print_exc();failed.append(file)
if failed:sys.exit('Failed: '+str(failed))

