# 子视口动态布局中的双指捕获与渲染

2026-12-14，macOS arm64，main aefb5c21f。沿用[上轮](../stable-4.8-method-callback/README.md)的绑定和官方双档导出库作为 UUID 对照。本次改动限于验收工具和资料。官方 4.8-stable 普通版及 .NET 版 6b1d9928d 无头运行同一个场景驱动。真实 Metal 窗口和 LaunchServices 使用同提交的可选后台版引擎及模板。输入来自根窗口的 push_input，不使用实体触屏或操作系统鼠标。

## 用例和判断

[原双指用例](../stable-4.8-subviewport-touch/README.md)在每次改变布局前释放所有触点。这里保留同一容器、同一子视口与两个 14×12 控件，触点仍按住时移动容器、改变视口大小及缩放，再改变控件位置。局部坐标、相对位移和未缩放屏幕位移均由 Kotlin 和 C# 的 GUI 回调记录，容差 0.001。下表坐标以子视口逻辑单位表示。

| 阶段 | 预期行为 |
|---|---|
| down | 320×160，缩小 4 倍。触点 2 命中 A 最后一个像素，局部 (13.75,11.75)。触点 7 落在 B 的 (5,5)。 |
| cross | 容器移至 (24,18)，360×180，缩小 3 倍。两指互换区域，2 仍送给 A，局部 (−95,−38)。7 仍送给 B，局部 (111,53)。 |
| cancel | 取消 7，B 恰好收到第三次回调，2 保持按下。 |
| reuse | 7 重新按在 A，随后松开 2。两个触点先后归属同一个控件。 |
| finish | 缩小 2 倍，7 在 B 内拖动并松开。A 收到第六次回调，局部 (−149.5,−63)。B 保持第三次取消的状态。释放四个对象并检查实例失效。 |

选择可整除的尺寸隔离动态捕获行为。官方对非整除尺寸的边缘漏点仍按原记录保留。这里未调整系统窗口的实际大小。

## 复现

p 指向已有的被动普通版、.NET 版、Debug 和 Release 模板可执行文件目录。mono_app 指向签名核验过的官方 .NET 应用。out 为新建的绝对目录。

```sh
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/touch-resize/run.py --engine "$p/ordinary" --mono "$p/mono" --official-mono-app "$mono_app" --logs "$out/pair"
(cd "$out/pair" && zip -qr evidence.zip .)
python3 -B parity/macos_launchservices.py --debug-engine "$p/debug" --release-engine "$p/release" --touch-resize "$out/pair" --logs "$out/apps"
```

首次启动打包校验时尚未生成 evidence.zip，读取参考时退出，未启动应用。补齐同次双语测试的原始归档后重新运行。

## 结果

- [双语判定](pair.json)与[原始记录](pair.zip)包含官方两次无头运行、可选引擎八个真实窗口。Metal Mobile、Forward+ 各用 safe 和 separate 渲染线程。两种脚本所有事件顺序相同，截图逐组相符。
- [应用判定](apps.json)与[原始记录](apps.zip)包含两档各一次单击拖放和四次动态双指捕获。导出与签名校验均退出 0，PCK 相同，库 UUID 不同且与上轮各自官方导出对应。回调平衡，七项清理均为零。
- 18 次有效窗口均未激活，前台应用与指针位置保持不变。另有 9 次因桌面变化排除，所有尝试均未激活，退出码为 0，已保留在归档中。
- 离线检查独立重算 40 张 480×260 与 40 张 960×540 画面，两个色块的四边和全部背景共 25,728,000 个 RGB 像素完全相符。该项验证子视口控件的布局，颜色由驱动按阶段切换，触点路由另由回调断言验证。
- 实体多点输入、正式签名和公证后的应用、远端 CI 均未计入，所需身份和权限见[发布条件](../stable-4.8-method-callback/README.md#发布条件)。

```sh
e=logs/development/stable-4.8-touch-resize
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/touch-resize/verify.py "$e"
```
