# 工作台记录与匿名证据接入

## 首轮登记

只通过 [UI09 正式接口](../../UI09/API.md) 维护一条需求和四个子项。工作台按轮次记录，机位、匿名样本和重跑均不增加需求数。首轮只启动冻结与盲测，原版结果冻结前不推进算法改造或成品验收。真实标识、回读时间和版本保存在本机 `Results/Interaction01/Desk/`。

每轮按项目、需求和稳定标识查重。先读状态，每次写入使用上一响应的 revision，冲突时重读并核对差异。回读时比较非目标记录，单列已有证据触发的正常复验。不直接编辑状态文件。

## 匿名交互作业

每个匿名批次一份清单、一条作业。由 [本机发布工具](Code/publish.py) 复制获准展示的脱敏结果，[Catalog](../../UI09/Catalog.md) 只读发现，工作台用现有 `linkJob` 关联。换道具、动作、分辨率、帧数或帧率时沿用同一套配置。未获准展示的资料不进入发布目录。

### 本机发布流程

1. 总设计师明确可展示样本、成果路径与范围后，由记录员核对文件和摘要。先检查画面、叠字、音轨、元数据和报告内容，确保没有身份、原始路径、盲题或评分真值。程序只做结构和摘要检查，不判断画面是否已脱敏。
2. 在 FlowLab 根目录运行下列首条命令生成随机编号。将配置保存在 `Results/Interaction01/Desk/<id>.json`。编号是 32 位小写十六进制，不编码道具名、关卡、人物或样本顺序。第二条命令预检，第三条命令才会投放到本机工作台。不会联网或自动关联工单。

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$tool = 'Project/Next/Interaction01/Desk/Code/publish.py'
$id = & $py -B -X utf8 $tool --new-id
# 先填写与编号匹配的本机配置
& $py -B -X utf8 $tool $id
& $py -B -X utf8 $tool $id --apply
```

3. 发布工具先在 Desk 暂存，预检全部通过后一次性放入 `Results/Interaction01/Published/<id>/`，已有编号拒绝覆盖。正式目录保留公开副本和 `manifest.json`。工具剥离来源字段，写入每个文件的长度与 SHA-256，媒体另写入从文件头读取的帧数与帧率。来源路径不会作为证据返回。
4. 刷新工作台，在对应子项的任务中按 `interaction01-<id>` 搜索并关联。程序接口使用 `op=linkJob`、`actionId`、`jobId`、`revision`。解除关联用 `unlinkJob`。原件和历史保留。新一轮用新编号，只有记录员确认后才更换关联。

### 统一配置

下例展示局部结果，所有尖括号字段需替换成获准的真实值。每个文件的 `from` 仅在离线配置中使用，写相对于 `Results/Interaction01` 的正斜杠路径。源文件与目标文件扩展名须一致。不能从 Private、Blind、Source、Intake、Published 及其子目录取材。禁止盘符、网络路径、短文件名、目录跳转、重解析点、多硬链接文件或脚本。预检不扫描工作区查找候选。

```json
{
  "schema": "Interaction01.1",
  "id": "<随机编号>",
  "mode": "hands",
  "status": "partial",
  "files": {
    "input.mp4": {"from": "Desk/Approved/<获准原片>.mp4", "sha256": "<64位小写摘要>"},
    "Performance.ahp": {"from": "Desk/Approved/<获准动作>.ahp", "sha256": "<64位小写摘要>"},
    "review.md": {"from": "Desk/Approved/<获准说明>.md", "sha256": "<64位小写摘要>"}
  }
}
```

| 配置 | 规则 |
|---|---|
| `status` | `running` 进行中、`failed` 失败、`partial` 局部结果、`review` 待核、`reference` 只读参考。全部媒体为 `reference=true`，均不能作为剧情成品验收依据。 |
| `mode` | hands、lidar、body，默认 hands。body 不使用 AHP 手部预览。 |
| `progress` | 可选，已有测量的 0–100 数值，不据此通过验收。 |
| `note` | 可选，最多 400 字。在首个产物下显示本次能做什么、缺什么及退回原因。 |
| `label` | 可选，最长 48 字。只写经授权的公开短标题，供任务列表和播放器区分作业。 |
| `issues` | 可选，最多 200 项，每项为 `{frame,title,note?,group?}`。从 F0 起，组名 main 或 reference，默认 main。仅填写可公开的短说明。 |
| `files` | 至少一项。失败时可只有复核报告。未产出的文件直接省略，不生成替代轨。 |

| 公开文件名 | 分组和用途 |
|---|---|
| `input.mp4`、`input2.mp4` | main 主机和可选副机，副机必须有主机。 |
| `Performance.ahp` | main，AHP1 手部动作，与现有 66 骨审片器匹配。 |
| `UE.mp4`、`compare.mp4` | main，独立实机与合成对照分列。 |
| `reference.mp4` | reference 独立参考时钟，可用于按键实机等独立录像，不与主时钟并排同步。 |
| `review.json`、`review.md` | UTF-8 脱敏复核记录，只提供下载。不要含内部命令、路径、链接或凭据。 |

视频须是单视频轨、恒定帧率、起点为零的 MP4。主组各轨同帧数、同帧率，可不同画幅。请事先核实起点对应同一时刻，工具无法从两个时钟数值判断表演是否同步。单份视频限 1 GiB，AHP 限 120 MiB，报告与清单各限 256 KiB。拒绝未知槽位、重复键、重复视频、坏签名、截断数据及越界标记。校验失败只跳过该作业，不暴露内部路径。

## 隔离验证

```powershell
.\FlowHMR\runtime\python.exe -B -X utf8 Project/Next/UI09/Code/test_catalog.py -q
.\FlowHMR\runtime\python.exe -B -X utf8 Project/Next/Interaction01/Desk/Code/test_publish.py -v
```

第二项使用临时根目录和 CPU 合成短片，检查可变时钟、主副机不同分辨率、失败和局部结果、独立参考、摘要与路径拒绝、只读媒体、关联及解绑、禁止测试资料通过成品验收。测试不读盲测原件，不写正式工作台。

## 本机审片总导航

[生成器](Code/review_index.py) 和 [页面模板](Code/review_index.html) 只生成一个离线索引。与启动交互动画的工具入口分开。工作台负责工序和验收记录，Pipeline 负责单个样本的 `Review.html`。总导航不修改工单、视频、审片页或启动器。

### 配置

总设计师确认可展示的批次后，把该批次的索引清单放在 `Results/Interaction01/Desk/Indexes/<配置名>.json`。配置名限英文字母、数字、下划线和连字符。清单内容仅存本机。下例为字段示意，文件摘要须替换为核准值。

```json
{
  "schema": "InteractionIndex.1",
  "edition": "本轮复核",
  "note": "按阶段和样本分别复核。",
  "items": [
    {
      "id": "R-01",
      "stage": "开发",
      "action": "公开动作名",
      "prop": "公开道具名",
      "verdict": "待复验",
      "reason": "填写核准的观察结果、失败原因或未测范围。",
      "files": {
        "review": {
          "path": "Deliveries/FlowLab-Interaction01/Example/Review.html",
          "sha256": "<64位小写十六进制摘要>"
        }
      }
    }
  ]
}
```

- `stage` 只取前测、开发、留出。按该顺序展示，组内保留主记录的清单次序。每行编号唯一。索引按主记录统计结论，工作台按需求和工序记录进度。
- `verdict` 必填，可为通过、局部失败、未通过、待复验、进行中或未测。只看问题会保留局部失败、未通过和待复验。结论与原因由批次负责人提供，工具不按文件有无推断通过。
- `files` 按已有角色填写。允许 `input` 主机原片、`input2` 副机原片、`review` 同帧 Review.html、`ue` 独立实机回放、`play` 独立时钟按键实机、`report` 报告、`still` 问题图。未获准的样本不列入清单。无证据的未测记录可用空对象。视觉拒绝时仅提供已有的失败轨和报告。
- 每个文件都要有经核准的 `path` 与 `sha256`。路径相对 FlowLab 根目录，只允许 `Deliveries/FlowLab-Interaction01/` 与 `Results/Interaction01/` 内的公开成果。使用正斜杠。不公开保密目录、符号链接、硬链接、外部网址、任意程序或未授权素材。索引不递归检查其他页面的嵌入资源，单片审片由其生成方另验。
- 行内可填 `variantOf` 或 `versionOf`，分别引用同轮基础记录或当前主记录 ID。同源版本归入同一行，原片签名必须一致。可展开查看旧版、失败记录和变体。搜索和只看问题会查找折叠内容。轮次按钮统计主记录，另列版本对照数，不把变体当成独立样本。
- 根对象可加 `highlight`，包含 `title`、`summary`、`risk` 三段公开文字、`poster` 问题图、`comparison` 同屏 MP4 和可选 `previous` 前版对照 MP4。媒体使用相同的签名结构。点击图片可放大，点击视频入口才播放。
- 根对象的 `finalReport` 为可选布尔开关。启用时只链接总设计师批准的固定文件 `Results/Interaction01/Blind/Final.md`，不开放目录，不读取其他资料，不将报告作为签名工单附件。

### 按 E 试玩入口

一份明确授权的可播放记录可增加以下 `trial` 对象。只使用已封存的 `transfer/clip.json`、同目录 `Performance.ahp`，以及获准核实按键时的同批 `play/verified.json`。索引不接收外部命令行、脚本路径或额外参数。

```json
{
  "trial": {
    "job": "<32位小写十六进制匿名作业编号>",
    "path": "Results/Interaction01/Runs/Example/transfer/clip.json",
    "sha256": "<clip.json摘要>",
    "ahpSha256": "<Performance.ahp摘要>",
    "verifiedSha256": "<可选的按键实机verified.json摘要>"
  }
}
```

正式发布时，[试玩校验工具](Code/try_clip.py) 在 `Deliveries/FlowLab-Interaction01/试玩` 下为每份获准记录生成独立 CMD。双击后先验证清单、作业、统一入口、片段和相邻骨骼，再将固定相对路径交给 [Runtime/Play.cmd](../Runtime/Play.cmd)。工具不会接受拖入的附加参数或自行挑选批次。目录或输入摘要发生变化后拒绝启动。保留原工程目录结构及对应本机清单。

导航仅给出文件位置及操作提示，不执行命令。E 开始，等待时按 E 继续。无等待点时只验证启动。有中途停顿须核实按键后源时钟推进。只有回读证明暂停时确有接管且按键后续播，才标记持握等待。未验证的等待点只标续播未核。局部或未通过的结果标为诊断，未测条目不生成入口。拒绝结果保留视频和原因，不能用启动成功代替交互验收。

### 预览与发布

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$index = 'Project/Next/Interaction01/Desk/Code/review_index.py'
& $py -B -X utf8 $index $name
# 获准发布后才运行下一行
& $py -B -X utf8 $index $name --publish
```

