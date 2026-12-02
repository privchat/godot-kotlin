# InputMap 绑定快照与运行时重绑

基线 `10caa93f240a4d38a28e73d3e88072e0c01937d0` 的已构建 Kotlin/Native 库仍有通用 `getActions()` 和持有原生对象引用的 `actionGetEvents(owner, action)`。候选探针在该库上编译失败，无法解析 StringName 名单、复制快照与受检替换入口。候选实测原有方法仍可读取同一动作。

官方 beta3 标准版和 .NET 版用同一个无头场景验证原生动作数组的 StringName 标签、Unicode 名称及顺序、死区和四种绑定资源。Kotlin 作者入口返回 List<StringName>。夹具把它回送给 GDScript 时，现有脚本封送保留各元素的 StringName 类型，外层数组无类型标签。快照独立于 InputMap 中的事件。修改及删除原动作后可装到重建的动作，编辑快照也不会改变已安装的副本。场景将合成键盘、鼠标按钮、手柄按钮和手柄轴事件提交给公开 `Input.parse_input_event`，检验引擎实际报告按下和释放，以及死区内手柄轴输入。

不存在的动作、带脚本的输入、未支持的 InputEventAction、非有限死区/轴值、设备归一化后的重复键，以及按住或工作线程调用均拒绝。旧绑定的对象 ID、顺序、死区和按住状态在拒绝后保持。清空后可合法捕获空列表，邻接动作及原动作表顺序保留。场景验证显式释放副本、销毁持有脚本时释放剩余快照，以及旧引擎绑定释放。

从已部署 Debug 的独立合入工作树运行。输出目录须尚未存在。

```sh
python3 -B parity/input-action-bindings/run.py /tmp/input-action-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 含签名、工具和部署摘要、退出码、引擎诊断、逐字追踪与 Kotlin 引用释放计数。两侧通过时退出 0，`passed` 为 true。
