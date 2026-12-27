"""An ROI is a search hint. Require image boundaries or registered, cross-checked texture."""
import cv2
import numpy as np
from motion import search


def shape_row(hull, image_size, score, method, thin=False):
    hull=np.asarray(hull,float)
    extent=np.ptp(hull,axis=0)
    if len(hull)<3 or min(extent)<2 or cv2.contourArea(hull.astype('f'))<12:
        return None
    center=(hull.max(0)+hull.min(0))*.5
    row=dict(center=center,hull=hull,size=extent,score=float(score),
             edge=bool((hull.min(0)<1).any() or (hull.max(0)>=image_size-1).any()),
             flow=False,background=None,recovery=method)
    if thin:
        _,(w,h),a=cv2.minAreaRect(hull.astype('f'))
        if min(w,h)<1. or max(w,h)<1.65*min(w,h):
            return None
        angle=np.deg2rad(a+(90 if w<h else 0))
        row.update(axis=np.array([np.cos(angle),np.sin(angle)]),line=max(w,h),diameter=min(w,h))
    return row


def distributions(lab,zone):
    # A small quantized Lab histogram retains multiple surface appearances.
    pixels=lab.astype(np.int32)
    bins=(pixels[:,:,0]//16)*256+(pixels[:,:,1]//16)*16+pixels[:,:,2]//16
    weights=[]
    for inside in (True,False):
        f=np.bincount(bins[zone==inside],minlength=4096)
        weights.append(f/max(1,f.sum()))
    a,b=weights
    return (a[bins]+.0002)/(a[bins]+b[bins]+.0004)


def candidate_masks(tile,region):
    x,y,w,h=region
    H,W=tile.shape[:2]
    zone=np.zeros((H,W),bool)
    zone[y:y+h,x:x+w]=True
    if np.count_nonzero(~zone)<16:
        return
    lab=cv2.cvtColor(cv2.GaussianBlur(tile,(3,3),0),cv2.COLOR_BGR2LAB)
    ring=lab[~zone].astype(float)
    # Use distances to observed background, including neutral or dark colours.
    baseline=np.median(ring,axis=0)
    mad=np.maximum(4.,1.48*np.median(np.abs(ring-baseline),axis=0))
    delta=np.linalg.norm((lab-baseline)/mad,axis=-1)
    hist=distributions(lab,zone)
    score=np.uint8(np.minimum(delta,8)*30)
    _,contrast=cv2.threshold(score,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)
    masks=[('contrast',(contrast>0)&(delta>1.6)),('mixture',hist>.70)]
    # Edge-only proposals remain available for textured surroundings or a
    # foreground with the same average intensity as its surround.
    gray=cv2.cvtColor(tile,cv2.COLOR_BGR2GRAY)
    grad=cv2.magnitude(cv2.Sobel(gray,cv2.CV_32F,1,0),cv2.Sobel(gray,cv2.CV_32F,0,1))
    high=float(np.clip(np.percentile(grad,85),12.,120.))
    edges=cv2.Canny(gray,.4*high,high,L2gradient=True)
    for channel in cv2.split(lab)[1:]:
        edges|=cv2.Canny(channel,8.,24.,L2gradient=True)
    close=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5))
    boundaries=cv2.dilate(edges,close)
    masks.append(('outline',edges>0))
    for name,raw in masks:
        binary=cv2.morphologyEx(raw.astype('uint8'),cv2.MORPH_CLOSE,close)
        yield name,binary,boundaries


