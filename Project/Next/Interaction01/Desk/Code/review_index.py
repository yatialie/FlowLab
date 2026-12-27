"""Build a local navigation page from one explicitly approved, content-pinned list."""
import argparse
import base64
import hashlib
from html import escape
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import sys
import tempfile
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "Tools/Desktop/UI09"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog
import try_clip


DESK = "Results/Interaction01/Desk"
DELIVERY = "Deliveries/FlowLab-Interaction01"
OUTPUT = DELIVERY + "/看结果.html"
FINAL_REPORT = "Results/Interaction01/Blind/Final.md"
TEMPLATE = Path(__file__).with_suffix(".html")
SCHEMA = "InteractionIndex.1"
STAGES = ("前测", "开发", "留出")
VERDICTS = {"通过": "pass", "局部失败": "partial", "未通过": "fail",
            "待复验": "check", "进行中": "working", "未测": "pending"}
ROLES = {
    "input": ("原片", (".mp4",)), "input2": ("副机原片", (".mp4",)),
    "review": ("同帧审片", (".html",)), "ue": ("实机回放", (".mp4",)),
    "play": ("按键实机", (".mp4",)), "report": ("报告", (".md", ".html", ".pdf", ".json", ".txt")),
    "poster": ("对比预览", (".jpg", ".png")), "comparison": ("实机对比", (".mp4",)),
    "still": ("问题图", (".jpg", ".png")),
}
NAME = re.compile(r"[a-zA-Z0-9_-]{1,64}")
MARKER = "<!-- FlowLab InteractionIndex.1 -->"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(value, limit=100):
    require(isinstance(value, str) and value.strip() and len(value) <= limit
            and not re.search(r"[\x00-\x1f\ud800-\udfff\\]|(?:[a-zA-Z]+:|\.{1,2})/|(?:^|\s)/[\w.-]+/", value),
            "请使用简短的公开文字，不填路径或网址")
    return escape(value.strip(), quote=True)


def public_path(role, item):
    require(isinstance(item, dict) and set(item) == {"path", "sha256"}, "链接需要固定路径和签名")
    path, sha = item["path"], item["sha256"]
    require(isinstance(path, str) and len(path) <= 512 and isinstance(sha, str)
            and re.fullmatch("[a-f0-9]{64}", sha), "路径或 SHA-256 无效")
    require(path.startswith((DELIVERY + "/", "Results/Interaction01/")), "链接超出交付范围")
    parts = path.split("/")
    require(all(re.fullmatch(r"[\w-][\w .()（）-]*", s) and not s.endswith((" ", "."))
                and not PureWindowsPath(s).is_reserved()
                and not s.casefold().startswith(("private", "blind", "source", "intake"))
                for s in parts), "禁止引用非公开目录或特殊路径")
    require(Path(path).suffix.lower() in ROLES[role][1], "资料类型不符")
    if role == "review":
        require(parts[-1].casefold() == "review.html", "同帧审片入口须为独立 Review.html")
    require(path.casefold() != OUTPUT.casefold() and parts[-1].casefold() != "启动交互动画.cmd",
            "总导航与制作工具入口必须分开")
    return path


