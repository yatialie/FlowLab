"""Deterministic checks for Game01 (millimetres, 30 Hz). No motion is modified."""
import numpy as np
from scipy.spatial.transform import Rotation
from library import BONES,read,ROOT
SIDE=['左','右']
PART=['头','左肩','右肩','左肘','右肘','左腕','右腕','左髋','右髋','左膝','右膝','左踝','右踝','左前脚掌','右前脚掌']
DIGITS=['thumb','index','middle','ring','pinky']
FINGER=['拇指','食指','中指','无名指','小指']
CODES={'missing':'无输出','estimated':'跨帧推算','pose':'姿势偏差','route':'路线偏差','slide':'支撑脚移动','spike':'关节突跳','stretch':'骨长变化','grip':'指尖偏差','wrist':'手腕偏差'}
RULE=dict(bodyMm=100,handMm=20,bodyLowHits=9,handLowHits=2,routeMm=200,wristMm=60,spikeMm=80,
          lengthPct=5,plantSpeed=12,plantZ=35,plantAnkle=115,minPlantSteps=3,slideSpeed=20,slideExcess=12)
def length(x):return np.linalg.norm(x,axis=-1)
def value(x):return round(float(x),4) if np.isfinite(x) else None
def stats(x):
    x=np.asarray(x,dtype=float).ravel()
    x=x[np.isfinite(x)]
    if not len(x):return dict(n=0,mean=None,median=None,p90=None,peak=None)
    return dict(n=len(x),mean=value(x.mean()),median=value(np.median(x)),p90=value(np.percentile(x,90)),peak=value(x.max()))
def rate(hit,total):
    return dict(hit=int(hit),total=int(total),percent=value(100*hit/total) if total else None)
def streaks(mask,min_len=1):
    a=np.diff(np.r_[0,np.array(mask,dtype=int),0])
    return [(int(i),int(j)) for i,j in zip(np.flatnonzero(a==1),np.flatnonzero(a==-1)) if j-i>=min_len]
def strain(x):
    # Error relative to the median bone length of the same take.
    result=np.full(len(x),np.nan)
    for a,b in [(1,3),(2,4),(3,5),(4,6),(7,9),(8,10),(9,11),(10,12),(11,13),(12,14)]:
        d=length(x[:,a]-x[:,b])
        if not np.isfinite(d).any():continue
        med=np.nanmedian(d)
        if med>1:result=np.fmax(result,abs(d/med-1)*100.)
    return result
def jerk(x):
    # Deviation from the chord between the adjacent frames, not a smoothing operation.
    out=np.full((len(x),x.shape[1]),np.nan)
    out[1:-1]=length(x[1:-1]-.5*(x[:-2]+x[2:]))
    return out
def slip(ref,track,plant=None):
    # Track the forefoot only on consecutive, low and slow reference intervals.
    # If no reference, an external support estimate must be provided.
    n=len(track)
    support=np.zeros((n,2),bool)
    motion=np.full((n,2),np.nan)
    for j in range(2):
        d=length(np.diff(track[:,13+j,:2],axis=0))
        if ref is None:
            if plant is None:continue
            base=np.zeros(n-1);ok=plant[:-1,j] & plant[1:,j]
        else:
            base=length(np.diff(ref[:,13+j,:2],axis=0))
            low=(abs(ref[:,13+j,2])<RULE['plantZ']) & (ref[:,11+j,2]<RULE['plantAnkle'])
            ok=low[:-1]&low[1:]&(base<=RULE['plantSpeed'])
        for a,b in streaks(ok,RULE['minPlantSteps']):
            support[a+1:b+1,j]=True
            motion[a+1:b+1,j]=d[a:b]
    ref_step=np.zeros_like(motion)
    if ref is not None:ref_step[1:]=length(np.diff(ref[:,13:15,:2],axis=0))
    return support,motion, (motion>RULE['slideSpeed']) & ((motion-ref_step)>RULE['slideExcess'])
def add(rows,i,kind,note=''):
    rows[i]['flags'].setdefault(kind,[]).append(note)
def frame_rows(status):
    rows=[]
    for i,s in enumerate(status):
        row=dict(frame=i,status=[int(x) for x in s],flags={})
        rows.append(row)
        for j,v in enumerate(s):
            if v<2:add(rows,i,'estimated' if v else 'missing',SIDE[j]+'手' if len(s)>1 else '主体')
    return rows
def general(rows):
    events=[]
    for code,label in CODES.items():
        for a,b in streaks([code in row['flags'] for row in rows]):
            events.append(dict(key=code,start=a,end=b-1,n=b-a,first=' · '.join(rows[a]['flags'][code])))
    events.sort(key=lambda x:(x['start'],x['key']))
    status=np.array([r['status'] for r in rows])
    return dict(rows=rows,events=events,alerts={k:sum(k in r['flags'] for r in rows) for k in CODES},
                status=[int((status==k).sum()) for k in [0,1,2]],flagged=sum(bool(r['flags']) for r in rows))
