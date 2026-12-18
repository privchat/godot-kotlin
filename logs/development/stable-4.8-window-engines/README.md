# Metal 窗口复核的引擎身份与双语对照

2026-12-19，基线 cd6dd7df4。原实时驱动已对照两版双语结果，但只在运行后取摘要。独立复核原本只比较修正后的双语记录，且未校验两档渲染线程是否使用同一组引擎。

现在实时驱动在开窗前检查四个不同的 SHA-256，并在结束后再次比对。独立复核要求 safe 和 separate 使用同一组摘要，分别检查修复前后 mobile 和 forward_plus 的两语言 106 行及每次退出状态。摘要不同只能证明文件不同，不能替代已知错误与修正轨迹核对。

在仓库根目录执行：

```sh
e=logs/development/stable-4.8-window-engines
shasum -a 256 -c "$e/engines.sha256"
python3 -B "$e/verify.py"
python3 -B parity/test_window_mips.py
```

四个本机离屏二进制摘要复核通过。取 [8 份 Metal 双语离屏日志](../stable-4.8-window-dispatch/README.md)，每份复用到两种渲染方法的测试字段，拒绝 12 个摘要反例及 80 个报告反例。另有 13 项窗口驱动测试通过。未打开窗口，未将模拟字段计为两种渲染器实测。

当前为单控制台，独立桌面未配置。签名身份数为零，公证配置沿用[上次预检](../stable-4.8-normalized-packed/preflight.txt)，本轮没有提交公证。gh 认证检查退出 1，远端 Actions 记录待核对。
