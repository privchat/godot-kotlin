# 4.8-stable 方法回调、断开与重新连接

2026-12-14，macOS arm64。以 main 的 26181d954 为起点。此前[连续八步无头 CI](../stable-4.8-main-ci/README.md)的结果仅适用于当时版本。此次针对绑定变化重跑构建、信号相关场景、完整官方 C# 对照、原生依赖、双档导出和实际窗口交互。headless.zip 内 inputs.json 给出变更文件摘要。

## 复现和判定

原驱动每次用 Kotlin 创建独立闭包，C# 则传入同一个接收者的方法。第二次连接时前者成功，保留两个监听者，报告零参数。后者拒绝重复连接，错误码 31，保留一个监听者，报告一个参数。两端原始记录保存在 headless.zip 的 before/ 下。

新增 `Godot.methodCallable`，用当前脚本实例和未绑定方法作为身份。只支持主线程上的无参及单 Long 参数、返回 Unit 的方法。独立闭包继续分别投递。方法引用共享生命周期，显式释放会使所有别名失效。脚本替换后，同一个节点的新脚本有独立注册。无头生命周期探针查询 512 次并覆盖错误参数、释放、换绑及销毁。四项创建和释放计数均为 4。

双语驱动要求 `OWN_LANG_DUP second=31 explicit=1 args=1 valid=true` 和 `OWN_LANG_CALLS hits=13 fresh=true remaining=0`。重复连接的四个预期错误按目标分别计数，每种必须恰好一次。该探针仍有一处差异，C# 的事件桥在开始时自动连接，Kotlin 没有这条内部连接。

## 复验命令

在仓库根目录执行。普通版、.NET 编辑器和导出模板锁定官方 6b1d9928d。archive 为官方 .NET 压缩包，mono_app 为解包后的官方应用。另需基于相同提交的可选后台窗口引擎与模板，p 中的 ordinary、mono、debug、release 指向各自可执行文件。out 取新的绝对目录。

```sh
python3 dev.py build-staged
python3 dev.py build-release
python3 -B -m unittest parity.test_csharp_trace_contracts
tools/Godot.app/Contents/MacOS/Godot --headless --path test-project --quit-after 600 --script "$PWD/parity/method-callback/lifetime.gd"
GODOT_KOTLIN_CSHARP_WORK="$out/managed" python3 parity/csharp_reference.py --mono-archive "$archive"
python3 dev.py verify-native-only
python3 dev.py export-macos
python3 dev.py export-macos-release
export GODOT_KOTLIN_WAIT_QUIET=1
for probe in method-callback script-rebind; do
  python3 -B parity/$probe/run.py --engine "$p/ordinary" --mono "$p/mono" --official-mono-app "$mono_app" --logs "$out/$probe"
done
python3 -B parity/macos_launchservices.py --debug-engine "$p/debug" --release-engine "$p/release" --script-rebind "$out/script-rebind" --method-callback "$out/method-callback" --logs "$out/apps"
```

## 后台窗口和 GPU

独立于官方无头测试，使用可选引擎与可选模板进行窗口测试。Godot 内部注入按钮事件，无实体鼠标操作。普通和 .NET 版分别用 Metal Mobile、Forward+ 和 safe、separate 渲染线程组合运行。方法回调和换绑各八个窗口，另有两组官方双语无头参考。

- 反复取得同一方法 32 次，单接收者、双接收者、只留第二个、全断开、一次性连接五步的累计值依次为 (10,0)、(20,10)、(20,20)、(20,20)、(30,20)。[双语参考](windows.zip)和[换绑参考](rebind.zip)保留日志、判定与原始 PNG。
- LaunchServices 运行 Debug 和 Release，每档一次点击拖放、四组方法回调与四组脚本换绑，共 18 次有效启动。按同后端同线程对照 .NET 参考，检查左上 480×260 内容和 960×540 的其余背景。两项各 40 张包内帧。[结果](apps.json)与[应用记录](apps.zip)分开保存。
- 六次观察期间前台应用或指针位置发生变化，均记录 activated=false，保留在 attempt 子目录，不计入通过数。重试后的有效启动均未激活且前台与指针位置保持不变。未验实体键鼠、正式签名应用的人工交互。

## 发布条件

本机 `security find-identity -v -p codesigning` 为 0 个有效身份，`xcrun notarytool history --keychain-profile godot-kotlin` 退出 69，`gh auth status` 退出 1。正式分发需要有效的 Developer ID Application 身份及可用的公证配置。远端 Apple Silicon CI 仍需要该仓库 Actions 读取权限，按候选提交核对运行与产物。Git SSH 推送、临时签名验证均不能证明这些条件已满足。

## 官方结果与离线复核

- [C# 对照](csharp-reference.json)退出 0，36 个共享场景中 342 行相同，13 个场景留有 30 行逐项核对的差异。209 组专项通过。相较上一版，重复连接的差异消除并新增一行回调计数。已知差异仍列为待办。
- [无头记录](headless.zip)包含六项信号关联场景、三项对照器负控、生命周期、原生依赖与双档导出。原生门禁、Debug、Release 分别用时 120、56、51 秒，退出码均为 0。每档 65 个包内场景全部退出 0，清理计数归零，未打包 Kotlin 脚本源码。核对 codesign、arm64 UUID、依赖、库与资源包 SHA-256，双档 PCK 相同。Debug 库 UUID 为 FA69F56F-A7F6-3FC3-935B-D7F656825017，Release 为 76626EE5-71A2-3AC3-9DFD-5EA43D9C3736。
- 首次离线核对把日志中的 `conn[conn_created=4` 作为一个单词，误报缺少创建计数。修正计数段解析后用原日志通过，并要求两个存活计数均为零。

在仓库根目录使用 Python 3.11+ 与 Pillow 核对，保留 Python 断言。

```sh
e=logs/development/stable-4.8-method-callback
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/method-callback/verify.py "$e"
python3 -B parity/script-rebind/verify_apps.py "$e" --method-callback
```
