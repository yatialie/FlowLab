# D · 双机配对评测与旧版验收

[模块与测试](../../Next.md) · [验收方法](../../../项目开发总计划书.md#tests) · [Game01](Game01/README.md) · [Dual01](Dual01/README.md) · [Dual02](Dual02/R01.md) · [Dual03](Dual03/README.md)

## 配对评测

D01 比较同一算法的 A、B、A+B，固定主机检查摆位、错帧、缓存、缺失和退步。Dual01 主机被挡的 930 个样本中，530 个在副机画内且视线绕开道具。保留分母和 UE 回读。原始动作、遮挡标签只用于评分。

[Motion Fidelity 旧库对照](MotionFidelity01/README.md) 使用独立工程和已授权样本。旧项目的模型分工和开发排期只适用于当时的试验。

## 代码位置

Dual01 配对研究使用 [证据](../../../Hands/LensLab_Dual01/Scripts/evidence.py)、[联合求解](../../../Hands/LensLab_Dual01/Scripts/recover.py)、[映射](../../../Hands/LensLab_Dual01/Scripts/bind.py) 和 [同口径评分](../../../Hands/LensLab_Dual01/Scripts/score.py)。以下为原有单机对照。

Hands/LensLab/Scripts 内的 process_clip.py、process_all.py、rebind.py、same.py、scoring.py、control_score.py、verify.py。先看 lab.py 的路径常量和 take.py 的锁定逻辑。

## 对照与风险

三档视野主实验 756 帧，另有 252 帧对照，共 1,008 帧。主表 1,512 个单手帧。逐帧表与报告应能独立重算一致。对《逃生》分开报告手数和位置，对《战地 1》只沿用已核验的 160 秒同步预览。

LensLab 原脚本会按固定目录查找缓存并写入交付。新复测另设 Jobs、Render、QA、Cases 和报告路径，记录主副机参数、时间对应、版本和样本分母。
