# Godot 4.8-stable 结构化文本派发

锁定源码为 `6b1d9928daae3867beddb1110a99468b4b09cf34`。官方普通版和 .NET 版均通过 macOS 代码签名检查。两套官方引擎运行共享探针，公开 `TextServer.parse_structured_text` 返回默认范围，作者回调次数为零。

基类原先非虚，`TextServerExtension` 的同名函数已包含扩展回调和原生回退。[可选补丁](../../../patches/godot-4.8-stable/text-server-structured-dispatch.patch) 将基类声明设为虚函数，并显式标记扩展覆盖。两套本地构建分别在既有可选后台引擎上增加这两处声明，保留其原有的窗口、预览和其他无关补丁。该改动涉及引擎 C++ 虚表，使用原生源码模块时应随引擎一起构建。

| 探针 | 官方普通版 Kotlin | 官方 .NET C# | 可选普通版 Kotlin | 可选 .NET C# |
|---|---|---|---|---|
| 公开入口和语言自身绑定 | 复现绕过回调 | 复现绕过回调 | 通过 | 通过 |
| 自定义范围与类型化空结果 | 未派发 | 未派发 | 通过 | 通过 |
| 没有覆盖时的原生回退、对象释放 | 通过 | 通过 | 通过 | 通过 |

输入为包含补充平面字符和希伯来字母的四个 Unicode 码点。两个范围按作者顺序返回，类型为 `Array[Vector3i]`。Kotlin 生成绑定复用现有范围写入规则，覆盖不完整时整个结果拒绝并返回类型化空数组。原有 Control／Label 双向文本布局工作流在普通官方引擎和可选引擎均无头通过。

## 复跑

从同一锁定源码分别构建普通版和 Mono 版，用 `module_mono_enabled=yes` 构建后者，保留官方 .NET 编辑器的 GodotSharp 资源供对照。构建可选引擎与部署 Kotlin 脚本后运行：

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4
python3 -B dev.py build-staged
python3 -B parity/text-server-structured-dispatch/run.py \
  --kotlin-engine /path/to/patched-godot \
  --mono-engine /path/to/patched-mono-godot \
  --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/structured-text-dispatch
```

[验收清单](manifest.json) · [构建、签名、派发与 Label 日志](raw-logs.zip)

## 同批全量无头回归

在项目主目录的 `main` 上以 `3b9ae1cde` 加清单所列的本批源码运行。工具安装、原生构建、Kotlin/Native 门禁、全量检查、双档导出、示例及官方 .NET 对照共 8 个阶段，全部退出 0。

Debug 和 Release 独立应用分别通过 65 和 65 个包内探针。两个包的 PCK 摘要相同，各档绑定 UUID 与实际包内文件相符，均通过本地代码签名校验。官方 .NET 对照使用 CLI `10.0.403`，共用 36 个运行时探针，337 行行为一致，另有 209 组专项通过。

[全量清单](full-ci.json) · [各阶段原始日志与双档报告](full-ci-logs.zip)
