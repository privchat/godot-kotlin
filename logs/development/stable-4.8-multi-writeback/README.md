# 4.8-stable 多索引复合赋值调试

基线 `9d359522b`，macOS arm64，官方 Godot 4.8-stable `6b1d9928d` 无头远程调试器。复现命令为 `python3 -B parity/debugger_multi_writebacks.py "$(mktemp -d)" --case minus_long`，在旧插件上用本批测试脚本执行。去掉末尾的 `--case minus_long` 可运行全部用例。

旧插件只刷新单下标。在 `board[row(), column(), page()] -= …` 进入 set 前，调用者 observed 仍显示 200。三个下标依次加 1、10、100，get 加 2，右值加 1，此时应为 314。程序本身返回 316 正确。修复后按顺序比对 get/set 缓存接收者和全部下标，确认同一组临时变量后才在末参数求值完毕时刷新。轨迹 `rcagzps` 验证下标、读取、右值、运算及写入各执行一次。

六种数值类型乘五种运算，逐组检查局部、属性和三下标路径，共 240 个停点。仅覆盖同文件、非内联、显式缓存的形态。归档中 multi-before 为旧插件反例，multi-after 为新插件，multi-main 为主项目构建及相关回归。用 `python3 -B logs/development/stable-4.8-multi-writeback/verify.py` 离线复核。

preflight.log 首行为 console 会话数，随后为有效签名身份数量、公证配置 godot-kotlin 和 gh auth status 退出码。只有一个共享桌面，未运行窗口及 GPU 专项。需独立图形会话、Developer ID Application 证书及私钥、有效公证配置与仓库 Actions 读取权限。未重跑全量八步或官方 C# 对照。

主工程 dev.py build、19 个相关远程调试用例、dev.py export-macos 和 export-macos-release 均退出 0。双档各 65 个场景通过，PCK 摘要相同，绑定库 UUID 不同。
