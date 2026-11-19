# macOS 自定义 Gradle 编译链与外部源码根

离线 Gradle 实际发布三个关联的 macOS 编译源码根，包含直接和传递关联。只向编辑器授权其中两个外部根所属的目录。官方 beta3 无头 CodeEdit 按实参类型打开 Int 和 String 的正确只读声明，并拒绝定位未授权根中的 Long 重载。Gradle 和编辑器进程均退出 0。

本次沿用源码提交 `d329689e3ad6305e9ab94041b700db6db65c5e73` 通过十步回归的引擎和绑定产物。

[逐项记录](result.json) · [原始日志与探针](raw-logs.zip) · [锁定产物十步回归](../beta3-codeedit-attachment-pairing/ci-results.json)
