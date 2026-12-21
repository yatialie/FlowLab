"""Complete an isolated, verified staged capture, or resume a failed validation at the last saved step."""
import sys,time
from conversion import *
from pipeline import read

def run(folder, stage='all'):
    task=read(folder/'task.json')
    capture=read(folder/'capture.json')
    solved=folder/'Solve/input/input_seed0.npz'
    prepared=Path(capture['video'])
    video=folder/('input'+task['ext'])
    out=folder/'Manny'
    assert digest(solved)==capture['npz'] and digest(solved.with_suffix('.fbx'))==capture['fbx']
    assert digest(video)==capture['sourceHash']
    start=time.time()
    if stage=='all':
        spec=blender(out,solved,task['id'])
    else:spec=read(out/'take.json')
    if stage in ('all','bake'):meta=bake(out,spec)
    else:meta=read(out/'assets.json')
    check_transfer(out,meta)
    if stage!='review':meta.update(record(out,spec,meta))
    else:meta.update(read(out/'readback.json'))
    from review import compare
    meta.update(compare(out,spec,prepared,capture['offset'],video))
    meta.update(sourceStart=capture['offset'],inputHash=digest(video),mode='body',fps=30.,route='MMR',
                reuse=capture['reuse'],totalSeconds=time.time()-start,review=True,blender='Blender/Manny.blend')
    save(out/'complete.json',meta)
    task.update({k:meta[k] for k in ('asset','level','frames','bones','reachClamped','fbx')})
    task.update(status='done',message='UE 动画已生成',progress=100,fps=30.,video=True,staged=True)
    save(folder/'task.json',task)
    print('UE_DONE',meta['asset'],flush=True)
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),*sys.argv[2:])
