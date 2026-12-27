"""Prepare one approved local UI09 job. No input discovery, network or state edits."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import struct
import sys
import tempfile
import uuid


ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "Tools/Desktop/UI09"))
import catalog


HOME = "Results/Interaction01"
DESK = HOME + "/Desk"
FORBIDDEN = ("private", "blind", "source", "intake", "published")


def approved_path(name, origin):
    """Reject restricted, non-local and ambiguous paths before any file lookup."""
    if not isinstance(origin, str) or len(origin) > 512:
        raise ValueError("来源须为已授权的本机成果相对路径")
    parts = origin.split("/")
    if len(parts) < 2 or any(
        not re.fullmatch(r"[\w-][\w .-]*", part) or part.endswith((" ", "."))
        or part.casefold().startswith(FORBIDDEN) or PureWindowsPath(part).is_reserved()
        for part in parts
    ):
        raise ValueError("禁止读取此来源")
    if name not in catalog.INTERACTION_FILES or Path(name).suffix != Path(origin).suffix.lower():
        raise ValueError("来源类型与发布文件不符")
    return HOME + "/" + origin


def publish(root, key, *, apply=False):
    """Validate into staging and optionally install a new immutable directory."""
    root = Path(root).absolute()
    if root.resolve() != root or not re.fullmatch(catalog.INTERACTION_ID, key):
        raise ValueError("根目录或匿名编号无效")
    fs = catalog._Files(root)
    if not fs.directory(DESK):
        raise ValueError("发布配置目录不可用")
    config = catalog.interaction_json(fs.read(f"{DESK}/{key}.json"))
    if config.get("id") != key or config.get("schema") != catalog.INTERACTION_SCHEMA:
        raise ValueError("发布配置与匿名编号或版本不符")
    files = config.get("files")
    if not isinstance(files, dict) or not files or not files.keys() <= catalog.INTERACTION_FILES.keys():
        raise ValueError("发布配置包含未知资料")
    allowed = {}
    for name, entry in files.items():
        if not isinstance(entry, dict) or set(entry) != {"from", "sha256"}:
            raise ValueError("每份资料须给出获准的相对来源和 SHA-256")
        allowed[name] = approved_path(name, entry["from"])
    # The working copy stays private until every file and group has passed.
    with tempfile.TemporaryDirectory(dir=root / DESK, prefix=".stage-") as temp:
        stage = Path(temp) / key
        if not stage.resolve().is_relative_to(root / DESK):
            raise ValueError("无法创建安全的暂存目录")
        stage.mkdir()
        manifest = dict(config, files={})
        for name, path in allowed.items():
            with (stage / name).open("xb") as output:
                manifest["files"][name] = catalog.interaction_asset(
                    fs, path, name, files[name]["sha256"], output)
        payload = json.dumps(manifest, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")
        if len(payload) > 262144:
            raise ValueError("发布清单过大")
        with (stage / "manifest.json").open("xb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        published = catalog.interaction_job(
            catalog._Files(root), stage.relative_to(root).as_posix(), key, manifest)
        if apply:
            target = root / catalog.INTERACTION_HOME
            target.mkdir(exist_ok=True)
            if not catalog._Files(root).directory(catalog.INTERACTION_HOME) or target.resolve() != target:
                raise ValueError("发布目录存在重定向")
            destination = target / key
            if os.path.lexists(destination):
                raise ValueError("该匿名编号已存在。原件保持不变，新批次请用新编号")
            if destination.resolve().parent != target or stage.resolve().parent != Path(temp):
                raise ValueError("目标目录校验失败")
            stage.rename(destination)
    return dict(jobId=published["id"], status=published["statusLabel"],
                evidence=len(published["evidence"]), published=apply)


def main():
    parser = argparse.ArgumentParser(description="校验获准的匿名交互动画资料，默认只预检。")
    parser.add_argument("id", nargs="?", help="本机 Desk 发布配置的 32 位匿名编号")
    parser.add_argument("--new-id", action="store_true", help="仅输出一个新编号")
    parser.add_argument("--apply", action="store_true", help="预检成功后写入本机 Published 新目录")
    args = parser.parse_args()
    if args.new_id and not args.id and not args.apply:
        print(uuid.uuid4().hex)
        return
    if not args.id or args.new_id:
        parser.error("请单独使用 --new-id，或提供一个配置编号")
    try:
        result = publish(ROOT, args.id, apply=args.apply)
    except (ValueError, OSError, IndexError, RecursionError, struct.error) as exc:
        # Do not print origin filenames, absolute paths, digests or JSON fragments.
        message = str(exc) if type(exc) is ValueError else "资料不可读或格式不正确"
        parser.exit(1, "未发布。" + message + "\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
