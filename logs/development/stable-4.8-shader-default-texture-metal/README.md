# Godot 4.8-stable Shader 默认采样器数组的 Metal 对照

Kotlin 与 C# 通过各自的正常 Shader 绑定驱动同一套帧与生命周期测试。材质在运行时挂到同一个 ColorRect，画面两侧分别从 `layers[0]` 和 `layers[1]` 采样。测试在每个阶段读取整个 64×32 视口，逐像素检查，并比较两种语言的 RGBA 与 PNG 摘要。

| 阶段 | 左侧 | 右侧 |
|---|---|---|
| 初始 | 白 | 白 |
| 同一材质的两槽赋值 | 红 | 绿 |
| 连续两次清空第一槽 | 白 | 绿 |
| 第一槽重新绑定 | 蓝 | 绿 |
| 清空第二槽 | 蓝 | 白 |
| 拆除材质和着色器 | 透明 | 透明 |

Apple M3 Max 上，Mobile 和 Forward+ 均通过六帧对照。四次通过的后台窗口运行均记录测试应用未激活，前台应用与系统指针位置保持一致。官方普通版和 .NET 版无头核对相同的两槽状态与引用清理。既有编辑器流程复验了纹理清除、相邻槽与引用生命周期，确认运行时纹理默认值不会随 Shader 写入 `.tres` 或 `.res`。

首轮夹具尝试从游戏运行时实例化 EditorPlugin，改用运行时 Node 适配器后两侧走公开 Shader API。引擎拒绝在采样器数组上声明 `hint_default_black`，最终夹具采用引擎默认的白色。归档保留两段失败证据。

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_video_reference.py --case shader-default-texture --renderer mobile \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app --logs /tmp/shader-default-mobile
python3 -B parity/shader-default-texture-clear/run.py /tmp/shader-default-editor
```

Forward+ 复跑使用 `--renderer forward_plus` 和独立日志目录。

[输入与判据清单](manifest.json) · [原始日志和帧归档](raw-logs.zip)
