"""CPU-only audit of the independent S3 E-key run. Never launch or import the player."""
import argparse
from collections import Counter
from pathlib import Path
import re

from check import rows
from qa_common import (ROOT, PROJECT, RESULTS, ahp, cols, digest, matrices, named_dir, norm, np,
                       read_json, require, Rotation, spans, stats, table, video, write_report)
from s3_play_screen import check_screen

GAMES = {"S3-Play": "S3Player", "S3-Play2": "S3Player2", "S3-Play3": "S3Player3"}
DELIVERY = ROOT / "Deliveries/FlowLab-Object01/S3"
TAKES = ("Normal", "Small", "Offset", "Both")
EVENTS = {"touch": "touch_candidate", "grip": "stable_grip_candidate", "lift": "lift_candidate",
          "land": "set_down_candidate", "release": "release_candidate", "withdraw": "withdraw_candidate"}
BASE = np.array([[0., 0., 0.], [0., 0., 0.], [3.5, 5., 0.], [3.5, 5., 0.]])
FPS = 30
N = 170


def source_check(run):
    """Check current staging against the isolated player, not against a capture/reference tree."""
    ue = PROJECT / "UE"
    game = RESULTS / "UE" / GAMES[run]
    stage = game / "Source/CupLab"
    originals = {"CupMode.cpp": ue / "S3/CupMode.cpp", "CupMode.h": ue / "S3/CupMode.h",
                 "CupScene.cpp": ue / "Source/CupLab/CupScene.cpp",
                 "CupProof.cpp": ue / "Source/CupLab/CupProof.cpp"}
    if run == "S3-Play":
        for name, src in originals.items():
            require(digest(src) == digest(stage/name), "S3Player 构建副本与当前源码不同 " + name)
    elif run == "S3-Play2":
        first = RESULTS/"UE/S3Player/Source/CupLab"
        for name in ("CupReader.cpp", "CupProof.cpp", "CupMode.h"):
            require(digest(first/name) == digest(stage/name), "二版读取或实机记录代码变化 " + name)
        def without_lens(path):
            code = (path/"CupMode.cpp").read_text("utf8")
            return code[:code.index("void ACupMode::Camera()")] + code[code.index("void ACupMode::Show()"):]
        require(without_lens(first) == without_lens(stage), "二版除镜头外的交互代码也有变动，需复查")
        scene, original = [(x/"CupScene.cpp").read_text("utf8") for x in (stage, first)]
        require(scene[scene.index("void Mug("):] == original[original.index("void Mug("):],
                "二版牙缸几何或摆放逻辑变化")
    else:
        second = RESULTS/"UE/S3Player2/Source/CupLab"
        for name in ("CupReader.cpp", "CupProof.cpp", "CupMode.h", "CupScene.cpp"):
            require(digest(second/name) == digest(stage/name), "三版意外修改读取、记录或场景 " + name)
        require(digest(stage/"Return.h") == digest(ue/"S3/Return.h"), "三版归位源码未同步")
        code = (stage/"CupMode.cpp").read_text("utf8")
        begin = code.index("    if(!bReplay){", code.index("FTransform carrier=sample.Delta*Anchor;"))
        end = code.index("    Rig->SetWorldTransform(carrier);", begin)
        require("Cup::AtHome(" in code[begin:end] and "carrier.AddToTranslation(solve.Translation);" in code[begin:end]
                and (code[:begin]+code[end:]).removeprefix('#include "CupMode.h"\n#include "Return.h"\n') ==
                (second/"CupMode.cpp").read_text("utf8"), "三版存在归位之外的模式代码改动")
    reader = (stage/"CupReader.cpp").read_text("utf8")
    old = (ue/"Source/CupLab/CupMode.cpp").read_text("utf8")
    start = "bool ACupMode::ReadClip"
    require(reader[reader.index(start):].strip() ==
            old[old.index(start):old.index("void ACupMode::StartPlay")].strip(), "旧入口截取范围有变化")
    cpp = (stage/"CupMode.cpp").read_text("utf8")
    require(not any(x in cpp for x in ("Grip/R01", "S3Source", "FromS2", "Cup::End", "Cup::Lock")),
            "交互入口出现旧动作或源场景路径，需复查")
    for marker in ("Params.Event==IE_Pressed", "pc->InputKey(", "motion_events.csv", "Motion.csv",
                   "Clip[Take]", "Motion[SourceFrame]", "State==Cup::Holding", "SourceFrame>=Apex",
                   "Relative*wrist", "Motion[0].Delta.Inverse()", "if(JustPicked)"):
        require(marker in cpp, "交互代码路径变动，需复查 " + marker)
    files = [*(stage / f for f in originals), stage/"CupReader.cpp", game/"Binaries/Win64/UnrealEditor-CupLab.dll"]
    if run == "S3-Play3":
        files.append(stage/"Return.h")
    launch = {}
    for name in ("Play.cmd", "Replay.cmd"):
        path = DELIVERY / name
        if path.is_file():
            launch[name] = digest(path)
    return dict(project=game.name, stage={f.name: digest(f) for f in files}, launchers=launch)


