# Godot beta3 资源加载器打包字符串返回

用官方普通版和 .NET 版的真实 ResourceLoader 注册检查可识别扩展和依赖列表，覆盖未知扩展、注销和释放。用真实编辑器 Build Profile 检测并检查缓存里的资源类型清单和导入依赖。两版使用同一 Godot beta3 源码基线。

基线 Kotlin 可以经引擎转换得到预期扩展和依赖，但三种 List 声明直接调用和方法元数据发布普通 Array。修复后均返回 PackedStringArray，包括空清单。直接声明 PackedStringArray 的脚本沿用既有路径。探针只注册当前实例，完成后检查注销和无悬挂引用。

`result.json` 记录官方版本、被测源码、阶段退出码及产物摘要。`raw-logs.zip` 保留原始输出。
