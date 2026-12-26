# UI09 本机目录与证据

## 接口约定

按 [API](API.md) 由 `UI09.catalog.collect(root)` 只读返回需求和作业。Object01 牙缸需求与动作键为 `object01-cup` 与 `object01-cup-take`，手电为 `object01-torch` 与 `object01-torch-focus`。牙缸只计一次，含三个机位、双机辅助、两档持握等条件。清晨清单请跳过对应的拿牙缸动作，独立的后续动作保留。

本机 `Results/UI09/Imports/morning.json` 接受 `{"requirements":[...]}`，字段同 API，需求和动作各有稳定唯一的 id。清单与 Object01 同键时保留 Object01 动作，合并同需求下的不同动作。无清单仍可用。清单不能授权文件读取。

## 供 Web 和 Player 对接

- 作业 `status` 沿用原值，例如 done、running。Catalog 附加 `statusLabel` 中文显示名。Web 可用 `j.statusLabel || j.status`，后端需保留 statusLabel。`progress` 为 **0 到 100 的数值**，有值时直接加 %，缺失不显示。UI01 的工作进度从 0–1 换算，UI02/03 原值即百分数。正在运行时至多 99，完成状态只认任务文件。
- `category` 分为历史作业、审片记录、参考基准，`module` 标明来源模块。参考基准以 `Game01 · R01` 开头，只列入 jobs。主轨用 source / ue，AHP 用 skeleton，合成对照用 report 和 compare=true。证据路径仅供后端签发同源 URL。
- Game01 继续使用现有 `group=game01-r01-B01` 等键。全身组有原片 source、独立回放 ue 和 **kind=report，title 末尾为“实机逐帧骨骼”** 的 CSV。仅同组 source 和 ue 都存在且起点和帧数相同的全身回读，CSV 增加 `format=ue-poses-csv`、`role=skeleton`、`startFrame=0`、`frames` 和 `fps`，供 Player 识别。B07 从原片 F6 才开始有输出，仅看已补缺帧的同步对照，不并排对齐。H 组继续用 AHP。
- CSV 来自 `Runs/R01/Play/<编号>/poses.csv`，是**独立 UE 回放的骨骼读数**，与源动作评分真值分开。表头前 8 列为 frame、眼位 XYZ、pitch、yaw、roll、hfov，此后每个骨名对应数据行 7 列 XYZ（厘米）和四元数 XYZW。帧从 0 起。只读显示，不进入识别或写回评分。

## 本机数据审计

首轮完整目录为 45 项需求、79 个动作。清晨合并后共 44 场、78 个动作，另有手电。通过数只认正式动作验收，本轮为零。未录入示例负责人、工期或卡点开始时刻，缺少截止时间时不推断逾期。清晨的初始优先级沿用[本机清单](Morning.md)，手电尚未指定优先级。

| 类别 | 数量 | 来源和边界 |
|---|---:|---|
| 历史作业 | 32 | FlowHMR 全身 11、UI01 手部与深度 6、旧 UserRuns 3、UI02 转 UE 8、UI03 防滑 4。UI04、06、07 由原作业的采集类型、配对和指尖文件区分，避免重复。 |
| 参考基准 | 20 | Game01 R01 全身 16、手部 4，读取已存的 118 条问题区间，单独标出开头缺失的回放。 |
| 审片记录 | 3 | UI05 角色适配审片、UI06 和 UI07 双机对照。没有可靠的任务键时保留独立记录。 |

历史作业以任务清单中的原状态为准。本机快照含 29 条 done 和 3 条旧版已导出。每次刷新重读任务，仅对运行中的桌面任务取日志末尾 32 KiB 的进度数字，不回传日志或推断进程存活。任务未写回结束状态时，异常退出可能留下旧进度。历史作业共读到 50 个待查帧，每条最多显示 100 个不同帧，完整列表保留在原表。

Object01 的本机裁定保存在 `Results/UI09/Imports/object01.json`，与同目录的清晨摘要一起留在本机，迁移需另保留这两份清单。按 [Object01 记录](../Object01/README.md)、采集、握姿、UE 和独立复核手工整理结论与问题帧。导入时校验独立复核记录的摘要，更改或缺失会将已通过的技术条件标为待复验。S1 原片、识别 AHP 与独立 UE 录像按机位匹配，S2 用相应杯径的局部骨骼。B+C 只作辅助。R1 程序演示、清晨静音分场参考均独立分组，不能代替实机验收。第 08 场的两个动作共用一段参考片。

只枚举明确的作业目录、文件名和导出类型。清单中的任意路径、URL、历史和任务绑定不进入工作台。分场参考只按场号、需求与动作标识生成固定路径，帧数和时长来自通过文件大小核对的分场表。读取元数据限制长度，拒绝目录联接、符号链接及多硬链接文件。UI02/03 的合成对照保留为报告。未遍历私人素材库、角色原件、安装版工作区和独立手模实验。旧样例和实验记录没有新的制作指令，未转为需求。

## S4 受控复验接入

