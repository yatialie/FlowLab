"""Image measurements in UE axes. The camera looks along +X with +Z up."""
import cv2
import numpy as np
from scipy.ndimage import median_filter,gaussian_filter1d
from scipy.spatial.transform import Rotation, Slerp


def ray(v, uv):
    p=(uv-v['size']*.5)/v['F']
    return np.stack([np.ones(p.shape[:-1]),p[...,0],-p[...,1]],-1)@v['R'].T


def project(v, xyz):
    p=(xyz-v['T'])@v['R']
    return p[...,1:]*[1.,-1.]*v['F']/np.maximum(p[...,:1],1.e-7)+v['size']*.5


def triangulate(views,uv0,uv1,tolerance):
    a,b=views
    u,v=ray(a,uv0),ray(b,uv1)
    u/=np.linalg.norm(u,axis=-1,keepdims=True)
    v/=np.linalg.norm(v,axis=-1,keepdims=True)
    base=b['T']-a['T']
    cos=np.sum(u*v,axis=-1)
    denom=np.maximum(1.-cos**2,1.e-8)
    first=((u@base)-cos*(v@base))/denom
    second=(cos*(u@base)-(v@base))/denom
    p=.5*(a['T']+u*first[...,None]+b['T']+v*second[...,None])
    err=np.maximum(np.linalg.norm(project(a,p)-uv0,axis=-1),
                   np.linalg.norm(project(b,p)-uv1,axis=-1))
    ok=(first>0)&(second>0)&(denom>.001)&(err<tolerance)
    return np.where(ok[...,None],p,np.nan),ok


def hand_points(views):
    a=views[0]
    def camera(v):
        xyz=v['xyz']
        transformed=xyz[...,[2,0,1]]*[100.,100.,-100.]@v['R'].T+v['T']
        return np.where(v['valid'][...,None,None],transformed,np.nan)
    p=camera(a)
    observed=np.zeros_like(a['obs'])
    if len(views)==2:
        b=views[1]
        world,good=triangulate(views,a['uv'],b['uv'],.025*max(a['size']))
        good&=(a['obs']&b['obs'])[...,None]
        # A sparse joint may fail the epipolar gate. Keep a single consistent
        # hand scale when anchoring monocular estimates to triangulated joints.
        alt=camera(b)
        use_b=(~a['obs']&b['obs'])|(~a['valid']&b['valid'])
        p[use_b]=alt[use_b]
        for i,h in zip(*np.where(good.sum(-1)>=6)):
            anchor=good[i,h]
            q=world[i,h]-p[i,h]
            shift=np.median(q[anchor],axis=0)
            p[i,h]+=shift
            support=anchor&(np.linalg.norm(q-shift,axis=1)<4.)
            p[i,h,support]=world[i,h,support]
            observed[i,h]=support.all()
    present=np.logical_or.reduce([v['valid'] for v in views])
    p[~present]=np.nan
    observed&=present
    return p,observed


def bounds(row):
    center=row['center']
    dims=row['size']
    rect=cv2.minAreaRect(row['hull'].astype('f'))
    angle=(rect[2]+45)%90-45
    return center,dims,np.deg2rad(angle)


def bridge(t,p,m,limit,views=(),tracks=(),size=None,diagnostics=None):
    """Count only absent samples; time between the two anchors still governs speed."""
    good=np.flatnonzero(np.isfinite(p).all(axis=1)&np.isfinite(m).all(axis=(1,2)))
    span=float(np.linalg.norm(size)) if size is not None else 0.
    for a,b in zip(good,good[1:]):
        if b<=a+1:
            continue
        k=np.arange(a+1,b)
        elapsed=t[b]-t[a]
        duration=t[b]-t[a+1]
        u=(t[k]-t[a])/elapsed
        pred=p[a]+u[:,None]*(p[b]-p[a])
        anchors=Rotation.from_matrix(m[[a,b]])
        angle=(anchors[1]*anchors[0].inv()).magnitude()
        distance=np.linalg.norm(p[b]-p[a])
        reason=None
        info=dict(missing_seconds=float(duration),distance_cm=float(distance),
                  degrees=float(np.rad2deg(angle)),estimated=False)
        if duration>limit+1.e-8:
            reason='duration'
        elif any(v['cuts'][a+1:b+1].any() for v in views):
            reason='camera cut'
        elif distance>500.*elapsed or angle>min(np.deg2rad(135.),27.*elapsed):
            reason='endpoint jump'
        elif a and b+1<len(t) and np.isfinite(p[[a-1,b+1]]).all():
            # Both adjacent tracks contradict an abrupt relocation.
            before=(p[a]-p[a-1])/(t[a]-t[a-1])
            after=(p[b+1]-p[b])/(t[b+1]-t[b])
            disagreement=min(np.linalg.norm((p[b]-p[a])-q*elapsed) for q in (before,after))
            if disagreement>max(9.,.55*span) and distance>max(8.,.48*span):
                reason='motion conflict'
        errors=[]
        for v,track in zip(views,tracks):
            uv=project(v,pred)
            for j,i in enumerate(k):
                r=track[i]
                if not r or r['edge'] or r.get('flow') or r['score']<.4:
                    continue
                errors.append(float(np.linalg.norm(uv[j]-r['center'])/np.linalg.norm(r['size'])))
        if errors:
            info['center_error_fraction']=float(np.median(errors))
            if info['center_error_fraction']>.48:
                reason='projection conflict'
        if not reason:
            p[k]=pred
            m[k]=Slerp([0.,1.],anchors)(u).as_matrix()
            info['estimated']=True
        else:
            info['refused']=reason
        if diagnostics is not None:
            for i in k:
                diagnostics[i]['gap']=info


