# 官方 4.8-stable 双触点边缘换算

基线 75577ad87，未修改引擎或 Kotlin 绑定。加挂[可选脚本](../../../examples/touch/README.md)前后分别使用 Kotlin 与 C# 实例。runs.zip 包含八次无头运行、引擎摘要、签名检查和 .NET 构建日志。进程均退出 0，释放检查通过。运行 python3 -B logs/development/stable-4.8-touch-mapped/verify.py 可以复核。

| 入口 | 默认 | 挂载脚本 |
|---|---|---|
| subviewport-touch | 两端各命中 2/5，both、right、bottom 漏接 | 各命中 5/5，双指交叉、取消、抬起和复用通过 |
| touch-resize | 320×160 开始，七阶段通过 | 323×163 开始，按住双指后改变尺寸与缩小倍数，再旋转和重新捕获，七阶段通过 |

默认组保留官方缺陷作为对照。输入通过 push_input 注入，未开启窗口，未测物理触屏、鼠标与 GPU。MONO_APP 为已解压的官方 .NET 应用，OUT 指向新目录。

```sh
for name in subviewport-touch touch-resize; do
  python3 -B parity/$name/run.py --official-only --official-mono-app "$MONO_APP" --logs "$OUT/$name-stock-2"
  python3 -B parity/$name/run.py --official-only --mapped --official-mono-app "$MONO_APP" --logs "$OUT/$name-mapped-2"
done
```
