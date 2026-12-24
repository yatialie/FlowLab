"""Package the on-device viewer without publishing the actor or the hand profile."""
from take import RUN,REVIEW,json
from pathlib import Path
from hashlib import sha256
import csv
import shutil
import sys

def build(src):
    content=Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    rows={}
    with (REVIEW/"Frames.csv").open(encoding="utf-8-sig") as f:
        for row in list(csv.reader(f))[1:]:
            rows[(row[0],int(row[1]),row[3])]=row
    assert len(rows)==2*2*675
    records=[]
    num=lambda val:float(val) if val else None
    states=dict(direct="主机检出",missing="无输出")
    states["inferred-wrist"]="腕部推算"
    for i in range(675):
        prev=rows["UI07",i,"R"]
        left=rows["C01",i,"L"]
        right=rows["C01",i,"R"]
        records.append([num(right[8]),num(prev[7]),num(right[7]),num(right[9]),num(right[10]),
                        states[left[4]],states[right[4]],int(right[11])])
    result=content.replace("__FRAMES__",json.dumps(records,ensure_ascii=False,allow_nan=False))
    manny=src/"MannySurface"
    film=json.loads((manny/"checked.json").read_text(encoding="utf-8"))["film"]
    assert film["videoFrames"]==675
    path=REVIEW/"Manny.mp4"
    if not path.exists():
        shutil.copyfile(manny/"Compare.mp4",path)
    assert sha256(path.read_bytes()).hexdigest()==film["videoHash"]
    (REVIEW/"Review.html").write_text(result,encoding="utf8")
    print("Packaged",len(records),records[642])

if __name__=="__main__":
    build(RUN/sys.argv[1])
