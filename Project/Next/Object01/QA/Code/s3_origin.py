"""CupLab S3 provenance. Only aggregate checks and file digests leave this script."""
import argparse
import csv
from datetime import datetime
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from qa_common import PROJECT, ROOT, RESULTS, Rotation, digest, named_dir, np, read_json, require, video


UE = RESULTS / "UE"
SRC = UE / "S3Source"
REF = SRC / "Reference"
QA = RESULTS / "QA"
OLD = UE / "Stage"
STAGE = UE / "S3Stage"
ORIGIN = REF / "Origin"
ARCHIVE = ("UE-pose.bin","runtime.csv","Render.log","bones.txt","Verified.json","UE.mp4")
# These are hashes of the two inspected camera-only insertions, plus the following source lines.
# Neither clip names nor recorded poses are used to select or tune a tracker.
INSERTIONS = {
    "Source/CupLab/CupMode.cpp": (
        "949c49286fb561bcf9f60ec0977f7ce7729193e73a95e6d32a129f06d421e1d7",
        "cbd5554c49ae71ce455a7cb49b9cb83ac20067968f4210a2bc49abbaf5471d89"),
    "Source/CupLab/CupProof.cpp": (
        "0d712b14a762e8d5e34290ddf8a67205148bf8fd5054befea05b3cb95787d28f",
        "be08edc6b7d3bfe4f85d5f34580ea01c83c564db52aead4139f69b04625054e4"),
}
PROJECTION_READBACK = [
    ("abeff0629b7063580f40df941c911f0b7d2ad6fe15535cb028ff7cf1e8f1672c",
     "f36565aa906a9ce83851cfa6a3f27de6b4c40946faa161b6039e0463b5b19417"),
    ("17a3a3f0400d74f249f2557f9f4c8d355283bfb0a43418ce40a638b1c6117938",
     "be08edc6b7d3bfe4f85d5f34580ea01c83c564db52aead4139f69b04625054e4"),
]


