"""Preserve source and 30 Hz clocks, show emitted frames including the negative test. No truth score."""
from library import *
from film_pair import label
from itertools import groupby
import csv,cv2
R=ROOT/'Report';run=ROOT/'Runs/R01'
def windows(s,v):
    intervals=[];i=0
    for q,values in groupby(s):
        n=len(list(values))
        if q==v:intervals.append((i,i+n-1))
        i+=n
    return intervals
def review(k,title,raw,ue,fl,video,off):
    n=len(fl);m=sum(z!=0 for z in fl);negative=-1 in fl
    ui=[label(k+'   '+title,38,22,'f1f6fa',39),label('输入    /    30 fps',1320,25,'b9d2f3',36),label('FlowLab    /    UE 5.9',1960,23,'6fe1c9',38),label('F %{n}   /   '+str(n-1),3535,26,'b2c6db',32)]
    for v,name,color in [(-1,'拦截失败    ·    无人画面仍生成动作','ff947e'),(0,'无输出','ff947e'),(1,'主体框推算','ffca8f'),(2,'主体框检出','96eedb')]:
        cond='+'.join(f'between(n,{a},{b})' for a,b in windows(fl,v))
        if cond:
            ui.append(label(name,2670,25,color,33,cond))
            if v==0:ui.append(label('无有效输出    ·    保留原时长',2540,580,'ffca8f',44,cond))
    graph='[0:v]setpts=PTS-STARTPTS,scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x121c2a,setsar=1[a];[1:v]setpts=PTS-STARTPTS,setsar=1,tpad=start='+str(off)+':stop='+str(n-off-m)+':start_mode=add:stop_mode=add:color=0x121c2a[b];[a][b]hstack=shortest=1,pad=3840:1176:0:96:color=0x101a29,'+','.join(ui)+',format=yuv420p[v]'
    if not video.exists():
        ff('-threads',2,'-i',raw,'-threads',2,'-i',ue,'-filter_complex_threads',3,'-filter_complex',graph,'-map','[v]','-an','-frames:v',n,'-vcodec','libx264','-threads',5,'-preset','veryfast','-crf','16','-g',15,'-movflags','+faststart',video)
    def frames(p):return cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    a,b,x=map(frames,(raw,ue,video));peak=0
    for i,v in enumerate(fl):
        ok,w=x.read();assert ok and w.shape==(1176,3840,3)
        assert abs(x.get(cv2.CAP_PROP_POS_MSEC)-1000*i/30)<.1
        orig=a.read()[1];h,width=orig.shape[:2];scale=min(1080/h,1920/width)
        hh=int(h*scale)//2*2;ww=int(width*scale)//2*2
        up=96+(1080-hh)//2;left=(1920-ww)//2
        for aa,bb in [(w[up:up+hh,left:left+ww],orig),(w[96:,1920:],b.read()[1] if v else None)]:
            if bb is None:
                assert v==0 and aa[:100].std(axis=(0,1)).max()<3
            else:
                def small(s):return cv2.resize(s,(240,135),interpolation=cv2.INTER_AREA)
                peak=max(peak,float(cv2.absdiff(small(aa),small(bb)).mean()))
        if negative:assert orig.std(axis=(0,1)).max()<1
    for f in [a,b,x]:assert not f.read()[0];f.release()
    assert peak<6,(k,peak)
    return dict(movieHash=sha(video),videoViews=n*2,peakMeanPixelDelta=round(peak,4))
