# Interaction01 批处理与审片

输入一份 [v1 任务](Contract.md)，一次执行一个批次。换素材时换任务数据，命令不变。所有路径留在本机。手部推理和 UE 都可能长时间占用设备，按总设计师安排串行运行。

## 运行

在 FlowLab 根目录打开 PowerShell。将 `$job` 换成任务文件，`$batch` 指向这份任务的独立新目录。下例运行至适配。需要 UE 离屏回放时，把 `--until transfer` 改成 `--until ue`。只有另做按键测试时才追加 `--play`。

```powershell
$python = '.\FlowHMR\runtime\python.exe'
$code = '.\Project\Next\Interaction01\Pipeline\Code'
$job = Read-Host '本机 job.json 完整路径'
$batch = Join-Path '.\Results\Interaction01\Pipeline' ([guid]::NewGuid().ToString('N'))
& $python -B -X utf8 "$code\pipeline.py" --job $job --out $batch --until transfer
```

要复用一份已完成的 8.2 full 识别，在同一条命令末尾追加 `--reuse-hands <目录>`。目录应含 `0/run.json`、`0/input.mp4`、`0/UserRuns/Near-*/` 等原始文件。双机还要有 `1/`。单机也可直接提供装有 `run.json` 的目录。该参数只复用已有的完整手部输出，来源或摘要不符时停止，不自动启动新推理。

未指定复用时，按输入顺序逐机调用 Object01 的 `recognize.py --quality full`。只在任务已提供 `hfov` 时传 `--fov`，不传手别或裁剪帧数。8.2 全量推理需要本机模型与依赖，视频时钟检查使用 PATH 中的 ffprobe。推荐固定帧率 H.264 MP4。当前 Vision 要求单机或有共同标定的同步双机、每机一个画内首帧框，框宽高至少 6 像素。视场角如提供须在 10 到 155 度之间。单机输出只按估计空间判读。

## 看结果

批次内的 `Review.html` 用 Chrome 或 Edge 直接打开。选择机位、拖动时间轴、按左右键逐帧，或用“证据变化”定位手部、物体、接管与缺失状态变化。空格播放或暂停。独立的按键录像不与原片逐帧对齐。只有原片与各阶段证据通过核对才显示相应链接。当前没有实机录像时，页面明确显示缺项。

| 参数 | 截止阶段 | 主要结果 |
| --- | --- | --- |
| `--until hands` | 各机位 8.2 | `hands/<机位>/UserRuns/Near-*/Export/Performance.ahp`、`Hands.npz` |
| `--until vision` | 道具和手部解算 | `vision/solve.json` |
| `--until transfer` | 目标适配 | `transfer/clip.json` 和目标 `transfer/Performance.ahp` |
| `--until ue` | 原时钟 UE 回放，默认 | `ue/UE.mp4`、运行证据、回读与签名 |
| `--until ue --play` | 另加独立时钟的控制器测试 | `play/UE.mp4` 和对应回读 |

查看 `pipeline.json` 的 `status`、`reasons`、`stages` 与文件摘要。退出码 0 表示命令完成，包括诊断性的 `partial`。3 表示拒绝，1 表示检查或执行失败，130 表示用户中断。拒绝后不调用下游。局部结果可继续诊断，阶段完成不代替效果验收。处理异常时先看 `logs/`。

## 恢复与核验

上游进程退出后，对同一任务和同一批次重发原命令。已经完整核验的机位或阶段会显示 `cached`。恢复会核对输入、处理代码、产物与时钟，保留未完成尝试至 `_history/`。勿将其他工作文件放进批次目录。不同任务、输入变化或已封存产物损坏时另开批次，不手工修改 `.checkpoints.json`。换目标但原视频和视角不变时可复用旧批次的 `hands` 目录。处理过程中勿读取正在录制的文件。

仅需重新生成审片页时，用 `& $python -B -X utf8 "$code\review.py" --job $job --out $batch`。此命令按现有批次签名复核，不触发识别或 UE。

合成回归使用 `& $python -B -X utf8 "$code\test_pipeline.py"`，自建隔离目录、假工作进程签名、合成录像和模拟回读。浏览器验证使用 `node "$code\check.cjs" $batch`，可连续传入多个批次。需要本机 Chrome、playwright-core，非默认安装可设置 `CHROME_PATH` 和 `PLAYWRIGHT_CORE`。合成结果仅检验接口、恢复和审片功能。

## Pipeline v2 的复用范围

任务、解算和适配仍沿用 v1 数据接口。批次记录增加 `pipelineVersion=2`。建议以新目录运行 v2，保留旧签名和结果。签名覆盖实际导入的同组脚本、8.2 锁定依赖与 full 权重、适配所用手模与绑定、UE 工程源码、编译副本、引擎版本和 DLL。历史 8.2 运行记录只提供当时已有的签名，v2 对新增依赖记录本次核验时的状态，不能补证历史运行环境。

Runtime 入口使用已编译的工程。进入 UE 或按键阶段前先核对构建记录，过期时停止，等待 Runtime 组更新构建。未重新编译时不会借用旧回放。单改不参与生产的测试脚本不使阶段失效。

视觉证据与适配签名缺失、存在相互冲突的拒绝和成功文件、手物来源与有效帧矛盾时停止下游。没有手物同帧可测证据时拒绝。手和道具同时可见、全片没有接管也是合法情况。双机共同帧号无法证明曝光同步。独立时钟无等待点时，不能据此认定已测试中途继续。