def validate(doc):
    require(doc.get("schema") == SCHEMA and not doc.keys() - {"schema", "edition", "note", "items", "highlight", "finalReport"},
            "索引清单版本或字段不符")
    require(type(doc.get("finalReport", False)) is bool, "主报告只接受固定入口开关")
    label(doc.get("edition"), 64)
    if "note" in doc:
        label(doc["note"], 200)
    items = doc.get("items")
    require(isinstance(items, list) and items, "未列入获准的审片记录")
    ids, jobs, files = set(), set(), {}
    # Complete the authorization checks for the whole list before opening
    # any named media. No folder scanning or following links in other pages.
    for row in items:
        require(isinstance(row, dict) and row.keys() - {"trial", "variantOf", "versionOf"} == {"id", "stage", "action", "prop",
                                                                  "verdict", "reason", "files"}, "记录字段不完整")
        key = row["id"]
        require(isinstance(key, str) and NAME.fullmatch(key) and key.casefold() not in ids, "记录编号无效或重复")
        ids.add(key.casefold())
        require(row["stage"] in STAGES and row["verdict"] in tuple(VERDICTS), "请明确填写轮次与结论")
        label(row["action"])
        label(row["prop"])
        label(row["reason"], 300)
        entries = row["files"]
        require(isinstance(entries, dict) and entries.keys() <= ROLES.keys() - {"poster", "comparison"}, "资料角色不符")
        require("input2" not in entries or "input" in entries, "缺少主机原片")
        require(row["verdict"] != "通过" or entries, "通过记录须提供相应证据")
        if "trial" in row:
            spec = row["trial"]
            try_clip.validate(spec)
            require(spec["job"] not in jobs and row["verdict"] != "未测", "请核对试玩编号或未测状态")
            jobs.add(spec["job"])
        for role, item in entries.items():
            path = public_path(role, item)
            require(files.setdefault(path, item["sha256"]) == item["sha256"], "同一文件出现不同签名")
    originals = {row["id"]: row for row in items if "variantOf" not in row}
    for row in items:
        require(not ("variantOf" in row and "versionOf" in row), "每个版本只能有一个来源")
        if "variantOf" in row or "versionOf" in row:
            key = row.get("variantOf", row.get("versionOf"))
            require(isinstance(key, str) and key in originals and row["stage"] == originals[key]["stage"],
                    "版本必须关联同一轮次的一条原记录")
            require("versionOf" not in row or "versionOf" not in originals[key], "旧版必须指向本轮主记录")
            if "input" in row["files"] and "input" in originals[key]["files"]:
                require(originals[key]["files"]["input"]["sha256"] == row["files"]["input"]["sha256"],
                        "合并版本的原片摘要不一致")
    if "highlight" in doc:
        block = doc["highlight"]
        require(isinstance(block, dict) and block.keys() - {"previous"} ==
                {"title", "summary", "risk", "poster", "comparison"},
                "对比资料字段不完整")
        for key in ("title", "summary", "risk"):
            label(block[key], 160)
        for role in ("poster", "comparison", "previous"):
            if role not in block:
                continue
            path = public_path("comparison" if role == "previous" else role, block[role])
            require(files.setdefault(path, block[role]["sha256"]) == block[role]["sha256"], "对比签名不一致")
    return files


def verify(fs, path, fingerprint):
    require(fs.exists(path), "已列资料缺失、为空或存在链接")
    before = fs.info(path)
    digest = hashlib.sha256()
    with (fs.root / path).open("rb") as source:
        stat = os.fstat(source.fileno())
        require(os.path.samestat(before, stat) and stat.st_nlink == 1, "文件已替换")
        while chunk := source.read(1024**2):
            require(source.tell() <= before.st_size, "文件仍在写入")
            digest.update(chunk)
        final = os.fstat(source.fileno())
        require(source.tell() == before.st_size == final.st_size and before.st_mtime_ns == final.st_mtime_ns
                and final.st_nlink == 1 and digest.hexdigest() == fingerprint, "签名不符或文件发生变化")


def link(role, entries, destination):
    if role not in entries:
        return ""
    path = entries[role]["path"]
    text = ROLES[role][0]
    if "input2" in entries and role in ("input", "input2"):
        text = "原片 A" if role == "input" else "原片 B"
    href = quote(posixpath.relpath(path, posixpath.dirname(destination)), safe="/-_.")
    symbol = "play" if role in ("review", "play", "ue") else "external"
    return (f'<a class="open {role}" target="_blank" rel="noopener noreferrer" href="{href}">'
            f'{text}<svg><use href="#{symbol}"/></svg></a>')


