# 2026-12-15 · 计算属性和嵌套内联访问器

基于 main 的 8b18e78eb，macOS arm64，官方 Godot 4.8-stable 6b1d9928d。复现命令为 `python3 -B parity/debugger_computed_members.py <空输出目录>`。

- computed-before 在第 13 行拒绝带 @Suppress 的 getter。computed-unannotated 只移除该注解，三个断点枚举成员导致脚本返回 `17:aiifaigaigofgifaigaigofofifaigaigof`。远程接收端记录的调用次数说明观察操作修改了游戏状态。
- computed-after 使用与首次失败相同的脚本。第 25 行可见 inner → outer → kotlin_computed，随后第 31 行返回外层，第 39 行仅剩调用者。局部值分别为 8、8、17，轨迹依次为 ai、aig、aigof，返回 `17:aigof`。五个自定义 getter 显示为计算属性，普通 .get(0) 和 lambda 内同名变量仍显示 Packet。只覆盖非导出成员，未改变导出属性的读取协议。
- computed-red 保留首次主工程回归失败。旧断言要求正常返回和抛错时分别出现 agaaggagr 和 ataattatr，包含检查成员时多执行的三次 getter。现在每次只允许脚本自己读一次，分别要求 agr 和 atr，六次停点均检查计算属性占位符。
- computed-main 依次运行 python3 -B dev.py build、parity/debugger_authored_conditions.py 的 36 个既有用例（命令的 --case 取各日志文件名去掉 .log）、dev.py export-macos 和 dev.py export-macos-release。用本目录的 verify.py 离线复核 logs.zip 中的栈、局部变量、退出码、包内场景和资源释放。
- 这是专项回归，未重跑整套八步或新增 C# 对照。仅有共享图形会话，本轮未开窗口或操作鼠标，未补 GPU 证据。[签名、公证及远端 CI 预检](../stable-4.8-multi-writeback/preflight.log)仍缺 Developer ID 身份、公证配置与 Actions 读取授权。
