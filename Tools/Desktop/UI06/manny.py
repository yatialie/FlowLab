"""Fit a single camera origin to Manny. Never scale the hand distances or edit sensor output."""
import json
from pathlib import Path
import numpy as np

def fit_origin(points,valid):
    # Match the optical origin and arm definitions of FlowBridge/BakeCapture.cpp.
    # Moving both the eye and *every* joint by a constant preserves relative hand motion.
    profile=Path(__file__).resolve().parents[3]/"Hands/LensLab/QA/neutral.json"
    pose=json.loads(profile.read_text(encoding="utf-8-sig"))
    bones=dict(zip(pose["bones"],np.asarray(pose["transforms"])[:,:3]))
    norm=lambda v:np.linalg.norm(v,axis=-1)
    limits=[]
    for h,s in enumerate(("l","r")):
        wrist=points[valid[:,h],h,0]
        if len(wrist)==0:continue
        shoulder,elbow,hand=[bones[b+"_"+s] for b in ("upperarm","lowerarm","hand")]
        length=norm(elbow-shoulder)+norm(hand-elbow)-.02
        vec=wrist[:,[0,2,1]]*[-1.,1.,-1.]+np.array([0.,12.,160.])-shoulder
        radial=length**2-(vec[:,0]**2+vec[:,2]**2)
        # Points beyond the shoulder's lateral reach cannot be fixed by a depth shift.
        limits.extend((np.sqrt(radial[radial>0])-vec[radial>0,1]).tolist())
    if len(limits)<6:return 0.
    near=float(np.min(points[...,0,2][valid]))
    # One rigid fit per take, robust to isolated bad wrists. Leave the near plane clear.
    room=max(0.,min(14.,near-15.))
    return float(np.clip(np.percentile(limits,0.5)-.5,-room,0.))
