# P0-03 · setter 的 Godot 数学形参

固定官方 Godot `4.8.beta3.official.c51ff06e8`（macOS arm64），基于 `a251594b` 使用同一增强测试夹具分别构建基线和候选。无头 Godot 游戏通过真实远程调试协议向本机接收器报告作者帧及变量。接收器在 JSON 序列化前按 Godot 原生 Variant 类型及值对比对应的引擎文本字面量。

覆盖 Vector2/2i/3/3i/4/4i、Rect2/2i、Color、Quaternion、Plane、AABB、Transform2D、Basis、Transform3D 和 Projection，共 16 种按值数学类型。Color 分别传入真实颜色和 null。检查所有参数的作者命名、调用方位置与同名局部恢复，以及外部 Kotlin 接收者不引发额外停点。两版实际脚本返回 `17:-3:80:21`。普通标量 setter 快照、可空值和拒绝 List 参数纳入回归。

编译器按 Kotlin 类型身份接纳这 16 种不可变值，调试器复用现有 Variant 转换。活对象、容器、资源句柄及其他尚未验证的形态继续留在 P0-03。引擎和工具锁校验值、Native 门禁、退出码和完整日志见 `result.json`。
