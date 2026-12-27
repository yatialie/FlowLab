"""Build/check a pinned shortcut. This module never launches an engine."""
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import re
import sys


ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "Tools/Desktop/UI09"))
import catalog


RUNTIME = "Project/Next/Interaction01/Runtime/Play.cmd"
LOCATION = "Deliveries/FlowLab-Interaction01/试玩"
INDEXES = "Results/Interaction01/Desk/Indexes"
TOKEN = re.compile("[0-9a-f]{32}")
SAFE_NAME = re.compile("[A-Za-z0-9_-]{1,64}")
SHA = re.compile("[0-9a-f]{64}")
CLIP = re.compile(r"Results/Interaction01/(?:[A-Za-z0-9][A-Za-z0-9_-]{0,63}/){1,8}transfer/clip\.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(spec):
    fixed = {"job", "path", "sha256", "ahpSha256"}
    require(isinstance(spec, dict) and fixed <= spec.keys() <= fixed | {"verifiedSha256"}
            and all(isinstance(v, str) for v in spec.values()), "试玩清单字段不符")
    require(TOKEN.fullmatch(spec["job"]), "试玩作业需要匿名编号")
    require(CLIP.fullmatch(spec["path"]) and all(
        not PureWindowsPath(part).is_reserved()
        and not part.casefold().startswith(("private", "blind", "source", "intake"))
        for part in spec["path"].split("/")), "试玩仅接受已授权批次的适配结果")
    require(all(SHA.fullmatch(spec[k]) for k in spec.keys()-{"job", "path"}), "试玩摘要无效")


def read_pinned(fs, name, expected, limit):
    data = fs.read(name, limit)
    require(data and hashlib.sha256(data).hexdigest() == expected, "试玩输入缺失、重定向或摘要不符")
    return data


def _mode(data, proof):
    waits = data["controls"]["wait_frames"]
    owners = data["object"]["owner"]
    if proof is None:
        if not waits:
            return "按 E 试播", "按 E 启动，未设中途等待点。本批无按键实机回读。"
        return "续播未核", "按 E 试播。已设等待点，本批无按键实机回读，不能确认持握等待。"
    tested = proof["controlled"]
    require(proof["mode"] == "controller" and proof["status"] == data["status"]
            and proof["source_frames"] == data["frames"] and math.isclose(proof["fps"], data["fps"], rel_tol=1e-6)
            and tested["start_by_e"] == "passed" and tested["wait_source_frames"] == waits
            and tested["resumed"] == waits, "按键回读与动作时钟或等待位置不一致")
    middle = [i for i in waits if 0 < i < len(owners)-1]
    held = [i for i in middle if owners[i] in ("L", "R", "LR")]
    require(tested["midclip_frames"] == middle and tested["owned_wait_frames"] == held
            and tested["held_continue"] == ("passed" if held else "not_tested")
            and tested["midclip_continue"] == ("passed" if middle else "not_tested"),
            "中途续播或持握证据不一致")
    if held:
        return "持握等待", "按 E 开始，持有道具时暂停等待，再按 E 继续。"
    if middle:
        return "中途续播", "按 E 开始，停顿后按 E 继续。等待时没有道具接管。"
    if waits:
        return "端点续播", "按 E 开始，端点暂停后按 E 继续。未核实中途持握等待。"
    return "按 E 播放", "按 E 开始播放。没有中途等待点。"


def inspect(fs, row):
    spec = row["trial"]
    validate(spec)
    path = spec["path"]
    folder = path.removesuffix("transfer/clip.json")
    require(fs.exists(RUNTIME), "本机统一播放器入口缺失")
    runtime = fs.read(RUNTIME, 65536)
    require(runtime, "无法核对统一播放器入口")
    raw = read_pinned(fs, path, spec["sha256"], 64*1024**2)
    clip = catalog.interaction_json(raw)
    require(clip.get("status") in ("ok", "partial") and isinstance(clip.get("rig"), dict)
            and clip["rig"].get("ahp") == "Performance.ahp",
            "未生成可播放动作。只保留视频和复核资料")
    require(clip["status"] != "partial" or row["verdict"] != "通过",
            "局部结果不得标为完整通过，请保留诊断说明")
    ahp = folder + "transfer/Performance.ahp"
    read_pinned(fs, ahp, spec["ahpSha256"], 120*1024**2)
    # Use the player's own CPU contract. No game, job runner or automatic search.
    runtime_code = str(ROOT / "Project/Next/Interaction01/Runtime/Code")
    if runtime_code not in sys.path:
        sys.path.insert(0, runtime_code)
    from contract import inspect as check_clip
    try:
        data, _, _, _, signatures = check_clip(fs.root / path)
        require(signatures == {"clip.json": spec["sha256"], "Performance.ahp": spec["ahpSha256"]},
                "校验期间试玩文件发生变化")
        proof = None
        if "verifiedSha256" in spec:
            proof = catalog.interaction_json(read_pinned(fs, folder + "play/verified.json",
                                                        spec["verifiedSha256"], 4*1024**2))
            require(proof["inputs"] == signatures, "按键记录与试玩文件不属于同一批次")
            if "play" in row["files"]:
                require(proof["sha256"]["UE.mp4"] == row["files"]["play"]["sha256"],
                        "按键录像与本批回读签名不符")
        mode, note = _mode(data, proof)
    except (KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("试玩数据或按键实机记录不完整") from exc
    diagnostic = clip["status"] == "partial" or row["verdict"] != "通过" or proof is None
    if not any(data["object"]["owner"]):
        mode += " · 无接管"
        note += " 本片无道具接管。"
    if diagnostic:
        mode = "诊断 · " + mode
        note += " 仅供诊断，仍有未通过或未核项目。"
    pin = hashlib.sha256(runtime + json.dumps([spec, row["verdict"], mode],
                                              sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()
    name = f'{row["id"]}-{mode.replace(" · ", "-").replace(" ", "")}-{spec["job"][:10]}.cmd'
    return dict(path=LOCATION + "/" + name, pin=pin, mode=mode, note=note)


def command(index_name, spec, pin):
    """Only fixed ASCII tokens enter cmd.exe. There is no user-supplied argument."""
    validate(spec)
    require(SAFE_NAME.fullmatch(index_name) and not PureWindowsPath(index_name).is_reserved()
            and SHA.fullmatch(pin), "无效的试玩入口参数")
    lines = [
        "@echo off",
        "setlocal EnableExtensions DisableDelayedExpansion",
        r'pushd "%~dp0..\..\.." || exit /b 1',
        r'"FlowHMR\runtime\python.exe" -I -B -X utf8 "Project\Next\Interaction01\Desk\Code\try_clip.py" '
        + index_name + " " + spec["job"] + " " + pin,
        "if not errorlevel 0 goto failed",
        "if errorlevel 1 goto failed",
        'call "' + RUNTIME.replace("/", "\\") + '" "' + spec["path"].replace("/", "\\") + '"',
        "if errorlevel 1 goto failed",
        "popd",
        "exit /b 0",
        ":failed",
        "popd",
        "echo Cannot open this demo. Please verify the approved batch.",
        "pause",
        "exit /b 1",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def verify_entry(root, index_name, job, pin):
    require(SAFE_NAME.fullmatch(index_name) and not PureWindowsPath(index_name).is_reserved()
            and TOKEN.fullmatch(job) and SHA.fullmatch(pin), "试玩参数无效")
    fs = catalog._Files(root)
    doc = catalog.interaction_json(fs.read(f"{INDEXES}/{index_name}.json", 1024**2))
    require(doc.get("schema") == "InteractionIndex.1", "清单版本不符")
    rows = [row for row in doc["items"] if row.get("trial", {}).get("job") == job]
    require(len(rows) == 1 and inspect(fs, rows[0])["pin"] == pin, "已授权的试玩批次发生变化")


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 4, "试玩参数数量不符")
        verify_entry(ROOT, *sys.argv[1:])
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError):
        sys.exit("Clip verification failed.")
