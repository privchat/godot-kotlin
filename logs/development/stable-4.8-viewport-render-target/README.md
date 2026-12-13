# Godot 4.8-stable SubViewport 双语验收

同一个离屏 ViewportTexture 同时送到 Sprite2D 和 TextureRect，覆盖小地图、监控画面和 HUD 的按需刷新。普通和 .NET 引擎使用锁定源码 `6b1d9928d`，窗口采用 macOS 被动模式。官方签名普通版和 .NET 版另跑无头对照，核对接口状态和场景树清理。

| 工作流 | 实测判据 |
|---|---|
| 单次刷新 | 32×24 视口绘制红色，场景内容改绿后两处仍显示已完成的红帧，收到下一次更新后两处显示绿帧。 |
| 同源缩放 | 调整到 48×36，读回尺寸、蓝色像素、ViewportTexture 对象和 RID 均符合预期。 |
| 保留与清屏 | 隐藏内容后，无清屏模式保留整幅旧帧，单次清屏得到透明像素，两处显示背景。 |
| 恢复与解绑 | 黄帧同时到达两处。解绑后两处显示背景，源仍可读。销毁回收视口、控件和脚本，Kotlin 所有权计数归零。 |

## 独立渲染线程

基线只有被动窗口补丁。两个 Metal 后端、两种语言的画面均正确，但独立渲染线程退出时都报告 `RenderingDevice::finalize()` 的线程错误和两个 ObjectDB 对象泄漏，进程仍返回 0。

[关闭补丁](../../../patches/godot-4.8-stable/render-thread-device-shutdown.patch)在渲染任务完成且线程等待返回后，将全局 RenderingDevice 的线程归属交还给执行显示服务析构的主线程。仍使用原设备析构和 RID 清理路径。可选引擎在 Metal Mobile 与 Forward+ 的安全和独立渲染线程模式复验。验收要求退出零错误、无泄漏、双语图像 SHA-256 一致，以及前台应用与实体指针未变动。

[验收矩阵](result.json) · [原始构建、日志和 PNG](window-logs.zip)

## 官方 Debug 与 Release 导出

两档官方 macOS ARM64 模板各通过 65 项无头包内探针，均使用该档独立的 Kotlin/Native 库且无 JVM 链接。两档 PCK SHA-256 相同，包内无 Kotlin 源文件。首次 Debug 导出触发新脚本的 UID 生成，验收按输入指纹变化拒绝。已将生成的 UID 固定到项目，随后从同一输入重新导出两档。 [产物摘要](exports.json) · [原始构建与探针日志](export-logs.zip)

## 复跑

先运行 `python3 -B dev.py build-staged`。从锁定引擎源码分别构建普通和 .NET 版，应用 [macOS 被动窗口](../../../patches/godot-4.8-stable/macos-passive-window.patch)、[被动指针](../../../patches/godot-4.8-stable/macos-passive-pointer.patch)和上述关闭补丁。归档中有构建脚本。分别用 `mobile`、`forward_plus` 和 `safe`、`separate` 复跑。

```sh
python3 -B parity/macos_video_reference.py --case viewport-target \
  --renderer mobile --render-thread separate \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive/GodotMono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/viewport-target
```

## 发布条件

本机预检 `security find-identity -v -p codesigning` 返回 0 个有效身份，`notarytool history --keychain-profile godot-kotlin` 退出 69，找不到公证凭据。需要 Developer ID Application 和有效公证配置后再验签名发行包与 LaunchServices。GitHub CLI 的认证检查退出 1，私有仓库 Actions 的运行和产物仍需读取认证。预检原始输出随归档保存。
