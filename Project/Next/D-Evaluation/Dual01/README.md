# Dual01 · 第一人称与右前方双机对照

2026-12-21 · 已完成两组 UE 5.9 换弹、三套还原、同骨架回读、同步视频及本地审片。实验独立存放，未合并到 AutoHands8、Dev_A01 或 LensLab。

[结果与限制](../../../../Deliveries/NightShift-Dual01/Report.md)　[逐帧审片](../../../../Deliveries/NightShift-Dual01/Review.html)　[实验代码](../../../../Hands/LensLab_Dual01/Scripts/)　[本机 UE](../../../../Hands/LensLab_Dual01/Stage/NightShift.uproject)

## 受控比较

主机使用封存的 Rifle110、Pistol110，原始 8.2 结果在独立工程重播后与封存读回二进制一致。副机在主机右侧 50 cm、前方 100 cm 回看光轴前方 50 cm 处。两个动作先前已用于研发和遮挡分析。保持 110°、60 Hz、3840 × 2160，检测长边 1920。两次拍摄逐帧核验 89 根骨骼。算法只使用两段对应的 RGB 观测、相机参数与静态骨架。固定模型与新求解器分别进行 A、A+B 配对，不能把新算法带来的全部改善归功于新机位。

| 指标 | 原 8.2 | 新 A | 新 A+B |
|---|---:|---:|---:|
| 全片 2,520 指尖 | 32.6% | 40.2% | 62.0% |
| A 受道具遮挡 930 指尖 | 14.4% | 15.9% | 47.4% |
| 三组共有 473 手帧的腕误差中位数 | 76.1 mm | 25.6 mm | 9.7 mm |
| 同批屈伸平均绝对误差 | 14.13° | 16.48° | 16.16° |

双机 464 个手帧有两路候选、9 个仅主机、31 个仅副机。新 A 为当帧 473、推算 17、缺失 14。双机 504 个都有候选，不代表所有手指均可见。主要失败点是步枪右食指 0/132、左手出画时主机仍产生候选、个别手枪回落帧退步。先做自动边界置信判断，继续检验手指接触，再引入未见过的非 VR 动作。保留本次锁定结果。

## 工作目录与复核

以 C:\FlowLab 为根。独立目录 Hands\LensLab_Dual01 下的 Stage 是从原场景复制后单独编译的工程。WatchMode.cpp 新增 ViewModeId=4，录制记录实际相机变换。Inputs、Jobs、Tracks、Render、Logs、QA 均在该目录。正式数据只读引用。输出在 Deliveries\NightShift-Dual01。初次编译的 PowerShell 相对日志路径失效，首次构建进程正常完成，重试遇到并发锁。Logs/build-success.txt 为成功构建的关键记录。录制日志中有模板空输入控制器的提示，两次渲染和两条正常播放均已检查。

[基准](../../../Baseline/v82.json) 与 [实验锁](../../../../Deliveries/NightShift-Dual01/Checks/lock.json) 记录输入、源码和参数摘要。以下命令核验 8.2 和本次结果，后者更新本实验的 release.json 核验时间。

```powershell
.\FlowHMR\runtime\python.exe -B .\Project\Tools\baseline.py
.\FlowHMR\runtime\python.exe -B .\Hands\LensLab_Dual01\Scripts\verify.py
```

### 本次执行顺序

- editor.ps1 使用 UE 5.9 本机工具链生成实验模块。dual.py both 校验旧 A 并采集 B，复制哈希匹配的 A 正向和逆向原始检测。副机单独计算这两次检测。两路均未使用原动作作为手部检测输入。
- evidence.py 生成射线、图像颜色与方向一致性权重。recover.py 在同一求解器内分别使用 A 和 A+B。bind.py 把腕部、掌面、指向重定向到中性骨架，写入 lock.json。8.2 前臂方向只用于显示。
- play.py 用 UE 的 -game -ReviewFrames 参数分别录制六段还原，回读位置与旋转。score.py 和 audit_rays.py 在锁定后读取参考骨骼和遮挡几何，另行评分。film.py Compare Grip 编码并逐帧核对两部影片，review.py 生成本地审片页和启动脚本。check.cjs 通过本机 Chrome 离线测试。realtime.py 用正常游戏时钟单独播放两个双机轨迹。verify.py 检查成片、读回和表格。
- 如继续算法研发，另建独立编号并更新 dual.py、复核脚本、静态页面引用的实验目录。当前锁定目录存有求解和画面缓存，重跑新算法时不可共用。未启动后台常驻进程。
