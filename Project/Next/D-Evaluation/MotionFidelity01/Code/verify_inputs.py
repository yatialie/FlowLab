"""Fully decode every unique raw clip & prepared preview, validate every branch and both libraries offline."""
from library import *
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import sqlite3, csv
L=ROOT/'Library'; P9=ROOT/'Reference/P9';G=ROOT.with_name('Game01')
def probe(p):
    v=sp.run(['ffprobe','-v','error','-threads','2','-select_streams','v:0','-show_frames','-show_entries','frame=best_effort_timestamp_time:stream=codec_name,width,height,avg_frame_rate','-of','json',str(p)],capture_output=True,check=True,creationflags=sp.CREATE_NO_WINDOW)
    warning=re.sub(r'0x?[0-9a-f]{12,}|[0-9a-f]{16}','address', v.stderr.decode('utf-8','replace').strip())
    info=json.loads(v.stdout);pts=np.array([float(t['best_effort_timestamp_time']) for t in info['frames']])
    assert len(pts)>0 and (np.diff(pts)>0).all(),p
    return dict(**info['streams'][0],decoderWarning=warning),pts
def validate(c):
    k=c['key'];d=L/c['id'];raw=d/c['original'];rgb=d/'rgb.mp4'
    assert sha(raw)==c['proof']['source'] and sha(rgb)==c['proof']['rgb']
    assert read(d/'proof.json')==c['proof']
    info,t=probe(raw);err=0;gap=0
    if k!='blank':
        r=read(P9/k/'review.json')
        assert len(t)==c['frames']==len(r['frame_times_s'])
        err=float(np.max(np.abs(t-t[0]-r['frame_times_s']))*1000)
        assert err<1.1,(k,err)
        p=P9/k/'source.mp4'
        pi,t2=probe(p) if sha(p)!=sha(raw) else (info,t)
        assert not pi['decoderWarning'],(k,pi['decoderWarning'])
        gap=float(np.max(np.abs((t2-t2[0])-(t-t[0])))*1000)
        assert gap<1.1 and sha(rgb) in (sha(raw),sha(p)),(k,gap)
    return dict(id=c['id'],key=k,frames=len(t),start=float(t[0]),pts=t.tolist(),rawHash=sha(raw),rgbHash=sha(rgb),kind=c['inputKind'],sourceErrorMs=err,proxyErrorMs=gap,**info)
def run(dest):
    dest.mkdir(parents=True,exist_ok=False)
    cases=read(L/'library.json')['cases'];variants=read(L/'variants.json')
    lookup={r['id']:r for r in cases}
    assert len({r['proof']['source'] for r in cases})==len(lookup)==55
    assert len(variants)==61
    assert len({r['key'] for r in variants})==61
    classic=read(ROOT/'Reference/History/Classic/sources.json')
    details=[]
    for v in variants:
        c=lookup[v['id']]
        assert v['sourceHash']==c['proof']['source']
        if v.get('expectation'):continue
        for key in [v['key']]+([v['pair']] if v.get('pair') else []):
            d=P9/key; r=read(d/'review.json'); m=r['source']
            assert m['sha256']==v['sourceHash'] and m['frames']==v['frames']==c['frames']
            assert r['frame_times_s']==read(P9/c['key']/'review.json')['frame_times_s']
            shared=P9/v['key'] if key==v.get('pair') else d
            assert sha(shared/'source.mp4')==sha(P9/c['key']/'source.mp4')
            assert (shared/'frame.jpg').stat().st_size>100
            assert m['version']=='0.4.0-preview.8' and 0<=v['cue']<c['frames']
            for n in ['draft.fbx','grounded.fbx','reviewed.fbx','comparison.mp4']:
                assert (d/n).stat().st_size>100
            with sqlite3.connect((d/'motion.motiondb').as_uri()+'?mode=ro&immutable=1',uri=True) as db:
                assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
            credit=c['credit'] or next(x for x in classic.values() if x['sha256']==m['sha256'])
            details.append([c['id'],key,v['title'],v['group'],v['cue'],v['frames'],m['job'],m['sha256'],credit['credit'],credit['url'],credit['license']])
    assert len(details)==65
    with ThreadPoolExecutor(4) as pool:clocks=list(pool.map(validate,cases))
    assert len(clocks)==55
    save(dest/'pts.json',clocks)
    with (dest/'branches.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['输入','历史分支','标题','组别','观察帧','原始帧数','历史任务','原片 SHA256','署名','来源','许可']);w.writerows(details)
    lock=read(G/'Audit/release.json')
    for name,h in lock['files'].items():assert sha(G/name)==h,name
    for f in ['library.py','recognize.py','retarget.py','ue_many.py']:assert sha(ROOT/'Code'/f)==sha(G/'Code'/f)
    report=dict(legacyCases=len(variants)-2,legacyBranches=len(details),rejectionTests=2,uniqueInput=len(clocks),uniqueFrames=sum(r['frames'] for r in clocks),playbackFrames=sum(x[5] for x in details),split=Counter(r['split'] for r in cases),original=Counter(r['kind'] for r in clocks),maxRawDriftMs=max(r['sourceErrorMs'] for r in clocks),maxProxyDriftMs=max(r['proxyErrorMs'] for r in clocks),rawDecoderWarnings={r['id']:r['decoderWarning'] for r in clocks if r['decoderWarning']},game01Locked=len(lock['files']),game01Cases=len(read(G/'Library/library.json')['cases']),motionDB=len(details))
    save(dest/'verified.json',report);print(report)
if __name__=='__main__':run(ROOT/'Audit'/(sys.argv[1] if len(sys.argv)>1 and re.fullmatch('[A-Za-z0-9_-]+',sys.argv[1]) else 'Intake'))