def row_html(row, destination, trial, family, children=0):
    status = VERDICTS[row["verdict"]]
    stage = STAGES.index(row["stage"])
    files = row["files"]
    views = "".join(link(k, files, destination) for k in ("review", "input", "input2", "still"))
    if row["verdict"] == "未通过" and not trial and "ue" not in files:
        views = views.replace(">同帧审片<", ">失败审片<")
    extra = "".join(link(k, files, destination) for k in ("play", "ue", "report"))
    detail = ""
    if trial:
        href = quote(posixpath.relpath(trial["path"], posixpath.dirname(destination)), safe="/-_.")
        preview = destination != OUTPUT
        note = ("位置预览，尚未生成试玩入口。" if preview else "") + trial["note"]
        extra += (f'<button class="location" type="button" data-file="{href}" data-tip="{escape(note)}" '
                  f'aria-haspopup="dialog"><svg><use href="#folder"/></svg>试玩位置</button>')
        badge = "诊断 · 无接管" if trial["mode"].endswith("无接管") and trial["mode"].startswith("诊断") else trial["mode"]
        detail = f'<span class="trialMode" title="{escape(note)}">{escape(badge)}</span>'
    elif "play" in files:
        detail = '<span class="trialMode">仅提供录像</span>'
    missing_view = '<span class="na">未收录视频</span>' if extra else '<span class="na">暂无可看资料</span>'
    missing_extra = '<span class="na">未收录</span>' if views else ""
    extra_rows = (f'<button class="versions" aria-expanded="false" data-toggle="{family}" '
                  f'type="button" data-count="{children}">另 {children} 版</button>') if children else ""
    sub = ' class="subrow"' if row["id"] != family else ""
    tag = "变体对照" if "variantOf" in row else "旧版" if "versionOf" in row else row["stage"]
    return f"""<tr data-stage="{stage}" data-status="{status}" data-family="{family}"{sub}>
      <td><span class="stage">{tag}</span><span class="key">{row['id']}</span></td>
      <th scope="row"><div class="titleLine"><strong>{label(row['action'])}</strong>{extra_rows}</div><span class="prop">{label(row['prop'])}</span></th>
      <td><span class="badge {status}"><i></i>{row['verdict']}</span>{detail}</td>
      <td class="reason">{label(row['reason'], 300)}</td>
      <td><div class="links">{views or missing_view}</div></td>
      <td><div class="links">{extra or missing_extra}</div></td>
    </tr>"""


