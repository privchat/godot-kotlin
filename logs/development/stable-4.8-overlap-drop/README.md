# P0-09 / P0-12 · 覆盖接收区与捕获释放

2026-12-19，基线 e6234c8e8，macOS arm64。使用官方 4.8-stable 6b1d9928d 普通版及 .NET 版无头核对嵌入窗口，另使用同源的本地离屏引擎在 Apple M3 Max 运行 Metal 与 MoltenVK。未创建系统窗口、激活应用或移动鼠标。离屏画面按实际控件的矩形在 GPU 绘制，只证明几何与回读。原生窗口驱动已要求从 Window 纹理另取两张帧，仍须独立桌面执行。

旧 GPU 包只运行 17 种投递。本次加入隐藏接收窗口、移走、覆盖、重新定位四种，共 21 种。新接收区用黄色，原目标绿色，背景红色。按像素检查黄区 [60,160) × [30,130)，包括与旧目标的重叠、右侧和下方伸出区域。隐藏及移走窗口只核对状态和投递，不生成虚假截图。

| 释放前变化 | 原行为 | 带保护的本地构建 |
|---|---|---|
| 隐藏、移走或新增接收区覆盖，指针未移动 | 旧接收方收到 (70,40) | 取消，双方均未收到 |
| 覆盖后将视口事件移至 (95,65) | 新接收方收到 (35,35) | 同左，旧接收方无投递 |

首轮 Metal 双档通过，MoltenVK Release 导出退出 1。first-failure.log 摘录图标打开失败、缺失 UID 警告与模板缺失，不能由此断定原因。临时项目现存放在 binding/build，每档导出前核对模板、图标和两份配置摘要及初始 UID 文件存在性。重跑时两后端均执行输入检查。使用上批正式导出的 UUID 和绑定摘要核对保护包，未将保护构建结果计入官方原生窗口通过项。

从仓库根回放

```sh
e=logs/development/stable-4.8-overlap-drop
python3 -B "$e/verify.py"
python3 -B parity/clip-hover/verify_packed.py "$e" --restored --mirror --window-mirror --stacked
python3 -B -m unittest discover -s parity/clip-hover -p 'test_*.py'
```

重跑需保留本地引擎和空输出目录，重复时更换名称。

```sh
b=binding/build/metal-dec18
app="$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app"
python3 -B parity/clip-hover/window_pair.py --official-only --official-mono-app "$app" --logs "$b/overlay-official"
python3 -B parity/clip-hover/headless.py --window-only "$b/passive/roundtrip/removal/engine/bin" "$app" "$b/overlay-threads"
zsh "$e/control.sh" overlay1
zsh "$e/run.sh"
```
