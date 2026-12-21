# UI02 · 原始视频一键生成 UE 动画

从 [01_FlowHMR.cmd](../../../01_FlowHMR.cmd) 启动，切换「全身动捕」或「手部动捕」，点顶部「一键生成 UE 动画」并选原片。如果已经在当前模式新导入素材，按钮直接使用这份原片。打开历史结果时点一键按钮会重新选片，不复用历史动作。

默认生成的目标是独立 [FlowBridge 工程](../../../UE_UI02/FlowBridge.uproject) 的 SKM_Manny_Simple，骨架为 SK_Mannequin。每次分配新目录和新资产名，不覆盖已有动画。「UE 记录」里能打开 UE 动画编辑器、运行关卡、下载 UE 导出的 FBX 或查看同步对比。希望跳过录像时，可在「UE 记录」取消勾选，再选原片。运行中的任务需要保持 FlowHMR 开启，完成后从桌面打开的 UE 编辑器可以独立运行。

## 本次可复查结果

| 内容 | 第一人称手部 | 全身 |
|---|---|---|
| 原始输入 | [Outlast-Smoke.mp4](../../../Hands/AutoHands8/Tests/Outlast-Smoke.mp4) | [Step.mp4](../../../Video/Step.mp4) |
| 重定向后同步录像 | [150 帧](../../../Results/UI02/c1ebe3383b3747aa9a0a66dee36fbb82/Replay/Compare.mp4) | [151 帧](../../../Results/UI02/59d9ebd96d3c44fa9dbaabbe37005657/Replay/Compare.mp4) |
| UE 动画序列 | [A_Hands_c1ebe3383b37](../../../UE_UI02/Content/FlowLab/Hands/Hands_c1ebe3383b37/A_Hands_c1ebe3383b37.uasset) | [A_Body_59d9ebd96d3c](../../../UE_UI02/Content/FlowLab/Body/Body_59d9ebd96d3c/A_Body_59d9ebd96d3c.uasset) |
| UE 导出的动画 FBX | [下载手部 FBX](../../../Results/UI02/c1ebe3383b3747aa9a0a66dee36fbb82/Manny/A_Hands_c1ebe3383b37.fbx) | [下载全身 FBX](../../../Results/UI02/59d9ebd96d3c44fa9dbaabbe37005657/Manny/A_Body_59d9ebd96d3c.fbx) |
| 记录页和实际 UE 编辑器 | [记录页](UE-hands.png) · [UE 手部序列](UE-Editor-Hands.jpg) | [记录页](UE-body.png) · [UE 全身序列](UE-Editor-Body.jpg) |
| 一键流程耗时 | 153.6 秒 | 159.3 秒 |
| 一键流程逐帧检查 | [手部验证](../../../Results/UI02/c1ebe3383b3747aa9a0a66dee36fbb82/Manny/verification.json) | [全身验证](../../../Results/UI02/59d9ebd96d3c44fa9dbaabbe37005657/Manny/verification.json) |
| 最终关卡回读 | [独立游戏](../../../Results/UI02/c1ebe3383b3747aa9a0a66dee36fbb82/Replay/final.json) | [独立游戏](../../../Results/UI02/59d9ebd96d3c44fa9dbaabbe37005657/Replay/final.json) · [编辑器 Play](UE-Play.jpg) |

两条输入都是现有测试片，从桌面真实点击一键按钮后仅提交 MP4，重新识别和生成。用 UE 5.9 的 C++ 模块读取源关节与 Manny 参考姿势，在引擎中做骨骼映射、姿势转换和手臂 IK，写入原生 AnimSequence。生成 89 条骨骼轨道，再由 UE 的动画导出器写 FBX。未执行编辑器内置 IK Retargeter 资产管线。手部原有流程内部仍可能先生成源手模 FBX，表中链接的是 Manny 目标动画。全身为单人自动选择、固定机位、男体型、HaMeR 手指精修的独立预设，其他手动参数与裁剪不会带入。手部沿用当前的模式、精度和视角。单文件仍受桌面服务约 1 GiB 导入上限限制。

手部关卡位于 `/Game/FlowLab/Hands/Hands_c1ebe3383b37/L_Hands_c1ebe3383b37`，全身关卡位于 `/Game/FlowLab/Body/Body_59d9ebd96d3c/L_Body_59d9ebd96d3c`。直接打开工程默认显示全身示例，点 Play 即可。空格暂停，方向键逐帧，Home 跳首帧。编辑器的资产预览以完整人形显示，第一人称视角请在手部关卡中播放。

## 验收口径和限制

- 全身原片 121 帧、24 fps，按 FlowHMR 原有流程转为 30 fps、151 帧。手部原片 30 fps、150 帧。零起点采样的序列最后一帧时间为 (N−1)/fps。Blender 重新导入 UE 导出的两份 FBX 已检查骨骼运动与时长，导入器的末端时间可相差一个采样间隔。
- 手部只重定向手臂、手腕和手指，其他身体部分沿用参考姿态，不重建道具。相机射线上的距离会按源手模与 Manny 指骨长度比例调整。最终有 4 个单手帧受臂展限制。左手直接检出 49 帧、推算 5 帧，右手直接检出 36 帧、推算 0 帧。双手都无输出 81 帧，可能是出画或漏检。无输出时对应手臂保留参考姿势，在独立第一人称关卡中隐藏。曲线 FlowHand_L 和 FlowHand_R 分别用 0、1、2 标记无输出、推算和直接检出。迁移到其他工程时须自行保留该可见性逻辑。
- 两套动画均从已保存的关卡和资产重新加载，按帧记录独立 UE 游戏视口，测量骨盆、手腕、食指末节与双脚。缺失的手部关节不计入传输误差。编辑器到游戏的最大位置差为手部 0.069 毫米、全身 0.110 毫米。只代表传输一致性，不能证明动作与真人或游戏真值一致。未验证其他角色、真人手部 8.1 或多人物素材。
- 任务记录内的影片保留一键生成的原始回放。补齐 PA_Mannequin 并将示例关卡切换动态灯光后，对相同动画再次逐帧回放，表格链接为最新版本。两次最终回放的引擎日志均无错误，关卡的地图检查零错误、零警告。编辑器启动日志另有引擎内置 LogAutomationTest 条目，未作为关卡验收指标。

## 开发边界

代码在 [UI02](../../../Tools/Desktop/UI02/) 和 [UE 模块](../../../UE_UI02/Source/FlowBridge/)。在原有 UI01 扩展接入按钮与路由，在 FlowHMR 桌面宿主增加受本机页面和任务编号约束的独立编辑器入口。未修改原 UE、LensLab、手部识别代码、模型或其他会话目录。既有 06、07 入口仍可使用。生成物按任务编号存入 Results/UI02。Dev 下为联调记录，不计入本次从原片验收的两份交付。

如需重编译可使用 [build.ps1](../../../UE_UI02/build.ps1)。单次处理记录保留了输入摘要、识别日志、UE 生成清单、原始动画导出和对应逐帧校验。独立核对入口为 [check.py](../../../Tools/Desktop/UI02/check.py)、[FBX 回读](../../../Tools/Desktop/UI02/verify_fbx.py) 和 [桌面服务检查](../../../Tools/Desktop/UI02/check_ui.cjs)。
