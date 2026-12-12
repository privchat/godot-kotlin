# Godot 4.8-stable 多表面材质清空 GPU 验收

在 Apple M3 Max 上用锁定源码 `6b1d9928d` 的后台窗口构建运行 Kotlin 和 C#，并用官方签名普通版及 .NET 版无头复核同一驱动的公开 API 工作流。Metal Mobile、Metal Forward+ 和 macOS Compatibility／OpenGL 均通过，十二次运行退出 0。六个后台窗口均未激活，观察器记录前台应用和系统指针采样前后一致。

| 画面阶段 | 逐槽像素判据 |
|---|---|
| 初始 | 三个模型的两层表面均显示未指定材质时的原生颜色。 |
| 赋值与越界拒绝 | 两个共享网格实例分别显示绿色覆盖和红色基础材质，ImporterMesh 显示蓝色材质。Kotlin 的 32 位索引溢出被拒绝，画面保持逐像素一致。 |
| 清空实例覆盖 | 两个共享网格实例的目标表面同时显示红色基础材质。 |
| 清空基础材质 | 两个共享网格实例恢复原生颜色，仍在显示的旧 ImporterMesh 产物保留蓝色。 |
| 换用重建网格 | 三个目标表面均恢复原生颜色，相邻表面的黄色仍保留。 |

每个后端的六个阶段均比较 Kotlin 和 C# 的 RGBA 缓冲区与 PNG 摘要。公开 API 同时核对相邻表面、保存重载、变更信号及释放。首轮夹具重复使用同一个 Array，ImporterMesh 按引用保留它，导致两层几何重合。改为每个导入表面提供独立 Array 后复跑通过。归档包含首轮判定和复跑结果。

Metal 的 rasterization rate map 与 VRS attachment 使用不同入口。锁定源码的 `RenderingDevice::has_feature` 明确排除 Metal rasterization rate map 的 attachment 特性位，因此这三次后端验证无法覆盖 XR VRS attachment 格式派发。

## 复跑

```sh
python3 -B parity/macos_video_reference.py --engine /path/to/passive-godot \
  --mono-engine /path/to/passive-mono-godot --official-mono-app /path/to/Godot_mono.app \
  --case surface-material --renderer mobile --logs /tmp/surface-material-mobile
```

其他两档分别使用 `--renderer forward_plus` 和 `--renderer gl_compatibility`，并指定新的日志目录。后台引擎的构建方式见[窗口验收](../stable-4.8-native-pointer/README.md#复验)。

[运行清单](manifest.json) · [窗口观察、签名、日志和帧](raw-logs.zip)

## 发布条件复核

本轮 `security find-identity -v -p codesigning` 返回零个有效身份，`gh auth status --hostname github.com` 退出 1。Developer ID 签名、公证以及私有仓库 Apple Silicon Actions 的运行和产物核验仍待对应权限。公证缺少配置的既有证据见[发布条件复核](../stable-4.8-codeedit-template-comments/README.md#发布条件复核)。
