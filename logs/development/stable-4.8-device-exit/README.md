# 4.8-stable 局部设备退出复验

基于 f34f5521d，修改 KotlinComputeReadback 示例和 C# 对照脚本。修复前用归档 early.gd 释放在树节点后，设备 ID 仍有效（early-before.log），探针自行回收遗留设备。修复后同一检查为 false，退出 0。此处验证脚本主动释放，不承诺引擎自动回收任意局部设备。

- 官方 6b1d9928d 依次运行 python3 dev.py build、export-macos、export-macos-release。两档各 65 场景。官方无头编辑器双语验证无设备拒绝路径。
- GPU 采用[同一组可选补丁](../stable-4.8-language-snapshots/README.md)和 Apple M3 Max。用 export_metal.py 的 --debug、--release、--mono 和 --official-mono-app 指向对应模板和编辑器。safe 与 separate 逐项对比 Kotlin 和 C# 的空闲移出、重新入树后带请求移出、再次入树带请求销毁。局部设备失效，共享设备保持可用。每次未同步请求均在退出回调中同步并返回一次正确数据。
- 将 parity/compute-readback/exit_pending.gd 放在各语言测试项目根，设置 GODOT_KOTLIN_HEADLESS_METAL=1，分别运行对应编辑器 --headless --path 项目 --render-thread safe 或 separate --script res://exit_pending.gd --quit-after 60。四次均先提交后退出，回调一次、字节匹配、关闭成功。early-red-managed 两份日志保留旧驱动误选 Kotlin 脚本且退出 0 的反例。改按项目文件识别，复核时拒绝错误日志与缺失标记。
- 用 python3 -B logs/development/stable-4.8-device-exit/verify.py 核对归档。未测试窗口关闭或交换链，未重跑全量 CI。签名、公证及远端 Actions 权限见[预检](../stable-4.8-queue-snapshots/preflight.log)。
