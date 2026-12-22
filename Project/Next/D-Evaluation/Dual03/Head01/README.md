# Head01 · 头戴移动主机与固定外机

2026-12-21 至 22 · main，起点 52640ea，依据当前工作区尚未提交的 Dual02 / Dual03 R01。独立研究，不替换 01 或任何封存入口。

[技术报告](Report.md) · [图文审片](../../../../../Deliveries/NightShift-Head01/Review.html) · [实验代码](Code/) · [UE 工程](../../../../../Hands/LensLab_Head01/Stage/NightShift.uproject)

## 状态与下一步

4K 双路从标记板反算相对姿态。相同 454 个有解帧，操作区五点 RMS 的中位数从首帧固定的 170.98 mm 降至 2.78 mm。另有 26 帧退出双机，两段普通换弹为动态 1,663 / 2,520，主机 1,059 / 2,520。压力段复用步枪，不是独立动作。手机与真人、亚帧同步、长片漂移、镜头防抖、无标记及接触均未验收。不建议并入默认入口。下一轮先验证支架误差拒绝、独立动作与真人短拍，再决定是否开发双片导入。

## 只读核验

在 C:\FlowLab 的完整本机工作区运行，模型、UE 内容与录像未随源码上传。

```powershell
$py = '.\FlowHMR\runtime\python.exe'
$code = '.\Project\Next\D-Evaluation\Dual03\Head01\Code'
& $py -B .\Project\Tools\baseline.py
& $py -B "$code\verify.py"
```

## 重建顺序

新实验另建路径。工作目录 Hands/LensLab_Head01，交付 Deliveries/NightShift-Head01。保留独立的 Inputs、Render、Tracks、Jobs、QA、Logs、Scripts 和交付 Checks、Clips、Proof、Original。GPU 为 RTX 4070 Laptop 8 GiB。UE 录制与 FAH 检测分时，手部求解单线程 CPU。两片均为 60 Hz，首遍 8 秒原速再 32 秒慢放。

1. 从 Dual02 复制工程 Source、Content、uproject、去凭据的 DefaultEngine.ini、Scripts/editor.ps1 与 QA 中的中性手模和末节长度。用项目 Python 运行 Code/stage.py 生成独立的 UE 相机轨迹、标记网格和逐帧实际视点记录，调用本实验 Scripts/editor.ps1 编译。Code/derive.py 从 Dual02 求解器派生本地手部模块。
2. Code/fixture.py 生成隔离场景与轨迹，逐个采集 Setup、Rifle、Pistol、Turn 的 A、B 原片。旧主机素材和检测均未作为新输入。原始参考手部动作来自 LensLab。新网格由 UE 渲染，动态与评分分别读不同文件。双机每帧参考骨架回读相同。Setup 初次环境码在背景墙后，Pilot 输出已排除。运行环境中断过一次，残缺文件保留在 QA/Interrupted-* 等位置，未参与评分。Rifle-B 从已验证 UE 帧重编码，Pistol 从首帧重录。完整一对动作新采集约 1–2 分钟。
3. Code/detect_tags.py 只由 RGB 和板内几何得到角点。Code/track.py 估计两项固定安装关系、逐帧位姿与可用状态，独立于相机日志。Code/evaluate.py 和 Code/checks_motion.py 在估计后比对相机、错时和安装扰动。曾先看步枪样例，正式脚本排除了跨冲突插值，随后对全部素材用同一规则复算。
4. Code/observe.py 逐路新做正逆检测，六路共约 6 分钟。Code/hands.py 对三段分别解算 A、B、首帧静态融合、逐帧动态融合。只有自动标定结果进入融合，未按素材名或遮挡时间做动作修正。Code/play.py 锁定后用单个 UE 游戏进程录制 12 段回放，含隔离帧 2,088 帧，约 118 秒。Code/hand_score.py 按实际回读评分。调用它时不带参数使用 UE 回读，带动作参数仅用于求解后预检。
5. Code/film.py 分别传 Spatial、Hands，按统一帧号生成两片并逐帧比对缩图。Code/publish.py 生成两份报告与审片页。用 Node 运行 Code/check.cjs，参数是本机 playwright-core 路径，检查两片切换、目标帧、浏览器错误和窄屏布局。最后运行 Code/verify.py 复核哈希和映射。本轮无待接管后台任务。
