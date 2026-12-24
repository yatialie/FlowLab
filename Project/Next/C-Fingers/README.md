# C · 可见手指与骨架转换

[模块与测试](../../Next.md) · [验收方法](../../../项目开发总计划书.md#tests)

## 当前入口

[C01 R01 档案与 UE 回放](C01/R01/README.md) 已分别估算用户左右手参数，复测拇指过弯、比心与松开。候选未并入桌面。下轮核对尺标、右手跨片复用与食指稳定性。[最初诊断](C01.md) · [桌面指尖校正](../../../Tools/Desktop/UI07/fit.py) · [接触证据](../../../Tools/Desktop/UI07/evidence.py) · [目标手模](../../../Tools/Desktop/UI07/surface_fit.py)

## 早期换弹对照

对照步枪右食指和拇指，区分视线绕开道具、画面可辨、检测正确和最终骨架达标。分别检查原始观测与转到 Manny 后的结果。

## 代码位置

双机实验见 [Dual01 证据](../../../Hands/LensLab_Dual01/Scripts/evidence.py)、[联合求解](../../../Hands/LensLab_Dual01/Scripts/recover.py)、[映射](../../../Hands/LensLab_Dual01/Scripts/bind.py) 和 [评分](../../../Hands/LensLab_Dual01/Scripts/score.py)。以下为原有单机对照。

solve82.py、palm82.py、damping8.py、contact8.py、polish8.py、stabilize.py、skincheck.py、subcheck.py。拟合调用位于 egofield82.py 的 fit。

## 对照与风险

同骨架下 110° 指尖达标 822/2,520，指节屈伸平均绝对误差 14.1°。按手指及动作拆分，核查局部旋转、指尖、双手避让和插值帧。软件手模手枪 90°、110°、130° 在整数帧分别有 3、7、6 帧交叠。

保留腕轨迹和同侧有效标记，避免掩盖误差。不要把原道具运动直接传入软件。比较相同手帧与全片，分别报告原生手模和同骨架。
