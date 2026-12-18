# Godot 4.8-stable · 可变参数与打包数组

2026-12-18，macOS Apple Silicon。基线 `3371cc6b2` 加本次生成器和场景改动。P0-07 部分通过。本轮重跑共享场景和导出，未重跑全部八步 CI。

旧 Debug 执行本目录的 packed.gd 得到 null 并退出 1。修复后同一输入得到 6 并退出 0。arity_probe 的 11 个结果覆盖九种数组、空尾数组和调用方数据隔离，传入的数组仍为 [2, 4]。独立拒绝用例覆盖宽度、两种混传顺序、固定参数占位、有符号字节、向量类型及空值，七次报错后合法调用返回 42。

[共享报告](report.json) 中 method_meta_probe 新增一行，官方 C# 和 Kotlin 均输出 [8, 0, -2, 6, 4294967296]。仅 PackedInt64Array 做了双语对照。36 个场景共 72 次退出成功，373 对标记中 343 对一致。其余 30 对分布在 13 个场景，详见 differences 和每场的 different_rows。16 条预期诊断逐条匹配。

从项目根目录复验，拒绝用例需逐条检查错误，不能只看退出码。

```sh
python3 -Bu dev.py build-release
tools/Godot.app/Contents/MacOS/Godot --headless --path test-project --script "$PWD/logs/development/stable-4.8-packed-rest/packed.gd"
tools/Godot.app/Contents/MacOS/Godot --headless --path test-project --script "$PWD/parity/packed-rest/refuse.gd"
python3 -Bu parity/csharp_reference.py --only-shared
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
python3 -B logs/development/stable-4.8-packed-rest/verify.py
```

归档 logs.zip 包含共享原始日志、修复前后输出、拒绝日志、构建摘要、导出报告和两个包内专项场景。离线核对请在本目录运行 `shasum -a 256 -c SHA256SUMS` 后再运行 verify.py。

Debug 和 Release 各 65 个包内场景，失败与清理残留均为零。两个包的 PCK 哈希相同，动态库 UUID 不同。
