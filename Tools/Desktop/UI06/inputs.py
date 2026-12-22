"""Two local files per run, with explicit opt-in and no client-supplied paths."""

from pathlib import Path
import shutil


def configure(settings, form, upload, previous=None):
    from UI01.jobs import EXTENSIONS, local

    if not upload and form.get("pair") != "1":
        return None
    if settings.get("preset") != "lidar":
        raise ValueError("双机需要 LiDAR 主机 ZIP 和同次拍摄的普通副机视频。")
    source = None
    if upload and upload.filename:
        name = Path(upload.filename).name
    elif previous and previous.data.get("paired"):
        name = previous.data["auxName"]
        ext = Path(name).suffix.lower()
        source = previous.folder / ("secondary" + ext)
        if ext not in EXTENSIONS or not local(source, previous.folder):
            raise ValueError("历史副机文件已移走，请重新选择。")
    else:
        raise ValueError("请添加同一动作的副机视频，或切回单机。")
    ext = Path(name).suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError("副机请选择普通视频，主机请选择 Stray Scanner ZIP。")
    if "hand" not in form:
        settings["hand"] = "both"
    settings.update(paired=True, auxName=name, auxExt=ext)

    def save(folder):
        dest = folder / ("secondary" + ext)
        if source:
            shutil.copyfile(source, dest)
        else:
            upload.save(dest)
        if not dest.stat().st_size:
            raise ValueError("副机文件为空，请重新选择。")

    return save
