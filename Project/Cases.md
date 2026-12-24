# 案例与版本

[项目开发总计划书](../项目开发总计划书.md)　·　[本机首页](../Project.html)　·　[项目说明](../README.md)　·　[目录和依赖](Map.md)

桌面双机使用 [UI06](Next/UI06/README.md) 与 [UI07](Next/UI07/README.md)。[模块与测试](Next.md) · [历史基准](Summary.md) · [清理范围](Cleanup.md)

## 最新工作台与评测

| 内容 | 资料 | 适用范围 |
|---|---|---|
| C01 R01 · 独立研究 | [个人档案与 UE 复测](Next/C-Fingers/C01/R01/README.md) · [本机审片](../Deliveries/FlowLab-C01/Review.html) | 同一组双机实拍。个人档案未接入桌面，待跨片复验 |
| UI07 · 逐指校正 | [测试与限制](Next/UI07/README.md) · [UE 新旧版回放](../Deliveries/FlowLab-UI07/Review.html) | 原双机版与新双机版、指尖间距、轮廓证据和退步 |
| UI06 · 双机 LiDAR | [实测与限制](Next/UI06/README.md) · [逐帧回放](../Deliveries/FlowLab-UI06/Review.html) | 675 帧手机主机与 621 帧普通副机，近景筛选、自动校时、手型融合、UE 对比与回退 |
| UI05 · 全身导入角色模型 | [测试记录](Next/UI05/README.md) · [本机对比](../Results/UI05/R03/FlowLab-Compare.mp4) | 已适配一个用户人形 FBX，复用 66 帧深蹲，桌面预览与带蒙皮 FBX 回读 |
| UI04 · 桌面 2026.12.22.1 | [试用说明](../使用与验收.md) · [两条原始 ZIP 复测](Next/UI04/README.md) | 单机 LiDAR、相机和世界轨迹、Blender 与 FBX 重载、独立 UE 手模及 Manny 回放 |
| Head03 | [实录与代理测试](Next/D-Evaluation/Dual03/Head03/README.md) · [本机审片](../Deliveries/NightShift-Head03/Review.html) | 两条真实手机单机录像，三段 UE 双机模拟。区分真人稳定性和合成真值误差 |
| Head02 | [无标记双视频](Next/D-Evaluation/Dual03/Head02/Report.md) · [空间与手部审片](../Deliveries/NightShift-Head02/Review.html) | 7 组条件。3 组主要场景相对位姿 472 / 480 有解，纯视频实际尺度未通过 |
| Head01 | [头戴动态标定](Next/D-Evaluation/Dual03/Head01/Report.md) · [同步回放](../Deliveries/NightShift-Head01/Review.html) | 固定副机，头戴主机转动与平移，环境和支架标记互补。480 帧 UE 试验，未验证真人 |
| Dual02 / Dual03 R01 | [技术报告](Next/D-Evaluation/Dual02/R01.md) · [机位图与 4K 审片](../Deliveries/NightShift-Dual02/Review.html) | 固定双机板标定、三种摆位及错时试验。两条 UE 换弹中左前方 67.3%，未做真人或桌面集成 |
| 统一工作台与一键生成 | [UI01](Next/UI01/README.md) · [UI02](Next/UI02/README.md) · [UI03](Next/UI03/README.md) | 01 可切换手部和全身，默认全身经 Blender 转到 Manny。旧版直转保留 |
| Game01 R01 | [测试库](Next/D-Evaluation/Game01/README.md) · [评分](Next/D-Evaluation/Game01/Report/Report.md) · [本机审片](Next/D-Evaluation/Game01/Report/Review.html) | 16 条全身、4 条第一人称，951 帧。同组复测，不能替代真人验收 |
| Dual01 | [实验记录](Next/D-Evaluation/Dual01/README.md) · [报告](../Deliveries/NightShift-Dual01/Report.md) · [本机审片](../Deliveries/NightShift-Dual01/Review.html) | 两条 UE 模板动作，同一新算法单机 40.2%、双机 62.0%。尚未集成 |

## 单机位基准与普通游戏