def inputs(folder):
    """Match the delivered segments to the recognized tracks, never to source poses."""
    meta = read_json(folder/"manifest.json")
    require(meta["status"] == "generated" and meta["frames"] == N and meta["fps"] == FPS, "导出规格不符")
    source = meta["source"]
    series = (ROOT / Path(source["pairedPath"])).resolve()
    require(series == RESULTS/"Capture/S3-AB/series.csv", "正式双视角轨迹来源不符")
    pair = read_json(series.parent/"summary.json")
    require(source["pairHash"] == digest(series) == pair["artifacts"]["series.csv"]
            and pair["side"] == "R", "双视角轨迹版本错误")
    for i, view in enumerate(("A2", "B2")):
        streams = list((RESULTS/("Capture/S3-" + view)).glob("UserRuns/Near-*/Export/Performance.ahp"))
        require(len(streams) == 1 and digest(streams[0]) == source["viewHashes"][i]
                and digest(streams[0].with_name("Hands.npz")) == pair["view_"+view[0].lower()]["Hands.npz"],
                "识别手部流来源不符 " + view)
    raw = rows(series)
    m = table(folder/"Motion.csv", N)
    require(len(raw) == N and np.array_equal(m["sensor_frame"], np.arange(N))
            and np.max(abs(m["time_s"]-np.arange(N)/FPS)) < 1.e-5, "动作时钟不符")
    events = rows(folder/"motion_events.csv")
    mark = {e["event"]: int(e["frame"]) for e in events}
    require(len(events) == len(mark) == 7 and mark.keys() == set(EVENTS) | {"apex"}
            and mark == meta["marks"] and all(0 <= k < N for k in mark.values()), "缺失、重复或错误事件")
    for e in events:
        require(abs(float(e["time_s"])-int(e["frame"])/FPS) < 1.e-5, "事件时钟错误")
    observed = meta["originalCandidates"] if folder.name == "S4" else mark
    for k, tag in EVENTS.items():
        point = raw[observed[k]]
        require(int(point["frame"]) == observed[k] and tag in point["events"].split("|"), "识别事件不符 " + k)
    grip, lift, apex, land, release = (mark[k] for k in ("grip", "lift", "apex", "land", "release"))
    require(0 < mark["touch"] <= grip <= lift <= apex < land < release <= mark["withdraw"] < N
            and int(m["dz"].argmax()) == apex and m["dz"][apex] > 0, "识别分段不完整")
    owner = meta["ownership"] if folder.name == "S4" else {"attach": grip, "detach": release}
    require(spans(m["phase"] == 2) == [[owner["attach"], owner["detach"]-1]]
            and np.all(m["valid"][grip:release] == 1), "持握区间或可用性不符")
    d = cols(m, "d")
    require(np.max(abs(d[:lift])) < 1.e-5 and abs(d[land, 2]) < 1.e-5 and np.min(d[:, 2]) >= -1.e-5
            and np.max(abs(d[land:] - d[land])) < 1.e-5, "离桌前、落桌后或高度异常")
    evidence = rows(folder/"evidence.csv")
    require(len(evidence) == N and all(int(r["frame"]) == i and int(r["target_phase"]) == m["phase"][i]
            and r["hand_observation"] == raw[i]["hand_source"] and r["object_source"] == raw[i]["object_source"]
            for i, r in enumerate(evidence)), "来源说明和轨迹错位")
    weight = np.array([float(r["free_joint_weight"]) for r in evidence])
    require((weight > 0).any() and not weight[grip:release].any(), "自由手型贡献或锁握来源异常")
    clips = []
    for tag in TAKES:
        p, q, info = ahp(folder/(tag+".ahp"))
        require(info["frames"] == N and info["fps"] == FPS and
                info["sha256"] == meta["variants"][tag]["sha256"], "交付手型与清单不符 " + tag)
        clips.append((p.reshape(N, 66, 3), q.reshape(N, 66, 3, 3)))
    names = (folder/"Normal.ahp").read_bytes()[32:2144]
    bones = [names[i:i+32].rstrip(b"\0").decode("ascii").lower() for i in range(0, len(names), 32)]
    hashes = {f.name: digest(f) for f in folder.iterdir() if f.suffix.lower() in (".csv", ".ahp", ".json")}
    report = dict(folder=folder.name, hashes=hashes, viewHashes=source["viewHashes"], pair=series.parent.name,
                  pairHash=source["pairHash"], marks=mark, handEvidence=dict(Counter(x["hand_source"] for x in raw)),
                  freeJointContributionFrames=int(sum(weight > 0)), lockedTemplateFrames=release-grip,
                  endOffsetMm=d[-1]*10, peakMm=d[apex, 2]*10)
    return report, m, clips, bones


