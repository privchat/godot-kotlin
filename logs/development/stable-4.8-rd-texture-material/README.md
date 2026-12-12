# Godot 4.8-stable 持续绑定的 RenderingDevice 材质纹理

在后台游戏窗口的同一组 ShaderMaterial 上，连续采样二维、二维数组、立方体、立方体数组和三维 RenderingDevice 纹理。材质只绑定一次，随后修改同一个纹理包装器的源 RID。这覆盖流式资源尚未就绪、暂时解绑和重新绑定的游戏场景。

| 阶段 | 修复版实际像素与状态 |
|---|---|
| 源未就绪 | 五个采样器都绘出各自类型的洋红黑色占位纹理。二维包装器的 `get_image()` 返回空。 |
| 第一次绑定 | 五个采样区域分别显示实际 GPU 源纹理的颜色。数组、立方体、立方体数组和三维数据的层数、面数或深度正确。 |
| 清空 | 原有材质继续采样类型匹配的占位纹理。源 RID 与尺寸归零，RenderingServer 句柄保留。 |
| 重新绑定 | 同一批材质从新源恢复绘制。退出前先解绑，再由调用方释放十份源 RID。 |

对照构建已包含上一轮纹理线程修复。它为四个非二维采样器提交了二维占位纹理，Metal 拒绝对应的 uniform，后续画面未能完整恢复。修复沿用 Godot 的类型化占位纹理，在原有句柄内替换数据，清空时保持材质持有的句柄。源纹理的生命周期仍归调用方。在释放源 RID 前先完成解绑，避免遗留材质访问已释放的源。

修复前后用 Kotlin 和 C# 跑 Metal Mobile 与 Forward+，各覆盖默认和独立渲染线程，共 16 组。四个阶段的对应双语截图 SHA-256 一致。修复组无渲染错误和退出泄漏诊断。相邻的 RD 纹理清空、计算写入与线程关闭矩阵也在同一修复构建上通过。全部窗口记录均为测试应用未激活、前台应用与实体指针未变。

## 复跑

在锁定的 Godot 4.8-stable 源码上使用被动窗口构建，并应用 [RD 纹理顺序补丁](../../../patches/godot-4.8-stable/rd-texture-bridge-ordering.patch)。保留普通和 .NET 对照二进制，再叠加 [材质占位纹理补丁](../../../patches/godot-4.8-stable/rd-texture-material-placeholder.patch) 构建修复版本。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-texture-material/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-rd-texture-material
```

[双语材质结果](result.json) · [相邻 RD 回归](bridge-regression.json) · [窗口抓帧、构建及原始日志](gpu-logs.zip)

## 官方无头导出回归

官方 4.8-stable 的 C# 网格表面打包参数专项通过。Kotlin/Native 门禁对九项 JVM 写法均按预期拒绝，142 个版本控制场景的标识门禁通过。Debug 和 Release 各运行 65 项包内探针且全部通过，两档 PCK 摘要一致。实际绑定 UUID、包内文件摘要和本地签名已核对，产物无 JVM 链接。

GPU 矩阵使用可选引擎补丁，官方原版仍需随上游更新复验。正式 Developer ID 签名、公证及 Apple Silicon 远端 CI 仍需对应凭据。

[官方无头清单](headless.json) · [原始无头日志](headless-logs.zip)
