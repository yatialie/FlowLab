"""Scorer-side references. World UE centimetres -> camera right, down, forward."""
from pathlib import Path
import re

from qa_common import (ROOT, RESULTS, DIGITS, FLIP, cols, digest, matrices, norm, np,
                       read_json, require, spans, stats, table)


def project(cam, hfov, size):
    f = size[0] * .5 / np.tan(np.deg2rad(np.asarray(hfov))*.5)
    z = cam[..., 2:]
    return cam[..., :2] / np.where(z > 0, z, np.nan) * f.reshape(-1,1,1,1) + np.array(size)/2


def torch_camera(timing):
    # WatchMode::Show uses target-eye, then View.Roll. Showcase has no user offset.
    eye = timing[:, :3] * FLIP
    f = timing[:, 3:6]*FLIP - eye
    f /= norm(f)[:, None]
    r = np.cross([0,0,1], f)
    r /= norm(r)[:, None]
    up = np.cross(f, r)
    angle = np.deg2rad(timing[:, 7:8])
    c, s = np.cos(angle), np.sin(angle)
    return eye, np.stack([r*c-up*s, -up*c-r*s, f], axis=-1)


def torch_reference(vid):
    src = ROOT / "Hands/Take03"
    bone_path = src / "Build/bones.json"
    ue_path = src / "Review/ue.json"
    motion = src / "Build/motion.npz"
    timing_path = src / "NightShift/Content/Timing/Lamp.csv"
    asset = src / "NightShift/Content/Watch/AN_Focus.uasset"
    log = src / "Logs/Torch.log"
    require(vid["frames"] == 720 and vid["fps"] == 60 and vid["size"] == [2560,1440], "Torch 视频规格不符")
    names = read_json(bone_path)
    ue = np.asarray(read_json(ue_path), dtype=float)
    require(ue.shape == (721,36,3) and len(names) == len(set(names)) == 36, "Torch 骨骼规格错误")
    timing = np.loadtxt(timing_path, delimiter=",")
    require(timing.shape == (721,20) and np.isfinite(timing).all(), "Torch 镜头规格不符")
    text = log.read_text(encoding="utf8", errors="replace")
    marks = re.findall(r"PROOF (\d+) 2560 x 1440 at ([\d.]+)", text)
    require("ready samples=721" in text and "interactive=0" in text and
            [int(i) for i,_ in marks] == [*range(0,720,60),719] and
            all(abs(int(i)/60-float(t)) <= .000051 for i,t in marks), "Torch 实机抽查时间戳")
    with np.load(motion, allow_pickle=False) as z:
        p, rot, dirs = z["P"], z["Q"], z["dirs"]
        require(np.allclose(timing[:,:8], z["cams"], atol=1e-6, rtol=0), "拍摄镜头曲线不同")
    delta = norm(ue-p*FLIP) * 10
    require(np.max(delta)<.001 and np.allclose(np.linalg.det(rot),1,atol=1e-5), "UE 与旧骨架位置或旋转不一致")
    out = np.zeros((721, 2, 21, 3))
    for h,side in enumerate("LR"):
        out[:, h, 0] = ue[:, names.index("wrist_"+side)]
        for j,d in enumerate(DIGITS):
            indices = [names.index(d.title()+f"0{x}_"+side) for x in (1,2,3)]
            base = ue[:, indices]
            # No tip bone: apply the original last-segment vector, never fit to predictions.
            offsets = (rot[:,indices] @ (dirs[(j-1)%5]*[(-1 if h==0 else 1),1,1])[...,None])[...,0]*FLIP
            require(np.max(norm(np.diff(base,axis=1)-offsets[:,:2])) < .0002, "指段方向不符")
            out[:, h, j*4+1:j*4+4] = base
            out[:, h, j*4+4] = base[:,2] + offsets[:,2]
    eye, axes = torch_camera(timing)
    cam = (out-eye[:,None,None]) @ axes[:,None]
    info = dict(editorSamples=721, usedFrames=[0,719], endpointExcluded=720,
                gameClockChecks=len(marks), editorVsSourcePeakMm=delta.max(),
                reference="UE editor wrist + distal directions and endpoint lengths from original motion; no runtime bones",
                videoNote="0-based, 60 Hz, final fade in films.py retained",
                sha256={p.name:digest(p) for p in (ue_path,bone_path,motion,timing_path,log,asset,
                        src/"Tools/films.py",src/"NightShift/Source/NightShift/WatchMode.cpp")})
    return cam[:720],timing[:720,6],info


