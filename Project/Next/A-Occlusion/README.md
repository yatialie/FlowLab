# A · 单机兼容、出画与回退

[模块与测试](../../Next.md) · [验收方法](../../../项目开发总计划书.md#tests)

## 如何定位

从问题片段判断是出画、遮挡、背景误报还是身份冲突。桌面双机检查 [主体选择](../../../Tools/Desktop/UI06/foreground.py)、[融合](../../../Tools/Desktop/UI06/fusion_pair.py) 与 [回退](../../../Tools/Desktop/UI06/recover.py)。不可用的候选应被拒绝。核对副机能否接续，以及只给主机时能否独立运行。

[单机 A01 副本](../../../Hands/Dev_A01/) 和 [独立入口](../../../Hands/Dev_A01/RunNear.cmd) 用于复现 8.2，双机使用桌面或独立实验环境。

历史配对对照见 [Dual01](../../../Deliveries/NightShift-Dual01/Report.md) 和 [Dual02](../D-Evaluation/Dual02/R01.md)。

## 单机对照

egofield82.py 的 nearfield、restore_fast、unsupported，association8.py、sustain8.py、reacquire8.py、veil8.py。接入点为 near_game82.py 的 recognize。

110° 有道具时原本被挡住的 930 个画内指尖命中 134 个。对照未被道具挡住组，列出新增加的直接检出、仅推算和无输出。另核查《逃生》可见手 28/39、无手误报 1/135，不能靠补出背景手取得表面增长。

单独比较检出策略时，固定腕部标定与指节约束。若联动修改，分开记录各自影响。