def controls(control, marks):
    """Derive legal motion time from key edges, without trusting UE's mode/ignored columns."""
    at = take = view = 0
    paused = False
    state = "READY"
    cycles, log, holds, repeats = [], [], [], []
    covered = set()
    active = None
    for i, row in enumerate(control):
        key = row["key"].removesuffix("_ignored")
        allowed = True
        first = False
        if key == "E":
            if paused:
                allowed = False
                covered.add("暂停拒绝 E")
            elif state in ("READY", "REST"):
                if state == "REST":
                    repeats.append(i)
                active = dict(pick=i, take=take, activeHold=0, directRepeat=state == "REST")
                state, at = "LIFT", 0
                first = True
            elif state == "HOLD":
                state = "PUT DOWN"
                active["put"] = i
            else:
                allowed = False
                covered.add(state+" 拒绝连按")
        elif key == "SpaceBar":
            paused = not paused
            if state in ("LIFT", "PUT DOWN") and paused:
                covered.add("运动中暂停")
        elif key == "V":
            view = (view+1) % 3
            if state == "HOLD":
                covered.add("持杯切视角")
        elif key == "Home":
            view = 0
        elif key in ("One", "Two", "T"):
            allowed = state in ("READY", "REST")
            if allowed:
                take = (take ^ 2) if key == "T" else (take & 2) + int(key == "Two")
                state, at, paused = "READY", 0, False
            elif state == "HOLD":
                covered.add("持杯拒绝换档")
        elif key == "R":
            state, at, paused, active = "READY", 0, False, None
            covered.add("R 复位")
        elif key in ("Left", "Right"):
            allowed = False
        else:
            require(key in ("-", "H"), f"F{i} 未识别按键 {key}")
        require(row["key"] == key + ("" if allowed else "_ignored"), f"F{i} 输入接受状态错误")
        if key != "-":
            log.append((row["key"], i, at, state))
        if not paused and not first and state in ("LIFT", "PUT DOWN"):
            at += 1
            if state == "LIFT" and at == marks["apex"]:
                state = "HOLD"
                active["hold"] = i
            elif at == N-1:
                state = "REST"
                active["rest"] = i
                cycles.append(active)
                holds.append(active["activeHold"])
                active = None
        if state == "HOLD" and not paused:
            active["activeHold"] += 1
        if active:
            for event in ("grip", "lift", "land", "release", "withdraw"):
                if at == marks[event]:
                    active.setdefault(event, i)
        require((int(row["frame"]), int(row["source_frame"]), row["mode"], int(row["take"]),
                 int(row["paused"]), int(row["view"])) == (i, at, state, take, int(paused), view),
                f"F{i} 键序与读回冲突，期望 {state} 源帧 {at} 档 {take} 暂停 {int(paused)} 视角 {view}")
    if len(cycles) >= 2 and any(c["directRepeat"] for c in cycles):
        covered.add("直接重复整轮")
    if len(set(holds)) > 1:
        covered.add("不同持有时长")
    if holds and max(holds) > N-1-marks["apex"]:
        covered.add("持有超原片余长")
    if {int(r["take"]) for r in control} == {0, 1, 2, 3}:
        covered.add("切换四档")
    if {int(r["view"]) for r in control} == {0, 1, 2}:
        covered.add("三机位")
    requested = {"运动中暂停", "暂停拒绝 E", "LIFT 拒绝连按", "PUT DOWN 拒绝连按", "持杯切视角",
                 "持杯拒绝换档", "R 复位", "直接重复整轮", "不同持有时长", "持有超原片余长",
                 "切换四档", "三机位"}
    return dict(cycles=cycles, covered=sorted(covered), notTested=sorted(requested-covered),
                directRepeatShots=repeats, partialCycle=active), log


