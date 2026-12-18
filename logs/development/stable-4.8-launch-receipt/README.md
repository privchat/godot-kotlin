# Godot 4.8-stable · LaunchServices 测试包进程归属

2026-12-18，基线 c66b6d035。以前启动后首次注册的同路径实例可能被误认。监控器现在为每次 open -n 创建唯一回执路径，只在临时导出项目的 simulator_acceptance.gd 入口写入本进程 PID。窗口监控要求同路径单一注册、回执完整且 PID 一致，保留该应用对象用于终止及退出检查。竞争注册、PID 改变或归属不明时停止，不按路径批量终止。桌面变化或超时后最多再等 2 秒确认注册，强制退出后最多等 1 秒，open -W 退出后留出系统通知时间。应用未到达场景入口时可能无法写回执，此时不能确认归属，可能需要人工检查残留实例。

## 实测范围

官方编辑器无头导出本地 6b1d9928d 带窗口保护的 Debug 和 Release 模板。使用已有两档绑定，SHA 和 UUID 见 results.json。两份包签名校验及导出均退出 0，各跳过 429 份 Kotlin 源码。直接以 --headless 启动包内二进制，回执按字节匹配实际子进程号 36638 和 36657，SIMULATOR_RESULT failures=0，退出 0。products.zip 包括两档导出、签名和子进程日志。仅为本机包签名校验，未做 Developer ID 签名、公证或远端 CI。

Swift 生产状态类型覆盖 10 组归属情况及注册顺序、进程号冲突和不完整回执。28 次预检报告 child_started=false，4 次外部回执路径覆盖请求在参数检查返回 64。Python 单测 19 项通过。未启动原生窗口、未调用 LaunchServices。独立登录桌面仍须验证实际延迟注册、失焦、超时、已有实例和竞争注册、退出清理及 GPU 显示。直接启动的进程号验证不能替代这些实测。

## 复跑

```sh
d=parity/macos-passive
b=binding/build/receipt-check
bin=binding/build/metal-dec18/passive/roundtrip/removal/engine/bin
mkdir -p "$b"
xcrun swiftc -module-cache-path "$b/cache" "$d/watch.swift" -o "$b/watch"
python3 -B "$d/test_observation.py" "$b/watch"
python3 -B "$d/preflight.py" "$b/watch" "$bin"
python3 -Bu "$d/test_receipt.py" "$bin" "$b/export-2"
python3 -B -m unittest parity.test_window_mips parity.test_metal_stages parity.test_ci_exports parity.test_macos_export_isolation -v
```
