"""Pipeline v2 dependency receipts. No engine startup, compilation or model imports."""
import ast
from pathlib import Path
import re
import runpy
import shutil
import sys
from importlib.metadata import PackageNotFoundError, version

from checks import read, regular, require, sha, signature

ROOT = Path(__file__).resolve().parents[5]
RIG = ROOT/"Hands/AutoHands8"
RIG_FILES = ("Assets/template.npz", "Assets/nails.npz", "Assets/fine.npz", "Assets/anatomic8.npy",
             "Assets/surface.json", "Assets/bones.json", "Build/skincheck7.dll")


def modules(entry, extra=()):
    """Follow sibling imports including lazy ones. Unused test and fixture files do not count."""
    work = [entry, *extra]
    result = {}
    while work:
        path = work.pop()
        if path.name in result:
            continue
        result[path.name] = sha(regular(path))
        if path.suffix != ".py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                local = path.parent/(name.split(".")[0]+".py")
                if local.is_file():
                    work.append(local)
    return result


def build_inputs(inputs, stage, receipt_file, dll, engine):
    """Recheck all three copies, even on a cache hit. Never trust paths from a receipt."""
    receipt = read(regular(receipt_file))
    require(set(receipt["staged"]) == set(inputs), "UE 构建文件集已变化，请重新编译 Runtime")
    for relative, original in inputs.items():
        candidate = stage/relative
        require(candidate.resolve().is_relative_to(stage.resolve()) and
                sha(regular(original)) == sha(regular(candidate)) == receipt["staged"][relative],
                f"UE 源文件、编译副本与构建摘要不一致：{relative}")
    engine_file = regular(engine/"Build/Build.version")
    require(receipt["engine"]==read(engine_file), "UE 引擎版本与构建不符")
    require(sha(regular(dll))==receipt["dll_sha256"], "UE DLL 与构建记录不符，请重新编译")
    return {"ue:inputs":signature(receipt["staged"]), "ue:receipt":signature(receipt),
            "ue:dll":receipt["dll_sha256"], "ue:engine":sha(engine_file)}


def runtime(entry):
    stage = runpy.run_path(str(regular(entry.with_name("stage.py"))))
    declaration = re.search(r"""\$Engine\s*=\s*['"]([^'"]+)['"]""", entry.read_text(encoding="utf-8-sig"))
    require(declaration is not None, "无法核对 Runtime 选用的引擎")
    return build_inputs(stage["inputs"](),stage["STAGE"],stage["RECEIPT"],stage["DLL"],Path(declaration[1]))


def hands(base, manifest, weights):
    """Use the locked project list. Never descend into user runs or arbitrary manifest paths."""
    catalog = read(regular(manifest))
    digests = {}
    for rel in catalog["source"]+catalog["dependencies"]:
        name = Path(rel)
        require(not name.anchor and ".." not in name.parts, "8.2 依赖路径无效")
        if name.parts[0] not in ("Assets","Build","Models","Tools") or name.suffix not in (
                ".py",".npz",".npy",".json",".dll",".fbx",".blend"):
            continue
        if name.name.startswith("test_"):
            continue
        key = "Hands/AutoHands8/"+name.as_posix()
        digests[key] = sha(regular(base/name))
        require(catalog["files"][key]==digests[key], f"8.2 依赖与锁定版本不符：{rel}")
    require(digests, "缺少 8.2 基准依赖清单")
    return {"8.2:modules":signature(digests),"8.2:full":sha(regular(weights))}


def external(step, entry):
    result = {"python":sys.version, "numpy":version("numpy")}
    for lib in ("scipy","opencv-python","opencv-python-headless"):
        try:
            result[lib] = version(lib)
        except PackageNotFoundError:
            pass
    if step=="hands":
        result.update(hands(RIG,ROOT/"Project/Baseline/v82.json",ROOT/"Hands/weights/fah/model.pt"))
    elif step=="transfer":
        lib=RIG/"Tools"
        deps=modules(lib/"stream.py",[lib/f for f in ("surface.py","skincheck.py","volumes.py")])
        result["8.2:rig"]=signature({**deps,**{f:sha(regular(RIG/f)) for f in RIG_FILES}})
    elif step in ("ue","play"):
        result.update(runtime(entry))
        result["8.2:bones"]=sha(regular(RIG/"Assets/bones.json"))
        result["ffmpeg"]=sha(regular(Path(shutil.which("ffmpeg.exe") or "ffmpeg.exe")))
    return result


def playback_proof(folder, expected):
    info=read(regular(folder/"input.json"))
    proof=read(regular(folder/"verified.json"))
    require(signature(info["engine"])==expected["ue:receipt"]
            and proof["dll_sha256"]==expected["ue:dll"], "回读使用的 UE 构建与当前编译产物不同")
    for key, checksum in expected.items():
        if key.endswith((".py",".ps1")):
            require(info["scripts"].get(key)==checksum, "回读脚本与本次冻结版本不同："+key)
