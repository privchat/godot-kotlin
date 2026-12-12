# Godot 4.8-stable 动态字体导入验证

官方普通版和官方 .NET 编辑器通过 `EditorFileSystem.reimport_files()` 进入内置动态字体导入器。输入是锁定上游提交 `6b1d9928daae3867beddb1110a99468b4b09cf34` 自带的 Inter WOFF2。脚本接收真实字体 RID，核对主线程和字形，再通过 `TextServerExtension._font_validate` 返回决定。

| 检查 | Kotlin 与 C# |
|---|---|
| 接受 | 生成有效导入元数据。缓存中的 FontFile 包含原字体数据和预期字形。 |
| 拒绝 | 记录无效导入及预期错误，先前的字体产物字节保持一致。 |
| 恢复 | 再次允许验证后，导入状态和实际字体产物恢复。 |
| 生命周期 | 每轮仅派发一次验证，恢复内置主文字后端，原始字体 RID 释放。 |
| Metal | 后台普通版和 .NET 编辑器渲染恢复后的同一字体。两者的 128×56 GPU 回读 SHA-256 一致，观察器未记录应用激活或前台与系统指针采样变化。 |
| 回归 | 新构建的 Kotlin Debug 绑定通过十二项已有后台窗口与 Metal 检查。 |

探针仅在单个文件的重导入期间安装临时文字后端，回调返回前恢复原后端。首轮试验在进度更新前切换后端，暴露了排版转发与资源清理缺口。最终驱动在导入信号内安装代理，并转发进度文本需要的排版调用。原始失败记录随证据归档。

Kotlin Debug 构建与部署通过。构建日志保留 Kotlin/Native 缓存归档读取告警。本轮验收覆盖导入、句柄和渲染。

## 复验

构建并部署 Kotlin Debug 绑定，再用官方普通版、官方 .NET 版与锁定源码运行：

```sh
python3 -B dev.py build-staged
python3 -B parity/font_validation.py --engine-source /path/to/godot-source --official-mono-app /path/to/Godot_mono.app --logs /tmp/font-validation
```

Metal 复验使用[后台普通版和 .NET 构建](../stable-4.8-metal-video-csharp/README.md)，同时传入 `--metal-engine` 和 `--metal-mono-engine`。

[结果与输入哈希](manifest.json) · [原始日志](raw-logs.zip)
