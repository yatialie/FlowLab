# FlowLab 开发交接

**每次进入本项目，第一份要读的文件是根目录 [《FlowLab 项目开发总计划书》](项目开发总计划书.md)。** 先读第 1 节的决策和最近一轮工作，核对第 4 节版本依赖、第 6 节验收口径和末尾变更记录。收到新的用户指令时，以当次指令为准。

工作根目录是 `C:\FlowLab`。随后查看 [README](README.md) 和 [版本索引](Project/Cases.md)。本机同时保留全身动捕、第一人称手部动捕和单机位视野实验，几个目录中的同名 NightShift 工程对应不同阶段。

## 新会话从这里接手

- 先运行 `git status --short --branch`，确认当前分支和并发改动。私有仓库 [yatialie/FlowLab](https://github.com/yatialie/FlowLab) 只管理筛选过的源码、文档和测试摘要，参见 [版本管理与恢复](Project/VersionControl.md)。新文件可能默认被忽略，显式核对将要提交的路径。不要提交权重、个人录像、任务输出、含令牌的配置或日志。
- 研发结束更新编号记录和总计划书的状态、证据、失败项与下一步。并行研发仅改本线记录和独立代码，集成时一并更新总计划书。没有新结果时不修改已验收数字。按本次任务授权决定是否推送，不自动上传本地数据。
- 项目已经创建。看完 README 和案例索引后先读 [阶段总结](Project/Summary.md) 与 [下一阶段分工](Project/Next.md)，再根据用户当前任务选择相应的工作记录。新请求优先于历史建议。
- 本机多个 Codex 会话会共享同一目录。以 8.2 近景版和 LensLab 当前结果作可复核基准。用 [基准核验脚本](Project/Tools/baseline.py) 检查源码、依赖与交付签名。该脚本不带参数时只读。
- 未指定专项而要求继续研发时，先看 [UI07 指尖校正](Project/Next/UI07/README.md) 与 [UI06 双机](Project/Next/UI06/README.md)，优先处理试拍和软件反馈，保留单机入口。原 8.2、Dual01 和 Game01 R01 只读保留。已有 [A01 副本](Hands/Dev_A01/) 仅供单机兼容排错。[工作区准备工具](Project/Tools/prepare_session.py) 只复制 8.2，不会建立双机实验环境。
- 开发副本用自己的 RunNear.cmd。根目录 07 仍调用封存的 AutoHands8。每个会话把新输出、中间文件和最新结论记入各自的编号目录。共享脚本、正式报告、UE 原工程和汇总文档交由单独的集成会话统一更新，或遵循用户指定的协作方式。
- 已清除旧编译缓存、暂停残片与重复工作视频。保留的旧交付能直接审片。若要重新打包旧版，先看 [清理范围及恢复入口](Project/Cleanup.md)。

## 用户已明确的方向

- 聚焦普通第一人称游戏与真人实录。新样本不用 VR 游戏。现有 VR 视频只保留作历史回归。当前用手机 LiDAR 配普通副机复核手型、接触和松开。只有单路原片时保留现有单机功能，不把长时遮挡姿势预测列为重点。[Dual01](Project/Next/D-Evaluation/Dual01/README.md) 已完成两条 UE 合成换弹实验，该实验单独保留。UI06、UI07 已有同一组真人双机样本，尚待独立复验。
- 优先验证掌部深度、位姿、时间轴、手侧、失效回退和导出。普通 RGB 流程不依赖传感器。复杂智能判断、动作意图推断和自动精修后置。保留现有基础约束、防滑、异常提示和可编辑导出。全身路线与高速动作独立推进。评估时不手工补动作，不把特定视频的时间点、手势或标签写入推理。
- 使用独立 UE 场景，暂不接入其他游戏项目。给用户看原片与 UE 实际运行视口的高清同步对比，保留没跟上的时段。区分单帧检出、跨帧推算和没有输出。
- 中文交流，先给结论、视频和限制。用户说只探讨、暂停时按当次指令执行。

## 当前入口

| 工作 | 首先查看 |
|---|---|
| 统一桌面 | [01 启动](01_FlowHMR.cmd) → [UI01 工作台](Project/Next/UI01/README.md) → [UI02 生成 UE](Project/Next/UI02/README.md) → [UI03 全身防滑](Project/Next/UI03/README.md) → [UI04 单机 LiDAR](Project/Next/UI04/README.md) → [UI05 角色](Project/Next/UI05/README.md) → [UI06 双机](Project/Next/UI06/README.md) → [UI07 指尖](Project/Next/UI07/README.md) |
| 一键动画与评测 | [独立 FlowBridge](UE_UI02/FlowBridge.uproject) · [Game01 20 条基准](Project/Next/D-Evaluation/Game01/README.md) · [双机实验](Project/Next/D-Evaluation/Dual01/README.md) |
| 8.2 近景版 | [入口](Hands/AutoHands8/Tools/near_game82.py) → [近景过滤与恢复](Hands/AutoHands8/Tools/egofield82.py) → [骨架求解](Hands/AutoHands8/Tools/solve82.py) |
| 8.1 桌面版 | [studio.py](Hands/AutoHands8/Tools/studio.py) → [pipeline.py](Hands/AutoHands8/Tools/pipeline.py) → [final8.py](Hands/AutoHands8/Tools/final8.py) |
| 共用程序 | [输入测量](Hands/AutoHands8/Tools/measurement8.py)、[校准](Hands/AutoHands8/Tools/engine8.py)、[UE 采集与回读](Hands/AutoHands8/Tools/live8.py) |
| 单机位基准 | [录制方案](Hands/LensLab/Scripts/take.py)、[推理](Hands/LensLab/Scripts/process_clip.py)、[同骨架回放](Hands/LensLab/Scripts/rebind.py)、[同骨架评分](Hands/LensLab/Scripts/same.py)、[统一验收](Hands/LensLab/Scripts/verify.py) |
| UE 5.9 | [手部播放器](Hands/AutoHands8/NightShift/NightShift.uproject)、[视野测试场景](Hands/LensLab/Stage/NightShift.uproject)、[全身场景](UE/FlowStage.uproject) |

`Hands\AutoHandsNext` 是历史版 7，`Hands\AutoHands` 是历史版 6。根目录 05 是保留的旧入口。当前近景版入口为 07。统一工作台 01 可在手部模式选择 8.2 近景或 8.1 其他模式。独立入口 06 仍为 8.1。

## 复测时注意

1. 在 PowerShell 使用项目自带的 `FlowHMR\runtime\python.exe`。现有模型、FAH、MANO、CUDA 依赖、Blender 与 UE 的位置见 [目录说明](Project/Map.md)。
2. [换弹报告](Deliveries/NightShift-FOV/Report.md) 的主表使用同一 UE 手模。每档 252 帧，2,520 个指尖样本。指尖按同帧同侧相对手腕误差小于 20 mm 判定，缺失计未达标。手枪和步枪的结果不同。原始模板没有独立指尖骨，指尖按末节长度估算。比较时保持口径一致。
3. 普通单机输入为本段 RGB 和本机位视野。单机 LiDAR 还读同次录制的镜头内参、位姿、深度与置信图，分开报告采集帧和播放帧。双机增加同一次表演的独立副机 RGB、时间映射与相机标定，分别报告 A、B、A+B。不得把有手候选等同于所有指尖可见。原骨骼、道具运动和人工标记用于制作参考或评分。现有 LensLab 按锁定的算法摘要和输入做校验，脚本可能复用旧结果。评估新算法时为新版本独立保存任务、录制与验收记录，避免把旧缓存误当成新结果。
4. [《逃生》报告](Deliveries/NightShift-Outlast/实测说明.md) 的手数匹配与换弹指尖精度是不同指标。近景版用过本片反馈，属于回归复测。战地 1 的完整录像上次主动暂停，只有 160 秒同步预览可作为已核实视频。
5. 交接时没有待接管的后台测试或定时任务。多会话开发期间先确认其他会话是否正在占用显卡、运行测试或使用目标编号。

## 目录维护

当前使用 [Deliveries](Deliveries/) 下的实体文件，旧会话中的 outputs、work、tmp 通过 Windows 目录联接指向这里的对应目录。它们与新目录共用文件。移动前的路径配置副本在 [Project/History](Project/History/)，迁移清单在 [Project/Inventory](Project/Inventory/)。索引可重新生成，历史校验值只对应迁移时状态。

`.ignore` 让日常搜索聚焦于代码。查实验数据和归档时可以直接指定文件路径。不把含本机令牌的日志、下载头、第三方权重或用户素材当作代码发布。
