# 4.8-stable · 显式返回类型的内联 getter

2026-12-15，main 基线 d9fceaa99，macOS arm64，官方 Godot 6b1d9928d 无头远程调试。运行 `python3 -B parity/debugger_typed_getters.py <空输出目录>`，在前一轮相同脚本的五个访问器上显式写出 Packet 或 Long 返回类型。三个阶段使用相同脚本、停点、栈和局部变量断言。

| 归档 | 生成的计算属性读取桥接数 | 实际停点 | 返回值 | 驱动退出码 |
|---|---:|---|---|---:|
| typed-before 基线 | 5 | 39 | 17:aigofiaifaigaigof | 1 |
| typed-after 仅改成员生成器 | 0 | 39 | 17:aigof | 1 |
| typed-fix 同时修复编译器插件 | 0 | 25、31、39 | 17:aigof | 0 |

编译器插件在已解析为 getter 的 IR 上接受冒号后的类型，仍须与块体或表达式体的分隔符匹配。第 25 行应有 inner、outer 和调用者三帧，第 31 行剩两帧，第 39 行一帧。两个普通字段仍可读取。此专项实测块体，未据此认定显式类型表达式体、扩展属性或导出属性全部通过。

typed-main 用 dev.py build、parity/debugger_authored_conditions.py --case（日志文件名去掉 .log）、dev.py export-macos 和 dev.py export-macos-release 复验。运行本目录 verify.py 可离线核对原始日志、生成代码、36 项调试回归及双档包内各 65 个场景。未重新运行整套八步和官方 C# 差异对照。

仅有共享桌面，未启动窗口，未产生 GPU 新结论。独立会话需先复验[窗口启动保护](../stable-4.8-passive-startup/README.md)。[发行预检](../stable-4.8-multi-writeback/preflight.log)记录签名身份 0 个，公证配置退出 69，GitHub CLI 认证退出 1。
