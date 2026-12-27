# FlowLab · 从视频到动作

FlowLab 在 Windows 本机处理全身和手部视频。可以用 CPU 从一段普通视频导出关节动画，也可以在完整开发环境里把动作转到 Blender 或 Unreal Engine，逐帧对照原片与实机回放。

**[下载 Windows x64 安装器](https://github.com/yatialie/FlowLab/releases/download/desktop-v2026.12.24.2/FlowLab-Setup-2026.12.24.2-x64.exe)**　·　[安装与校验](QUICKSTART.md#install)　·　[试用新版工作台](QUICKSTART.md#board)　·　[版本记录](CHANGELOG.md)　·　[MIT 许可](LICENSE)

| 想做什么 | 选择哪个版本 | 能拿到什么 |
|---|---|---|
| 用自己的视频试一次动捕 | [Windows 10 / 11 x64 · 2026.12.24.2](https://github.com/yatialie/FlowLab/releases/tag/desktop-v2026.12.24.2) | CPU 识别、逐帧预览、GLB 骨架、CSV 关节、NPZ 数据和叠加视频 |
| 试用新看板、开发或跑测试 | [源码 · 2026.12.26.1](https://github.com/yatialie/FlowLab/tree/source-v2026.12.26.1) | UI09 需求、任务关联、版本复验、同步审片，以及 Object01 和机位评测代码 |
| 做角色重定向、精细手部或 UE 回放 | [完整工作区部署](Project/VersionControl.md) | 在源码基础上另备运行环境、模型、骨架和工程资源，按模块启用 |

**这次更新发布源码。** Windows 安装版保持原版本，包含 UI08 快速动捕。UI09 还没有随安装器分发。GitHub 的 Source code 压缩包不含可直接运行的桌面程序。

## 第一次识别

1. 下载并[核对安装器](QUICKSTART.md#install)。首次联网下载约 760 MB，建议至少预留 3.3 GB。快速动捕可在安装完成后离线使用，无需预装 Python、CUDA、Blender 或 UE。
2. 打开 **FlowLab 动捕**。先试一段 5–10 秒、光线稳定的单人 MP4。选 **全身** 时让脚留在画面里，选 **手部** 时让手指缓慢张开再握拳。
3. 点 **开始识别**，用左右箭头检查遮挡、快速转身或手指交叉时的关节点。点 **GLB 骨架** 导出线框动画，或用 **打开结果目录** 找叠加视频。
4. 如果有 iPhone 后置 LiDAR 录制，切到手部，选 Stray Scanner 完整 ZIP。同次表演的普通副机视频可选。详见[拍摄、导出和排错](QUICKSTART.md#capture)。

普通视频的三维位置来自估计。关节检出、深度可用和动作验收是三件不同的事。快速模式的 GLB 只包含骨架演示，给游戏角色使用还需要绑定或重定向。

## 新版源码有什么

- **[UI09 动画工作台](Project/Next/UI09/README.md)**　把场景需求拆成动作，手动关联已有任务，按帧核对原片、骨骼和 UE 实机。退回时可以记录问题，恢复旧版会保留历史。只装 Flask 也能[试用看板](QUICKSTART.md#board)。
- **[Object01 道具交互](Project/Next/Object01/README.md)**　从两路标定画面估计杯子与右手运动，分开处理握稳、程序接管、落桌和松手。S4 在同一段 UE 程序表演上比较四种杯径与位置组合。首帧需要圈选杯口，握姿受几何约束，撤手偏快仍待改进。
- **[多机位评测](Project/Next/D-Evaluation/Dual03/README.md)**　补充[机位选择](Project/Next/D-Evaluation/Dual02/README.md)、相机定位、深度与失败回退的脚本及 UE 工程源码。[Motion Fidelity 对照工具](Project/Next/D-Evaluation/MotionFidelity01/README.md)用于历史案例回归。原片、私人任务和旧工程需另备。

## 获取源码

使用 Git 和 Python 3.10 或更高版本，在空闲目录打开 PowerShell。以下命令固定到本次发布。跟进开发进度可省略 `--branch source-v2026.12.26.1`。

```powershell
git clone --branch source-v2026.12.26.1 https://github.com/yatialie/FlowLab.git FlowLab-source
Set-Location FlowLab-source
python -B Project/Tools/check_repo.py
```

看到 `PASS` 表示 Git 索引中的文件、计划链接和封存基准摘要通过检查。下一步可[独立预览看板或跑单元测试](QUICKSTART.md#board)。完整桌面要先补齐[依赖](Project/Map.md)，再运行 [01_FlowHMR.cmd](01_FlowHMR.cmd)。

## 开发导航

| 模块 | 代码与使用说明 |
|---|---|
| 安装版和导出 | [安装器构建](Tools/Package/README.md) · [CPU 识别](Tools/Desktop/UI08/worker.py) · [导出实现](Tools/Desktop/UI08/exports.py) |
| 动画工作台 | [界面与后端](Tools/Desktop/UI09/) · [本机接口](Project/Next/UI09/API.md) · [证据目录](Project/Next/UI09/Catalog.md) |
| 全身与自定义角色 | [角色导入](Project/Next/UI05/README.md) · [Blender 与 UE](Project/Next/UI02/README.md) · [防滑](Project/Next/UI03/README.md) |
| 手部与双机 | [单机 LiDAR](Project/Next/UI04/README.md) · [校时与融合](Project/Next/UI06/README.md) · [指尖约束](Project/Next/UI07/README.md) · [C01 独立研究](Project/Next/C-Fingers/C01/R01/README.md) |
| 开发与验证 | [桌面操作](使用与验收.md) · [模块与测试](Project/Next.md) · [研发记录](项目开发总计划书.md) · [开发约定](AGENTS.md) |

## 许可与数据

FlowLab 自有代码和文档采用 [MIT](LICENSE)。FlowHMR 相关文件保留 [Apache-2.0](FlowHMR/LICENSE)，其余组件和资产见[第三方说明](THIRD_PARTY_NOTICES.md)。模型权重、个人录像、角色、UE Content 和运行结果不随本次源码分发。历史文档中的本机路径用于定位开发资料。

反馈问题时请注明源码标签或安装版号、操作系统、输入类型、复现步骤、预期及实际结果。请先隐去用户名、任务编号和凭据，避免附上私人录制与未获授权的模型。

## 未发布研发交接

[Interaction01 技术快照](Project/Next/Interaction01/CHECKPOINT.md) 记录通用交互原型、失败边界和候选路线。需要完整开发环境；不属于快速安装版新增功能。
