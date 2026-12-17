# 2026-12-18 · Kotlin 与 C# 双纹理末像素

Apple M3 Max，使用[上轮源码与补丁](../stable-4.8-metal-sync-tail/README.md)，普通版和 module_mono_enabled=yes 各构建 before 和 after，后者加入 texture-async-mip-extent。执行 python3 dev.py build 后运行以下命令，BUILD 内含 before、before-mono、after、after-mono。APP 为官方 4.8-stable .NET 应用路径。

```
python3 -B parity/texture-async-mip-readback/tail_pair.py BUILD APP LOGS
```

每次新建局部设备及两张等长纹理，核对同步内容、更新、同批回调和同步复读。safe 与 separate 各八轮。两语言原始逻辑各有 8 次异值串读，同值各 8 次正确。修正后两语言各 16 次正确。进程退出 0 包含预期反例，32 对结果逐行相同。运行 verify.py 复核。未覆盖同一设备跨轮复用、官方窗口或正式发行包。

Kotlin 首次 90 秒超时，采样落在 textureUpdate 的 buildPacked。整组时限调整至 720 秒，未调整数据量。开发构建的性能差异需要单独测量。
