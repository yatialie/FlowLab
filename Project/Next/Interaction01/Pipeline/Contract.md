# Interaction01 · 总设计接口 v1

## 总设计师原文

### 匿名任务输入

总设计接口 v1。每个匿名目录一个 job.json，字段 `{version:1,views:[{video:"input.mp4",roi:[x,y,w,h],hfov:可选有效水平角度,pose:可选固定相机世界变换[x,y,z,qx,qy,qz,qw]}],source:{shape:"box"或"cylinder",size_cm:[X,Y,Z]},target:{shape,size_cm,color:[R,G,B]}}`。UE厘米、Z朝上、左手系，局部盒以中心为原点、圆柱沿Z以中心为原点；尺寸为全长，圆柱X/Y用直径，色0-255；单机或同步双机，矩形在首帧像素中，每机最多一次，不输入动作名、手别、抓放帧、姿态模板或动态真值。可选字段缺少应真的省略。允许用户提供离线估计的道具尺寸和不同目标通用形状参数，声明精确度。默认 target=source。视频文件路径仅同目录。

### Vision

视觉接口，统一由 Vision/Code/solve.py --job <job.json> --hands <hands目录> --out <新vision目录>。hands/0/UserRuns/Near-*/Export/Performance.ahp、Hands.npz 等是原版8.2，hands/1/…为次机，严格核对媒体、时钟、摘要。vision/solve.json 为 `{version:1, fps, frames:总帧数, space:"world"或"estimated", status:"ok"/"partial"/"rejected", reasons:字符串数组, samples:[{pose:[x,y,z,qx,qy,qz,qw]或null,prop:"observed"/"estimated"/"missing",L:{points:21个UE厘米xyz数组(逐点可null)或null,hand:"observed"/"estimated"/"missing",phase:-1/0/1/2/3/4},R:同结构}]}`。数组下标即从0连续帧，xyz为UE厘米同一空间，道具中心，点为腕拇食中无小按MediaPipe顺序（不能同AHP前21骨序混用）。phase -1未知、0自由、1触碰候选、2持有、3松开、4离开。全局统一时钟与 UE 世界XYZ+四元数XYZW。单机只可 estimated，绝不当实测精度，标注约束和局限。

### Transfer

适配由 Transfer/Code/fit.py --job <job.json> --hands <hands目录> --vision <vision目录> --out <新transfer目录>。产物 transfer/Performance.ahp 66骨，及 transfer/clip.json `{version:1,fps,frames:总帧数,status:"ok"/"partial"/"rejected",reasons:[字符串],rig:{ahp:"Performance.ahp",space:"world"},object:{shape:"box"或"cylinder",size_cm:[x,y,z],color:[R,G,B],pose:[每帧 UE cm XYZW 共7个数],visible:[每帧true/false],owner:[每帧null或"L"/"R"/"LR"]},hands:{L:[每帧true/false],R:[每帧true/false]},controls:{wait_frames:[有序帧号，可空]}}`。手腕根为世界，子骨父局部；刚性绑定由解算方烘焙，UE回放不二次纠偏。无证据隐藏并记录，不能伪造持有或释放。可输出partial诊断回放，rejected只写拒绝原因，不能当成功。

### Runtime

UE统一执行 Runtime/Code/run.ps1 -Clip <clip.json路径> -Out <新ue目录> [-Play]，默认离屏原时钟，-Play 离屏控制器按键测试（独立时钟，可独立目录），另交付可交互入口和校验回读。ue/UE.mp4与原帧率逐帧同步，必要的runtime.csv、UE-pose.bin、时钟、启动日志、签名。不给动作名称、按键时点、影片真值等。引擎与GPU串行待我授权。

## 对接说明

以下解释沿用上面的字段、枚举与命令。原文中的花括号是字段说明，落盘文件使用标准 JSON。尖括号内是调用时替换的路径，方括号标示可选开关。

| 环节 | 读取 | 交付 |
| --- | --- | --- |
| 输入 | 每个匿名目录的 `job.json` 与同目录视频 | `views` 按机位顺序对应 `hands/0` 和可选的 `hands/1` |
| Vision | 任务描述、视频、对应机位的 8.2 输出 | `vision/solve.json`，逐帧区分观测、推算和缺失 |
| Transfer | 任务描述、8.2 输出和视觉解算目录 | 可播放时提供 `transfer/clip.json` 和同目录的 `Performance.ahp`，拒绝时仅记录原因 |
| Runtime | `transfer/clip.json` 及其引用的骨骼流 | 原时钟实机录像、逐帧回读及运行证据。按键测试单独计时 |

### 命令

以下路径相对 `Project/Next/Interaction01/`。各次执行使用新输出目录。

```text
Vision/Code/solve.py --job <job.json> --hands <hands目录> --out <新vision目录>
Transfer/Code/fit.py --job <job.json> --hands <hands目录> --vision <vision目录> --out <新transfer目录>
Runtime/Code/run.ps1 -Clip <clip.json路径> -Out <新ue目录> [-Play]
```

### 数据与判读

- `views[].pose` 描述固定相机，`samples[].pose` 描述源道具中心，`object.pose` 描述目标道具中心。七个数依次是厘米位置 XYZ 和旋转四元数 XYZW。首帧 `roi` 用图像像素。可选的标定字段未知时省略，不补零或虚构相机变换。
- `source` 和 `target` 表达静态几何。未另指定目标时沿用源道具形状和尺寸。估计尺寸要说明精确度。原文未指定默认色值或精确度的 JSON 键，此说明不增设字段。
- 以 `frames` 为总帧数，逐帧数组的第一个元素对应 F0，最后一个对应 F(frames−1)。缺失帧仍占原位置。左右手独立保存，点序为腕、拇指、食指、中指、无名指、小指。不可直接截取 AHP 前 21 骨替代。
- 单机视觉空间只能标为 `estimated`。适配后的 `rig.space` 表示回放骨架坐标系，不能据此把单机估计当作世界空间实测。候选触碰、手部阶段和道具控制权分开判读，失跟不推断释放。
- `ok` 表示阶段正常产出，`partial` 表示有局限的诊断结果，`rejected` 表示拒绝并记录原因。阶段状态不替代效果验收。原时钟录像用于与视频逐帧对照，`-Play` 录像按自身时钟审查。
- 只按约定输入运行，不向识别或适配传递评分资料。引擎与 GPU 重任务由总设计师授权后串行安排。
