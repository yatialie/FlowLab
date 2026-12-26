"""Read-only CPU decoding of the original pair, raw pair and four fixed S3 replays."""
import argparse

from s3_origin import QA, UE, REF, SRC, sign
from s3_audit import CASES, N, FPS
from qa_common import named_dir, np, require, stats, video, write_report
import cv2


def review(name):
    require(name.startswith("S3"),"QA/S3 批次名不符")
    out=named_dir(QA,name)
    require(not out.exists(),"不可覆盖旧批次")
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    cv2.setUseOptimized(True)
    cases={k:(SRC/f"Input/{k}.mp4",REF/k) for k in "AB"}
    for k in "AB":
        folder=UE/"S3Raw"/f"S3-{k}2"
        cases["Raw"+k]=(folder/"UE.mp4",folder/"UE")
    for k in CASES:
        folder=UE/("S3-"+k)
        cases[k]=(folder/"UE.mp4",folder)
    rows=[{"frame":i} for i in range(N)]
    samples=(0,30,37,40,96,134,145,161,169)
    sheets,report={},{}
    for name_,(media,proof) in cases.items():
        meta=video(media)
        require(meta["frames"]==N and meta["fps"]==FPS,"视频时间基不符")
        ids=sorted(int(f.stem) for f in proof.glob("*.jpg") if f.stem.isdigit())
        require(ids==list(range(N)),"逐帧原图索引不完整")
        reader=cv2.VideoCapture(str(media),cv2.CAP_FFMPEG,
             [cv2.CAP_PROP_HW_ACCELERATION,cv2.VIDEO_ACCELERATION_NONE,cv2.CAP_PROP_N_THREADS,1])
        require(reader.isOpened(),"未能用 CPU 打开视频")
        errors=[]
        stills=[]
        try:
            for i in range(N):
                ok,rgb=reader.read()
                jpg=cv2.imread(str(proof/f"{i:06d}.jpg"))
                require(ok and jpg is not None and rgb.shape==jpg.shape,"录制帧缺件或大小不符")
                errors.append(float(cv2.absdiff(rgb,jpg).mean()))
                rows[i][name_]=errors[-1]
                if i in samples:
                    stills.append(cv2.resize(rgb,(320,240),interpolation=cv2.INTER_AREA))
            require(not reader.read()[0],"有额外视频帧")
        finally:
            reader.release()
        require(sign(media)==meta["sha256"],"读取期间视频变更")
        sheets[name_]=np.vstack(stills)
        report[name_]=dict(media=meta,simultaneousMeanAbsBGR255=stats(errors))
    report["sheetFrames"]=samples
    report["sheetColumns"]={"replays":["A",*CASES],"raw":["A","RawA","B","RawB"]}
    write_report(name,report,{"decode.csv":rows})
    for label,keys in report["sheetColumns"].items():
        img=np.hstack([sheets[k] for k in keys])
        require(cv2.imwrite(str(out/(label+".jpg")),img,[cv2.IMWRITE_JPEG_QUALITY,92]), "未能保存抽帧")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",required=True)
    review(parser.parse_args().save)
