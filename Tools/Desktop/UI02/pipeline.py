"""UI02 worker. Begin with one private copy of the source movie, end with a saved UE animation and export."""
import json
import os
import re
import subprocess as sp
import sys
import time
from pathlib import Path
import numpy as np
from stream import LAB, ROOT, PROJECT, TOOL, EDITOR, digest, read, save, pack

HERE=Path(__file__).resolve().parent
PY=LAB/'FlowHMR/runtime/python.exe'
COMMON=['-nop4','-unattended','-NoSplash','-NoScreenMessages','-NoLiveCoding','-NoSaveConfig','-NoErrorReport',
        '-NoPythonPipInstall','-nosound','-ModelContextProtocolPort=8996']
NO_WINDOW=sp.CREATE_NO_WINDOW
ENV={**os.environ,'HF_HOME':str(LAB/'FlowHMR/.cache/huggingface'),'TORCH_HOME':str(LAB/'FlowHMR/.cache/torch'),
     'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','FLOWHMR_SAM_COMPILE':'0',
     'FLOWHMR_ATTENTION_BACKEND':'query_batched','FLOWHMR_ATTENTION_QUERY_CHUNK_SIZE':'256'}
def event(percent,message):
    print('UE_STEP',round(percent),message,flush=True)


def identify(folder,task,video):
    if task.get('solvedHand'):
        import shutil
        key=task['solvedHand']
        if task.get('preset')!='lidar' or task['mode']!='hands' or not re.fullmatch('[0-9a-f]{32}',key):
            raise ValueError('无效的手机手部记录。')
        source=LAB/'Results/UI01'/key/'Run'
        if source.resolve().parent.parent!=(LAB/'Results/UI01').resolve():
            raise ValueError('手部记录目录无效。')
        event(28,'检查原始 ZIP 与已识别的手部动作')
        if read(source/'input.json')['hash']!=digest(video):
            raise ValueError('原始 ZIP 已变化，请重新识别后再生成动画。')
        if task.get('paired'):
            if read(source/'input.json').get('secondaryHash')!=digest(folder/('secondary'+task['auxExt'])):
                raise ValueError('副机视频已变化，请重新识别。')
        run=folder/'Run'
        (run/'Export').mkdir(parents=True)
        files=['constant.mp4','Export/Performance.ahp','Export/Hands.npz','Export/RigTargets.npz','Export/summary.json']
        if task.get('paired'):
            files+=['Export/Pair.json','Export/PairFrames.csv','Export/Primary.npz']
        for item in files:
            src=source/item
            if not src.resolve().is_relative_to(source.resolve()) or not src.is_file():
                raise ValueError('历史结果不完整，请重新识别。')
            shutil.copy2(src,run/item)
        save(run/'input.json',dict(read(source/'input.json'),prepared=str(run/'constant.mp4')))
        return run/'Export',run/'constant.mp4',0
    if task['mode']=='hands':
        launch=[PY,'-B','-u',HERE.parent/'UI01/worker.py',folder]
        cwd=LAB/'Hands/AutoHands8'
    else:
        launch=[PY,'-B','-u',HERE/'body_capture.py',video,folder/'Solve']
        cwd=LAB/'FlowHMR'
    event(2,'正在载入本地识别模型')
    failure=None
    with sp.Popen(launch,cwd=cwd,env=ENV,creationflags=NO_WINDOW,stdout=sp.PIPE,stderr=sp.STDOUT,
                  encoding='utf-8',errors='replace') as p:
        for line in p.stdout:
            print(line.rstrip(),flush=True)
            if line.startswith('LIDAR_ERROR '):
                failure=line[12:].strip()
            if line.startswith('@@ '):
                _,progress,title=line.strip().split(' ',2)
                event(2+57*float(progress),title)
    if p.returncode:raise RuntimeError(failure or '视频识别未完成，详见任务日志')
    if task['mode']=='hands':
        run=next((folder/'UserRuns').glob('Near-*')) if task['preset']=='near' else folder/'Run'
        assert read(run/'input.json')['hash']==digest(video)
        return run/'Export', Path(read(run/'input.json')['prepared']),0
    run=folder/'Solve/input'
    with np.load(run/'input_bbox.npz',allow_pickle=False) as bbox:
        start=int(bbox['start_end'][0])
    canonical=run/'input_30fps.mp4'
    return run/'input_seed0.npz',canonical if canonical.is_file() else video,start


def ue_call(args,log,env,timeout):
    with log.with_suffix('.console').open('wb') as out:
        result=sp.run([str(a) for a in args+COMMON+['-abslog='+str(log)]],cwd=ROOT,env=env,creationflags=NO_WINDOW,
                      stdin=sp.DEVNULL,stdout=out,stderr=sp.STDOUT,timeout=timeout)
    if result.returncode or not log.is_file():
        raise RuntimeError('UE 进程未完成，请查看 '+log.name)
    return log.read_text(encoding='utf-8-sig',errors='replace')


