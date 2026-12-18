# Godot 4.8-stable · 拖放释放时的布局变化

2026-12-18，基于 cab0677bf。对比官方 6b1d9928d 和[已有可选修正构建](../stable-4.8-packed-clip/README.md)，未修改官方引擎。两种语言由同一脚本驱动，向 SubViewport 投递事件，不操作系统指针。

| 最后一次移动与释放之间的变化 | 官方行为 | 修正构建 |
|---|---|---|
| 旋转父控件平移 (10,20)，或嵌入窗口平移相同距离 | 目标局部坐标 (55,24) | 相同 |
| 目标缩放 (2,0.5) | (37,29) | 相同 |
| 控件缩到宽 70，脚本 _has_point 仍接受宽 100 | (75,14) | 相同 |
| 鼠标过滤改为忽略，立即释放或隔两帧释放 | 仍投递 | 只预检一次，取消投递 |
| 忽略后恢复接收 | (75,14) | 相同 |
| 旋转父控件移出命中位置 | 仍投递到 (−4,14) | 取消投递 |
| 接收窗口缩窄，释放点在窗口外 | 仍投递 | 取消投递 |

局部坐标按回调截断。第二套无旋转窗口驱动独立复现移出后投递到 (−10,40)，并确认平移后合法投递到 (60,20)。首次解析失败因 displaced 缺少明确类型，修正后两套均复跑成功。官方错误按反例核对，不能据此认定官方版已修正。

- Kotlin/C# × 官方/修正 × safe/separate。每次第一套单视口 13、嵌入窗口 17，第二套嵌入窗口 8，共 304 条。Kotlin 每次分别创建和释放 90、16 个实例。
- 官方编辑器导出本地修正模板，Debug/Release × safe/separate 共 120 条第一套用例。另核对 128 个 Metal 离屏纹理用例、4 次在途退出及 2 次禁用设备对照。
- 新增原生窗口像素检查预期，覆盖全部八种场景。裁剪、恢复前、移出显示红底，忽略鼠标但仍可见的目标保持绿色。只有一个控制台会话，启动保护拒绝原生测试，未获取原生截图。需在独立图形登录中用 window_pair.py 复验。

## 复跑

BIN、APP 分别为上述修正程序目录和官方 .NET 应用。依次执行以下命令，在本目录运行 `shasum -a 256 -c SHA256SUMS` 及 `python3 -B verify.py` 复核归档。

```sh
python3 -B parity/clip-hover/headless.py --virtual-only "$BIN" "$APP" pair
python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$APP" window-final
python3 -Bu parity/texture-async-mip-readback/export_metal.py --clip-drag --debug "$BIN/godot.macos.template_debug.arm64" --release "$BIN/godot.macos.template_release.arm64" --mono "$BIN/godot.macos.editor.arm64.mono" --official-mono-app "$APP" --logs logs
```
