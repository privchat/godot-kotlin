# Godot 4.8-stable NodePath 纹理交付的 Metal 对照

复用 Kotlin 与 C# 的路径纹理资源和同一份 GDScript 驱动。通过含 Unicode 的 NodePath 指向 Sprite2D 与 HUD TextureRect。官方签名的普通版和 .NET 版无头验收类型化字典、写入快照、无效目标原子拒绝、两种资源格式读回、置空以及纹理与 Gradient 子资源释放。Kotlin 额外核对畸形输入拒绝。

| 帧 | Sprite2D | HUD TextureRect |
|---|---|---|
| 初始 | 透明 | 透明 |
| 应用共享资源 | 白至黑渐变 | 白至黑渐变 |
| 无效目标被拒绝 | 逐像素保留 | 逐像素保留 |
| 替换和置空 | 棕色至黑渐变 | 透明 |
| 清空 | 透明 | 透明 |

后台窗口使用同源码的 4.8-stable 构建。Apple M3 Max 的 Metal Mobile 和 Forward+ 均读取完整的 64×16 视口。单帧的渐变判据含 0.035 的 RGB 容差并要求 Alpha 精确匹配。跨语言的原始 RGBA 及 PNG 摘要逐帧相同。拒绝帧与已应用帧的摘要相同，清空帧恢复初始摘要。

四次路径纹理窗口运行均记录测试进程未激活、系统指针位置保持一致。Kotlin Forward+ 运行的起止前台应用不同。

```sh
python3 -B parity/macos_video_reference.py --case path-sprite-texture --renderer mobile \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app --logs /tmp/path-sprite-mobile
```

Forward+ 使用 `--renderer forward_plus` 和独立日志目录。

[输入和结果](manifest.json) · [日志与像素帧](raw-logs.zip)
