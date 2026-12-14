# 4.8-stable · Kotlin/Native Worker.execute 调试插桩

2026-12-14，main 基线 407243910，Kotlin/Native 2.4.21，Apple M3 Max。官方 Godot 4.8-stable 6b1d9928d 普通版与 .NET 版用于无头对照。Metal 窗口与后台专项应用沿用[同源非激活构建](../stable-4.8-shortcut-context/inputs.json)。

## 缺陷

[上轮首次构建](../stable-4.8-xr-publication/README.md)中，原本不捕获外层变量的多行任务被编译器拒绝。源代码行钩子为快照读取 reader 和 worker，IR 插桩又为存储回调捕获 godotFrameToken。独立函数引用曾绕开这个问题。本轮恢复同一个 XR 任务的原始多行写法，生成的 Kotlin 文件在第 66、67 行仍包含完整的插桩输入。

调试插件按解析后的 kotlin.native.concurrent.Worker.execute 识别 job。只有该任务不继承调用者帧令牌。它的行钩子保留任务参数和内部局部变量，去掉快照额外带入的外部引用。producer 保留正常的捕获行为。作者实际读取外层变量仍由 Kotlin/Native 拒绝。

## 编译与调试证据

[调试归档](debugger.zip)包括生成源码、编译命令、退出码、KLIB IR、远程回调和编辑器日志。

|用例|观测|
|---|---|
|同一尾随任务，保留行钩子但不加载 IR 插件|编译退出 1，两处 outer 均由快照引入|
|尾随任务、具名 job 调换实参顺序、隐式 it|编译均退出 0。各有两处行钩子，参数保留两次，初始化后的 local 保留一次，外层 outer 只由 producer 读取|
|任务显式使用 local + outer|编译退出 1，仅指向作者读取 outer 的位置|
|实际存储回调|同源、跨脚本、独立帧、PSI 签名、对象与数学接收者六组共 25 次远程停点。游戏与接收端均退出 0|
|编辑器三次运行|CodeEdit 标记分别命中 2、1、0 次，结束后帧为空|
|终端调试|断点与跨语言单步、lazy 三次停点、try 七次有序停点、布尔表达式与局部变量检查通过|

这是任务编译与快照隔离验证。工作线程本身能否在 Godot 编辑器中独立暂停和单步不在本次结论内。此次只处理直接传入的任务 lambda，不推断其他 Native 内建调用的约束。

## 双档实测

[后台窗口与路由](windows.zip)中的 Kotlin、C#、Debug 应用和 Release 应用各跑 safe 与 separate，八个状态共 64 帧。线程中途发布配置时各记录 paired=1、declined_calls=0。C# 临时反例恢复旧读法，错误交付被检出并退出 1。两个基础 LaunchServices 窗口均通过单击、拖放和清理。计入的窗口均未激活且前台应用、指针位置不变。

[构建、官方导出与原生门禁](products.zip)记录 Debug 和 Release 各通过 65 个场景，排除 429 份 Kotlin 源文件，PCK 摘要一致。绑定 UUID 分别为 FBDF7736-5040-302F-BDC8-007FF09A29FC 和 95C07ABB-29BB-3B33-BE73-E96358DCD0EF。九类 JVM 回归均被拒绝，输入还原后检查通过，双档未链接 JVM。

## 运行复验

已将编译检查接入 dev.py check，并单独运行该检查。未重跑八阶段全量 CI。双语窗口按[并发发布复验步骤](../stable-4.8-xr-publication/README.md)执行，含临时 C# 负对照。测试不发送系统输入。四次双语参考窗口尝试期间观察到桌面变化，均未激活，单独归档并从通过样本剔除。

~~~sh
python3 -Bu dev.py build-release
python3 -Bu -c 'import dev; dev.verify_worker_debug()'
for name in stored-lambda-snapshot foreign-stored-lambda-snapshot detached-stored-lambda-frame detached-psi-signature-callbacks detached-object-receiver-callbacks detached-math-receiver-callback; do
  python3 -B parity/debugger_authored_conditions.py --case "$name" --log "$D/$name.log"
done
python3 -Bu -c 'import dev; dev.verify_debugger_lazy(); dev.verify_debugger_try_continuations(); dev.verify_debugger_break(); dev.verify_editor_headless_breakpoints()'
E=logs/development/stable-4.8-worker-debug
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/check_worker_debug.py "$E/debugger.zip"
python3 -B parity/verify_xr_threads.py "$E"
~~~

D 为可写日志目录。归档中 workflow/first-build.log 来自上轮原始失败。

## 发布条件

[预检](preflight.log)显示有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式发布仍需 Developer ID Application 证书和私钥、有效公证配置及私有仓库 Actions 读取权限。
