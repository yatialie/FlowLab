# FlowLab 上手指南

[安装并识别](#install) · [选素材和看导出](#capture) · [从源码试用动画工作台](#board) · [接入完整桌面](#desktop) · [运行测试](#tests) · [常见问题](#faq)

<a id="install"></a>
## 1. 在 Windows 上完成第一次动捕

Windows 10 / 11 x64，建议至少 8 GB 内存、3.3 GB 可用空间，原片和结果另留空间。使用 CPU 快速动捕无需单独安装 Python、显卡工具、Blender 或 UE。

1. 在 [2026.12.24.2 安装版发布页](https://github.com/yatialie/FlowLab/releases/tag/desktop-v2026.12.24.2) 的 Assets 下载 `FlowLab-Setup-2026.12.24.2-x64.exe` 和 `SHA256SUMS.txt`。安装器未签名。在下载目录打开 PowerShell 对比哈希，值不一致时停止安装。
2. 双击安装器，点 **下载并安装**。首次从 GitHub、PyPI、Google Storage 下载约 760 MB，校验通过的完整文件可复用。[下载清单](Tools/Package/downloads.txt)列出了来源、大小和哈希。
3. 从开始菜单启动 **FlowLab 动捕**，选 **全身**，拖入一段单人站立、转身、挥手的 MP4，点 **开始识别**。等动作预览出现后，用 **← / →** 定位转身前后的帧，检查脚踝、手腕是否跟住人物。
4. 点 **GLB 骨架** 导出。使用 Blender 时，从「文件 → 导入 → glTF 2.0」载入 GLB，播放时间轴查看关节连线。要查缺失帧，选择 **CSV 关节**。要找叠加画面，点 **打开结果目录**。

```powershell
Get-FileHash .\FlowLab-Setup-2026.12.24.2-x64.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

本版安装器 SHA-256 为 `393e470ff441c44b3245ddb8ee60eb5e9737731d896afaba3fa823f32303fcb3`。只适用于上述版本的 EXE。

<a id="capture"></a>
## 2. 按输入选择模式

| 手里的素材 | 操作 | 建议先检查 |
|---|---|---|
| 单人全身视频 | 选「全身」，导入视频 | 头脚完整入镜，先看转身、落脚和手腕遮挡 |
| 真人或游戏手部视频 | 选「手部」，导入视频 | 先拍张手、握拳和侧转，再看交叉时是否左右错分 |
| iPhone 后置 LiDAR | 选「手部」，导入 Stray Scanner 完整 ZIP | 保留原包、相机和深度文件，检查是否有掌部深度采样 |
| 同一次表演的手部双机 | 主片选好后点「添加同一次表演的普通视频」 | 两路开头都拍到几次明显开合，副机从不同角度看到双手，避免镜像 |

建议先用 5–10 秒恒定帧率 H.264 MP4。安装版每段上限 5,400 帧，30 fps 时约 3 分钟，主副输入合计不超过 1 GB。副机校时或匹配不可靠时只用主机。不要拿两次相似表演拼成双机。

| 输出 | 适合做什么 | 读数限制 |
|---|---|---|
| GLB | 检查动作节奏和关节位置 | 线框骨架，缺失时隐藏，未绑定游戏角色 |
| CSV | 按帧、秒、左右手和关节编号筛选 | `source=direct` 表示本帧检出该手或人体，个别点仍可能被遮挡。`missing` 时坐标留空 |
| NPZ | 在 Python 中复查时间、坐标和有效性 | 三维坐标单位为米。全身相对髋部，普通视频手腕深度依赖先验。手机数据可含相机和世界轨迹 |
| 无声 MP4 | 对照原片和骨架覆盖范围 | 预览按标称帧率播放。变帧率输入做定量比较时用导出的时间戳 |

在 CSV 里先筛选某一只手的 `side` 和 `joint`，按 `seconds` 排序。检查 `source`、`depth_sample`、`pair_assisted`，分别判断模型是否检出、是否有掌面深度采样及是否使用副机。缺失位置不要填成原点。深度校核也不能证明每根手指都被直接测得。[导出代码](Tools/Desktop/UI08/exports.py)

安装目录为 `%LOCALAPPDATA%\FlowLabWin`。其中 `Captures` 包含原片副本和结果，`Cache` 保存安装缓存。卸载保留这些目录。备份、分享或清理前请核对文件内容。

<a id="board"></a>
## 3. 从源码独立试用 UI09 看板

用 Git 与带 venv、pip 的 Python 3.10+。以下示例在 Windows PowerShell 执行。已经克隆的用户从仓库根目录执行第三行起的命令。虚拟环境只供看板使用。

```powershell
git clone --branch source-v2026.12.26.1 https://github.com/yatialie/FlowLab.git FlowLab-source
Set-Location FlowLab-source
python -B Project/Tools/check_repo.py
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "Flask>=3.1,<4"
.\.venv\Scripts\python.exe -B -c "from flask import Flask; from Tools.Desktop.UI09 import install; app = Flask('board'); install(app); app.run(host='127.0.0.1', port=5079, debug=False)"
```

终端显示服务已启动后，在本机浏览器打开 [http://127.0.0.1:5079/workflow/](http://127.0.0.1:5079/workflow/)。保留末尾的斜杠。仅用于本机预览。结束时在终端按 **Ctrl+C**。

1. 点 **新建需求**，项目填「动作练习」，场景填「车站」，需求名称填「向同伴告别」。在动作清单中分两行填「转身」「挥手」，点 **创建需求**。
2. 展开需求，打开「挥手」，点 **编辑动作**，填写负责人和下一步。保存后刷新，核对两条动作与修改内容。
3. 可以查看工序、卡点和版本历史。记录保存在当前仓库的 `Results/UI09/state.json`，备用记录为 `state.bak.json`。检出仓库不会获得开发机的任务、素材和验收记录。

独立预览只运行工作台服务。切换动捕模式、返回动捕和启动实际识别需要桌面宿主。没有原片与独立实机等证据时，验收会保持未通过。详见[工作台用法](Project/Next/UI09/README.md)与[接口](Project/Next/UI09/API.md)。

<a id="desktop"></a>
## 4. 在完整开发工作区关联任务

1. 按[环境恢复](Project/VersionControl.md)和[依赖清单](Project/Map.md)准备 FlowHMR-Windows 0.5.1、对应模型及所需模块。部分工具使用固定路径，先核对本机配置。高级手部另需授权手模及 FAH 等资源，UE 回放还需工程内容和构建环境。
2. 从根目录运行 `01_FlowHMR.cmd`。顶部选 **动画工作台**，再从动作详情选择全身、手部或 LiDAR，导入对应原片并完成识别。全身模式可[导入角色](Project/Next/UI05/README.md)。
3. 点 **返回工作台**，在「关联任务」核对任务名称、原片和动作，再确认关联。关联或解绑会触发复验，原任务与导出保留。
4. 打开 **同步审片**，在同一帧查看原片、骨骼和独立 UE 回放。发现问题时记录帧号和原因，退回相应工序。只有必验工序、附加条件、已完成任务和所需证据齐备后，才记录通过。机位或版本数量不会增加验收动作数。

**道具交互实验**另见 [Object01](Project/Next/Object01/README.md)。先了解[双机输入](Project/Next/Object01/Capture/S3.md)、[接管时点](Project/Next/Object01/Capture/Boundary.md)和[握姿导出](Project/Next/Object01/Grip/S4.md)。准备好 UE 5.9、S4Player 和四档 AHP1、CSV 后，使用 [Play.cmd](Project/Next/Object01/UE/S4/Play.cmd) 按 E 拿放，或用 [Replay.cmd](Project/Next/Object01/UE/S4/Replay.cmd) 逐帧查看 F152–153 的撤手。按键模式有落点补偿，比较估计误差请用原时钟回放。

<a id="tests"></a>
## 5. 运行无需原片和模型的检查

继续使用第 3 节的虚拟环境，从仓库根目录运行。Object01 示例依赖版本按本次验证的 Python 3.10 环境列出。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest discover -s Project/Next/UI09/Code -p "test_*.py"
& $py -m pip install numpy==1.26.4 scipy==1.15.3
& $py -B -m unittest discover -s Project/Next/Object01/Capture/Code
& $py -B -m unittest discover -s Project/Next/Object01/QA/Code
```

本次在 Windows 隔离副本使用本机已有的 Flask 3.1.3、NumPy 1.26.4 和 SciPy 1.15.3 执行上述三组测试，分别通过 31、25 和 13 项。另用 Chrome 验证独立看板创建需求、两条动作和刷新重读。测试覆盖本机接口、目录发现、事件判断及评分逻辑。完整识别效果仍需用自己有权使用的素材和独立实机回放核对。构建 Windows 快速安装器请参阅[打包说明](Tools/Package/README.md)，该构建仅包含 UI01–UI08。

<a id="faq"></a>
## 6. 常见问题

| 现象 | 处理方法 |
|---|---|
| 下载源码后没有 EXE | 从第 1 节的发布页下载指定安装器。GitHub 自动打包的源码适合开发。 |
| 安装器下载中断 | 查看报错指向哪个下载源，确认网络、磁盘和系统策略后重试。保留已校验文件可以减少重复下载。 |
| 看不到「动画工作台」 | 确认启动的是完整工作区的 01，或走第 3 节独立预览。安装版的「高级全身工作台」是另一个入口。 |
| 本机网址连不上 | 保持终端运行，核对端口和 `/workflow/` 路径。端口冲突时同步修改命令和网址中的 5079。 |
| Git 检查报错 | 确认使用 Git 克隆并在仓库根目录运行。下载的 Source code ZIP 没有 Git 索引，可以跳过索引检查，直接试用看板。 |
| 无法找到报告、UE 角色或历史视频 | 研究文档记录完整工作区的路径。相关运行结果和授权资源没有打包，源码版可先用第 5 节测试。 |

[返回首页](README.md) · [问题反馈](https://github.com/yatialie/FlowLab/issues) · [许可边界](THIRD_PARTY_NOTICES.md)
