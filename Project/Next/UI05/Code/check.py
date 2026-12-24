"""Loopback UI test. Use copies of two existing QuickCheck outputs and a disposable library."""
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HOST = ROOT / "FlowHMR"
DESKTOP = ROOT / "Tools/Desktop"


def main():
    custom = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    proof = ROOT / "Results/UI05/R03/Checks" if custom else HERE.parent / "Checks"
    if os.getenv("FLOWLAB_CHECK_DIR"):
        proof = Path(os.environ["FLOWLAB_CHECK_DIR"]).resolve() / "UI05"
    proof.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=proof) as scratch:
        base = Path(scratch)
        jobs = base / "jobs"
        jobs.mkdir()
        source = HOST / "output/web_jobs"
        task = os.environ["FLOWLAB_CHECK_BODY_JOB"]
        shutil.copytree(source / task, jobs / task)
        rig = custom or base / "测试人形.fbx"
        if not custom:
            shutil.copyfile(source / os.environ["FLOWLAB_CHECK_FBX_JOB"] / "motion.fbx", rig)
        os.chdir(HOST)
        sys.path[:0] = [str(DESKTOP), str(HOST)]
        os.environ.update(FLOWLAB_BODY="Lab52", FLOWLAB_UI="1")
        sys.argv = ["app.py", "--host", "127.0.0.1", "--work_dir", str(jobs), "--device", "cpu"]
        import sitecustomize  # same Flask extensions as 01_FlowHMR.cmd
        from flowhmr.runtime_environments import RUNTIME
        RUNTIME.configure_process()
        sys.path.insert(0, str(HOST / "tools/web"))
        import server
        assert "hand_editor" in server.app.blueprints
        server.ARGS = server.parse_args()
        server.CHARACTER_LIBRARY = server.CharacterLibrary(base / "characters")
        server.INSPECTION = server.PreviewInspection()
        server.restore_jobs()
        assert server.JOBS[task]["status"] == "done"
        ticket = server.CHARACTER_FILES.register(str(rig))
        preview = server.CHARACTER_FILES.resource(ticket["ticket"])
        assert server.CHARACTER_FILES.bundle(ticket["ticket"])[0] == rig
        assert server.CHARACTER_FILES.resource("missing") is None
        assert preview.is_file()
        print("Separate rig:", preview != rig, flush=True)
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        http = server.make_server("127.0.0.1", 0, server.app, threaded=True)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            subprocess.run(["node", str(HERE / "check.cjs")], check=True, timeout=180,
                           env={**os.environ, "UI05_ORIGIN": f"http://127.0.0.1:{http.server_port}",
                                "UI05_PICK": json.dumps(ticket), "UI05_FILE": str(preview), "UI05_PROOF": str(proof)})
            item, = server.CHARACTER_LIBRARY.snapshot([])["models"]
            restored = server.CHARACTER_LIBRARY.open(item["id"], server.CHARACTER_FILES)["ticket"]
            assert server.CHARACTER_FILES.bundle(restored)[0].read_bytes() == rig.read_bytes()
            assert server.CHARACTER_FILES.resource(restored).read_bytes() == preview.read_bytes()
            print("PASS original FBX bytes retained in library, motion rig resolved on reopen")
        finally:
            http.shutdown()
            http.server_close()


if __name__ == "__main__":
    main()
