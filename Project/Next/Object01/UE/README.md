# Object01 · UE 第 08 场采集与独立回放

本机审片（本机 `Deliveries/FlowLab-Object01/Review.html`） · 交互样机（本机 `Deliveries/FlowLab-Object01/Play.cmd`） · S1 三机验证（本机 `Results/Object01/UE/S1/Reference/verification.json`）

## 怎么看

- S1 在《一梦衡殇》清晨第 08 场的隔离副本播放原有程序表演。原始游戏按 E 拿杯，原片手靠近把手。A 主机第一人称保留搁板遮挡和行走视野，B、C 从两侧固定拍摄。每个机位独立录制 174 帧、30 fps。原生 AN_Focus 手电筒使用另一份已有 UE 录像，取开头连续 180 帧、60 fps。各片都保留全部出画帧。右侧是单机视频识别后，使用本机 8.2 独立 UE 手模播放器录下的结果，未恢复源道具。
- S2 使用杯身握姿。A 的原位、仅杯径缩至 80%、仅前移 3.5 厘米并右移 5 厘米、二者组合四项用相同时间轴。另录反面、侧面和 B、BC 标准杯。目标角色右手用 Contour8，输入的 AHP1 骨骼为杯底局部。按手部证据计算的阶段和位移来自 [Grip](../Grip/README.md)，腕与杯的相对关系由引擎在持有时固定。画面里的握姿、杯子和运动含程序约束，无法用固定相对关系证明真实物理接触。拇指末节偏直，反打能看见简化试验台边界。场景仅有手、前臂和静态环境。
- 运行交互用 `Play.cmd`。按 E 拿起，手持时再按 E 放回。V 切第一人称、侧面和反面。待命时 1 为标准杯，2 为小杯加偏置，空格暂停，右键拖动观察，滚轮缩放，R 复位，H 隐藏提示，Esc 退出。R1 两档均为独立程序测试。录像按固定时间调度与按键相同的处理函数，未用物理键盘逐键试玩。每档 284 帧，两个循环，F36、201 持有，F135、253 放回。F15 和 F126 提前重复按 E、F74 暂停时按 E、F88 持杯时换尺寸被拒绝，F65、90、102 切视角。151 帧附着期间杯与腕的相对位置在记录精度内恒定，附着首帧杯中心位移约 0.039 毫米。未做异机、VR、完整身体或其他游戏接入测试。
- `Replay-A.cmd`、`Replay-B.cmd`、`Replay-BC.cmd` 循环播放 S2 派生结果。缺失手保持缺失。S2-A F56–72 持握约束，F77 起手部缺失。B 从 F75 起手消失，杯底中心高约 5.85 厘米，扣除倾斜底缘的高差后最低处距桌面约 5.71 厘米。BC 从 F79 起右手缺失，直立杯底高约 3.40 厘米。两处悬空均保留。源片走向水池，没有演出完整放回。本轮没有证明视频可自动恢复完整拿放。

## 来源和原始记录

已安装的 UE 5.9、Windows 构建工具和项目 Python、FFmpeg、OpenCV、SciPy 是外部依赖。源游戏使用本机 `C:\一梦衡殇\YMHS59` 的 Morning 源码、两份 Target、模块和渲染输入配置、Content/Morning、Content/Data/Morning。准备脚本只向 Results 中写工作副本，并在前后核对源文件哈希。原演出、动作、输入控制器与逻辑时钟不变。采集只禁用 HUD、增加旁观镜头和记录。运行时同时记录镜头缓存及相机组件。A/B/C 的人物关节和道具表逐字节一致，最大镜头角误差小于 0.000004 度。初版 A 暂缺原 DefaultInput.ini，出现两条 EnhancedInput 错误。S1Repeat 补齐配置复测零引擎错误，手、杯子、网格、相机记录完全相同。视频重录有细微差异，按 0–255 计平均通道差 0.47。动捕仍使用最初 A，独立复录保留。

UE 数据目录（本机 `Results/Object01/UE`） 里的 S1/Input 仅有三份无声 RGB。S1/Auxiliary 单存相机外参与 FOV。S1/Reference 中的观测只用于评分，不能提供给识别或握姿适配。第 0 帧为第一个实际游戏步，游戏时间比播放时间多 1/30 秒，按帧号同步。世界坐标为 UE 厘米，镜头局部 +X 前、+Y 右、+Z 上，四元数 XYZW。

| 文件 | 含义 |
|---|---|
| Reference/A/Pose.csv | 杯底中心、姿态、右腕、右肘和游戏视角，carry 只代表游戏持有状态。F48→49 原腕移动 65.38 毫米，杯底开始移动，保留异常 |
| Hand.csv、Bind.f32、HandMesh.f32 | 16 个骨骼枢轴与旋转、每顶点 14 个浮点数的原绑定和每帧 2028 个右手世界坐标 XYZ。镜像朝向已由原游戏处理 |
| Right21.npz | 腕加拇、食、中、无名、小指，各 4 点。前三点是驱动关节，末点是末节骨权重大于 0.66 且离关节最远的五个固定表面顶点均值，按跨帧中位距离选点。CamA_cm 等为镜头空间，uvA_px 等为左上原点投影，不判断遮挡 |
| Raw01/S1-*/UE/poses.bin | 原手部回放。每帧 int32 帧号及 66 组 float32 XYZ、XYZW，世界坐标，骨序同输入 AHP |
| R1-*、S2-* 下的 runtime.csv、frames.csv、UE-pose.bin | 分别记录手腕和杯子、视角读回、66 组实机骨骼。骨序见 bones.txt。S2dev01 低曝光失败和 S2-Preview02 预览独立保存，未用于最终对照 |

## 独立复现

在配置相同的本机工作区下执行。示例使用新的拍摄批次名，保留已经完成的记录。引擎任务逐项串行执行。首次启动需等待编译。既有手模由 Hands/AutoHands8/NightShift/Content/Watch 提供，构建仅复制 SK_Contour8、骨架与所需材质。原游戏、手模、私人素材和运行结果均不在此源码目录。

```powershell
Set-Location -LiteralPath C:\FlowLab
$dir='Project\Next\Object01\UE'
$py='.\FlowHMR\runtime\python.exe'
& "$dir\BuildMorning.ps1"
foreach($v in @('A','B','C')) { & "$dir\Capture.ps1" -Run S1New -Camera $v }
& "$dir\Build.ps1"
& "$dir\Record.ps1" -Run RetryNormal -Clip S2A -Clean
& "$dir\Record.ps1" -Run RetrySmall -Clip S2A -Clean -Small
& "$dir\Record.ps1" -Run RetryOffset -Clip S2A -Clean -Offset
& "$dir\Record.ps1" -Run RetryBoth -Clip S2A -Clean -Small -Offset
& "$dir\Record.ps1" -Run RetryB -Clip S2B -Clean
& "$dir\Record.ps1" -Run RetryBC -Clip S2BC -Clean
& "$dir\Record.ps1" -Run RetryControlled
& $py -B "$dir\Code\raw.py" S1-A --run RetryRaw
& $py -B "$dir\Code\comparison.py" S1-A --run RetryRaw
```

重新采集的 RGB 要在 Capture 组独立运行，再将其输出交给 Grip 生成新批次。上述回放示例默认复核本次已完成的 S1-A、S2A、S2B、S2BC 数据。封存记录的首次生成使用 `Code/check_s1.py` 核对机位，`Code/package.py --case` 接批次目录名编码并解码核查，`Code/publish.py` 生成本机审片页。编码器拒绝覆盖既有成片，生成审片页会更新同目录 HTML 与启动脚本。
