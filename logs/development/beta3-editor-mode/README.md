# 官方 beta3 编辑器模式切换与 Container 属性尺寸标志

在真实 CodeEdit 发送导航请求，等官方编译器生成答案后切换到外部编辑器。旧版本留着待回传请求，无法在规定时间内清理，进程退出 1。修复版移除请求和已连接的信号，原标签内容、光标与磁盘保持原样。模式关闭时再次发送跳转没有启动新进程，恢复内置编辑器并重新打开脚本后准确跳转到只读源码。9 个异步场景全部通过。[真实入口日志](editor-async-navigation-disable-editor.log) · [完整异步结果](editor-async-navigation.json)

真 Inspector 读取子控件的水平及垂直尺寸标志，两轮分别核对引擎顺序、未知或重复标志、空列表只读、修改后的提示、脚本移除后的原生回退及销毁。C# 与 Kotlin 两侧同样退出 0，三条行为输出完全一致。负对照把水平提示写错，两侧均退出 2，恰在两个轮次失败。[共享记录](container-sizeflags.json)

首轮整批验收发现新增 Kotlin 夹具缺少全项目脚本普查约定的 `kotlin_state`。补充标识后，从干净副本重新运行。

功能提交 `d43fb66c83cfdf0b8e346f714714726cd74ad35c` 在锁定引擎 `c51ff06e8836a70ea905701c081bf94124dcd6ce` 通过官方 beta3 十步无头验收，包括 Kotlin/Native 门禁、Debug 与 Release 各 64 个包内场景和 C# 共享探针。两种配置的 PCK SHA-256 一致，原生库 UUID 分别核对。[回归记录](ci-results.json) · [正负例和原始日志](focused-and-ci.zip)