def morning_origin():
    root = Path("C:/一梦衡殇/YMHS59")
    stage = RESULTS / "UE/MorningStage"
    hashes = read_json(stage/"original.json")
    files = [k for k in hashes if k.startswith("Source/YMHS/Morning/")]
    require(all(f"Source/YMHS/Morning/{k}.cpp" in files for k in
                ("Early", "DormCast", "Appearance", "Kinematics", "MorningFlow")), "缺第08场原始来源")
    require(all((root/k).resolve().is_relative_to(root.resolve()) and digest(root/k)==hashes[k] for k in files),
            "原工程与隔离副本来源清单不一致")
    return dict(originalSourceCount=len(files), originalManifest=digest(stage/"original.json"),
                changedInCopy=[k for k in files if digest(stage/k)!=hashes[k]])


def source_motion(pose, mesh, tips):
    """Compare consecutive frames in world and in the moving cup frame, without shifting time."""
    cup = cols(pose,"cup_")
    rotation = matrices(cols(pose,"cup_q","xyzw"))
    wrist = cols(pose,"wrist_")
    rel = np.einsum("ni,nij->nj",wrist-cup,rotation)
    skin = (mesh-cup[:,None]) @ rotation
    z = skin[...,2]
    radial = norm(skin[...,:2])
    # DormObjects.cpp. Smooth outer/inner radii approximate a 22-sided shell only.
    gap = np.minimum.reduce([3.8+.54*z/10.6-radial, radial-(3.53+.53*(z-.18)/10.42), z-.18, 10.6-z])
    shell = np.maximum(0,gap.max(axis=1))*10
    def step(a):
        return norm(np.diff(a,axis=0,prepend=a[:1]))*10
    world_step, rel_step, cup_step = step(wrist),step(rel),step(cup)
    local_tips=(tips-cup[:,None]) @ rotation
    tip_step = step(local_tips).max(1)
    changes = np.flatnonzero(np.diff(pose["carry"]))+1
    in_phase = pose["phase"]==1
    ref = dict(carryTransitions=changes.tolist(), translationFrames=spans(cup_step>1e-5),
               wristWorldStepMm=stats(world_step), phase1WristCupStepMm=stats(np.where(in_phase,rel_step,np.nan)),
               smoothShellOverlap=spans(shell>0), observations=[],
               scope="Distances to cup origin. Shell proxy excludes handle, floor, rim and shelf. No contact labels.")
    for i in changes:
        ref["observations"].append(dict(frame=int(i), previousWristCupMm=rel[i-1]*10,
            newWristCupMm=rel[i]*10, wristWorldStepMm=world_step[i], wristCupStepMm=rel_step[i],
            cupTranslationMm=cup_step[i], peakTipCupStepMm=tip_step[i],
            previousTipsHeightMm=local_tips[i-1,:,2]*10, newTipsHeightMm=local_tips[i,:,2]*10))
    trace = [dict(frame=i,scenePhase=a["phase"],carry=a["carry"],cupStepMm=cup_step[i],
                  wristWorldStepMm=world_step[i],wristCupStepMm=rel_step[i],wristHeightMm=rel[i,2]*10,
                  tipCupPeakStepMm=tip_step[i],smoothShellOverlapMm=shell[i],
                  **{k+"HeightMm":local_tips[i,j,2]*10 for j,k in enumerate(DIGITS)}) for i,a in enumerate(pose)]
    return ref,trace


