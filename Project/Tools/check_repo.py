"""Read-only Git index audit, or a fast local navigation check with --docs."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
PLAN = "项目开发总计划书.md"
GAME = "Project/Next/D-Evaluation/Game01/"
SOURCE = {".py", ".pyw", ".cs", ".h", ".cpp", ".cjs", ".cmd", ".ps1",
          ".html", ".js", ".css", ".uproject"}
TEXT = SOURCE | {".md", ".txt", ".csv", ".json", ".ini", ".example", ".patch"}
SPECIAL = {".gitignore", ".gitattributes", ".ignore", "FlowHMR/LICENSE", "LICENSE",
           "Project/Next/Object01/UE/.gitignore",
           "Project/Next/Interaction01/Runtime/.gitignore"}
EXCLUDED = re.compile(
    r"(?i)(?:^|/)(?:models?|weights?|mano|runtime|deps|FAH-main|assets|content|"
    r"binaries|intermediate|saved|blenderuser|archive|logs?|results|runs?|userruns|"
    r"jobs|inputs?|render|captures?|node_modules|__pycache__|dev_[^/]+|\.env[^/]*)/"
)
SECRET = re.compile(
    r"(?im)^\s*(?:SecurityToken|Password|PrivateKey|ClientSecret|AccessToken|API_KEY)\s*=\s*\S"
    r"|-----BEGIN (?:\w+ )*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|hf_|sk-proj-)[\w-]{22,}"
    r"|https?://[^/\s:@]+:[^/\s@]+@|(?:Bearer |[?&](?:access_token|signature|token)=)[\w.+/=-]{18,}"
    r"|[a-z]:[/\\]+users[/\\]+(?!public[/\\])[^/\\\s]+[/\\]"
)


# Object01/Capture is a source module. Never admit recordings or run folders.
OBJECT_CAPTURE_SOURCE = re.compile(
    r"Project/Next/Object01/Capture/(?:(?:README|S3|Boundary)\.md|Code/[A-Za-z0-9_]+\.py)"
)


# Runtime is a narrow source-module exception, never generated content.
INTERACTION_RUNTIME_SOURCE = re.compile(
    r"Project/Next/Interaction01/Runtime/(?:(?:README\.md|\.gitignore|InteractionLab\.uproject|Play\.cmd|Replay\.cmd)|"
    r"Code/[A-Za-z0-9_]+\.(?:py|ps1)|Config/Default(?:Engine|Input)\.ini|"
    r"Source/(?:InteractionLab(?:Editor)?\.Target\.cs|InteractionLab/[A-Za-z0-9_.]+\.(?:cs|cpp|h)))"
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, cwd=ROOT, check=True,
                          stdout=subprocess.PIPE).stdout


def read_index():
    entries = []
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        head, name = entry.split(b"\t", 1)
        mode, oid, stage = head.split()
        path = name.decode("utf-8")
        require(stage == b"0" and mode in (b"100644", b"100755"), f"Review mode: {path}")
        require(not path.startswith(("Project/Next/Interaction01/Blind/", "Project/Next/Interaction01/Source/")),
                f"Private evaluation or game harness: {path}")
        require(not EXCLUDED.search(path) or OBJECT_CAPTURE_SOURCE.fullmatch(path) or INTERACTION_RUNTIME_SOURCE.fullmatch(path),
                f"Local path: {path}")
        require(path in SPECIAL or Path(path).suffix.lower() in TEXT, f"Review type: {path}")
        entries.append((path, oid))
    # Report only names, never file contents or matching credential values.
    request = b"".join(oid + b"\n" for _, oid in entries)
    sizes = git("cat-file", "--batch-check=%(objectsize)", data=request).splitlines()
    require(len(sizes) == len(entries), "Index size mismatch")
    for (name, _), size in zip(entries, sizes):
        require(int(size) < 2 * 1024 * 1024, f"Review large file: {name}")
    blobs = io.BytesIO(git("cat-file", "--batch", data=request))
    files = {}
    for name, oid in entries:
        key, kind, length = blobs.readline().split()
        require(key == oid and kind == b"blob", f"Missing object: {name}")
        raw = blobs.read(int(length))
        require(blobs.read(1) == b"\n" and b"\0" not in raw, f"Not plain text: {name}")
        doc = raw.decode("utf-8-sig")
        require(not SECRET.search(doc), f"Review local path or credential: {name}")
        files[name] = raw
    return files


def check_docs(*, writing=None):
    """Check local navigation without launching Git, models or historic benchmarks."""
    project = ROOT / "Project"
    pages = [ROOT / name for name in ("AGENTS.md", "README.md", "使用与验收.md", PLAN, "Project.html")]
    pages.extend(project.glob("*.md"))
    # These are verbatim reports with relative paths into a different, archived application.
    archive = project / "Next/D-Evaluation/MotionFidelity01/Reference/History"
    pages.extend(p for p in (project / "Next").rglob("*.md") if not p.is_relative_to(archive))
    checked = 0
    plan = (ROOT / PLAN).read_text(encoding="utf-8-sig")
    for page in pages:
        doc = page.read_text(encoding="utf-8-sig")
        require(doc.strip() and doc.count("```") % 2 == 0, f"Empty page or open code block: {page}")
        pattern = r'(?:href|src)="([^"]+)"' if page.suffix == ".html" else r"\]\(([^)]+)\)"
        for link in re.findall(pattern, doc):
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            path = (page.parent / unquote(url.path)).resolve() if url.path else page
            require(path.is_relative_to(ROOT) and (path == writing or path.exists()),
                    f"{page.relative_to(ROOT)}: missing {link}")
            # Review pages also use URL fragments as video playback parameters.
            if url.fragment and path == ROOT / PLAN:
                require(f'id="{unquote(url.fragment)}"' in plan,
                        f"{page.relative_to(ROOT)}: missing anchor {link}")
            checked += 1
    print(f"PASS: {len(pages)} local pages, {checked} local links (excluding archived Motion Fidelity reports)")
    return checked


def check(files):
    def read(name):
        return json.loads(files[name].decode("utf-8-sig"))

    def verify(name, expected):
        require(hashlib.sha256(files[name]).hexdigest() == expected, f"Changed baseline: {name}")

    for name in ("README.md", "AGENTS.md", "Project.html", "Project/Next.md", PLAN,
                 "LICENSE", "THIRD_PARTY_NOTICES.md", "FlowHMR/LICENSE", "FlowHMR/THIRD_PARTY_NOTICES.md",
                 "CHANGELOG.md", "Project/Tools/desktop_check.cjs"):
        require(files.get(name, b"").strip(), f"Missing project entry: {name}")
    require(files["LICENSE"].startswith(b"MIT License") and b"Apache License" in files["FlowHMR/LICENSE"],
            "Review license scope")
    version = re.search(rb'(?m)^VERSION = "([0-9.]+)"', files["Tools/Desktop/UI04/__init__.py"])
    require(version is not None, "Desktop version missing")
    for page in ("README.md", "CHANGELOG.md", "使用与验收.md", "Project.html"):
        require(version.group(1) in files[page], f"Desktop version missing from {page}")
    require(PLAN.encode() in files["README.md"] or PLAN.encode() in files["Project.html"],
            "Plan missing from project navigation")
    plan = files[PLAN].decode("utf-8-sig")
    for link in re.findall(r"\]\(([^)]+)\)", plan):
        if "://" in link:
            continue
        target, _, anchor = unquote(link).partition("#")
        require(not target or target in files, f"Plan link: {link}")
        if not target:
            require(f'id="{anchor}"' in plan, f"Plan anchor: {anchor}")
    for name, expected in read("Project/Baseline/v82.json")["files"].items():
        if Path(name).suffix in SOURCE:
            verify(name, expected)
    for name, expected in read(GAME + "Audit/release.json")["files"].items():
        if name.startswith(("Code/", "Stage/Source/")) or GAME + name in files:
            verify(GAME + name, expected)
    rows = list(csv.DictReader(io.StringIO(files[GAME + "Report/cases.csv"].decode("utf-8-sig"))))
    verified = read(GAME + "Report/verified.json")["counts"]
    require(len(rows) == len({r["id"] for r in rows}) == 20, "Game01 cases")
    for mode, expected in (("body", (16, 733, 8074, 10995, 725, 2, 6)),
                           ("hands", (4, 218, 622, 2180, 338, 56, 42))):
        subset = [r for r in rows if r["mode"] == mode]
        fields = ("frames", "hits", "samples", "observed", "estimated", "missing")
        totals = tuple(sum(int(r[k]) for r in subset) for k in fields)
        receipt = tuple(verified[mode][k] for k in ("frames", "score", "samples", "2", "1", "0"))
        require((len(subset), *totals) == expected and totals == receipt, f"R01 {mode}")
    views = read("Deliveries/NightShift-FOV/Checks/Rebound.json")["views"]
    for view, hits in (("90", 804), ("110", 822), ("130", 850)):
        tip = views[view]["allTips"]
        require((tip["hits"], tip["n"]) == (hits, 2520), f"LensLab {view}")
    groups = read("Deliveries/NightShift-FOV/Checks/ItemTest.json")["rows"]["Both"]
    for case, hits in (("normal", 134), ("Bare", 361)):
        g = groups[case]["originallyBlocked"]
        require((g["hits"], g["n"]) == (hits, 930), f"Occlusion {case}")
    dual = read("Deliveries/NightShift-Dual01/Checks/scores.json")["All"]
    for version, hits in (("Mono", 822), ("Single", 1013), ("Dual", 1562)):
        x = dual[version]
        require(x["allTips"]["hits"] == hits and x["allTips"]["n"] == 2520, version)
        require(x["direct"] + x["inferred"] + x["missing"] == 504, f"States {version}")
    outlast = read("Deliveries/NightShift-Outlast/Checks/Assessment.json")
    m = outlast["current"]
    require((m["matched"], m["visible"], m["falseOnEmpty"], m["empty"]) == (28, 39, 1, 135)
            and outlast["screenImage"]["0.08"]["framesBothCriteria"] == 27, "Outlast")
    print(f"PASS: {len(files)} indexed text files, plan links, locked sources and summary counts")
    print("Game01 R01: 20 clips / 951 frames. LensLab, Dual01, Outlast: archived results only.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", action="store_true", help="Check local entry links instead of the Git index")
    if parser.parse_args().docs:
        check_docs()
    else:
        check(read_index())