已启用本机 `Results/UI09/Imports/object01-s4.json`，只接一批完整 S4 证据，不拼接 S3 的握姿或实机。清单根字段为 `schema="Object01.S4.1"`、`enabled=true`、`fps=30`、`frames=170`、`playFrames=897`、`sha256` 和可选的 `issues`，摘要及问题点格式与下节相同。只要有 S4 清单，停用或校验失败时也不回退成 S3。S3 独立审片和 S1、S2 的历史证据保留。

S4 默认组 `S4-Normal`，随后为 Small、Offset、Both、Play。前四组并排同步原片 A、原片 B、骨骼、实机。交互录像 `S4-Play` 单列，使用独立时钟。首录在 F788 中断，`S4-Play-Incomplete01` 仅作失败存档，不参与审片组选择。所有 S4 证据为受控参考，不能代替剧情成品验收。

| 摘要键 | 固定路径，除 Deliveries 外均相对 Results/Object01 |
|---|---|
| `source.A`、`source.B`、`series`、`captureIndex` | 同两机 `UE/S3Source/Input/A.mp4`、`B.mp4`，以及 `Capture/S3-AB/series.csv`、`summary.json` |
| `gripIndex`、`motion`、`events`、`ownership` | `Grip/S4/` 下的 `manifest.json`、`Motion.csv`、`motion_events.csv`、`ownership.csv` |
| `grip.X` | `Grip/S4/X.ahp`，X 为 Normal、Small、Offset、Both |
| `ue.Y`、`inputs.Y`、`control.Y` | `UE/S4-Y/` 下的 `UE.mp4`、`input.json`、`control.csv`，Y 为上述四组及 Play |
| `qa`、`review` | `QA/S4/Review.md`、`Deliveries/FlowLab-Object01/S4/Review.html` |

以上都须签名。另可签入 `observations`、`runtime.Y`、`bones.Y`、`frames.Y`、`poses.Y`、`compare.X`，与 S3 同名但根目录限定为 S4。可选 `dock.Play` 对应 `UE/S4-Play/dock.csv`，`verified.Y` 对应各组 `verified.json`，须同时有对应骨骼回读。输入清单和骨骼二进制只作校验，不提供给浏览器。内嵌的文件路径只用于核对目录后缀和文件名，不按它取文件。

另已签入 `editIndex` 与 `edit.X` 对应的 `Grip/Edit-S4/manifest.json` 和六份可编辑工程（含 OriginalA 和 OriginalB），`dynamics.X` 对应 `Grip/S4-Dynamics/X.csv`。位移表从 F1 开始，F153 表示 F152 至 F153 的变化。逐帧独立复核 `audit.Y` 来自 `QA/S4Full01/Y.csv`，按键终验与首录失败的 `qaPlay`、`qaFailure` 分别使用 `QA/S3PlayS4Final01/S4.md`、`QA/S3PlayS4Failed01/S4.md`。

每次读取要确认各组所载的四条骨骼、运动、事件、绑定共七份输入摘要均与本批一致，原片、双机识别、握姿、UE 回读能对应同一组。手杯绑定由 `Motion.csv` 的 phase 等于 2 决定，与 `ownership.csv` 的 attached 以及四组回放的 active 对照。手指锁握用 finger_locked 单独核对。文件齐备不能证明动作成品通过验收。

正式启用前后分别建立隔离服务，直接复制原状态数据到新的测试工作台，禁止新服务打开正式状态、锁或备份。用浏览器核查标准杯 F96 双机、骨骼和 UE 实机，单独选择 Play，最后复查 S2-BC F79 悬空失败片。启用顺序见下文。

本机启用记录包含 74 份文件摘要、13 个审片定位点。两次隔离浏览器复测均从正式 V37 副本开始，只触发一次证据变化复验到 V38，刷新稳定。确认标准杯 F96 四画面同步、缩小移位 F153、独立交互 F371 和 S2-BC F79。截图及接口复核摘要在 `Results/UI09/Acceptance/Catalog-S4`。正式版本仍为进行中、待复验。原桌面进程未重启，下一次正常退出再启动后自动加载新组。

## S3 受控复验接入

仅对 `object01-cup` 下的 `object01-cup-take` 追加四组证据。启用后依次显示 `S3-Normal`、`S3-Small`、`S3-Offset`、`S3-Both`，保留 S1、S2、R1 和旧试玩参考。四组共用 R1 的两路重录，每组分别含两条 source、适配后的 skeleton 和独立 ue。全部标为 `reference=true`，仅供受控复验，不计剧情成品验收。清单不能写入进度、工序、验收或人员。

### 清单

预留本机 `Results/UI09/Imports/object01-s3.json`，默认不存在。根字段为 `schema="Object01.S3.1"`、`enabled=true`、`fps=30`、`frames=170` 和 `sha256`（下表键名映射至小写 64 位十六进制摘要）。可选 `issues` 数组，每项仅取 `case`、`frame`、`title` 和 `note`。问题帧从 0 起，限对应档位及有效帧范围。不要填入文件路径或 URL。

