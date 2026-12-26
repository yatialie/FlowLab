# S4 · 动作和道具接管

[按 E 试玩](Play.cmd) · [按原时钟重放](Replay.cmd) · 受控实机记录（本机 `Results/Object01/UE/S4-Play/UE.mp4`）

试玩按 E 拿起，持有时再按 E 放回。V 切第一人称、侧面和反打，待命时 1/2 更换标准或小杯，T 在原位和偏置之间切换。空格暂停，R 重置，H 隐藏提示，Esc 退出。原时钟回放可用左右方向键逐帧查看。两个入口均依赖本机 UE 5.9 和完整工作区。

## 本轮证据

- 识别源沿用 [S3 的同次双机数据](../S3/README.md)。独立的 S4Player 只读 Grip/S4 的四份 AHP1、Motion.csv、motion_events.csv 和 ownership.csv。每帧校验接管区间，动作指节和道具接管分别记录。只在游戏模式使用腕部挂接与原位落点补偿。原时钟回放按源帧重演解算结果。
- 四个条件均在独立 UE 进程各跑 170 帧、30 fps。F30 握姿，F36 道具接管，F37 首次离桌，F134 落桌并立即解除接管，F145 才松开手指。各条件附着 98 帧。V 切换只用于观察，FOV 随机位改变。阶段是模型与控制规则的判断，不能证明真实压力或抓握力。
- 按 E 的三轮自动化验证均从游戏控制器注入按钮，未做真人键盘或其他设备测试。第一轮两次分别在移动中和持有时暂停，测试运动中重复 E、持有中换档、视角切换。第二次直接再按 E。第三次同时缩径和偏置。三次持有时长分别为 7.00、0.83 和 1.67 秒。独立输出 F371、F588、F830 稳定落桌，原位误差在回读精度内均为 0。下降时最大水平校正为 2.136 毫米。大于 1 厘米的落点差不使用这条补偿。
- 首次 S4-Play 录制在 F788 写 runtime.csv 失败，和同一时间的只读检查重合，无法断定直接原因。失败件保留在 S4-Play-Incomplete01。使用同一版程序和同一输入再次录制，完成 897 帧后才读取证据。复验时应等游戏和编码器退出再打开本次 CSV。
- 控制器与媒体核查（本机 `Results/Object01/UE/S4-Play/verified.json`） · 道具接管核查（本机 `Results/Object01/UE/S4-Play/ownership-check.json`） · 落点核查（本机 `Results/Object01/UE/S4-Play/home.json`）。四份原时钟回放分别在 Results/Object01/UE/S4-Normal、S4-Small、S4-Offset、S4-Both。保留旧 S3Player3 和 S3 入口。

## 复现

在项目根目录先备好 S3Player3 源码与本地手模，再用上级 BuildS4.ps1 生成独立 S4Player。RecordS4.ps1 的 -Mode 支持 Normal、Small、Offset、Both、Play，-Run 用全新 S4 开头的目录名。上一层 Code/check_s3_play.py 可按目录复核，Code/check_home.py 加 S4-Play 核对落点。Code/check_s4.py 对照五份正式结果与接管掩码。ProbeLaunch.ps1 加 -Version S4、-Entry Play 或 Replay、-Run 新名称，使用离屏和定时退出参数验证实际启动路径。
