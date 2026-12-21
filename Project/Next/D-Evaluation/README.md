# D · 评测与独立验收

[先读项目开发总计划书](../../../项目开发总计划书.md)　·　[阶段总结](../../Summary.md)　·　[会话分工](../../Next.md)　·　[最新数据](../../../Deliveries/NightShift-FOV/Report.md)

## 新会话可直接发送

> 我负责 D 线。先搭建与封存基准隔离的评测流程，检查输入签名与缓存，再复核三档视野、隐藏道具和普通游戏回归。只处理评分与验收，不调动作。 工作根目录是 C:\FlowLab。先读根目录《项目开发总计划书.md》，再看 AGENTS.md、Project/Summary.md、Project/Next.md 及本目录 README.md。在 Project/Next/D-Evaluation/D01 下独立工作，未合并前保留 8.2 基准。遵循单机位、非 VR、不手工精修的要求。

## 首个问题

先验证现有基准文件及两份发布记录。在独立实验输出目录中复现逐手逐帧评分，按同帧、同侧、同指和相同的原始分母比较。记录版本、输入视频、水平视野、脚本摘要、运行时读回和输出目录。

## 代码位置

Hands/LensLab/Scripts 内的 process_clip.py、process_all.py、rebind.py、same.py、scoring.py、control_score.py、verify.py。先看 lab.py 的路径常量和 take.py 的锁定逻辑。

## 对照与风险

三档视野主实验 756 帧，另有 252 帧对照，共 1,008 帧。主表 1,512 个单手帧。逐帧表与报告应能独立重算一致。对《逃生》分开报告手数和位置，对《战地 1》只沿用已核验的 160 秒同步预览。

LensLab 原脚本会按固定目录寻找缓存并写入交付。新复测另设 Jobs、Render、QA、Cases 和报告路径。只在原片及标定参数确认后给候选版本分配实验编号，避免复用原回放。

## 会话记录

已有 [Game01](Game01/README.md) 和 [Dual01](Dual01/README.md) 记录。下一项 D01 负责统一候选复测，复用已有测试能力，另建 `D01/README.md`。可复制 [实验记录模板](../../Next/Template.md)。写清目标、改动、复测结果、失败项和可继续的位置。
