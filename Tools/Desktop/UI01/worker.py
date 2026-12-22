"""Isolated desktop entry for existing AutoHands presets. No model imports in the web service."""
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    task = Path(sys.argv[1]).resolve()
    options = json.loads((task / "task.json").read_text(encoding="utf-8"))
    source = task / ("input" + options["ext"])
    if options["preset"] == "lidar":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from UI04.worker import run_job
        run_job(task, options)
        sys.exit(0)
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "Hands/AutoHands8/Tools"))

    common = dict(quality=options["quality"], fov=options["fov"], make_video=options["movie"])
    if options["preset"] == "near":
        import near_game82
        # 8.2 has no --work. R in this entry point is only the base for UserRuns.
        # Only this child process sees the redirected output path.
        near_game82.R = task
        near_game82.process(source, **common)
    else:
        import pipeline
        pipeline.process(source, profile=options["preset"], work=task / "Run",
                         with_blender=options["blend"], fbx=options["blend"], **common)
