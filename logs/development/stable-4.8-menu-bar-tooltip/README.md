# Godot 4.8-stable 游戏内菜单栏与同名菜单

官方普通版和 .NET 版（`6b1d9928d`）在无头环境下均复现同名菜单重排错误。三个菜单显示相同标题，第二个隐藏、第一个禁用。把第二个移到最前方，再跨过非菜单节点移动到末尾。原版的弹出节点顺序正确，提示、隐藏和禁用状态却留给了错误的节点。原版日志的 `passed=true` 表示成功重现，判断缺陷请看 `stale=true`。

[可选引擎补丁](../../../patches/godot-4.8-stable/menu-bar-popup-identity.patch) 按 PopupMenu 实例 ID 定位缓存项，同步重排和删除后的活动、选中与焦点索引。重绘时沿用 [Viewport 刷新接口](../../../patches/godot-4.8-stable/inspector-resource-tooltip-refresh.patch)，在布局完成后重新命中指针下的菜单。官方发行包和工具锁保持原样。

## 窗口实测

[MenuBar 双语结果](result.json) · [标签页和弹出菜单复验](tabs.json) · [原始日志、补丁和截图](window-logs.zip)

- 在 Apple M3 Max 上分别用 Kotlin 和 C# 运行 Metal Mobile 和 Forward+。每种组合对照修复前后，共 8 次 MenuBar 窗口运行。使用 Godot 绘制的游戏内菜单栏和非嵌入式提示窗，不包含 macOS 全局菜单。
- 两种布局均检查未命中项更新时保留当前弹窗。修复前修改当前项后仍可看到旧文案。修复后验证原位更新、隐藏与恢复、重排、标题缩短与展开、删除、清空、重新进入与离开释放。左到右布局读取初始、更新和换项后的 GPU 弹窗图像，双语对应 PNG 摘要一致。右到左布局检查实际弹窗文字和实例生命周期。
- 归档的 rtl 目录保留补测最初的失败。删除菜单使右到左布局发生重排，同一视口位置对应的局部横坐标由 429 变为 355。旧测试使用旧局部坐标返回，已越过菜单。matrix 目录记录改为返回原视口位置后的结果，保留清空、恢复和退出销毁断言。
- 同一 Kotlin 绑定和 C# 脚本另用标签页专项的原对照引擎复跑 TabContainer 与 PopupMenu。两组测试均由后台观察程序核对未激活、前台应用及系统指针位置不变。使用进程内输入，实体鼠标手感待验。

## 复验

从锁定源码分别应用归档中的 before.patch 和 after.patch（两份完整差异，分别应用）。构建 macOS arm64 editor，Metal 开启、Vulkan 关闭，BUILD_NAME=kotlin_passive，普通版和 module_mono_enabled=yes 各一份。先部署当前 Debug 绑定，再运行以下命令。

```sh
python3 -B parity/menu-bar-tooltip/run.py \
  --before /path/to/before --before-mono /path/to/before-mono \
  --after /path/to/after --after-mono /path/to/after-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /path/to/new-directory
```

## 发布条件

本机有效签名身份数量为 0，公证工具找不到 godot-kotlin 配置（退出 69），GitHub CLI 认证检查退出 1。需要 Developer ID Application 身份、公证配置和对应仓库 Actions 读取权限。正常 Git 推送不能证明远端 Apple Silicon CI 成功。

## 官方导出

以 feb58964b 为基础，加入本次双语夹具。依次运行 `python3 -B dev.py export-macos-release` 和 `python3 -B dev.py export-macos`，均退出 0。两份官方模板应用各通过 65 个包内探针，PCK 相同、绑定 UUID 不同，未打入 Kotlin 源码，Kotlin/Native 检查通过且未链接 JVM。窗口夹具使用的 Debug 库与本次部署摘要相同。另用相同来源的 Release 库在临时项目无头验证同名菜单顺序，原版复现、修复版通过，见窗口归档 release-probe.log。官方导出包没有加入可选引擎补丁。

[双档结果](exports.json) · [构建、产物与运行日志](export-logs.zip) · [本次输入和归档校验值](SHA256SUMS)。此前的[全量无头分段回归](../stable-4.8-graph-drag-targets/full-ci.json)按当时的被测提交保留，本次复跑范围为菜单专项、标签页回归和双档导出。
