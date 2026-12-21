"""Read one existing desktop output, without a known reference. Only flag suspicious motion."""
from library import *
from metrics import *
import time,csv
def read_body(manny,s):
    n=s['frames'];folder=manny.parent
    q=read(manny/'poses.json')
    take=np.array(q['frames'])[:,[q['keys'].index(k) for k in ['pelvis']+BONES],:3]*10
    assert take.shape==(n,16,3)
    solve=folder/'Solve/input'
    with np.load(solve/'input_bbox.npz',allow_pickle=False) as d:
        off=int(d['start_end'][0])
        assert int(d['start_end'][1])==off+n-1
        status=np.where(np.isin(np.arange(off,off+n),d['observed_frames']),2,1)[:,None]
    source=solve/'input_seed0.npz'
    if sha(source)!=s['sourceMotion']:raise ValueError('输入骨骼与任务摘要不符')
    plant=None
    with np.load(source,allow_pickle=False) as d:
        if 'foot_contacts' in d:
            prob=d['foot_contacts']
            if prob.shape==(n,4):plant=(prob.reshape(n,2,2)>.9).all(axis=2)
    # Use the normalized clip when available, including samples before/after a cropped solve.
    clip=solve/'input_30fps.mp4'
    if clip.is_file():
        import cv2
        video=cv2.VideoCapture(str(clip))
        frames=round(video.get(cv2.CAP_PROP_FRAME_COUNT))
        fps=video.get(cv2.CAP_PROP_FPS);video.release()
        if abs(fps-30)>.001 or frames<off+n:raise ValueError('原片与动作帧范围不一致')
        if frames!=n:
            pad=((off,frames-n-off),(0,0))
            take=np.pad(take,(*pad,(0,0)),constant_values=np.nan)
            status=np.pad(status,pad)
            if plant is not None:plant=np.pad(plant,pad)
            off=0
    return body(None,take,status,plant),off,'全身 · UE 导入后骨骼'
def read_hands(manny,s):
    n=s['frames'];path=manny/'input.flm'
    if sha(path)!=s['stream']:raise ValueError('手部数据与任务摘要不符')
    raw=np.fromfile(path,dtype='<f4',offset=20).reshape(n,2,68)
    status=raw[:,:,0].astype(int)
    assert np.isin(status,[0,1,2]).all()
    xy=raw[:,:,1:64].reshape(n,2,21,3).astype(float)*10
    assert np.isfinite(xy[status>0]).all()
    xy[status==0]=np.nan
    peaks=jerk(xy.reshape(n,42,3)).reshape(n,2,21)
    rows=frame_rows(status)
    for i,row in enumerate(rows):
        row['jump']=value(np.fmax.reduce(peaks[i].ravel()))
        for j in range(2):
            if (peaks[i,j]>RULE['spikeMm']).any():
                add(rows,i,'spike',f'{SIDE[j]}手 {np.nanmax(peaks[i,j]):.0f} mm')
    return general(rows),0,'第一人称 · 重定向前手部目标'
def scan(folder,dest):
    manny=folder if (folder/'take.json').is_file() else folder/'Manny'
    s=read(manny/'take.json')
    if abs(float(s['fps'])-30)>.0001:raise ValueError('本版规则仅适用于 30 fps 的任务')
    if s['mode']=='body' and (s.get('route')!='MMR' or not (manny/'poses.json').exists()):
        raise ValueError('请使用 Blender 重定向后的全身任务')
    r,offset,label=(read_body if s['mode']=='body' else read_hands)(manny,s)
    dest.mkdir(exist_ok=False,parents=True)
    save(dest/'check.json',dict(path=str(manny),mode=label,offset=offset,reference=False,accuracy=None,rules=RULE,**r))
    report=['FlowLab   /   '+label,'',f'共 {len(r["rows"])} 帧，起点为原片第 {offset} 帧。疑点涉及 {r["flagged"]} 帧。',
            '无参考骨架，只做排查，不评还原精度。高速动作也会触发提醒。帧号从 0 开始。',
            '全身按主体框、手部按左右手分别统计。无输出也可能是出画。',
            '全身支撑判断使用模型已有的脚部接触估计。手部只检查轨迹和突跳。',
            '全身优先使用任务的 30 帧原片确定范围，缺少该文件时只查已导出区间。','',
            '直接检出 %d   跨帧推算 %d   无输出 %d'%tuple(r['status'][::-1]),'']
    with (dest/'events.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['起帧','末帧','起始秒','检查项','首帧详情'])
        for e in r['events']:
            a,b=offset+e['start'],offset+e['end']
            w.writerow([a,b,round(a/30,4),CODES[e['key']],e['first']])
            report.append(f'{a/30:7.2f} 秒    F{a}–{b}    {CODES[e["key"]]}    {e["first"]}')
    if not r['events']:report.append('本次规则没有触发提醒。')
    (dest/'检查结果.txt').write_text('\n'.join(report)+'\n',encoding='utf-8-sig')
    print('\n'.join(report[:11]),dest)
if __name__=='__main__':
    user_path=Path(sys.argv[1] if len(sys.argv)>1 else input('请拖入已完成的 UE 任务目录，按回车继续\n').strip().strip('"')).resolve(strict=True)
    dest=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT/'Checks'/(time.strftime('%Y%m%d-%H%M%S')+'-'+str(os.getpid()))
    scan(user_path,dest)
    if '--open' in sys.argv[3:] or len(sys.argv)<=2:os.startfile(str(dest/'检查结果.txt'))