def main():
    cv2.setNumThreads(2)
    clock={r['id']:r for r in read(ROOT/'Audit/Intake3/pts.json')}
    cases=read(ROOT/'Library/library.json')['cases'];dest=R/'Field'
    dest.mkdir(exist_ok=True,parents=True)
    records=[];timing=[]
    for c in cases:
        k=c['id'];job=run/k
        if not (job/'recognition.json').exists():continue
        m=read(job/'recognition.json')
        assert m['inputHash']==sha(job/'input.mp4')==c['proof']['rgb'] and not m['reuse'] and m['library']==sha(ROOT/'Library/library.json')
        assert m['motionHash']==sha(job/m['motion']) and m['fbxHash']==sha((job/m['motion']).with_suffix('.fbx'))
        plays=[p for p in run.glob('Play*') if (p/k/'rgb.mp4').is_file()]
        assert len(plays)==1
        play=plays[0];check=read(play/'readback.json')[k];out=job/'Manny';proof=read(out/'proof.json')
        assert check['recognition']==sha(job/'recognition.json') and check['capture']['rgb']==sha(play/k/'rgb.mp4') and check['maxTransferMm']<.5
        assert proof['assetHash']==check['assetHash']==sha(STAGE/'Content'/(proof['asset'][6:]+'.uasset'))
        assert (out/proof['fbx']).is_file()
        clip=job/'Solve/input/input_30fps.mp4'
        seq=cv2.VideoCapture(str(clip));n=round(seq.get(cv2.CAP_PROP_FRAME_COUNT));assert abs(seq.get(cv2.CAP_PROP_FPS)-30)<1e-4;seq.release()
        pts=np.array(clock[k]['pts']);t=pts-pts[0]
        with np.load(job/'Solve/input/input_bbox.npz',allow_pickle=False) as b:
            off,E=map(int,b['start_end']);assert off==m['offset'] and E+1-off==m['frames'] and E<n
            states=np.zeros(n,dtype=int)
            if 'observed_frames' in b:
                states[off:E+1]=1;states[b['observed_frames'].astype(int)]=2
                q=read(ROOT/'Checks'/k/'check.json')
                assert q['status']==[int(sum(states==v)) for v in (0,1,2)]
                flagged=q['flagged'];alerts=q['alerts']
            else:
                assert k=='M055' and 'no_tracks -> full-image bbox' in (job/'recognition.log').read_text(encoding='utf8')
                states[:]=-1;flagged=n;alerts={'noPersonButOutput':n}
        for i,s in enumerate(states):
            j=int(np.argmin(np.abs(t-i/30)))
            timing.append([k,i,round(i/30,6),j,round(pts[j],7),round(t[j],7),round(1000*(t[j]-i/30),4),i-off if off<=i<=E else '',s])
        video=dest/(k+'.mp4')
        audit=review(k,c['title'],clip,play/k/'rgb.mp4',states.tolist(),video,off)
        r=dict(id=k,title=c['title'],sourceFrames=len(t),canonical=n,offset=off,output=m['frames'],direct=int(sum(states==2)),estimated=int(sum(states==1)),missing=int(sum(states==0)),invalid=int(sum(states<0)),flagged=flagged,alerts=alerts,elapsed=m['elapsed'],blenderToUEMm=read(out/'transfer.json')['maxMm'],playbackMm=check['maxTransferMm'],level=proof['level'],fbx=proof['fbx'],gaps=windows(states.tolist(),0),**audit)
        records.append(r);print(k,r,flush=True)
    assert len(records)==7
    save(R/'field.json',records)
    with (R/'field-frames.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','30Hz 工作帧','工作秒','原片最近时间帧（非解码标识）','原片绝对PTS秒','原片相对秒','最近时间差ms','UE帧','主体框状态 2直接 1推算 0无输出 -1无人误生成']);w.writerows(timing)
    with (R/'field.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','动作','原片帧','工作帧','起帧','输出','主体框检出','推算','无输出','无人误生成','疑点帧','识别秒','Blender到UE最大偏差mm','UE实机回读最大偏差mm','关卡'])
        for r in records:w.writerow([r[j] for j in ['id','title','sourceFrames','canonical','offset','output','direct','estimated','missing','invalid','flagged','elapsed','blenderToUEMm','playbackMm','level']])
if __name__=='__main__':main()
