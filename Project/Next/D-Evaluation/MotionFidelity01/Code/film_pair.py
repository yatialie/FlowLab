"""Three real UE viewport videos, original sequence timing. No interpolation across missing intervals."""
from library import *
import csv,cv2
from itertools import groupby
G=ROOT.with_name('Game01');O=ROOT/'Reference/Game01Old'
R=ROOT/'Report';out=R/'Clips'
def label(t,x,y,col='f1f4f7',size=32,test='1'):
    return r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc'"+f":text='{t}':x={x}:y={y}:fontcolor=0x{col}:fontsize={size}:enable='{test}'"
def intervals(rows,key):
    result=[];s=0
    for state,group in groupby(rows,key=lambda r:r[key]):
        n=len(list(group))
        if state=='0':result.append(f'between(n,{s},{s+n-1})')
        s+=n
    return '+'.join(result)
def compose_case(c,rows):
    k=c['id'];n=c['frames'];new=read(G/'Runs/R01'/k/'recognition.json')
    assert len(rows)==n
    p=out/(k+'.mp4')
    if p.exists():raise FileExistsError(p)
    col1='f5b979';col2='6fe1c9'
    ui=[label(k+'   '+c['title'],38,20,'f3f8ff',42),label('UE 原动作',660,28,'b2c6db'),label('F %{n}   /   '+str(n-1),1015,28,'b2c6db'),
        label('Motion Fidelity    P8',1316,23,col1,37),label('关节达标   %.1f ％'%c['old']['score']['percent'],2140,26,col1,33),
        label('FlowLab    R01',2596,23,col2,37),label('关节达标   %.1f ％'%c['new']['score']['percent'],3420,26,col2,33)]
    for j,key in enumerate(['旧状态','新状态']):
        enable=intervals(rows,key)
        if enable:
            x=1280*(j+1)
            ui.extend([f"drawbox=x={x}:y=88:w=1280:h=720:color=0x121c2a:t=fill:enable='{enable}'",label('无有效输出   ·   保留原时长',x+404,407,'ffb494',36,enable)])
    pre=new['offset'];post=n-pre-new['frames'];assert min(pre,post)>=0
    norm='setpts=PTS-STARTPTS,setsar=1,scale=1280:720:flags=lanczos'
    filters=f'[0:v]{norm}[a];[1:v]{norm}[b];[2:v]{norm},tpad=start={pre}:stop={post}:start_mode=add:stop_mode=add:color=0x121c2a[c];[a][b][c]hstack=inputs=3:shortest=1,pad=3840:808:0:88:color=0x101a29,'+','.join(ui)+',format=yuv420p[v]'
    ff('-threads',2,'-i',G/'Library'/k/'rgb.mp4','-threads',2,'-i',O/'Play'/k/'rgb.mp4','-threads',2,'-i',G/'Runs/R01/Play'/k/'rgb.mp4','-filter_complex_threads',3,'-filter_complex',filters,'-map','[v]','-frames:v',n,'-an','-vcodec','libx264','-threads',4,'-preset','veryfast','-crf','15','-g',15,'-movflags','+faststart',p)
def main():
    items=read(R/'paired.json')['cases'];rows=list(csv.DictReader((R/'game-frames.csv').open(encoding='utf-8-sig')))
    out.mkdir(exist_ok=True)
    for c in items:
        k=c['id'];compose_case(c,[r for r in rows if r['id']==k])
        print('encoded',k,flush=True)
    listing=R/'concat.txt'
    listing.write_text(''.join('file Clips/'+c['id']+'.mp4\nduration '+str(c['frames']/30)+'\n' for c in items),encoding='ascii')
    master=R/'Game01-compare.mp4'
    ff('-f','concat','-safe',1,'-i',listing,'-an','-c:v','copy','-movflags','+faststart',master)
    cv2.setNumThreads(2)
    def cap(p):
        v=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
        assert v.isOpened(),p
        return v
    v=cap(master);compared=0;miss=0;peak=0;clock=0
    for c in items:
        k=c['id'];inputs=[cap(d/k/'rgb.mp4') for d in [G/'Library',O/'Play',G/'Runs/R01/Play']]
        for i,r in enumerate([r for r in rows if r['id']==k]):
            ok,frame=v.read();assert ok and frame.shape==(808,3840,3)
            clock=max(clock,abs(v.get(cv2.CAP_PROP_POS_MSEC)-(compared/3)/30*1000))
            for j,raw in enumerate(inputs):
                tile=frame[88:,j*1280:j*1280+1280]
                src=raw.read()[1] if j<2 or r['新状态']!='0' else None
                if (j==1 and r['旧状态']=='0') or (j==2 and r['新状态']=='0'):
                    assert tile[:150].std(axis=(0,1)).max()<3
                    miss+=1
                else:
                    assert src is not None
                    err=cv2.absdiff(cv2.resize(tile,(320,180),interpolation=cv2.INTER_AREA),cv2.resize(src,(320,180),interpolation=cv2.INTER_AREA)).mean()
                    peak=max(peak,float(err));assert err<5,(k,i,j,err)
                compared+=1
        for raw in inputs:
            assert not raw.read()[0];raw.release()
    assert not v.read()[0] and compared==733*3 and miss==7 and clock<.1,(compared,miss,clock)
    v.release()
    q=dict(frames=733,views=compared,missing=miss,meanPixelDifferenceMax=peak,maxDriftMs=clock,sha256=sha(master))
    save(R/'film-check.json',q);print(q)
if __name__=='__main__':main()
