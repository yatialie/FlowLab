"""UI03: stock FlowHMR FBX -> installed MMR bridge in Blender -> native Manny AnimSequence."""
from pathlib import Path
import sys,os,time,json,subprocess as sp
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'UI02'))
from pipeline import event,read,save,LAB,ENV,NO_WINDOW,bake,record,digest

def blender(out,solved,key):
    event(60,'Blender 正在创建 Manny 控制骨架')
    binary=Path(os.environ.get('LOCALAPPDATA',''))/'BlenderPortable/blender-4.5.17-windows-x64/blender.exe'
    if not binary.is_file():
        binary=Path.home()/'AppData/Local/BlenderPortable/blender-4.5.17-windows-x64/blender.exe'
    if not binary.is_file():raise FileNotFoundError('缺少本机 Blender 4.5.17')
    src=solved.with_suffix('.fbx')
    if not src.is_file():raise FileNotFoundError('FlowHMR 还没有导出源动作 FBX')
    folder=out/'Blender'
    out.mkdir(parents=True,exist_ok=False)
    event(63,'FlowHMR 2 MMR 正在重定向、校准落脚点和逐帧烘焙')
    log=out/'blender.log'
    with log.open('wb') as stream:
        p=sp.run([str(binary),'-b','--factory-startup','-t','3','--python-exit-code','1','-P',str(HERE/'mmr_manny.py'),
                 '--',str(src),str(folder)],stdout=stream,stderr=sp.STDOUT,stdin=sp.DEVNULL,creationflags=NO_WINDOW,
                 env={**ENV,'BLENDER_USER_RESOURCES':str(LAB/'BlenderUser')},cwd=LAB)
    if p.returncode!=0 or not (folder/'mmr.json').exists():
        raise RuntimeError('Blender 插件重定向失败，请查看 Manny/blender.log')
    mmr=read(folder/'mmr.json')
    with np.load(solved,allow_pickle=False) as data:
        count=len(data['poses'])
    if (mmr['frames']!=count or mmr['sourceHash']!=digest(src) or
        mmr['fbxHash']!=digest(folder/'Manny.fbx') or not mmr['footLock'] or not mmr['ground']):
        raise ValueError('Blender 烘焙的帧数、源动作或接触校验未通过')
    name='Body_'+key[:12]
    spec=dict(name=name,mode='body',route='MMR',frames=count,fps=30.,rate=[30,1],aspect=16/9,
              base='/Game/FlowLab/Body/'+name,sourceMotion=digest(solved),blenderFBX=mmr['fbxHash'])
    save(out/'take.json',spec)
    event(68,'Manny 骨骼动画已烘焙，正在校验 FBX')
    return spec

def check_transfer(out,meta):
    f=read(out/'poses.json')
    with np.load(out/'Blender/retarget.npz',allow_pickle=False) as data:
        bones=data['bones'].tolist()
        xyz=data['xyz']*[100,-100,100]
    ue=np.asarray(f['frames'])[:,[f['keys'].index(k) for k in bones],:3]
    assert ue.shape==xyz.shape and np.isfinite(ue).all()
    mm=np.linalg.norm(ue-xyz,axis=2)*10
    stats={'frames':len(ue),'checkedJoints':bones,'maxMm':float(mm.max()),'meanMm':float(mm.mean()),
           'perJointMaxMm':dict(zip(bones,mm.max(0).tolist()))}
    save(out/'transfer.json',stats)
    print('BLENDER_TO_UE',stats,flush=True)
    if mm.max()>2.5:raise ValueError('Blender 和 UE 关节位置不一致，详见 transfer.json')
    meta['blenderToUEPeakMm']=stats['maxMm']

def convert(folder,task,solved,prepared,offset,initial,start):
    out=folder/'Manny'
    spec=blender(out,solved,task['id'])
    meta=bake(out,spec)
    check_transfer(out,meta)
    if task['review']:
        meta.update(record(out,spec,meta))
        from review import compare
        meta.update(compare(out,spec,prepared,offset,folder/('input'+task['ext'])))
    if digest(folder/('input'+task['ext']))!=initial:raise ValueError('输入视频被更改')
    meta.update(inputHash=initial,totalSeconds=time.time()-start,sourceStart=offset,review=task['review'],
                mode='body',fps=spec['fps'],reuse=bool(task.get('ab')),route='MMR',
                blender='Blender/Manny.blend',controlReport='Blender/mmr.json')
    save(out/'complete.json',meta)
    print('UE_DONE',meta['asset'],flush=True)
    return meta
