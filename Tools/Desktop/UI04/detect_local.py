"""Run one pass in a separate process so CUDA resources are released after inference."""

import tempfile
from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[3] / "Hands/AutoHands8/Tools"
sys.path.insert(0, str(TOOLS))
import detect


def sequence(cap, n, reverse):
    cap.set(detect.cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    # Do not seek a VFR container by frame number. The handle is delete-on-close on Windows.
    with tempfile.TemporaryFile(dir=job) as spool:
        for index in range(n):
            ok, image = cap.read()
            if not ok:
                raise ValueError(f"解码提前结束，缺少第 {index + 1} 帧。")
            if reverse:
                spool.write(memoryview(image))
            else:
                yield image
        if cap.read()[0]:
            raise ValueError("存在未配对的多余彩色帧。")
        if reverse:
            for index in range(n - 1, -1, -1):
                spool.seek(index * image.nbytes)
                yield (
                    detect.np.frombuffer(spool.read(image.nbytes), dtype="u1")
                    .reshape(image.shape)
                    .copy()
                )


if __name__ == "__main__":
    source, directory, tag, fov, quality = sys.argv[1:]
    job = Path(directory)
    detect.frames = sequence
    detect.take(
        source,
        job,
        tag=tag,
        model="fah" if quality == "full" else "fah-s",
        edge=1920 if quality == "full" else 1280,
        fov=float(fov),
        enhance=True,
        reverse=tag == "return",
        flip=tag == "return",
    )