def body(ref,track,status,plant=None):
    """Order is pelvis, followed by BONES. NaNs allowed only for missing frames."""
    n=len(status)
    assert track.shape==(n,16,3) and status.shape==(n,1) and np.isin(status,[0,1,2]).all()
    rows=frame_rows(status)
    valid=status[:,0]>0
    x=track.copy().astype(float);x[~valid]=np.nan
    assert np.isfinite(x[valid]).all()
    rel=x[:,1:]-x[:,:1]
    measured=ref is not None
    y=ref[:,1:] if measured else None
    support,mm,sliding=slip(y,x[:,1:],plant)
    bone=strain(x[:,1:])
    # Independent checks with no truth use actual world positions.
    residual=x
    out={}
    if measured:
        assert ref.shape==x.shape and np.isfinite(ref).all()
        diff=rel-(y-ref[:,:1])
        err=length(diff)
        hit=err<RULE['bodyMm']
        patherr=np.full(n,np.nan)
        residual=x-ref
        if valid.any():
            t=np.flatnonzero(valid)[0]
            patherr=length(residual[:,0]-residual[t,0])
            out['pathAnchor']=int(t)
        out.update(score=rate(hit.sum(),hit.size),pose=stats(err),travel=stats(patherr),jointGroups={})
        for tag,ids in {'arms':[1,2,3,4,5,6],'legs':[7,8,9,10,11,12,13,14],'head':[0]}.items():
            sub=hit[:,ids];out['jointGroups'][tag]=rate(sub.sum(),sub.size)
        for i,row in enumerate(rows):
            row.update(hits=int(hit[i].sum()),path=value(patherr[i]),errors=[value(e) for e in err[i]])
            if not valid[i]:continue
            j=int(err[i].argmax())
            row.update(avg=value(err[i].mean()),worst=PART[j],peak=value(err[i,j]))
            if row['hits']<RULE['bodyLowHits']:add(rows,i,'pose',f'{PART[j]} {err[i,j]:.0f} mm')
            if patherr[i]>RULE['routeMm']:add(rows,i,'route',f'{patherr[i]:.0f} mm')
    spike=jerk(residual)
    for i,row in enumerate(rows):
        row.update(slide=[value(q) for q in mm[i]],plant=support[i].tolist(),strain=value(bone[i]),jump=value(np.fmax.reduce(spike[i])))
        if bone[i]>RULE['lengthPct']:add(rows,i,'stretch',f'{bone[i]:.1f}%')
        if row['jump'] is not None and row['jump']>RULE['spikeMm']:
            j=np.nanargmax(spike[i]);add(rows,i,'spike',f'{(["骨盆"]+PART)[j]} {spike[i,j]:.0f} mm')
        for j in np.flatnonzero(sliding[i]):add(rows,i,'slide',f'{SIDE[j]}脚 {mm[i,j]:.0f} mm/帧')
    return dict(**out,**general(rows),slide=stats(mm),support=int(support.sum()),slides=int(sliding.sum()),peakSpike=stats(np.fmax.reduce(spike,axis=1)),strain=stats(bone))
def tips(q):
    """UE world to camera coordinates. Tip markers use the existing Manny mesh calibration."""
    cam=q['view'];n=len(cam);keys=q['bones'].tolist()
    assert np.max(np.abs(cam[:,5]))<.001
    p,y=np.deg2rad(cam[:,3]),np.deg2rad(cam[:,4])
    forward=np.stack([np.cos(y)*np.cos(p),np.sin(y)*np.cos(p),np.sin(p)],axis=1)
    right=np.stack([-np.sin(y),np.cos(y),np.zeros(n)],axis=1)
    axes=np.stack([right,-np.cross(forward,right),forward],axis=1)
    calib=read(ROOT/'Code/lengths.json')
    out=[]
    for s,sign in [('l',1.),('r',-1.)]:
        names=[k+'_03_'+s for k in DIGITS]
        t=q['pose'][:,[keys.index(k) for k in names]]
        d=Rotation.from_quat(t[:,:,3:].reshape(-1,4)).as_matrix()[:,:,0].reshape(n,5,3)
        loc=t[:,:,:3]+d*sign*np.array([100*calib[k][0] for k in names])[None,:,None]
        out.append(np.concatenate((q['pose'][:,keys.index('hand_'+s),:3][:,None],loc),axis=1))
    return np.einsum('nij,nhkj->nhki',axes,np.stack(out,axis=1)-cam[:,None,None,:3])*10
def hands(ref,track,status):
    n=len(status);rows=frame_rows(status)
    assert ref.shape==track.shape==(n,2,6,3) and status.shape==(n,2)
    assert np.isin(status,[0,1,2]).all() and np.isfinite(ref).all()
    a=track.astype(float).copy();a[status==0]=np.nan
    assert np.isfinite(a[status>0]).all()
    delta=a-ref
    wrist=length(delta[:,:,0])
    err=length(delta[:,:,1:]-delta[:,:,:1])
    valid=err<RULE['handMm']
    jump=jerk(delta.reshape(n,12,3)).reshape(n,2,6)
    for i,row in enumerate(rows):
        row.update(hits=int(valid[i].sum()),errors=[value(e) for e in err[i].ravel()],wrist=[value(e) for e in wrist[i]],jump=value(np.fmax.reduce(jump[i].ravel())))
        if np.isfinite(err[i]).any():
            h,d=divmod(np.nanargmax(err[i]),5)
            row.update(avg=value(np.nanmean(err[i])),worst=SIDE[h]+FINGER[d],peak=value(err[i,h,d]))
        for j in range(2):
            if not status[i,j]:continue
            if valid[i,j].sum()<RULE['handLowHits']:add(rows,i,'grip',f'{SIDE[j]}手 {valid[i,j].sum()}/5')
            if wrist[i,j]>RULE['wristMm']:add(rows,i,'wrist',f'{SIDE[j]}腕 {wrist[i,j]:.0f} mm')
            if (jump[i,j]>RULE['spikeMm']).any():add(rows,i,'spike',f'{SIDE[j]}手 {np.nanmax(jump[i,j]):.0f} mm')
    return dict(**general(rows),score=rate(valid.sum(),valid.size),pose=stats(err),wrist=stats(wrist),fingers=valid.sum(0).tolist())


