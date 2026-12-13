# 拉伸子视口的边缘输入

Godot 4.8-stable 源码 `6b1d9928d`，godot-kotlin 基线 `f4e947ad1`。见[结果及各帧 SHA-256](result.json)与[原始日志、源码差异及 40 张 PNG](raw-logs.zip)。归档 SHA-256 为 `eb43bcce33afbdda1424d7c5970d0e557e26dfddb421f5ef97bc17ae4040c5e9`。

## 复现与边界

SubViewportContainer 拉伸纹理覆盖整个控件。输入和屏幕变换曾按名义 shrink 系数计算，丢掉整数渲染尺寸以外的余数。官方普通和 .NET 应用经系统 codesign 严格签名验证后，无头运行 [projection.gd](../../../parity/subviewport-stretch/projection.gd)，两次均退出 0，分别确认以下偏差。可选[引擎补丁](../../../patches/godot-4.8-stable/subviewport-stretch-mapping.patch)使用子视口实际尺寸和容器尺寸逐轴换算，覆盖悬停、位置事件、屏幕和弹窗基准变换。补丁普通版加 `-- --fixed` 复跑退出 0。弹窗实际展示、触屏和物理鼠标未单独验收。

| 容器 | 缩小倍数 | 渲染尺寸 | 官方右、下短缺像素 | 修复后 |
|---|---:|---|---|---|
|320×160|4|80×40|0, 0|0, 0|
|323×163|4|80×40|3, 3|0, 0|
|362×180|3|120×60|2, 0|0, 0|
|360×182|3|120×60|0, 2|0, 0|
|361×181|1|361×181|0, 0|0, 0|

## 真实 Metal 窗口

两组本地引擎共用非激活窗口、进程内鼠标和渲染线程退出补丁。仅修复组加入子视口补丁。沙箱首次编译因 Clang 缓存不可写退出 2，系统缓存可用后两次 SCons 构建通过。C# 由官方 .NET 本地包编译。复用 Kotlin 和 C# 焦点回调脚本，[同一驱动](../../../parity/subviewport-stretch/probe.gd)在同一个容器上反复改尺寸和缩小倍数，读回右下最后一个绿色像素，注入移动、按下、释放并检查悬停对象、点击次数、焦点所属及回调计数，越界点击须无效。最后检查节点释放。

```sh
python3 -B parity/subviewport-stretch/run.py --before "$BASE/Godot" --before-mono "$BASE/GodotMono" \
  --after "$FIXED/Godot" --after-mono "$FIXED/GodotMono" --official-mono-app "$MONO_APP" --logs "$OUT"
```

Kotlin 和 C# 各跑 Metal Mobile 与 Forward+。修复前 4 窗均复现三组绿色像素可见却无法命中的情况，整除与恢复比例正常。修复后 4 窗均通过五组输入。八次退出 0，前台应用和系统指针保持不变，测试窗口未激活。逐个核对同后端、同尺寸的 PNG 哈希，两种语言一致，修复前后画面一致。此项使用本地可选引擎，官方二进制与导出模板未替换。本次未重跑全量 CI 或双档导出。

## 发布条件

归档 release-check.log 记录本机有效代码签名身份 0 个，公证配置 godot-kotlin 缺失（退出 69），gh 未登录（退出 1）。正式签名、公证和私有 Actions 运行及产物核对仍待对应权限。
