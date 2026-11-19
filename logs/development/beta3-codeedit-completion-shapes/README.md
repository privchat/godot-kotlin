# 官方 beta3 CodeEdit 的成员补全

真实无头 CodeEdit 对普通和可空接收者给出成员属性与扩展属性，排除私有属性和类型不匹配的扩展。Kotlin 单例给出公开属性和公开函数。探针核对候选顺序、候选类别与源码不变。三个用例均通过，编辑器退出 0。

本次沿用已通过十步无头回归的源码与绑定产物。[逐项结果](result.json) · [探针和原始日志](raw-logs.zip) · [锁定产物回归](../beta3-codeedit-constructor-anchor/ci-results.json)
