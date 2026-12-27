# FlowLab 模块与测试

从问题所在的一行进入。UI 编号表示功能模块，研究编号表示实验，两者都不规定开发顺序。

| 目标 | 入口 | 适合的检查 |
|---|---|---|
| 通用交互动画 · 未发布交接 | [Interaction01](Next/Interaction01/README.md) · [交接边界](Next/Interaction01/CHECKPOINT.md) · [任务契约](Next/Interaction01/Pipeline/Contract.md) | 新题仍未通过；以遮挡恢复、稳定接管为独立复测重点 |
| Windows 安装版 | [安装器](../Tools/Package/README.md) · [UI08 快速动捕](Next/UI08/README.md) | 新目录验证联网与缓存安装、CPU 识别、回放与三类导出 |
| 动画工作台 · 完整开发版 | [UI09 使用说明](Next/UI09/README.md) · [本机接口](Next/UI09/API.md) · [桌面入口](../Tools/Desktop/UI09/host.js) | 从 [01](../01_FlowHMR.cmd) 顶部进入。核对需求、动作、任务关联、同步审片、版本与验收。用[宿主检查](Next/UI09/Code/host.cjs)在独立目录验证三种动捕模式往返。 |
| 桌面启动、历史与导出 | [启动器](../Tools/LaunchFlowLab.py) · [桌面扩展](../Tools/Desktop/sitecustomize.py) · [UI01](Next/UI01/README.md) | [后端检查](../Tools/Desktop/UI01/check_backend.py) 检查任务隔离、时间轴、骨架和已完成的导出 |
| 全身、Blender 防滑、UE | [UI02 转换](Next/UI02/README.md) · [UI03 防滑](Next/UI03/README.md) · [FlowBridge](../UE_UI02/FlowBridge.uproject) | 短片验证受影响的导入、支撑或导出。Body01 冲刺开头及移动路线参考 [Game01 的 B07、B03、B06](Next/D-Evaluation/Game01/Report/Report.md) |
| 自定义角色 | [UI05 角色库与绑定](Next/UI05/README.md) | [隔离导入检查](Next/UI05/Code/check.py)。检查原件、骨架和重载。顶部一键 UE 仍用 Manny |
| 普通手部视频 | [UI01 任务](../Tools/Desktop/UI01/jobs.py) · [8.2 近景](../Hands/AutoHands8/Tools/near_game82.py) · [8.1 标准与真人](../Hands/AutoHands8/Tools/studio.py) | [A01 出画与回退](Next/A-Occlusion/README.md) · [B01 腕部深度](Next/B-Depth/README.md)。修改共用层时覆盖相关输入模式 |
| 单机 LiDAR | [UI04 识别与导出](../Tools/Desktop/UI04/worker.py) · [实测](Next/UI04/README.md) | [传感器检查](Next/UI04/Code/check_sensor.py) 验证录制包、时间轴、深度与主体选择 |
| 手机加普通副机 | [UI06 配对与融合](Next/UI06/README.md) · [UI07 指尖与接触](Next/UI07/README.md) | [配对与回退](Next/UI06/Code/guards.py) · [指尖约束](Next/UI07/Code/check.py)。用同次表演复核同步、贴合、松开和坏副机回退 |
| 个人手模 | [C01 问题](Next/C-Fingers/C01.md) · [R01 档案与复测](Next/C-Fingers/C01/R01/README.md) | R01 已单独做过 UE 回放，未并入桌面。用尺标和独立动作复核右手比例、食指跳变与握拳穿插 |
| 道具交互动画 | [Object01 拿放与历史试验](Next/Object01/README.md) · [双机识别](Next/Object01/Capture/S3.md) · [接管边界](Next/Object01/Capture/Boundary.md) · [S4 握姿与导出](Next/Object01/Grip/S4.md) · [UE 交互验证](Next/Object01/UE/S4/README.md) | 在完整开发机用 [Play.cmd](../Project/Next/Object01/UE/S4/Play.cmd) 按 E 拿放，用 [Replay.cmd](../Project/Next/Object01/UE/S4/Replay.cmd) 逐帧比较杯径和摆位。复查 F152–153 撤手加速。保留 [S3 对照](Next/Object01/Grip/S3.md)。 |
| 全身回归 | [Motion Fidelity 迁移与对照](Next/D-Evaluation/MotionFidelity01/README.md) | 核对输入、角色重定向和同片评分。历史原片、工程和审片包需另备。 |
| 机位和评测 | [D01 对照](Next/D-Evaluation/README.md) · [Dual02 选位结果](Next/D-Evaluation/Dual02/R01.md) · [Dual03 标定](Next/D-Evaluation/Dual03/README.md) | 分开报告 A、B、A+B。Dual04 的独立动作复验和桌面已有的一组实拍分开判断 |

## 运行检查

本机在 `C:\FlowLab` 用 `.\FlowHMR\runtime\python.exe -B` 加相应脚本路径。按改动选择即可。例子是双机配对检查，无需启动 UE。

```powershell
.\FlowHMR\runtime\python.exe -B .\Project\Next\UI06\Code\guards.py
```

- 只改导航或文档，可用 `.\FlowHMR\runtime\python.exe -B .\Project\Tools\check_repo.py --docs` 检查当前工作区的入口链接。默认无参数检查 Git 暂存区，见 [版本管理](VersionControl.md)。
- 界面复测使用本机 Chrome 和 Playwright。UI01–04、UI06–07 连接 01 启动的工作台，UI05 使用独立临时角色库。可将环境变量 `FLOWLAB_CHECK_DIR` 指向新的空目录，分模块保存验证输出，避免覆盖旧截图。仅复查历史结果时不加 `--submit`、`--ue` 或 `--bake`。
- 复核 8.2 和 LensLab 封存内容时运行 [baseline.py](Tools/baseline.py)，不加参数。核验 Game01 时运行 [tool.py](Next/D-Evaluation/Game01/Code/tool.py) 加 `check`。两者均不重新识别视频。
- 改识别或导出时用能触发问题的样片和正常对照。比较算法、正式交付和跨模式回归参见 [验收方法](../项目开发总计划书.md#tests)。[实验记录模板](Next/Template.md) 可按需取用。

## 旧版兼容

单机 A01（本机 `Hands/Dev_A01/RunNear.cmd`） 已有独立副本。只有需要另建 8.2 副本时才用 [prepare_session.py](Tools/prepare_session.py)。传空闲编号先预览，`--create` 创建副本，`--no-player` 可省略播放器。它不建立双机或桌面环境。根目录 07 仍指向封存的 8.2。

LensLab 原脚本可能写入旧交付或复用缓存。新测使用独立任务与输出，保留原始签名。评分输入与识别输入分开。历史数据见 [8.2 与 LensLab](Summary.md)，其他案例见 [案例索引](Cases.md)。
