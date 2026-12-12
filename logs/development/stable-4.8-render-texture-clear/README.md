# Godot 4.8-stable 材质与贴花纹理清空

使用官方签名的普通版、.NET 版和同源后台窗口构建，在 Apple M3 Max 上分别验收 Kotlin 与 C#。驱动经正常绑定替换 StandardMaterial3D 和 Decal 的 Albedo，然后传入空值。官方两端无头确认清空、相邻法线槽保留、保存并重载 `.tres`、`.res`、`.tscn`、`.scn`、两张测试纹理释放。Kotlin 另验证超宽枚举参数被拒绝且原纹理保留。

Metal Mobile 首轮发现，未含渲染修复的源码构建在 Decal 的 Albedo 已读回为空时仍绘制旧蓝色纹理，两种语言表现相同。使用最终夹具复跑后，未修复的 Mobile 仍绘制旧蓝色，未修复的 Forward+ 则在清空后漏掉相邻发光贴花。两个基线只带后台窗口等既有验收补丁，贴花渲染代码与锁定上游一致。

[可选渲染器补丁](../../../patches/godot-4.8-stable/decal-clear-render-buffer.patch) 在排序及分配槽位前过滤既无 Albedo 也无 Emission 的贴花。旧代码在给 Mobile 分配前向索引后才提前跳过，缓冲区仍会上传这个槽位的旧纹理坐标。Forward+ 也会在同处跳过该贴花的集群登记，使后续的有效贴花与缓冲位置错位。仅有发光纹理的贴花继续参与排序及绘制。

| 阶段 | 材质采样 | 贴花采样 | 发光贴花采样 |
|---|---|---|---|
| 设置 | 红 | 红 | 品红 |
| 替换 | 蓝 | 蓝 | 品红 |
| 清空 | 白 | 绿 | 品红 |

打补丁后的 Mobile 和 Forward+ 都通过上表。每种后端内，三个阶段的 RGBA 及 PNG 摘要在 Kotlin 与 C# 完全一致。观察器确认测试窗口未激活，前台和系统指针采样保持一致。初次渲染夹具用 unshaded 材质，保存时引擎会省略法线特性。切回实际受光材质后，法线槽与启用状态在保存重载中都通过。

在锁定源码上应用[后台窗口补丁](../stable-4.8-native-pointer/README.md)与本页补丁并重建，再分别运行两个后端：

```sh
python3 -B parity/macos_video_reference.py --case render-texture --renderer mobile \
  --engine /path/to/passive/Godot \
  --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app \
  --logs /tmp/render-texture-mobile
```

第二次把 `--renderer` 改为 `forward_plus`，并使用新的日志目录。构建参数、测试结果与资产摘要已归档。官方未改动引擎的 Metal 窗口修复等待上游版本。

[结果和输入摘要](manifest.json) · [原始日志及 Metal 帧](raw-logs.zip)