def segments(im,center,extent,thin=False,initial=False):
    """Score actual contours. Never synthesize a detection from the rectangle."""
    wh=np.array(im.shape[1::-1])
    span=np.linalg.norm(extent)
    margin=np.maximum(.4*extent,.19*span)
    start=np.maximum(0,np.floor(center-.5*extent-margin).astype(int))
    end=np.minimum(wh,np.ceil(center+.5*extent+margin).astype(int))
    if min(end-start)<7:
        return None
    patch=im[start[1]:end[1],start[0]:end[0]]
    scale=min(1.,320./max(patch.shape[:2]))
    if scale<1.:
        patch=cv2.resize(patch,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    # Uniform, including completely dark, images provide no localization.
    spread=np.ptp(patch.reshape(-1,3),axis=0)
    if np.max(spread)<7:
        return None
    origin=np.maximum(0,np.round((center-extent*.5-start)*scale).astype(int))
    dims=np.minimum(np.round(extent*scale).astype(int),np.array(patch.shape[1::-1])-origin)
    if min(dims)<3:
        return None
    best=None
    for method,binary,edge in candidate_masks(patch,(*origin,*dims)):
        contours,_=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for points in sorted(contours,key=cv2.contourArea,reverse=True)[:15]:
            if len(points)<3:
                continue
            hull=cv2.convexHull(points).reshape(-1,2)
            area=cv2.contourArea(hull)
            sz=np.ptp(hull,axis=0)
            if min(sz)<2 or area<max(12.,np.prod(dims)*(.018 if thin else .075)):
                continue
            full=hull.astype(float)/scale+start
            ratio=np.ptp(full,axis=0)/extent
            location=(full.max(0)+full.min(0))*.5
            shift=np.linalg.norm(location-center)/span
            if initial:
                if shift>.29 or max(ratio)>1.26 or min(ratio)<(.18 if thin else .36):
                    continue
            elif shift>.38 or max(ratio)>1.64 or min(ratio)<.22:
                continue
            if area/np.prod(sz)<(.038 if thin else .18):
                continue
            border=np.zeros_like(binary)
            cv2.polylines(border,[hull],True,1,1)
            support=float(np.mean(edge[border>0]>0))
            if support<.28 or (method=='outline' and support<.49):
                continue
            # Reject scattered texture fragments with little evidence around
            # the rest of their convex boundary.
            density=np.minimum(1.,cv2.contourArea(points)/area)
            if method!='outline' and density<.22:
                continue
            if np.count_nonzero(np.any((hull<1)|(hull>=np.array(binary.shape[1::-1])-1),axis=1))>.5*len(hull):
                continue
            error=np.abs(np.log(ratio)).mean()
            score=support**.6*np.exp(-2.3*shift-.75*error)*(.8+.2*density)
            if score<.24 or best is not None and score<=best['score']:
                continue
            hit=shape_row(full,wh,score,method,thin)
            if hit is not None:
                hit['boundary_fraction']=support
                best=hit
    return best


def template(gray,row):
    coords=row['hull']
    lo=np.maximum(0,np.floor(coords.min(0)).astype(int))
    hi=np.minimum(np.array(gray.shape[1::-1]),np.ceil(coords.max(0)).astype(int)+1)
    crop=gray[lo[1]:hi[1],lo[0]:hi[0]].copy()
    if min(crop.shape)<5 or crop.std()<6:
        return None
    return crop,coords-lo


def relocate(gray,keyframe,center,extent,gap):
    if keyframe is None:
        return None
    tile,points=keyframe
    wh=np.array(gray.shape[1::-1])
    radius=np.linalg.norm(extent)*min(2.1,.93+.13*gap)
    lo=np.maximum(0,(center-radius).astype(int))
    hi=np.minimum(wh,(center+radius).astype(int))
    if min(hi-lo)<5:
        return None
    field=gray[lo[1]:hi[1],lo[0]:hi[0]]
    if field.std()<4:
        return None
    result=None
    for scale in (1.,.80,1.22):
        sz=np.round(np.array(tile.shape[1::-1])*scale).astype(int)
        if min(sz)<4 or (sz>=hi-lo).any():
            continue
        patch=cv2.resize(tile,tuple(sz))
        if patch.std()<5:
            continue
        response=cv2.matchTemplate(field,patch,cv2.TM_CCOEFF_NORMED)
        _,match,_,at=cv2.minMaxLoc(response)
        if match<.76 or result is not None and match<=result[0]:
            continue
        a,b=at
        # Enforce uniqueness so regular patterns cannot cause an arbitrary jump.
        response[max(0,b-sz[1]//2):b+sz[1]//2+1,max(0,a-sz[0]//2):a+sz[0]//2+1]=-1.
        if response.max()>=match-.055:
            continue
        result=(match,lo+np.array(at)+points*scale)
    return result


def recover(v,thin=False):
    """Re-detect in a bounded search area. Allow delayed, repeatable initialization."""
    factor=min(1.,max(1000./max(v['size']),52./min(v['roi'][2:])))
    wh=np.round(v['size']*factor).astype(int)
    roi=np.asarray(v['roi'],float)*factor
    nominal=roi[2:].copy()
    origin=roi[:2]+nominal*.5
    prior=origin.copy()
    size=nominal.copy()
    vel=np.zeros(2)
    missing=0
    anchor=None
    recent=None
    rows=[]
    since_visual=0
    cap=cv2.VideoCapture(str(v['video']))
    try:
        for i in range(v['n']):
            ok,im=cap.read()
            if not ok:
                raise ValueError('Incomplete RGB decode during reacquisition')
            if factor<1:
                im=cv2.resize(im,tuple(wh),interpolation=cv2.INTER_AREA)
            gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
            previous=rows[-1] if rows and not v['cuts'][i] else None
            flow=None
            background=None
            expected=prior+vel
            if previous is not None:
                background,flow=search(prev_gray,gray,previous,v['uv'][i-1]*factor,1.)
                if flow is not None:
                    expected=flow['center']
            prev_gray=gray
            hit=None
            registration=None
            if previous is None and recent is not None:
                found=[r for j in (recent,anchor) if (r:=relocate(gray,j,expected,size,missing)) is not None]
                if found:
                    registration=max(found,key=lambda r:r[0])
                    expected=.5*(registration[1].max(0)+registration[1].min(0))
            if not rows or previous is None and recent is None:
                # The user hint has no identity information after a cut or a
                # prolonged blank interval, unless texture registration is possible.
                if missing<=v['fps'] and not v['cuts'][1:i+1].any():
                    hit=segments(im,origin,nominal,thin,True)
            else:
                predicted=flow['size'] if flow is not None else size
                hit=segments(im,expected,predicted,thin)
                if hit is not None and flow is not None:
                    delta=np.linalg.norm(hit['center']-expected)/np.linalg.norm(predicted)
                    if delta>.23 or np.max(abs(np.log(hit['size']/predicted)))>.58:
                        hit=None
                if i and v['cuts'][i] and registration is None:
                    hit=None
                if missing and registration is None and hit is not None:
                    jump=np.linalg.norm(hit['center']-expected)/np.linalg.norm(size)
                    if jump>.21 or hit['score']<.47 or missing/v['fps']>.40:
                        hit=None
                if hit is None and registration is not None:
                    hit=shape_row(registration[1],wh,registration[0],'keyframe',thin)
                    if hit is not None:
                        hit['flow']=True
                if hit is None and flow is not None and since_visual<max(1,round(.10*v['fps'])):
                    hit=shape_row(flow['hull'],wh,flow['score'],'flow',thin)
                    if hit is not None:
                        hit.update(flow=True,flow_points=flow['flow_points'])
            if hit is not None:
                hit['background']=background
                vel=.3*vel+.7*(hit['center']-prior)
                prior=hit['center']
                size=hit['size']
                missing=0
                if hit['flow']:
                    since_visual+=1
                else:
                    since_visual=0
                    if recent is None or hit['score']>.55:
                        sample=template(gray,hit)
                        if sample is not None:
                            recent=sample
                            if anchor is None:
                                anchor=sample
            else:
                vel*=.35
                missing+=1
            rows.append(hit)
    finally:
        cap.release()
    # Never publish an isolated rectangle or unsupported delayed appearance.
    edges=np.diff(np.r_[False,[r is not None for r in rows],False].astype(int))
    for a,b in np.flatnonzero(edges).reshape(-1,2):
        if b-a<2 or not any(not r['flow'] for r in rows[a:b]):
            rows[a:b]=[None]*(b-a)
    for hit in rows:
        if hit is not None:
            for k in ('center','size','hull','line','diameter'):
                if k in hit:
                    hit[k]=hit[k]/factor
            if hit['background'] is not None:
                hit['background'][:,2]/=factor
    return rows