def sha(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def normal_file(p):
    if not p.is_file() or p.stat().st_size==0:
        raise FileNotFoundError("缺件或仍在生成")
    require(p.resolve()==p.absolute() and p.resolve().is_relative_to(ROOT), "文件不在独立工作区")
    return p


def sign(p):
    before=normal_file(p).stat()
    value=digest(p)
    after=p.stat()
    require((before.st_mtime_ns,before.st_size)==(after.st_mtime_ns,after.st_size),"读取期间文件变化")
    return value


def signatures(files):
    return {f.relative_to(ROOT).as_posix():sign(f) for f in sorted(files)}


def baseline():
    # The pre-existing project and its old staged source must match each other.
    files=[Path("CupLab.uproject")]
    for part in ("Config","Source"):
        files.extend(p.relative_to(OLD) for p in (OLD/part).rglob("*") if p.is_file() and p.name!="S1Probe.h")
    require(set(INSERTIONS).issubset({p.as_posix() for p in files}),"R1 源码未完整保留")
    expected={}
    for rel in files:
        old=sign(OLD/rel)
        require(old==sign(PROJECT/"UE"/rel),"R1 存档与原工作源码不一致")
        expected[rel.as_posix()]=old
    for f in sorted((OLD/"Content/Watch").glob("*.uasset")):
        expected[f.relative_to(OLD).as_posix()]=sign(f)
    require(any(k.endswith("SK_Contour8.uasset") for k in expected),"缺原手模")
    for name in ("Normal","Small"):
        expected["InputClips/"+name+".ahp"]=sign(RESULTS/"Grip/R01"/(name+".ahp"))
    extra=[UE/"R1-Normal/UE-pose.bin",UE/"R1-Normal/runtime.csv",
           ROOT/"Deliveries/FlowLab-Object01/Play.cmd",OLD/"Binaries/Win64/UnrealEditor-CupLab.dll"]
    expected.update(signatures(extra))
    archived=signatures([UE/("R1-"+name)/f for name in ("Normal","Small") for f in ARCHIVE])
    return {"original":expected,"earlierProof":archived}


def insertion(old,new,allowed):
    a,b=old.splitlines(),new.splitlines()
    changes=[x for x in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if x[0]!="equal"]
    if not changes or any(ch[0]!="insert" or ch[1]>=len(a) for ch in changes):
        return False
    actual=[(sha("\n".join(b[j:k])),sha(a[i].strip())) for _,i,_,j,k in changes]
    return actual==[allowed] or (allowed==INSERTIONS["Source/CupLab/CupProof.cpp"] and actual==PROJECTION_READBACK)


def verify_origin(seal):
    before=read_json(normal_file(seal/"report.json"))
    require(before.get("kind")=="seal" and before.get("status")=="已记录","不是 QA 的 R1 签名")
    current=baseline()
    require(current==before["data"],"相对 QA 首次签名，旧成果有变化")
    manifest=read_json(normal_file(ORIGIN/"sha256.json"))
    declared={k.replace("\\","/"):v for k,v in manifest.items()}
    require(len(declared)==len(manifest) and declared==current["original"],"UE 来源清单与独立签名不同")
    for name,value in declared.items():
        if name.startswith(("Results/","Deliveries/")):
            continue
        if name.startswith(("Source/","Config/")) or name=="CupLab.uproject":
            require(sign(ORIGIN/name)==value,"R1 快照内容不符")
        if name in INSERTIONS:
            require(insertion((ORIGIN/name).read_text("utf-8-sig"),
                              normal_file(STAGE/name).read_text("utf-8-sig"),INSERTIONS[name]),
                    "S3 拍摄源码差异超出已核实的镜头与测量插入")
        else:
            require(sign(STAGE/name)==value,"拍摄副本静态内容不符")
    expected={n for n in declared if n.startswith(("Config/","Source/","Content/Watch/","InputClips/"))}
    seen={p.relative_to(STAGE).as_posix() for f in ("Config","Source","Content/Watch","InputClips")
          for p in (STAGE/f).rglob("*") if p.is_file()}
    require(expected==seen,"副本新增或缺少源码、配置、手势或角色文件")
    return dict(originalEntries=len(declared),reviewedInsertions=len(INSERTIONS),
                manifestSha256=sign(ORIGIN/"sha256.json"),sealSha256=sign(seal/"report.json"),
                stage=signatures([STAGE/n for n in INSERTIONS]))


def pose_rows(folder,n):
    names=normal_file(folder/"bones.txt").read_text("utf-8-sig").splitlines()
    require(len(names)==66 and len(set(names))==66 and names[0]=="wrist_R","骨名缺失或重复")
    dtype=np.dtype([("frame","<i4"),("bones","<f4",(66,7))])
    p=normal_file(folder/"UE-pose.bin")
    require(p.stat().st_size==n*dtype.itemsize,"手骨记录长度错误")
    rows=np.fromfile(p,dtype=dtype)
    require(np.array_equal(rows["frame"],np.arange(n)) and np.isfinite(rows["bones"]).all(),"骨骼流断帧或数值异常")
    require(np.allclose(np.linalg.norm(rows["bones"][:,:,3:],axis=2),1.,atol=1e-4),"骨骼四元数异常")
    return rows["bones"].astype(float)


def check_calibration(data, side, measured, vid):
    require(set(data)=={"n","fps","width","height","cameras"} and set(data["cameras"])=={"A","B"},
            "相机信息包含未声明字段")
    require(data["n"]==vid["frames"] and data["fps"]==vid["fps"] and
            [data["width"],data["height"]]==vid["size"],"相机规格与视频不同")
    cam=data["cameras"][side]
    require(set(cam)=={"position","xyzw","K","hfov"},"标定条目含未声明字段")
    w,h=vid["size"]
    f=.5*w/np.tan(np.radians(measured[0,8])*.5)
    for key,expected in [("position",measured[0,1:4]),("xyzw",measured[0,4:8]),
                         ("hfov",measured[0,8]),("K",[[f,0,w/2],[0,f,h/2],[0,0,1]])]:
        value=np.asarray(cam[key],float)
        require(value.shape==np.shape(expected) and np.allclose(value,expected,atol=1e-5,rtol=0),
                "静态标定与实机镜头不一致")


def source_view(side):
    folder=REF/side
    log=normal_file(folder/"Render.log").read_text("utf-8-sig",errors="replace")
    if "LogExit: Exiting." not in log:
        raise FileNotFoundError("拍摄进程未结束")
    require(all(flag in log for flag in ("-game","-S3Camera","O1 READY mode=scripted","O1 DONE"))
            and "-FromS2" not in log and ": Error:" not in log,"未确认 R1 独立游戏拍摄、命令或日志异常")
    movie=normal_file(SRC/"Input"/(side+".mp4"))
    require(sign(movie)==sign(folder/"View.mp4"),"交给识别的视频与拍摄文件不同")
    meta=video(movie)
    n=meta["frames"]
    require((n,meta["fps"],meta["size"])==(170,30.,[1920,1440]),"来源录制规格不符")
    require(f"O1 DONE frames={n}" in log,"视频与日志帧数不符")
    with normal_file(folder/"runtime.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f,strict=True))
    require(len(rows)==n and all(int(r["frame"])==i for i,r in enumerate(rows)),"源轨迹帧序异常")
    bones=pose_rows(folder,n)
    wrist=np.asarray([[float(r["w"+k]) for k in "xyz"] for r in rows])
    require(np.max(np.linalg.norm(wrist-bones[:,0,:3],axis=1))<.001,"源手腕与实机骨骼不同步")
    measured=np.atleast_2d(np.loadtxt(normal_file(folder/"measured.csv"),delimiter=",",encoding="utf-8-sig"))
    require(measured.shape==(n,9) and np.isfinite(measured).all() and
            np.array_equal(measured[:,0],np.arange(n)),"实测镜头记录不完整")
    require(np.allclose(np.linalg.norm(measured[:,4:8],axis=1),1,atol=1e-5) and
            np.all((measured[:,8]>0)&(measured[:,8]<180)),"相机参数异常")
    require(np.allclose(measured[:,1:],measured[0,1:],atol=1e-5,rtol=0),"实测机位不固定")
    frames=np.atleast_2d(np.loadtxt(normal_file(folder/"frames.csv"),delimiter=","))
    require(len(frames)==n and np.array_equal(frames[:,0],np.arange(n)) and
            np.all(frames[:,2:4]==meta["size"]) and np.max(abs(frames[:,5:7]))<1e-4,
            "录屏序号、分辨率或相机视图回读不一致")
    cal=normal_file(SRC/"Auxiliary"/(side+".csv"))
    with cal.open(encoding="utf-8-sig") as handle:
        require(handle.readline().strip()=="frame,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov","标定列含非相机字段")
        values=np.loadtxt(handle,delimiter=",")
    require(np.array_equal(values,measured),"外送相机表和实机不一致")
    check_calibration(read_json(normal_file(SRC/"Auxiliary/cameras.json")),side,measured,meta)
    previous=UE/"R1-Normal"
    require((previous/"UE-pose.bin").read_bytes().startswith((folder/"UE-pose.bin").read_bytes())
            and sign(previous/"bones.txt")==sign(folder/"bones.txt"),"原动画骨骼不匹配")
    with (previous/"runtime.csv").open(encoding="utf-8-sig",newline="") as stream:
        prior=list(csv.DictReader(stream,strict=True))
    keep=lambda row:{k:v for k,v in row.items() if not k.startswith("eye_")}
    require(len(prior)>=n and all(keep(x)==keep(y) for x,y in zip(prior[:n],rows,strict=True)),
            "非镜头字段与原演出连续前段不一致")
    return meta,rows,bones,measured


def verify_pair():
    files={f.name for f in (SRC/"Input").rglob("*") if f.is_file()}
    if not {"A.mp4","B.mp4"}<=files:
        raise FileNotFoundError("待两路输入落地")
    require(files=={"A.mp4","B.mp4"} and len(list((SRC/"Input").iterdir()))==2,"输入目录混入非视频资料")
    aux=SRC/"Auxiliary"
    require({p.name for p in aux.iterdir()}-{"v2"}=={"A.csv","B.csv","cameras.json"},"相机目录混入非标定资料")
    a,rows_a,joints_a,cam_a=source_view("A")
    b,rows_b,joints_b,cam_b=source_view("B")
    require(all(a[k]==b[k] for k in ("frames","size","fps")) and a["sha256"]!=b["sha256"],"双机视频规格不符或同片")
    require(np.linalg.norm(cam_a[0,1:4]-cam_b[0,1:4])>.01,"没有有效双机基线")
    require(np.allclose(joints_a,joints_b,atol=.0001,rtol=0),"两机位不是同一骨骼轨迹")
    keys=("phase","slot","attached","key","grip","cx","cy","cz","cqx","cqy","cqz","cqw")
    require(all(all(x[k]==y[k] for k in keys) for x,y in zip(rows_a,rows_b,strict=True)),
            "两机位的动作或道具不同步")
    evidence=[REF/side/f for side in "AB" for f in ("runtime.csv","bones.txt","UE-pose.bin",
              "Render.log","measured.csv","frames.csv","View.mp4")]
    return dict(samePerformance=True,distinctViews=True,calibrationOnly=True,contiguousR1Prefix=True,
                sha256=signatures(evidence+[p for p in aux.iterdir() if p.is_file()]+list((SRC/"Input").iterdir())),
                mediaHashes=[a["sha256"],b["sha256"]],
                scope="仅源拍摄和文件对应关系，不代表自动识别或验收通过")


def projection_test(row,q,cam,w,h):
    """Project static camera rays through the UE row-vector world-to-clip matrix and published K."""
    projection,view,vp=row[8:].reshape(3,4,4)
    basis=Rotation.from_quat(q).as_matrix()
    require(np.allclose(view[:3,:3],basis[:,[1,2,0]],atol=1e-5,rtol=0),"视图基向量不符")
    # Points are defined without using actor, cup or any of the submitted detections.
    rays=np.array([[z,x*z,y*z] for z in (30.,80.) for x in (-.20,0.,.20) for y in (-.15,0.,.15)])
    points=row[5:8]+rays@basis.T
    clip=np.c_[points,np.ones(len(points))]@vp
    require(np.all(clip[:,3]>0),"无效校准射线")
    uv=(clip[:,:2]/clip[:,3:4]*[1,-1]+1)*[w/2,h/2]
    K=np.asarray(cam["K"],float)
    require(K.shape==(3,3) and np.isfinite(K).all() and np.allclose(K[2],[0,0,1]),"无效内参")
    pin=rays[:,[1,2,0]]*[1,-1,1]@K.T
    residual=np.linalg.norm(uv-pin[:,:2]/pin[:,2:],axis=1).max()
    require(residual<=.01,"内参与 UE 视图投影矩阵不一致")
    require(np.array_equal(cam["projection"],projection) and np.array_equal(cam["world_to_clip"],vp),
            "公布的投影矩阵不是实机读数")
    effective=float(np.degrees(2*np.arctan2(w*.5,K[0,0])))
    require(abs(effective-cam["hfov"])<1e-6,"有效水平视角不符")
    return dict(nominalDeg=cam["nominal_hfov"],effectiveDeg=effective,maxProjectionPx=float(residual))


def verify_v2():
    frozen=read_json(normal_file(QA/"S3SourceCheck01/report.json"))
    pair=next(r["details"] for r in frozen["data"] if r["check"]=="源视频与独立回读")
    require(verify_pair()["sha256"]==pair["sha256"],"原视频、原标定或来源记录已变化")
    aux=SRC/"Auxiliary/v2"
    data=read_json(normal_file(aux/"cameras.json"))
    require(set(data)=={"cameras","n","fps","width","height"} and set(data["cameras"])=={"A","B"} and
            (data["n"],data["fps"],data["width"],data["height"])==(170,30,1920,1440),"标定范围异常")
    report={}
    files=[aux/"cameras.json"]
    for side in "AB":
        stage=UE/"S3Lens02/Reference"/side
        f=normal_file(stage/"projection.csv")
        proj=np.loadtxt(f,delimiter=",",encoding="utf-8-sig")
        require(proj.shape==(170,56) and np.isfinite(proj).all() and np.array_equal(proj[:,0],np.arange(170))
                and (proj[:,1:5]==[0,0,1920,1440]).all() and np.max(np.ptp(proj[:,1:],axis=0))<=1e-8,
                "实际投影记录断帧、裁剪或存在未声明运动")
        require(sign(stage/"measured.csv")==sign(REF/side/"measured.csv"),"投影复录不是同一机位")
        raw=np.loadtxt(stage/"measured.csv",delimiter=",",encoding="utf-8-sig")
        cam=data["cameras"][side]
        require(set(cam)=={"position","xyzw","K","hfov","nominal_hfov","projection","world_to_clip"},
                "非相机标定字段")
        require(np.allclose(raw[:,1:4],proj[:,5:8],rtol=0,atol=1e-7) and
                np.array_equal(np.r_[cam["position"],cam["xyzw"],cam["nominal_hfov"]],raw[0,1:]),
                "更正版改变了相机外参或名义视角")
        with normal_file(aux/(side+".csv")).open(encoding="utf8") as stream:
            require(stream.readline().strip()=="frame,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov","相机列错误")
            changed=np.loadtxt(stream,delimiter=",")
        require(changed.shape==raw.shape and np.allclose(changed[:,:8],raw[:,:8],rtol=0,atol=1e-8)
                and np.allclose(changed[:,8],cam["hfov"],rtol=0,atol=1e-8),"更正表并非只换视角")
        report[side]=projection_test(proj[0],raw[0,4:8],cam,1920,1440)
        files.extend([aux/(side+".csv"),f,stage/"measured.csv"])
    report["sha256"]=signatures(files)
    return report


def run(args):
    checks=[("R1 静态来源",baseline)] if args.seal else [
        ("R1 与拍摄副本",lambda:verify_origin(named_dir(QA,args.verify))),
        ("源视频与独立回读",verify_pair),("UE 实际投影及 v2 额外标定",verify_v2)]
    rows=[]
    for name,fn in checks:
        try:
            rows.append(dict(check=name,state="已核",details=fn()))
        except FileNotFoundError:
            rows.append(dict(check=name,state="待测",reason="缺少完整文件或仍在录制"))
        except (ValueError,TypeError,IndexError,KeyError,RuntimeError,csv.Error,OSError,subprocess.SubprocessError):
            # Keep exact row contents, times and scene values out of preparation messages and logs.
            rows.append(dict(check=name,state="异常",reason="文件格式、签名或时序核查不一致，冻结后查明"))
    code=1 if any(r["state"]=="异常" for r in rows) else 3 if any(r["state"]=="待测" for r in rows) else 0
    report=dict(kind="seal" if args.seal else "preflight",created=datetime.now().astimezone().isoformat(),
                status="已记录" if code==0 else "异常" if code==1 else "待测",tool=sign(Path(__file__).resolve()),
                data=rows[0]["details"] if args.seal and not code else rows)
    if args.save:
        require(re.fullmatch("S3[A-Za-z0-9_-]*",args.save),"批次须为 S3 开头的单层目录名")
        out=named_dir(QA,args.save)
        out.mkdir(parents=True,exist_ok=False)
        with (out/"report.json").open("x",encoding="utf8") as f:
            json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
        print(out/"report.json")
    for row in rows:
        print(row["check"],row["state"])
    return code


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seal",action="store_true",help="首次记录本机旧工程签名")
    group.add_argument("--verify",help="用 QA 下指定的 S3 来源批次比对，不重建签名")
    parser.add_argument("--save",help="只允许 QA/S3* 新目录，省略时仅打印摘要")
    sys.exit(run(parser.parse_args()))