def angles(a, b):
    delta = a @ b.swapaxes(-2, -1)
    return np.rad2deg(Rotation.from_matrix(delta.reshape(-1, 3, 3)).magnitude()).reshape(delta.shape[:-2])


def target_frames(tr, take, control, repeats):
    # Predict the new anchor from the *input* landing, never fit it to the measured path.
    goal, rot = cols(tr, "d"), matrices(cols(tr, "q", "xyzw"))
    origin, orient = BASE[take[0]], np.eye(3)
    for i, event in enumerate(control):
        if event["key"] in ("One", "Two", "T", "R"):
            origin, orient = BASE[take[i]], np.eye(3)
        elif i in repeats:
            orient = rot[i-1] @ rot[i].T
            origin = goal[i-1] - orient @ goal[i]
        goal[i] = origin + orient @ goal[i]
        rot[i] = orient @ rot[i]
    return goal, rot


def dock_target(motion, src, take, marks, dock):
    """Independent zero endpoint velocity/acceleration solution for this stationary landing."""
    apex, land = marks["apex"], marks["land"]
    path = cols(motion, "d")
    require(land-apex > 5 and norm(path[land, :2]-path[0, :2]) <= 1.
            and abs(path[land, 2]-path[0, 2]) <= .2 and norm(path[land:]-path[land]).max() < 1.e-5,
            "本批次不满足稳定小偏移原位放回条件")
    # Fit a quintic from boundary constraints, independently of the engine's polynomial evaluation.
    a, b, c = np.linalg.solve([[1, 1, 1], [3, 4, 5], [6, 12, 20]], [1., 0., 0.])
    t = np.clip((src-apex)/(land-apex), 0, 1)
    w = a*t**3+b*t**4+c*t**5
    shifts = w[:, None]*(path[0]-path[land])
    shifts[:, 2] = 0.
    require(np.array_equal(dock["source_frame"], src) and np.all(dock["eligible"] == 1)
            and np.max(abs(dock["weight"]-w)) < 1.e-8, "三版修正时钟或权重不同")
    for j, axis in enumerate("xy"):
        require(np.max(abs(dock[f"d{axis}_mm"]-shifts[:, j]*10)) < 1.e-5 and
                np.max(abs(dock[f"target_{axis}_cm"]-BASE[take, j]-path[0, j])) < 1.e-6, "三版目标点或修正不符")
    return shifts


