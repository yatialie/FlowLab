# Interaction01 · 通用交互动画生成系统

**“换动作、换道具不改代码”仍是研发目标，跨物体泛化尚未通过独立验收。** 当前可在完整开发工作区使用同一任务格式，描述左右手和一件长方体或圆柱体代理道具。UE 回放用于检查动作和定位失败。牙缸拿放保留为 [Object01 回归](../Object01/README.md)。

双击 [Launch.cmd](Launch.cmd)。需要本机 FlowHMR 运行环境、WebView2、FFmpeg、FFprobe、8.2 full 模型与 CUDA。独立回放另需本机已构建的 UE 5.9 播放器。公开 CPU 安装包未集成此入口。

[本轮交接边界与复验步骤](CHECKPOINT.md)。源片、盲题记录、生成结果及正式本机导航不随此源码快照分发。

## 目前能做到什么

旧 S4 的牙缸流程无法直接处理 A 组的新单机或双机任务。通用首版为四组开发样例生成了独立 UE 诊断回放，原时钟共 642 帧，四组完整结果均为 `partial`。

| 开发样例 | 实机结果与限制 |
| --- | --- |
| 单机拿书 | 能看到正反面，翻转时书与手分离。没有可靠的支撑高度 |
| 双机拿书和换尺寸 | 原尺寸和改尺寸各有 81 帧双手共同接管。双腕间距中位数从 240.33 mm 变为 207.89 mm。翻转仍有悬空，原版两档各缺失 4 帧道具 |
| 双机取笔 | 未恢复连续持笔，整段没有确认接管 |
| 伸手后取消 | 未误拿。道具仍有轻微漂移 |

同片换目标复用了识别结果。尺寸、颜色和适配后的握形确实改变，未增加新动作样本。原机保留开发记录与实机证据，本分支仅保存汇总，不含输入与结果。

| 独立验收 | 新题通过数 | 主要失败 |
| --- | --- | --- |
| Frozen01 · Vision | 0 / 2 | 未成功初始化首帧目标，视觉阶段拒绝 |
| Frozen02 · Vision2 | 0 / 1 | 重新定位改善，未确认可信接管；旧题复跑只计回归 |

三份后续复播均未通过成品验收，复播不增加独立新题数量。

候选 03 的 14 项回归通过，23 组尺寸试验中 21 组通过、2 组拒绝。这些测试分别检查流程和尺寸适配，不能据此推定新动作成功率。任意刚体、可折叠物、铰接物和跨形状接触均未通过通用验收。

## 用自己的录像

1. 选 **单机** 或 **标定双机**，点 **选择 MP4**。使用已录完的本机恒帧率录像，推荐 H.264。每路宽高至少 72 像素，帧率 5–120 fps。双机必须录到同次表演，起点同步，帧率和帧数一致，相机固定且位置不同。帧数相同不能证明曝光同步。
2. 每机在首帧拖框一次，尽量贴合道具整体轮廓，框的宽、高各至少 6 像素。首帧无法辨认时，另存从可辨认处开始的同步片段，保留原片。无需填写动作名、手别、抓放帧或姿态模板。
3. 双机均填 **水平视场角** 和 **固定相机位姿**。角度单位为度，范围 10–155。位姿是同一 UE 世界坐标下的 `X,Y,Z,qx,qy,qz,qw`，位置用厘米，旋转用单位四元数。单机未知项留空，结果按相机空间估算。两路未经标定时可用一条单机录像单独诊断。
4. **源道具**填录像中物体的完整尺寸。盒体按局部 XYZ 三边，圆柱按直径、直径、高度，局部 Z 为轴，单位厘米。沿用原物体时勾选 **沿用源形状与尺寸**，换物体时取消勾选，填写目标形状、尺寸和 RGB 颜色。估计尺寸会影响深度和握姿，请另记测量误差。
5. 新任务默认选 **Vision2 · 试验**，用局部轮廓、纹理或光流尝试重新捕捉。复现首版可选 **Vision · 原版**。**运行至**选 **动画适配** 或 **UE 原时钟回放**，点 **创建并运行**。若只准备数据，点 **仅保存任务**。已有任务可点 **导入任务 JSON**，其视频须在任务文件同目录。再次创建会另开批次。

点 **打开目录** 查看 `Results/Interaction01/Launcher/Jobs/<批次>/`。启动器在 `Input/` 保存录像副本与 `job.json`，原件保留。`launch.json` 记录本批次的运行选择。导入本机保存的 `Input/job.json` 时，[启动器](Launcher/README.md) 会从同批次恢复视觉版本和运行范围。运行结果在 `Result/`。只保存任务时尚无动画或审片页。

## 看动作和失败帧

