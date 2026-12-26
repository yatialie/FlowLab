"""Independent S4 extension to the S3-Play3 audit. Do not use source game labels."""
import argparse

from s3_play import (ROOT, PROJECT, RESULTS, N, FPS, TAKES, audit, angles, inputs, require, digest,
                     read_json, rows, table, cols, matrices, spans, norm, np, write_report)

GRIP = RESULTS/"Grip/S4"
GAME = RESULTS/"UE/S4Player"
PAIR = RESULTS/"Capture/S3-AB"
BOUNDARY = RESULTS/"Capture/S3-Boundary/boundary.json"
RUN = RESULTS/"UE/S4-Play"
LAUNCH = ROOT/"Deliveries/FlowLab-Object01/S4"


def staging():
    stage = GAME/"Source/CupLab"
    prior = RESULTS/"UE/S3Player3/Source/CupLab"
    src = (stage/"CupMode.cpp").read_text("utf8")
    start = src.index("    TArray<FString> rows;", src.index("void ACupMode::StartPlay()"))
    end = src.index("    if(!bReplay&&!Events())", start)
    require('ownership.csv' in src[start:end] and "Motion[i].Phase==2" in src[start:end]
            and src[:start]+src[end:] == (prior/"CupMode.cpp").read_text("utf8").replace("S3", "S4"),
            "S4 除接管校验和版本路径外有其他交互改动，请核对")
    for name in ("CupScene.cpp", "CupProof.cpp", "CupReader.cpp", "CupMode.h"):
        require(digest(prior/name) == digest(stage/name), "交互环境变化 " + name)
    solver = (stage/"Return.h").read_text("utf8")
    require("track[land].Phase==3&&track[land-1].Phase==2" in solver and
            "track[land].Grip>.99" in solver, "落桌即交还时的手指姿势检查缺失")
    files = [*(stage/name for name in ("CupMode.cpp", "CupMode.h", "CupScene.cpp", "CupProof.cpp",
                                       "CupReader.cpp", "Return.h")), GAME/"Binaries/Win64/UnrealEditor-CupLab.dll"]
    result = dict(stage={x.name:digest(x) for x in files}, launchers={})
    if all((LAUNCH/name).is_file() for name in ("Play.cmd", "Replay.cmd")):
        for name in ("Play.cmd", "Replay.cmd"):
            require((LAUNCH/name).read_text("utf8") == (PROJECT/"UE/S4"/name).read_text("utf8"),
                    "S4 交付入口与源码不符")
            result["launchers"][name] = digest(LAUNCH/name)
        text = (LAUNCH/"Play.cmd").read_text("utf8").replace("\\", "/")
        require("%OUT%/UE/S4Player/CupLab.uproject" in text and "-CupData=%OUT%/Grip/S4" in text
                and 'if /i "%~1"=="Replay" set "FLAGS=-S4Replay"' in text and "-CupProof" not in text and
                'call "%~dp0Play.cmd" Replay' in (LAUNCH/"Replay.cmd").read_text("utf8"), "交付模式不符")
    return result