def compare(motion, clips, runtime, world, control, sequence, shifts=None):
    """Compare world readbacks to the independent AHP hierarchy and rigid motion reconstruction."""
    n = len(runtime)
    src = np.array([int(x["source_frame"]) for x in control])
    take = np.array([int(x["take"]) for x in control])
    tr = motion[src]
    locked = tr["phase"] == 2
    for key, expected in (("sensor", src), ("slot", take & 1), ("attached", locked),
                          ("depth", tr["depth_state"]), ("phase", tr["phase"]), ("valid", tr["valid"])):
        require(np.array_equal(runtime[key], expected), "读回状态与输入不同 " + key)
    for key, expected in (("clock_s", np.arange(n)/FPS), ("progress", src/FPS), ("grip", tr["grip"])):
        require(np.allclose(runtime[key], expected, rtol=0, atol=1.e-5), "读回时钟或握紧量异常 " + key)
    for field, key in (("paused", "paused"), ("view", "view"), ("phase", "phase"), ("active", "attached")):
        require(np.array_equal([int(x[field]) for x in control], runtime[key]), "两份记录冲突 " + field)

    cup, cr = cols(runtime, "c"), matrices(cols(runtime, "cq", "xyzw"))
    wrist, wr = cols(runtime, "w"), matrices(cols(runtime, "wq", "xyzw"))
    bones, br = world[..., :3], matrices(world[..., 3:])
    require(norm(bones[:, 0]-wrist).max() < .001 and angles(br[:, 0], wr).max() < .001, "右腕与骨骼读回不同")
    rel = np.einsum("ni,nij->nj", cup-wrist, wr)
    rel_q = wr.swapaxes(-1, -2) @ cr
    require(norm(rel-cols(runtime, "rel")).max() < .001 and
            angles(rel_q, matrices(cols(runtime, "relq", "xyzw"))).max() < .001, "相对握姿读回不同")
    if shifts is None:
        goal, goal_q = target_frames(tr, take, control, sequence["directRepeatShots"])
        shifts = np.zeros_like(goal)
    else:
        # At every cycle boundary the corrected target equals the selected table anchor.
        goal, goal_q = cols(tr, "d")+BASE[take]+shifts, matrices(cols(tr, "q", "xyzw"))
    uncorrected = goal-shifts
    measured_shift = (cup-uncorrected)*10
    cup_error = norm(cup-goal)*10
    rotation_error = angles(cr, goal_q)
    p = np.stack([clip[0] for clip in clips])[take, src]
    q = np.stack([clip[1] for clip in clips])[take, src]
    position_error = norm(bones-(p @ goal_q.swapaxes(-2, -1)+goal[:, None]))*10
    joint_error = angles(br, goal_q[:, None] @ q)
    require(np.allclose([float(x["cup_target_error_mm"]) for x in control], norm(measured_shift), rtol=0, atol=.001)
            and np.allclose([float(x["angle_error_deg"]) for x in control], rotation_error, rtol=0, atol=.001),
            "控制记录的误差与重新计算不符")
    # Centimetres in UE. Thresholds test numeric transfer only, not recognition quality.
    require(cup_error.max() < .01 and rotation_error.max() < .01 and
            position_error.max() < .01 and joint_error.max() < .01, "实机杯或骨骼与指定动作不符")
    require(cup[:, 2].min() > -.001, "杯底低于名义台面")
    distance = norm(np.diff(cup, axis=0, prepend=cup[:1]))*10
    drift = []
    for start, end in spans(locked):
        window = slice(start, end+1)
        drift.append(dict(start=start, end=end, take=int(take[start]),
                          gripCupInWristCm=rel[start], driftMm=norm(rel[window]-rel[start]).max()*10,
                          driftDeg=angles(rel_q[window], rel_q[start]).max(), entryMm=distance[start]))
    require(all(x["driftMm"] < .01 and x["driftDeg"] < .01 for x in drift), "锁握相对变换漂移")
    for cycle in sequence["cycles"]:
        start, rest = cycle["pick"], cycle["rest"]
        land = cycle["land"]
        require(land < cycle["release"] <= cycle["withdraw"] <= rest and
                np.max(abs(cup[land:rest+1, 2])) < .001, "落地、释放、撤手顺序或支撑异常")
        cycle.update(landToRestMm=norm(cup[land:rest+1]-cup[land]).max()*10,
                     peakHeightMm=cup[cycle["hold"], 2]*10, endFromStartMm=norm(cup[rest]-cup[start])*10,
                     firstFrameCupStepMm=distance[start], startPoseCm=cup[start], restPoseCm=cup[rest])
        if cycle["directRepeat"]:
            cycle.update(repeatWristStepMm=norm(wrist[start]-wrist[start-1])*10,
                         repeatWristStepDeg=float(angles(wr[start], wr[start-1])))
    paused = runtime["paused"] == 1
    details = dict(cupMm=stats(cup_error), cupDeg=stats(rotation_error),
                   right33Mm=stats(position_error[:, :33]), right33Deg=stats(joint_error[:, :33]),
                   all66Mm=stats(position_error), all66Deg=stats(joint_error),
                   cupStepWhilePausedMm=stats(np.where(paused, distance, np.nan)),
                   maxRepeatStepMm=max((distance[k] for k in sequence["directRepeatShots"]), default=None),
                   grips=drift, cupBottomMinMm=cup[:, 2].min()*10)
    if np.any(shifts):
        landings = []
        for c in sequence["cycles"]:
            launch, at, land = c["pick"], c["put"], c["land"]
            segment = measured_shift[at-1:land+1]
            delta = norm(np.diff(segment, axis=0))
            require(norm(measured_shift[launch:at]).max() < .001 and
                    c["landToRestMm"] < .001 and c["endFromStartMm"] < .001
                    and c["firstFrameCupStepMm"] < .001, "拿起前有修正或落点有残留")
            require(np.diff(norm(segment)).min() >= -1.e-5, "下降期修正回弹")
            landings.append(dict(pick=launch, firstCorrection=at, land=land, steps=len(delta),
                                 startMm=delta[0], lastMm=delta[-1], maxStepMm=delta.max(),
                                 correctionMm=segment[-1], landCupStepMm=distance[land],
                                 peakToLandCupStepMm=distance[at:land+1].max()))
        details["dock"] = dict(landings=landings, vsRawMaxMm=norm(measured_shift).max(),
                               maxVerticalChangeMm=abs(measured_shift[:, 2]).max(),
                               maxShiftResidualMm=norm(measured_shift-10*shifts).max())
    trace = [dict(frame=i, source=int(src[i]), take=int(take[i]), key=control[i]["key"], mode=control[i]["mode"],
                  paused=int(paused[i]), attached=int(locked[i]), cupMm=cup_error[i], heightMm=cup[i, 2]*10,
                  cupStepMm=distance[i], dxMm=measured_shift[i, 0], dyMm=measured_shift[i, 1],
                  boneMaxMm=position_error[i].max(), boneMaxDeg=joint_error[i].max())
             for i in range(n)]
    return details, trace


