"""Side-by-side evidence. Each half is a 1920 x 1080 recording of a real game viewport."""
from library import *
from metrics import streaks
import time
H=100
def banner(text,x,y,size,col='e9f1f8',enable='1'):
    return (r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc'"+f":text='{text}':fontsize={size}:fontcolor=0x{col}:x={x}:y={y}:enable='{enable}'")
def movie(source,pred,c,target):
    n=c['frames'];start=c['offset'];end=n-start-c['outputFrames']
    assert end>=0
    parts=[banner(c['id']+'   '+c['title'],44,24,44,'83e6cd'),banner('原始动作   /   UE 5.9',1300,30,34),
           banner('视频动捕   /   UE 5.9',1962,30,34),banner('F %{n}   /   '+str(n-1),3540,31,31,'b4c7db')]
    body=c['mode']=='body'
    for j,side in enumerate(['主体框'] if body else ['左手','右手']):
        for v,(label,col) in enumerate([('无输出','ff9789'),('推算','ffcf7e'),('检出','85ebce')]):
            spans=streaks([r['status'][j]==v for r in c['rows']])
            if spans:
                expr='+'.join(f'between(n,{i},{b-1})' for i,b in spans)
                parts.append(banner(side+' '+label,2830+j*310,31,32,col,expr))
    if start or end:
        parts.append(banner('这一帧没有还原动作',2670,610,48,'b1c0cf',f'lt(n,{start})+gte(n,{n-end})'))
    grill=('[0:v]setpts=PTS-STARTPTS,setsar=1[a];'
           '[1:v]setpts=PTS-STARTPTS,setsar=1,'+f'tpad=start={start}:stop={end}:start_mode=add:stop_mode=add:color=0x121c2a[b];'
           f'[a][b]hstack=shortest=1,pad=3840:{1080+H}:0:{H}:color=0x101c2b,'+
           ','.join(parts)+',format=yuv420p[v]')
    ff('-threads',2,'-i',source,'-threads',2,'-i',pred,'-filter_complex_threads',3,'-filter_complex',grill,'-map','[v]',
       '-an','-frames:v',n,'-vcodec','libx264','-threads',5,'-preset','veryfast','-crf','15','-g',15,'-movflags','+faststart',target)
def compose(report,folder):
    run=ROOT/'Runs'/report['run']
    movie_dir=folder/'Clips'
    movie_dir.mkdir(exist_ok=True)
    indices=[];t=0
    for c in report['cases']:
        name=c['id'];target=movie_dir/(name+'.mp4')
        movie(ROOT/'Library'/name/'rgb.mp4',run/report['replay']/name/'rgb.mp4',c,target)
        indices.append(dict(id=name,n=c['frames'],fromFrame=t,sha256=sha(target)))
        t+=c['frames']
        print('ENCODED',name,t,flush=True)
    listing=folder/'clips.txt'
    listing.write_text(''.join('file Clips/'+c['id']+'.mp4\nduration '+str(c['frames']/30)+'\n' for c in report['cases']),encoding='ascii')
    master=folder/'Game01.mp4'
    ff('-f','concat','-safe',1,'-i',listing,'-an','-c:v','copy','-movflags','+faststart',master)
    save(folder/'movies.json',dict(sha256=sha(master),frames=t,clips=indices))
if __name__=='__main__':
    p=Path(sys.argv[1]).resolve()
    compose(read(p/'results.json'),p)