| 用途 | 先看 | 文件及状态 |
|---|---|---|
| 单机位镜头实验 · LensLab | [四格游戏回放](../Deliveries/NightShift-FOV/Clips/GameView.mp4) · [遮挡对照](../Deliveries/NightShift-FOV/Clips/ItemTest.mp4) | [审片](../Deliveries/NightShift-FOV/Review.html) · [报告](../Deliveries/NightShift-FOV/Report.md) · [逐帧表](../Deliveries/NightShift-FOV/Checks/rebound-per-hand.csv) · [UE](../Deliveries/NightShift-FOV/02_UE.cmd) |
| 《逃生：试炼》 · 普通游戏录像 | [43 秒操作](../Deliveries/NightShift-Outlast/Clips/Outlast-43s.mp4) · [3 分 30 秒完整](../Deliveries/NightShift-Outlast/Clips/Courtyard-Compare.mp4) | [审片](../Deliveries/NightShift-Outlast/Review.html) · [报告](../Deliveries/NightShift-Outlast/实测说明.md) · [近景版 Blender](../Deliveries/NightShift-Outlast/Cases/Foreground/Courtyard.blend) · [UE](../Deliveries/NightShift-Outlast/02_UE.cmd) |
| 《战地 1》 · 普通游戏录像 | [160 秒预览](../Deliveries/NightShift-08/Preview/Campaign-Compare-160s.mp4) · [手部单画面](../Deliveries/NightShift-08/Preview/Campaign-UE-160s.mp4) | [7 分钟动作文件](../Deliveries/NightShift-08/Cases/Campaign/Campaign.ahp) · [Blender](../Deliveries/NightShift-08/Cases/Campaign/Campaign.blend) · [UE 入口](../Deliveries/NightShift-08/Cases/Campaign/Play.cmd)。完整长片录制暂停 |

## 历史手部测试

| 目录 | 内容 | 查看 |
|---|---|---|
| NightShift-08 | 核对旧参考与遮挡难例 | [受控遮挡审片](../Deliveries/NightShift-08/Checks/Occlusion/Review.html) · [旧录制回归](../Deliveries/NightShift-08/Review.html) |
| NightShift-07 | 旧 VR 游戏录像，保留作历史回归 | [审片](../Deliveries/NightShift-07/Review.html) · [报告](../Deliveries/NightShift-07/测试报告.md) |
| NightShift-06 | 长视频自动识别，8 段案例 | [审片](../Deliveries/NightShift-06/Review.html) · [记录](../Deliveries/NightShift-06/测试记录.md) |
| NightShift-05 | 取信 | [3 秒对比](../Deliveries/NightShift-05/Letter-3s.mp4) · [记录](../Deliveries/NightShift-05/取信测试记录.md) |
| NightShift-04 | 拿纸动作 | [同步片](../Deliveries/NightShift-04/Pickup-Compare.mp4) · [记录](../Deliveries/NightShift-04/拿纸样片与验收.md) |
| NightShift-03-Review | 第三版复查与差距评估 | [PDF](../Deliveries/NightShift-03-Review/NightShift-03-Review.pdf) · [索引](../Deliveries/NightShift-03-Review/复查索引.md) |
| NightShift-03 | 纸条、钥匙和手电 | [对比](../Deliveries/NightShift-03/Capture-vs-UE.mp4) · [记录](../Deliveries/NightShift-03/第三轮验收.md) |
| NightShift-02 | 钥匙与手电改进 | [录像](../Deliveries/NightShift-02/Watch02.mp4) · [记录](../Deliveries/NightShift-02/本轮验收.md) |
| NightShift | 第一版手电 | [UE 录像](../Deliveries/NightShift/NightShift-1440p60.mp4) · [记录](../Deliveries/NightShift/使用与复核.md) |

早期案例含人工动画、跟踪与制作试验。评估当前软件时，需区分早期表演成果和后来的全自动识别结果。

## 全身动捕与早期资料

| 目录 | 内容 | 查看 |
|---|---|---|
| Official | MANO 版全身动捕，深蹲、舞步、发球 | [使用与验收](../Deliveries/Official/使用与验收.md) · [UE](../Deliveries/Official/UE-MANO.mp4) · [Blender](../Deliveries/Official/Blender-MANO.mp4) |
| FlowLab | 最初的全身动捕样例 | [深蹲](../Deliveries/FlowLab/Squat.mp4) · [舞步](../Deliveries/FlowLab/Step.mp4) · [发球](../Deliveries/FlowLab/Tennis.mp4) |
| Afterglow | 舞蹈重定向与独立场景 | [对比](../Deliveries/Afterglow/Compare.mp4) · [成片](../Deliveries/Afterglow/Afterglow.mp4) · [Blender](../Deliveries/Afterglow/Afterglow.blend) |

[最初的软件调研](../Deliveries/FlowHMR视频动捕调研与试用建议.md)　·　[第一人称手部动画方案](../Deliveries/第一人称手部动画方案.md)　·　[早期全身验收](../Deliveries/FlowLab-使用与验收.md)
