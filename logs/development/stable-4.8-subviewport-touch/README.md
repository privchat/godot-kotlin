# 子视口双指捕获和拖动

运行基线为 9ea8e55bf，普通与 .NET 引擎使用 Godot 4.8-stable 6b1d9928d。复用[边缘输入专项](../stable-4.8-subviewport-stretch/README.md)的四份后台二进制，按 SHA-256 核对。仅补丁组应用[实际视口比例换算](../../../patches/godot-4.8-stable/subviewport-stretch-mapping.patch)。官方签名二进制用于无头对照。见[结果](result.json)及[原始日志与 PNG](raw-logs.zip)。

## 方法

[驱动](../../../parity/subviewport-touch/probe.gd)通过根窗口 push_input 注入逻辑坐标，两个 Control 各自以 [Kotlin](../../../binding/src/scripts/kotlin/kotlin_touch_surface.kt) 或 [C#](../../../parity/csharp-reference/scripts/TouchSurfaceReference.cs) 的 GUI 虚方法接收事件，只保存数值快照。索引 2 按右下角最后一个绿色像素，索引 7 按蓝色控件。两指交叉，检查原捕获对象、本地位置、缩放后的 relative 和不缩放的 screen_relative。取消 7 后释放 2，再用 7 按空白、松在蓝色控件，检查已取消的回调未复发。各尺寸销毁控件、容器和子视口。无头不读图，drawn=false 表示跳过像素检查。

```sh
python3 -B dev.py build-staged
python3 -B parity/subviewport-touch/run.py --before "$BASE/Godot" --before-mono "$BASE/GodotMono" \
  --after "$FIXED/Godot" --after-mono "$FIXED/GodotMono" --official-mono-app "$MONO_APP" --logs "$OUT"
```

## 判据

- 两个官方无头执行及四个后台基线窗口均复现 323×163 缩小 4 倍、362×180 和 360×182 缩小 3 倍时索引 2 按空。此时跳过未捕获的 2 的拖动，仍验证 7 的拖动、取消和索引复用。预期复现计入回归基线，不能视为原版已修复。320×160 缩小 4 倍和 361×181 原比例均可双指操作。
- 修复组在 Metal Mobile 与 Forward+ 的 Kotlin 和 C# 窗口各跑五种尺寸，全部执行双指交叉。每次 Kotlin 运行释放 10 个实例，存活 0 个。每个尺寸的画面在同后端双语和修复前后逐一匹配。
- 初次 Gradle 缓存写入受限，重新构建成功。无头导入首次报告系统证书读取错误，复跑消失。前两组矩阵的子进程均退出 0，但个别观测首尾前台或指针不同，保留在 matrix 和 matrix-retry，未计入验收。matrix-final 仅对退出正常、未激活且桌面变化的窗口有限重试，原记录保留。结果须同时满足未激活、前台和指针首尾一致。
- 本项验证进程内输入和真实 Metal 渲染，未接入实体触屏。未替换官方导出模板，未重跑全量 CI 和双档导出。签名、公证、私有 Actions 仍依赖[发布条件](../stable-4.8-subviewport-stretch/README.md#发布条件)。

归档 SHA-256 为 `bad3825d047a8432efba258a7f5ec5fe099a511af8808a5fc68e64b10498facf`。最终组中 C# Mobile 修复组的第一次观测前台和指针首尾不同，复跑通过。
