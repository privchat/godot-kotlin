# 4.8-stable · 双档应用包跨脚本交互

2026-12-14，macOS arm64，Apple M3 Max。以 108203a10 为基线，使用项目的应用场景路由。官方 4.8-stable 导出编辑器搭配可选后台模板。模板指纹与[快捷键批次](../stable-4.8-button-shortcut-tooltip/apps.json)相同，包内 Kotlin 库 UUID 分别与[官方模板无头导出](../stable-4.8-cross-script/README.md)的同档 UUID 一致。参考图来自[可选后台 .NET 与 Kotlin 窗口](../stable-4.8-script-rebind/README.md)，官方原版双语只验无头信号。

| 项目 | Debug | Release |
|---|---|---|
| 导出、严格本地签名检查 | 退出 0 | 退出 0 |
| 跳过 Kotlin 源文件 | 429 | 429 |
| LaunchServices 启动、单击与拖放 | 通过 | 通过 |
| Metal Mobile 安全线程 / 独立线程 | 5 帧 / 5 帧 | 5 帧 / 5 帧 |
| Metal Forward+ 安全线程 / 独立线程 | 5 帧 / 5 帧 | 5 帧 / 5 帧 |

两个包的 PCK 摘要相同，模板与动态库 UUID 分档不同。每个包启动 5 次，10 次均注册原生窗口，无应用激活、监测到的前台或指针变化、超时、重试。仅向引擎发送输入事件。包内每次换绑检查都确认按钮外点击无效、首次和再次命中、换错类型拒绝、挂回派生脚本后计数重置且攻击值为 24、释放后查找失败。实例创建和释放各四次。退出时七项清理计数均为零，回调平衡。

首次准备阶段发现导出适配器对退出表达式的匹配漏掉了像素检查，已在导出前拒绝。改为只替换退出函数入口，保留共享驱动的完整成功条件。验收副本不修改开发项目。独立复核读取压缩包中的日志、场景回执和原始图，逐张核对 960×540 左上角的 480×260 参考内容及其余纯背景，40 张图合计 20,736,000 个像素。

本次仅验证可选模板的本地应用。实体指针、正式发行包、Apple 公证和远端 Actions 没有通过本次测试获得证明。security find-identity 有效身份数为 0，notarytool 查询 godot-kotlin 退出 69，gh auth status 退出 1。需要 Developer ID Application 身份、可用的公证凭据及私有仓库 Actions 读取权限。

[双档摘要](result.json) · [导出、窗口、截图及清理记录](evidence.zip)

## 复跑

仓库根目录使用上述模板和对应绑定库，安装 Pillow，指定不存在的输出目录。离线核对使用归档，不需要重新启动应用。

```sh
GODOT_KOTLIN_WAIT_QUIET=1 python3 -B parity/macos_launchservices.py --debug-engine "$debug" --release-engine "$release" --script-rebind logs/development/stable-4.8-script-rebind --logs "$out"
python3 -B parity/script-rebind/verify_apps.py logs/development/stable-4.8-script-rebind-apps
```
