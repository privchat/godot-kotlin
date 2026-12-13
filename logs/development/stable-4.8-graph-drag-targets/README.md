# Godot 4.8-stable GraphEdit 拖线与失效端口

鼠标吸附端口后移除目标节点，修复前的引擎仍发出指向该节点的 `connection_request`。可选引擎现在分别记录鼠标坐标与预览的吸附点，松手时按当前位置、节点和端口状态重新命中。起点通过节点实例标识确认，避免同名节点接管正在进行的拖线。

| 真实窗口工作流 | 验收 |
|---|---|
| 正向与反向拖线 | `connection_request` 各发出一次，输出与输入顺序一致。 |
| 移除、禁用或滚动移开目标 | 松手发出从起点放到空白处的信号，并结束拖线。 |
| 只改变松手位置 | 无额外移动事件时，松手按事件坐标判断。 |
| 同名替换起点 | 原拖线结束，替代节点没有接到连接或空白处放下请求。 |

Kotlin 和 C# 在 Apple M3 Max 的 Metal Mobile 与 Forward+ 上通过 8 组修复前后窗口对照。每组记录信号顺序、GraphEdit 释放、吸附帧与移除目标后的帧。两种语言对应图像逐字节一致，系统前台应用和实体指针位置均未变化。既有连线高亮的 8 组窗口回归和持久连线的 16 组回归也通过。

[拖线结果](result.json) · [高亮回归](hover-regression.json) · [持久连线回归](wire-regression.json) · [编译、窗口日志和画面](window-logs.zip)

## 复跑

从锁定的 `6b1d9928d` 源码构建普通版和 .NET 版。先应用主分支的 macOS 被动窗口支持及 GraphEdit [高亮](../../../patches/godot-4.8-stable/graphedit-connection-hover-refresh.patch)、[持久连线几何](../../../patches/godot-4.8-stable/graphedit-suspended-connection-geometry.patch)补丁，保留一组基线，再在相同配置上应用[拖线补丁](../../../patches/godot-4.8-stable/graphedit-drag-target-refresh.patch)。构建参数见归档中的 `build-engine.sh`。

```sh
python3 -B dev.py build-staged
python3 -B parity/graph-drag-targets/run.py \
  --before /path/to/baseline --before-mono /path/to/baseline-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/graph-drag-targets
```

## 构造器引用回归

官方全量流水线首次停在无头 CodeEdit 的构造器引用探针。普通编译单独复现补全首个候选超过请求期限，以及重载导航约 20 秒才交付，超过探针原有的 18 秒观察窗口。

锁定的 Kotlin/Native 2.4.21 现在以元数据编译执行引用菜单的完整 FIR 类型检查。函数、属性和构造器引用只在缓冲区声明匹配且 FIR 返回唯一、无错的同缓冲区坐标时采用该结果。其他可定位的结果仍经过原来的诊断和 IR 校验。探针观察窗口覆盖既有编辑器请求期限，补全关闭稳定后再发送悬停事件。

最终在官方无头编辑器的普通启动环境复跑三组，均得到 `failures=0`。主构造器和重载次构造器导航及补全通过，重载悬停显示正确签名，歧义时保持光标和缓冲区。先前超时的非绑定属性引用在 13.33 秒跳到正确声明。两个构造器补全在原先通过的跟踪中为 22.89／19.94 秒，在最终复跑中为 13.96／13.82 秒。

## 大索引与只读源码

扩展索引下，原宿主在约 23 秒终止了部分有效的二进制源码请求。当前宿主从请求开始使用最多 35 秒，编辑器总上限为 40 秒，交付前仍校验文件、缓冲区和源码附件。同一普通索引配置沿用 20 秒编辑器上限。

大索引探针以真实 CodeEdit 验证 1,116 个文件、34 层依赖、768 文件预算、超过 6 MiB 的依赖闭包和另一脏缓冲区的 800 个引用。全部二进制构造器、属性访问、Gradle 附件和授权工作区都到达准确声明。探针只在一次请求未打开任何结果且编辑器状态保持原状时可重试一次。实际 `p5234Format` 使用了这次重试，正确打开只读声明。其他错误目标会使测试失败。

## 容器内存回归

第二次全量运行中，容器探针对冷进程的一组 800 次跨语言调用测得 1040 KiB 的常驻内存增长。现在单独记录同一工作量的预热，再以原有 1024 KiB 上限检查第二组 800 次调用。计数器与所有权校验仍在同一项中执行。官方无头连续五次通过，预热增长为 192–3504 KiB，后续每组仅增长 0–16 KiB。

## 双档产物与 GraphEdit 对照

官方 4.8-stable 的 Debug 和 Release 均以 0 退出，各通过 65 项包内探针。PCK 的 SHA-256 一致，动态库 UUID 各自独立，两包通过本地签名完整性检查，分别确认无 JVM 链接及无 Kotlin 脚本源码。官方普通版和官方 .NET 版均通过 GraphEdit 快照、撤销／重做、保存回读和释放，两种语言输出一致。可选引擎也通过相同无头对照。

全量 C# 对照使用签名核验的 `4.8.stable.mono.official.6b1d9928d` 和 .NET SDK `10.0.403`。最终候选的全组进程通过 36 项共享运行时探针和 207 组对照，因 UID 自动补写与 Inspector 退出时扫描中止的两条告警以 1 退出。资源 UID 驱动缩小到实际需要的资源集，两个驱动均等待文件系统扫描稳定后退出。独立复跑在原官方 .NET 二进制和原 Kotlin 动态库上通过两组，全量合计 209 组。各轮完整对照使用新的 `GODOT_KOTLIN_CSHARP_WORK` 临时目录。

[产物摘要与专项对照](headless.json) · [无头原始日志](headless-logs.zip)

## 全量无头回归

回归记录保留首次失败、已通过的前段、失败点续跑、重新生成的双档产物和最终补测。热重载探针在打开指定场景、扫描就绪后才触发重载。工具实例迁移、未保存属性和新实例均通过。最终无头余段退出 0，含调试器、Kotlin/Native 门禁、场景 UID 和 IDE 调试。双档导出和示例均退出 0。

[分段状态、官方 C# 对照和产物校验](full-ci.json) · [阶段脚本和原始日志](full-ci-logs.zip)

## 发布条件

本机预检返回零个有效签名身份，缺少 `godot-kotlin` 公证配置，GitHub CLI 未登录。Developer ID 签名、公证和远端 Apple Silicon CI 仍缺对应证据。
