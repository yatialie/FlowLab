"""Check original UE RGB against the actual normalized model input timeline."""
import cv2
from library import *
def inspect(report,output):
    q={}
    for c in read(report/'results.json')['cases']:
        k=c['id'];j=ROOT/'Runs'/read(report/'results.json')['run']/k
        if k[0]=='B':src=j/'Solve/input/input_30fps.mp4'
        else:src=Path(read(next((j/'UserRuns').glob('Near-*/input.json')))['prepared'])
        assert src.is_file()
        a=cv2.VideoCapture(str(j/'input.mp4'));b=cv2.VideoCapture(str(src))
        assert a.get(5)==b.get(5)==30 and a.get(7)==b.get(7)==c['frames']
        errs=[]
        for i in range(c['frames']):
            x=a.read()[1];y=b.read()[1]
            errs.append(cv2.absdiff(cv2.resize(x,(192,108),interpolation=3),cv2.resize(y,(192,108),interpolation=3)).mean())
        assert max(errs)<3
        q[k]=dict(frames=c['frames'],maxThumbnailDiff=float(max(errs)),prepared=sha(src))
        a.release();b.release()
    print('MAX',max(v['maxThumbnailDiff'] for v in q.values()))
    save(output,q)
if __name__=='__main__':inspect(ROOT/'Report',ROOT/'Audit/prepared.json')
