# 官方 4.8-stable GraphEdit 拖线与失效请求

基于 27b60fe46。签名与版本核对后用官方普通版和 .NET 版 6b1d9928d 运行。脚本在无头根视口注入按压、移动及释放，真实 Kotlin/Native 与 C# 脚本记录信号。无原生窗口、GPU 帧或系统鼠标输入。

```sh
python3 -B parity/graph-drag-targets/stock.py --app binding/build/race-proof/touch-net/Godot_mono.app --logs binding/build/race-proof/graph-stock4
```

[原始日志和报告](runs.zip) 的 expected_behavior 表示观察到预期序列。stock 是缺陷复现，不能算作原版功能通过。两种语言原版均在移除目标、禁用输入、同名替换起点、反向拖线移除另一端、再次禁用后仍发送旧连接请求。禁用后等待绘制时各记录两次 left_port_cache 越界。原版负对照只接受这两条精确诊断。

加装[可选保护](../../../examples/graph/README.md)后，五种失效情形都只收到开始和结束。四次有效拖线（含反向及恢复）均准确连接一次。重新挂载后即时禁用仍取消。两个保护进程均退出 0，无引擎错误或泄漏日志。未改变官方引擎或默认绑定。原生窗口和回调内变更另验。
