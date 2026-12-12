# Godot 4.8-stable 3D NodePath 材质覆盖的 Metal 对照

Kotlin 与 C# 复用同一探针。类型化 NodePath 字典指向两个带 Unicode 名称的 MeshInstance3D。官方签名的普通版与 .NET 版无头覆盖空默认值、快照隔离、无效目标原子拒绝、两种资源格式读回、释放与销毁。Kotlin 额外核对畸形输入不会覆写已有配置。

| 帧 | 左网格 | 右网格 |
|---|---|---|
| 初始 | 原材质红色 | 原材质绿色 |
| 应用共享覆盖 | 白色 | 白色 |
| 拒绝无效目标 | 保留白色 | 保留白色 |
| 替换左槽并清空右槽 | 棕色覆盖 | 原材质绿色 |
| 清空所有覆盖 | 原材质红色 | 原材质绿色 |

后台窗口在 Apple M3 Max 的 Metal Mobile 和 Forward+ 上读取完整 64×32 视口。单帧逐像素核对两块网格和透明背景，RGB 容差为 0.035，Alpha 精确比较。跨语言比较原始 RGBA 和 PNG 摘要，五帧完全一致。拒绝帧保留已应用帧的摘要，清空帧恢复初始摘要。

四次 3D 材质窗口运行均记录测试进程未激活、前台应用和系统指针位置保持一致。

```sh
python3 -B parity/macos_video_reference.py --case path-material-overrides --renderer mobile \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app --logs /tmp/path-material-mobile
```

Forward+ 使用 `--renderer forward_plus` 和独立日志目录。

[输入和结果](manifest.json) · [日志与像素帧](raw-logs.zip)
