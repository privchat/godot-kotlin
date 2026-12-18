# 2026-12-18 · macOS 双档包内拖放与 Metal 离屏回归

以 d5a3b18ae 的[双语拖放驱动](../stable-4.8-virtual-drop/README.md)作为场景脚本，仅转换 SceneTree 生命周期及成员访问。包内使用相同六组预期，实际触发 Kotlin Control 虚方法。Debug、Release × safe、separate 共 24 例，原目标被裁剪后不再收到数据，恢复原目标和移动到下一目标时局部坐标正确。每轮 18 个实例全部释放。

第一次 C# 对照因设备不可用退出 1，见 no-device/cs-safe.log。在[裁剪修正组合](../stable-4.8-clip-drop/README.md)上追加 patches/godot-4.8-stable/headless-local-metal.patch，以相同参数重建 Mono editor 和两个模板。在官方 4.8-stable 编辑器导出，运行本地修正模板。复跑命令如下，变量依次指向编译目录、官方 .NET 应用和新的日志目录。

```sh
python3 -B parity/texture-async-mip-readback/export_metal.py --clip-drag \
  --debug "$BIN/godot.macos.template_debug.arm64" --release "$BIN/godot.macos.template_release.arm64" \
  --mono "$BIN/godot.macos.editor.arm64.mono" --official-mono-app "$MONO_APP" --logs "$LOGS"
```

Apple M3 Max 上，四轮各 29 个纹理用例合计 116 项。对照同后端 C# 的纹理、计算、绘制与回调快照，另验四次请求在途退出与两次关闭设备。拖放运行与 GPU 读回分进程，离屏设备不提供窗口画面证据。两个包 PCK 一致，分别按 dyld 记录核对模板及绑定 UUID。包内未带 429 份 Kotlin 源码。签名完整性检查通过，未验 Developer ID、公证或远端 CI。

归档目录执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py`。原生跨窗口投递和未修改官方模板的窗口渲染仍待独立图形会话。
