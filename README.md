# FlowLab  ·  视频动捕与第一人称手部动画

**新会话先读 [《FlowLab 项目开发总计划书》](项目开发总计划书.md)**。从第 1 节确认当前优先级，第 4 节确认版本顺序，第 6 节确认怎么验收。参见 [版本管理与本机恢复](Project/VersionControl.md)。

当前 Codex 项目根目录是 **`C:\FlowLab`**。原程序、代码、模型、UE 工程、输入、测试结果和历史交付都在这个目录下。已有程序依赖当前目录关系，整套项目按本机工作区使用。

[本机项目首页](Project.html)　·　[研发交接](AGENTS.md)　·　[案例与版本](Project/Cases.md)　·　[目录与依赖](Project/Map.md)　·　[全部文件清单](Project/Inventory/files.csv)　·　[整理记录](Project/Handoff.md)

## 当前桌面版 · 2026.12.22.3

双击桌面 **FlowLab** 或运行 [01_FlowHMR.cmd](01_FlowHMR.cmd)。[开始试用](使用与验收.md) · [UI04 验收记录](Project/Next/UI04/README.md) · [恢复本机快捷方式](Tools/CreateShortcut.ps1)

| 录制内容 | 工作台入口 | 主要输出 |
|---|---|---|
| 单人全身视频 | 全身动捕 | 3D 预览、Blender、Manny 动画 |
| 真人或游戏的普通手部视频 | 手部动捕，选择真人、近景或标准游戏 | 手模、跟踪时间轴、FBX |
| LiDAR + 普通副机 | LiDAR → 导入 ZIP → 添加副机视频 → 开始双机识别 | [指尖优化前后对比](Deliveries/FlowLab-UI07/Review.html) · [UI07 测试记录](Project/Next/UI07/README.md) |
| iPhone 后置 LiDAR | LiDAR，直接导入 Stray Scanner 分享的完整 ZIP | 深度图、相机与世界坐标轨迹、可编辑手模和 UE 动画 |

双机完成后可用「下一段指尖接触」定位候选，导出 Fingertips.csv 查看两路证据。历史结果保留原算法版本，请重新双机识别以应用新约束。每次识别单独保存。普通视频不带实测深度。双机试用支持同一次表演的 LiDAR 与普通视频。GitHub 发布源码与文档，完整本机环境需另备运行库、模型与 UE 资源。

## 既有研究与本机审片

[Head03 手机实录与 UE 双机模拟](Deliveries/NightShift-Head03/Review.html) 已接入真实 Stray Scanner 数据。[实验交接](Project/Next/D-Evaluation/Dual03/Head03/README.md)。两段真人只有主机，已用 UI04 在桌面复测。

[Head02 无标记双视频研究](Deliveries/NightShift-Head02/Review.html) 测了共同背景、弱光、空房、不同焦距与转头。相对追踪有条件可行，纯视频尺度不可靠，保留单机入口。[技术报告](Project/Next/D-Evaluation/Dual03/Head02/Report.md)

[Head01 头戴主机动态标定](Deliveries/NightShift-Head01/Review.html) 已完成 480 帧独立 UE 研究，附空间标定演示与 4K 手部回放。[记录与复测](Project/Next/D-Evaluation/Dual03/Head01/README.md)。未改动桌面与单片入口。

[Dual02 / Dual03 R01 图文报告和四格片](Deliveries/NightShift-Dual02/Review.html) 已完成 3 个副机位置的 UE 换弹对照与 7 个固定位置的码板标定研究。[后续 Dual03](Project/Next/D-Evaluation/Dual03/README.md) 优先复验左前与右前、校时及坏片回退。真人未验证，桌面仍使用单片输入。

## 从哪里看最新进度

[桌面工作台](Project/Next/UI01/README.md) · [一键生成 UE 动画](Project/Next/UI02/README.md) · [Blender 防滑](Project/Next/UI03/README.md) · [20 条动作评分](Project/Next/D-Evaluation/Game01/Report/Report.md) · [双机位实验](Deliveries/NightShift-Dual01/Report.md)

GitHub 私有仓库保存源码、计划、评分程序及精选报告。以下视频、工程内容、快照包、快捷方式和文件清单需要完整本机工作区。仅克隆源码可运行 `python -B Project/Tools/check_repo.py` 检查代码清单和关键统计。

## 新会话接手

1. [阶段总结与实测基准](Project/Summary.md)　·　[历史清理记录](Project/Cleanup.md)
2. [下一阶段分工与开场任务](Project/Next.md)　·　[单次实验记录模板](Project/Next/Template.md)
3. [双机选位任务单](Project/Next/D-Evaluation/Dual02/README.md)　·　[A 单机兼容](Project/Next/A-Occlusion/README.md)　·　[B 手腕深度](Project/Next/B-Depth/README.md)　·　[C 手指与接触](Project/Next/C-Fingers/README.md)　·　[D 评测验收](Project/Next/D-Evaluation/README.md)