def run_evidence(folder, source, control, keys, bones, runtime):
    n = len(control)
    version = source.name
    project = "S4Player" if version == "S4" else GAMES[folder.name]
    require(version == "S3" or (version == "S4" and folder == RESULTS/"UE/S4-Play"), "实机批次与动作不匹配")
    log = (folder/"Render.log").read_text("utf-8-sig", errors="replace").replace("\\", "/")
    command = next((s.lower() for s in log.splitlines() if "LogInit: Command Line:" in s), "")
    require("-game" in command and "-cupproof="+folder.as_posix().lower() in command
            and "-cupdata="+source.as_posix().lower() in command and not re.search(r"-s\d+replay", command)
            and "-froms2" not in command and f"{version} READY mode=READY" in log and
            f"{version} DONE frames={n}" in log and "LogExit: Exiting." in log, "非完整的交互游戏日志")
    require((RESULTS/"UE"/project/"CupLab.uproject").as_posix().lower() in log.lower()
            and not re.search(r"\b(?:Fatal error|Error):", log), "游戏项目来源或引擎错误待查")
    receipt = read_json(folder/"input.json")
    expected = {source/(key+".ahp") for key in TAKES} | {source/"Motion.csv", source/"motion_events.csv"}
    if version == "S4":
        expected.add(source/"ownership.csv")
    manifest = {Path(x["Path"]): x["Hash"].lower() for x in receipt}
    require(len(receipt) == len(expected) and manifest == {p: digest(p) for p in expected}, "游戏运行前输入签名不同")
    for tag in TAKES:
        require(f"O1 clip {source.as_posix()}/{tag}.ahp frames={N} bones=66" in log, "未记录实载动作 " + tag)
    actual = [(key, int(i), int(f), state.strip()) for key, i, f, state in re.findall(
        version + r" KEY (\S+) shot=(\d+) source=(\d+) state=([^\r\n]+)", log)]
    require(actual == keys, "PlayerController 输入序列与逐帧记录不符")
    require((folder/"bones.txt").read_text("utf-8-sig").lower().splitlines() == bones, "AHP1 与实机骨序不同")
    frame = np.loadtxt(folder/"frames.csv", delimiter=",", ndmin=2)
    movie = video(folder/"UE.mp4")
    require(movie["frames"] == n and movie["fps"] == FPS and frame.shape == (n, 8)
            and np.isfinite(frame).all() and np.array_equal(frame[:, 0], np.arange(n))
            and np.array_equal(frame[:, 1], runtime["view"]) and (frame[:, 2:4] == movie["size"]).all()
            and frame[:, 4].min() >= 6 and abs(frame[:, 5:7]).max() < .01, "视口、机位或成片时钟异常")
    eye = cols(runtime, "eye_")
    camera = {}
    for view in np.unique(runtime["view"]):
        where = runtime["view"] == view
        pos = eye[where]
        require(norm(pos-pos[0]).max() < .001 and np.ptp(frame[where, 7]) < .001, "固定机位发生变化")
        camera[int(view)] = dict(positionCm=pos[0], fov=frame[where, 7][0], frames=int(sum(where)))
    require(len({tuple(info["positionCm"]) for info in camera.values()}) == len(camera), "切换视角后镜头位置相同")
    return dict(video=movie, camera=camera, keyCount=len(actual),
                hashes={name: digest(folder/name) for name in
                        ("input.json", "control.csv", "runtime.csv", "Render.log", "frames.csv", "bones.txt", "UE-pose.bin")})


