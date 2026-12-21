"""Rescore a separate run against the frozen Game01 inputs. No model or UE launched."""
from library import *
import csv
from metrics import *
from retarget import valid_job
LIB=ROOT/'Library'
def verify_npz(p,proof,n,view,source):
    assert sha(p/'motion.npz')==proof['poses'] and sha(p/'rgb.mp4')==proof['rgb']
    assert sha(p/'poses.csv')==proof['raw'] and proof['n']==n
    with np.load(p/'motion.npz',allow_pickle=False) as z:
        q={k:z[k] for k in z.files}
    assert np.array_equal(q['frames'],np.arange(n))
    assert q['pose'].shape==(n,89,7) and len(set(q['bones'].tolist()))==89
    assert np.isfinite(q['pose']).all() and np.allclose(length(q['pose'][:,:,3:]),1,atol=.002)
    assert np.allclose(q['view'],proof['camera']) and np.allclose(q['view'][:,6],52 if view=='body' else 110)
    assert np.allclose(q['view'][:,3:6],[-30,-78,0] if source and view!='body' else [0,-90,0])
    return q
def coords(q,is_body):
    if not is_body:return tips(q)
    return q['pose'][:,[q['bones'].tolist().index(b) for b in ['pelvis']+BONES],:3]*10.
def align(n,pred,state,offset):
    """Insert output samples at source time. No mirroring or metric-based alignment."""
    assert type(offset) is int and 0<=offset<n and len(state)==len(pred)
    assert 0<len(pred)<=n-offset
    out=np.full((n,*pred.shape[1:]),np.nan)
    flags=np.zeros((n,state.shape[1]),dtype=int)
    out[offset:offset+len(pred)]=pred
    flags[offset:offset+len(pred)]=state
    return out,flags
def evidence(job,m):
    start,count=m['offset'],m['frames']
    if m['mode']=='body':
        with np.load(job/'Solve/input/input_bbox.npz',allow_pickle=False) as f:
            assert np.array_equal(f['start_end'],[start,start+count-1])
            observed=f['observed_frames']
        return np.where(np.isin(np.arange(start,start+count),observed),2,1)[:,None]
    with np.load(job/m['motion'],allow_pickle=False) as f:flags=np.where(f['valid'],np.where(f['obs'],2,1),0)
    saved=np.fromfile(job/'Manny/input.flm',dtype='<f4',offset=20).reshape(count,2,68)[:,:,0]
    assert np.array_equal(saved,flags)
    return flags
def inspect_case(c,run,play,checks):
    code,n=c['id'],c['frames']
    job=run/code;is_body=c['view']=='body'
    m=valid_job(job,c)
    truth=coords(verify_npz(LIB/code,c['proof'],n,c['view'],True),is_body)
    asset=level=None
    if 'error' in m:
        raise RuntimeError(code+': incomplete job, inspect recognition.log before scoring')
    proof=checks[code]
    assert proof['recognition']==sha(job/'recognition.json')
    assert proof['maxTransferMm']<5
    imported=read(job/'Manny/proof.json')
    asset,level=imported['asset'],imported['level']
    assert imported['assetHash']==proof['assetHash']==sha(STAGE/'Content'/(asset[6:]+'.uasset'))
    assert proof['capture']['asset']==asset
    pred=coords(verify_npz(play/code,proof['capture'],m['frames'],c['view'],False),is_body)
    track,status=align(n,pred,evidence(job,m),m['offset'])
    detail=(body if is_body else hands)(truth,track,status)
    return dict(id=code,title=c['title'],group=c['group'],mode=m['mode'],frames=n,fps=c['fps'],offset=m['offset'],outputFrames=len(pred),level=level,asset=asset,
        source=c['asset'],seconds=m['elapsed'],transferMm=value(proof['maxTransferMm']),**detail)
