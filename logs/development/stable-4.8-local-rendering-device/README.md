# Godot 4.8-stable 本地 RenderingDevice 所有权

Kotlin 使用 `LocalRenderingDevice.create()` 创建本地设备。创建线程可以显式调用 `close()`，也可以用 `use { device -> … }` 在同步工作结束时释放设备。调用者负责在关闭前释放各个 RID。C# 对照从自身脚本调用 Godot 的 `Free()`。

| 路径 | 实测结果 |
|---|---|
| Metal Forward Mobile 与 Forward+ | Kotlin 和 C# 均完成 128 字节与 8 KiB 的真实计算，同步、完整异步和分段异步读回逐字节一致。两端关闭自己的设备，重复关闭被拒绝，共享渲染设备仍存活。 |
| Kotlin 所有权边界 | 另一线程无法通过持有者取得设备或进行关闭。实际工作线程可以创建并关闭自己的设备。作用域抛出原异常时设备已关闭，外部已释放的设备不会被重复删除。 |
| 官方 Godot 普通版及 .NET 版无头 | 缺少 RenderingDevice 时创建返回空值，关闭被拒绝。两次均退出 0。 |

四组 Metal 使用锁定源码的后台窗口构建，官方 .NET SDK 签名已核验。观察器记录四次均未激活应用，前台应用和系统指针保持不变。Metal 探针复用了原来的字节读回输入和输出基准。

## 复跑

```sh
python3 -B dev.py build-staged
python3 -B parity/compute-readback/run.py \
  --engine /path/to/passive-godot \
  --mono-engine /path/to/passive-godot-mono \
  --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/godot-local-rendering-device
```

[专项结果和二进制摘要](result.json) · [原始日志](raw-logs.zip)

## 官方无头导出回归

Kotlin/Native 门禁通过，九项 JVM 负例均被拒绝。官方 4.8-stable Debug 与 Release 均通过 65 项内置包内探针，双档 PCK 的 SHA-256 一致。两档产物的绑定 UUID 与各自构建相符，均通过本地 ad-hoc 签名校验且无 JVM 链接。

包内验收走模板的内置探针。另一次用外部脚本启动 Debug 模板的尝试只得到默认场景结果，归档供排查。所有权专项结果来自前述官方无头和后台 Metal 探针。正式 Developer ID 签名、公证及远端 Apple Silicon CI 仍需相应凭据。

[双档清单](headless.json) · [门禁和导出日志](headless-logs.zip)
