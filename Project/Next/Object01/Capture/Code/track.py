"""Track a coloured rigid object from one manually selected image ROI.

No time annotations, skeletons, rendered transforms or file-specific parameters.
Only image-space measurements. Scores describe evidence, not probabilities.
"""
import argparse
import csv
import json
from pathlib import Path
import time

import cv2
import numpy as np
from extract import checksum


class Tracker:
    def __init__(self, im, rect):
        x, y, w, h = (int(v) for v in rect)
        if min(w,h)<8 or min(x,y)<0 or x+w>im.shape[1] or y+h>im.shape[0]:
            raise ValueError('Choose a visible front face in the initial image')
        self.xy = np.array([x+w*.5, y+h*.5])
        self.wh = np.array([w,h],float)
        self.seed = self.wh.copy()
        self.velocity = np.zeros(2)
        self.gap = 0
        self.previous = None
        hsv = cv2.cvtColor(im[y:y+h,x:x+w], cv2.COLOR_BGR2HSV)
        keep = (hsv[...,1] > 24) & (hsv[...,2] > 13)
        if keep.sum() < .15*w*h:
            raise ValueError('Not enough chroma. This tracker requires coloured objects.')
        h0 = np.bincount(hsv[...,0][keep],minlength=180)
        self.hue = int(np.argmax(h0))
        delta = np.abs((hsv[...,0][keep].astype(int)-self.hue+90)%180-90)
        self.h_range = int(np.clip(np.median(delta)+1,2,8))
        near = keep & (np.abs((hsv[...,0].astype(int)-self.hue+90)%180-90)<=7)
        sat, val = np.median(hsv[near,1:],0)
        patch=im[y:y+h,x:x+w].astype(float)
        self.color=np.median(patch[near],axis=0)
        self.color /= self.color.max()
        self.smin = max(22,int(.46*sat))
        self.vrange = (max(12,int(.54*val)),min(255,int(val*1.28+3)))
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5,5))

    def update(self, im):
        w,h = self.wh
        scale = np.linalg.norm(self.wh)
        center = self.xy + self.velocity
        gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        if self.previous is not None:
            region=np.zeros_like(gray)
            p0=np.maximum(0,self.xy-self.wh*.85).astype(int)
            p1=np.minimum(gray.shape[::-1],self.xy+self.wh*.85).astype(int)
            cv2.rectangle(region,tuple(p0),tuple(p1),255,-1)
            points=cv2.goodFeaturesToTrack(self.previous,48,.002,5,mask=region)
            if points is not None and len(points)>=3:
                now,ok,_=cv2.calcOpticalFlowPyrLK(self.previous,gray,points,None,winSize=(21,21),maxLevel=4)
                back,rev,_=cv2.calcOpticalFlowPyrLK(gray,self.previous,now,None,winSize=(21,21),maxLevel=4)
                use=((ok&rev).ravel().astype(bool)&(np.linalg.norm(back-points,axis=2).ravel()<2.5))
                if use.sum()>=3:
                    delta=np.median((now-points)[use,0],axis=0)
                    if np.linalg.norm(delta)<2*scale:
                        center=self.xy + delta
        self.previous=gray
        margin = max(60.,scale*min(1.65,1.45+.08*self.gap))
        x0,y0 = np.maximum(0,center-margin).astype(int)
        x1,y1 = np.minimum(im.shape[1::-1],center+margin).astype(int)
        if x1<=x0 or y1<=y0:
            return self.lost()
        roi=im[y0:y1,x0:x1]
        hsv = cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
        hue = np.abs((hsv[...,0].astype(np.int16)-self.hue+90)%180-90)
        chroma=roi.astype(np.float32)/np.maximum(1,hsv[...,2,None])
        difference=np.max(np.abs(chroma-self.color.astype(np.float32)),axis=2)
        mask = ((hue<=max(self.h_range,4)) & (difference<.059) & (hsv[...,1]>=self.smin) &
                (hsv[...,2]>=self.vrange[0]) & (hsv[...,2]<=self.vrange[1])).astype(np.uint8)
        binary = cv2.morphologyEx(mask,cv2.MORPH_OPEN,self.kernel)
        binary = cv2.morphologyEx(binary,cv2.MORPH_CLOSE,self.kernel,iterations=2)
        contours,_ = cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        best = None
        for cnt in contours:
            x,y,cw,ch=cv2.boundingRect(cnt)
            wh = np.array([cw,ch],float)
            if min(wh)<7 or np.prod(wh)<.26*np.prod(self.seed) or np.any(wh>7*self.seed):
                continue
            occupancy = cv2.contourArea(cnt)/np.prod(wh)
            if occupancy < .22 or not .21<cw/ch<2.45:
                continue
            pos = np.array([x+x0,y+y0])+wh*.5
            distance = np.linalg.norm(pos-center)/scale
            size = np.linalg.norm(np.log(wh/self.wh))
            if distance>min(1.6,1.+.2*self.gap) or size>1.75:
                continue
            score = (.43+.57*min(1,occupancy/.74))*np.exp(-.92*distance-.43*size)
            if score>=.22 and (best is None or score>best[0]):
                best = (score,pos,wh)
        if best is None:
            if self.gap < 3:
                self.xy=center
            return self.lost()
        score,pos,wh=best
        self.velocity=.52*self.velocity+.48*(pos-self.xy)
        self.xy=pos
        # Preserve search scale when a vertical obstruction cuts the visible body in two.
        prior=np.maximum(wh,np.array([.78*wh[1]*self.seed[0]/self.seed[1],.55*wh[0]*self.seed[1]/self.seed[0]]))
        self.wh=.5*self.wh+.5*np.maximum(prior,.7*self.wh)
        self.gap=0
        edge=bool(np.any(pos-wh*.5<2) or np.any(pos+wh*.5>=np.array(im.shape[1::-1])-2))
        return [*pos,*wh,score*(.5 if edge else 1),int(edge)]

    def lost(self):
        self.gap+=1
        self.velocity*=.6
        return [None]*4+[0,0]


def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rgb',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--roi',type=int,nargs=4,required=True,metavar=('X','Y','W','H'))
    parser.add_argument('--at',type=int,default=0,help='First unambiguous reference image ordinal')
    args=parser.parse_args()
    start=time.perf_counter()
    cv2.setNumThreads(1)
    cap=cv2.VideoCapture(str(args.rgb))
    n=int(cap.get(7))
    fps=cap.get(5)
    rows=[None]*n
    if not 0<=args.at<n:
        raise ValueError('Invalid initialization frame')
    for step in (1,-1):
        if step<0 and not args.at:
            continue
        cap.set(1,args.at)
        for i in range(args.at,n if step==1 else -1,step):
            if step<0:
                cap.set(1,i)
            ok,frame=cap.read()
            if not ok:
                raise ValueError(f'Cannot read frame {i}')
            if i==args.at:
                tracker=Tracker(frame,args.roi)
            rows[i]=[i,i/fps,*tracker.update(frame)]
    cap.release()
    args.out.mkdir(parents=True,exist_ok=False)
    with (args.out/'track.csv').open('x',newline='',encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow('frame time_s u v w h evidence edge'.split())
        w.writerows(rows)
    summary=dict(frames=n,fps=fps,initial_roi=args.roi,initial_frame=args.at,hue=tracker.hue,dh=tracker.h_range,
                 sha256=checksum(args.rgb),visible=sum(bool(r[6]) for r in rows),
                 seconds=time.perf_counter()-start,algorithm=checksum(Path(__file__)))
    (args.out/'track.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(summary)


if __name__=='__main__':
    run()
