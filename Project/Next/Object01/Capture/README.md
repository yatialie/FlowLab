# Object01 · 游戏视频到手部骨骼与握持候选

[S3 · 新一轮双机完整拿放、重测标定与复核入口](S3.md)。下方保留 S1 与早期实拍记录。

本机正式输出在 `C:\FlowLab\Results\Object01\Capture`。原版桌面 8.2 完整档从 RGB 新识别，四个任务均为空目录起跑。只传视频和镜头视野。识别进程没有接收原场景骨骼、道具运动、接触时刻或评分文件。相机世界位置与朝向只用于单独的双机三角化检查。

## 已核实的结果

| 任务 | 右手直接 / 推算 / 缺失 | 识别至导出 | 右手握持候选，含两端 |
|---|---:|---:|---|
| S1-A 第一人称 87° | 31 / 5 / 138 | 89.71 秒 | F56–72 |
| S1-B 固定副机 59° | 28 / 5 / 141 | 59.92 秒 | F52–73，其中 F54 推算 |
| S1-C 固定副机 56° | 32 / 6 / 136 | 62.78 秒 | F48–51、F60–78 |
| S1-Torch 估计 58.9836° | 151 / 0 / 29 | 162.65 秒 | 仅验证手部骨骼 |

牙缸三条都是 174 帧、30 fps、1920 × 1080，F0 起算。A 行走时视野略变，8.2 取固定基准。Torch 使用已有 UE 视频开头 180 帧、60 fps、2560 × 1440。原片和无损截段的解码像素摘要一致。四次均完成 66 骨 AHP1、时钟与有限值检查。右手直接表示有该帧图像候选，未保证每个指节可见。B 另有 F74–75 疑似左手误检，原样保留在 AHP1，只在右手分析中按手侧剔除。其他三条左手全缺。出画和实际漏检未分开计数。

**道具初始化。** 每机人工圈一次 F0 杯身，共 3 次，矩形按原图左上角 x、y 和宽、高记录在下方命令。手电无人工初始化。人工用时未单独计时。没有标注事件时间或逐帧修正轨迹。跟踪用首帧颜色、局部光流与连通域，遮挡时只能得到可见部分的中心。A、B 的跟踪器在这组开发画面上迭代过，T1–T5 早期输出和失败段保留，T6 三机共用同一文件。A 的 F43–53 受架柱遮挡，中心明显偏向杯子一侧。末段物品出画后偶尔有同色误跟，不能用跟踪器非空帧数评价准确度。

**单机事件。** 每帧按投影距离、靠近的手指数和手部识别器的触碰分数给出候选。至少连续 0.066 秒确认握稳。两侧都有支持时，间隔不超过 0.135 秒的短缺口才可延续并标明推算。A 的 F54 首次得到触碰候选。B 的 F50 是缺口后首次共同观测，初触时刻未知。C 的 F46 有触碰候选，F52–57 手部推算段不用于确认。接近前后以外的大量帧缺少手或物体证据，不能据此宣称零误触。只靠单机二维画面无法确认离架、落桌、受力。

| 双机实验 | 至少一机 / 两机同时直接检出 | 通过几何筛查的右手点 | 握持候选 | 杯身中心高于初始位置的候选 |
|---|---:|---:|---|---|
| S1-AB | 32 / 27 帧 | 567 | F52–73 | F55–72 |
| S1-AC | 38 / 25 帧 | 520 | F48–51、F56–78 | F56–72 |
| S1-BC | 38 / 22 帧 | 459 | F48–78 | F55–73 |

双机用两个单机的二维证据并集判断事件，另按相机参数交会测三维点。每帧最多 21 点，只计算同侧同时直接检出，拒绝视线近平行、镜后、两射线距离超过 4 cm 或回投偏差过大的点。B+C 的 F54 为一次推算，三维杯中心缺失。A+C 的 F52 在仍持杯时出现可疑松开，保留作反例。B+C 虽取得较完整的区间，原始机位各自的 8.2 动画仍独立，未生成新的双机融合骨骼。杯中心升高仅作动作变化的旁证，精确离架和接触还需独立评测。检测丢失只能记未知。

