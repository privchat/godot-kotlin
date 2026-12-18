# 2026-12-18 · 字节传输优化后完整回归

主目录 main 的 `623f624f5`，官方 macOS arm64 4.8-stable。两份 debug_store.kt 工作副本含缩进变化，git diff -w 无差异。运行 `python3 -Bu ci.py --headless --tools tools --engine-source "$w/engine" --mono-archive tools/godot-mono/Godot_v4.8-stable_mono_macos.arm64.zip`，锁定源码 6b1d9928d。八步均退出 0，无头检查 18582 秒，C# 对照 1196 秒。Debug、Release 各 65 个场景，两个应用均通过本地 codesign --verify --deep --strict。

官方编辑器通过字节数组和字典编辑、撤销重做、清理。六种长度内容与副本隔离正确，嵌套容器 65537 字节拒绝并保留旧值。36 个共享场景逐项核对与[前一基线](../stable-4.8-dec18-full/README.md)相同，342 对一致，13 个场景合计 30 对已知差异。未覆盖真实窗口、GPU、发行签名、公证或远端 CI。

在本目录运行 `shasum -a 256 -c SHA256SUMS`、`python3 -B verify.py` 和 `python3 -B traces.py`。
