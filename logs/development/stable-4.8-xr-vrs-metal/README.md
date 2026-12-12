# Godot 4.8-stable XR Metal rate map

锁定的 Godot 源码为 `6b1d9928d`。本机 Apple M3 Max 的 Forward Mobile 实测支持 Metal rasterization rate map，常规 R8_UINT 和 RG8_UNORM VRS attachment 格式均不受支持。

测试在真实后台窗口里创建条纹网格和独立 SubViewport。一个独立的测试 GDExtension 从 Godot 自己的 Metal 设备创建两张原生 map，并经公开 RenderingDevice API 导入为 RID。Kotlin 和 C# 的 XRInterfaceExtension 都通过引擎主接口和真实 Forward Mobile 路径交付格式与 RID。导入后测试立即放掉夹具引用，由渲染器持有资源。

| 阶段 | 结果 |
|---|---|
| 关闭 XR VRS、无主接口 | 渲染器不调用作者格式或纹理回调，保持默认条纹画面。 |
| Fragment Density Map 格式 | 渲染器查询格式，拒绝在 Metal 选择该 RID。 |
| Metal 全密度 map | 两个回调均由引擎触发，画面与基准一致。 |
| Metal 半密度 map | 两个回调均由引擎触发，画面发生可复现的变化。 |
| 空 RID | 格式匹配，回调可执行，画面回退到基准。 |
| 清理 | 释放两张图的 RID，恢复 XR 主接口，将测试接口注销并核对弱引用释放。 |

未应用 VRS 清理补丁的两个后台引擎均得到相同的六帧，释放时各出现两条 `Deleted a texture while it was bound`。`draw_list_begin` 标记 framebuffer 内的纹理为绑定，`draw_list_end` 清理颜色与深度附件，却漏掉 VRS attachment。[可选补丁](../../../patches/godot-4.8-stable/vrs-attachment-unbind.patch)在绘制列表结束时清掉 VRS attachment 的绑定标记。补丁后两个后台引擎均退出 0，清理告警归零，六帧的 RGBA 与 PNG 摘要和补丁前完全相同。官方签名普通版和 .NET 版均通过无头注册、未派发和清理检查。修复版的相邻多表面材质 GPU 探针也通过。所有窗口运行均经观察器核对未激活，前台应用和指针采样前后一致。

本轮使用本机模拟 XR 接口，覆盖 Metal 原生 map 格式和实际绘制。Vulkan fragment shading rate／fragment density map、XR 头显与运行时接入仍待相应设备验证。锁定官方版的清理告警待随上游更新复验。

## 复跑

沿用[后台窗口构建](../stable-4.8-native-pointer/README.md#复验)，在普通版和 Mono 源码上加用 VRS 清理补丁。随后构建 Kotlin 夹具并运行：

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_video_reference.py --engine /path/to/passive-godot \
  --mono-engine /path/to/passive-mono-godot --official-mono-app /path/to/Godot_mono.app \
  --case xr-vrs-metal --logs /tmp/xr-vrs-metal
```

[锁定输入、退出码与像素清单](manifest.json) · [原始日志、对照帧和构建输出](raw-logs.zip)
