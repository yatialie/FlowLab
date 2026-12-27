"""First-frame appearance and temporally associated silhouettes. No object or title labels."""
import cv2
import numpy as np
from motion import search


def seed(im,roi,fixed=False):
    x,y,w,h=roi
    # Model the colours that have high support inside, and not in the immediate surround.
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    inner=hsv[y:y+h,x:x+w]
    z=np.zeros(im.shape[:2],np.uint8)
    z[max(0,y-h//2):y+3*h//2,max(0,x-w//2):x+3*w//2]=1
    z[y:y+h,x:x+w]=0
    surrounding=hsv[z>0]
    def bins(px):
        hue,s,v=px.reshape(-1,3).T
        return np.bincount(hue[s>=12],minlength=180)/max(1,len(s))
    a,b=bins(inner),bins(surrounding)
    scores=sum(np.roll(a-.55*b,i) for i in range(-3,4))
    mode=int(scores.argmax())
    H,S,V=inner.astype(int).transpose(2,0,1)
    support=(abs((H-mode+90)%180-90)<=6)&(S>=12)
    if scores[mode]>.11 and support.mean()>.12:
        s0,v0=np.median(S[support]),np.median(V[support])
        # Well-separated chroma can carry the association through shadows.
        # For subtle tints luminance remains an essential discriminator.
        chromatic=s0>=.24*255
        angular=(9 if fixed else 7) if chromatic else 5
        floor=(.22 if fixed else .40) if chromatic else .76
        minimum=(.34 if fixed else .62) if chromatic else .55
        def mask(im):
            h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_BGR2HSV))
            return ((abs((h.astype(np.int16)-mode+90)%180-90)<=angular)&
                    (s>max(9,minimum*s0))&(v>floor*v0)).astype(np.uint8)
    else:
        vals=np.bincount((V//12).ravel(),minlength=22)
        near=np.bincount((surrounding[:,2]//12),minlength=22)
        b0=np.argmax(vals/V.size-near/max(1,len(surrounding)))
        selected=(V//12)==b0
        if not selected.any():
            return lambda a: np.zeros(a.shape[:2],np.uint8)
        v0,s0=np.median(V[selected]),np.median(S[selected])
        def mask(im):
            h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_BGR2HSV))
            return ((abs(v.astype(float)-v0)<max(17,.18*v0))&(abs(s.astype(float)-s0)<30)).astype(np.uint8)
    return mask


def detect(frame,mask,prior,extent,gap,reference=None,roi=None):
    H,W=frame.shape[:2]
    span=np.linalg.norm(extent)
    r=span*min(2,.95+gap*.16)
    a,b=np.maximum((prior-r).astype(int),0)
    c,d=np.minimum((prior+r).astype(int),[W,H])
    if a>=c or b>=d:
        return None
    binary=mask(frame[b:d,a:c])
    if reference is not None:
        # Remove similar static background imagery only for a calibrated,
        # stationary camera. Keep portions of the first-frame target region.
        difference=cv2.absdiff(reference[b:d,a:c],frame[b:d,a:c])
        keep=difference.max(axis=2)>15
        x,y,w,h=roi
        keep[max(0,y-b):max(0,y+h-b),max(0,x-a):max(0,x+w-a)]=True
        binary[~keep]=0
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3))
    binary=cv2.morphologyEx(binary,cv2.MORPH_OPEN,kernel)
    binary=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,kernel,iterations=2)
    contours,_=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE,offset=(a,b))
    candidates=[]
    for cnt in contours:
        x,y,w,h=cv2.boundingRect(cnt)
        size=np.array([w,h])
        area=cv2.contourArea(cnt)
        if min(size)<3 or area<max(30,.018*np.prod(extent)) or area<.12*w*h:
            continue
        center=np.array([x+.5*w,y+.5*h])
        distance=np.linalg.norm(center-prior)/span
        change=abs(np.log(np.linalg.norm(size)/span))
        if distance>.65+min(gap*.08,.48) or change>1.2:
            continue
        score=(area/np.prod(extent))**.32*np.exp(-4*distance-1.25*change)
        candidates.append((score,cnt,center,size))
    if not candidates:
        return None
    score,cnt,center,size=max(candidates,key=lambda x:x[0])
    # Reunite disjoint pieces only inside the predicted footprint.
    selected=[cnt]
    for s,c,p,wh in candidates:
        if c is cnt:
            continue
        if (s>.28*score and np.all(abs(p-prior)+wh*.5<=.58*extent)
                and np.any(abs(p-center)<.28*(size+wh))):
            selected.append(c)
    hull=cv2.convexHull(np.vstack(selected)).reshape(-1,2)
    x,y,w,h=cv2.boundingRect(hull)
    center=np.array([x+.5*w,y+.5*h])
    return dict(center=center,size=np.array([w,h]),score=float(score),flow=False,
                hull=hull,edge=x<=1 or x+w>=W-1 or y<=1 or y+h>=H-1)


def primary(v):
    cap=cv2.VideoCapture(str(v['video']))
    factor=min(1.,900/max(v['size']))
    dim=np.round(v['size']*factor).astype(int)
    roi=np.round(np.asarray(v['roi'])*factor).astype(int)
    roi[2:]=np.minimum(roi[2:],dim-roi[:2])
    size=roi[2:].astype(float)
    center=roi[:2]+size*.5
    velocity=np.zeros(2)
    gap=0
    rows=[]
    cv2.setRNGSeed(1)
    previous=None
    flow_count=0
    try:
        for i in range(v['n']):
            ok,im=cap.read()
            if not ok:
                raise ValueError('Incomplete RGB decode')
            if factor<1:
                im=cv2.resize(im,tuple(dim),interpolation=cv2.INTER_LINEAR)
            if not i:
                fixed=v.get('calibrated',False)
                reference=im.copy() if fixed else None
                lo=np.maximum(roi[:2]-roi[2:]//4,0)
                hi=np.minimum(roi[:2]+roi[2:]+roi[2:]//4,dim)
                if np.ptp(im[lo[1]:hi[1],lo[0]:hi[0]].reshape(-1,3),axis=0).max()<7:
                    break
                mask=seed(im,roi,fixed)
            hit=detect(im,mask,center+velocity,size,gap,reference,roi)
            gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
            bg,local=None,None
            if rows and rows[-1] is not None and not v['cuts'][i]:
                bg,local=search(previous,gray,rows[-1],v['uv'][i-1],factor)
            previous=gray
            if hit is not None:
                for key in ('center','size','hull'):
                    hit[key]=hit[key]/factor
                if not i:
                    ratio=hit['size']*factor/size
                    if np.max(ratio)>1.55 or np.min(ratio)<.24 or hit['score']<.22:
                        hit=None
                elif local is not None:
                    drift=np.linalg.norm(hit['center']-local['center'])/np.linalg.norm(local['size'])
                    hit['flow_difference']=float(drift)
                    if drift>.33 and hit['score']<.36:
                        hit=None
                if hit is not None and hit['score']<.075:
                    hit=None
            if hit is None and local is not None and flow_count<round(.10*v['fps']):
                hit=local
                flow_count+=1
            elif hit is not None:
                flow_count=0
            if hit is not None:
                hit['background']=bg
                velocity=.4*velocity+.6*(hit['center']*factor-center)
                center=hit['center']*factor
                size=.55*size+.45*np.maximum(hit['size']*factor,.56*size)
                gap=0
            else:
                velocity*=.45
                gap+=1
                if not i:
                    break
            rows.append(hit)
    finally:
        cap.release()
    return rows


def track(v):
    rows=primary(v)
    if not rows:
        from recovery import recover
        return recover(v)
    return rows