def morning_reference(vid, ref, view_name="A"):
    """Only the player right hand is instrumented. Infer a static tip index from distal skin weights."""
    n = vid["frames"]
    pose = table(ref/"Pose.csv",n)
    hand = table(ref/"Hand.csv",n)
    camera_ref = ref.parent/view_name
    cam = table(camera_ref/"Camera.csv",n)
    projection = table(camera_ref/"Projection.csv",n)
    require(np.all(pose["scene"]==8), "第08场外帧需明确映射")
    require(np.all(projection["width"]==vid["size"][0]) and np.all(projection["height"]==vid["size"][1]),
            "投影尺寸与原片不符")
    err = abs(pose["time_s"] - pose["time_s"][0] - np.arange(n)/vid["fps"])
    require(np.all(err < .1/vid["fps"]), "游戏与视频采样时钟不符，需明确映射")
    wrist = cols(pose,"wrist_")
    joints = np.stack([cols(hand,f"j{i:02d}_") for i in range(16)],axis=1)
    require(np.isfinite(joints).all(), "右手关节记录不完整")
    count = int(pose["vertices"][0])
    require(count>0 and np.all(pose["vertices"]==count), "右手顶点数不固定")
    bind = np.fromfile(ref/"Bind.f32", "<f4").reshape(count,14)
    mesh = np.memmap(ref/"HandMesh.f32", dtype="<f4", mode="r")
    require(len(mesh) == n*count*3, "右手网格与时钟不符")
    mesh = mesh.reshape(n,count,3)
    out = np.full((n,2,21,3),np.nan)
    out[:,1,0] = wrist
    ids = []
    for j in range(5):
        last = 3+3*j
        # Use the same terminal vertex on every frame. Select once before looking at predictions.
        weight = ((bind[:,8:11] == last) * bind[:,11:14]).sum(-1)
        candidates = np.flatnonzero(weight > .5)
        require(len(candidates)>0, "缺末节蒙皮")
        k = candidates[norm(mesh[0,candidates]-joints[0,last]).argmax()]
        ids.append(int(k))
        out[:,1,j*4+1:j*4+4] = joints[:,last-2:last+1]
        out[:,1,j*4+4] = mesh[:,k]
    require(np.isfinite(out[:,1]).all(), "网格含非有限数值")
    q = matrices(cols(cam,"q","xyzw"))
    axes = q[:, :, [1,2,0]] * FLIP
    info = dict(morning_origin(), reference="Right only, instrumented wrist and distal skin proxies",
                tipVertex=ids, maxClockDeltaMs=err.max()*1000, cameraDeltaCm=stats(projection["camera_error_cm"]),
                angleDeltaDeg=stats(projection["angle_error_deg"]), hfovDelta=stats(abs(projection["hfov_error"])),
                phases={str(int(k)):spans(pose["phase"]==k) for k in np.unique(pose["phase"])},
                carryChanges=(np.flatnonzero(np.diff(pose["carry"]))+1).tolist(),
                sha256={s:digest(ref/s) for s in ("Pose.csv","Hand.csv","Bind.f32","HandMesh.f32")})
    info["view"] = view_name
    repeat=RESULTS/"UE/S1Repeat/Reference/A"
    if (repeat/"View.mp4").is_file():
        info["repeatIdentical"]={k:digest(repeat/k)==digest(ref/k) for k in
                                  ("Hand.csv","Pose.csv","Camera.csv","HandMesh.f32","View.mp4")}
    info["cameraSha256"] = digest(camera_ref/"Camera.csv")
    info["side"] = {}
    for key in ("B","C"):
        side = ref.parent/key
        if not (ref.parents[1]/f"Input/{key}.mp4").is_file():
            continue
        b = table(side/"Pose.csv",n)
        info["side"][key] = dict(phaseOrCarryMismatch=int(((b["phase"]!=pose["phase"])|
                             (b["carry"]!=pose["carry"])).sum()), clockMs=stats(abs(b["time_s"]-pose["time_s"])*1000),
                             wristMm=stats(norm(cols(b,"wrist_")-wrist)*10),
                             cupMm=stats(norm(cols(b,"cup_")-cols(pose,"cup_"))*10),
                             sameFiles={k:digest(side/k)==digest(ref/k) for k in ("Hand.csv","Pose.csv","Bind.f32")})
        if key==view_name:
            require(all(info["side"][key]["sameFiles"].values()), "侧机表演不同，不能共用主机位参考")
    path=ref.parent/"Right21.npz"
    if path.is_file():
        with np.load(path,allow_pickle=False) as z:
            require(np.array_equal(z["frame"],np.arange(n)), "Right21 参考帧号")
            w=z["world_cm"]
            require(w.shape==(n,21,3) and np.isfinite(w).all(), "Right21 世界坐标")
            direct=np.ones(21,bool)
            direct[4::4]=False
            require(np.max(norm(w[:,direct]-out[:,1,direct]))<.0001, "腕与指节位置不一致")
            chosen=z["skin_vertex_indices"]
            require(chosen.shape==(5,5) and chosen.min()>=0 and chosen.max()<count, "指尖索引非法")
            require(np.max(norm(mesh[:,chosen].astype(float).mean(2)-w[:,4::4]))<.0001, "指尖网格未复现")
            info["differentTipDefinitionMm"]=stats(norm(w[:,4::4]-out[:,1,4::4])*10)
            info["tipDefinition"]="Right21 mean of five fixed distal skin vertices; one-vertex sensitivity reported"
            info["right21Sha256"]=digest(path)
            out[:,1]=w
            if f"Cam{view_name}_cm" in z:
                self_cam=(w-cols(cam,"eye_")[:,None]) @ q
                ue_cam=z[f"Cam{view_name}_cm"]
                uv=project((self_cam[:,:,[1,2,0]]*FLIP)[:,None],cam["hfov"],vid["size"])[:,0]
                front=self_cam[:,:,0]>0
                delta=norm(uv-z[f"uv{view_name}_px"])
                require(front.any() and np.max(norm(self_cam-ue_cam))<.0001 and np.max(delta[front])<.01,
                        "Right21 相机或投影与独立换算不一致")
                info["right21MaxProjectionPx"]=delta[front].max()
    else:
        info["tipDefinition"]="Single fixed distal skin vertex per finger, provisional"
    view=(out-cols(cam,"eye_")[:,None,None]) @ axes[:,None]
    info["motion"],trace=source_motion(pose,mesh,out[:,1,4::4])
    return view,cam["hfov"],info,pose,trace
