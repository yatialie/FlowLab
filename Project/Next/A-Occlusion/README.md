# A · 单机兼容、出画与回退

[先读项目开发总计划书](../../../项目开发总计划书.md) · [双机选位任务单](../D-Evaluation/Dual02/README.md) · [分工](../../Next.md) · [Dual01 数据](../../../Deliveries/NightShift-Dual01/Report.md)

## 开场任务

> 在 C:\FlowLab 先读根目录《项目开发总计划书.md》。A01 是按需维护任务。先看双机主线 Dual02 的失败片段或用户报告的单片问题。区分误报、出画、真正遮挡和身份冲突，保留原版短时恢复。只处理已定位的兼容问题，不研发长时间遮挡猜姿势。 旧版结果只读保留，新样本不用 VR，不手工修补动作。

已有单机 [A01 副本](../../../Hands/Dev_A01/) 和 [独立入口](../../../Hands/Dev_A01/RunNear.cmd)，不作为双机工作区。

## 首个问题

先看主机已出画却仍提供错误候选的片段。检查能否拒绝错误观测、可靠地切换副机，以及输入单片时是否仍能保持旧版能力。

## 代码位置

双机先查 [证据](../../../Hands/LensLab_Dual01/Scripts/evidence.py)、[联合求解](../../../Hands/LensLab_Dual01/Scripts/recover.py)、[映射](../../../Hands/LensLab_Dual01/Scripts/bind.py) 和 [同口径评分](../../../Hands/LensLab_Dual01/Scripts/score.py)。以下为原有单机对照。

egofield82.py 的 nearfield、restore_fast、unsupported，association8.py、sustain8.py、reacquire8.py、veil8.py。接入点为 near_game82.py 的 recognize。

## 对照与风险

110° 有道具时原本被挡住的 930 个画内指尖命中 134 个。对照未被道具挡住组，列出新增加的直接检出、仅推算和无输出。另核查《逃生》可见手 28/39、无手误报 1/135，不能靠补出背景手取得表面增长。

不替换 B 的腕部标定或 C 的指节约束。新增位置只保留有依据的候选，状态可追溯。

## 会话记录

当前仅完成方向划分，尚未启动研发。首次动手时在此目录建立本次实验单独的记录，例如 `A01.md`。可复制 [实验记录模板](../../Next/Template.md)。写清目标、改动、复测结果、失败项和可继续的位置。
