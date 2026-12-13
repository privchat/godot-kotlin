# macOS 导出应用中的游戏内菜单操作

在 godot-kotlin `eb9f1ec62` 上新增可选 `--menu-actions`。探针只放入临时导出副本。官方 4.8-stable 编辑器负责导出，窗口使用同源后台模板。四个后台二进制均基于锁定的 `6b1d9928d` 加同一组补丁。对照采用[上一批的普通和 Mono 引擎](../stable-4.8-menu-bar-tooltip/result.json)，C# SDK 来自校验签名的官方 .NET 应用。

## 实际动作

两个菜单都显示 Actions，共用 F6。装备（10）已禁用，邀请（11）可用。按 F6，交换顺序，再按 F6。随后隐藏邀请，按 F6，此时不应触发任何动作。恢复显示，点击菜单和 Invite，释放节点再按 F6。

| 环境 | 结果 |
|---|---|
| [修复前](before.json) | 双语和 Metal 两后端均退出 1。收到 11、10、10、11，重排后和隐藏后均错误触发禁用项。点击选中和释放单独通过。 |
| [可选修复引擎](pair.json) | 双语和两后端均退出 0。收到 11、11、11，隐藏和销毁后无事件。 |
| [后台导出应用](apps.json) | Debug、Release 分别在 Mobile、Forward+ 上经 LaunchServices 启动。每次 960×540，未激活，前台应用和实体指针未变。两个模板包的 PCK 相同，各自绑定 UUID 与[官方模板导出](../stable-4.8-menu-bar-tooltip/exports.json)对应。 |
| [逐帧与清理核对](verification.json) | 每窗对比拖放、键盘和触控流程后的子视口、展开的菜单共三张完整 PNG。每张与同后端 Kotlin、C# 摘要一致。每窗脚本实例创建和释放均为 7，存活为零。两档详细导出日志均无孤立或未回收的名称。 |

首轮重验的 Kotlin Forward+ 拖放截图多出悬停提示。原始差异见归档 race/pair。测试现在先断言落点，再注入移出目标的动作并确认目标失去悬停，最后比对整帧。未裁剪图片或放宽摘要判断。

[原始证据和引擎差异](evidence.zip) · [输入与产物摘要](SHA256SUMS)

## 复跑

按[后台模板参数](../stable-4.8-integrated-input/README.md)分别在干净的锁定源码上应用归档里的 before.patch 和 debug-source.patch 构建对照与修复版，后者另建 template_debug、template_release。使用未占用的 OUT 目录。第一条命令预期退出 1，验证脚本要求四条指定的错误动作序列。

```sh
python3 -B parity/macos_input_pair.py --menu-actions --engine "$BEFORE" --mono "$BEFORE_MONO" --official-mono-app "$MONO_APP" --logs "$OUT/before"
python3 -B parity/macos_input_pair.py --menu-actions --engine "$AFTER" --mono "$AFTER_MONO" --official-mono-app "$MONO_APP" --logs "$OUT/pair"
python3 -B parity/macos_launchservices.py --menu-actions --debug-engine "$DEBUG" --release-engine "$RELEASE" --logs "$OUT/apps"
python3 -B parity/menu-bar-tooltip/verify_apps.py "$OUT"
```

## 发布条件

覆盖游戏内嵌菜单和进程内事件。未测试系统全局菜单和实体输入。诊断包使用本机临时签名。有效签名身份为 0，公证工具找不到 godot-kotlin 配置（退出 69），GitHub CLI 认证退出 1。正式包仍需 Developer ID Application 身份、公证配置和私有 Actions 读取权限。
