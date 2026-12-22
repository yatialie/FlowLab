"""FlowLab UI01, an opt-in extension for the existing local FlowHMR Flask desktop."""
import os
import re
import subprocess
from functools import lru_cache
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, jsonify, request, send_file

from .jobs import CHILD_ENV, HANDS, HERE, HOME, NO_WINDOW, Jobs


@lru_cache(maxsize=1)
def preview_mesh():
    # Read the same static geometry and bind weights used by the original player.
    # No inference modules or UE processes are needed to browse existing results.
    import json
    import runpy
    import numpy as np
    rig = runpy.run_path(str(HANDS / "Tools/surface.py"))
    skin, nails = rig["skin"], rig["nail"]
    vertices = np.vstack((skin["V"], nails["V"]))
    weights = np.vstack((skin["W"], nails["W"]))
    ids = np.argsort(-weights, axis=1)[:, :8]
    values = np.take_along_axis(weights, ids, axis=1)
    if not np.allclose(values.sum(axis=1), 1, atol=.0001):
        raise ValueError("预览手模权重与当前版本不匹配。")

    def triangles(faces):
        return np.array([[f[0], f[i], f[i + 1]] for f in faces for i in range(1, len(f) - 1)])

    faces = triangles(json.loads((HANDS / "Assets/surface.json").read_text()))
    caps = triangles(nails["faces"]) + len(skin["V"])
    count = rig["per_arm"]
    header = [len(vertices), count, faces.size, caps.size]
    return b"".join(np.asarray(chunk, dtype=kind).tobytes() for chunk, kind in (
        (header, "<u4"), (rig["par"][:count], "<i4"), (rig["A"], "<f4"),
        (rig["input0"]["E"][:, -1], "<f4"), (vertices, "<f4"),
        (ids, "u1"), (values, "<f4"), (faces, "<u2"), (caps, "<u2")))


