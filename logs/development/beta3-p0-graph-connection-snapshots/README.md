# GraphEdit 连接选取、替换与场景往返

旧版 `c552d82409ee5c46a6abf6bb53d548e38e805a57` 有类型化的 `GraphEdit.connections` 属性。四项公开查询仍返回通用字典。候选脚本在该版已构建的 Kotlin/Native 库上编译失败，五个新增的类型化入口均无法解析。候选中的四项查询读取引擎的字典，核对原生 StringName 节点名、Int32 非负端口、Boolean keep_alive 以及数组元素类型。

同一个无头 Godot 场景由两个官方 beta3 引擎运行。图中添加两个真实连接并完成布局，按节点、矩形及连接曲线上的点查询。场景也核对原有通用方法和类型化属性的读取。Kotlin 和 C# 分别验证整批替换，拒绝缺失、嵌套或非 GraphNode 端点、禁用端口、负值、超宽端口、重复边、超限列表以及从工作线程或已释放 GraphEdit 发起的替换。没有正向类型许可时跨类型整批拒绝，反向许可仍拒绝，添加正向许可后接受。每项拒绝保留原有连接及顺序。

从真实框选中捕获一条边，释放原图后应用到同结构的新图。Godot UndoRedo 执行、撤销和重做替换并释放历史所持引用。重新读取保存的文本场景与二进制场景，再次点选已保存的连接曲线。清空图并验证两个图和脚本实例释放。

从独立、已部署 Debug 的合入工作树运行以下命令。输出目录须尚未存在。

```sh
python3 -B parity/graph-connection-snapshots/run.py /tmp/graph-connection-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含 .NET 验签、标准版验签、库与部署摘要、每个引擎的退出码和逐字追踪及 Kotlin 生命周期计数。两边通过时退出 0 并报告 `passed=true`。
