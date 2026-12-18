# 4.8-stable · 窗口监控异常时停止后续启动

2026-12-18，基线 88a1f63cb。当前仅一个控制台会话，未启动原生窗口或应用包。未复跑导出、签名、公证或远端 CI。

此前部分入口搜索任意一行成功记录，会忽略前后冲突记录。部分路径只标记当前用例失败，仍可能继续打开下一个窗口。本批对 GPU、编辑器及输入等窗口入口统一检查独立桌面声明与监控退出码。必须只有一条完整成功记录且无拒绝、忙碌或启动失败记录。取消因桌面变化重试。保留纯无头及离线解析路径。

- unit.log 含 25 项单测。14 个命令行入口及两个共用矩阵使用模拟参数和禁止创建子进程的拦截器，在共享桌面条件下停止。另测 LaunchServices、成功与冲突记录的两种顺序、监控非零退出。RenderingDevice 模拟首窗失败确认没有第二次启动。
- routes.log 四项，含历史窗口投递记录和离屏像素回放。
- observation.log 为 Swift 桌面状态与应用注册测试，以及三次缺少有效专用会话声明的拒绝。preflight.log 的 28 次预检全部 child_started=false。
- 尚需独立登录会话验证实际失焦、指针变化、超时和延迟进程清理。GPU 数据沿用[离屏复验](../stable-4.8-index-budgets/README.md)，不代表系统窗口显示。

复跑命令均退出 0。

```sh
python3 -B -m unittest parity.test_window_mips parity.test_metal_stages parity.test_csharp_trace_contracts parity.test_ci_exports parity.test_macos_export_isolation parity.test_csharp_workspaces -v
python3 -B parity/clip-hover/test_guard.py -v
b=binding/build/guard-shared-1
mkdir -p "$b"
xcrun swiftc -module-cache-path "$b/cache" parity/macos-passive/watch.swift -o "$b/watch"
python3 -B parity/macos-passive/test_observation.py "$b/watch"
python3 -B parity/macos-passive/preflight.py "$b/watch" binding/build/metal-dec18/passive/roundtrip/removal/engine/bin
```
