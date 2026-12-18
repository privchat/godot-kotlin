# 4.8-stable · 窗口投递前置对照

2026-12-18，基线 2e4c048b6。官方无头对照含 19 条投递，原生窗口保留 18 条，避免主动抢焦点。两语言两线程模式均复现官方失焦后拖动残留，修正引擎均取消成功。

旧验收脚本对官方无头探针少计一次 focus_cancel，使正确复现也会误报。现在先核对官方两端的失焦、备用接收方、投递和释放，再允许启动窗口链。监控记录缺失、重复、激活、超时、状态不明或子进程失败均终止整批。独立桌面和原生交互仍待验。

从项目根执行，APP 为官方 .NET 应用，BIN 为[修正引擎目录](../stable-4.8-source-exit/README.md)。

```sh
python3 -B parity/clip-hover/window_pair.py --official-only --official-mono-app "$APP" --logs control-19
python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$APP" control-thread
python3 -B parity/clip-hover/test_guard.py
```

官方签名校验通过。两个控制运行和八个线程对照均正常退出。归档 official.json 的 passed 只证明复现了已知现象。另复查 console 登录 1 个，签名身份 0 个，godot-kotlin 公证配置查询退出 69，gh auth status 退出 1。未执行签名、公证和远端 CI。
