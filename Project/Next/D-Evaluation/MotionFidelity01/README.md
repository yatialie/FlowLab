# Motion Fidelity 01 · FlowLab 全身回归测试

此处公开[批测、重定向和评分代码](Code/)。审片包、原始案例、旧工程与下文的本机产物不随源码分发。

**建议采用 FlowLab 作为全身动捕主流程，保留 Motion Fidelity 的审片资料和失败样本。** 旧工程的去留由用户在看过实测和归档情况后决定。

打开合并测试库（本机 `Project/Next/D-Evaluation/MotionFidelity01/Report/Review.html`）　·　看 16 段 UE 同片实测（本机 `Project/Next/D-Evaluation/MotionFidelity01/Report/Game01-compare.mp4`）　·　阅读对比与迁移报告（本机 `Project/Next/D-Evaluation/MotionFidelity01/Report/Report.md`）　·　查找全部条目（本机 `Project/Next/D-Evaluation/MotionFidelity01/Report/catalog.csv`）

在本目录双击「打开合并测试库.cmd」或直接用 Chrome / Edge 打开 Report/Review.html。可搜索中文名、旧代号或 M 编号。点“观察帧”定位问题，空格播放，左右方向键逐帧。6 条握持案例支持切换两个旧版分支。新旧系统分开显示状态。带“已迁入”标记的条目仍可查看旧版结果。

## 如何读这套库

- **Game01** 沿用同级 Game01 目录里的 16 条全身和 4 条第一人称基准。16 条新增旧版实跑与三画面对照。4 条第一人称沿用已封存骨骼复算。没有把手部结果合并到全身得分。
- **Motion Fidelity** 保留 59 张旧案例卡和 2 个旧版拦截请求，6 个额外握持分支在卡内。55 份不同输入按原始 SHA-256 去重。M003 背杠深蹲与 M054 经典负重深蹲原先都叫 squat，使用不同编号。M040 负例与普通案例共享下肢录像。编号只标识输入，key 单独标识测试请求。
- 联合索引（本机 `Project/Next/D-Evaluation/MotionFidelity01/Library/merged.json`） 汇总 81 个条目和 75 份不同输入。文件链接以本目录的 Report 为基准。导入清单（本机 `Project/Next/D-Evaluation/MotionFidelity01/Library/library.json`） 用于 FlowLab 原批测脚本。请求与分支（本机 `Project/Next/D-Evaluation/MotionFidelity01/Library/variants.json`） · 65 份旧回放及出处（本机 `Project/Next/D-Evaluation/MotionFidelity01/Audit/Intake3/branches.csv`） · 原片时间戳（本机 `Project/Next/D-Evaluation/MotionFidelity01/Audit/Intake3/pts.json`） · 原片与工作帧（本机 `Project/Next/D-Evaluation/MotionFidelity01/Audit/Convert01/source-time.csv`）。
- Library/Mxxx 下面的 rgb.mp4 是给全身工作流的输入。原件为 WebM 或 Ogg 时，同目录另存 original 文件，MP4 使用历史逐帧核对过的兼容副本。Reference/P9 有 65 份原版动作数据库、FBX、回放和审片记录。Reference/History 另存外测素材、原始出处、盲测与留出数据、回归脚本及可恢复的旧报告。历史文件仅作证据，里面的绝对路径和跨目录链接可能已失效。
- 当前为本机测试资料。不要把整套原片、角色、UE 工程、日志、模型或用户素材随源码发布。独立审片包只需解压后点 Open.cmd。要再次推理、导入、评分，使用本机完整 FlowLab 环境。离线审片包不含模型运行环境和 Stage 工程。

## 小批复测

在本目录打开 PowerShell。以下命令使用已安装模型和当前工作区，选用尚未写过的批次编号。示例仅运行两条已知样本，耗时取决于 GPU。不要用新的空白片作为正例。

```powershell
$python = 'C:\FlowLab\FlowHMR\runtime\python.exe'
& $python -B Code/verify_inputs.py Check02
& $python -B Code/recognize.py R02 body M007 M034
& $python -B Code/retarget.py R02 prepare M007 M034
& $python -B Code/retarget.py R02 import M007 M034
& $python -B Code/retarget.py R02 Play M007 M034
```

每一步检查退出码和各条 recognition.json。推理器会把单条失败写在 error 字段，进程退出码不能替代阅读记录。本次 R01 的 UE 实测分 Play 和 PlayExtra 两批。库内 Code/library.py、recognize.py、retarget.py、ue_many.py 是 Game01 相同脚本的隔离副本。Stage 是本目录独立的 UE 工程副本。没有往原 Stage、UE_UI02、主程序或 01 桌面增加菜单和动作。运行时产生的资产写到本副本，测试进度与结果不和别的项目混用。

Code/compare_old.py 复现旧系统时才需要旧工程，可用 MF_PROJECT 指向恢复副本。该脚本及 gameold.py、score_pair.py、real_review.py、film_pair.py、index.py 用于本次 R01 的对照和出表，其中部分使用固定输出路径。另开实验先隔离输出，不要在 R01 上重复运行写入步骤。只读查看和上面的 FlowLab 小批复测无需 Motion Fidelity 工程。
