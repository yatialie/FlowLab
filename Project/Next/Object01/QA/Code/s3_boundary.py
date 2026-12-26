"""Independent audit of the frozen supplemental candidate. Never updates the original score."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from qa_common import PROJECT, RESULTS, ROOT, np, read_json, require, table, write_report
from s3_audit import FPS, N, event_rows
from s3_metrics import one_to_one
from s3_origin import QA, REF, sign, signatures

BOUNDARY="fadee6fa0779bdf53ddf74164b88c9d537ddef967b36b1fdf6e8dd1666dafed0"
CONTROL="ca17f0d4fb48c6683f64ab5b6bea8ad0ff79640d44541a73e0ab732ddf260102"
RUNNER=r"""
import sys,os,json
from pathlib import Path
from dataclasses import asdict
import numpy as np
code,pair,lab=map(Path,sys.argv[1:])
sys.path.insert(0,str(code))
accepted={code/'boundary.py',code/'boundary_check.py',pair/'series.csv',pair/'summary.json',pair/'rays.npz'}
reads=set()
def audit(key,args):
    if key in ('subprocess.Popen','os.system','os.startfile','socket.connect','os.mkdir','os.rename','os.remove'):
        raise PermissionError(key)
    if key=='open' and isinstance(args[0],str):
        f=Path(args[0]).resolve()
        if f.is_relative_to(lab/'FlowHMR/runtime'):
            return
        if f not in accepted or ('w' in (args[1] or '') or '+' in (args[1] or '')):
            raise PermissionError("access outside frozen input")
        reads.add(f.name)
sys.addaudithook(audit)
import boundary as b
import boundary_check as bc
x=b.load(pair)
estimate=b.estimate(**x)
cases=bc.controls()
remap=bc.remap(x,estimate)
print(json.dumps(dict(result=estimate,policy=asdict(b.Policy()),controls=cases,remapped=remap,read=sorted(reads))))
"""


def evaluate(save):
    require(save.startswith("S3Boundary"),"单独使用 S3Boundary* 批次")
    folder=RESULTS/"Capture/S3-Boundary"
    pair=RESULTS/"Capture/S3-AB"
    code=PROJECT/"Capture/Code"
    main=folder/"boundary.json"
    tests=folder/"controls.json"
    require(sign(main)==BOUNDARY and sign(tests)==CONTROL,"补充批次变更")
    frozen,control=read_json(main),read_json(tests)
    require(sign(code/"boundary.py")==frozen["code_sha256"]==control["algorithm_sha256"] and
            sign(code/"boundary_check.py")==control["check_sha256"],"候选或测试代码变化")
    require(frozen["source"]=={name:sign(pair/name) for name in ("rays.npz","series.csv","summary.json")}
            and control["source_sha256"]==frozen["source"]["rays.npz"],"候选输入变化")
    require([Path(x) for x in frozen["command"]]==[p.relative_to(ROOT) for p in
            (code/"boundary.py",pair,folder)],"未登记的候选运行路径")
    env=dict(os.environ,CUDA_VISIBLE_DEVICES="-1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    run=subprocess.run([sys.executable,"-I","-B","-X","utf8","-c",RUNNER,str(code),str(pair),str(ROOT)],
                        cwd=code,env=env,capture_output=True,encoding="utf8",timeout=45)
    require(run.returncode==0,run.stderr[-500:])
    calc=json.loads(run.stdout)
    require(all(calc[k]==frozen[k] for k in ("result","policy")) and
            all(calc[k]==control[k] for k in ("controls","remapped")),"无法复现原冻结结果")
    # Only the parent process reads the scorer-side reference, after the candidate has exited.
    actual=sign(REF/"A/runtime.csv")
    seal=read_json(QA/"S3SourceCheck01/report.json")["data"][1]["details"]["sha256"]
    require(actual==seal[(REF/"A/runtime.csv").relative_to(ROOT).as_posix()],"评分参考变化")
    ref=event_rows(table(REF/"A/runtime.csv",N))
    mapping={"departure":("lift","frame"),"return_to_support":("land","frame"),
             "attach":("grip","recommended_frame"),"detach":("release","recommended_frame")}
    prediction=[]
    detail=[]
    for key,(name,field) in mapping.items():
        item=calc["result"][key]
        t,=[x[0] for x in ref if x[-1]==name]
        if item is None:
            detail.append(dict(name=name,ref=t,pred=None,delta=None,hit=False))
            continue
        k=item[field]
        require(0<=k<N and item["frames"][0]<=k<=item["frames"][1],"推荐索引越界")
        prediction.append((k,"R","cup",name))
        detail.append(dict(name=name,ref=t,pred=k,delta=k-t,hit=abs(k-t)<=2))
    def match(keys):
        return one_to_one([r for r in ref if r[-1] in keys],[r for r in prediction if r[-1] in keys],FPS)
    stats=dict(verified=signatures([main,tests,code/"boundary.py",code/"boundary_check.py"]),
               inputSha256=frozen["source"],sourceSha256=actual,reproduced=True,childReads=calc["read"],
               result=detail, all=match(("lift","land","grip","release")),
               support=match(("lift","land")),suggestedControl=match(("grip","release")),
               controls=len(calc["controls"]),remapped=len(calc["remapped"]),
               remapWithBoth=sum(bool(x.get("both_windows")) for x in calc["remapped"]),
               remapCandidates=sum(x["status"]=="candidate" for x in calc["remapped"]),
               limits="Controls and remaps are synthetic or same-waveform; not grip, UE, or clinical contact labels.")
    write_report(save,stats,{"events.csv":detail})
    print(json.dumps({k:stats[k] for k in ("result","controls","remapped","remapCandidates","remapWithBoth")}))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",required=True)
    evaluate(cli.parse_args().save)
