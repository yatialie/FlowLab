"""Paired Game01 controlled evaluation. Use its frozen rule implementations and independent actual UE samples."""
from pathlib import Path
import sys,json,csv
here=Path(__file__).resolve().parents[1];g=here.with_name('Game01')
sys.path.insert(0,str(g/'Code'))
from score import read,save,sha,coords,verify_npz,evidence,align,body,aggregate,RULE,stats,np
o=here/'Reference/Game01Old';play=o/'Play'
def trim(q):return {k:q[k] for k in ('score','pose','travel','status','slides','support','alerts','transferMm','seconds')}
def summary(rows):
    groups=[aggregate([r[i] for r in rows])['body'] for i in range(2)]
    return {'old':groups[0],'new':groups[1]}
def run():
    baseline=read(g/'Report/results.json')
    assert baseline['rules']==RULE
    checks=read(play/'readback.json')
    data=[];shared=[];paired=[];events=[]
    locked=read(g/'Audit/release.json')
    for name,h in locked['files'].items():assert sha(g/name)==h,name
    for c in read(g/'Library/library.json')['cases']:
        if c['view']!='body':continue
        k=c['id'];n=c['frames']
        m=read(o/k/'result.json');f=read(g/'Runs/R01'/k/'recognition.json');a=checks[k]
        assert m['inputHash']==c['proof']['rgb']==f['inputHash']
        assert a['recognition']==sha(o/k/'result.json') and a['editor']==sha(o/k/'editor.json')
        assert a['assetHash']==sha(here/'Stage/Content'/(a['capture']['asset'][6:]+'.uasset'))
        assert a['maxTransferMm']<.5 and m['trackHash']==sha(o/k/'Manny.json')
        truth=coords(verify_npz(g/'Library'/k,c['proof'],n,'body',True),True)
        old=coords(verify_npz(play/k,a['capture'],n,'body',False),True)
        with np.load(o/'jobs'/m['job']/'source.npz',allow_pickle=False) as z:
            ost=np.where(z['blocked'],0,np.where(z['valid'],2,1))[:,None]
            assert np.allclose(z['times'],np.arange(n)/30,atol=1e-5)
        newproof=read(g/'Runs/R01/Play/readback.json')[k]
        motion=coords(verify_npz(g/'Runs/R01/Play'/k,newproof['capture'],f['frames'],'body',False),True)
        new,nst=align(n,motion,evidence(g/'Runs/R01'/k,f),f['offset'])
        both=(ost>0)&(nst>0)
        def details(t,s,transfer,seconds):
            return dict(mode='body',id=k,transferMm=transfer,seconds=seconds,**body(truth,t,s))
        pair=(details(old,ost,a['commonSevenMm'],m['captureSeconds']),details(new,nst,newproof['maxTransferMm'],f['elapsed']))
        common=(details(old,ost*both,a['commonSevenMm'],m['captureSeconds']),details(new,nst*both,newproof['maxTransferMm'],f['elapsed']))
        frozen=next(r for r in baseline['cases'] if r['id']==k)
        for field in ['score','pose','travel','slides','support','status','alerts']:assert pair[1][field]==frozen[field],(k,field)
        data.append(pair);shared.append(common)
        pct=round(pair[1]['score']['percent']-pair[0]['score']['percent'],4)
        entry=dict(id=k,title=c['title'],frames=n,deltaPP=pct,old=trim(pair[0]),new=trim(pair[1]),commonFrames=int(both.sum()),commonOld=trim(common[0]),commonNew=trim(common[1]))
        print(k,c['title'],pair[0]['score']['percent'],pair[1]['score']['percent'],pct,'path',pair[0]['travel']['median'],pair[1]['travel']['median'],'slip',pair[0]['slides'],pair[1]['slides'])
        paired.append(entry)
        for i,(x,y) in enumerate(zip(pair[0]['rows'],pair[1]['rows'],strict=True)):
            events.append([k,i,x['status'][0],y['status'][0],x['hits'],y['hits'],x.get('avg'),y.get('avg'),x.get('path'),y.get('path'),'/'.join(x['flags']),'/'.join(y['flags'])])
    assert len(data)==16 and len(events)==733
    totals=summary(data); valid=summary(shared)
    count=sum(r['commonFrames'] for r in paired)
    for label in ['old','new']:
        v=valid[label]
        v['score']['total']=count*15;v['score']['percent']=round(100*v['score']['hit']/(count*15),4)
    q=dict(rule=RULE,baseline=sha(g/'Report/results.json'),play=sha(play/'readback.json'),total=totals,common=valid,sharedFrames=count,better=sum(r['deltaPP']>0 for r in paired),worse=sum(r['deltaPP']<0 for r in paired),cases=paired)
    print(totals,valid,count,q['better'],q['worse'])
    dest=here/'Report';dest.mkdir(exist_ok=True)
    save(dest/'paired.json',q)
    with (dest/'game-frames.csv').open('w',encoding='utf-8-sig',newline='') as fh:
        w=csv.writer(fh);w.writerow(['id','帧','旧状态','新状态','旧命中点','新命中点','旧均误差mm','新均误差mm','旧路线mm','新路线mm','旧疑点','新疑点']);w.writerows(events)
    with (dest/'game.csv').open('w',encoding='utf-8-sig',newline='') as fh:
        w=csv.writer(fh);w.writerow(['id','动作','总帧','旧命中%','新命中%','新减旧百分点','旧平均误差mm','新平均误差mm','旧路线中位mm','新路线中位mm','旧缺失','新缺失','旧滑步提醒','新滑步提醒','参考支撑','双方有效帧','共同帧旧命中%','共同帧新命中%'])
        for r in paired:
            x=r['old'];y=r['new'];denom=r['commonFrames']*15
            w.writerow([r['id'],r['title'],r['frames'],x['score']['percent'],y['score']['percent'],r['deltaPP'],x['pose']['mean'],y['pose']['mean'],x['travel']['median'],y['travel']['median'],x['status'][0],y['status'][0],x['slides'],y['slides'],x['support'],r['commonFrames'],*[round(100*r[key]['score']['hit']/denom,3) for key in ['commonOld','commonNew']]])
if __name__=='__main__':run()