[8.2 本机代码快照](Project/Baseline/AutoHands82-source.zip) 与[核验清单](Project/Baseline/v82.json)已保存。[Hands/Dev_A01](Hands/Dev_A01/) 是单机维护副本。双机另建独立目录。基准算法和旧交付保留原位。

## 从这里开始

| 目的 | 启动或查看 | 说明 |
|---|---|---|
| 统一桌面 · 推荐 | [01_FlowHMR.cmd](01_FlowHMR.cmd) | 全身、手部、LiDAR 切换，一键生成 Manny 动画、FBX 与回放。全身默认经 Blender 防滑 |
| 全身自定义角色 | [角色导入与测试](Project/Next/UI05/README.md) | 左侧「导入角色模型」或「角色库」→「应用角色」。通过「导出动作」保存，顶部一键 UE 仍用 Manny |
| 给普通第一人称游戏录像做动捕 | [07_AutoHands82.cmd](07_AutoHands82.cmd) | 8.2 近景预览版。选择视频或把视频拖到脚本上 |
| 使用带选项的桌面窗口 | [06_AutoHands81.cmd](06_AutoHands81.cmd) | 8.1。可选普通游戏、真人实录、导出设置 |
| 对照原骨骼与反推结果 | [换弹审片](Deliveries/NightShift-FOV/Review.html) | LensLab。切换视野时保留当前帧，K 叠加关节 |
| 看普通游戏实测 | [逃生审片](Deliveries/NightShift-Outlast/Review.html) | 可按动作定位、循环与慢放 |
| 全身历史样例 | [使用与验收](使用与验收.md) | 深蹲、舞步和发球的旧版验证 |

原来的 [05_AutoHands.cmd](05_AutoHands.cmd) 仍启动第 7 版。旧版交付文档中关于默认入口的说明以这里为准。新增入口不覆盖旧程序。

## 当前进度

- [Game01 R01](Project/Next/D-Evaluation/Game01/README.md) 完成 16 条全身与 4 条第一人称测试，分开计算全身关节与手指误差。[本机逐帧审片](Project/Next/D-Evaluation/Game01/Report/Review.html)
- [Dual01](Project/Next/D-Evaluation/Dual01/README.md) 只在两条 UE 换弹上验证了增加机位的收益，未接入 01 桌面。
- [AutoHands 8.2](Hands/AutoHands8/Tools/near_game82.py) 从单机位 RGB 自动识别玩家手臂，导出 .blend、FBX、UE 骨骼流及对比视频。新任务保存在 [UserRuns](Hands/AutoHands8/UserRuns/)。
- [LensLab](Hands/LensLab/) 已用两条 UE 模板换弹动作验证 90°、110°、130° 和 110° 隐藏道具对照。对同一批原动作评分。[测试报告](Deliveries/NightShift-FOV/Report.md)　·　[21 秒游戏视角](Deliveries/NightShift-FOV/Clips/GameView.mp4)　·　[遮挡实验](Deliveries/NightShift-FOV/Clips/ItemTest.mp4)
- [《逃生：试炼》](Deliveries/NightShift-Outlast/实测说明.md) 完成 3 分 30 秒单机位实测。[43 秒摘录](Deliveries/NightShift-Outlast/Clips/Outlast-43s.mp4)　·　[完整对比](Deliveries/NightShift-Outlast/Clips/Courtyard-Compare.mp4)
- 《战地 1》完成 7 分钟求解，已核实的[同步预览](Deliveries/NightShift-08/Preview/Campaign-Compare-160s.mp4)为 160 秒。暂停后的 .tmp.mp4 已清理，保留原始片段、完整解算及已核实的预览。

## 文件组织

| 位置 | 内容 |
|---|---|
| [Hands/AutoHands8](Hands/AutoHands8/) | 8.2 基准和 8.1 桌面版、手模、模型校准、独立 UE 播放器和测试数据 |
| [Hands/LensLab](Hands/LensLab/) | 单机位视野与遮挡实验，独立 UE 工程与逐帧评分 |
| [Deliveries](Deliveries/) | 历代交付目录及早期调研资料，原名保留 |
| [FlowHMR](FlowHMR/) · [Official](Official/) · [UE](UE/) | 全身动捕、Blender 和 UE 流程 |
| [Project](Project/) | 导航、交接、目录清单、校验记录和清单刷新工具 |
| [Archive](Archive/) | 初次部署的工作记录与早期素材，不参与当前默认启动 |

## 本机管理

打开 [00_Project.cmd](00_Project.cmd) 可离线查看首页。目录较大，直接打开现有根目录即可。只有应用运行库、模型和测试数据已在本机就位时，当前脚本才能完整复现。UE 5.9、Blender、FFmpeg 等外部依赖见[本机环境](Project/Map.md)。

[GitHub 私有仓库](https://github.com/yatialie/FlowLab) 的默认分支为 `main`。Git 仅跟踪选定文件。工程中有授权模型、游戏录像、UE 模板和本机配置，整体目录只适合本机使用。文件索引可用 [RefreshInventory.cmd](Project/RefreshInventory.cmd) 重新生成。
