# FlowLab 更新记录

## 2026.12.26.1 · 动画工作台与道具交互源码

[快速上手](QUICKSTART.md) · [本次源码差异](https://github.com/yatialie/FlowLab/compare/desktop-v2026.12.24.2...source-v2026.12.26.1) · [Windows 安装版](https://github.com/yatialie/FlowLab/releases/tag/desktop-v2026.12.24.2)

- **UI09** 在完整桌面顶部接入[动画工作台](Project/Next/UI09/README.md)。可以按项目和场景拆分动作，关联动捕任务，同步审片，记录问题、退回和复验，保留版本历史。提供[独立看板预览](QUICKSTART.md#board)与[接口说明](Project/Next/UI09/API.md)。
- **Object01** 公开[双机识别](Project/Next/Object01/Capture/S3.md)、[接管边界](Project/Next/Object01/Capture/Boundary.md)、[握姿适配](Project/Next/Object01/Grip/S4.md)和 [CupLab UE 交互](Project/Next/Object01/UE/S4/README.md)源码。受控实验仍需圈选杯口，F152–153 撤手偏快，真人和其他道具尚待验证。
- **回归工具** 补齐 [Dual02](Project/Next/D-Evaluation/Dual02/Code/)、[Dual03](Project/Next/D-Evaluation/Dual03/README.md) 与 [Motion Fidelity 01](Project/Next/D-Evaluation/MotionFidelity01/README.md) 的评测实现。桌面双机仍用 UI06、UI07。
- **验证** [69 项单元测试](QUICKSTART.md#tests)通过，独立浏览器验证了需求创建与刷新重读。索引检查覆盖 Object01 采集模块的源码路径、敏感内容以及历史基准。未重跑模型推理、UE 或异机安装。
- **发布范围** 标签为 `source-v2026.12.26.1`。安装包保持 2026.12.24.2。私人任务、录制、模型、运行结果和 UE 内容留在本机。

## 2026.12.24.2 · Windows 在线安装版

- 增加[单文件安装器](Tools/Package/README.md)，按清单下载并校验独立 Windows 运行环境和 CPU 识别模型，安装后可离线完成基础识别。
- 安装版默认打开快速动捕，支持全身、手部、手机 ZIP、双机辅助、骨架叠加、历史回放和 GLB、CSV、NPZ 导出。支持切换至高级全身工作台。
- 支持安装目录独立运行。开发环境继续使用原有手部路径，安装版不包含需要另行准备的高精度资源和 UE 项目。
- [测试记录与限制](Project/Next/UI08/README.md)。

## 2026.12.24.1 · 首次开源

[与上一桌面版比较](https://github.com/yatialie/FlowLab/compare/desktop-v2026.12.22.3...desktop-v2026.12.24.1) · [使用指南](使用与验收.md) · [开发与验证](Project/Next.md)

### 桌面与开发工具

- 保留全身、普通手部、单机 LiDAR 与双机处理。桌面双机继续使用 UI06 和 UI07，动捕算法与上一版一致。
- 统一桌面测试的端口读取，支持通过 `FLOWLAB_CHECK_DIR` 隔离测试输出。UI06 和 UI07 按任务编号复查同名录像，减少打开错误历史结果的情况。
- 整理模块索引，增加本机文档链接检查。源码检查覆盖许可、入口版本和既有基准汇总。

### 个人手模实验 C01 R01

- 公开左右手固定骨长估计、局部指节转轴、接触校正、手指避让及 Manny 骨架适配的[独立研究代码](Project/Next/C-Fingers/C01/R01/Code/)和[复测记录](Project/Next/C-Fingers/C01/R01/README.md)。尚未接入桌面。
- 同一组 675 帧实拍的 UE 回放中，Contour8 手内穿插从 269 帧降至 39 帧。324 个共同手帧的五指平均投影偏差从画宽的 1.9870% 降至 1.9416%，其中 147 个手帧变差。中指、无名指及食指快速动作仍需改进。这是已有研发样本的回归结果，缺少真人三维真值。

### 发布范围

FlowLab 原创部分采用 [MIT](LICENSE)。[第三方组件](THIRD_PARTY_NOTICES.md)保留其原有条款。发布源码、文档、测试工具和选定的匿名汇总。安装环境、权重、授权资产、个人录像与标定档案均需另备。此次没有提供可直接安装的二进制包。

## 2026.12.22.3 · 双机指尖校正

[UI06](Project/Next/UI06/README.md) 支持手机录制包配对普通副机视频、校时和手型融合。[UI07](Project/Next/UI07/README.md) 增加双视角逐指复核、接触约束与回放定位。

## 2026.12.22.1 · 单机 LiDAR

[UI04](Project/Next/UI04/README.md) 接入 Stray Scanner 的画面、深度、内参与位姿，保留普通 RGB 路线。
