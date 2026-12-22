# Head03 · 手机 LiDAR、ARKit 与固定副机

2026-12-22，main 起点 52640ea，在未提交的 Head01、Head02 工作基础上独立开发。未修改原播放器与桌面入口，未上传录像、权重或传感器文件。

[离线审片](../../../../../Deliveries/NightShift-Head03/Review.html) · [技术报告](../../../../../Deliveries/NightShift-Head03/Report.md) · [轨迹包](../../../../../Deliveries/NightShift-Head03/HandTracks.zip) · [墙码](../../../../../Deliveries/NightShift-Head03/Wall-A4.pdf) · [UE 工程](../../../../../Hands/LensLab_Head03/Stage/NightShift.uproject)

## 范围与证据

主机模拟后置 RGB、场景深度与已融合的位姿，副机固定，墙码 31–34。360 帧中单帧墙码 276 帧定位，结合模拟位姿及两页联合纠偏后 360 帧定位。三动作指尖相对同侧腕部误差小于 20 mm 的命中为主机 1,558、双机墙码 2,216、加位姿 2,385、再加全关节深度 2,289，分母 3,600。保留所有方案。UE 代理不是实测手机精度。

两段真人单摄样本均从原 ZIP 恢复了被编辑列表隐藏的首帧。415 / 1,182 帧，主轨迹 261 / 1,172 帧。第一条转向他人，第二条边缘缺口保留。第二条前 400 帧的 390 个共同有效帧，掌部在世界坐标中的中位波动为 RGB 加位姿 7.46 mm，R3 3.83 mm。R2 静止段更低，但发生 56.6 mm 帧间突变。R3 保留指形并减少深度失效时的突变，持物腕误差仍可能上升。两段已参与调试，不能视作独立真值。无同步副机实录。

## 只读复核与单独导入

完整本机 C:\FlowLab 工作区、UE 5.9 编译模块和模型就绪时可运行。用项目 Python，导入新的英文编号，避免共用旧输出。实拍和输出只存本机，勿提交整份数据。

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$code = '.\Project\Next\D-Evaluation\Dual03\Head03\Code'
& $py -B .\Project\Tools\baseline.py
& $py -B "$code\verify.py"
& $py -B "$code\import_take.py" --help
```

新 ZIP 使用 import_take.py 后跟 ZIP 路径和新编号。默认筛选起始近景主手、估计相机与世界坐标、输出 Cases 下的 tracked.csv 和 tracked.npz。可选 --ue 生成逐样本 UE 回放，可选 --wall 在该机连续看到两张指定墙码时附加墙面坐标。两个原始实拍包没有墙码，未验证实拍墙码支路。尚未实现自动导入任意副机与真实漂移校正。脚本按离线短片设计，依赖项目现有本机环境，建议新片先核实焦距、时间戳、景深、朝向和主体。技术报告里的静止窗口只用于这次指定样本的评分。

## 执行与复现

1. 工程目录 Hands/LensLab_Head03，交付目录 Deliveries/NightShift-Head03。复制 Head02 的 Source、Content、uproject、去凭据的 DefaultEngine.ini、编辑器构建脚本和 QA 的中性手模及长度。stage.py 派生独立模块，Scripts/editor.ps1 编译。shoot.py 重拍换弹及 gesture.py 的空手动作。游戏摄像机读取 512 × 384 轴向表面深度。simulate.py 降采样、叠加噪声并单独模拟跟踪坐标。零时移时 RGB 边缘与前景深度边缘近邻重合约 95%–100%，高于前后偏移一帧。
2. wall.py、anchors.py 用实际 RGB 码角点确定副机到墙的固定变换和主机跟踪原点到墙的配准。judge.py 单独读取真值。全局固定配准在手枪段偏差较高，另保留双页支持的时间局部纠偏。未把参考骨骼交给求解器。
3. prepare.py 复制并派生独立观测及 240 步求解器。observe.py 正逆向 FAH，输入标定记录在 Inputs。stray.py 从 ZIP 读取深度、置信图、位姿、内参和 IMU。实际设备两片的解码与首帧恢复在检测前完成，临时顺序视频与原始逐帧像素对照最大差 0。反向随机跳转出现错帧，改用 reverse.py 顺序缓存。手机姿态来自应用记录的相机到世界四元数，IMU 仅做独立数据一致性检查。
4. solve.py 生成六方案并锁定，play.py 回放，hand_score.py 使用 UE 骨骼实际回读。第一次简报采用预检，最终技术报告按全部回读。实际设备依序执行 palm.py、quality.py、stabilize.py、crosscheck.py。主体筛选、中位动态深度平移、时间窗和闭手降权均不按素材帧号调整。realplay.py 和 export_ue.py 在 1,597 帧上分别核对单机、R2 与 R3，UE 时间为样本索引，导出片按原传感器时间映射到 60 / 30 Hz。
5. films.py 生成两份实拍和全传感器四格片，posefilm.py 生成墙码与位姿对照。第一次压缩深度色图缩图复核超界，统一视频矩阵与解码器并提高码率后重新验证。paper.py 使用项目 Python 导出位码，文档环境 ReportLab 生成原尺寸 PDF，Poppler 重渲染后验证。publish.py 生成报告与轨迹包，check.cjs 和 verify.py 做浏览器、帧数、坐标与文件复查。串行 GPU 采集、手检测及 UE 回放约二十多分钟，另有 CPU 处理和审片。所有命令结束后无待接管重任务。
