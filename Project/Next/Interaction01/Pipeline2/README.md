# Pipeline2 · Vision2 候选入口

[命令入口](Code/pipeline.py) 的参数和 [Pipeline 使用说明](../Pipeline/README.md) 相同。将命令中的代码路径改为 `Project/Next/Interaction01/Pipeline2/Code`，输出选用新的独立批次，例如 `Results/Interaction01/Pipeline2/` 下的空目录。不要指定旧批次作为输出。

本版只将视觉入口改为同项目中的 `Vision2/Code/solve.py`。8.2、适配、UE 回放接口和目标数据结构沿用原版。合成回归和浏览器核查结果分别写到本机 `Results/Interaction01/Pipeline2/Test/` 下的新目录。
