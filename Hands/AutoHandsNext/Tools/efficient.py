"""An FAH student supplies image_embeddings on every call. The unused teacher encoder 
must not take up VRAM while processing a long video. Keep upstream files unmodified."""
import os,gc
def release_duplicate(m,torch):
 est=m.method.est
 if os.environ.get('AUTOHANDS_ORIGINAL')=='1' or getattr(est,'student',None) is None:return 0
 teacher=getattr(est.model,'backbone',None)
 if teacher is None or not torch.cuda.is_available():return 0
 before=torch.cuda.memory_allocated()
 teacher.to('cpu')
 gc.collect()
 torch.cuda.empty_cache()
 diff=(before-torch.cuda.memory_allocated())/(1<<20)
 print('Teacher CPU, active parameters unchanged. Released MiB',round(diff),flush=True)
 return diff