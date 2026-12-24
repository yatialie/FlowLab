"""Adapt rotations to Manny before UE estimates reach. Keep metric capture read-only."""
import sys
import json
from take import RUN, load, np, split, norm, unit, basis, desktop, dump
from UI04.observations import static_hand, fill
from contact import place
from metrics import turns

def adapted(x,valid,events,surface=False):
    # FlowBridge estimates scale using wrist -> MCP -> PIP -> DIP on the four long fingers.
    # Feeding it the final target rest offsets avoids a second adjustment of wrist depth.
    y=fill(x,valid)
    base,segments=static_hand()
    dirs=unit(np.diff(split(y),axis=3))
    z=y.copy()
    z[:,:,1::4]=z[:,:,:1]+base@basis(y).swapaxes(-1,-2)
    for i in range(3):
        z[:,:,2+i::4]=z[:,:,1+i::4]+dirs[:,:,:,i]*segments[...,i,None]
    assert np.allclose(basis(z)[valid],basis(y)[valid],atol=.00001)
    if surface:
        from manny_contact import solve_contact
        result=solve_contact(z,events)
    else:
        result=place(z,events)
    assert np.array_equal(result[:,:,0][valid],x[:,:,0][valid])
    assert np.max(abs(turns(y)-turns(result))[valid])<.01
    length=(norm(result[:,:,5::4]-result[:,:,:1])+norm(np.diff(split(result),axis=3))[:,:,1:,:2].sum(-1)).sum(-1)
    expected=(norm(base[:,1:])+segments[:,1:,:2].sum(-1)).sum(-1)
    assert np.max(abs(length[valid]-np.broadcast_to(expected,length.shape)[valid]))<.0001
    return np.where(valid[...,None,None],result,np.nan)

if __name__=="__main__":
    folder=RUN/sys.argv[1]
    capture=load(folder/"Capture.npz")
    valid=capture["valid"]
    events=json.loads((desktop()/"Fingertips.json").read_text(encoding="utf8"))["events"]
    surface="--surface" in sys.argv
    y=adapted(capture["camera_m"]*100,valid,events,surface)
    with (folder/("MannySurface.npz" if surface else "MannyTargets.npz")).open("xb") as dst:
        np.savez_compressed(dst,cm=y,valid=valid,definition="Manny target only; original camera_m preserved")
    print("Manny targets",valid.sum(0),flush=True)