def bake(out,spec):
    mmr=spec.get('route')=='MMR'
    event(70 if mmr else 62,'UE 5.9 正在导入 Blender 动画' if mmr else 'UE 5.9 正在导入动作')
    log=ue_call([TOOL,PROJECT,'-run=pythonscript','-script='+str(HERE/'ue_bake.py'),'-nullrhi'],
                out/'bake.log',{**ENV,'FLOW_BAKE_DIR':str(out)},max(480,spec['frames']*.2))
    pattern=r'FLOW_MMR_IMPORT keys=(\d+) bones=(\d+)' if mmr else r'FLOWBAKE keys=(\d+) bones=(\d+) tracked=(\d+) reach_clamped=(\d+)'
    match=re.search(pattern,log)
    if not match or 'FLOWBRIDGE_DONE' not in log:
        raise RuntimeError('UE 未完成重定向或 FBX 导出')
    meta=read(out/'bake.json')
    anim=ROOT/'Content'/(meta['asset'].removeprefix('/Game/')+'.uasset')
    level=ROOT/'Content'/(meta['level'].removeprefix('/Game/')+'.umap')
    fbx=out/meta['fbx']
    assert anim.is_file() and level.is_file() and fbx.is_file() and spec['frames']==int(match[1])
    with fbx.open('rb') as f:
        assert f.read(18).startswith(b'Kaydara FBX Binary')
    meta.update(uasset=str(anim),mapFile=str(level),assetHash=digest(anim),fbxHash=digest(fbx),
                tracked=0 if mmr else int(match[3]),reachClamped=0 if mmr else int(match[4]),bones=int(match[2]))
    save(out/'assets.json',meta)
    event(77,'Manny 动画、关卡和 UE 导出 FBX 已保存')
    return meta


def record(out,spec,meta):
    event(79,'正在独立 UE 游戏中回放动画资产')
    images=out/'Frames'
    n=spec['frames']
    log=ue_call([EDITOR,PROJECT,meta['level'],'-game','-FlowCapture='+str(images),'-BENCHMARK',
                 '-FPS='+str(spec['fps']),'-BENCHMARKSECONDS='+str(max(600,n*2)),'-RenderOffscreen',
                 '-ForceRes','-ResX=1920','-ResY=1080','-windowed','-NoTextureStreaming'],
                out/'play.log',ENV,max(500,n*1.4))
    if not re.search(r'FLOWPLAY '+re.escape(meta['asset'])+r'\.[^ ]+ keys='+str(n)+r' ',log):
        raise RuntimeError('实机关卡未加载目标动画')
    if len(list(images.glob('*.jpg')))!=n:
        raise RuntimeError('实机回放帧数不完整')
    a,b=(np.loadtxt(p,delimiter=',') for p in (out/'editor.csv',images/'runtime.csv'))
    assert a.shape==b.shape==(n,50) and np.isfinite(a).all() and np.isfinite(b).all()
    assert np.array_equal(b[:,0],np.arange(n)) and np.array_equal(a[:,0],b[:,0])
    a=a[:,1:].reshape(n,7,7);b=b[:,1:].reshape(n,7,7)
    ok=np.ones((n,7),bool)
    if spec['mode']=='hands':
        mask=np.fromfile(out/'input.flm',dtype='<f4',offset=20).reshape(n,2,68)[:,:,0]>0
        ok[:,1:3]=mask;ok[:,3:5]=mask
    delta=np.linalg.norm(a[...,:3]-b[...,:3],axis=-1)[ok]*10
    av=a[...,3:][ok];bv=b[...,3:][ok]
    cos=np.abs((av*bv).sum(-1))/(np.linalg.norm(av,axis=-1)*np.linalg.norm(bv,axis=-1))
    degrees=np.rad2deg(2*np.arccos(cos.clip(-1,1)))
    stats=dict(runtimeFrames=n,transforms=int(ok.sum()),medianMm=float(np.median(delta)),peakMm=float(delta.max()),
               peakDegrees=float(degrees.max()),engineErrors=sum('Error: ' in x for x in log.splitlines()))
    save(out/'readback.json',stats)
    if stats['peakMm']>5 or stats['peakDegrees']>2:
        raise RuntimeError('实机关节与编辑器姿势偏差过大，请查看 readback.json')
    return stats


