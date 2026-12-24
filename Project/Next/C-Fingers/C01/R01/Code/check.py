"""Read-only acceptance and fallback checks for the personal model, using the existing regression."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np
from take import RUN,REVIEW,load,read,norm,split,desktop
from shape import unpack,compatible
from c01_profile import apply
from metrics import turns,Measure
from UI04.palm import world
from play import readback

def test(src):
    take=read()
    a,b,m,f,d,aux,old,ev,focal=take
    profile=RUN/"Stereo/hands.local.json"
    form=json.loads(profile.read_text(encoding="utf8"))
    shape=unpack(form)
    valid=f["valid"]
    direct=valid&~f["secondary"]
    prev={**f,"camera":old["camera"]}
    assert all(compatible(shape,d,a,direct))
    assert not any(compatible((shape[0]*1.5,shape[1]),d,a,direct))
    assert not any(compatible(shape,d,a,np.zeros_like(direct)))
    def call(path,link=m,events=ev):
        return apply(path,d,a,f,prev,events,aux,b,link,focal)
    assert call(None)[0] is prev
    assert call(profile,None)[0] is prev
    assert call(profile,{**m,"common":np.zeros_like(m["common"])})[0] is prev
    assert call(profile,events=[{"t":-1}])[0] is prev
    with TemporaryDirectory(dir=RUN) as tmp:
        path=Path(tmp)/"fault.json"
        for edit in ({"units":"mm"},{"schema":"unknown"},{"sides":{}},{"order":[]},None):
            path.write_text(json.dumps({**form,**edit}) if edit else "{",encoding="utf8")
            assert call(path)[0] is prev
    cap=load(src/"Capture.npz")
    fresh,status=call(profile)
    assert status=="C01.1",status
    assert np.array_equal(fresh["valid"],valid)
    assert np.array_equal(fresh["camera"][:,:,0],prev["camera"][:,:,0])
    deviation=norm(fresh["camera"]-cap["camera_m"]*100)[valid].max()*10
    assert deviation<.001
    assert np.allclose(world(fresh["camera"],d)[valid],cap["world_m"][valid]*100)
    z=readback(src)
    lengths=norm(np.diff(split(z),axis=3))
    assert np.nanmax(np.nanstd(lengths,axis=0))<.0001
    angles=turns(z)
    assert np.max(abs(angles-turns(fresh["camera"]))[valid])<.05
    print("PROFILE and FALLBACK PASS / replay max difference mm",deviation,flush=True)
    base=readback(desktop())
    common=valid&(angles[:,:,0,0]>10)&(turns(base)[:,:,0,0]>10)
    print("common non-straight MCP",int(common.sum()))
    for v in (base,z):
        dirs=np.diff(v[:,:,1:5],axis=2)
        dirs/=norm(dirs)[...,None].clip(.0001)
        normal=np.cross(dirs[:,:,0],dirs[:,:,1])
        normal/=norm(normal)[...,None].clip(.0001)
        twist=np.rad2deg(np.arcsin((normal*dirs[:,:,2]).sum(-1).clip(-1,1)))
        print("off-plane median p90",np.percentile(abs(twist)[common],[50,90]))
    assert len(Measure(take).good.nonzero()[0])==324
    print("PASS masks, metre trajectory, fixed segment lengths and UE turns")

if __name__=="__main__":
    test(RUN/sys.argv[1])
