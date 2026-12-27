"""Long thin silhouettes. Learn foreground from a connected, straight first-frame segment."""
import cv2
import numpy as np


def parts(binary):
    contours,_=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        if len(c)<4 or cv2.contourArea(c)<18:
            continue
        rect=cv2.minAreaRect(c)
        a,b=rect[1]
        angle=np.deg2rad(rect[2]+(90. if a<b else 0.))
        axis=np.array([np.cos(angle),np.sin(angle)])
        length,width=max(a,b),min(a,b)
        if width<1.7 or length<6:
            continue
        fraction=cv2.contourArea(c)/(width*length)
        if fraction<.32:
            continue
        yield c,np.array(rect[0]),axis,length,width,fraction


def initialize(image,roi):
    x,y,w,h=roi
    crop=image[y:y+h,x:x+w]
    span=np.hypot(w,h)
    candidates=[]
    lab=cv2.cvtColor(crop,cv2.COLOR_BGR2LAB)
    for channel in cv2.split(lab):
        if np.ptp(channel)<9:
            continue
        _,mask=cv2.threshold(channel,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
        for seg in (mask,255-mask):
            for c,center,axis,length,width,fraction in parts(seg):
                if length<.21*span or length<2.5*width or width>.25*span:
                    continue
                distance=np.linalg.norm(center-[w*.5,h*.5])/span
                weight=length*fraction*min(1,width/4)*np.exp(-2*distance)
                candidates.append((weight,c,width,axis))
    if not candidates:
        return None
    _,cnt,width,axis=max(candidates,key=lambda item:item[0])
    support=cv2.drawContours(np.zeros_like(lab[:,:,0]),[cnt],0,255,-1)
    sample=lab[cv2.erode(support,np.ones((3,3),np.uint8))>0]
    if not len(sample):
        return None
    rgb=np.median(sample,axis=0)
    spread=np.percentile(np.abs(sample-rgb),80,axis=0)
    tolerance=np.clip(2.6*spread,[32.,9.,11.],[68.,19.,27.])
    # At low luminance, chroma is far less reliable. Keep dark end caps
    # only if the surrounding region is distinct from this appearance.
    if np.median(lab[:,:,0])-rgb[0]>tolerance[0]*1.5:
        tolerance[1:]=np.maximum(tolerance[1:],np.abs(rgb[1:]-128.)+5)
    return rgb,tolerance,width,axis


def find(image,model,center,axis,span,gap,reference=None,roi=None,fingers=None):
    rgb,tolerance,width,_=model
    H,W=image.shape[:2]
    radius=span*min(2.4,1.2+gap*.3)
    x,y=np.maximum(0,(center-radius).astype(int))
    a,b=np.minimum((center+radius).astype(int),[W,H])
    if a<=x or b<=y:
        return None
    lab=cv2.cvtColor(image[y:b,x:a],cv2.COLOR_BGR2LAB)
    mask=cv2.inRange(lab,tuple(rgb-tolerance),tuple(rgb+tolerance))
    if reference is not None:
        # A static calibrated camera permits removing pre-existing
        # distractors everywhere outside the first-frame target seed.
        delta=cv2.absdiff(image[y:b,x:a],reference[y:b,x:a])
        keep=delta.max(axis=2)>15
        rx,ry,rw,rh=roi
        keep[max(0,ry-y):max(0,ry+rh-y),max(0,rx-x):max(0,rx+rw-x)]=True
        mask[~keep]=0
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    pieces=[p for p in parts(mask) if p[4]<2.25*width and p[4]>.20*width and p[3]<1.65*span]
    best=None
    for cnt,ctr,vec,length,thick,density in pieces:
        if length<max(1.65*thick,(.095 if fingers is not None else .18)*span):
            continue
        normal=vec[::-1]*[1.,-1.]
        cluster=[cnt]
        for c,pt,u,l,w,f in pieces:
            if c is cnt:
                continue
            distance=abs((pt-ctr)@normal)
            if (l>=.08*span and distance<.65*width and abs(u@vec)>.91
                    and abs((pt-ctr)@vec)+.5*l<1.25*span):
                cluster.append(c)
        hull=cv2.convexHull(np.vstack(cluster)).reshape(-1,2)+[x,y]
        along,across=hull@vec,hull@normal
        line=np.ptp(along)
        thick=np.ptp(across)
        if line<2.*thick or line>1.65*span or thick>2.3*width:
            continue
        offset=.5*(along.max()+along.min())*vec+.5*(across.max()+across.min())*normal
        shift=np.linalg.norm(offset-center)/span
        if shift>.86+.15*gap:
            continue
        quality=(line/span)**.65*np.exp(-2.2*shift-.68*abs(np.log(thick/width))-
                                       .38*(1-abs(axis@vec)))*density**.4
        if fingers is not None:
            relative=fingers-offset
            miss=np.hypot(relative@normal,np.maximum(abs(relative@vec)-.5*line,0.))
            quality*=np.exp(-3.6*min(1.,max(0.,np.min(miss)-width)/span))*(span/line)**.24
        if best is None or best['score']<quality:
            best=dict(center=offset,hull=hull.astype(float),score=float(quality),size=np.ptp(hull,axis=0),
                      axis=vec,line=line,diameter=thick,flow=False,
                      edge=bool((hull.min(0)<=1).any() or (hull.max(0)>=[W-1,H-1]).any()))
    return best


def primary_line(v):
    cap=cv2.VideoCapture(str(v['video']))
    roi=np.round(v['roi']).astype(int)
    span=np.linalg.norm(roi[2:])
    position=roi[:2]+.5*roi[2:]
    velocity=np.zeros(2)
    gap=0
    rows=[]
    side=None
    try:
        for i in range(v['n']):
            ok,frame=cap.read()
            if not ok:
                raise ValueError('Incomplete RGB decode')
            if not i:
                model=initialize(frame,roi)
                if model is None:
                    break
                axis=model[-1]
                reference=frame.copy() if v.get('calibrated',False) else None
            fingers=None
            if i and 'touch' in v:
                near=np.take(v['uv'][i],[4,8,12],axis=1)
                probability=np.nan_to_num(v['touch'][i])
                distance=np.linalg.norm(near-position,axis=2).min(1)
                possible=v['obs'][i]&(probability>.65)&(distance<.48*span)
                if side is not None and (not v['obs'][i,side] or probability[side]<.35):
                    side=None
                if side is None and possible.any():
                    side=int(np.argmin(np.where(possible,distance,np.inf)))
                if side is not None:
                    fingers=near[side]
            guess=position+velocity
            if fingers is not None and np.linalg.norm(guess-fingers.mean(0))>.55*span:
                guess=fingers.mean(0)
            hit=find(frame,model,guess,axis,span,gap,reference,roi,fingers)
            if fingers is None and i and gap:
                again=find(frame,model,roi[:2]+.5*roi[2:],model[-1],span,0,reference,roi)
                if again and again['score']>.45 and (hit is None or hit['score']<again['score']):
                    hit=again
            if hit is not None and hit['score']>=.065:
                velocity=.65*(hit['center']-position)+.35*velocity
                position=hit['center']
                axis=hit['axis']
                hit['background']=None
                gap=0
                rows.append(hit)
            else:
                if not i:
                    break
                gap+=1
                velocity*=.4
                rows.append(None)
    finally:
        cap.release()
    return rows


def track_line(v):
    rows=primary_line(v)
    if not rows:
        from recovery import recover
        return recover(v,thin=True)
    return rows


def axis_fit(views,rows,size,prior):
    """Intersect back-projected centreline planes; visible intervals bound the centre."""
    from geometry import ray,project
    from stereo import canonical
    if any(r is None for r in rows):
        return None
    normals=[]
    endpoints=[]
    for v,r in zip(views,rows):
        end=r['center']+np.array([-.5,.5])[:,None]*r['line']*r['axis']
        u=ray(v,end)
        norm=np.cross(*u)
        if np.linalg.norm(norm)<1.e-5:
            return None
        normals.append(norm/np.linalg.norm(norm))
        endpoints.append(end)
    axis=np.cross(*normals)
    if np.linalg.norm(axis)<.20:
        return None
    axis/=np.linalg.norm(axis)
    origin=np.linalg.solve(np.vstack([*normals,axis]),
            [normals[0]@views[0]['T'],normals[1]@views[1]['T'],0.])
    intervals=[]
    for v,end in zip(views,endpoints):
        u=ray(v,end)
        u/=np.linalg.norm(u,axis=1,keepdims=True)
        denom=1.-(u@axis)**2
        if np.min(denom)<.075:
            continue
        delta=v['T']-origin
        t=(delta@axis-(u@axis)*(u@delta))/denom
        intervals.append(np.sort(t))
    if not intervals:
        return None
    interval=np.array(intervals)
    observed=np.ptp(interval)
    if not .36*size[2]<observed<1.38*size[2]:
        return None
    t=.5*(interval.min()+interval.max())
    p=origin+t*axis
    err=[]
    for v,r,end in zip(views,rows,endpoints):
        if ((p-v['T'])@v['R'])[0]<=0:
            return None
        pred=project(v,p+np.array([-.5,.5])[:,None]*size[2]*axis)
        along=(end-pred.mean(0))@r['axis']
        over=np.maximum(abs(along)-.5*np.linalg.norm(pred[0]-pred[1]),0)
        diameter=v['F']*size[0]/((p-v['T'])@v['R'])[0]
        if np.max(over)>1.8*diameter or not .23<r['diameter']/diameter<2.3:
            return None
        err.append(float(np.max(over)/diameter))
    if abs(axis@prior[:,0])>.98:
        base=prior[:,1]
    else:
        base=prior[:,0]
    cross=np.cross(axis,base)
    cross/=np.linalg.norm(cross)
    rot=canonical(np.stack((np.cross(cross,axis),cross,axis),axis=1),prior,'cylinder')
    return p,rot,err,float(observed/size[2])

