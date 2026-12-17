# 2026-12-18 · Apple M3 Max 离屏 Metal 末级对照

探针版本 f3b8a66a3。按[离屏构建](../stable-4.8-headless-metal/README.md)在 6b1d9928d 应用四份补丁并编译普通版 fixed。仅反向应用 texture-async-mip-extent.patch 后增量编译 original。两份程序的摘要按 original、fixed 顺序存入 engines.sha。

空 Godot 项目放入归档脚本。执行 `GODOT_KOTLIN_HEADLESS_METAL=1 ENGINE --headless --render-thread MODE --path PROJECT --script res://tail_control.gd --`，仅 original 追加 `--expect-incorrect-mips`。运行 `python3 -B verify.py` 检查四份日志。

safe 和 separate 各八轮。两张纹理各 176304 字节，初始值、每轮更新后、异步回调结束后的同步读回均逐字节一致。控制纹理异步读回、目标前 176300 字节均正确。原始逻辑同值 8/8 相符，异值 8/8 沿用上一张末像素。fixed 全部 16/16 正确。反例退出 0 表示复现。四次退出无错误或泄漏诊断。

仅覆盖本地源码构建和 GDScript 局部设备。官方窗口、Kotlin 与 C# 同流程末像素对照仍待验。未更换发行引擎。