## 给 UE 与握姿组

- 每个 `S1-*` 单机目录包含 `input.mp4`、`timeline.csv`、`check.json`、`run.json`、`recognition.log`。路径 `UserRuns/Near-*/Export/Performance.ahp` 是未更改的桌面骨骼，`Hands.npz` 和 `RigTargets.npz` 分别是原轨迹和目标手模。保留全部缺失帧。
- 牙缸单机 `events.json` 的 `frames` 包含右手 valid、observed、phase、grip、gap_inferred、object_uv、object_wh、object_confidence。phase 值 −1 未知，0 未握或靠近，1 初触候选，2 握持候选，3 释放候选，4 已离开。grip 是动画混合权重，object_confidence 是图像证据分数。两者都不代表真实概率。未知时的 0 权重不触发松手。
- 双机 `series.csv` 的 direct_a 和 direct_b 分别对应目录名称中的第一和第二个机位，`rays.npz` 保存世界坐标厘米值，缺失为 NaN。`verification.json` 为本轮输入和输出摘要复核，`summary.json` 记录各对照实验。

## 复测

在 `C:\FlowLab` 运行。以下先离线核验，不启动 GPU 或 UE。已通过 10 个受控测试，覆盖完整拿放、手经过、只碰不拿、握住不动、短遮挡、长丢失、已持有、无支撑面、错误时钟及退化视线。受控时序使用构造的圆柱与手指位置验证逻辑，不表明视频达到了同样精度。

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$code = 'Project/Next/Object01/Capture/Code'
$src = 'Results/Object01/UE/S1'
$base = 'Results/Object01/Capture'
& $py -B "$code/test_capture.py"
& $py -B "$code/verify.py" $base
```

需要重识别时单独安排 GPU，以下每次建立新目录。最初运行脚本位于 Capture 根，现统一移入 Code 并调整仓库根定位，历史日志仍保留当时命令。

```powershell
$out = "$base/Replay-$([guid]::NewGuid().ToString('N'))"
$fov = @{A=87;B=59;C=56}
$roi = @{A=@(1065,515,40,49);B=@(1290,451,145,210);C=@(195,478,168,208)}
foreach ($cam in 'A','B','C') {
    $job = "$out/S1-$cam"
    $box = $roi[$cam]
    & $py -B "$code/recognize.py" "$src/Input/$cam.mp4" $job --fov $fov[$cam]
    & $py -B "$code/audit.py" $job
    & $py -B "$code/track.py" "$job/input.mp4" "$job-T6" --roi @box
    & $py -B "$code/events.py" $job "$job-T6" "$job/events.json" --side R
}
foreach ($pair in 'AB','AC','BC') {
    $a,$b = $pair.ToCharArray()
    & $py -B "$code/pair.py" "$out/S1-$a" "$out/S1-$a-T6" "$src/Auxiliary/$a.csv" "$out/S1-$b" "$out/S1-$b-T6" "$src/Auxiliary/$b.csv" "$out/S1-$pair" --side R
}
& $py -B "$code/recognize.py" 'Deliveries/NightShift-03/Torch.mp4' "$out/S1-Torch" --frames 180
& $py -B "$code/audit.py" "$out/S1-Torch"
& $py -B "$code/verify.py" $out
```

## 暂停的实拍工作

独立的 UI04 水瓶候选先做了 `extract.py` 输出左手轨迹、时钟和对照片。展示片段为采集 F840–1181 对应播放帧 F841–1182，共 342 帧 11.4 秒，首帧归零后的时钟最大差 4.61 ms。人工目测的握瓶、转瓶和松开范围仅供复核，未进识别。全段另用 `label.py` 的单次初帧标签 ROI 和瓶盖、瓶底中心初始化，1,182 帧中 932 帧有纹理匹配，匹配质量未逐帧验收。只留 `R2-A`、`Track-01`，未据此判定拿放，也未接入 S1、S2 或桌面。
