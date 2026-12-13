# 4.8-stable 交互补丁组合与导出包复验

2026-12-13，macOS arm64，仓库基线 b1faa26a3，Godot 6b1d9928d。锁定的上游源码叠加后台窗口、Metal、编辑器预览和交互修复。普通版、Mono、Debug 和 Release 使用同一份 combined.patch。默认组合及仅加预览的组合与此前产物逐字节相同。官方发行包没有集成这些可选修复。[官方无头分段回归与 C# 对照](../stable-4.8-graph-drag-targets/full-ci.json)保留原被测版本，本批只复跑窗口和导出专项。

## 实测

- [逐组核验](verified.json)共 74 次后台窗口。场景树原生编辑器前后各一次。ItemList、Tree、页签和菜单、富文本图片、链接、GraphEdit 悬停、拖线各 8 次。连线生命周期另分 safe 和 separate，共 16 次。37 次旧行为对照与 37 次修复后检查分别按预期核对。双语组在 Mobile、Forward+ 按相同状态比较事件序列和 PNG 哈希。
- 富文本链接的对照使用[图片提示已修复版](../stable-4.8-rich-link-hover/result.json)的 before，连线生命周期使用[悬停已修复版](../stable-4.8-graph-wire-lifecycle/result.json)的 before。统一使用较早的预览版会同时触发前置缺陷，原失败在两个 -raw 目录。校验器限定这两组旧版哈希，所有修复版仍使用相同二进制。旧版端口消失预期有三条索引错误，修复版要求零错误。
- [双档导出](apps.json)通过严格本地签名检查，PCK 相同，模板和绑定 UUID 分档不同。LaunchServices 后台启动两档各两后端。每次真实窗口通过引擎内输入验证单击、拖放、菜单、焦点、纹理读回与连线。检查反向连接、滚动、端口失效、回调改变目标与恢复。吸附和移除目标两帧不同，各自与 Kotlin 和 C# 参考帧一致。每次实例创建和释放均为 9，活跃实例、待释放和持有引用归零。[其余帧复核](other-frames.json)复用既有输入、菜单和纹理参照。
- ItemList、连线和导出曾记录 pointer_unchanged=false，保留 -first、-second、-desktop 及重试日志。只计入未激活、前台和指针位置不变、无超时、退出 0 的结果。最终 78 次均符合。修改解压副本的 release-departed.png 一个字节后复核拒绝，恢复后摘要一致。

## 复核

在仓库根目录执行，归档含构建日志、合并补丁、窗口截图、失败记录和原始报告，不含引擎或应用二进制。

```sh
e=logs/development/stable-4.8-interaction-profile
(cd "$e" && shasum -a 256 -c SHA256SUMS)
out=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$out"
python3 -B parity/verify_interactions.py "$out" > "$out/audit.json"
cmp "$out/audit.json" "$e/verified.json"
```

构建时执行 `python3 -B parity/metal_profile.py --editor-preview --interactions "$ENGINE" "$OUTPUT"`，按[后台模板构建说明](../stable-4.8-metal-profile/README.md)使用同一补丁。各组执行参数见归档 check.sh，两个特例分别传入上述前置版本目录。应用执行 `python3 -B parity/macos_launchservices.py --graph-drag --debug-engine "$DEBUG" --release-engine "$RELEASE" --logs "$RUN/apps"`。

## 发布条件

归档 preflight.log 记录有效签名身份 0，godot-kotlin 公证配置查询退出 69，GitHub CLI 认证检查退出 1。需 Developer ID Application、可用公证配置和私有仓库 Actions 读取权限后复验同一候选及远端 Apple Silicon 运行。实体键鼠、触屏与系统级对话框仍需独立环境。
