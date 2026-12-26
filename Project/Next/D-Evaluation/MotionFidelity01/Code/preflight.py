"""Fresh production FlowLab input preparation for every unique migrated clip, without weights."""
from library import *
import csv
def run(label):
    assert re.fullmatch('[A-Za-z0-9_-]{1,22}',label)
    dest=ROOT/'Audit'/label;dest.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(LAB/'Tools/Desktop/UI02'))
    from pipeline import ENV
    os.environ.update(ENV);os.chdir(LAB/'FlowHMR');sys.path.insert(0,str(Path.cwd()))
    from flowhmr.runtime_environments import RUNTIME
    RUNTIME.configure_process()
    from flowhmr.utils.runtime_video_processing import VideoProcessor
    import cv2
    cv2.setNumThreads(2)
    times={r['id']:r for r in read(ROOT/'Audit/Intake3/pts.json')}
    results=[];ref=[]
    for c in read(ROOT/'Library/library.json')['cases']:
        k=c['id'];file=ROOT/'Library'/k/'rgb.mp4'
        assert sha(file)==c['proof']['rgb']
        t=times[k];pts=np.array(t['pts']);rel=pts-pts[0]
        q=dict(id=k,key=c['key'],title=c['title'],sourceFrames=len(pts),input=c['inputKind'],inputHash=sha(file))
        try:
            mp4=Path(VideoProcessor.transcode(str(file),backup_dir=str(dest/k),force_fps=30))
            meta=VideoProcessor.get_video_meta(str(mp4))
            cap=cv2.VideoCapture(str(mp4),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
            n=0;err=0
            while True:
                valid,img=cap.read()
                if not valid:break
                ms=cap.get(cv2.CAP_PROP_POS_MSEC);err=max(err,abs(ms-1000*n/30))
                j=int(np.argmin(abs(rel-ms/1000)))
                ref.append([k,n,round(ms,5),j,round(pts[j],7),round((rel[j]*1000-ms),4)])
                n+=1
            cap.release()
            assert err<.1 and n>0 and n==meta.total_frames and abs(meta.fps-30)<1e-5
            prior=ROOT/'Runs/R01'/k/'Solve/input/input_30fps.mp4'
            q.update(frames30=n,width=meta.width,height=meta.height,errorMs=err,mp4=sha(mp4),same=sha(mp4)==sha(prior) if prior.is_file() else None)
            print(k,len(pts),n,q['same'],flush=True)
        except Exception as e:
            q.update(error=repr(e));print(k,'FAILED',e,flush=True)
        assert sha(file)==c['proof']['rgb']
        results.append(q)
    with (dest/'source-time.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['ID','30Hz 工作帧','工作毫秒','最近原片时间帧（非解码标识）','源绝对PTS秒','时间差ms']);w.writerows(ref)
    with (dest/'inputs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['编号','动作','输入','原始帧','30Hz 工作帧','与端到端转码哈希相同','失败原因'])
        for r in results:w.writerow([r.get(x) for x in ['id','title','input','sourceFrames','frames30','same','error']])
    summary=dict(unique=len(results),success=sum('error' not in r for r in results),rawFrames=sum(r['sourceFrames'] for r in results),workingFrames=sum(r.get('frames30',0) for r in results),same=sum(r.get('same') is True for r in results),clockMaxMs=max(r['errorMs'] for r in results if 'errorMs' in r))
    save(dest/'preflight.json',dict(summary=summary,results=results))
    print(summary);assert summary['success']==55
if __name__=='__main__':run(sys.argv[1])
