# glTF 导出设置属性

beta3 的导出设置 Inspector 通过正式导出文件选择事件生成属性清单。基线脚本表拒绝直接使用 List<Map<String, Any?>>。实现提供 GltfExportProperties 返回形状，真实引擎读取类型化 Array[Dictionary]。官方 C# 和 Kotlin 均添加并读取属性、写入值 9、注销后移除设置。Kotlin 验证错误记录导致整份响应拒绝，修正后恢复。退出时一个实例配对释放。

复验显式替换导出设置缓存持有的扩展资源并卸下测试脚本。归档保留了早期探针对照在保留脚本时的退出失败。