def mono_prop(v,track,size,shape):
    n=v['n']
    p=np.full((n,3),np.nan)
    rot=np.full((n,3,3),np.nan)
    good=np.array([r is not None for r in track])
    support=np.flatnonzero(good)
    if not len(support):
        return p,rot
    center,dims,roll=map(np.array,zip(*(bounds(track[i]) for i in support)))
    dims=median_filter(dims,(3,1),mode='nearest')
    roll=median_filter(np.unwrap(4*roll)/4,5,mode='nearest')
    aligned=[]
    for i,angle in zip(support,roll):
        c,s=np.cos(angle),np.sin(angle)
        aligned.append(np.ptp(track[i]['hull']@np.array([[c,-s],[s,c]]),axis=0))
    aligned=np.array(aligned)
    dims=median_filter(aligned,(3,1),mode='nearest')
    # The broadest two axes identify a flat surface. Its long axis initially
    # points toward image up, with two-sided orientation inferred over time.
    axes=np.argsort(-size) if shape=='box' else np.array([2,0,1])
    height,width,depth=size[axes]
    aspect=np.median(dims[:,0]/dims[:,1])
    if (height>1.18*width and aspect>1.25) or (width>1.18*height and aspect<.8):
        roll+=np.pi/2
        dims=dims[:,::-1]
    pixels=dims/[width,height]
    scale=np.max(pixels,axis=1)
    if shape=='cylinder':
        scale=pixels[:,0]
    p[support]=v['T']+ray(v,center)*(v['F']/scale)[:,None]
    ratios=np.minimum(1.,pixels/scale[:,None])
    # Approximate visible shortening. A sign change is accepted at a
    # silhouette minimum bordered by reliable, broader measurements.
    tilt,twist=np.arccos(ratios[:,1]),np.arccos(ratios[:,0])
    twist=gaussian_filter1d(twist,1.)
    from scipy.signal import find_peaks
    peaks,_=find_peaks(twist,prominence=.52,height=.86,distance=max(1,int(.17*v['fps'])))
    facing=np.ones(len(support))
    for k in peaks:
        if ratios[k,0]>.5:
            continue
        # Do not infer a turn across a long disappearance.
        if np.max(np.diff(support[max(k-2,0):k+3]),initial=1)>.16*v['fps']:
            continue
        facing[k+1:]*=-1
    twist=np.where(facing>0,twist,np.pi-twist)
    # Local long axis projects upwards, short axis to the right.
    base=Rotation.from_euler('x',-roll).as_matrix()
    incline=Rotation.from_euler('y',tilt-np.pi*.5).as_matrix()
    turn=Rotation.from_euler('x',twist).as_matrix()
    orient=base@incline@turn
    if shape=='cylinder':
        orient=base@Rotation.from_euler('y',tilt).as_matrix()
    else:
        out=np.empty_like(orient)
        out[:,:,axes[0]]=orient[:,:,0]
        out[:,:,axes[1]]=orient[:,:,1]
        out[:,:,axes[2]]=np.cross(out[:,:,(axes[2]+1)%3],out[:,:,(axes[2]+2)%3])
        orient=out
    rot[support]=v['R']@orient
    return p,rot


def refine_single(v,track,size,shape,p,m):
    from stereo import measurements,vertices,fit
    model=vertices(size,shape)
    span=np.linalg.norm(size)
    diagnostics=[]
    last=None
    for i,row in enumerate(track):
        info={}
        diagnostics.append(info)
        if row is None:
            info['rejection']='no silhouette'
            continue
        blocks=measurements([v],[row])
        recent=last is not None and (i-last)/v['fps']<=.16
        prior=m[last] if recent else m[i]
        center=p[last] if recent else p[i]
        value,rot,err,_=fit(blocks,model,p[i],m[i],center,prior,shape,span,False)
        info.update(silhouette_relative_rms=err,
                    center_correction_cm=float(np.linalg.norm(value-p[i])))
        depth=(value-v['T'])@v['R'][:,0]
        if recent:
            velocity=np.linalg.norm(value-center)*v['fps']/(i-last)
            delta=abs(float((value-center)@v['R'][:,0]))
            angular=Rotation.from_matrix(rot@prior.T).magnitude()*v['fps']/(i-last)
            info.update(speed_cm_s=float(velocity),depth_innovation_cm=delta,
                        angular_speed_deg_s=float(np.rad2deg(angular)),
                        stationary_candidate=bool(velocity<4 and angular<.16))
        if err[0]>.095 or depth<=0 or (recent and (velocity>650. or angular>32.)):
            p[i]=np.nan
            m[i]=np.nan
            info['rejection']='monocular shape or depth discontinuity'
            continue
        p[i],m[i]=value,rot
        last=i
    return diagnostics


