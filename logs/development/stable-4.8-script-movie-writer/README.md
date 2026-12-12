# Godot 4.8-stable 脚本 MovieWriter

测试从后台真实 Metal 窗口启动命令行 Movie Maker。未修复的锁定引擎在 Kotlin 或 C# autoload 注册前拒绝自定义扩展名。可选修复保留早期原生查找，并在 autoload 就绪后、首帧前补查一次脚本录制器。SceneTree 在释放 autoload 前结束脚本录制。

原生 `_write_frame` 继续优先接收其既有指针参数。脚本还可以实现 `_write_frame_samples(Image, PackedInt32Array)`，由引擎复制交错音频样本并交付。在官方 Godot .NET SDK 4.8.0 上，C# 以公开方法签名 `Error _write_frame_samples(Image, int[])` 接收该可选入口。

| 试验 | 结果 |
|---|---|
| 未修复引擎，Kotlin 与 C# | 复现自定义类型在注册前被拒绝，随后能注册和释放对象，未生成录制文件。 |
| 修复引擎，Kotlin 与 C# | 各输出四帧 160×90 PNG，30 FPS，画面红绿交替。每帧 3200 个立体声交错样本，含实际混入的非零音频。帧和结束摘要逐字节一致。 |
| 注册后提前释放，Kotlin 与 C# | 引擎跳过失效对象，拒绝不支持的格式，无录制产物。 |
| 录制中释放，Kotlin 与 C# | 仅写入释放前的两帧。后续帧和关闭阶段安全跳过该录制器。 |
| 原生 AVI | 仍沿早期原生入口生成 RIFF/AVI，独立解码核对四帧 MJPEG 和 48 kHz 双声道 PCM，脚本录制器未接管。 |

所有窗口均经观察器核对，进程未激活，前台应用和系统指针采样前后一致。自定义测试产物为 PNG 序列和结束摘要。项目设置中的自定义扩展名已由后续窗口专项验证。 [文件过滤项证据](../stable-4.8-movie-writer-editor-filters/README.md)

## 复跑

在两套锁定的后台引擎源码中保留一份未修复二进制，应用[可选录制补丁](../../../patches/godot-4.8-stable/movie-writer-script-capture.patch)后重新构建普通版和 .NET 版。普通版构建参考[后台窗口](../stable-4.8-native-pointer/README.md#复验)，.NET 构建另加 `module_mono_enabled=yes`。

```sh
python3 -B dev.py build-staged
python3 -B parity/movie-writer-script/run.py \
  --stock-engine /path/to/passive-stock --stock-mono /path/to/passive-stock-mono \
  --engine /path/to/passive-fixed --mono-engine /path/to/passive-fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/movie-writer-script
```

[运行清单与产物摘要](manifest.json) · [原始日志与录像产物](raw-logs.zip)

录制测试场景的资源和节点标识已补齐。原版与可选补丁版的原生 Metal 双语矩阵复跑 9 组通过。 [场景标识及录制复验](../stable-4.8-tree-tooltip/README.md#官方无头回归与双档导出)
