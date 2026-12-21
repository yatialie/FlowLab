# C · 可见手指与骨架转换

[先读项目开发总计划书](../../../项目开发总计划书.md) · [双机选位任务单](../D-Evaluation/Dual02/README.md) · [分工](../../Next.md) · [Dual01 数据](../../../Deliveries/NightShift-Dual01/Report.md)

## 开场任务

> 在 C:\FlowLab 先读根目录《项目开发总计划书.md》。C01 从双机画面可辨而结果仍错的手指入手，检查关键点、手腕、掌面、指节与骨架映射。分别报告原始观察和转到 Manny 后的结果，暂缓动作意图推断和高级自动精修。 旧版结果只读保留，新样本不用 VR，不手工修补动作。

## 首个问题

对照步枪右食指和拇指，分清副机绕开了道具、实际能看清、检测正确、最终骨架达标四个环节。两路均不清楚时返回选位检查。

## 代码位置

双机先查 [证据](../../../Hands/LensLab_Dual01/Scripts/evidence.py)、[联合求解](../../../Hands/LensLab_Dual01/Scripts/recover.py)、[映射](../../../Hands/LensLab_Dual01/Scripts/bind.py) 和 [同口径评分](../../../Hands/LensLab_Dual01/Scripts/score.py)。以下为原有单机对照。

solve82.py、palm82.py、damping8.py、contact8.py、polish8.py、stabilize.py、skincheck.py、subcheck.py。拟合调用位于 egofield82.py 的 fit。

## 对照与风险

同骨架下 110° 指尖达标 822/2,520，指节屈伸平均绝对误差 14.1°。按手指及动作拆分，核查局部旋转、指尖、双手避让和插值帧。软件手模手枪 90°、110°、130° 在整数帧分别有 3、7、6 帧交叠。

保留腕轨迹和同侧有效标记，避免掩盖误差。不要把原道具运动直接传入软件。比较相同手帧与全片，分别报告原生手模和同骨架。

## 会话记录

当前仅完成方向划分，尚未启动研发。首次动手时在此目录建立本次实验单独的记录，例如 `C01.md`。可复制 [实验记录模板](../../Next/Template.md)。写清目标、改动、复测结果、失败项和可继续的位置。
