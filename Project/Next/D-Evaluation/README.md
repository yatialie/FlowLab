# D · 双机配对评测与旧版验收

[先读项目开发总计划书](../../../项目开发总计划书.md) · [双机选位任务单](../D-Evaluation/Dual02/README.md) · [分工](../../Next.md) · [Dual01 数据](../../../Deliveries/NightShift-Dual01/Report.md)

## 开场任务

> 在 C:\FlowLab 先读根目录《项目开发总计划书.md》。D01 为 Dual02 提供最小配对评测。先核对同一算法的 A、B、A+B，固定主机比较摆位，检查错帧、错缓存、缺失与退步。旧的 LensLab 和 Game01 按影响范围复查，不为搭建完整平台推迟选位。 旧版结果只读保留，新样本不用 VR，不手工修补动作。

## 首个问题

复核 Dual01 主机被挡 930 个样本，其中 530 个在副机画内且视线绕开道具。为每个候选保存独立版本、主副机参数、时间对应、分母和 UE 实机读回。原始动作、遮挡标签只用于评分。

## 代码位置

双机先查 [证据](../../../Hands/LensLab_Dual01/Scripts/evidence.py)、[联合求解](../../../Hands/LensLab_Dual01/Scripts/recover.py)、[映射](../../../Hands/LensLab_Dual01/Scripts/bind.py) 和 [同口径评分](../../../Hands/LensLab_Dual01/Scripts/score.py)。以下为原有单机对照。

Hands/LensLab/Scripts 内的 process_clip.py、process_all.py、rebind.py、same.py、scoring.py、control_score.py、verify.py。先看 lab.py 的路径常量和 take.py 的锁定逻辑。

## 对照与风险

三档视野主实验 756 帧，另有 252 帧对照，共 1,008 帧。主表 1,512 个单手帧。逐帧表与报告应能独立重算一致。对《逃生》分开报告手数和位置，对《战地 1》只沿用已核验的 160 秒同步预览。

LensLab 原脚本会按固定目录寻找缓存并写入交付。新复测另设 Jobs、Render、QA、Cases 和报告路径。只在原片及标定参数确认后给候选版本分配实验编号，避免复用原回放。

## 会话记录

已有 [Game01](Game01/README.md) 和 [Dual01](Dual01/README.md) 记录。D01 配合 Dual02 做候选配对复测，复用已有测试能力，另建 `D01/README.md`。可复制 [实验记录模板](../../Next/Template.md)。写清目标、改动、复测结果、失败项和可继续的位置。
