# P0-03 · reified 下标复合写回

2026-12-19，基线 2923cf501，macOS arm64，官方 Godot 4.8-stable 6b1d9928d。保留工作区已有 debug_store.kt 空白差异。

K2 生成的 get 缺少类型实参，Native 内联报 NoSuchElementException。both 使用上批失败原样例。getter 增加 Int、Long 运行时类型断言，首轮误将普通类型参数判为可空，同样失败。两份修复前后源码逐字节一致。

插件仅处理可证明的下标写回。get 和 set 必须属于同一声明，按序使用相同的接收者和下标临时变量。逐项核对已解析的 set 参数和缓存标量类型，按 get 自己的类型参数身份补齐空位，不再执行下标表达式。未覆盖任意嵌套泛型、可空下标或无插件构建。

在仓库根目录运行以下命令，三次导出使两份报告相互校验最新 UUID。

```sh
python3 -Bu parity/debugger_board_modes.py reified-both binding/build/reified-index/both
python3 -Bu parity/debugger_board_modes.py reified-get binding/build/reified-index/getter
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-reified-index/verify.py
```

四条命令均退出 0。logs.zip 保存失败日志和源码、最终构建与远程停点。五种运算 × 六种数值 × 两种声明共 60 组，480 次停点的栈、变量、结果和求值轨迹通过。Debug、Release 各 65 场景通过，PCK 一致，库 UUID 不同，清理无残留。未复跑完整 CI、原生窗口或外部 C# IDE。
