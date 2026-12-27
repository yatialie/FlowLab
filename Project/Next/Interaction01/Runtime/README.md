# Interaction01 · UE 5.9 独立播放器

把适配目录里的 `clip.json` 拖到 [Play.cmd](Play.cmd) 启动，拖到 [Replay.cmd](Replay.cmd) 查看原时钟。两者均读取同目录 `Performance.ahp`。保留两个脚本在本工程的位置。运行依赖本机 UE 5.9、FlowHMR Python、Contour8 手部资产和已编译模块。

| 操作 | 效果 |
| --- | --- |
| E | 启动一次动作。到达清单指定的等待帧后按 E 继续。等待点可为零个或多个 |
| X、R | X 中止并回到首帧。R 还原视角、暂停状态和时间 |
| 空格 | 暂停或继续。暂停时和动作进行时额外的 E 被忽略 |
| 左、右 | 原时钟循环模式暂停后逐帧检查 |
| V、右键拖动、滚轮、Home | 切镜头、旋转、缩放、恢复主镜头 |
| H、Esc | 隐藏操作提示、退出。证据标识仍保留 |

## 输入与画面

遵循[统一接口](../Pipeline/Contract.md)。JSON 使用 UE 厘米世界位置和 XYZW 四元数。AHP1 使用 Contour8 的 66 个骨名，前臂根为世界变换，腕及子骨沿父级累乘。播放时按名称映射，逐帧原样写入。换动作、左右手、握持时段、帧率、盒体或圆柱参数均无需重新编译。其他骨架需要另做适配。

- `owner` 记录解算端的接管判断。播放器不重新挂接、修落点、补姿态或合成松手。左右手未见时分别隐藏整支骨架，道具未见时隐藏外观。声明持有但道具或持有侧不可见会拒绝。可见却无接管的物体仍保留轨迹，空中停留等失败会出现在画面中。
- `partial` 允许诊断播放，显示 `PARTIAL / DIAGNOSTIC`。启动成功或读回正确只说明播放器按清单运行。接触、穿插和源动作识别质量要用同步原片另评。`rejected` 不启动。
- 主视角根据目标和有效手骨的空间范围、双腕方向、时间窗口自动取景。工作室底色仅为观察背景。可选的顶层 `support` 由上游证据给定。格式为 `{"normal":[0,0,1],"offset_cm":2,"source":"provided"}`，单位法向量 n 指向物体一侧，平面满足 n·x = offset_cm。来源可为 `estimated` 或 `provided`。有证据才显示承托台，姿态不变。回读的最低间距为几何代理到平面的带符号距离，正值分离，负值穿入。无平面或该帧道具不可见时留空。
- 通用外形用局部 +Z 一条短线、−Z 两条短线、+X 侧一道竖线区分正反与旋转。圆柱沿局部 Z。没有使用原片图案或场景模型。

## 可选 OBJ 外观

可同时把 `clip.json` 和本机 `.obj` 拖到任一入口。两文件顺序可交换。OBJ 须已按目标的局部 +X 前、+Y 右、+Z 上对齐。播放器取被引用顶点的轴对齐包围盒中心作为原点，按 XYZ 三轴分别缩放到 `size_cm`。比例不一致会拉伸，`input.json` 记录原包围尺寸、分轴比例和最大最小比例之比。

**OBJ 只换显示几何。** 画面保留 `OBJ / PROXY FIT ONLY`。接触、握姿、间距、取景仍按声明的盒或圆柱计算。凹口、细柄、圆角等实际表面可能穿手或离手，未验证网格级接触。换到外形不同的道具时，应在任务里声明新的目标尺寸、代理和颜色并重新适配。

本地读取只处理 UTF-8 顶点和面，支持负索引、带斜杠的索引和简单平面多边形。单文件上限 12 MiB，最多 8 万个顶点、12 万个三角形，单面最多 32 个顶点。纹理、材质引用、UV、法线、组名不加载。自交、退化、非有限数值、索引越界、过量输入或未知指令会拒绝。建议复杂模型先导出为三角面。UE 只接收本次进程目录下的归一化几何流，使用任务颜色和平面法线，不运行 OBJ 附属脚本。

## 构建和复核

在 FlowLab 根目录执行。构建脚本只将模块、配置和六个本地手模资产复制进 `Results/Interaction01/Runtime/Stage`。依赖已安装的 UE 5.9、引擎 .NET、Windows SDK 与 C++ 工具链。录制另需 FFmpeg 和 FFprobe。首次完成构建或源码变化后再运行 `build.ps1`。

```powershell
$r = '.\Project\Next\Interaction01\Runtime'
$py = '.\FlowHMR\runtime\python.exe'
& "$r\Code\build.ps1"
& $py -B "$r\Code\test_runtime.py"
& "$r\Code\run.ps1" -Clip $clip -Out $newReplay
& "$r\Code\run.ps1" -Clip $clip -Out $newPlay -Play
& "$r\Code\run.ps1" -Clip $clip -Out $newDisplay -Obj $model
& $py -B "$r\Code\verify.py" $newReplay
```

每次给出新目录。统一流水线走上级 `Pipeline/Code/pipeline.py --until ue`，附加 `--play` 会多跑一次独立时钟的控制器按键测试。录制时等待 UnrealEditor 进程和编码退出后再打开产物。默认 1600×900，可用 `-Width 1280`。镜头取景为 16∶9。

| 产物 | 核查内容 |
| --- | --- |
| `UE.mp4`、序号 JPG | 原时钟逐帧录制，或控制器独立记录。保留启动、等待、复位和失败段 |
| `runtime.csv` | 输出帧号、源帧号、两个时钟、按键、暂停、归属、实际可见性、道具中心与旋转、可选支撑面来源和最低间距 |
| `frames.csv` | UE 实际投影、镜头外参、有效水平视场、镜头与组件误差，世界齐次行向量右乘 m00…m33 |
| `UE-pose.bin`、`bones.txt` | 每帧小端 int32 输出序号和按骨名顺序 66 组 float32 XYZ、XYZW 世界变换。有效性以 CSV 为准 |
| `input.json`、`exit.json`、`Render.log` | 真实命令、引擎版本、代码和本地输入 SHA-256、退出状态。OBJ 模式附展示流签名 |
| `verified.json` | 独立 FK、几何与可见性核对、视频逐帧解码、输出签名和控制器实测范围 |

控制器测试通过 `PlayerController::InputKey` 注入。它会测试暂停、重复 E、X 中止、一轮完整操作、再次开始及 R 复位。`start_by_e`、`midclip_continue`、`held_continue` 分开记录。空等待列表时后两项均为 `not_tested`。只有实际停在中途、按 E 后推进到下一源帧，才计入中途续播。持有续播还要求等待时存在有效 owner。此测试没有模拟真人使用物理键盘。

`fixture.py` 仅用于派生合成控制和丢手测试，不参与正式任务。`fixture_obj.py` 生成一个有凹槽及斜边的合成体。`review.py` 对已经完成的原时钟录像和等长 RGB 按指定同帧制作审查图，不读取评分真值。
