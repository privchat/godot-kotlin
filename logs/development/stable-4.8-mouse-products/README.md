# 双档导出包的点击和拖放

基线 6a35ea754，2026-12-19。使用官方 stable 导出工具和[本地离屏 Metal 模板](../stable-4.8-touch-metal-products/README.md)。测试项目临时副本的 mouse_probe 场景使用子视口，保留包内清理检查。导出后移开源项目再运行。[日志、图像及两份报告](runs.zip)。

```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --mouse --canvas-bin "$b/engine/bin" --logs "$b/mouse-prod1"
python3 parity/touch_canvas.py --mouse --bin "$b/engine/bin" --sdk "$b/touch-net/Godot_mono.app" --logs "$b/mouse-off4"
```

两档导出退出 0，各跳过 429 个 Kotlin 源文件。内置绑定 UUID 分别为 25084F26-F3C8-3E33-BE2E-6C0C86599FDF 和 7F4C4043-EA71-3A00-9060-B9B1B65F9416，与各自部署库一致。两档本地 codesign 验证通过，不代表 Developer ID 签名或公证。

Debug、Release 各跑 Mobile 和 Forward+ 的 safe、separate 两种线程模式，8 次退出 0。点击 (20,20) 一次，拖放 (20,30) 至 (50,40)。七项清理计数全部为零，连接平衡。逐次比对[原 C# 记录](../stable-4.8-mouse-canvas/README.md)，并重跑 Kotlin 和 C# 编辑器共 8 次，核对本轮 C# 记录。8 次包内事件和 960×540 PNG 均与对应 C# 输出一致。尚未验证系统窗口输入、LaunchServices 和官方未修改模板的实际呈现。
