"""Local user edits only. Rebuild the catalog and job list on each read."""
import hashlib
import json
import os
import stat
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from .media import Media, checked_stat
from .workflow import Board, Invalid


_LOCK = threading.Lock()


@contextmanager
def exclusive(directory):
    # Serialize independent desktop processes as well as Flask worker threads.
    with _LOCK, (directory / "state.lock").open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield  # close releases the OS lock even after exceptions


def digest(data):
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def read_state(folder, warnings):
    for filename in ("state.json", "state.bak.json"):
        path = folder / filename
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["format"] != 1:
                raise Invalid("工作台记录版本不兼容，请使用对应版本打开。", 503)
            data = record["data"]
            if (record["checksum"] != digest(data) or type(data["revision"]) is not int
                    or not isinstance(data["requirements"], dict) or not isinstance(data["actions"], dict)):
                raise ValueError
            if filename != "state.json":
                warnings.append("主记录异常，已读取备用副本。请核对最近修改。")
            return data
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            continue
    if (folder / "state.json").exists() or (folder / "state.bak.json").exists():
        raise Invalid("工作台记录与备用副本无法读取，已停止写入。请保留文件并检查备份。", 503)
    return dict(revision=0, requirements={}, actions={})


def replace_file(path, payload):
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(temp.name)
    try:
        with temp:
            temp.write(payload)
            temp.flush()
            os.fsync(temp.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write_state(folder, data, warnings):
    payload = json.dumps(dict(format=1, checksum=digest(data), data=data),
                         ensure_ascii=False, allow_nan=False).encode()
    replace_file(folder / "state.json", payload)
    try:
        replace_file(folder / "state.bak.json", payload)
    except OSError:
        warnings.append("主记录已保存，备用副本未更新，请检查磁盘。")


def directory(root, configured):
    base = root / "Results/UI09"
    path = root / configured if configured else base
    try:
        if not path.is_relative_to(base) or path.is_relative_to(base / "Imports"):
            raise ValueError
        cur = root
        for part in path.relative_to(root).parts:
            if part in (".", "..") or ":" in part or part.endswith((" ", ".")):
                raise ValueError
            cur /= part
            cur.mkdir(exist_ok=True)
            info = cur.lstat()
            if (not stat.S_ISDIR(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError
        for file in ("state.json", "state.bak.json", "state.lock"):
            try:
                checked_stat(root, path / file)
            except FileNotFoundError:
                pass
    except (ValueError, RuntimeError):
        raise Invalid("工作台目录不安全。请使用 Results/UI09 下的独立本机目录。", 503) from None
    return path


def discover(root, warnings):
    try:
        from .catalog import collect
        found = collect(root)
        result = {}
        for key in ("requirements", "jobs"):
            entries = found.get(key)
            if not isinstance(entries, list):
                warnings.append("部分本机目录未加载，请稍后刷新。")
                result["unavailable"] = True
                entries = []
            result[key] = [x for x in entries if isinstance(x, dict) and isinstance(x.get("id"), str)
                           and x["id"] and isinstance(x.get("title"), str)]
            if len(entries) != len(result[key]):
                warnings.append("部分本机记录格式异常，已跳过。")
        for key in ("warning", "warnings"):
            notes = found.get(key) or []
            warnings.extend(s for s in ([notes] if isinstance(notes, str) else notes) if isinstance(s, str))
        return result
    except Exception:
        warnings.append("本机资料发现失败，仅显示已保存的工作记录，请稍后刷新。")
        return dict(requirements=[], jobs=[], unavailable=True)


class Store:
    def __init__(self, root, configured):
        self.root = root
        self.configured = configured
        self.files = {}

    def state(self, payload=None):
        folder = directory(self.root, self.configured)
        media = Media(self.root)
        warnings = []
        with exclusive(folder):
            data = read_state(folder, warnings)
            found = discover(self.root, warnings)
            board = Board(data, found, media, warnings)
            if board.changed:
                data["revision"] += 1
                write_state(folder, data, warnings)
            if payload is not None:
                if type(payload.get("revision")) is not int:
                    raise Invalid("请提供工作台版本号。")
                if payload["revision"] != data["revision"]:
                    raise Invalid("记录已变化，请刷新后重新编辑。", 409)
                board.update(payload)
                data["revision"] += 1
                write_state(folder, data, warnings)
            response = board.public()
            self.files = media.files
            return response
