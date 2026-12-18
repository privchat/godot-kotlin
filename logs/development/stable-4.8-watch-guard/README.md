# 4.8-stable · macOS 窗口观察与清理

2026-12-18，基线 c7967da82。共享 watch.swift 的所有真实启动路径要求操作者先确认独立图形登录会话，再设置 GODOT_KOTLIN_DEDICATED_DESKTOP=1。变量仅声明条件，不能创建隔离环境。GODOT_KOTLIN_PREFLIGHT_ONLY=1 仍可在当前桌面检查构建标记，不启动应用。

此前只有启用等待空闲才在循环中检查桌面，中途变化可能被首尾相同掩盖。现在启动前必须能读到前台进程和指针，运行中按 25 毫秒循环及激活通知取样。任一采样变化或读取失败都保留，之后恢复不清除。短于采样间隔的指针瞬移仍可能漏检。

LaunchServices 同路径已有实例时拒绝启动；运行期间发现多个注册或进程号替换时判失败，不按路径批量退出应用。超时或激活时只对启动后观察到的单一实例请求退出。该关联依赖独立会话和本轮专用应用路径，无法排除外部进程恰在启动间隙打开同一包。实际窗口启动、关闭和清理未验。

## 复核

BIN 指向[带启动保护的四份引擎](../stable-4.8-passive-v2/README.md)。在项目根运行以下命令，OUT 指向空目录。

```sh
d=parity/macos-passive
for v in 5 6; do
  xcrun swiftc -swift-version "$v" -warnings-as-errors -module-cache-path "$OUT/cache" "$d/watch.swift" -o "$OUT/watch$v"
  python3 -B "$d/test_observation.py" "$OUT/watch$v"
  python3 -B "$d/preflight.py" "$OUT/watch$v" "$BIN"
done
python3 -B parity/clip-hover/test_guard.py
```

Swift 5 和 6 两次编译均无诊断。每版用同一生产值类型模拟 7 个桌面、3 个注册条件，3 次无有效声明均返回 78。构建预检每版 28 项，20 次拒绝、8 次标记通过，均未启动引擎。两版输出逐字节相同。历史激活日志与截图规则测试 2 项通过。
