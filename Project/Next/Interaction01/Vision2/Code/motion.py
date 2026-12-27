"""Local optical flow and independent background motion. No colours or templates."""
import cv2
import numpy as np


def follow(prev,curr,region,object_region=False):
    points=cv2.goodFeaturesToTrack(prev,90 if object_region else 140,.007,5 if object_region else 13,
                                   mask=region,blockSize=5)
    if points is None or len(points)<6:
        return None
    settings=dict(winSize=(17,17),maxLevel=3,
                  criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,15,.05))
    now,visible,err=cv2.calcOpticalFlowPyrLK(prev,curr,points,None,**settings)
    old,back,_=cv2.calcOpticalFlowPyrLK(curr,prev,now,None,**settings)
    good=(visible&back).ravel().astype(bool)&(err.ravel()<24.)&(np.linalg.norm(old-points,axis=2).ravel()<1.4)
    x,y=points[good,0],now[good,0]
    if len(x)<6:
        return None
    transform,inside=cv2.estimateAffinePartial2D(x,y,method=cv2.RANSAC,ransacReprojThreshold=2.,
                                              maxIters=150,confidence=.99,refineIters=5)
    if transform is None:
        return None
    inliers=inside.ravel().astype(bool)
    scale=np.linalg.norm(transform[0,:2])
    if inliers.sum()<6 or inliers.mean()<.48 or not .70<scale<1.42:
        return None
    return transform,x[inliers]


def search(prev,curr,row,uv,scale):
    # Mask the object's neighbourhood and hand motion for the global flow.
    H,W=prev.shape
    hull=np.round(row['hull']*scale).astype('i')
    obj=cv2.fillConvexPoly(np.zeros_like(prev),hull,255)
    bg=255-cv2.dilate(obj,np.ones((15,15),np.uint8))
    for hand in uv:
        if np.isfinite(hand).all():
            pts=np.round(hand*scale).astype('i')
            x,y,w,h=cv2.boundingRect(pts)
            margin=max(w,h)//4
            cv2.rectangle(bg,(x-margin,y-margin),(x+w+margin,y+h+margin),0,-1)
    global_motion=follow(prev,curr,bg)
    background=None
    if global_motion is not None:
        matrix,inliers=global_motion
        if np.all(np.ptp(inliers,axis=0)>np.array([W,H])*.24):
            background=matrix.copy()
            background[:,2]/=scale
    local=follow(prev,curr,obj,True)
    if local is None:
        return background,None
    matrix,inliers=local
    coverage=np.ptp(inliers,axis=0)/(row['size']*scale)
    if coverage.min()<.26 or coverage.max()<.48:
        return background,None
    new=row['hull']@matrix[:,:2].T+matrix[:,2]/scale
    extent=np.ptp(new,axis=0)
    ctr=(new.max(0)+new.min(0))*.5
    if not np.all((ctr>=0)&(ctr*scale<[W,H])):
        return background,None
    predicted=dict(hull=new,center=ctr,size=extent,score=float(np.prod(coverage.clip(0,1))),
                   flow=True,flow_points=len(inliers),
                   edge=bool((new.min(0)<=0).any() or (new.max(0)*scale>=[W,H]).any()))
    return background,predicted
