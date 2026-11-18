# Godot 4.8-beta3 跨模块导航与 Window 回调验收

本批使用工具锁指定的 Godot 4.8-beta3 macOS arm64。独立 C# 对照使用官方 .NET 归档和 .NET SDK 10.0.403。所有验收均在无头进程中进行。

- **跨模块跳转**。9 项真实 CodeEdit 用例分别核对 Native 编译器的编译结果和 FIR 的定位答案。裸导入公开属性准确落在只读附件的第 5 行。公开函数、公开构造器和可见重载也落到声明。internal 函数、属性、类型和构造器未打开附件。局部同名绑定未误跳附件，公开 Any 重载优先于不可见的 internal Int 重载。修复前的公开属性用例没有发起编译器请求。[修复前](editor-module-visibility-before.json) · [实跑](visibility/editor-module-visibility.json)
- **关闭与重开**。关闭最后一个 Kotlin 标签后，编译辅助进程观察到旧快照被移除，预览未打开。重新打开同一脚本后，新请求准确打开目标源码而且不改变缓冲区和光标。其他异步用例与未保存限制、重载拒绝也复验通过。[七组异步回归](async/editor-async-navigation.json) · [缓冲区边界](overlay/editor-overlay-bounds.json) · [重载拒绝](small/kcaretoverload-small.log)
- **Window 最小尺寸**。3 轮实际引擎 getter、窗口内容包裹、动态尺寸、缩放、移除脚本和销毁清理通过。Kotlin 与 C# 的 4 条共同行完全一致，独立负对照错误尺寸在两侧各触发 3 个断言，恢复有效值后均通过。显示器交互仍由窗口专项验收。[共享探针](csharp-reference.json) · [Kotlin 负对照](window-minimum-negative.log) · [C# 负对照](window-minimum-csharp-negative.log)

.NET 首次导入曾在独立夹具出现 ANGLE 引擎退出异常。本批正式驱动使用 `--import --quit-after 120` 等待延迟工作，要求首次导入退出 0。作为边界复验，保留第一次重载命令因输出目录不存在而失败的记录，创建目录后整组通过。[正式导入记录](csharp-reference-import.log) · [重载初次日志](small-initial-runner-error.log)

干净副本九步无头回归全部退出 0。主体检查记录 122 条通过标记，两种导出各通过 63 个场景，PCK 摘要一致。官方 C# 对照通过 31 个共享场景，其中 285 行逐字相同。 [完整退出码](ci-results.json) · [代码与产物摘要](results.json)