def retake_identity(folder):
    first = RESULTS / "UE/S3-Play"
    match = ("input.json", "control.csv", "bones.txt", "UE-pose.bin")
    require(all(digest(first/k) == digest(folder/k) for k in match), "二版输入、控制记录或全骨骼变化")
    a, b = [rows(d/"runtime.csv") for d in (first, folder)]
    require(len(a) == len(b) == 897, "复测帧数不符")
    differences = []
    for one, two in zip(a, b):
        require(one.keys() == two.keys(), "运行记录结构变化")
        changed = {key for key in one if one[key] != two[key]}
        require(changed <= {"eye_x", "eye_y", "eye_z"}, "二版机位之外的运行记录也变化")
        differences.append(bool(changed))
    require(np.array_equal(differences, [r["view"] != "0" for r in b]), "机位修改超出视角切换区间")
    return dict(reference=first.name, identicalByHash=match, eyeOnly=spans(differences))


def compare_previous(folder, runtime, world, dtype):
    second = RESULTS/"UE/S3-Play2"
    require((folder/"input.json").read_bytes() == (second/"input.json").read_bytes()
            and digest(folder/"bones.txt") == digest(second/"bones.txt"), "三版输入或骨序变化")
    changes = {}
    for file, allowed in (("control.csv", {"cup_target_error_mm"}), ("runtime.csv", {"cx", "cy", "wx", "wy"})):
        a, b = (rows(root/file) for root in (second, folder))
        require(len(a) == len(b) == 897 and a[0].keys() == b[0].keys(), "三版帧数或字段变化")
        changed = {k for k in a[0] if any(x[k] != y[k] for x, y in zip(a, b))}
        require(changed == allowed, "三版存在预期外的差异 " + str(changed ^ allowed))
        changes[file] = sorted(changed)
    prev = table(second/"runtime.csv", len(runtime))
    previous = np.fromfile(second/"UE-pose.bin", dtype=dtype)["bone"].astype(float)
    dx = cols(runtime, "c")-cols(prev, "c")
    residual = norm((world[:, :, :3]-previous[:, :, :3])-dx[:, None])*10
    angular = angles(matrices(world[:, :, 3:]), matrices(previous[:, :, 3:]))
    require(residual.max() < .001 and angular.max() < .001, "三版归位改变局部骨架")
    return dict(reference=second.name, changedFields=changes, all66JointTranslationResidualMm=stats(residual),
                all66JointOrientationDeltaDeg=stats(angular), earlierProof=retake_identity(second))


