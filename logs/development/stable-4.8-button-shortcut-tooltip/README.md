# 4.8-stable 按钮快捷键动态提示

2026-12-13，Apple M3 Max，工程基线 9c5cd5abc，Godot 源码 6b1d9928daae3867beddb1110a99468b4b09cf34。

## 结果与适用范围

- 官方普通版 Kotlin 与官方 .NET 版 C# 无头运行同一探针。改键、隐藏及清空的 API 状态和释放通过。无头没有原生提示窗。
- 可选引擎用上轮 Metal 组合为对照。Mobile、Forward+ 上各跑 Kotlin 和 C#，四次都能复现鼠标静止时底层已改成 F3、原生提示却停在 F2。新增补丁后四次均在原位刷新。两种语言按后端逐图比较，初始、更新、只显示说明、只显示快捷键四张图完全相同。另验旧资源断开、关闭后不重开、隐藏自定义提示和释放。
- 同一组合的 Debug 与 Release 模板经 LaunchServices 各验证点击和拖拽，再分别跑两个 Metal 后端。四个提示窗口共 16 张图，与 Kotlin 和 C# 参考逐张一致。模板第一次使用 --script 只进入默认场景，保留在 apps-first。复跑由探针场景路由进入，要求 PROBE_REQUEST、原生窗口、实际渲染器、截图和清理记录同时成立。
- 所有通过的后台窗口均未激活应用，监测期间前台与指针不变。桌面状态变化的尝试单独保留。FileSystem、Inspector、CodeEdit 分别采用 tooltip-3、inspector-hover-1、codeedit-hover-5。事件为引擎内注入，实体键鼠仍待验。
- 官方模板首次 Debug 导出因新增脚本生成 UID 改变输入而作废，uid-first 留存首次探针输出。固定 UID 后重新导出，双档各 65 个包内场景全部退出 0，清理计数归零。两档输入指纹与 PCK 摘要一致，动态库 UUID 不同且各自与可选模板一致。可选包另含测试场景，单独比较 PCK。官方包未包含 429 份 Kotlin 脚本源码，严格本地签名校验通过，无 JVM 链接。引擎诊断行分布与 ItemList 基线相同，Debug 267 行、Release 227 行。Kotlin/Native 核查 3373 个文件和 9 个拒绝用例。
- 本轮为专项、双档导出与官方语言对照。此前[无头全量分段复验](../stable-4.8-graph-drag-targets/README.md)按原版本保留。官方发行二进制尚未集成该补丁。preflight.log 记录有效签名身份 0、公证配置 godot-kotlin 查询退出 69、GitHub CLI 认证退出 1。Developer ID 签名、公证和私有仓库 Actions 结果待具备对应身份、配置和读取权限后验收。

## 复验

使用 parity/metal_profile.py 生成源码补丁。对照版本去掉 --button-shortcuts，其余开关相同。在相应源码上构建普通版、Mono 和两种导出模板，保留锁定的官方编辑器和模板。归档含组合补丁、模板构建参数及原始日志。

```sh
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device --button-shortcuts "$engine" "$work/combined.patch"
python3 -B parity/shortcut-tooltip/run.py --before "$base/ordinary" --before-mono "$base/mono" --after "$work/ordinary" --after-mono "$work/mono" --official-mono-app "$mono" --logs "$work/pair"
python3 -B parity/macos_launchservices.py --debug-engine "$work/debug" --release-engine "$work/release" --shortcut-tooltip "$work/pair/result.json" --logs "$work/apps"
```

[双语对照](pair.json) · [后台应用](apps.json) · [核查结果](verified.json) · [原始证据](evidence.zip)

```sh
e=logs/development/stable-4.8-button-shortcut-tooltip
(cd "$e" && shasum -a 256 -c SHA256SUMS)
d=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$d"
python3 -B parity/shortcut-tooltip/verify.py "$d" > "$d/audit.json"
cmp "$d/audit.json" "$e/verified.json"
```
