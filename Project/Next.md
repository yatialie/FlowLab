# 下一阶段 · 多会话开发

[先读项目开发总计划书](../项目开发总计划书.md)　·　[阶段总结](Summary.md)　·　[项目说明](../README.md)　·　[封存清单](Baseline/v82.json)　·　[清理记录](Cleanup.md)

不同会话共用 `C:\FlowLab`，以总计划书第 1 节为准。**新一轮先看 [UI07 逐指复查](Next/UI07/README.md) 与 [UI06 双机基础](Next/UI06/README.md)，保留 [UI04 单机](Next/UI04/README.md)。**已有 [UI01](Next/UI01/README.md)、[UI02](Next/UI02/README.md)、[UI03](Next/UI03/README.md)、[Game01](Next/D-Evaluation/Game01/README.md) 与 [Dual01](Next/D-Evaluation/Dual01/README.md) 记录。

| 优先级与任务 | 目标 | 首先看什么 | 记录位置 |
|---|---|---|---|
| 当前 · [UI07](Next/UI07/README.md) | 验证两路轮廓、指端贴合和及时松开，保留逐指误差 | [使用说明](../使用与验收.md) | Next/UI07/ |
| 双机 · [UI06](Next/UI06/README.md) | 新样本、指尖贴合、转手、误跟与坏副机回退 | [试用指南](../使用与验收.md) | Next/UI06/ |
| 单机 · [UI04](Next/UI04/README.md) | 单机 ZIP、逐帧复查、普通视频与一键生成回归 | [试用指南](../使用与验收.md) | Next/UI04/ |
| 全身 · [UI05](Next/UI05/README.md) | 角色导入、原件入库及独立适配骨架。已测一个 FBX | [桌面入口](../Tools/Desktop/UI05/) | Next/UI05/ |
| 已完成受控比较 · [Dual02](Next/D-Evaluation/Dual02/README.md) | 左前方待复验，右前方保留。步枪右食指仍差 | [研究记录](Next/D-Evaluation/Dual02/R01.md) | Next/D-Evaluation/Dual02/ |
| 配套 · [D01 评分](Next/D-Evaluation/README.md) | 分开对比 A、B、A+B，检查输入、缓存与旧基准 | [既有分组](../Deliveries/NightShift-Dual01/Checks/scores.json) | Next/D-Evaluation/D01/ |
| 暂缓 · [Dual03](Next/D-Evaluation/Dual03/README.md) | 独立动作复验、真实时间校准与自动失效回退 | [总计划第 5.7 节](../项目开发总计划书.md#work) | Next/D-Evaluation/Dual03/ |
| 复验 · Dual04 及双机界面 | 真人复验、双片导入、时间轴、机位来源与可编辑导出 | [UI02](Next/UI02/README.md) 和 [UI03](Next/UI03/README.md) | Next/D-Evaluation/Dual04/ |
| 独立 · Body01 | 排查冲刺开头丢帧与根骨路线 | [Game01 的 B07、B03、B06](Next/D-Evaluation/Game01/Report/Report.md) | Next/Body01/ |
| 按故障启动 · [A01](Next/A-Occlusion/README.md)、[B01](Next/B-Depth/README.md)、[C01](Next/C-Fingers/README.md) | 单片兼容、手腕深度、可见指节与转换错误 | 对应失败片段和两路证据 | 各自方向目录 |
| 暂缓 · Object01、复杂自动精修 | 先收集可重复的误修与人工耗时 | [总计划第 5.5–5.6 节](../项目开发总计划书.md#work) | 有证据后再立项 |

## 先读再改

1. 先读 [总计划书](../项目开发总计划书.md)，确认用户给当前会话的任务。看 [开发交接](../AGENTS.md) 和 [本次总结](Summary.md)，再读对应方向的说明与最新记录。
2. 给实验选一个独立编号。不同会话不要同时写同一份代码、输出、UE 工程或工作记录。默认保留 8.2 原始基准，用户明确要求合并或调整时按用户指令执行。
3. D01 与 Dual02 同步准备对照。长时间占用同一张显卡的推理和 UE 录制尽量错开。双机只增加同次表演的副机 RGB、相机标定和时间对应。参考骨骼仅供拍摄与评分。
4. 每个会话把结果写到自己的实验记录，留下命令、输入、分母和失败片段。只有明确进入合并阶段，才统一改主程序和公共总结。

## 给开发会话的本机准备命令

双机实验先按 [Dual02](Next/D-Evaluation/Dual02/README.md) 隔离代码、UE 工程、缓存和输出。不要直接运行写入旧 Dual01 的脚本。下面的副本工具只适用于单机 8.2 维护。A01 已有副本，无须重复创建。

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

本轮先看 LiDAR 的采集帧、深度来源、保留前帧和缺失，再看普通全身、手部的原片与导出。

恢复双机研究后，先按同一主机比较不同副机位置，明确原本受挡、原本清楚、出画和两路无证据四种情况，实测 A、B、A+B。验证同步、标定和回退后再做真人双机。用原片及 UE 实际视口提供四格对比，保留缺失和退步片段。

改动单机或共用模块时，使用三档视野和隐藏道具对照、Game01 手部与《逃生》复测。全身维护用 Game01 全身与真人对照。禁止手工修补自动结果。

[单次实验记录模板](Next/Template.md)　·　[同骨架基准](../Deliveries/NightShift-FOV/Report.md)　·　[普通游戏基准](../Deliveries/NightShift-Outlast/实测说明.md)
