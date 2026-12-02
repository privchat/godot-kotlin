# Godot beta3 XR 检查器提示

无头编辑器中的真实 `XRController3D.get_property_list()` 查询 `tracker` 和 `pose` 提示。C# 参考使用官方 .NET beta3，归档 SHA-256 和系统签名均已核验。Kotlin 使用同版本官方普通版。两端验证注册前默认状态、重复 tracker 去重、按 StringName 选择 pose、注销和对象释放。Kotlin 额外查询动态调用结果和脚本方法元数据。

基线 Kotlin 检查器提示正确，但回调直接返回普通 Array，类型查询失败并退出 1。候选保持相同的提示与生命周期，将两种 Kotlin 列表转换为原生 PackedStringArray，方法元数据发布同一类型。探针比对一个实例创建和释放，退出时无存活实例、延迟或持有的引用。该探针只走 XR 元数据入口。

`result.json` 保存基线、候选和 C# 原始结果、退出码及校验值。`raw-logs.zip` 保存原始输出。
