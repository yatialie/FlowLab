"""Animation workbench on the existing loopback desktop service."""
import os
import re
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_file
from werkzeug.exceptions import HTTPException

from . import media

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = {"index.html", "board.js", "board.css", "player.js", "player.css", "host.js"}


def install(app):
    if "workflow" in app.blueprints:
        return
    from .store import Invalid, Store
    store = Store(ROOT, os.environ.get("FLOWLAB_WORKFLOW_DIR"))
    api = Blueprint("workflow", __name__, url_prefix="/workflow")

    @api.before_request
    def local_only():
        if (request.remote_addr not in ("127.0.0.1", "::1")
                or not re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?",
                                    request.environ.get("HTTP_HOST", ""), re.I)
                or request.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
                or request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/")
                or request.method == "POST" and request.headers.get("X-FlowLab-UI") != "1"):
            abort(403)

    @api.after_request
    def headers(response):
        response.headers.update({
            "Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN",
            "Referrer-Policy": "same-origin"})
        if response.mimetype == "text/html":
            response.headers.setdefault("Content-Security-Policy",
                                        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                        "img-src 'self' data: blob:; media-src 'self' blob:; "
                                        "object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
        return response

    @api.errorhandler(HTTPException)
    def http_error(exc):
        errors = {400: "请检查请求内容。", 403: "仅允许本机工作台访问。",
                  404: "资料不存在、已移走或已变更，请刷新。", 413: "提交内容超过 128 KiB。",
                  415: "请使用 JSON 格式。", 416: "请求的文件范围无效。"}
        response = exc.get_response()
        response.data = jsonify(error=errors.get(exc.code, "请求失败。")).data
        response.mimetype = "application/json"
        return response

    @api.errorhandler(Invalid)
    def invalid(exc):
        return jsonify(error=str(exc)), exc.code

    @api.errorhandler(OSError)
    def io_error(_):
        return jsonify(error="本机文件读写失败，请检查权限、占用和剩余空间后刷新。"), 503

    @api.get("/")
    @api.get("/<filename>")
    def asset(filename="index.html"):
        if filename not in ASSETS:
            abort(404)
        try:
            media.checked_stat(HERE, HERE / filename)
        except (OSError, ValueError):
            abort(404)
        mime = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}
        return send_file(HERE / filename, conditional=False, mimetype=mime[Path(filename).suffix])

    @api.get("/api/state")
    def state():
        return jsonify(store.state())

    @api.post("/api/update")
    def update():
        request.max_content_length = 128 * 1024
        if request.mimetype != "application/json":
            abort(415)
        try:
            payload = request.get_json()
        except RecursionError:
            abort(400)
        if not isinstance(payload, dict):
            abort(400)
        return jsonify(store.state(payload))

    @api.get("/files/<key>")
    def evidence(key):
        return media.serve(store.root, store.files.get(key))

    app.register_blueprint(api)
