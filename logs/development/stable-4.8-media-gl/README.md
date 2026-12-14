# Godot 4.8-stable · 视频、材质和控件绘制

2026-12-14，主目录 main，基线 5a67be545，Godot 6b1d9928d，Apple M3 Max。调整测试脚本、包内驱动和验收方法，未改 Kotlin/Native 运行库或官方引擎。官方普通版与 .NET 版均先做签名校验，再无头运行。GPU 另用同提交的非激活式引擎和导出模板，覆盖 OpenGL Compatibility、Metal Mobile 与 Metal Forward+ 各自的 safe、separate。独立线程在 4.8 仍为实验功能。

| 场景 | 同一模式下的判据 | 每次读回 |
|---|---|---:|
| VideoStreamPlayback | 逐像素核对红绿、蓝白双帧和解绑后全透明，包括角点。首个增量为零、后续推进及结束信号均需符合约定 | 3 |
| Shader 默认采样器数组 | 两槽初值、赋值、清首槽、重绑、清尾槽、释放 | 6 |
| ImageTexture3D | 上传、空输入拒绝并保留原图、反向重建、清空，检查切片与纹理引用 | 4 |
| NodePath 精灵纹理 | 空图、共享白色渐变、拒绝后保留、替换左图并清右图、清空 | 5 |
| NodePath 材质覆盖 | 两个网格的底色、共享覆盖、拒绝、替换、恢复底色 | 5 |
| StyleBox | 上下标签的两个色带在替换、还原、销毁后每色分别为 16、8、16、0 个像素 | 4 |
| VisualShader | 中央区域生成、编辑、移除后 alpha 依次为 96、64、255，外围透明 | 3 |

[双语原始记录](pairs.zip)包含 42 组，每组两次官方无头和两个真实后台窗口。所有官方无头输出分别核对本语言窗口。视频脚本释放观测保留 C# 包装对象回收时序与 Kotlin 立即释放的既有合同差异。无头结果不计作像素证据。跨渲染器不要求 PNG 相同，同一模式中必须同时匹配原始像素和 PNG 摘要。两个 NodePath 工作流依据脚本保留 RGB 误差小于 0.035、alpha 精确相等的理论色检查，跨语言图像仍须逐字节一致。

## 三维纹理释放

首次 OpenGL 独立线程双语均退出 1，四张读回图正确，但第 0、2 轮清空切片数组后立即检查释放失败。见 [headless.zip](headless.zip) 的 old-volume/gl_compatibility-separate。引擎 servers/rendering/rendering_server_default.h 的 FUNCRIDTEX6 可将持有 Image 引用的参数留在渲染队列。现在仅在 GPU 的两次有效上传后记录仍存活的源图数，调用 RenderingServer.force_sync() 再检查所有弱引用。保留未上传轮次、像素及纹理生命周期断言。最终该模式下两种语言均在同步前各有两张存活，同步后全释放。其他五种模式的双语窗口同步前均为零。前三组旧驱动结果已隔离并用最终驱动复跑。

## 官方导出与范围

官方 Debug、Release 两次导出均退出 0，各 65 个场景通过，回调平衡、七项计数归零，排除 429 份 Kotlin 源码。引擎诊断分别为 268 和 228 行，含预期拒绝。Debug 首次比较遇到上次导出的项目摘要，Release 随后对当前两包完成比较。PCK 均为 1,369,096 字节，SHA-256 为 `2684e1a95186de1926acf918143a19d336b8ec13c2374585cbda54facc0c25e8`。两份 arm64 绑定 UUID 分别为 1621F6FB-CEEB-3B7D-8E06-AE65D79D96F0 与 F911D76A-0064-32E7-AA96-E08BF7F6529D。严格本地签名与动态链接检查通过，未链接 JVM。headless.zip 同时保留临时包内场景的 7 次无头正例和无设备时强制要求 OpenGL 或 RenderingDevice 的 14 次退出 1。各次清理均有记录。

本批对更新的测试重跑了专项和两档完整包内回归。[上一批官方 C# 全组](../stable-4.8-inspector-scalars/README.md)及[八阶段回归](../stable-4.8-main-ci/README.md)保留原基线，未计作本批新跑。实体输入、Vulkan、XR 真机及其他 GPU 仍需各自环境。

## 发布条件

[预检](preflight.log)记录有效签名身份 0，godot-kotlin 配置的 notarytool 查询退出 69，gh auth status 退出 1。正式发布需要 Developer ID Application 身份和私钥、可用公证配置，签名公证后再验证发行包。远端 CI 还需要同一提交的 Actions 读取权限、运行记录和产物摘要。SSH 推送和本地签名不能证明这两项已通过。

## 复验命令

在仓库根目录，使用 Python 3.11+ 和 Pillow。离线验证按归档日志重算行为、退出码、设备、帧哈希、清理和包内场景清单。每个组合以 C# 图像解码复核像素，再检查另三份 PNG 摘要与其完全相同。

```sh
E=logs/development/stable-4.8-media-gl
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_media_matrix.py "$E"
```

实跑需已部署的两档绑定。P 指向配套非激活版引擎与模板目录，MONO_APP 指向锁定的官方 .NET 应用。D 为新的临时目录。保留同一绑定且不重新部署，直接调用 dev.export_macos 进行官方无头导出。

```sh
set -e
D=$(mktemp -d)
export GODOT_KOTLIN_WAIT_QUIET=1
for m in gl_compatibility mobile forward_plus; do
  for t in safe separate; do
    for c in video shader-default-texture volume-texture path-sprite-texture path-material-overrides stylebox visual-shader; do
      python3 -B parity/macos_video_reference.py --engine "$P/ordinary" --mono-engine "$P/mono" \
        --official-mono-app "$MONO_APP" --logs "$D/$m-$t/$c" --case "$c" --renderer "$m" --render-thread "$t"
    done
  done
done
python3 -B parity/macos_launchservices.py --media "$D" --debug-engine "$P/debug" --release-engine "$P/release" --logs "$D/apps"
python3 -B -c 'import dev; dev.export_macos(release=False)'
python3 -B -c 'import dev; dev.export_macos(release=True)'
```

## 后台应用结果

[首轮窗口包](first-apps.zip)的 Release 通过，Debug 有两组 Shader 默认采样器场景在三次观察中遇到前台切换，分别为 Mobile safe、Forward+ separate。应用未激活，子进程均退出 0，但整轮判为失败。只对合格子进程遇到桌面变化的情形延长重试上限至八次，保留所有尝试，重新导出并完整复跑两档。未放宽前台、指针、退出码和帧判据。

[最终应用](apps.zip)两档均通过。使用相同部署库，在临时导出工程中将六个 SceneTree 驱动接入场景路由，资源往返写 user://。第七个视频场景直接使用主工程。两档此轮 PCK 均为 1,419,272 字节，SHA-256 为 17ad6aa82a6f5f66c508d437c0b2555f970a487723bfab9a06678b0c64f0bbb5。每档 42 个场景窗口和一次进程内单击、拖放。84 个双语参考窗口与 86 个包内窗口均有未激活、前台与指针不变、未超时和退出 0 的观察。参考另排除 24 次桌面变化，应用另排除 15 次，均未激活。共 30 帧 × 6 种模式 × 4 个来源，720 张图通过离线复核。应用包阶段的两次启动截图另计。

官方包内 Release 的 callable_probe 最后一条清理输出被原生日志插入，复核仅去除带 [godot-kotlin] 前缀的原生诊断后重组该行，同时保留退出码和独立结构化清理记录核对。
