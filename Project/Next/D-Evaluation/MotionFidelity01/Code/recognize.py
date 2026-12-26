"""Run the installed models with separate jobs and no reference tracks in the model call."""
from library import *
import gc, traceback,time,shutil
from contextlib import redirect_stdout,redirect_stderr
sys.path.insert(0,str(LAB/'Tools/Desktop/UI02'))
from pipeline import ENV,identify
def body_engine():
    os.environ.update(ENV)
    root=LAB/'FlowHMR'
    os.chdir(root);sys.path.insert(0,str(root))
    from flowhmr.runtime_environments import RUNTIME
    RUNTIME.configure_process()
    from flowhmr import model_files as mf, model_integrity as mi
    from flowhmr.pipeline.v2m_inference import V2MInferenceEngine
    from flowhmr.core.bodymodels.smplh_data import validated_smplh_reference
    from flowhmr.utils.runtime_hamer import hamer_available
    import torch
    if not RUNTIME.summary()['ready'] or not torch.cuda.is_available() or not hamer_available('cuda'):
        raise RuntimeError('Missing runtime dependencies')
    ck,cfg=mf.flowhmr_paths()
    paths=[ck,cfg,mf.resolve_model(mf.YOLOX),*mf.sam3d_paths(),mf.resolve_model(mf.JOINT_REGRESSOR),*map(mf.resolve_model,mf.HAMER_FILES)]
    if not all(mf.file_present(p) for p in paths) or mi.unverified_torch_weights(paths):raise RuntimeError('Model validation failed')
    ref,body=validated_smplh_reference('male')
    engine=V2MInferenceEngine.build(ckpt=str(ck),model_cfg_path=str(cfg),device='cuda',validation_steps=20,
                                     postprocess=True,smpl_model_path=str(body),body_reference=ref)
    engine.postprocess.configure(None,preset='normal',sole_fit_strength=.6)
    return engine
def run(name,mode,subset):
    assert re.fullmatch(r'[A-Za-z0-9_-]{1,28}',name) and mode in ('body','hands')
    lib=ROOT/'Library'
    manifest=lib/'library.json'
    cases=[c for c in read(manifest)['cases'] if (c['view']=='body')==(mode=='body') and (not subset or c['id'] in subset)]
    assert cases and (not subset or set(subset)=={c['id'] for c in cases})
    run=ROOT/'Runs'/name
    run.mkdir(parents=True,exist_ok=True)
    assert not any((run/c['id']).exists() for c in cases),'Use a fresh run ID'
    print('START',mode,[c['id'] for c in cases],time.ctime(),flush=True)
    engine=body_engine() if mode=='body' else None
    for c in cases:
        code=c['id'];folder=run/code;folder.mkdir()
        video=folder/'input.mp4';shutil.copyfile(lib/code/'rgb.mp4',video)
        raw=sha(video)
        assert raw==c['proof']['rgb']
        print('BEGIN',code,time.ctime(),flush=True)
        start=time.time()
        task=dict(mode=mode,ext='.mp4',quality='full',movie=False,preset='near',fov=110 if mode=='hands' else None)
        save(folder/'task.json',task)
        meta=dict(inputHash=raw,library=sha(manifest),case=code,mode=mode,script=sha(Path(__file__)),reuse=False)
        with (folder/'recognition.log').open('w',encoding='utf8',buffering=1) as f,redirect_stdout(f),redirect_stderr(f):
            try:
                if mode=='body':
                    engine.process_video(str(video),str(folder/'Solve'),seed=0,cfg_scale=1.,static_camera=True,sam_chunk_size=3,
                        smoothing_frames=.12,hamer=True,hamer_stride=1,hand_smooth_strength=15.,hand_smooth_preset='auto',prepared_inputs=False)
                    motion=folder/'Solve/input/input_seed0.npz'
                    assert motion.with_suffix('.fbx').is_file()
                    with np.load(folder/'Solve/input/input_bbox.npz',allow_pickle=False) as d:offset=int(d['start_end'][0])
                    with np.load(motion,allow_pickle=False) as d:
                        frames=len(d['poses'])
                        assert np.isfinite(d['poses']).all() and np.isfinite(d['trans']).all()
                    meta['fbxHash']=sha(motion.with_suffix('.fbx'))
                else:
                    out,_,offset=identify(folder,task,video)
                    motion=out/'Hands.npz'
                    with np.load(motion,allow_pickle=False) as d:frames=len(d['valid'])
                    meta['rigHash']=sha(out/'RigTargets.npz')
                assert sha(video)==raw and frames>0
                meta.update(offset=offset,frames=frames,motion=motion.relative_to(folder).as_posix(),motionHash=sha(motion))
            except Exception as e:
                traceback.print_exc()
                meta.update(error=str(e)[:600])
        meta['elapsed']=round(time.time()-start,2)
        save(folder/'recognition.json',meta)
        print('END',code,meta.get('frames'),meta['elapsed'],meta.get('error','OK'),flush=True)
        if mode=='body':
            import torch
            gc.collect();torch.cuda.empty_cache()
    print('FINISHED',time.ctime(),flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],sys.argv[3:])

