"""Local entry points for replay, data integrity checks, and non-overwriting experiments."""
from library import *
import csv, tempfile, time
from score import run_score,LIB
from page import page
from film import compose
from verify import audit
LOCK=ROOT/'Audit/release.json'
def assets():
    # Freeze delivered inputs and results, omitting temporary caches and machine-specific logs.
    files=[LIB/'library.json',STAGE/'FlowBridge.uproject',STAGE/'Binaries/Win64/UnrealEditor-FlowBridge.dll',
           STAGE/'Config/DefaultEngine.ini',ROOT/'Runs/R01/Play/readback.json']
    files+=list((STAGE/'Source').rglob('*.cpp'))+list((STAGE/'Source').rglob('*.h'))+list((STAGE/'Sockets').glob('*.csv'))
    files+=list((ROOT/'Code').glob('*.*'))+list(ROOT.glob('*.cmd'))
    files+=list((ROOT/'Report').rglob('*.*'))
    for c in read(LIB/'library.json')['cases']:
        k=c['id'];job=ROOT/'Runs/R01'/k;out=job/'Manny'
        src=STAGE/'Content'/(c['asset'][6:]+'.uasset')
        if sha(src)!=c['assetHash']:raise ValueError('Source animation changed: '+k)
        files.append(src)
        files.extend(job/f for f in ['recognition.json','input.mp4','task.json'])
        files.extend(out/f for f in ['take.json','proof.json','editor.csv'])
        m=read(job/'recognition.json')
        files.append(job/m['motion'])
        info=read(out/'proof.json')
        files.extend([out/info['fbx'],STAGE/'Content'/(info['asset'][6:]+'.uasset'),STAGE/'Content'/(info['level'][6:]+'.umap')])
        if k.startswith('B'):files.extend([job/'Solve/input/input_bbox.npz',out/'Blender/retarget.npz',out/'transfer.json'])
        else:files.extend([out/'input.flm',(job/m['motion']).parent/'RigTargets.npz'])
        for f in [LIB/k,ROOT/'Runs/R01/Play'/k]:
            files.extend(f/g for g in ['motion.npz','rgb.mp4','poses.csv','proof.json'])
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files) if p.is_file()}
def seal():
    if LOCK.exists():raise FileExistsError(LOCK)
    v=read(ROOT/'Report/verified.json')
    assert v['results']==sha(ROOT/'Report/results.json') and v['movie']==sha(ROOT/'Report/Game01.mp4')
    assert len(read(ROOT/'Audit/ui.json')['reviews'])==20
    save(LOCK,dict(files=assets(),created=time.strftime('%Y-%m-%d %H:%M:%S'),recognition=implementation()))
def implementation():
    paths=[LAB/'Tools/Desktop/UI02/body_capture.py',LAB/'Tools/Desktop/UI02/ue_bake.py',LAB/'Tools/Desktop/UI02/stream.py',
           LAB/'Tools/Desktop/UI03/mmr_manny.py',LAB/'Tools/Desktop/UI03/contact.py',LAB/'Tools/Desktop/UI03/conversion.py',
           LAB/'FlowHMR/flowhmr/pipeline/v2m_inference.py',LAB/'Tools/Desktop/UI01/worker.py']
    paths+=list((LAB/'Hands/AutoHands8/Tools').glob('*.py'))
    return {p.relative_to(LAB).as_posix():sha(p) for p in sorted(paths)}
def check():
    lock=read(LOCK)
    for k,h in lock['files'].items():
        if sha(ROOT/k)!=h:raise ValueError('文件变更 '+k)
    print('通过文件校验',len(lock['files']),flush=True)
    cmd([PY,'-B',ROOT/'Code/test_metrics.py'])
    with tempfile.TemporaryDirectory(dir=ROOT/'Audit') as tmp:
        out=Path(tmp)/'Check'
        run_score('R01','Play',out)
        for name in ['cases.csv','frames.csv','events.csv','results.json']:
            if (out/name).read_bytes()!=(ROOT/'Report'/name).read_bytes():raise ValueError(name+' 复算结果与封存版本不符')
    print('20 条复算完全一致。')
    if implementation()!=lock['recognition']:print('提示：本机部分识别代码已变动。复算使用已保存的骨骼。')
def watch(code):
    if not code:
        print('选择 UE 实机回放。空格暂停，方向键逐帧，Home 回到开头。关闭窗口退出。')
        for c in read(LIB/'library.json')['cases']:print(c['id'],c['title'])
        code=input('请输入动作编号，直接回车播放 B11\n').strip() or 'B11'
    code=code.upper()
    if code not in {c['id'] for c in read(LIB/'library.json')['cases']}:raise ValueError('编号无效')
    info=read(ROOT/'Runs/R01'/code/'Manny/proof.json')
    for key,ext in [('asset','.uasset'),('level','.umap')]:
        name='mapHash' if key=='level' else 'assetHash'
        if sha(STAGE/'Content'/(info[key][6:]+ext))!=info[name]:raise ValueError(key+' 已变更')
    sp.Popen([str(ENGINE/'UnrealEditor.exe'),str(STAGE/'FlowBridge.uproject'),info['level'],'-game','-windowed','-ResX=1600','-ResY=900','-NoSplash','-NoScreenMessages','-nosound','-nop4','-NoLiveCoding','-NoSaveConfig','-NoPythonPipInstall'],cwd=STAGE)
def delta(report,base):
    prev=read(ROOT/'Report/results.json')
    assert prev['library']==report['library'] and prev['rules']==report['rules']
    def values(c):
        return (c['score']['percent'],c['pose']['mean'],c.get('travel',c.get('wrist'))['median'],c['status'][0],c['alerts']['spike'])
    with (base/'change.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','动作','命中率变化（百分点）','平均误差变化 mm','路线或腕误差中位数变化 mm','无输出变化','突跳帧数变化'])
        for old,new in zip(prev['cases'],report['cases'],strict=True):
            assert old['id']==new['id']
            w.writerow([old['id'],old['title'],*[round(b-a,4) if a is not None and b is not None else None for a,b in zip(values(old),values(new))]])
def fresh(name):
    if not re.fullmatch('R[0-9]{2,6}',name):raise ValueError('需要新编号，例如 R02')
    run=ROOT/'Runs'/name;dest=ROOT/('Report_'+name)
    if run.exists() or dest.exists():raise FileExistsError('此编号已用，请换一个编号')
    lock=read(LOCK)
    for k,h in lock['files'].items():
        if k.startswith('Library/') and sha(ROOT/k)!=h:raise ValueError(k)
    engine=implementation()
    run.mkdir(exist_ok=False)
    save(run/'implementation.json',engine)
    env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'}
    for script,args in [('recognize',['body']),('recognize',['hands']),('retarget',['prepare']),('retarget',['import']),('retarget',['Play'])]:
        cmd([PY,'-B','-u',ROOT/'Code'/(script+'.py'),name,*args],env=env,cwd=ROOT)
    if implementation()!=engine:raise ValueError('识别代码在运行期间发生变化')
    report=run_score(name,'Play',dest)
    compose(report,dest);page(dest);audit(dest);delta(report,dest)
    print(dest/'Review.html')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('请不要用 -O 运行验收工具')
    mode=sys.argv[1]
    if mode=='check':check()
    elif mode=='play':watch(sys.argv[2] if len(sys.argv)>2 else None)
    elif mode=='run':fresh(sys.argv[2])
    elif mode=='seal':seal()
    else:raise ValueError(mode)

