"""Raw single-person video via FlowHMR's installed video engine. No reuse flag or shared job cache."""
import os
import sys
from pathlib import Path

lab=Path(__file__).resolve().parents[3]
root=lab/'FlowHMR'
os.chdir(root)
sys.path.insert(0,str(root))

def run(video,output):
    from flowhmr.runtime_environments import RUNTIME
    RUNTIME.configure_process()
    from flowhmr import model_files as mf, model_integrity as mi
    from flowhmr.pipeline.v2m_inference import V2MInferenceEngine
    from flowhmr.core.bodymodels.smplh_data import validated_smplh_reference
    from flowhmr.utils.runtime_hamer import hamer_available
    import torch
    if not RUNTIME.summary()['ready'] or not torch.cuda.is_available():
        raise RuntimeError('全身流程需要本机 FlowHMR CUDA 环境')
    if not hamer_available('cuda'):
        raise RuntimeError('HaMeR 运行环境不可用')
    ck,cfg=mf.flowhmr_paths()
    paths=[ck,cfg,mf.resolve_model(mf.YOLOX),*mf.sam3d_paths(),mf.resolve_model(mf.JOINT_REGRESSOR),*map(mf.resolve_model,mf.HAMER_FILES)]
    if not all(mf.file_present(p) for p in paths) or mi.unverified_torch_weights(paths):
        raise RuntimeError('全身模型文件检查失败')
    ref,body=validated_smplh_reference('male')
    engine=V2MInferenceEngine.build(ckpt=str(ck),model_cfg_path=str(cfg),device='cuda',validation_steps=20,
                                     postprocess=True,smpl_model_path=str(body),body_reference=ref)
    engine.postprocess.configure(None,preset='normal',sole_fit_strength=.6)
    def progress(stage,percent,description):
        labels={'preprocess':(4,8,'视频预处理'),'detection':(8,20,'自动选择主体'),'camera':(20,23,'固定机位'),
                'sam_extract':(23,65,'提取人体特征'),'feature_extract':(23,65,'提取人体特征'),
                'generation':(65,83,'全身动作求解'),'hamer':(83,100,'手部精修')}
        start,end,title=labels.get(getattr(stage,'value',stage),(4,8,'准备模型'))
        value=(start+(end-start)*float(percent)/100)/100
        print(f'@@ {value:.3f} {title}',flush=True)
    engine.process_video(str(video),str(output),seed=0,cfg_scale=1.,static_camera=True,sam_chunk_size=3,
                         smoothing_frames=.12,hamer=True,hamer_stride=1,hand_smooth_strength=15.,
                         hand_smooth_preset='auto',progress_callback=progress)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
