# Release 空截图崩溃归因与复验

2026-12-18，基线 f6da39566。此前[组合场景第 2 次试验](../stable-4.8-bundle-control/README.md)的 safe、separate 两份 macOS 报告分别命中 PID 51259、51284，均与日志中的模板 UUID 一致。两份栈顶地址与同一 Release 构建 libcore 内 Image::get_pixel、Image::get_pixelv 的入口至 +40 字节匹配。故障指令位于前者 +44，从 x11+0x180 读宽度，x11 和传入的图像地址为零。Debug 同一位置明确报告 export_input.gd:113 在空对象调用 get_pixelv。原因是测试脚本未判断截图是否为空，非 Kotlin 触控节点释放导致。

f6da39566 已在采样前检查空值、空图和边界。本次 --capture 在触控检查中实际强制提交四帧并调用原始 get_image()，保留 Dummy 的单条 texture_2d_get 错误，要求返回空图。其他不支持的画面仍按上一批反例处理。两个配置各两种线程均完成键盘、双触控、拖放、106 行纹理和 19 个实例的释放。子进程按预期以 1 拒绝六项显示断言，外层检查器退出 0。16 个损坏样例均被拒绝。此结论只覆盖该空图路径，不证明完整原生窗口显示通过。

在仓库根运行以下命令，输出目录需未占用。diagnose.py 需要原机崩溃报告和对应构建，verify.py 可用归档独立复核结果及失败 PID。仅保留必要故障字段。

```sh
b=binding/build/metal-dec18
python3 -Bu parity/texture-async-mip-readback/bundle_control.py --capture "$b/passive/roundtrip/removal/engine/bin" "$b/bundle-control-new"
cd logs/development/stable-4.8-capture-fault
python3 -B diagnose.py | diff - fault.json
python3 -B verify.py
shasum -a 256 -c SHA256SUMS
```
