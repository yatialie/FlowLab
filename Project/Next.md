# 下一阶段 · 多会话开发

[先读项目开发总计划书](../项目开发总计划书.md)　·　[阶段总结](Summary.md)　·　[项目说明](../README.md)　·　[封存清单](Baseline/v82.json)　·　[清理记录](Cleanup.md)

不同会话打开的都是本机 `C:\FlowLab`，同名文件会互相影响。先按总计划书第 1 节核对当前任务。已有 [UI01](Next/UI01/README.md)、[UI02](Next/UI02/README.md)、[UI03](Next/UI03/README.md)、[Game01](Next/D-Evaluation/Game01/README.md) 与 [Dual01](Next/D-Evaluation/Dual01/README.md) 的实测记录。表内是下一轮分工，可以只开其中一条线。点击对应链接，第一段引用文字就能用作该会话的开场任务。

| 会话 | 目标 | 首先看什么 | 工作记录示例 |
|---|---|---|---|
| [A · 遮挡与漏检](Next/A-Occlusion/README.md) | 在不增加背景误报的前提下找回被挡住的手 | 110° 道具遮挡 134/930、逃生误报 1/135 | Next/A-Occlusion/A01.md |
| [B · 手腕深度](Next/B-Depth/README.md) | 减少单目深度和手腕位置偏差 | 腕位置中位误差 75.1–80.7 mm | Next/B-Depth/B01.md |
| [C · 手指与接触](Next/C-Fingers/README.md) | 改进屈伸、手型稳定与相互穿插 | 屈伸误差约 14°、手枪交叠帧 | Next/C-Fingers/C01.md |
| [D · 评测与验收](Next/D-Evaluation/README.md) | 统一复测工具、样本和结果对照 | 三档主实验及两组对照，共 1,008 帧 | Next/D-Evaluation/D01/README.md |
| Body01 · 全身 | 排查冲刺开头丢帧与根骨路线 | [Game01 的 B07、B03、B06](Next/D-Evaluation/Game01/Report/Report.md) | Next/Body01/README.md |
| UI04 · 审片与修正 | 保留原始结果和可撤销修改 | [UI03](Next/UI03/README.md) | Next/UI04/README.md |
| Object01、Dual02 | 分别测试真实接触、真人双机 | [总计划书第 5 节](../项目开发总计划书.md#work) | Next/Object01 或 Next/D-Evaluation/Dual02 |

## 先读再改

1. 先读 [总计划书](../项目开发总计划书.md)，确认用户给当前会话的任务。看 [开发交接](../AGENTS.md) 和 [本次总结](Summary.md)，再读对应方向的说明与最新记录。
2. 给实验选一个独立编号。不同会话不要同时写同一份代码、输出、UE 工程或工作记录。默认保留 8.2 原始基准，用户明确要求合并或调整时按用户指令执行。
3. A、B、C 可同时做代码和离线分析。需要长时间占用同一张显卡的动捕推理与 UE 录制尽量错开。D 负责可重复的比较，模型输入只包含本段视频与本机位视野。
4. 每个会话把结果写到自己的实验记录，留下命令、输入、分母和失败片段。只有明确进入合并阶段，才统一改主程序和公共总结。

## 给开发会话的本机准备命令

A 线已有独立副本，直接进入 Hands/Dev_A01。下方示例是给新编号准备工作区。

先在根目录核验基准。以下两行只读取本地文件，不开启动捕。

```powershell
.\FlowHMR\runtime\python.exe -B .\Project\Tools\baseline.py
.\FlowHMR\runtime\python.exe -B .\Project\Tools\prepare_session.py B01
```

A、B、C 可使用 [工作副本工具](Tools/prepare_session.py)。B01 是示例。将 B01 换成本次编号，加 `--create` 才会创建对应独立目录。已存在的编号会被拒绝，继续原任务时使用已有目录即可。

```powershell
.\FlowHMR\runtime\python.exe -B .\Project\Tools\prepare_session.py B01 --create
.\Hands\Dev_B01\RunNear.cmd --help
```

- 新副本包含 8.2 近景推理代码、局部校准资源、几何检测库和独立回放所需文件，约 639 MiB。共用已安装的 Python、FAH、MANO、主权重和外部工具。没有复制基准录像、Jobs 或历史输出。
- 创建时加 `--no-player` 可以只准备约 56 MiB 的识别与导出副本。该方式运行时用 `RunNear.cmd 视频路径 --no-video`。副本针对 8.2 游戏流程，没有复制桌面版、旧录像、LensLab 或 UE 源工程。
- 例如 B01 的改动记在 `Hands\Dev_B01\Tools`，产物存入该副本的 `UserRuns`。主程序根目录的 07 入口仍指向原 8.2。每份副本有自身的 BASELINE.json。试验完成时把有效改动保存为单独的源码或补丁并注明基准摘要。
- D 可在 [D-Evaluation](Next/D-Evaluation/) 的编号子目录编写和验证独立评分脚本。评分新版本时显式传入候选结果目录和独立验收目录。原 [process_clip.py](../Hands/LensLab/Scripts/process_clip.py) 直接定位 AutoHands8，[lab.py](../Hands/LensLab/Scripts/lab.py) 读取正式路径。标准 LensLab 脚本可能覆盖已交付文件或复用原缓存。评测候选时先检查输入来源与写入路径。
- 工作副本 `Hands/Dev_*` 不直接提交到 Git。把已验证的源码差异保存在对应编号的 `Code/` 下或合入独立开发分支，再按 [Git 交接说明](VersionControl.md) 核对。新增文件需要检查是否被忽略。
- 快照工具只负责准备开发副本。不会自动训练、启动其他会话、运行多机位或合并代码。已实际创建并验证 [A01 副本](../Hands/Dev_A01/)，A 线直接运行 [A01 入口](../Hands/Dev_A01/RunNear.cmd)，不要重复创建 A01。其他编号按需创建。

## 建议的验收顺序

先做一个短片的可运行性检查，再按六组原实验和两组遮挡对照跑同口径评分。对比 90°、110°、130° 与隐藏道具组，报告共有手帧、全片、两种动作、直接检出、推算和缺失。使用《逃生》检查普通游戏误报和夜视场景，另留未参与开发的普通第一人称录像做独立验证。优先提供实际 UE 回放与原片的同步对照，不能用手工修过的片段代替自动结果。

[单次实验记录模板](Next/Template.md)　·　[同骨架基准](../Deliveries/NightShift-FOV/Report.md)　·　[普通游戏基准](../Deliveries/NightShift-Outlast/实测说明.md)
