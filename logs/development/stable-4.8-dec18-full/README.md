# 2026-12-18 官方 Godot 4.8-stable 无头验收

主目录 main 提交 `e590a17ef`，执行 `python3 -Bu ci.py --headless --tools tools --engine-source "$w/engine" --mono-archive tools/godot-mono/Godot_v4.8-stable_mono_macos.arm64.zip`。引擎源码为锁定提交 6b1d9928d。工作目录两份 debug_store.kt 有缩进差异，git diff -w 无差异。此为本地验收。

八步退出均为 0。第 4 步 19706 秒，含成员只读枚举与显式求值、源码库与重型 Git 场景。Debug 和 Release 各 65 个包内场景，均通过本地 codesign 严格校验。官方 Mono 对照 1232 秒，36 组场景、209 项比较通过当前合同。逐行相同 342 对，13 个场景仍有 30 对已知差异。先前偶发超时和空结果仍需跟踪。

运行 `python3 verify.py` 与 `python3 traces.py` 核对日志、产物摘要和逐行结果。窗口、GPU、签名公证与远端 CI 仍按[阶段预检](../stable-4.8-dec18/README.md)单列。
