# FlowLab Windows 在线安装版

[下载安装器 · Windows x64](https://github.com/yatialie/FlowLab/releases/download/desktop-v2026.12.24.2/FlowLab-Setup-2026.12.24.2-x64.exe) · [SHA-256](https://github.com/yatialie/FlowLab/releases/download/desktop-v2026.12.24.2/SHA256SUMS.txt) · [开源许可](../../LICENSE)

## 安装与使用

1. 在 Windows 10 / 11 x64 上下载并双击安装器，点击「下载并安装」。建议使用保持更新的 Windows、至少 8 GB 内存并留出 3.3 GB 可用空间，录制和输出需另留空间。此版没有代码签名。请核对发布来源与校验值，遵守本机安全策略。
2. 首次安装从 GitHub、PyPI 和 Google Storage 自动下载约 760 MB。使用系统自带的 curl、.NET Framework 和 Windows PowerShell。安装器验证文件长度和 SHA-256，解包独立 Python 环境并试运行两个 CPU 识别器。系统缺少 WebView2 或 VC++ 运行库时会尝试安装上游包所附组件，可能出现权限提示。下载失败可重试，已校验的完整文件会复用。
3. 从桌面或开始菜单打开「FlowLab 动捕」。选择手部或全身模式，导入视频，点击「开始识别」。等待完成后可回放、逐帧查看、导出 GLB 骨架动画、CSV 或 NPZ。点击「打开结果目录」还可获得带骨架叠加的无声 MP4。
4. 手机手部可直接选 Stray Scanner 的完整 ZIP。副机可选同一次表演的普通视频。建议开头连续做几种开合动作，两手都留在画面里。同步或手型证据不足时只使用主机。每段最多 5400 帧，主副输入合计不超过 1 GB，优先使用恒定帧率的 H.264 MP4。原始导出使用采样时间，预览按视频标称帧率播放。
5. 安装目录为 `%LOCALAPPDATA%\FlowLabWin`。其中 `Cache` 保存下载文件，`Captures` 保存快速动捕原片副本与结果。请在不需要时自行清理个人资料。通过 Windows「已安装的应用」卸载，保留结果、缓存和卸载器。

## 功能范围

- 快速动捕可离线处理视频，不需要开发环境、显卡、Python 安装或命令行。使用 MediaPipe 图像模式逐帧识别，单人全身 33 点、左右手各 21 点。CSV 中的 direct 表示本帧模型检出该手或人体，逐点仍可能受遮挡，缺失标为 missing。左右手根据模型标签分配，镜像、多人和快速交叉时可能错分。
- 全身坐标相对髋部，普通视频的手腕位置按掌长先验估算。手机 ZIP 通过置信图与掌面深度校核整手距离，证据不足的帧回到视觉估计。NPZ 另存相机位姿和世界轨迹，坐标单位米，不能当作真实量测精度。
- 双机辅助复用 UI06 的校时与匹配，辅以两手一致性检查。只在方向一致时融合局部指节方向，不用副机虚构主机缺失的手。GLB 为关节平移驱动的线框骨架，缺失帧隐藏，未绑定游戏人物。
- 右上角可进入 FlowHMR 高级全身工作台，完整生成仍需其推理环境和授权模型。开发环境中的 FAH、MANO、UI07 高精度接触求解、C01 个人档案、Blender 及一键 UE 工程没有打入本版。已有开发工作区和 01 启动入口保持原流程。

## 下载来源与许可

[完整下载清单](downloads.txt) 固定各项 URL、字节数和 SHA-256。安装时用户电脑从原始来源取得组件，FlowLab 的 MIT 许可只适用于 FlowLab 自有部分。输入视频不发送到推理服务。

- [FlowHMR-Windows 0.5.1](https://github.com/xiaoerofficial021-collab/FlowHMR-Windows/releases/tag/windows-v0.5.1) 提供独立 CPython、界面及视频工具。见[上游许可](../../FlowHMR/LICENSE)和[第三方声明](../../FlowHMR/THIRD_PARTY_NOTICES.md)。
- [MediaPipe](https://pypi.org/project/mediapipe/0.10.21/)、[protobuf](https://pypi.org/project/protobuf/4.25.8/)、[absl-py](https://pypi.org/project/absl-py/2.3.1/)、[flatbuffers](https://pypi.org/project/flatbuffers/25.2.10/) 和 [sounddevice](https://pypi.org/project/sounddevice/0.5.2/) 来自 PyPI，安装目录 Quick 保留各包许可。
- Google [手部关键点](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)与[人体关键点](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker)模型按其原始条款使用，未重新上传到本项目。

## 从源码构建

Windows 下需 Python 3.10+ 和系统 .NET Framework 4.x C# 编译器。在项目根目录运行 `python -B Tools/Package/build.py Build01`，选择未占用的构建名称，生成物在 `Results/Package01/Build01/`。安装器只嵌入允许列表指定的桌面源码、启动器、下载清单和许可说明。构建不读取开发机上的录制、推理权重或本机任务。

隔离验证可用安装器参数 `--verify-install <新目录> <缓存目录>`，该模式跳过快捷方式、注册表、先决组件安装与自动启动。运行已安装的 FlowLab.exe 后，使用 `node Tools/Package/check.cjs <验证目录> <端口>` 测试。验证目录需有可用的 body/input.mp4，并预装 Chrome 与 Playwright Core。