def launch_check():
    play = (DELIVERY/"Play.cmd").read_text("utf-8-sig").replace("\\", "/")
    replay = (DELIVERY/"Replay.cmd").read_text("utf-8-sig")
    require('%OUT%/UE/S3Player3/CupLab.uproject' in play and "-CupData=%OUT%/Grip/S3" in play
            and 'set "FLAGS="' in play and play.count("-S3Replay") == 1
            and 'if /i "%~1"=="Replay" set "FLAGS=-S3Replay"' in play
            and "-CupProof" not in play and 'call "%~dp0Play.cmd" Replay' in replay,
            "交付入口未区分实时 E 模式与逐帧重放")
    for name in ("Play.cmd", "Replay.cmd"):
        require((DELIVERY/name).read_text("utf8") == (PROJECT/"UE/S3"/name).read_text("utf8"),
                "交付入口命令内容不符 " + name)


def audit(folder, source, track):
    report, motion, clips, bones = track
    control = rows(folder/"control.csv")
    runtime = table(folder/"runtime.csv", len(control))
    require([x["key"] for x in rows(folder/"runtime.csv")] == [x["key"] for x in control], "两份键序不同")
    progression, keys = controls(control, report["marks"])
    receipt = run_evidence(folder, source, control, keys, bones, runtime)
    dtype = np.dtype([("frame", "<i4"), ("bone", "<f4", (66, 7))])
    file = folder/"UE-pose.bin"
    data = np.fromfile(file, dtype=dtype)
    require(file.stat().st_size == len(control)*dtype.itemsize and np.array_equal(data["frame"], np.arange(len(control)))
            and np.isfinite(data["bone"]).all(), "逐帧骨骼读回损坏或不完整")
    world = data["bone"].astype(float)
    shifts = None
    if folder.name in ("S3-Play3", "S4-Play"):
        if folder.name == "S3-Play3":
            launch_check()
            receipt["retake"] = compare_previous(folder, runtime, world, dtype)
        receipt["hashes"]["dock.csv"] = digest(folder/"dock.csv")
        src = runtime["sensor"].astype(int)
        take = np.array([int(x["take"]) for x in control])
        shifts = dock_target(motion, src, take, report["marks"], table(folder/"dock.csv", len(src)))
    metrics, trace = compare(motion, clips, runtime, world, control, progression, shifts)
    stage = RESULTS/"UE"/("S4Player" if source.name == "S4" else GAMES[folder.name])/"Source/CupLab"
    screen, pixels = check_screen(folder, runtime, np.loadtxt(folder/"frames.csv", delimiter=","), stage)
    receipt["screen"] = screen
    require(not screen["highDifference"], "编码成片与对应视口缩略图差异异常，请逐帧复查")
    for row, pixel in zip(trace, pixels):
        row.update(pixel)
    if folder.name == "S3-Play2":
        receipt["retake"] = retake_identity(folder)
    return dict(run=folder.name, keys=progression, transport=metrics, receipt=receipt), trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static", action="store_true", help="仅核对源码和正式输入，不读实机轮次")
    parser.add_argument("--run", choices=tuple(GAMES), default="S3-Play3")
    parser.add_argument("--save", help="新建 Results/Object01/QA/S3Play* 报告")
    args = parser.parse_args()
    if args.save:
        require(args.save.startswith("S3Play"), "结果目录必须以 S3Play 开头")
    out = dict(source=source_check(args.run), status="仅静态核对，未验收实机")
    tables = {}
    folder = named_dir(RESULTS/"Grip", "S3")
    track = inputs(folder)
    out["input"] = track[0]
    if not args.static:
        result, trace = audit(named_dir(RESULTS/"UE", args.run), folder, track)
        out.update(result)
        tables["trace.csv"] = trace
        missing = out["keys"]["notTested"]
        if out["keys"]["partialCycle"]:
            missing.append("片尾拿放未完成")
        if args.run != "S3-Play" and any(x["topClipped"] or x["darkOver5Percent"]
                                         for x in out["receipt"]["screen"]["views"].values()):
            missing.append("改版观察画面异常")
        version = {"S3-Play": "首版画面缺陷保留。", "S3-Play2": "二版重复拿放落点偏移。",
                   "S3-Play3": "三版原位放回，含游戏目标修正。"}
        out["status"] = version[args.run] + (
            "交互证据覆盖不全" if missing else "固定步长注入按键已核，不含真人输入或识别精度")
    write_report(args.save, out, tables)
    return 0 if args.static or not missing else 2


if __name__ == "__main__":
    raise SystemExit(main())
