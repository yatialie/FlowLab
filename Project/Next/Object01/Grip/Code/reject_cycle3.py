"""Retain complete per-frame fields while shortening an observed clip at its own events."""
import argparse
import csv
from cycle3 import Path, EVENTS, digest, event_gate, generate, put


def probe(pair, output):
    output.mkdir(parents=True,exist_ok=False)
    path=pair/"series.csv"
    with path.open(encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        rows=list(reader)
        columns=reader.fieldnames
    marks=event_gate(rows)["mark"]
    report={"input":digest(path),"columns":columns,"observations":len(rows),"cases":[]}
    for name in ("lift","land","lost_after_land","stationary","wrong_order"):
        if name in ("lift","land"):
            part=rows[:marks[name]+1]
            expected="缺少独立事件证据"
        elif name=="lost_after_land":
            part=[r if i<=marks["land"] else dict(r,hand_source="missing",direct_a="0",direct_b="0")
                  for i,r in enumerate(rows)]
            expected="缺乏手部可见"
        elif name=="stationary":
            part=[dict(r,dz="0",support_gap_cm="0") for r in rows]
            expected="无持续抬高"
        else:
            part=[r.copy() for r in rows]
            land,lift=marks["land"],marks["lift"]
            part[land]["events"]=part[land]["events"].replace(EVENTS["land"],EVENTS["lift"])
            part[lift]["events"]=part[lift]["events"].replace(EVENTS["lift"],EVENTS["land"])
            expected="事件次序"
        folder=output/name
        folder.mkdir()
        with (folder/"series.csv").open("x",encoding="utf8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=columns)
            writer.writeheader()
            writer.writerows(part)
        if name in ("lift","land"):
            with (folder/"series.csv").open(encoding="utf8") as f:
                assert list(csv.DictReader(f))==rows[:marks[name]+1]
        result=generate(None,None,folder,None,folder/"check")
        assert result["status"]=="rejected" and expected in result["reason"],result
        assert [p.name for p in (folder/"check").iterdir()]==["rejected.json"]
        report["cases"].append(dict(name=name,frames=len(part),out=result))
    put(output/"cases.json",report)
    print(report["cases"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair", type=Path)
    parser.add_argument("output", type=Path)
    probe(**vars(parser.parse_args()))