def compare(out,spec,source,offset,solved=None):
    import cv2
    event(91,'正在合成原片与 UE 实机对比')
    fps='%d/%d'%tuple(spec['rate'])
    n=spec['frames']
    dest=out/'Compare.mp4'
    label='手部' if spec['mode']=='hands' else '全身'
    extra=[]
    display=''
    if spec['mode']=='hands' and solved:
        import runpy
        badge=runpy.run_path(str(LAB/'Hands/AutoHands8/Tools/badges.py'))
        badge['status'](solved/'Hands.npz',n,spec['fps'],out/'Evidence.mp4',80)
        extra=['-threads','1','-i',str(out/'Evidence.mp4')]
        display='[review];[review][2:v]overlay=2910:10:repeatlast=1,'
    font=r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc':fontsize=31:fontcolor=0xe4f1fa"
    graph=(f"[0:v]fps={fps},trim=start_frame={offset}:end_frame={offset+n},setpts=PTS-STARTPTS,"
           "scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,"
           "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x101820,setsar=1[a];"
           "[1:v]setpts=PTS-STARTPTS,scale=1920:1080,setsar=1[b];"
           "[a][b]hstack=shortest=1,pad=3840:1160:0:80:color=0x101820,"
           f"{font}:x=42:y=23:text='原始视频    /    {label}动捕',"
           f"{font}:x=1962:y=23:text='UE 5.9    /    Manny  重定向动画',"
           f"{font}:x=3500:y=23:text='F %{{n}}   /   {n-1}'"+(display if display else ',')+"format=yuv420p[v]")
    sp.run(['ffmpeg','-nostdin','-loglevel','error','-threads','2','-i',str(source),
            '-framerate',fps,'-threads','2','-i',str(out/'Frames/%06d.jpg'),*extra,'-filter_complex_threads','3',
            '-filter_complex',graph,'-map','[v]','-an','-frames:v',str(n),'-c:v','libx264','-threads','5',
            '-crf','16','-preset','veryfast','-g','30','-movflags','+faststart',str(dest)],
            creationflags=NO_WINDOW,check=True)
    event(97,'正在核对视频帧、画面和动画回读')
    cap=cv2.VideoCapture(str(dest))
    i=0; means=[]; differences=[]; previous=None
    while True:
        ok,image=cap.read()
        if not ok:break
        right=cv2.resize(image[80:,1920:],(320,180),interpolation=cv2.INTER_AREA)
        means.append(float(right.mean()))
        if previous is not None:differences.append(float(cv2.absdiff(previous,right).mean()))
        previous=right
        i+=1
    cap.release()
    if i!=n or min(means)<3 or max(differences)<.01:
        raise RuntimeError('回放视频不完整或没有可见运动')
    return dict(videoFrames=i,firstSourceFrame=offset,videoHash=digest(dest),minBrightness=min(means),
                maxFrameChange=max(differences))


def main(folder):
    start=time.time()
    task=read(folder/'task.json')
    video=folder/('input'+task['ext'])
    out=folder/'Manny'
    if out.exists():raise FileExistsError('请使用新任务，已有结果不会覆盖')
    if not PROJECT.is_file() or not TOOL.is_file():raise FileNotFoundError('缺少 UE 5.9 或 FlowBridge 工程')
    if not (ROOT/'Binaries/Win64/UnrealEditor-FlowBridge.dll').is_file():raise RuntimeError('需要编译 FlowBridgeEditor')
    initial=digest(video)
    extra=folder/('secondary'+task['auxExt']) if task.get('paired') else None
    second=digest(extra) if extra else None
    save(folder/'source.json',dict(name=task['name'],sha256=initial,mode=task['mode'],reuse=bool(task.get('solvedHand'))))
    solved,prepared,offset=identify(folder,task,video)
    if task['mode']=='body' and task.get('route')=='MMR':
        sys.path.insert(0,str(HERE.parent/'UI03'))
        from conversion import convert
        convert(folder,task,solved,prepared,offset,initial,start)
        return
    event(60,'识别完成，正在整理原始关节')
    spec=pack(out,solved,task['mode'],task['id'])
    meta=bake(out,spec)
    if task['review']:
        meta.update(record(out,spec,meta))
        meta.update(compare(out,spec,prepared,offset,solved))
    if digest(video)!=initial:raise ValueError('原始视频发生变化')
    if extra:
        if digest(extra)!=second:raise ValueError('副机视频发生变化')
        meta.update(secondaryHash=second,pair=read(solved/'Pair.json'))
    meta.update(inputHash=initial,totalSeconds=time.time()-start,sourceStart=offset,review=task['review'],
                mode=task['mode'],fps=spec['fps'],reuse=bool(task.get('solvedHand')))
    save(out/'complete.json',meta)
    print('UE_DONE',meta['asset'],flush=True)


if __name__=='__main__':
    try:main(Path(sys.argv[1]).resolve(strict=True))
    except Exception as exc:
        print('UE_FAILED',str(exc)[:250],flush=True)
        raise
