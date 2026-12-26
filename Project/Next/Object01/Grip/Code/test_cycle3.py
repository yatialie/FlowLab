"""Controlled tests of event ordering and spatial adaptation, independent of production clips."""
from cycle3 import (Path,np,EVENTS,Incomplete,put,event_gate,cup_path,align,produce,
                    smooth,generate,VARIANTS)
from inspect_grip import unpack


def fixture(fps):
    t=np.arange(4*fps)/fps
    markers={"touch":.76,"grip":.96,"lift":1.18,"land":2.6,"release":2.83,"withdraw":3.18}
    events={round(v*fps):EVENTS[key] for key,v in markers.items()}
    hand=smooth((t-.23)/.65)*(1.-smooth((t-2.8)/.73))
    wave=np.clip((t-1.02)/1.58,0.,1.)
    z=12.*np.sin(wave*np.pi)**2
    raw=np.stack([-6.*z/12.,1.2*wave,z],axis=1)
    rows=[dict(frame=i,time_s=time,events=events.get(i,""),phase=2 if .9<time<2.83 else 0,
               dx=p[0],dy=p[1],dz=p[2],object_source="stereo",hand_source="stereo")
          for i,(time,p) in enumerate(zip(t,raw))]
    n=len(rows)
    truth_hand=raw+(1.-hand[:,None])*np.array([-13.,6.,1.])
    h=dict(world=truth_hand, xyz=np.ones(n,bool),angles=np.zeros((n,3)),fingers=np.zeros((n,21)),
           valid=np.ones(n,bool),source=np.full(n,"paired"),weights=np.full((2,n),.5))
    return rows,h


def main(output,library):
    output.mkdir(parents=True,exist_ok=False)
    rejected={}
    def reject(rows,name):
        try: event_gate(rows)
        except Incomplete as exc:
            rejected[name]=str(exc)
            return
        raise AssertionError(name)
    for fps in (30,60):
        rows,h=fixture(fps)
        sample=event_gate(rows)
        sample["horizontal"]=np.eye(3)
        m=sample["mark"]
        for key,ev in EVENTS.items():
            reject([dict(r,events="" if r["events"]==ev else r["events"]) for r in rows],str(fps)+"-no-"+key)
        reject([dict(r,hand_source="missing" if r["frame"]>=m["release"] else "stereo")
                for r in rows],str(fps)+"-lost")
        reject([dict(r,dz=0.) for r in rows],str(fps)+"-touch-only")
        reject([dict(r,object_source="missing" if m["lift"]+1<=r["frame"]<m["land"] else "stereo")
                for r in rows],str(fps)+"-long-object-gap")
        reject(rows[:m["land"]],str(fps)+"-truncated")
        reject([dict(r,events="") for r in rows],str(fps)+"-flyby")
        cup,_=cup_path(sample)
        assert not np.any(cup[:m["lift"]]) and not np.any(cup[m["land"]:,2])
        assert np.ptp(cup[m["land"]:],axis=0).max()==0.
        stage=align(sample,h,cup)
        assert stage["warp"][0]==stage["warp"][-1]==0.
        if fps==30:
            out=output/"Synthetic"
            out.mkdir()
            result=produce(sample,h,out,library,dict(source="controlled fixture only"))
            assert result["worldFreeDifferenceMm"]<.001
            assert np.allclose(result["positionOnlyAtHoldCm"],[3.5,5,0],atol=.0001)
            for k in VARIANTS:
                s=result["variants"][k]
                assert s["driftMm"]<.001 and s["relativeAngleDeg"]<.001
                assert s["hold"]["wall_bound_mm"]["min"]>0
                assert s["transition"]["wall_bound_mm"]["min"]>0
                assert s["hold"]["selfIntersectFrames"]+s["transition"]["selfIntersectFrames"]==0
                p,_,_,err=unpack(out/(k+".ahp"))
                assert err<.001 and len(p)==len(rows)
    put(output/"tests.json",dict(negativeCount=len(rejected),cases=rejected,positive=True))
    print("PASS",len(rejected),"rejections and 4 positive variants")


if __name__=="__main__":
    import sys
    main(Path(sys.argv[1]),Path(sys.argv[2]))
