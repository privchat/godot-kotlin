# macOS Gradle 外部源码根授权边界

离线 Gradle 发布自定义编译的关联源集，保留被 `.gdignore` 祖先隔离的根，并把符号链接规范化成实际外部路径。编辑器只获授权读取指定基目录。官方 beta3 无头 CodeEdit 定位两个可信根中的 Int 与 String 重载，拒绝 `.gdignore` 下的 Long 重载，以及经符号链接指向授权目录外的 Double 重载。Gradle 与编辑器均退出 0。

本次沿用源码提交 `ef47097900a7f105622e400a444aca057472e189` 通过十步回归的引擎和绑定产物。

[逐项记录](result.json) · [原始日志与探针](raw-logs.zip) · [锁定产物十步回归](../beta3-codeedit-constructor-anchor/ci-results.json)
