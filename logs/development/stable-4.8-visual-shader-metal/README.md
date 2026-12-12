# Godot 4.8-stable VisualShader 自定义节点与 Metal 对照

官方签名的普通版和 .NET 版运行同一份图驱动。常量节点连接自定义节点的输入，输出连接画布着色器的 Alpha。两端验证端口传递、生成代码、移除节点时清除代码和回调对象释放。官方 Kotlin 单独验证类型不匹配的端口参数在调用进入用户代码前被拒绝。

在 Apple M3 Max 上以同源的后台窗口构建验收 Metal Forward Mobile。驱动将 VisualShader 用作同一 ColorRect 的材质，在生命周期中读取视口真实像素。

| 阶段 | 矩形内 RGBA8 Alpha | 矩形外 Alpha |
|---|---:|---:|
| 自定义节点将 0.75 折半 | 96 | 0 |
| 同一材质的常量改为 0.5 | 64 | 0 |
| 从图中移除自定义节点 | 255 | 0 |

三帧在 Kotlin 和 C# 间逐像素一致，原始像素与 PNG 摘要均匹配。窗口观察器记录两种运行均未激活测试应用，前台及系统指针采样保持不变。

使用锁定的 4.8-stable 源码构建带[后台窗口补丁](../stable-4.8-native-pointer/README.md)的普通版与 .NET 版，部署 Kotlin Debug 绑定，然后运行：

```sh
python3 -B parity/macos_video_reference.py --case visual-shader \
  --engine /path/to/passive/Godot \
  --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app \
  --logs /tmp/visual-shader-metal
```

[结果和输入摘要](manifest.json) · [原始日志及 Metal 帧](raw-logs.zip)
