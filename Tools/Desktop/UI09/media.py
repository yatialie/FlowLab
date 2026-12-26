"""Publish only evidence named by the local catalog, never a client path."""
import hashlib
import html
import os
import stat
from pathlib import PureWindowsPath

from flask import Response, abort, request, send_file


GAME = "Project/Next/D-Evaluation/Game01/"
ROOTS = ("Results/", "Deliveries/", "FlowHMR/output/", "Hands/AutoHands8/UserRuns/",
         GAME + "Report/", GAME + "Library/", GAME + "Runs/R01/")
TYPES = {
    "video": "mp4 webm mov m4v avi mkv",
    "image": "jpg jpeg png webp",
    "audio": "wav mp3 ogg m4a",
    "html": "html htm",
    "download": "ahp fbx blend glb bvh flm npz npy csv json md txt",
}
MEDIA = {"." + ext: kind for kind, names in TYPES.items() for ext in names.split()}
MIMES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm",
         ".mov": "video/quicktime", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo"}


def checked_stat(root, path):
    """Reject junctions, links and alternate data streams, including on Python 3.10."""
    cur = root
    for part in path.relative_to(root).parts:
        if (part in ("", ".", "..") or ":" in part or part.endswith((" ", "."))
                or PureWindowsPath(part).is_reserved()):
            raise ValueError
        cur /= part
        info = cur.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError
    return info


def fingerprint(info):
    return f"{info.st_ino}:{info.st_size}:{info.st_mtime_ns}"


def inspect(root, name):
    if not isinstance(name, str) or not name.startswith(ROOTS) or "\\" in name:
        return None
    if name.casefold().startswith("results/ui09/") or any(p in ("", ".", "..") for p in name.split("/")):
        return None
    path = root / name
    if path.suffix.lower() not in MEDIA:
        return None
    try:
        info = checked_stat(root, path)
        if info.st_size:
            return path, fingerprint(info)
    except (OSError, ValueError, OverflowError):
        pass


class Media:
    def __init__(self, root):
        self.root = root
        self.known = {}
        self.files = {}
        self.missing = set()

    def lookup(self, name):
        if name not in self.known:
            self.known[name] = inspect(self.root, name)
        return self.known[name]

    def freeze(self, evidence):
        # Track substitutions without copying private video or reading whole files.
        for item in evidence:
            file = self.lookup(item.get("path"))
            item["_stamp"] = file[1] if file else ""

    def public(self, item, historical=False):
        name = item.get("path")
        file = self.lookup(name)
        out = {k: v for k, v in item.items() if k in (
            "id", "title", "kind", "fps", "format", "jobId", "group", "compare", "note",
            "frames", "duration", "offset", "startFrame", "description", "role", "groupTitle",
            "groupLabel", "reference")}
        out.update(url="", missing=True, media="download")
        if file and file[1] == item.get("_stamp"):
            path, stamp = file
            key = hashlib.sha256((name + "|" + stamp).encode()).hexdigest()
            self.files[key] = (name, stamp)
            out.update(url="/workflow/files/" + key, missing=False, media=MEDIA[path.suffix.lower()])
            if path.suffix.lower() == ".ahp":
                out["format"] = "ahp"
        elif not historical:
            self.missing.add(name or item["id"])
        return out


def serve(root, entry):
    if not entry:
        abort(404)
    name, stamp = entry
    file = inspect(root, name)
    if not file or file[1] != stamp:
        abort(404)
    path = file[0]
    suffix = path.suffix.lower()
    media = MEDIA[suffix]
    if media == "html":
        # These independent players load relative files and can include scripts.
        # Do not give them the desktop's origin or expose a directory tree.
        return Response(
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>打开本机审片页</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<style>body{font:17px/1.8 system-ui;background:#141a20;color:#eef6ff;'
            'max-width:42em;margin:12vh auto;padding:2em}strong{color:#88e2cb;overflow-wrap:anywhere}</style>'
            '<h2>打开本机审片页</h2>请从 FlowLab 文件夹进入以下位置，双击原网页。'
            '<p><strong>' + html.escape(name.replace("/", " › ")) + '</strong></p>'
            '原网页需要同目录的影片和数据，请保留文件夹结构。</html>',
            headers={"Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'"})
    stream = path.open("rb")
    try:
        info = os.fstat(stream.fileno())
        if fingerprint(info) != stamp or info.st_nlink != 1:
            abort(404)
        download = media == "download" or "save" in request.args
        response = send_file(stream, download_name=path.name, as_attachment=download,
                             mimetype="application/octet-stream" if download else MIMES.get(suffix),
                             conditional=False, etag=False)
        response.content_length = info.st_size
        response.make_conditional(request, accept_ranges=True, complete_length=info.st_size)
        return response
    except BaseException:
        stream.close()
        raise
