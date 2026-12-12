# Godot 4.8-stable macOS 后台窗口与 Metal

在 macOS ARM64 的 Apple M3 Max 上，以 Godot 源码提交 `6b1d9928daae3867beddb1110a99468b4b09cf34` 构建测试编辑器。它采用两份可选补丁和独立的编辑器配置。第一份在启用 `GODOT_KOTLIN_PASSIVE_WINDOW` 时禁止测试窗口激活应用、捕获或重定位系统指针。第二份在显式指定标记文件时记录预览线程进入与解除等待，渲染和取消逻辑沿用引擎源码。AppKit 观察器监听应用激活并采样测试前后的系统指针和前台进程。七项验收的观察结果均为测试进程未激活、前台进程和指针采样前后一致。最后重验断点槽时，观察器仍未见测试进程激活，并记录了前台进程和指针采样的变化。引擎摘要和两轮退出码见清单。

| 流程 | 验收 |
|---|---|
| MultiMesh | 真实 Metal RenderingDevice 读回 Kotlin 写入的逐实例 2D／3D 变换、颜色与自定义分量。补齐渲染实例的底层网格后，原有 AABB 清理诊断消失。 |
| 视频 | 通过 Kotlin 播放回调交付纹理和 VideoStreamPlayer，读回两帧 SubViewport 的红绿以及蓝白像素。 |
| 原版预览 | 编辑器内置纹理生成器异步交付预览，再次请求命中同一纹理。内置网格生成器等待离屏绘制后读回红色立方体。 |
| 预览停止 | Metal 初始化后关闭常规绘制循环，网格预览线程进入绘制等待。退出请求时仍在等待，随后解除等待，进程在观察期限内退出 0。 |
| 应用窗口 | 在真实 macOS 窗口内向引擎输入队列注入单击和拖放。Kotlin 目标收到载荷，窗口保存自己的帧并通过实例与引用清理。 |
| 原生菜单 | macOS DisplayServer 与 NativeMenu 的六种回调读回、替换、释放用例通过。 |
| 断点槽 | 在可见布局的 CodeEdit 内注入六次槽位点击，原生断点面板与三次远程运行一致。共五次 Kotlin 停点，包含注释行不停车和撤销一个停点的对照。后台续跑触发 Continue 按钮原有绑定。 |

正式版的原样应用在显示主窗口时会请求激活，`open -g` 仍有此路径。官方发行包的 LaunchServices 窗口、系统指针经过原生子窗口、Gizmo 拖拽及原生对话框仍需独立图形会话。后台 FileSystem 提示框专项已保留红档，真实窗口中的合成 motion 未完成提示框出现及隐藏，官方无头 FileSystem 菜单对照通过。Godot 的 Metal 驱动明确拒绝 VRS attachment，XR VRS 格式派发仍需支持该能力的渲染后端和设备。

发布预检返回零个可用代码签名身份，`godot-kotlin` 公证配置缺失，GitHub CLI 缺少读取私有 Actions 的认证。已验证本机应用的临时签名与 Git SSH 传输，发布签名、公证、远端运行及产物追溯继续待验。

## 复验

当前运行器还使用第三份可选补丁，补验 FileSystem 悬停与原生 Connections 子窗口。下方两份补丁是本页归档的构建输入。 [最新复验步骤](../stable-4.8-native-pointer/README.md)

在独立的上游源码目录应用两份补丁后构建。运行器从主目录复制验收项目和断点源码到临时目录，并给该进程使用独立的用户目录。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j8
python3 parity/macos_passive.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --logs /tmp/godot-passive-results
```

[结果与产物哈希](manifest.json) · [原始日志与验收图](raw-logs.zip)
