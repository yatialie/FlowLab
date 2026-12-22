# Dual02 / Dual03 R01 复测与隔离

2026-12-21，main 起点 52640ea。研究代码在 [Code](Code/)，[本机 UE 工程](../../../../Hands/LensLab_Dual02/Stage/NightShift.uproject) 在自己的 Stage 目录。报告和证据在 [NightShift-Dual02](../../../../Deliveries/NightShift-Dual02/Review.html)。未改 8.2、LensLab、Dual01、Game01 R01、桌面或默认启动方式。没有后台常驻任务。

## 只读复查

从完整本机 C:\FlowLab 工作区运行。只有源码的克隆缺少本机素材、模型、引擎和录制缓存。

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$code = '.\Project\Next\D-Evaluation\Dual02\Code'
& $py -B .\Project\Tools\baseline.py
& $py -B .\Project\Next\D-Evaluation\Game01\Code\tool.py check
& $py -B "$code\verify.py"
```

## 实际处理顺序

以下为重建记录。新实验另开工作区与输出，保留本机 R01。原始动作和 A 检测必须仍匹配旧摘要。使用项目 Python，参数均相对根目录。先独立复制 Dual01 Stage 的 Source、Config、Content、uproject 和 Scripts/editor.ps1、QA/neutral.json、QA/lengths.json，去掉本机配置的凭据。创建本实验 Logs、Scripts、QA、Render、Inputs、Tracks、Jobs 与交付 Checks。工程版本为 UE 5.9，显卡为本机 RTX 4070 系列 8 GiB。

1. `Code/variants.py` 调用 `setup.py`，从 Dual01 源码派生独立模块、实体码板和输入路径。在独立工程用 `Scripts/editor.ps1` 编译。首轮板挂在隐藏的 GameMode 上，没有可用图，Board0/Board4 作废。改挂场景演员后重编，实际锁定为 Plate0–7。标定板测试不用旧的 Board 帧。
2. `Code/geometry.py` 仅供评分。用 `Code/survey.py 0 4` 试拍，再用 `Code/run.ps1 -Calibrate` 顺序采集其余主组板图和三套布局。B0 用 `reference.py` 校验原片与原始检测，B1、B2 用独立 dual.py 新录、检测、抽取观测、求解和映射。前两套在锁定回放前纠正单 B 显示前臂分支并重做映射，旧草稿未评分。A 与 B0 双机最终骨骼流与 Dual01 同名版本一致。
3. `Code/calibrate.py` 对主组估计标定并保存结果。将环境变量 VIEW 分别设为 0、1、2 各执行一次 `Code/stress.py`，单线程 CPU 从独立两路观测做受控扰动，再执行 `Code/stress_score.py` 和 `Code/blind.py`。固定主机画幅和检测，标定对照先将保存的视线与观测逆变换回镜头局部，再用候选外参表达。估计焦距的对照只替换所得外参，手部前端仍使用原内参。时间漂移仅模拟帧映射。原始结果带输入、参数与代码摘要。
4. `Code/batch.py` 按各布局 lock.json 合成一条回放流并使用真实 -game 视口，分段核验骨骼与帧号，逐套执行 score.py。未用单独播放的 -Replay 备选路径。随后 `Code/compare.py` 生成组间结果，再用 `Code/survey.py 1 2 3` 与 `Code/angles.py` 补测三种原场景角度。三套检测与求解约 8 分 21 秒，批量回放及评分约 99 秒，故障测试 CPU 在空余时段并行。真人布置、重拍和修整成本未测。
5. 对 VIEW 为 1、0、2 分别执行 `Code/movie.py`。单片 21 秒，编码和逐帧复核约 83 秒。四格片逐帧核对解码缩图与时序，另存片内帧到原帧的映射。用 `Code/publish.py`、`Code/record.py` 从检查表生成审片页、技术报告与 R01.md。用 Node 执行 `Code/check.cjs`，首个参数为本机 playwright-core 包路径，Chrome 无头测试开片、机位切换、失败帧和窄屏布局。

本轮仅建议研究复验。替换入口前需完成 [Dual03](../Dual03/README.md) 独立验收。基准与旧交付仍可直接使用。
