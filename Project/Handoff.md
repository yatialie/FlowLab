# 项目整理记录　2026 年 12 月 21 日

[项目首页](../Project.html)　·　[目录说明](Map.md)　·　[案例索引](Cases.md)　·　[研发交接](../AGENTS.md)

这是历史迁移记录。当前已创建本机项目，后续资料见 [阶段总结](Summary.md)、[模块与测试](Next.md) 和 [清理说明](Cleanup.md)。程序源码和 UE 工程原地保留，旧会话中的三组文件已归入同一个工作区。

| 检查 | 本次结果 | 记录 |
|---|---|---|
| 同盘归档 | 3,801 个文件，28,134,212,785 字节。文件编号、大小、SHA-256 逐项相同 | [迁移比对](Inventory/migration.json) |
| 历次交付 | 第 6、7 版、换弹、《逃生》原有清单总计 1,240 项，未发现缺失或摘要变化 | [交付摘要检查](Inventory/checksums.json) |
| 路径配置 | 8 个目录或审片路径更新，旧值已保存，旧路径仍指向同一位置 | [配置备份](History/Pointers/) · [更新记录](History/PointerChanges.csv) |
| 索引和依赖 | 根目录入口、文档链接、Blender、UE、FFmpeg 和项目文件路径均可解析 | [路径记录](Inventory/paths.json) |
| 本机浏览器 | 6 个审片页均加载到可解码的视频。换弹和逃生的指定帧跳转通过。首页按 5 种窗口宽度检查 | [页面检查](Inventory/review-check.json) · [首页预览](Inventory/Home.png) |
| 启动检查 | 8.1 隐藏窗口初始化和 8.2 命令行帮助均成功 | [8.1 日志](Inventory/smoke.log) · [8.2 日志](Inventory/near-help.log) |
| 实验状态 | 换弹的锁定配置与 8 组骨骼流、逃生近景版的导出文件与求解记录相符 | [换弹验收](../Deliveries/NightShift-FOV/Checks/Release.json) · [逃生验收](../Deliveries/NightShift-Outlast/Checks/Release.json) |

这次做了本机整理和兼容性检查，未重新跑动捕或重新录制 UE。原有软件版本、默认启动器、动画和素材保留。项目外的 Blender、UE、显卡驱动和编译环境仍使用原安装。没有初始化 Git 或同步到外部。

清单只存位置和大小。项目总量与统计时间见 [index.json](Inventory/index.json)，按目录检索见 [文件清单](Inventory/files.csv)。历史目录联接与实体目录共享同一份数据，不能当作两份备份。