def render(doc, destination, trials):
    items = sorted(doc["items"], key=lambda row: STAGES.index(row["stage"]))
    originals = [row for row in items if "variantOf" not in row and "versionOf" not in row]
    roots = {row["id"]: row.get("versionOf", row["id"]) for row in items if "variantOf" not in row}
    groups = {row["id"]: [] for row in originals}
    for row in items:
        key = roots[row.get("variantOf", row["id"])]
        if key != row["id"]:
            groups[key].append(row)
    rows = []
    for row in originals:
        key = row["id"]
        rows.append(row_html(row, destination, trials.get(key), key, len(groups[key])))
        for child in groups[key]:
            rows.append(row_html(child, destination, trials.get(child["id"]), key))
    filters = "".join(
        f'<button type="button" data-filter="{i}" aria-pressed="{str(i == -1).lower()}">'
        f'{title}<b>{sum(i == -1 or row["stage"] == title for row in originals)}</b></button>'
        for i, title in enumerate(("全部", *STAGES), -1))
    summary = []
    for verdict, code in VERDICTS.items():
        count = sum(row["verdict"] == verdict for row in originals)
        if count:
            summary.append(f'<span class="{code}"><i></i>{verdict} <b>{count}</b></span>')
    if len(items) > len(originals):
        summary.append(f'<span class="pending"><i></i>版本对照 <b>{len(items)-len(originals)}</b></span>')
    feature = ""
    if "highlight" in doc:
        block = doc["highlight"]
        def url(key):
            return quote(posixpath.relpath(block[key]["path"], posixpath.dirname(destination)), safe="/-_.")
        previous = (f'<a class="previous" href="{url("previous")}" target="_blank" rel="noopener noreferrer">'
                    '查看上一轮实机对比<svg><use href="#external"/></svg></a>') if "previous" in block else ""
        feature = f"""<section class="highlight">
          <a class="still" href="{url('poster')}" target="_blank" rel="noopener noreferrer" title="放大查看对比图">
            <img src="{url('poster')}" alt="同帧实机对比预览"></a>
          <div class="featureText"><strong>{label(block['title'], 160)}</strong>
            <span>{label(block['summary'], 160)}</span><span class="risk">{label(block['risk'], 160)}</span></div>
          <div class="cta"><a class="watch" href="{url('comparison')}" target="_blank" rel="noopener noreferrer">
            <svg><use href="#play"/></svg>播放实机对比</a>{previous}</div>
        </section>"""
    report = ""
    if doc.get("finalReport"):
        href = quote(posixpath.relpath(FINAL_REPORT, posixpath.dirname(destination)), safe="/-_.")
        report = (f'<a class="open report mainReport" target="_blank" rel="noopener noreferrer" href="{href}">'
                  '独立验收主报告<svg><use href="#external"/></svg></a>')
    values = dict(EDITION=label(doc["edition"], 64), FILTERS=filters, SUMMARY="".join(summary), REPORT=report,
                  NOTE=label(doc["note"], 200) if "note" in doc else "",
                  HIGHLIGHT=feature,
                  ROWS="\n".join(rows),
                  FOLDER=("双击「试玩」目录中对应的入口，按 E 开始。" if destination == OUTPUT
                          else "预览不生成试玩入口。") if trials else "")
    template = TEMPLATE.read_text(encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", template, re.S).group(1)
    values["SCRIPT_HASH"] = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return re.sub(r"@@([A-Z_]+)@@", lambda m: values[m[1]], template).encode("utf-8")


def safe_folder(root, relative):
    parent = root
    for part in relative.split("/"):
        parent /= part
        parent.mkdir(exist_ok=True)
        require(catalog._Files(root).directory(parent.relative_to(root).as_posix()) and parent.resolve() == parent,
                "输出目录不安全")
    return parent


def atomic_write(target, payload, overwrite=False):
    handle = tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if overwrite:
            temp.replace(target)
        else:
            temp.rename(target)
    finally:
        temp.unlink(missing_ok=True)


def generate(root, name, *, publish=False, replace=None):
    root = Path(root).absolute()
    require(root == root.resolve() and NAME.fullmatch(name) and not PureWindowsPath(name).is_reserved(),
            "根目录或清单名无效")
    fs = catalog._Files(root)
    manifest = f"{DESK}/Indexes/{name}.json"
    doc = catalog.interaction_json(fs.read(manifest, 1024**2))
    files = validate(doc)
    if doc.get("finalReport"):
        require(fs.exists(FINAL_REPORT), "已授权的主报告尚未就绪")
    for path, signature in files.items():
        verify(fs, path, signature)
    trials, commands = {}, {}
    for row in doc["items"]:
        if "trial" in row:
            result = try_clip.inspect(fs, row)
            trials[row["id"]] = result
            commands[result["path"]] = try_clip.command(name, row["trial"], result["pin"])
    destination = OUTPUT if publish else f"{DESK}/Preview/{name}/看结果.html"
    payload = render(doc, destination, trials)
    safe_folder(root, posixpath.dirname(destination))
    target = root / destination
    existing = None
    if os.path.lexists(target):
        existing = catalog._Files(root).read(destination, 16 * 1024**2)
        require(existing.startswith(MARKER.encode()), "已有文件不属于总导航，未覆盖")
        require(not publish or existing == payload or replace == hashlib.sha256(existing).hexdigest(),
                "更新正式索引需指定当前版本的 SHA-256")
    else:
        require(not replace, "待更新的旧版不存在")
    pending = []
    if publish and commands:
        safe_folder(root, try_clip.LOCATION)
        for relative, content in commands.items():
            if os.path.lexists(root / relative):
                require(catalog._Files(root).read(relative) == content, "试玩入口已存在不同内容，未覆盖")
            else:
                pending.append((relative, content))
    created = []
    try:
        for relative, content in pending:
            atomic_write(root / relative, content)
            created.append((relative, content))
        if existing != payload:
            atomic_write(target, payload, overwrite=existing is not None)
    except OSError:
        for relative, content in created:
            if catalog._Files(root).read(relative) == content:
                (root / relative).unlink()
        raise
    return target


def main():
    parser = argparse.ArgumentParser(description="只校验并索引已授权的本机审片资料。默认输出到 Desk 预览目录。")
    parser.add_argument("name", help="Desk/Indexes 中的配置名，不含扩展名")
    parser.add_argument("--publish", action="store_true", help="写入交付目录的看结果.html")
    parser.add_argument("--replace", metavar="SHA256", help="更新现有正式入口时提供旧文件摘要")
    args = parser.parse_args()
    try:
        target = generate(ROOT, args.name, publish=args.publish, replace=args.replace)
    except (ValueError, OSError, RecursionError) as exc:
        parser.exit(1, "生成失败。" + (str(exc) if type(exc) is ValueError else "请检查本机清单与已授权文件") + "\n")
    print(target)
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
