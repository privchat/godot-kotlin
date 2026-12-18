# 独立触控探针与窗口拉伸

基线 bda0fad04。官方 4.8-stable 普通版与 .NET 签名检查通过。两组各两次无头执行均退出 0，见 official.zip 内命令、日志和摘要。

- touch-resize.json 中七个阶段的双指抓取、交叉、取消、复用、旋转和重新命中在两端一致。
- subviewport-touch.json 中 exact、unit 命中。both、right、bottom 三组边缘均未命中，符合官方引擎的已知反例。passed 只代表复现预期。无头没有绘制，drawn=false。[可选上游修正与旧窗口对照](../stable-4.8-subviewport-touch/README.md)单列。
- 三个独立探针改用拉伸与画布变换采样，旋转范围按真实容器和视口比例推算。官方编辑器与临时签名 arm64 双档模板各通过 93 项检查，包含实际视口变换、人工图像及两倍缩放下的旋转边界。replay.log 为旧版 84 帧归档重放。独立桌面仍需重新绘制与验收。

项目根目录运行，MONO_APP 指向官方 Godot_mono.app，OUT 使用新目录。

```sh
python3 -B parity/check_capture_bounds.py
python3 -B parity/touch-resize/run.py --official-only --official-mono-app "$MONO_APP" --logs "$OUT/touch-resize-1"
python3 -B parity/subviewport-touch/run.py --official-only --official-mono-app "$MONO_APP" --logs "$OUT/subviewport-touch-1"
python3 -B parity/touch-resize/verify_rotation.py logs/development/stable-4.8-touch-rotation
```
