# 4.8-stable · 脚本对象的属性访问器

基线 99d98e761，macOS arm64，官方 Godot 6b1d9928d，无头远程调试。

- sa-before 在生成的 internal 调试桥接方法上编译失败，推断返回类型泄露文件私有 Packet。动态字段桥接改用 Any?，实际字段可保持私有。
- sa-old 仅将 Packet 改为 internal 以单独复现调试副作用。旧版未在内联访问器内部停止，调用者停点枚举成员时多执行两个 getter，结果为 12:true:sgsggg。对于有显式动态类型且紧接 get() 的计算属性，现在显示 <computed property>，不为其生成读取方法。未覆盖带初始化器、注解或其他语法的所有计算属性。
- sa-fix 使用原始私有类型，普通和内联成员及成员扩展共四条路径。每条在两次 setter、两次 getter 分别断点并单步，再停在调用者，核对 9 个停点，结果均为 12:true:sgsg。检查调用者行、属性栈帧、接收者、可空入参、局部值及逐次副作用。脚本内普通顶层 final 类只显示类型或空值，不保留对象。

在项目根目录复跑

```sh
python3 -B parity/debugger_script_accessors.py "$(mktemp -d)"
python3 -B logs/development/stable-4.8-script-accessors/verify.py
```

未复跑完整八步和 C# 对照。当前仅有共享桌面，未启动真实窗口，不计为 GPU 验收。签名、公证及 Actions 条件见[环境记录](../stable-4.8-multi-writeback/README.md)。

主工程 dev.py build、36 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。两档各 65 个场景通过，清理计数为零，PCK 摘要一致，绑定库 UUID 不同。
