# P0-12 · 异步纹理读回的线程归属

2026-12-18，macOS arm64，基于 bb63afcee 加本批修改。工作区已有 debug_store.kt 空白差异。官方 Godot 4.8-stable 6b1d9928d 双档导出，各 65 个场景通过。首个 Debug 导出时旧 Release 尚未替换，故最后复跑 Debug，最终两份报告交叉核对通过。

GPU 对照使用本机修正的 4.8 离屏模板和 Mono 编辑器，C# 使用官方 GodotSharp。Metal 和 MoltenVK 在同一台机器运行。离屏包按 UUID 和摘要与官方导出的 Kotlin 绑定核对。未证明官方原生窗口呈现、其他物理设备或 XR。

每次 texture_round 在注册前取调用线程 ID，初始两次、更新一次回调先核对当前 ID。异线程拒绝写入快照并记录错误。日志逐条核对所属线程、字节数、回调次数、读回内容和清理结果。渲染线程独立时，回调仍回到调用线程。范围限定为本地 RenderingDevice 的这三次请求，不推断所有 GPU 队列的线程模型。

两个后端 × 两种线程模式 × 三个执行环境（C#、Kotlin Debug、Kotlin Release）× 106 轮（46 基础与扩展、36 整数、24 归一化）共 1272 轮、3816 次回调。离屏拖放另核对 112 张 PNG、224 份快照。旧版 12 份仅有渲染线程记录的日志都被新规则拒绝。13 项窗口驱动测试通过，包括 8 个异常回调输入。首轮输出目录已存在，未进入设备测试，换空目录后两后端退出码均为 0。复跑脚本已加目录检查。

在仓库根执行以下命令。设备依赖同前一轮 [渲染线程对照](../stable-4.8-render-threads/README.md)，重跑须选择空输出路径。归档回放只需最后两条。

```sh
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
zsh logs/development/stable-4.8-mip-owner/run.sh
python3 -B parity/test_window_mips.py -v
python3 -B logs/development/stable-4.8-mip-owner/verify.py
```

preflight.txt 记录单控制台、未配置独立桌面、无有效签名身份、缺公证配置、gh 未认证。未启动原生窗口，未签发或公证发布包，未核实远端 Actions。
