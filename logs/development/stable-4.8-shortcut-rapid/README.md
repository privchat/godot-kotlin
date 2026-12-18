# 4.8-stable 快捷键分发中关闭控件

2026-12-18，基线 8b3e8a838。完整记录 12 次无头运行，均退出 0。Kotlin 与 C# 分别绑定 Button 和 F2，公共 GDScript 通过 Viewport.push_input 注入按下和释放。先将全局按钮排入候选，再由焦点作用域内的处理器改变状态。逐项检查处理器执行一次、原事件命中次数、恢复后新事件命中一次。删除用例还要求旧对象已释放。

| 编辑器 | 首次按键仍触发的变更 | 不变对照 / 同名替换 / 恢复后 |
|---|---|---|
| 官方 6b1d9928d | 禁用快捷键、暂停、重挂、按钮或父面板延迟删除、限制作用域、释放作用域 | 1 / 0 / 1 |
| prior 旧补丁 | 按钮或父面板延迟删除 | 1 / 0 / 1 |
| 当前补丁 | 无 | 1 / 0 / 1 |

每组含双语言 × safe、separate。补丁仅改变引擎全局候选回放，未修改官方二进制。源码使用本地离屏构建底座，未启用离屏 Metal 环境开关。未覆盖实体按键、系统窗口关闭及 GPU 呈现。

从仓库根目录运行 `python3 -B parity/shortcut-context/rapid.py BUILD_BIN OFFICIAL_MONO_APP NEW_LOG_DIR`。BUILD_BIN 使用带 shortcut-context-lifetime.patch 的普通和 Mono 编辑器，BUILD_NAME=kotlin_passive，platform=macos arch=arm64 target=editor metal=yes vulkan=no。旧补丁取 8b3e8a838 同路径文件。归档复核用 `python3 -B parity/shortcut-context/verify_rapid.py logs/development/stable-4.8-shortcut-rapid --prior`，在本目录运行 `shasum -a 256 -c SHA256SUMS`。
