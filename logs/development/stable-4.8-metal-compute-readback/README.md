# Godot 4.8-stable Metal 计算缓冲区读回

在 Apple M3 Max 上，用 Kotlin/Native 和 C# 从公开 RenderingDevice API 编译并执行同一 GLSL 计算着色器。每种语言分别运行 Metal Forward Mobile 和 Forward+，每次验证两组存储缓冲区，共四次进程退出 0。

| 验收项 | 两种语言和后端的结果 |
|---|---|
| GPU 计算 | 1 和 64 个工作组分别变换 128 字节与 8 KiB，实际数据和 CPU 构造的期望逐字节相同。 |
| 读回 | 同步、完整异步与 12 字节指定范围读回均匹配。两次异步回调按提交顺序各交付一次，读取越界无符号参数在派发前拒绝。 |
| ByteArray 回调 | 保留空数组及 0、128、255 的合法字节形态，拒绝 PackedInt32Array 和普通 Array。 |
| 资源清理 | 释放存储缓冲区、UniformSet、管线、Shader 和回调。共用驱动显式释放本地 RenderingDevice 及脚本节点并核对实例失效。 |

GPU 构建来自锁定源码，使用可监视的后台窗口构建和官方 .NET SDK。四次窗口观察均记录进程未激活、前台应用与物理指针保持不变。GPU 构建及 SDK 签名校验在原始日志内。首轮 Kotlin 探针使用了错误的拒绝异常类型，导致错型用例触发已存在的拒绝后退出超时。修正探针后四组全部通过。

## 复跑

```sh
python3 -B dev.py build-staged
python3 -B parity/compute-readback/run.py \
  --engine /path/to/passive-godot \
  --mono-engine /path/to/passive-godot-mono \
  --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/godot-compute-readback
```

[GPU 结果和二进制摘要](result.json) · [原始 GPU 日志](gpu-logs.zip)

## 官方无头回归

官方 4.8-stable 的 Kotlin/Native 门禁通过，九种 JVM 回归写法均被拒绝。使用同一批 Kotlin 绑定和官方 .NET 对照打包 Byte、Int32 和整数行，双方退出 0。Debug 和 Release 各通过 65 个包内探针，两个产物的 PCK SHA-256 一致，已核对各自的实际绑定 UUID、无 JVM 链接和本地 ad-hoc 签名。包内预期的拒绝诊断按场景与先前的全量回归完全一致。

首次 Debug 导出过程中引擎为三份已部署脚本生成 UID，输入指纹保护因此拒绝记录该次结果。完成无头导入并保留这三份 UID 后重跑了两档。Debug 的部署库与 GPU 测试所用字节一致。正式 Developer ID、公证和远端 Apple Silicon CI 仍需要相应凭据。

[本轮无头验收清单](headless.json) · [原始导出、门禁与官方对照日志](headless-logs.zip) · [先前全量无头回归](../stable-4.8-structured-text-dispatch/README.md#同批全量无头回归)
