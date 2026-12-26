"""Exercise S4 control boundaries without access to any game source or labels."""
import argparse
import copy
from cycle4 import generate, load, check_cycle
from cycle3 import Path, event_gate, put, np, csv, digest
from check3 import table


def verify(pair,boundary,clips,output):
    output.mkdir(parents=True,exist_ok=False)
    rows=table(pair/"series.csv")
    info=load(clips/"manifest.json")
    spec=load(boundary)
    assert info["version"]=="S4" and digest(boundary)==info["source"]["boundaryHash"]
    assert digest(pair/"series.csv")==info["source"]["pairHash"]
    data=event_gate(rows)
    event=check_cycle(rows,data,spec["result"])
    motion=table(clips/"Motion.csv")
    evidence=table(clips/"ownership.csv")
    controls=table(clips/"motion_events.csv")
    assert [x["event"] for x in controls]==["touch","grip","lift","apex","land","release","withdraw"]
    assert len(motion)==len(rows)==len(evidence)
    xyz=np.array([[float(r[k]) for k in ("dx","dy","dz")] for r in motion])
    should_hold=[event["attach"]<=i<event["detach"] for i in range(len(rows))]
    assert should_hold==[r["phase"]=="2" for r in motion]==[r["attached"]=="1" for r in evidence]
    assert np.allclose(xyz[:event["departure"]],0.)
    assert xyz[event["departure"],2]>0.
    assert np.allclose(xyz[event["return"]:,2],0.)
    assert np.ptp(xyz[event["return"]:],axis=0).max()==0.
    # Controls are compared against the frozen input only, never a game log.
    tests={}
    for key in ("cut_air","cut_support","unknown_release","no_lift","reverse","no_attach",
                "uncertain","missing_detach","early_detach","bad_source"):
        shortened=copy.deepcopy(rows)
        target=copy.deepcopy(spec)
        current=target["result"]
        if key=="cut_air":
            shortened=shortened[:data["mark"]["lift"]+1]
        elif key=="cut_support":
            shortened=shortened[:data["mark"]["land"]+1]
        elif key=="unknown_release":
            for r in shortened[data["mark"]["release"]:]:
                r["hand_source"]="missing"
                r["direct_a"]=r["direct_b"]=0
        elif key=="no_lift":
            for r in shortened:
                r["dz"]="0"
        elif key=="reverse":
            current["return_to_support"]["frame"]=0
        elif key=="no_attach":
            del current["attach"]
        elif key=="uncertain":
            current["uncertain_windows"]={"attach":True}
        elif key=="missing_detach":
            del current["detach"]
        elif key=="early_detach":
            current["detach"]["recommended_frame"]=event["departure"]
        elif key=="bad_source":
            target["source"]["series.csv"]="mismatch"
        directory=output/key
        directory.mkdir()
        put(directory/"boundary.json",target)
        source=pair
        if shortened!=rows:
            with (directory/"series.csv").open("x",encoding="utf8",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(shortened)
            if key.startswith("cut_"):
                assert table(directory/"series.csv")==rows[:len(shortened)]
            source=directory
        result=generate(None,None,source,directory/"boundary.json",None,directory/"result")
        assert result["status"]=="rejected"
        assert [x.name for x in (directory/"result").iterdir()]==["rejected.json"]
        if key.startswith("cut_"):
            assert "缺少独立事件证据" in result["reason"]
        tests[key]=result
    put(output/"report.json",dict(verified=event,controlledFrames=sum(should_hold),
                                  inputHash=digest(pair/"series.csv"),negative=tests))
    print("PASS",len(tests),"negative cases. Ownership frames",sum(should_hold))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("pair","boundary","clips","output"):
        parser.add_argument(arg,type=Path)
    verify(**vars(parser.parse_args()))