def smooth(p,m,fps):
    # Rotate on SO(3) via the polar factor. Work within contiguous known
    # runs, preserving all rejected gaps in the output timeline.
    good=np.isfinite(p[:,0])
    for a,b in np.flatnonzero(np.diff(np.r_[False,good,False].astype(int))).reshape(-1,2):
        if b-a<4:
            continue
        sigma=max(.5,.023*fps)
        p[a:b]=gaussian_filter1d(p[a:b],sigma,axis=0,mode='nearest')
        rot=gaussian_filter1d(m[a:b],sigma,axis=0,mode='nearest')
        u,_,vh=np.linalg.svd(rot)
        fixed=u@vh
        stable=np.linalg.det(fixed)>.99
        m[a:b][stable]=fixed[stable]


def props(views,tracks,size,shape):
    a=views[0]
    if len(views)==2:
        from stereo import stereo_prop
        p,m,observed,diagnostics=stereo_prop(views,tracks,size,shape)
        reconcile(views,tracks,size,shape,p,m,observed,diagnostics)
    else:
        p,m=mono_prop(a,tracks[0],size,shape)
        observed=np.zeros(a['n'],bool)
        diagnostics=refine_single(a,tracks[0],size,shape,p,m)
    bridge(np.arange(len(p))/a['fps'],p,m,.16,views,tracks,size,diagnostics)
    smooth(p,m,a['fps'])
    return p,m,observed,diagnostics


def reconcile(views,tracks,size,shape,p,m,observed,diagnostics):
    """A second, reverse geometry pass can reacquire from the other side of a gap."""
    from stereo import stereo_prop,canonical
    if observed.all():
        return
    back=stereo_prop(views,[r[::-1] for r in tracks],size,shape)
    q,r,ok,details=[v[::-1] for v in back]
    for i in range(len(p)):
        if not np.isfinite(q[i]).all():
            continue
        valid=np.isfinite(p[i]).all()
        change=np.linalg.norm(q[i]-p[i]) if valid else np.inf
        if valid:
            diagnostics[i]['reverse_difference_cm']=float(change)
            if change>.2*np.linalg.norm(size):
                observed[i]=False
                diagnostics[i]['uncertain']='forward and reverse geometry disagree'
            if not (ok[i] and not observed[i] and change<.2*np.linalg.norm(size)):
                continue
        # Require geometrical agreement with adjacent estimates before accepting
        # a reverse-only estimate. Reject isolated reacquisitions.
        if not valid and not ok[i]:
            adjacent=q[max(0,i-1):i+2]
            if np.isfinite(adjacent[:,0]).sum()<2:
                continue
            nearby=p[max(0,i-1):i+2]
            good=nearby[np.isfinite(nearby[:,0])]
            if len(good) and np.min(np.linalg.norm(good-q[i],axis=1))>.45*np.linalg.norm(size):
                continue
        diagnostics[i]={'reverse':details[i],'forward':diagnostics[i]}
        p[i]=q[i]
        m[i]=r[i]
        observed[i]=ok[i] and valid
    last=None
    for i in np.flatnonzero(np.isfinite(p[:,0])):
        if last is not None and (i-last)/views[0]['fps']<.16:
            m[i]=canonical(m[i],m[last],shape)
        last=i


def support_estimate(p,m,obs,phases,size,shape,fps):
    """Possible horizontal support from sustained low stationary non-grasp intervals."""
    from stereo import vertices
    from events import runs
    base=vertices(size,shape)
    bottom=p[:,2]+(m[:,2]@base.T).min(axis=1)
    speed=np.r_[np.inf,np.linalg.norm(np.diff(p,axis=0),axis=1)*fps]
    free=np.all(np.isin(np.asarray(phases),[0,4]),axis=0)
    if shape=='box':
        aligned=np.max(np.abs(m[:,2]),axis=1)>.992
    else:
        aligned=(abs(m[:,2,2])<.12)|(abs(m[:,2,2])>.992)
    candidates=free&obs&aligned&(speed<5.)
    intervals=[]
    for a,b in runs(candidates):
        if b-a>=max(4,.22*fps) and np.ptp(bottom[a:b])<.55:
            intervals.extend(bottom[a:b].tolist())
    if not intervals:
        return None
    offset=float(np.median(intervals))
    if np.percentile(np.abs(np.asarray(intervals)-offset),95)>.45:
        return None
    return dict(normal=[0.,0.,1.],offset_cm=offset,source='estimated')

