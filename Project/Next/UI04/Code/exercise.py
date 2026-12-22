"""Exercise real desktop worker and history via the same upload/stop API (no inference mocks)."""

from pathlib import Path
import sys, time
from flask import Flask

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Desktop"))
from UI01 import install

app = Flask("desktop-test")
install(app)
client = app.test_client()
out = Path(__file__).resolve().parents[1] / "Runs"
out.mkdir(parents=True, exist_ok=True)


def submit(src, label, mode="hands"):
    path = "/hands/ue/jobs" if mode == "ue" else "/hands/jobs"
    with src.open("rb") as f:
        post = dict(
            video=(f, label + src.suffix),
            quality="full",
            preset="lidar" if src.suffix == ".zip" else "real",
            mode="hands",
            hand="auto",
            blend="1",
            movie="1" if mode == "movie" else "0",
            review="1",
            stabilize="1" if mode == "world" else "0",
        )
        r = client.post(path, data=post, headers={"X-FlowLab-UI": "1"})
    assert r.status_code == 202, r.get_data(as_text=True)
    key = r.json["id"]
    print("JOB", label, key, flush=True)
    (out / (label + ".txt")).write_text(key)
    last = None
    while True:
        d = client.get(path + "/" + key).json
        if last != d["message"]:
            print(d["message"], time.strftime("%T"), flush=True)
            last = d["message"]
        if d["status"] not in ("running", "stopping"):
            break
        time.sleep(2)
    assert d["status"] == "done", d["message"]
    print("DONE", label, d["frames"], d["fps"], d.get("files", []), d["elapsed"], flush=True)


if __name__ == "__main__":
    for i in range(1, len(sys.argv), 3):
        submit(Path(sys.argv[i]), sys.argv[i + 1], sys.argv[i + 2])
