"""One-off UI03 input staging. Either take new RGB or pair the exact UI02 source for A/B measurement."""
import sys,json,time,shutil,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'UI02'))
from pipeline import digest,save,LAB,identify,read

def prepare(path, baseline=False):
    original=Path(path).resolve(strict=True)
    if baseline:
        prior=original
        before=read(prior/'task.json')
        original=prior/('input'+before['ext'])
    task=dict(mode='body',id=uuid.uuid4().hex,name=before['name'] if baseline else original.name,
              ext=original.suffix.lower(),created=time.time(),status='processing',review=True,
              progress=0,message='识别原始素材',route='MMR',ab=baseline)
    base=LAB/'Results/UI03'/task['id']
    base.mkdir(parents=True)
    print('TASK',base,flush=True)
    save(base/'task.json',task)
    video=base/('input'+task['ext'])
    shutil.copy2(original,video)
    raw=digest(original)
    assert digest(video)==raw
    save(base/'source.json',dict(name=task['name'],sha256=raw,mode='body',reuse=baseline))
    if baseline:
        assert raw==read(prior/'source.json')['sha256']
        dest=base/'Solve/input'
        dest.mkdir(parents=True)
        for name in ('input_seed0.fbx','input_seed0.npz','input_30fps.mp4','input_bbox.npz'):
            shutil.copy2(prior/'Solve/input'/name,dest/name)
        capture=dest/'input_seed0.npz'
        canonical=dest/'input_30fps.mp4'
        offset=read(prior/'Manny/complete.json')['sourceStart']
    else:
        capture,canonical,offset=identify(base,task,video)
    save(base/'capture.json',dict(sourceHash=raw,fbx=digest(capture.with_suffix('.fbx')),npz=digest(capture),
                                  video=str(canonical),offset=offset,reuse=baseline))
    print('CAPTURE_COMPLETE',base,flush=True)
if __name__=='__main__':
    prepare(sys.argv[1],'--paired' in sys.argv)
