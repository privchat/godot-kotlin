# 4.8-stable · 三类调试实例与显式调用

2026-12-18，基线 5d6f98d21。之前只允许主线程 Node 的 Evaluator 使用 self。现在在主线程上按实例 ID 取得对象，用 `object_get_script_instance` 核对绑定语言及用户数据身份，并在锁内确认当前状态对象仍是原实例。调试器借用的仍是 `script_instance_create3` 返回的引擎实例。没有持有额外的 RefCounted 引用。工作线程仍拒绝返回实例。

官方 6b1d9928d 编辑器和游戏均无头。三种类型各启动一个编辑器，每个编辑器连续运行三轮游戏。每轮两个对象都先把旧脚本的 hits 写成 99，卸载再重挂，之后用弱引用检查两个实例释放。面板通过真实控件信号提交表达式并读取 Inspector 模型，没有向桌面注入输入。

| 轮次 | 断点 | 检查 | 每类响应数 |
|---|---|---|---:|
| 两层调用 | 2 | 外层、内层、切回调用者，核对游戏上报的对象 ID 及 hits 依次为 0、12、4 | 14 |
| 删除内层断点 | 1 | 重启清空结果，显式调用 kotlin_inner(3)，读取 hits 和 kotlin_state()，再调 kotlin_inner(-3)，计数回零 | 10 |
| 清空断点 | 0 | 原有游戏返回值、两对象失效、绑定存活数为零且无旧栈残留 | 0 |

共 72 项查询与官方 .NET 的 Node、GodotObject、RefCounted 分别执行相同 Expression 的结果及类型一致。C# 端显式提供同一组接收者和局部变量，未接入外部 C# 调试器。两次调用之间读到的 hits 为 3，未重复执行。成员枚举中的计算属性为占位符，轨迹为空。尚未验证在表达式执行过程中卸载脚本、线程并发或原生窗口焦点。

另跑 18 次生命期与信号替换对照、11 组终端调试、16 组远程回归（126 个停点）及 27 条 .NET 字符串查询。开发目录已有 debug_store.kt 空白差异参与本机构建，未提交该文件。

## 复验

在仓库根执行，OUT 为新建的日志目录。脚本将 Object 和 RefCounted 的编辑器日志分别加后缀 -object 和 -refcounted。终端和远程命令见[索引运算验收](../stable-4.8-watch-index/README.md)。

```sh
python3 -Bu dev.py build
python3 -Bu dev.py verify-editor-headless-breakpoints
python3 -B parity/debugger_panel_reference.py logs/development/editor-headless-breakpoints.log "$OUT/Node" --owner Node
python3 -B parity/debugger_panel_reference.py logs/development/editor-headless-breakpoints-object.log "$OUT/Object" --owner Object
python3 -B parity/debugger_panel_reference.py logs/development/editor-headless-breakpoints-refcounted.log "$OUT/RefCounted" --owner RefCounted
python3 -Bu parity/lifetime-transfer/run.py "$OUT/lifetime" --natural
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-evaluator-owners/verify.py
```

当前只有一个控制台登录。有效签名身份 0 个，godot-kotlin 公证配置查询退出 69，gh auth status 退出 1。仍需独立桌面、Developer ID 证书和私钥、可用的公证配置及远端 Actions 读取权限。

## 双档导出和离屏复验

官方 Debug、Release 交叉验证通过，PCK 一致，各 65 个场景通过。按[双后端导出](../stable-4.8-packed-pixels/README.md)的 export_metal.py --clip-drag 使用源窗口退出修正模板，分别输出到 metal 和 vulkan。离屏模板各档绑定 UUID 和构建、部署 SHA-256 与本轮官方对应档一致。Apple M3 Max 上 Metal 和 MoltenVK、safe 和 separate、Debug 和 Release 共 8 组，每组 55 行纹理对照，112 张接收区 PNG 与[此前的 C# 离屏帧](../stable-4.8-route-pixels/README.md)逐字节相同，224 次快照核对通过。本次未跑全量 CI 或原生窗口。
