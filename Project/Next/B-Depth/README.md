# B · 手腕深度与位置

[模块与测试](../../Next.md) · [验收方法](../../../项目开发总计划书.md#tests)

## 如何定位

检查时间映射、相机内外参、裁切、同侧对应和角色尺寸。把横向、纵向和深度误差拆开。分别比较两路可靠、单路可用及冲突时的输出。A 单机不能读取 B 的观测。

## 代码位置

桌面实现见 [主机腕部标定](../../../Tools/Desktop/UI04/palm.py)、[副机配准](../../../Tools/Desktop/UI06/registration.py)、[双机融合](../../../Tools/Desktop/UI06/fusion_pair.py) 和 [Manny 转换](../../../Tools/Desktop/UI06/manny.py)。旧换弹对照见 [Dual01](../../../Deliveries/NightShift-Dual01/Report.md)。

bind8.py、calibrate8.py、splice8.py，solve.py 的 align_rays 与 prep。depth.py 还负责双手几何避让，修改时检查指间重叠。

## 对照与风险

90°、110°、130° 腕误差中位数各为 75.1、76.1、80.7 毫米。按同一批手帧比较中位数、P90、前后方向偏差、投影位置和手部有效率。补充腕部跳变与双手相对距离，不能只报腕相对指尖指标。

不使用评分时的原骨骼来估算每帧缩放或偏移。单独评估手腕改动时固定检出策略和手指约束，联合调整时分项对照。