点 **打开审片** 或打开批次内的 `Result/Review.html`。先核对原片与独立 UE 原时钟录像，再按左右键逐帧看接近、接触、翻转、遮挡和退手。保留失败区间，分别判断手指穿插、道具漂移、误吸附和误松手。没有相应阶段录像时，审片页只能查看已有证据。

| 阶段 | 看什么 | 如何处理异常 |
| --- | --- | --- |
| 输入与手部 | `Input/job.json`、`Result/hands/<机位>/` | 核对媒体摘要、帧时钟、框选与相机参数。识别中断时先查模型、显存和机位日志 |
| 视觉 | `Result/vision/solve.json`、`evidence.json` | 区分多机观测、推算与缺失。弱纹理、细长物、翻面和遮挡可能使姿态不唯一。失跟不能用来判松手 |
| 适配 | `Result/transfer/clip.json`、`Performance.ahp` | 核对目标尺寸、接管侧、可见性和持有区间。只靠近而未接管可以是合理结果。若拒绝，先查原因，保留原始失败批次 |
| UE | `Result/ue/UE.mp4`、`runtime.csv`、`verified.json` | 检查帧数、回读与实际画面。构建记录过期时按 [Runtime 说明](Runtime/README.md) 更新本机构建后再继续 |

`ok` 表示该阶段正常完成，`partial` 允许诊断回放，`rejected` 停止下游。执行失败或中断先查 `Result/pipeline.json` 的 `reasons`、`stages`，再看 `Result/logs/` 和批次根目录的 `launcher.log`。这些状态与最终动作质量分开验收。

## 试玩、换外观和编辑

- 把适配后的 `clip.json` 拖到 [Replay.cmd](Runtime/Replay.cmd) 看原时钟，或拖到 [Play.cmd](Runtime/Play.cmd) 按 **E** 启动。有等待点时再按 **E** 继续。**X** 中止，**R** 复位。保留同目录下的 66 骨 AHP1 文件。按键试玩有自己的时钟，不能当原片逐帧对照。
- 可把 `clip.json` 与独立 OBJ 一同拖到播放器。OBJ 仅替换显示外观，按局部包围盒缩放，接触仍按盒或圆柱计算。凹槽、细柄和纹理不参与求解。换握持尺寸需重新适配。
- 需要可编辑动画时，在 FlowLab 根目录运行下列命令。使用已完成适配的批次，输出到新的独立目录。默认调用本机 Blender Portable 4.5.17，可追加 `--blender` 指向本机程序。打开 `Interaction.blend` 编辑手骨和道具，视频第 0 帧对应 Blender 第 1 帧。

```powershell
$batch = Read-Host '启动器批次目录完整路径，内含 Input 和 Result'
$clip = Join-Path $batch 'Result/transfer/clip.json'
$edit = Join-Path $batch ('Blender-' + [guid]::NewGuid().ToString('N'))
& .\FlowHMR\runtime\python.exe -B -X utf8 .\Project\Next\Interaction01\Transfer\Code\editable.py $clip $edit
```

## 恢复与复用

先等原进程退出，再查批次里的 `launch.json`。从 FlowLab 根目录按原版本、原任务和原输出目录重发命令。下例用于默认的 Vision2 批次。原版 Vision 批次把路径中的 `Pipeline2` 改成 `Pipeline`。若原先截止到动画适配，把 `ue` 改成 `transfer`。

```powershell
$batch = Read-Host '启动器批次目录完整路径，内含 Input 和 Result'
$job = Join-Path $batch 'Input/job.json'
$out = Join-Path $batch 'Result'
& .\FlowHMR\runtime\python.exe -B -X utf8 .\Project\Next\Interaction01\Pipeline2\Code\pipeline.py --job $job --out $out --until ue
```

已核验的机位或阶段会标为 `cached`，未完成尝试保留到 `_history/`。不要手改检查点。换视觉版本、换录像、换配置或封存产物损坏时另建批次。仅换目标且视频、视角和版本检查一致时，可在新命令中用 `--reuse-hands` 指向旧批次的 `Result/hands`。详见 [Pipeline2](Pipeline2/README.md)、[批处理与恢复](Pipeline/README.md)、[任务契约](Pipeline/Contract.md)、[Vision2](Vision2/README.md) 和[原版 Vision](Vision/README.md)。

## 可选的游戏侧支撑修正

[支撑面修正](Support/README.md) 位于动画适配和播放器之间，按给定支撑区域减少道具穿入。演示由项目组假设两档目标共用同一估计桌面，半径取 30 cm。**该范围由项目组设定，用户未指定或确认。** 旧播放文件的提示措辞见专项说明中的勘误。第三轮桌面修正仅减少穿入，持握问题仍未解决。此步骤保留缺失和接管记录，不能修复翻转脱手，也不能证明原片中发生了接触。修正结果单独存放，始终按 `partial` 判读，不计入盲测。