def semantics(motion):
    manifest = read_json(GRIP/"manifest.json")
    boundary = read_json(BOUNDARY)
    require(manifest["version"] == "S4" and manifest["source"]["boundaryHash"] == digest(BOUNDARY)
            and manifest["motionHash"] == digest(GRIP/"Motion.csv")
            and manifest["eventHash"] == digest(GRIP/"motion_events.csv"), "S4 事件或轨迹签名不符")
    for key in ("series.csv", "rays.npz", "summary.json"):
        require(digest(PAIR/key) == boundary["source"][key], "边界版本不同 " + key)
    result = boundary["result"]
    require(result["status"] == "candidate", "无接管候选")
    m = manifest["marks"]
    e = {"attach":result["attach"]["recommended_frame"], "detach":result["detach"]["recommended_frame"],
         "departure":result["departure"]["frame"], "return":result["return_to_support"]["frame"]}
    require(manifest["ownership"] == e and m["land"] == e["return"] == e["detach"]
            and m["lift"] == e["departure"] and m["grip"] < e["attach"] < e["departure"]
            and e["detach"] < m["release"], "接管与握姿的时间关系不符")
    original = manifest["originalCandidates"]
    require(all(m[k] == original[k] for k in ("touch", "grip", "land", "release", "withdraw")),
            "除离桌外存在其他候选改动")
    events = dict(e, grip=m["grip"], raised=original["lift"], release=m["release"], withdraw=m["withdraw"])
    ownership = rows(GRIP/"ownership.csv")
    evidence = rows(GRIP/"evidence.csv")
    require(len(ownership) == len(evidence) == N, "接管或来源缺帧")
    for i, item in enumerate(ownership):
        fingers = m["grip"] <= i < m["release"]
        active = e["attach"] <= i < e["detach"]
        labels = set(item["events"].split("|"))-{""}
        require(int(item["frame"]) == i and abs(float(item["time_s"])-i/FPS) < 1.e-5 and
                labels == {name for name, src in events.items() if src == i}, f"F{i} 事件映射冲突")
        require(int(item["attached"]) == active == (motion["phase"][i] == 2) and
                int(item["finger_locked"]) == fingers == (int(evidence[i]["finger_phase"]) == 2)
                and fingers == (motion["grip"][i] >= .999999), f"F{i} 接管、指形标志或握紧量异常")
    first = np.flatnonzero(norm(cols(motion, "d")) > 1.e-6)[0]
    require(first == e["departure"] == manifest["firstMotion"] and
            manifest["controlled"] == e["detach"]-e["attach"] and
            manifest["fingerLocked"] == m["release"]-m["grip"], "离桌或分母异常")
    return events


def finger_motion(run, events, cycles, trace):
    rt = table(run/"runtime.csv")
    source = rt["sensor"].astype(int)
    raw = np.fromfile(run/"UE-pose.bin", dtype=[("frame", "<i4"), ("bone", "<f4", (66, 7))])
    p, r = raw["bone"][:, :17, :3].astype(float), matrices(raw["bone"][:, :17, 3:].astype(float))
    fingers = r[:, 0, None].swapaxes(-1, -2) @ r[:, 2:17]
    steps = norm(np.diff(p[:, 0], axis=0, prepend=p[:1, 0]))*10
    active = (source >= events["attach"]) & (source < events["detach"])
    locked = (source >= events["grip"]) & (source < events["release"])
    require(np.array_equal(rt["attached"], active) and np.array_equal(rt["grip"] >= .999999, locked),
            "实机接管和握姿映射冲突")
    report = []
    require(len(cycles) == 3 and not (active & ~locked).any(), "完整轮次或分段异常")
    for cycle in cycles:
        first, last = cycle["pick"], cycle["rest"]
        def shot(src):
            return int(first+np.flatnonzero(source[first:last+1] == src)[0])
        indices = {k:shot(v) for k, v in events.items()}
        g, release, take, leave = [indices[k] for k in ("grip", "release", "attach", "detach")]
        angle = angles(fingers[g-1:release+1], fingers[g]).max(axis=1)
        require(angle[1:-1].max() < .001 and min(angle[0], angle[-1]) > .01,
                f"F{g} 至 F{release} 指骨锁住和放松与标记不符")
        require(spans(active[first:last+1]) == [[take-first, leave-first-1]]
                and rt["cz"][take] == 0 and rt["cz"][indices["departure"]] > 0
                and rt["cz"][leave-1] > 0 and abs(rt["cz"][leave]) < .0001,
                "实机接管或支撑错误")
        peak = int(release+np.argmax(steps[release:last+1]))
        report.append(dict(take=TAKES[cycle["take"]], events=indices, lockedBeforeAttach=take-g,
                           lockedAfterDetach=release-leave, maxLockedJointDeltaDeg=float(angle[1:-1].max()),
                           firstRelaxationDeg=float(angle[-1]), withdrawalPeakWristMm=steps[peak],
                           peakShot=peak, peakSource=int(source[peak]), beforeMm=steps[peak-1],
                           afterMm=steps[peak+1] if peak < last else None,
                           peakWristCm=p[peak, 0], previousWristCm=p[peak-1, 0]))
    for i, row in enumerate(trace):
        row.update(fingersLocked=int(locked[i]), wristStepMm=steps[i])
    return dict(cycles=report, attached=spans(active), fingersLocked=spans(locked),
                attachedFrames=int(active.sum()), fingerLockedFrames=int(locked.sum()))


