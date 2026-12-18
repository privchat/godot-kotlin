# 4.8-stable 渲染线程实测

2026-12-18，main 4473951d8 加本批导出驱动。仅在临时测试项目中向每次 mip 测试插入 RenderingServer.call_on_render_thread 回调，记录调用线程和回调线程的 Godot ID。safe 两者相同，separate 两者不同。每次基础及扩展测试共两行且必须一致，整数和归一化测试各一行。验证渲染服务器的执行模式，未测 GPU 硬件队列或异步完成回调的线程归属。

Metal 和 MoltenVK 各跑本地修正的 Mono 编辑器 C# 对照、Debug 和 Release Kotlin 包。每个后端 3 种运行环境 × 2 种线程模式 × 4 个回调，共 24 条。无设备对照不提交渲染工作。绑定库与[本轮官方模板双档报告](../stable-4.8-watch-sums/README.md)按 UUID、摘要核对。首次探针混用缩进，脚本解析失败，首跑记录保留。修正后从头复跑。

仓库根执行 `zsh logs/development/stable-4.8-render-threads/run.sh`，需要[此前本机构建和资源](../stable-4.8-normalized-packed/README.md)，重跑须换用空输出目录。在证据目录执行 `python3 -B verify.py` 和 `shasum -a 256 -c SHA256SUMS`。复核包括缺失、同线程冒充独立线程、独立线程冒充同线程、少行、多行及线程不一致六个拒绝样例。

未在官方原生窗口或 LaunchServices 中验证。仅一个控制台会话，无独立桌面。签名身份为零，钥匙串缺 godot-kotlin 公证配置，gh 未通过认证。未执行发布或远端 CI。

复跑退出码 0。两个后端各 12 条 caller=1 render=1 和 12 条 caller=1 render=5。复核 112 张嵌入窗口图像、224 份快照及 8 × 55 项纹理检查通过。
