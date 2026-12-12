# Godot 4.8-stable 全局 RenderingDevice 纹理交付

在真实 Metal 窗口中，全局 RenderingDevice 的同一份存储纹理由计算着色器写入、由 `Texture2DRD` 在画面中直接采样。数组和三维切片通过 `Texture2DArrayRD` 与 `Texture3DRD` 同帧显示。三张 48×16 抓帧逐像素验证，分别覆盖初始上传、GPU 原地写入和更换二维来源。数组及三维纹理的两种切片颜色在三个阶段保持一致。

| 路径 | 实测结果 |
|---|---|
| 清空 | 对照构建在三种包装器变为空尺寸后仍返回旧 RID。修复版返回空 RID，同时重置尺寸、层数和深度。 |
| 同一帧绑定再清空 | 独立渲染线程用栅栏固定两条请求的投递顺序。对照构建在清空后恢复旧绑定，修复版保持清空。默认渲染线程也复验清空。 |
| 回调与退出 | 原版独立线程触发 TextureRect 访问主线程警告，退出时 RenderingDevice 在错误线程释放。修复版把资源通知送回主线程，并在渲染工作线程退出后移交全局设备销毁线程，关闭无诊断。 |
| 所有权 | 清空三个包装器后，四份源 RID 仍由调用方持有。调用方在渲染线程释放它们，四个 RID 均失效，全局设备仍可用。 |

Kotlin 和 C# 各跑 Metal Mobile 与 Forward+，覆盖默认和独立渲染线程，修复前后共 16 次执行。对应抓帧 SHA-256 一致。每次观察记录都显示测试应用未激活、前台应用与实体指针未变。独立渲染线程仍采用 Godot 的实验性模式。

两种语言都走全局 `RenderingServer.call_on_render_thread` 和公开 RenderingDevice API。Kotlin 夹具直接把工作 Callable 交给绑定。托管对照由共用驱动提交带参数的 .NET 方法，保留 Godot 原生绑定参数。渲染资源和计算工作均由各语言实现。

## 复跑

在 4.8-stable 锁定源码的后台窗口构建上保留普通版和 .NET 版对照。再应用 [RD 纹理顺序和线程补丁](../../../patches/godot-4.8-stable/rd-texture-bridge-ordering.patch)，构建修复版。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-texture-bridge/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-rd-texture-bridge
```

[双语 GPU 结果](result.json) · [窗口抓帧、构建及原始日志](gpu-logs.zip)

同一可选构建还通过本地 RenderingDevice 的计算缓冲、同步及异步读回和所有权回归。 [相邻 GPU 验收清单](compute-regression.json)

## 官方无头导出回归

官方 4.8-stable 的 C# 网格表面打包参数专项通过，Kotlin/Native 门禁对九项 JVM 写法均按预期拒绝。142 个版本控制场景的标识门禁通过。Debug 和 Release 各通过 65 项包内探针，两档 PCK 摘要一致。核对了实际绑定 UUID、包内文件摘要与本地签名，两档产物均无 JVM 链接。

正式 Developer ID 签名、公证及 Apple Silicon 远端 CI 仍需对应凭据。官方版的纹理清空与独立线程修复须待上游更新后复验。

[官方无头清单](headless.json) · [原始无头日志](headless-logs.zip)
