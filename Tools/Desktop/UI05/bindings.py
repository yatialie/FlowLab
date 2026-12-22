"""Optional, offline FBX bindings for the desktop preview and animation exporter."""
import hashlib
import json
from pathlib import Path

from flowhmr.character_files import CharacterFiles, MAX_MODEL_BYTES


ROOT = Path(__file__).resolve().parents[3] / "Results/UI05/Bindings"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def motion_source(original):
    if original.suffix.lower() != ".fbx" or not ROOT.is_dir():
        return original
    try:
        key = digest(original)
        manifest = ROOT / (key + ".json")
        rig = ROOT / (key + ".fbx")
        if not manifest.is_file() or not rig.is_file():
            return original
        if (manifest.resolve() != manifest or rig.resolve() != rig or
                manifest.stat().st_size > 65536 or not 0 < rig.stat().st_size <= MAX_MODEL_BYTES):
            return original
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if (isinstance(data, dict) and data.get("source_sha256") == key and
                data.get("rig_sha256") == digest(rig)):
            return rig
    except (ValueError, OSError, RuntimeError):
        pass
    return original


class MotionFiles(CharacterFiles):
    # Registration, textures, expiry and library.bundle() keep the original path.
    def resource(self, ticket, texture=None):
        source = super().resource(ticket, texture)
        return motion_source(source) if source and texture is None else source
