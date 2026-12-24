# FlowLab · 视频动捕与第一人称手部动画

FlowLab 是一套 Windows 本地动捕工作流，可将普通视频、iPhone LiDAR 录制包或同一次表演的双机录像转换为可编辑的 Blender、FBX 和 Unreal Engine 动画。

**[下载 Windows x64 安装器](https://github.com/yatialie/FlowLab/releases/download/desktop-v2026.12.24.2/FlowLab-Setup-2026.12.24.2-x64.exe)**　·　[安装说明](Tools/Package/README.md)　·　[发布页与校验值](https://github.com/yatialie/FlowLab/releases/tag/desktop-v2026.12.24.2)

安装器会联网获取约 760 MB 的官方运行库和模型。快速动捕无需预装 Python、CUDA、Blender 或 UE，支持全身、手部、Stray Scanner ZIP、普通副机辅助以及 GLB、CSV、NPZ 导出。高级全身识别需要额外模型。开发机的 FAH、UI07 高精度接触和 UE 工程不随安装版提供。

**2026.12.24.2 · Windows 在线安装版**　[更新记录](CHANGELOG.md) · [使用指南](使用与验收.md) · [模块索引](Project/Next.md) · [总计划](项目开发总计划书.md) · [开发约定](AGENTS.md)

本仓库提供源码、文档和测试工具。完整开发环境的桌面双机使用 [UI06](Project/Next/UI06/README.md) 和 [UI07](Project/Next/UI07/README.md)。[个人手模 C01](Project/Next/C-Fingers/C01/R01/README.md) 在独立实验目录中，尚未集成到桌面。

## 获取和检查源码

已安装 Git 和 Python 3.10 或更高版本时，在空闲目录运行以下命令即可检查源码清单、版本和封存基准摘要。该检查不需要 GPU 或模型。

```powershell
git clone https://github.com/yatialie/FlowLab.git FlowLab-source
Set-Location FlowLab-source
python -B Project/Tools/check_repo.py
```

**运行完整桌面还需另备依赖。** 请先阅读[环境恢复说明](Project/VersionControl.md)和[目录与依赖](Project/Map.md)。仓库未打包 FlowHMR-Windows 运行库、模型权重、授权骨架与手模、UE 内容、个人数据或安装包。部分脚本使用固定路径，请先核对本地目录。下文的审片视频和历史输出仅在完整工作区可用。

## 许可

FlowLab 自有代码和文档使用 [MIT 许可证](LICENSE)。FlowHMR 保留 [Apache-2.0](FlowHMR/LICENSE)，其他组件见[第三方说明](THIRD_PARTY_NOTICES.md)。

## 完整开发工作区 · 2026.12.24.2

双击桌面 **FlowLab** 或运行 [01_FlowHMR.cmd](01_FlowHMR.cmd)。[开始试用](使用与验收.md) · [单机 LiDAR](Project/Next/UI04/README.md) · [双机识别](Project/Next/UI06/README.md) · [恢复本机快捷方式](Tools/CreateShortcut.ps1)

| 录制内容 | 工作台入口 | 主要输出 |
|---|---|---|
| 单人全身视频 | 全身动捕 | 3D 预览、Blender、Manny 动画 |
| 真人或游戏的普通手部视频 | 手部动捕，选择真人、近景或标准游戏 | 手模、跟踪时间轴、FBX |
| LiDAR + 普通副机 | LiDAR → 导入 ZIP → 添加副机视频 → 开始双机识别 | [UI07 测试记录](Project/Next/UI07/README.md) |
| iPhone 后置 LiDAR | LiDAR，直接导入 Stray Scanner 分享的完整 ZIP | 深度图、相机与世界坐标轨迹、可编辑手模和 UE 动画 |

双机完成后可用「下一段指尖接触」定位候选，导出 Fingertips.csv 查看两路证据。历史结果保留原算法版本，请重新双机识别以应用新约束。每次识别单独保存。普通视频不带实测深度。双机试用支持同一次表演的 LiDAR 与普通视频。GitHub 发布源码与文档，完整本机环境需另备运行库、模型与 UE 资源。

<details>
<summary>完整本机工作区的审片、历史入口与目录</summary>

[本机首页](Project.html) · [案例与版本](Project/Cases.md) · [全部文件清单](Project/Inventory/files.csv) · [整理记录](Project/Handoff.md)

## 研究与本机审片

[个人手模 C01 R01](Project/Next/C-Fingers/C01/R01/README.md) 已用一组双机实拍做过独立复测。桌面仍使用 UI07，个人档案尚未接入。右手比例和其他动作需要独立校核。

[Head03 手机实录与 UE 双机模拟](Deliveries/NightShift-Head03/Review.html) 已接入真实 Stray Scanner 数据。[实验交接](Project/Next/D-Evaluation/Dual03/Head03/README.md)。两段真人只有主机，已用 UI04 在桌面复测。

[Head02 无标记双视频研究](Deliveries/NightShift-Head02/Review.html) 测了共同背景、弱光、空房、不同焦距与转头。相对追踪有条件可行，纯视频尺度不可靠，保留单机入口。[技术报告](Project/Next/D-Evaluation/Dual03/Head02/Report.md)

[Head01 头戴主机动态标定](Deliveries/NightShift-Head01/Review.html) 已完成 480 帧独立 UE 研究，附空间标定演示与 4K 手部回放。[记录与复测](Project/Next/D-Evaluation/Dual03/Head01/README.md)。未改动桌面与单片入口。

[Dual02 / Dual03 R01 图文报告和四格片](Deliveries/NightShift-Dual02/Review.html) 为 UE 受控研究，比较 3 个副机位置和 7 个固定位置的码板标定。真人双机桌面功能见 [UI06](Project/Next/UI06/README.md) 和 [UI07](Project/Next/UI07/README.md)。

## 研发资料

按问题查 [模块与测试](Project/Next.md) 或 [案例索引](Project/Cases.md)。本机保留 8.2 [源码快照](Project/Baseline/AutoHands82-source.zip) 和 [核验清单](Project/Baseline/v82.json)。

GitHub 公开仓库保存源码、计划、评分程序及精选报告。视频、工程内容、快照包和文件清单需要完整本机工作区。仅克隆源码可运行 `python -B Project/Tools/check_repo.py` 检查暂存区中的代码清单和关键统计。

## 启动与审片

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

[GitHub 公开仓库](https://github.com/yatialie/FlowLab) 的默认分支为 `main`。Git 仅跟踪选定文件。工程中有授权模型、游戏录像、UE 模板和本机配置，整体目录只适合本机使用。文件索引可用 [RefreshInventory.cmd](Project/RefreshInventory.cmd) 重新生成。

</details>
