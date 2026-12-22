# Head02 · 两路无标记 RGB 动态空间标定

2026-12-22 · main，起点 52640ea，使用本机未提交的 Head01 场景日志模块与手部求解器。独立研究，旧实验和桌面入口未改动。

[图文报告](../../../../../Deliveries/NightShift-Head02/Review.html) · [技术结果](Report.md) · [实验脚本](Code/) · [独立 UE](../../../../../Hands/LensLab_Head02/Stage/NightShift.uproject)

## 结论与边界

有足够多共同静止物体时可以从两片自动求焦距、相对朝向和无统一物理单位的轨迹。没有参考长度时，预训练手部模型估机距偏短。主测试 472 / 480 帧定位，五点空间误差中位 101.04 mm。额外给一次真实机距的独立对照是 3.97 mm。左前方反拍与空房未建图，近侧面有明显误差。两条换弹的自动融合低于主机同焦距对照，保留退步结果，不建议合入桌面。下一步用未参与开发的动作和实拍环境检验尺度可信性及回退。

## 只读核验

在本机 C:\FlowLab 运行。完整检查需要本机视频、UE 模块及回读。

```powershell
$py='.\FlowHMR\runtime\python.exe'
$code='.\Project\Next\D-Evaluation\Dual03\Head02\Code'
& $py -B .\Project\Tools\baseline.py
& $py -B "$code\verify.py"
```

## 复现与输出隔离

新实验请复制到新编号，避免重写 Head02。实验根 Hands/LensLab_Head02，下设 Stage、Scripts、Inputs、Render、QA、Tracks、Jobs、Logs。交付在 Deliveries/NightShift-Head02，含 Original、Proof、Clips、Checks。原片、缓存、镜头真值、模型与材质只留本机。GPU 为 RTX 4070 Laptop 8 GiB，UE 采集与 FAH 检测串行，CPU 几何及手部优化分开。

1. 从 Head01 独立复制 Stage 的 Source、Content、uproject、移除凭据的 DefaultEngine.ini、Scripts/editor.ps1 和 QA 下 neutral.json、lengths.json。用项目 Python 执行 Code/stage.py 生成独立模块，调用本实验 Scripts/editor.ps1 编译。Code/shoot.py 仅重用源动作和相机路径，未引入任何标记网格。首次试拍书架太暗，保留为 Dim 对照（Pilot-Room-A/B，旧灯光，原 UE 帧在 Render，压缩视频在 QA），未使用中途试拍的前方机位。调整房间照明后编译，执行 shoot.py Room Bare Other Fast。实际主体录像历时约 6 分钟。每对同帧骨骼回读相同。
2. Code/tracks.py 只接收两条 MP4 路径和独立结果目录，Code/reconstruct.py 接收前述结果目录。Room、Bare、Other、Fast 分别配同名前缀的 A、B。Front 和 Side 复用 Room-A，对应 Room-Front 和 Room-Side。Dim 用先前暗场的两条原片。均无引擎相机输入。对三个主测试用 Code/observe.py 和 Code/align.py 读由背景估计的两台焦距，检测双手、估整帧偏移与尺度。Code/prepare.py 与 Code/derive.py 派生本地手部模块。先完成 prepare.py 再调用 align.py。独立 90° 对照另执行 Code/solo.py。FAH 推理及切镜复核约 10 分钟。
3. 用 Code/hands.py 分别执行 Room、Other、Fast，锁定纯视频轨迹和手部结果。Code/play.py 调用 UE 5.9 -game 播放 15 段还原。最初双手出画造成黑图，触发防黑屏保护。该次 BlackGuard-Room-Replays 已排除。正式回放只在展示视口增加纯色底板，没有修改原片、姿态与评分。按每段预热 12 帧、尾部 2 帧，含隔离帧共 2,610 帧。耗时约 125 秒。旧场景的无输入控制器提示仍在，实际回读、图像与时间轴另验。
4. Code/judge.py --final 在评分端读取引擎真实相机，Code/summary.py 汇总额外尺度对照、对时与投影检验。Code/hand_score.py 不带参数用 UE 实际回读，带组名仅用于离线预检。Code/distance_check.py 在各组纯视频结果锁定之后另行 CPU 复算首个有效时刻提供一次真实机距的对照，绝不将结果送回主线。未按评分参考修正相机朝向、尺度或手势。
5. Code/film.py 分别传 Spatial、Hands 生成 40 秒视频与逐帧映射。Code/publish.py 从结果表生成离线审片页和技术文档，Node 运行 Code/check.cjs，参数为本机 playwright-core 路径。最后执行 Code/verify.py。无自动上传或后台常驻任务。
