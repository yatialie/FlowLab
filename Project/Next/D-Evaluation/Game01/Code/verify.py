"""Independent count and video audit. Compare every encoded frame to both viewport streams."""
from library import *
import cv2,csv,collections
def movie_info(p,n):
    result=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_frames:frame=best_effort_timestamp_time','-of','json',str(p)],creationflags=sp.CREATE_NO_WINDOW)
    probe=json.loads(result)
    s,=probe['streams']
    assert (s['width'],s['height'],s['avg_frame_rate'],int(s['nb_frames']))==(3840,1180,'30/1',n),(s,p.name,n)
    times=np.array([float(f['best_effort_timestamp_time']) for f in probe['frames']])
    assert len(times)==n and abs(times-np.arange(n)/30).max()<.00012
def grab(cap):
    ok,img=cap.read()
    if not ok:raise RuntimeError('Unexpected end of file')
    return img
def thumb(im):return cv2.resize(im,(288,162),interpolation=cv2.INTER_AREA)
def audit(base):
    cv2.setNumThreads(2)
    data=read(base/'results.json')
    index=read(base/'movies.json')
    n=index['frames']
    checks=read(ROOT/'Runs'/data['run']/data['replay']/'readback.json')
    assert len(data['cases'])==20 and n==sum(c['frames'] for c in data['cases'])
    m=base/'Game01.mp4'
    assert sha(m)==index['sha256']
    movie_info(m,n)
    master=cv2.VideoCapture(str(m))
    summary=[]
    with (base/'frames.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==n
    by_type=collections.defaultdict(collections.Counter)
    seen=0
    for c,info in zip(data['cases'],index['clips'],strict=True):
        code=c['id'];b=c['mode']=='body'
        assert info['id']==code and info['fromFrame']==seen
        p=base/'Clips'/(code+'.mp4')
        assert sha(p)==info['sha256']
        movie_info(p,c['frames'])
        src=ROOT/'Library'/code
        out=ROOT/'Runs'/data['run']/data['replay']/code
        a,bp,clip=[cv2.VideoCapture(str(k)) for k in (src/'rgb.mp4',out/'rgb.mp4',p)]
        errors=[];light=[];rgb=[];counts=collections.Counter()
        for i in range(c['frames']):
            row=rows[seen]
            assert row['id']==code and int(row['source_frame'])==i
            h=grab(clip)
            whole=grab(master)
            assert np.array_equal(thumb(h),thumb(whole)),(code,i,'master')
            assert h.shape==(1180,3840,3)
            left,right=thumb(h[100:,:1920]),thumb(h[100:,1920:])
            source=thumb(grab(a));light.append(source.mean())
            errors.append(cv2.absdiff(left,source).mean())
            # Check that the source video matches the time-indexed UE screenshot too.
            ue=thumb(cv2.imread(str(src/f'{i:06d}.jpg')))
            rgb.append(cv2.absdiff(source,ue).mean())
            j=i-c['offset']
            if 0<=j<c['outputFrames']:
                assert int(row['output_frame'])==j
                target=thumb(grab(bp));light.append(target.mean())
                errors.append(cv2.absdiff(right,target).mean())
                ue=thumb(cv2.imread(str(out/f'{j:06d}.jpg')))
                rgb.append(cv2.absdiff(target,ue).mean())
            else:
                assert not row['output_frame'] and right[:50].std(axis=(0,1)).max()<2
            fields=list(row.values())
            group=fields[-25:-10] if b else fields[-10:]
            hit=sum(v!='' and float(v)<(100 if b else 20) for v in group)
            assert hit==int(row['hits']),(code,i,hit,row['hits'])
            counts.update({'score':hit,'samples':len(group),'frames':1})
            for key in (['body'] if b else ['left_hand','right_hand']):counts[row[key]]+=1
            seen+=1
        for cap in [a,bp,clip]:
            assert not cap.read()[0];cap.release()
        assert max(errors)<4 and max(rgb)<4 and min(light)>5,(code,max(errors),max(rgb),min(light))
        assert counts['score']==c['score']['hit'] and counts['samples']==c['score']['total']
        assert [counts[str(i)] for i in range(3)]==c['status']
        by_type[c['mode']].update(counts)
        item=dict(id=code,source=c['frames'],output=c['outputFrames'],first=c['offset'],rgbMeanDeltaMax=round(float(max(rgb)),4),
                  compareMeanDeltaMax=round(float(max(errors)),4),minBrightness=round(float(min(light)),3),transferMm=checks[code]['maxTransferMm'])
        summary.append(item)
        print('CHECKED',code,seen,item['compareMeanDeltaMax'],flush=True)
    assert not master.read()[0] and seen==n
    master.release()
    for key,counts in by_type.items():
        s=data['summary'][key]
        assert s['score']['hit']==counts['score'] and s['score']['total']==counts['samples']
        assert [counts[str(i)] for i in range(3)]==s['status']
    save(base/'verified.json',dict(cases=summary,frames=n,outputs=sum(c['output'] for c in summary),movie=index['sha256'],results=sha(base/'results.json'),counts=dict(by_type)))
if __name__=='__main__':audit(Path(sys.argv[1]).resolve())

