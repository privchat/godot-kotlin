# 4.8-stable · 两个 SubViewport 间切换精灵和 HUD

2026-12-14，macOS arm64，Apple M3 Max，基线 d3818a30c。官方普通版与 .NET 版 6b1d9928d 在无头模式验证状态和销毁。使用同源[后台引擎和模板](../stable-4.8-button-shortcut-tooltip/README.md)进行实际窗口及 GPU 读回。此次扩展验收驱动，未修改引擎或绑定。

| 工作流 | Kotlin | C# | Debug 应用 | Release 应用 |
|---|---:|---:|---:|---:|
| Metal Mobile，安全线程 | 14 | 14 | 14 | 14 |
| Metal Mobile，独立线程 | 14 | 14 | 14 | 14 |
| Metal Forward+，安全线程 | 14 | 14 | 14 | 14 |
| Metal Forward+，独立线程 | 14 | 14 | 14 | 14 |
| OpenGL Compatibility，安全线程 | 14 | 14 | 未测 | 未测 |

各格为核对通过的帧数。[结果与源文件摘要](result.json) · [窗口截图、原始日志与尝试记录](evidence.zip)

在[原八帧](../stable-4.8-viewport-apps/README.md)之后，用同一对可见的 Sprite2D 和 TextureRect 继续执行。驱动将未使用的消费者留在树外。两种语言都实际调用 configure、bind_target、paint、schedule、readback 和 unbind_target。

| 帧 | 精灵 | HUD |
|---|---|---|
| split | 48×36 黄 | 40×28 青，显示为 64×48 |
| independent | 旧视口改红 | 保持青色 |
| switched | 改绑新视口，40×28 青 | 保持青色 |
| retired | 旧视口及子节点销毁，保持青色 | 保持青色 |
| hud_only | 解绑后黑底 | 新视口变洋红 |
| all_off | 黑底 | 解绑后黑底 |

独立构造 960×540 画布，对比每个像素、原始字节摘要和 PNG，合计 130,636,800 个像素。Metal 读回 RGB，OpenGL 读回 RGBA，后者额外要求整帧 alpha 为 255。检查两路源纹理 RID 不同、新源 RID 稳定、节点释放、脚本实例与持有计数归零。独立线程仍属引擎实验功能。

两档应用经 LaunchServices 启动，日志确认包内场景路由、进程内单击和拖放、回调平衡及清理。两档 PCK 相同，绑定 UUID 分别与[同批官方无头产品](../stable-4.8-inspector-single/README.md)相符。测试包加入验收场景，PCK 不与正式包比较。初次 Mobile 安全线程及应用部分尝试因桌面状态改变未计入，见 desktop-mobile-safe 和各 attempt 目录。最终各次均未激活、前台应用和指针位置保持不变。未操作实体键鼠。

## 复核

下列离线检查同时验证原生窗口记录、逐像素画面、点击拖放和清理，需要 Pillow。

```sh
e=logs/development/stable-4.8-viewport-switch
(cd "$e" && shasum -a 256 -c SHA256SUMS)
d=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$d"
python3 -B parity/viewport-render-target/verify.py "$d"
```

重新运行使用原八帧文档中的四组参考和双档导出命令，在相同输出根目录另运行下列对照。全部使用已验证的被动构建。

```sh
python3 -B parity/macos_video_reference.py --engine "$engine" --mono-engine "$mono_engine" \
  --official-mono-app "$mono" --case viewport-target --renderer gl_compatibility \
  --render-thread safe --logs "$work/ref-gl_compatibility-safe"
```

本轮核验未发现有效代码签名身份，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。正式签名及公证需 Developer ID Application 和有效公证配置，远端 Apple Silicon CI 需读取私有仓库 Actions 的权限。上述窗口不证明正式发行签名、实体输入、Vulkan 或真机 XR。