def replay_link(tag):
    """Compare only the source frames reached in E mode, separately for each variant."""
    replay = RESULTS/"UE"/("S4-"+tag)
    log = (replay/"Render.log").read_text("utf8", errors="replace").replace("\\", "/")
    require((GAME/"CupLab.uproject").as_posix() in log and "-S4Replay" in log
            and f"S4 DONE frames={N}" in log and "LogExit: Exiting." in log
            and digest(replay/"input.json") == digest(RUN/"input.json")
            and digest(replay/"bones.txt") == digest(RUN/"bones.txt"), "原时钟重放未使用同一份输入")
    rt, raw = table(RUN/"runtime.csv"), table(replay/"runtime.csv", N)
    selected = np.array([TAKES[int(row["take"])] == tag for row in rows(RUN/"control.csv")])
    indices = rt["sensor"][selected].astype(int)
    require(len(indices) and np.array_equal(raw["sensor"], np.arange(N))
            and all(r["mode"] == "REPLAY" and TAKES[int(r["take"])] == tag for r in rows(replay/"control.csv")),
            tag+" 档位或时序不符")
    for key in ("phase", "valid", "grip", "attached"):
        require(np.array_equal(rt[key][selected], raw[key][indices]), tag+" 状态不同 " + key)
    dtype = np.dtype([("frame", "<i4"), ("bone", "<f4", (66, 7))])
    data = np.fromfile(replay/"UE-pose.bin", dtype=dtype)
    require(np.array_equal(data["frame"], np.arange(N)), tag+" 缺帧")
    p = np.fromfile(RUN/"UE-pose.bin", dtype=dtype)["bone"][selected].astype(float)
    q = data["bone"][indices].astype(float)
    delta = cols(rt, "c")[selected] - cols(raw, "c")[indices]
    pos = norm((p[..., :3]-q[..., :3])-delta[:, None])*10
    angle = angles(matrices(p[..., 3:]), matrices(q[..., 3:]))
    require(pos.max() < .001 and angle.max() < .001, tag+" 剔除归位平移后仍有额外变化")
    return dict(usedFrames=len(indices), uniqueSourceFrames=len(np.unique(indices)), translationResidualMm=pos.max(),
                orientationDifferenceDeg=angle.max(), maxDockCorrectionMm=norm(delta).max()*10,
                readbackHash=digest(replay/"UE-pose.bin"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static", action="store_true")
    parser.add_argument("--save", help="新建 S3PlayS4* 独立复核目录")
    args = parser.parse_args()
    require(not args.save or args.save.startswith("S3PlayS4"), "须使用 S3PlayS4 前缀")
    track = inputs(GRIP)
    events = semantics(track[1])
    report = dict(version="S4", source=staging(), input=track[0], events=events, status="静态资料已核")
    tables = {}
    if not args.static:
        result, trace = audit(RUN, GRIP, track)
        report.update(result)
        report["ownership"] = finger_motion(RUN, events, report["keys"]["cycles"], trace)
        report["replayLinks"] = {tag: replay_link(tag) for tag in TAKES}
        require(len(report["source"]["launchers"]) == 2, "交付入口未就绪")
        tables["trace.csv"] = trace
        require(not report["keys"]["notTested"] and not report["keys"]["partialCycle"], "按键覆盖不全")
        require(not any(x["topClipped"] or x["darkOver5Percent"]
                        for x in report["receipt"]["screen"]["views"].values()), "需复查画面边缘或牙刷顶部")
        report["status"] = "实机注入、握姿、接管、归位已核。撤手速度和贴合另审。"
    write_report(args.save, report, tables)


if __name__ == "__main__":
    main()
