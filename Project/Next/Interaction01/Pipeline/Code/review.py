"""Publish one offline, relocatable evidence index. No network, generated media or frame edits."""
import json
import os
from pathlib import Path
import tempfile
import sys
from urllib.parse import quote

HERE = Path(__file__).resolve().parent


def render(out, job_path, job, report, validated):
    def url(path):
        try:
            return quote(Path(os.path.relpath(path, out)).as_posix(), safe="/-_.")
        except ValueError:  # Windows: an input on another drive has no relative path.
            return path.as_uri()

    def link(file, name, meta):
        return dict(url=url(file), label=name, width=meta["width"], height=meta["height"])

    cameras = []
    for i,source in enumerate(report.get("sources", [])):
        relative = f"hands/{i}/input.mp4"
        signed = report["stages"].get(f"hands/{i}",{}).get("files",{})
        file = out/relative if signed.get(relative)==source["sha256"] else job_path.parent/job["views"][i]["video"]
        cameras.append(link(file,f"机位 {i+1}",source))
    movie = link(out/"ue/UE.mp4","独立 UE 回放",validated["ue"]) if "ue" in validated else None
    demo = link(out/"play/UE.mp4","按键实录",validated["play"]) if "play" in validated else None
    vision, clip = validated.get("vision"), validated.get("transfer")
    frames = report.get("frames",0)
    confidence = {"observed":2, "estimated":1, "missing":0}
    samples = []
    changes = []
    for i in range(frames):
        sample = {"raw":[rows[i] for rows in validated.get("hands",[])]}
        if vision:
            frame = vision["samples"][i]
            sample["prop"] = confidence[frame["prop"]]
            for side in "LR":
                h = frame[side]
                sample[side] = [confidence[h["hand"]],h["phase"]]
        if clip:
            sample.update(owner=clip["object"]["owner"][i],visible=clip["object"]["visible"][i],
                          hands=[clip["hands"][s][i] for s in "LR"])
        if not samples or sample != samples[-1]:
            changes.append(i)
        samples.append(sample)
    waits = clip["controls"]["wait_frames"] if clip else []
    files = [{"name":"批次与签名","url":"pipeline.json"}]
    for stage in report["stages"].values():
        for file in stage.get("files",{}):
            if Path(file).name in {"Performance.ahp","UE.mp4","Hands.npz","solve.json","clip.json","runtime.csv"}:
                files.append(dict(name=file,url=url(out/file)))
    data = dict(cameras=cameras, movie=movie, demo=demo, samples=samples, changes=changes, waits=waits,
                frames=frames, fps=report.get("fps"), files=files, status=report["status"],
                stages={key:value["status"] for key,value in report["stages"].items()},
                space=vision["space"] if vision else None, reasons=report["reasons"])
    payload = json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    page = (HERE/"review.html").read_text(encoding="utf8")
    page = page.replace("@@CSS@@",(HERE/"review.css").read_text(encoding="utf8"))
    page = page.replace("@@JS@@",(HERE/"review.js").read_text(encoding="utf8")).replace("@@DATA@@",payload)
    with tempfile.NamedTemporaryFile(delete=False,dir=out) as f:
        f.write(page.encode("utf8"))
    Path(f.name).replace(out/"Review.html")


def rebuild(out, path):
    """Reissue only the page from the signed batch, without invoking any solver."""
    sys.path.insert(0,str(HERE))
    import checks
    from pipeline import exclusive
    checks.regular(out/"pipeline.json")
    with exclusive(out):
        report=checks.read(out/"pipeline.json")
        checks.require(report["status"]!="running" and report["version"]==1, "批次仍在运行或版本错误")
        job,sources=checks.inputs(path)
        checks.require(report["input"]==checks.signature([job,sources]), "批次输入已变化")
        result={"hands":[]}
        for name,stage in report["stages"].items():
            if stage["status"] not in ("ok","partial","rejected"):
                continue
            for file,checksum in stage.get("files",{}).items():
                dest=(out/file).resolve()
                checks.require(dest.is_relative_to(out) and checks.sha(checks.regular(dest))==checksum,
                               "产物签名已变化")
            if name.startswith("hands/"):
                i=len(result["hands"])
                checks.require(name==f"hands/{i}","机位编号错误")
                _,states,_=checks.hands(out/name,sources[i],job["views"][i],stage["versions"])
                result["hands"].append(states)
            elif name in ("vision","transfer") and stage["status"]!="rejected":
                result[name]=checks.read(out/name/("solve.json" if name=="vision" else "clip.json"))
            elif name in ("ue","play"):
                result[name]=checks.runtime(out/name,sources[0],name=="play")
        render(out,path,job,report,result)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    rebuild(args.out.absolute(),args.job.absolute())