默认预览写入 `Results/Interaction01/Desk/Preview/<配置名>/看结果.html`，不生成试玩命令。正式页面为 `Deliveries/FlowLab-Interaction01/看结果.html`。生成前先校验整份清单，再逐个核对文件的签名。缺件或签名不匹配时不替换页面。更新已生成的正式入口还需 `--replace <现有入口的SHA-256>`，其他文件不可覆盖。

隔离测试入口为 `FlowHMR/runtime/python.exe -B -X utf8 Project/Next/Interaction01/Desk/Code/test_review_index.py --browser -v`。在 Desk 测试目录中临时模拟两个输出位置，用合成视频和本机 Chrome 验证离线访问、搜索、筛选、弹窗及不同画幅。测试本身不会发布正式入口。

### 本轮本机交付

正式入口已生成，配置名 `Final01`。15 条记录合并为 8 个主入口和 7 个对照版本，11 份可运行输出只开放诊断。两份按键录像确认受控持握等待，其余不作此结论。B 首次独立留出 0/2，回归已有局部输出但仍不合格。C 新题 0/1。后续需解决持续接触与释放、换手支撑和负例可靠性，再做独立盲测。

本机 `Results/Interaction01/Desk/Acceptance/Final01/` 保存页面与工作台截图、浏览器检查、链接检查和启动前校验。正式入口检查了全部 14 份单片审片、两轮重点对照视频、按键录像和 11 个启动器的位置与输入签名。未从导航自动启动 UE。工作台在正式状态副本上只读验证 17 个审片组，保留失败轨。