下表 `X` 分别取 Normal、Small、Offset、Both，`Y` 还可取明确选定的交互版本 Play、Play2 或 Play3。除标明 Deliveries 外均相对 `Results/Object01`。QA 与合成对照目录为预留约定，正式启用前须对照各组产物确认。

| 摘要键 | 唯一对应文件 | 要求 |
|---|---|---|
| `source.A`、`source.B` | `UE/S3Source/Input/A.mp4`、`B.mp4` | 两路必需 |
| `grip.X` | `Grip/S3/X.ahp` | 四档必需 |
| `ue.X` | `UE/S3-X/UE.mp4` | 四档必需 |
| `motion`、`events` | `Grip/S3/Motion.csv`、`Grip/S3/motion_events.csv` | 必需 |
| `series` | `Capture/S3-AB/series.csv` | 必需 |
| `qa` | `QA/S3/Review.md` | 必需 |
| `review` | `Deliveries/FlowLab-Object01/S3/Review.html` | 必需 |
| `observations`、`compare.X` | `Grip/S3/evidence.csv`、`Deliveries/FlowLab-Object01/S3/Clips/X.mp4` | 可选，列出即校验 |
| `ue.Play3` | `UE/S3-Play3/UE.mp4` | 复验后用作本轮交互审片，须同时填写根字段 `playFrames` |
| `dock.Play3` | `UE/S3-Play3/dock.csv` | 仅供 Play3 跟踪游戏锚点的落点修正，独立于原识别轨迹 |
| `ue.Play`、`ue.Play2` | `UE/S3-Play/UE.mp4`、`UE/S3-Play2/UE.mp4` | 仅兼容各自的旧版失败记录，三者禁止并选 |
| `runtime.Y`、`control.Y`、`frames.Y`、`bones.Y` | `UE/S3-Y/` 下同名 CSV，骨名为 `bones.txt` | 可选，交互附件须与录像版本一致 |
| `poses.Y` | `UE/S3-Y/UE-pose.bin` | 可选，只核对签名、帧号与长度，不提供下载 |

两机原片各 1920 × 1440，四档回放和骨骼均与原片同帧。按键交互整段独立计帧，禁止与上述轨道并排同步。最终复验明确指定 `ue.Play3`，问题点的 `case` 同为 Play3。首版 Play 有黑边和出画问题，Play2 重复放回时有落点累积偏差，两版原件保留。只识别上述三个固定目录名，不搜索目录、不混用帧或附件、不在缺件时回退旧版。命令文件不作为媒体开放。只从原交付目录本机运行 `Play.cmd` 或 `Replay.cmd`。前者用 E 拿放、V 切换视角、1 或 2 换尺寸、T 换位置、空格暂停、R 重来，后者按原时钟回放。

### 启用顺序

1. 四档实机齐备后，在工作台外完成视频解码、帧序、输入来源、回读和复核。核对每个文件的 SHA-256，按键填写清单。摘要只表示与复核时的文件一致，不能代替人工裁定。
2. 在独立测试目录使用状态副本验证目录发现和媒体接口。由指定负责人确认后，用原服务登记动作进度，原子放入正式清单。已加载旧 Catalog 的进程保持不动，下次正常退出并重新启动后，新进程会自动读取清单。无清单或 `enabled=false` 时旧目录保持原状。
3. 每次发现按白名单读取并重核摘要，核对 MP4 帧表、AHP1 帧数和 CSV 帧号。单份 MP4 最多 128 MiB，其余每份最多 8 MiB。必需文件缺失、已列出的文件签名不符或时钟异常时，整批隐藏。旧证据保持原顺序。新证据由现有后端触发依赖复验，验收仍需单独记录。

桌面按进程加载 Python 模块，页面刷新只重读资料。运行环境切换会停止后端，不能作为热加载方法。新旧后端不要共用正式状态目录。即便 GET 也可能因证据变化写入版本，互斥锁只串行处理请求。隔离复测应确认首次读入新增证据触发一次复验，随后相同状态再读时版本保持不变。

## 复测

在工程根目录运行 `FlowHMR/runtime/python.exe -B -X utf8 Project/Next/UI09/Code/test_catalog.py -v`。脚本在 `Results/UI09/Test` 下创建独立临时目录并设置 `FLOWLAB_WORKFLOW_DIR`。覆盖空目录、损坏清单、重复动作、时钟、任务状态与进度、参考隔离和路径安全。

S3 使用隔离样例核对整批显隐、摘要篡改、时钟错位、非白名单路径和交互独立时间轴。另用 CPU 编码的纯色短片测试媒体接口。上述测试只核目录与接口，未验收真实 S3 实机画面。

本机隔离接口另查了真实目录、作业绑定与解绑、证据 Range 请求、4 路 S1 骨骼摘要以及 15 份可对齐的 UE 全身回读表。CSV 摘要对应 `proof.json` 中的 raw 字段。复核未改原片或评分，未重新动捕、启动 UE 或逐帧验收成品。
