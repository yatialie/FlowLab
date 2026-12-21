# A · 遮挡与漏检

[先读项目开发总计划书](../../../项目开发总计划书.md)　·　[阶段总结](../../Summary.md)　·　[会话分工](../../Next.md)　·　[最新数据](../../../Deliveries/NightShift-FOV/Report.md)

## 新会话可直接发送

> 我负责 A 线。以 110° 道具遮挡样本为重点，改进快速动作与重遮挡下的手部识别。先复核初始数据，再改通用算法，保留原版供对照。 工作根目录是 C:\FlowLab。先读根目录《项目开发总计划书.md》，再看 AGENTS.md、Project/Summary.md、Project/Next.md 及本目录 README.md。使用现成的 Hands/Dev_A01 工作副本，在本线独立目录工作，未合并前保留 8.2 基准。遵循单机位、非 VR、不手工精修的要求。

已有工作副本 [Hands/Dev_A01](../../../Hands/Dev_A01/)。改动放在它的 [Tools](../../../Hands/Dev_A01/Tools/) 中，使用 [本线启动脚本](../../../Hands/Dev_A01/RunNear.cmd)。对照版本见 [BASELINE.json](../../../Hands/Dev_A01/BASELINE.json)。

## 首个问题

优先区分短时遮挡、真正出画和背景人物。关注手腕仍在画面但手指不完整时，是否可从前后帧找回同侧手，并降低重复识别两只手的风险。

## 代码位置

egofield82.py 的 nearfield、restore_fast、unsupported，association8.py、sustain8.py、reacquire8.py、veil8.py。接入点为 near_game82.py 的 recognize。

## 对照与风险

110° 有道具时原本被挡住的 930 个画内指尖命中 134 个。对照未被道具挡住组，列出新增加的直接检出、仅推算和无输出。另核查《逃生》可见手 28/39、无手误报 1/135，不能靠补出背景手取得表面增长。

不替换 B 的腕部标定或 C 的指节约束。新增位置只保留有依据的候选，状态可追溯。

## 会话记录

当前仅完成方向划分，尚未启动研发。首次动手时在此目录建立本次实验单独的记录，例如 `A01.md`。可复制 [实验记录模板](../../Next/Template.md)。写清目标、改动、复测结果、失败项和可继续的位置。
