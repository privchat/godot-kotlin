# 4.8-stable · 工具脚本 Inspector 还原

2026-12-14，macOS arm64，基线 fcdeb2140。此前通过的普通脚本使用编辑器占位实例。本次把同一份 ExportScalarStore 分别用 Kotlin `@Tool` 和 C# `[Tool]` 编译，核对编辑中活跃的脚本实例。专项库在临时构建输出目录生成，未替换项目库。

## 复现和修复

[修复前](before.zip)的官方无头编辑器在写入父值后通过，而 Metal 窗口点击原生还原按钮时 Kotlin 失败 8 次。继承根 Derived 和场内实例 Unit 的 lives、stance 在点击和重做后都错误恢复为脚本初值 3、GUARD。C# 取到正确的父值 12、CHARGE。

Godot 6b1d9928d 的 editor/inspector/editor_inspector.cpp 中，EditorPropertyRevert::get_property_revert_value 先查 property_can_revert，返回 false 才通过 PropertyUtils 解析场景默认值。Kotlin 原来把所有已知导出属性都当成自定义还原。现在创建工具实例时，若处于编辑器且脚本没有自定义还原钩子，就交由引擎解析。显式钩子和游戏进程仍走原来的实现。

|双语用例|原生还原后|只更新父文件再进游戏|证据|
|---|---|---|---|
|工具脚本，无自定义钩子|12、CHARGE|19、IDLE|[tool.zip](tool.zip)|
|工具脚本，lives 自定义为 17|17、CHARGE|17、IDLE|[custom.zip](custom.zip)|
|非工具脚本占位实例|12、CHARGE|19、IDLE|[placeholder.zip](placeholder.zip)|

每行包含双语各一轮官方无头和一轮同源被动 Metal 窗口。每轮 28 个编辑状态，保存后分别用两个父文件版本在官方游戏进程读取字段和属性。三组合计 336 个状态、144 条读回、48 张属性行截图。只比较还原图标亮像素掩码，实际点击为进程内事件。最终窗口均未激活、前台应用与指针位置未变。无头用普通属性变更写回基线，不证明鼠标命中。两个节点独立的 speed 41 和 42 均保留。

直接写入 4294967296 和枚举序号 3 时，Kotlin 保留 27 和 IDLE，C# 截断为 0 和接受 3。工具脚本的 Kotlin 编辑器每轮 12 次预期写入拒绝，最后存活实例为 0。运行时无自定义钩子时，Kotlin 的 Object 还原查询仍为 true 和脚本初值，C# 为 false 和 null。自定义只认 lives 时，对 stance 两端都报告不可还原，直接查询值 Kotlin 为 1、C# 为 null。这些差异不参与编辑器父场景还原。

## 复跑

从项目根目录执行。mono_app 指向签名通过的官方 .NET 编辑器，passive_engine 和 passive_mono 为同源被动窗口构建。省略两个窗口参数只跑无头。独立编译目录中保留实际启用的脚本源码。

```sh
out=$(mktemp -d)
u=parity/inspector-revert
python3 -B "$u/build_tool.py" "$out/tool"
python3 -B "$u/build_tool.py" "$out/custom" --custom
for variant in tool custom; do
  python3 -B "$u/run.py" --tool-fixture "$out/$variant" --official-mono-app "$mono_app" \
    --engine "$passive_engine" --mono "$passive_mono" --logs "$out/$variant-check"
done
python3 -B "$u/run.py" --inheritance --official-mono-app "$mono_app" \
  --engine "$passive_engine" --mono "$passive_mono" --logs "$out/placeholder"
e=logs/development/stable-4.8-inspector-tool
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$u/verify_tool.py" "$e"
```

## 限制

仅核对上述标量、配对自定义钩子和默认行为。未覆盖实体键鼠。有效签名身份 0，notarytool 查询 godot-kotlin 配置退出 69，GitHub CLI 认证退出 1。Developer ID 签名、公证及远端 Apple Silicon CI 仍需签名身份、公证配置及可读取 Actions 的认证。

## 同批回归与故障记录

[编译和失败记录](builds.zip)保留了三个工具绑定的构建输出。round3 对照初版 C# 的条件表达式将 default 推断为整数 0，已改为 default(Variant) 后重跑。round7 普通场景在两种语言各验 20 个无头状态、36 个后台窗口状态及 8 条游戏读回。

1. first 目录保存首次对照。Release 前置构建更新了 Debug 库，首尾摘要从 bab084f1 变为 33e7d2af。整轮判失败，作废旧库的窗口结果，构建结束后重跑。
2. scan 目录保存第二次对照。固定库后唯一失败是 C# Ogg Inspector 完成控件检查时提前退出，产生 Scan thread aborted 警告。短时 Ogg、原生资源和分组路径驱动在验证控件释放后再等待文件扫描连续 120 帧空闲，上限 12 秒。三个独立副本复跑无警告。最终全组也核对了各自的扫描记录，没有放宽错误或警告检查。
3. [最终官方对照](csharp-reference.json)从头执行，退出 0。Debug 绑定始末均为 `33e7d2afefd72ac70aa440a9cfde8c1be4670f9ae791829f9d7aa05d0ba6a569`。36 对共享探针、209 组专项通过，342 行相同，13 个探针合计 30 行已知差异。[构建和导出记录](headless.zip)含输入摘要、36 对轨迹、Kotlin/Native 检查、双档各 65 个包内场景与产物复核。PCK 摘要一致，Debug 库 UUID 0BD3F1FF-B85D-3E7C-9770-96207080A190，Release 为 9F1F8FC8-DF52-395E-B486-BDF765E3D88C。回调平衡、清理计数为零，临时签名和原生依赖已核对。

本次没有重新执行[此前八步无头 CI](../stable-4.8-main-ci/README.md)的完整主回归及示例步骤。导出产品为主项目，工具脚本专用测试在编辑器和独立游戏进程完成。
