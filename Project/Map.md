# FlowLab 目录和本机依赖

[项目说明](../README.md)　·　[案例与版本](Cases.md)　·　[文件总表](Inventory/files.csv)　·　[分组统计](Inventory/groups.csv)　·　[目录占用](Inventory/folders.csv)

## 桌面和研究目录

[01](../01_FlowHMR.cmd) 经 [启动器](../Tools/LaunchFlowLab.py) 加载 `Tools/Desktop/UI01–07`。UI04 处理手机数据，配对时调用 UI06 和 UI07。全身角色导入在 UI05。一键动画使用 [FlowBridge](../UE_UI02/FlowBridge.uproject)。任务保存在 `Results/UI01–03`。

[模块与测试](Next.md) · [版本管理与恢复](VersionControl.md) · [历史基准](Summary.md) · [清理说明](Cleanup.md)

[个人手模](Next/C-Fingers/C01/R01/README.md)、[Game01](Next/D-Evaluation/Game01/README.md) 和 [双机选位](Next/D-Evaluation/Dual02/R01.md) 为独立研究。[Dev_A01](../Hands/Dev_A01/) 是 8.2 单机维护副本，快照见 [Baseline](Baseline/)。

## 研发与复测

| 用途 | 路径 | 说明 |
|---|---|---|
| 单机手部 | [Hands/AutoHands8/Tools](../Hands/AutoHands8/Tools/) | 8.2 的入口 near_game82.py。桌面程序 studio.py 使用 8.1 |
| 手模与参数 | [Assets](../Hands/AutoHands8/Assets/) · [Models](../Hands/AutoHands8/Models/) · [Build](../Hands/AutoHands8/Build/) | 模板、校准权重、编译脚本和几何检测库 |
| 普通游戏输入 | [Data](../Hands/AutoHands8/Data/) · [Sources](../Hands/AutoHands8/Sources/) | Courtyard.mp4 为逃生测试，Campaign.mp4 为战地测试 |
| 自动处理 | [Full](../Hands/AutoHands8/Full/) · [UserRuns](../Hands/AutoHands8/UserRuns/) | 历史批次与用户运行结果。输入录像、识别过程、终版导出分开保留 |
| 评测辅助 | [Bench](../Hands/AutoHands8/Bench/) · [Check](../Hands/AutoHands8/Check/) · [Trials](../Hands/AutoHands8/Trials/) | 标记、核验和实验版本 |
| 手部实机 | [开发工程](../Hands/AutoHands8/NightShift/) · [打包版](../Hands/AutoHands8/Player/Windows/) | 地图 /Game/Watch/L_Ego |
| 视野实验 | [Scripts](../Hands/LensLab/Scripts/) · [Stage](../Hands/LensLab/Stage/) · [Reference](../Hands/LensLab/Reference/) | 驱动脚本、独立 UE 5.9 工程、原动作 |
| 视野实验数据 | [Jobs](../Hands/LensLab/Jobs/) · [QA](../Hands/LensLab/QA/) · [Render](../Hands/LensLab/Render/) | 每档任务、关节参考、读回与捕获。Aligned 为最终同骨架回放，Pilot 和早期 SameRifle90 试录已清理 |
| 历史版本 | [6](../Hands/AutoHands/) · [7](../Hands/AutoHandsNext/) · [手部早期工程](../Hands/) | Hands/Take02 至 Take05 保留当时的工程和源素材 |
| 全身动捕 | [流程](../FlowHMR/) · [后处理](../Official/Tools/) · [UE](../UE/) · [舞蹈](../Dance/) | 早期独立工程。模型与运行环境也被手部流程引用 |
| 原始工作区 | [部署和研究文件](../Archive/work/) · [临时文件](../Archive/tmp/) | 保留早期部署与研究资料，已清理部分下载残片 |
| 最终交付 | [Deliveries](../Deliveries/) | 现有各期文件和报告原名保留。详细情况见[案例索引](Cases.md) |

## 本机已有入口

在根目录使用 PowerShell。双击 07_AutoHands82.cmd 可直接选片。带参数时用以下命令查询选项或测试入口。

```powershell
Set-Location -LiteralPath 'C:\FlowLab'
.\07_AutoHands82.cmd --help
.\FlowHMR\runtime\python.exe -B .\Project\Tools\check_files.py
```

如需用新素材运行，可把文件拖到 07_AutoHands82.cmd。新输出会另建目录。8.2 面向普通游戏，8.1 桌面版还提供真人实录模式。统一入口 01 支持全身、普通手部、单机 LiDAR 和双机。02 至 04 号入口也保留早期全身流程。

| 依赖 | 位置 |
|---|---|
| Python 与 CUDA 环境 | `FlowHMR\runtime\python.exe` 和 `FlowHMR\runtime\environments\cu121` |
| FAH 与手部模型 | `Hands\FAH-main`、`Hands\deps`、`Hands\mano`、`Hands\weights` |
| 共享权重 | `FlowHMR\models` |
| Blender | `%LOCALAPPDATA%\BlenderPortable\blender-4.5.17-windows-x64\blender.exe` |
| UE 5.9 | `C:\Program Files\Epic Games\UE_5.9`。LensLab 用编辑器的 -game 模式。逃生打包版自带 Windows 目录 |
| 工程重编译 | LensLab 的 editor.ps1 使用本机已有的 `%LOCALAPPDATA%\YMHS-EngineWorkspace\.tools59` 工具链。日常审片无须重编译 |
| 视频工具 | 环境变量 PATH 中的 ffmpeg、ffprobe |

## 这次整理

原会话目录记录在 [OriginalWorkspace.txt](History/OriginalWorkspace.txt)。将同盘的三个目录移到根目录后，在原处创建 Windows 目录联接，继续支持旧消息里的绝对链接。联接不是备份，两处操作作用于同一批文件。只把 Codex 项目指向 `C:\FlowLab` 即可。

| 旧会话相对路径 | 实体位置 |
|---|---|
| outputs | C:\FlowLab\Deliveries |
| work | C:\FlowLab\Archive\work |
| tmp | C:\FlowLab\Archive\tmp |

八个程序路径指针已改为实体路径，原值和改动表在 [History](History/)。当前开发文件、原有启动脚本、运行库、权重和测试结论原样保留。旧记录和原始交付中可见以前的绝对路径，兼容联接仍然有效。部分源码快照与软件早期说明代表当时的状态。

- [迁移记录](Inventory/migration.json) 对比目录迁移前后 3,801 个文件的编号、大小与内容摘要。
- [交付校验](Inventory/checksums.json) 比对第 6、7 版、逃生与视野测试自带的 SHA256SUMS.txt。
- [路径核验](Inventory/paths.json) 记录入口、依赖和导航目标。运行 `check_files.py` 会刷新该记录。日常只查文档可用 `check_repo.py --docs`，不写文件。
- 旧库的 `Project/Next/D-Evaluation/MotionFidelity01/Reference/History` 保留原项目相对路径，仅供追溯。默认搜索和链接核验跳过这些归档页。[旧库对照入口](Next/D-Evaluation/MotionFidelity01/README.md) 仍参与核验。
- [刷新清单](RefreshInventory.cmd) 只重建现有物理文件索引与统计。清单不递归目录联接，不含自身、Git 内部数据与索引运行日志。GiB 采用逻辑大小，可能与磁盘上的实际占用不同。

公开仓库只分发筛选过的源码、文档与评测摘要。`.gitignore` 限制提交范围，`.ignore` 用于本机搜索。授权模型、用户数据和运行库留在本机。