def aggregate(cases):
    out={}
    for name in ['body','hands']:
        group=[c for c in cases if c['mode']==name]
        if not group:continue
        rows=[r for c in group for r in c['rows']]
        q=dict(cases=len(group),frames=len(rows),status=np.sum([c['status'] for c in group],axis=0).tolist(),
               score=rate(sum(c['score']['hit'] for c in group),sum(c['score']['total'] for c in group)),
               alerts={k:sum(c['alerts'][k] for c in group) for k in CODES},
               pose=stats([v for r in rows for v in r['errors']]),flagged=sum(c['flagged'] for c in group),
               transferPeakMm=max(c['transferMm'] for c in group))
        if name=='body':
            q.update(travel=stats([r['path'] for r in rows]),slides=sum(c['slides'] for c in group),
                     support=sum(c['support'] for c in group),slide=stats([v for r in rows for v in r['slide']]))
        else:q['wrist']=stats([v for r in rows for v in r['wrist']])
        out[name]=q
    return out
def export(report,dest):
    save(dest/'results.json',report)
    one=['id','title','mode','frames','offset','outputFrames','hits','samples','pct','errorMean_mm','errorP90_mm','travelMedian_mm','wristMedian_mm','missing','estimated','observed','slideSteps','checkedSupport','spikeFrames','transferPeak_mm']
    with (dest/'cases.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(one)
        for c in report['cases']:
            w.writerow([c[k] for k in one[:6]]+[c['score']['hit'],c['score']['total'],c['score']['percent'],c['pose']['mean'],c['pose']['p90'],c.get('travel',{}).get('median'),c.get('wrist',{}).get('median'),
                      *c['status'],c.get('slides'),c.get('support'),c['alerts']['spike'],c['transferMm']])
    with (dest/'frames.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','source_frame','seconds','output_frame','body','left_hand','right_hand','hits','samples','poseMean_mm','worst','worst_mm','route_mm','left_wrist_mm','right_wrist_mm','left_slip_mm','right_slip_mm','spike_mm','bone_variation_pct','alerts']+BONES+[s+'_'+k for s in ['L','R'] for k in DIGITS])
        for c in report['cases']:
            for r in c['rows']:
                b=c['mode']=='body'
                ix=r['frame']-c['offset']
                w.writerow([c['id'],r['frame'],round(r['frame']/30,6),ix if 0<=ix<c['outputFrames'] else None,
                            *(r['status']+[None,None] if b else [None]+r['status']),r['hits'],len(r['errors']),r.get('avg'),r.get('worst'),r.get('peak'),r.get('path'),
                            *r.get('wrist',[None,None]),*r.get('slide',[None,None]),r['jump'],r.get('strain'),' / '.join(CODES[k] for k in r['flags']),
                            *(r['errors']+[None]*10 if b else [None]*15+r['errors'])])
    with (dest/'events.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','action','alert','start','end','duration_frames','first_detail'])
        for c in report['cases']:
            for e in c['events']:w.writerow([c['id'],c['title'],CODES[e['key']],e['start'],e['end'],e['n'],e['first']])
def run_score(name,replay,dest):
    if not all(re.fullmatch('[A-Za-z0-9_-]+',s) for s in [name,replay]):raise ValueError('Invalid run id')
    run=ROOT/'Runs'/name
    play=run/replay
    checks=read(play/'readback.json')
    manifest=read(LIB/'library.json')
    assert manifest['dll']==sha(STAGE/'Binaries/Win64/UnrealEditor-FlowBridge.dll')
    assert set(checks)=={c['id'] for c in manifest['cases']}
    data=[inspect_case(c,run,play,checks) for c in manifest['cases']]
    report=dict(run=name,replay=replay,library=sha(LIB/'library.json'),readback=sha(play/'readback.json'),
                rules=RULE,labels=CODES,joints=PART,digits=FINGER,summary=aggregate(data),cases=data,
                implementation={k:sha(ROOT/'Code'/k) for k in ['score.py','metrics.py','lengths.json']})
    dest.mkdir(parents=True,exist_ok=False)
    export(report,dest)
    print(json.dumps(report['summary'],ensure_ascii=False,indent=2))
    return report
if __name__=='__main__':run_score(sys.argv[1],sys.argv[2],Path(sys.argv[3]).resolve())

