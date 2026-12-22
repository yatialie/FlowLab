"""No-console entry point shared by the desktop shortcut and 01_FlowHMR.cmd."""

import ctypes
import os
from pathlib import Path
import runpy
import sys


def main():
    lab = Path(__file__).resolve().parents[1]
    host = lab / "FlowHMR"
    desktop = lab / "Tools/Desktop"
    entry = host / "tools/windows/desktop_launcher.pyw"
    if not entry.is_file() or not (desktop / "UI04/worker.py").is_file():
        ctypes.windll.user32.MessageBoxW(
            None, "未找到完整的本机 FlowLab 程序。请检查运行环境。", "FlowLab", 16
        )
        return
    os.chdir(host)
    sys.path.insert(0, str(desktop))
    from UI04 import VERSION
    os.environ.update(FLOWLAB_BODY="Lab52", FLOWLAB_DESKTOP="1", FLOWLAB_PAIR_VERSION=VERSION,
                      PYTHONPATH=str(desktop))
    sys.argv = [str(entry), "--port", "60550"]
    runpy.run_path(str(entry), run_name="__main__")


if __name__ == "__main__":
    main()