def install(app):
    api = Blueprint("hand_editor", __name__, url_prefix="/hands")
    jobs = Jobs()

    @app.before_request
    def index_cache():
        if request.path == "/":
            # The extension has a different lifetime than upstream index.html.
            for key in ("HTTP_IF_MODIFIED_SINCE", "HTTP_IF_NONE_MATCH"):
                request.environ.pop(key, None)
        if request.path == "/api/runtime/select" and jobs.active:
            return jsonify(error="请先等待手部任务结束，再切换全身运行环境。"), 409

    @app.after_request
    def editor(response):
        if request.path == "/" and response.status_code == 200 and response.mimetype == "text/html":
            from UI04 import VERSION
            response.direct_passthrough = False
            html = response.get_data(as_text=True)
            html = html.replace("<title>FlowHMR</title>", f"<title>FlowLab · {VERSION}</title>")
            html = re.sub(r'<span class="logo"[^>]*>FlowHMR[^<]*</span>',
                          f'<span class="logo" title="FlowLab {VERSION} · 本机工作台">FlowLab</span>', html, count=1)
            html = html.replace("</head>", '<link rel="stylesheet" href="/hands/editor.css"></head>')
            ui = (HERE / "editor.html").read_text(encoding="utf-8").replace("{{VERSION}}", VERSION)
            ui += '\n<script type="module" src="/hands/body/character.js"></script>'
            response.set_data(html.replace("</body>", ui + "\n</body>"))
            response.headers.pop("ETag", None)
            response.headers.pop("Last-Modified", None)
            response.headers["Cache-Control"] = "no-store"
        return response

    @api.before_request
    def same_origin():
        try:
            host = urlsplit("//" + request.host).hostname
        except ValueError:
            abort(403)
        if (request.remote_addr not in ("127.0.0.1", "::1")
                or host not in ("localhost", "127.0.0.1", "::1")
                or request.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
                or request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/")
                or (request.method == "POST" and request.headers.get("X-FlowLab-UI") != "1")):
            abort(403)

    @api.after_request
    def headers(response):
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if response.is_json:
            response.headers["Cache-Control"] = "no-store"
        return response

    @api.errorhandler(ValueError)
    def invalid(exc):
        return jsonify(error=str(exc)), 400

    @api.errorhandler(FileNotFoundError)
    def missing(_):
        return jsonify(error="文件不存在或已移走，请刷新任务历史。"), 404

    @api.errorhandler(413)
    def too_large(_):
        return jsonify(error="文件超过桌面版的单次导入上限 1 GB。"), 413

    @api.get("/version")
    def desktop_version():
        from UI04 import VERSION
        return jsonify(version=VERSION, paired=True)

    @api.get("/<filename>")
    def asset(filename):
        if filename not in ("editor.css", "editor.js", "stage.js", "transport.js", "overlay.js"):
            abort(404)
        return send_file(HERE / filename, conditional=False, mimetype=(
            "text/css" if filename.endswith(".css") else "text/javascript"))

    @api.get("/body/<filename>")
    def body_asset(filename):
        if filename not in ("character.js", "character.css"):
            abort(404)
        return send_file(HERE.parent / "UI05" / filename, conditional=False,
                         mimetype="text/css" if filename.endswith(".css") else "text/javascript")

    @api.get("/rig.bin")
    def geometry():
        return Response(preview_mesh(), mimetype="application/octet-stream")

    @api.get("/jobs")
    def history():
        return jsonify(jobs.history())

    @api.get("/jobs/<key>")
    def info(key):
        return jsonify(jobs.get(key).info(full=True))

    @api.post("/jobs")
    def create():
        key = jobs.start(request.form, request.files.get("video"), request.files.get("secondary"))
        return jsonify(id=key), 202

    @api.post("/jobs/<key>/stop")
    def stop(key):
        jobs.cancel(key)
        return jsonify(ok=True)

    @api.get("/jobs/<key>/thumb")
    def thumb(key):
        take = jobs.get(key)
        path = take.file("source")
        cache = HOME / "thumbs"
        cache.mkdir(parents=True, exist_ok=True)
        target = cache / (take.key + ".jpg")
        if not target.exists():
            try:
                result = subprocess.run([
                    "ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-i", str(path),
                    "-frames:v", "1", "-vf", "scale=180:102:force_original_aspect_ratio=decrease",
                    "-c:v", "mjpeg", "-threads", "1", "-f", "image2pipe", "pipe:1"],
                    env=CHILD_ENV, creationflags=NO_WINDOW, timeout=12, capture_output=True, check=True)
            except (OSError, subprocess.SubprocessError):
                abort(404)
            if not result.stdout:
                abort(404)
            target.write_bytes(result.stdout)
        return send_file(target, mimetype="image/jpeg", max_age=86400)

    @api.get("/jobs/<key>/media/<kind>")
    def media(key, kind):
        take = jobs.get(key)
        src = take.file(kind)
        download = kind not in ("source", "ue", "compare", "depth", "secondary") or "save" in request.args
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", take.data["name"])[:96]
        name = name.rsplit(".", 1)[0] + "-" + src.name
        return send_file(src, as_attachment=download, download_name=name, conditional=True,
                         mimetype="video/mp4" if src.suffix.lower() in (".mp4", ".m4v") else None)

    @api.get("/jobs/<key>/points")
    def points(key):
        # Normalized source-image coordinates, already estimated by AutoHands.
        import numpy as np
        with np.load(jobs.get(key).file("npz"), allow_pickle=False) as data:
            xy = data["uv"].astype("<f4")
            if xy.shape[1:] != (2, 21, 2):
                abort(422)
            xy /= data["size"]
            xy[~data["valid"]] = np.nan
        return Response(xy.tobytes(), mimetype="application/octet-stream")

    @api.post("/jobs/<key>/open/<kind>")
    def launch(key, kind):
        take = jobs.get(key)
        if kind == "folder":
            path = take.export if take.done and take.export.is_dir() else take.folder
            if not path.resolve().is_relative_to(take.folder.resolve()):
                abort(403)
            os.startfile(path)
        elif kind == "play":
            player = HANDS / "Player/Windows/NightShift.exe"
            track = take.file("motion")
            subprocess.Popen([str(player), "-Take=" + str(track), "-Info", "-LoopReel",
                              "-windowed", "-ResX=1920", "-ResY=1080", "-NoSplash",
                              "-NoScreenMessages"], cwd=player.parent, env=CHILD_ENV)
        else:
            abort(404)
        return jsonify(ok=True)

    from UI02 import attach
    attach(app,api,jobs)
    app.register_blueprint(api)
