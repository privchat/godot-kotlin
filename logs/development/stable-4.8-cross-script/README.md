# Godot 4.8-stable 跨脚本借用与 C# 对照

2026-12-14，macOS arm64。在 main 的 369c8d9d8 上修改绑定、脚本、驱动和对照程序。归档内 inputs.json 记录被测变更文件的 SHA-256。前一版[连续八步无头 CI](../stable-4.8-main-ci/README.md)单独保留。本次复跑变更相关场景、双档导出、原生依赖和完整官方 C# 对照，未重跑全部八步。

## 从玩法代码取回当前脚本

旧实现按每个脚本文件生成的包装类判断类型，导致挂载派生类后按基类取回为空。现在每次按活动节点 ID 查询当前脚本对象，再做 Kotlin 类型检查。借用不增加所有权，换绑后需重新查询，不保证早先保存的引用仍可使用。

- 已有的 `asCrossTarget()` 等生成方法和 `asScriptOrNull<CrossTarget>()` 均可取回派生对象。
- `getScriptNodeOrNull<T>` 支持 String 和 NodePath，`getScriptChildOrNull<T>` 支持负下标。这里的子节点索引不含内部节点。
- `getScriptNode<T>` 和 `getScriptChild<T>` 在找到节点但脚本类型不匹配时抛出 ClassCastException。驱动只把它与 C# InvalidCastException 规范为同一个结果。缺路径的非空访问仍遵循原 getNode 行为。
- 同一驱动检查基类和派生类对象身份、按基类调用后派生对象状态变化、错型、缺路径、越界、同节点换绑、挂回时计数重置、释放后再次查找。归档中 before/ 与当前 cross-script-probe.log、csharp-reference-cross_script_probe.log 可以逐行比较。

## 差异复核

旧报告按标记名放行 14 个探针的 33 行差异。本次把其中跨脚本的两行改为要求两端相同，并增加换绑行。其余 13 个探针的 31 行仍有差异。对照程序固定 34 对完整值、顺序和出现次数，普通行仍逐行相等。三个媒体或日志回收观察允许 C# 提前完成 GC，Kotlin 必须立即释放。新差异需要复核两端原始行为并更新契约。通过只表示符合已记录行为。

| 探针 | 行 | 实际影响 |
|---|---:|---|
| null_slot | 5 | 容器类型描述、非空列表写入空槽、引用计数及清空后的存活不同。跨语言存档需验证槽位与元素类型。 |
| export_scalar / export_object | 5 | 还原默认值、枚举提示、非法枚举与整数越界、清除对象后引用数不同。不能依赖非法写入后的隐式转换。 |
| accessor_meta | 3 | 还原值、属性列表和计算属性 usage 不同，影响 Inspector 展示与反射。 |
| method_meta / enum_meta | 6 | Kotlin 暴露默认参数与可变参数调用，枚举类型名和标志也不同。跨语言调用宜显式传参。 |
| bind_meta / signal_ownership | 3 | 转发、事件中间连接、重复连接的返回值和回调计数不同。 |
| null_semantics | 3 | 空字符串归一、默认值元数据及非空对象形参的拒绝不同。 |
| ref_life | 3 | 托管包装引用会延后释放，借用和销毁的时点不同。 |
| logger_virtuals / audio_stream_virtuals / video_stream_virtuals | 3 | C# 本次观察到延迟释放，Kotlin 当帧释放。另核对实际回调，不能以 GC 时机替代功能检查。 |

## 复验入口

在仓库根目录执行以下命令。官方编辑器与模板版本见 tools.lock.json，.NET 归档参数指向已核对的 macOS arm64 压缩包，工作目录使用新的空目录。

```sh
python3 dev.py build-staged
python3 dev.py build-release
python3 -B -m unittest -v parity.test_csharp_trace_contracts
GODOT_KOTLIN_CSHARP_WORK="$(mktemp -d)/managed" python3 parity/csharp_reference.py --mono-archive "$archive"
python3 dev.py verify-native-only
python3 dev.py export-macos
python3 dev.py export-macos-release
```

签名预检显示有效身份为 0，notarytool 查询 godot-kotlin 配置退出 69，gh auth status 退出 1。需要 Developer ID Application 身份、可用的公证配置及该私有库 Actions 读取权限。包内本地签名验证与正式公证、远端 CI 分开记录。

## 本次结果

- 官方 .NET 4.8.stable.mono.official.6b1d9928d，C# 对照进程退出 0。36 个共享场景，340 行相同，31 行差异。跨脚本 15 行全部相同。209 组专项通过，运行前后 Kotlin 动态库哈希一致。详见 [JSON](csharp-reference.json)。
- 类型节点、继承链、三组对照器负控通过。verify-native-only、export-macos、export-macos-release 均退出 0。
- 两个包各 65 个场景退出 0，包含跨脚本换绑和释放。无打包脚本源码，回调平衡、清理残留为零。PCK 相同，arm64 动态库 UUID 不同，均通过本地 codesign 验证及动态依赖检查。
- [原始记录](logs.zip)含双语场景、导出场景、构建和产物核对结果。当前目录执行 `shasum -a 256 -c SHA256SUMS` 与 `python3 verify.py` 可离线复核。
