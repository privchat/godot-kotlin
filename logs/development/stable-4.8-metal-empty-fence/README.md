# Metal 空帧同步、计算和纹理读回

2026-12-13，Apple M3 Max，arm64，仓库起点 1e93cce1f。官方 Godot 4.8-stable 锁定提交 6b1d9928d。窗口使用同一上游源码加可选补丁的普通版和 Mono。官方普通版及 .NET 版只用于无头无设备分支，导出使用官方编辑器和替换了可执行文件的本地模板。官方发行包仍待上游更新后复验。

## 原因和修复

首次组合运行时 Kotlin 的 worker、异常作用域和外部释放检查触发了 Never signaled fence。新增双语对照后发现，创建局部 RenderingDevice 后不录制绘制命令就销毁，两种语言均能复现。Metal 3 的命令缓冲区按需创建，空帧没有编码器，提交时直接读取的指针为空。Fence::signal 跳过了信号，但 RenderingDevice 已标记帧提交，随后仍等待。

[局部补丁](../../../patches/godot-4.8-stable/metal-empty-frame-fence.patch)在需要命令缓冲区时经原有惰性分配入口取值，保留原队列、提交、等待及错误诊断。没有关闭告警。普通版、Mono 和两档导出模板的源码差异相同。旧组合仍可由不带 --local-device 的命令生成。

## 结果

- 对照组 idle-before 使用[上一批](../stable-4.8-interaction-profile/README.md)的二进制。两种语言 × 两后端各出现一次告警。每次创建两个所有者，各重开一次，核实关闭、重复关闭拒绝及另一台设备仍有效。
- 修复组在 safe、separate 两种线程模式下各跑四次真实计算窗口。八次均无空帧告警，128 和 8192 字节计算结果、回调负例、关闭状态一致。Kotlin 另测错误线程拒绝、worker 自有设备、异常清理和外部释放。官方无头运行均验证无设备和拒绝关闭。
- 纹理窗口每轮四次旧版反例、四次修复版验证，两轮共 16 次。旧版在独立的 mip 修复之前，方形正确、其他六种异步错误。候选版七种纹理全部通过同步及异步读回、更新、快照和释放。旧版始终用原线程配置。
- [导出检查](verified.json)共八次 LaunchServices 后台窗口，Debug 和 Release × Mobile 和 Forward+ × safe 和 separate。每次均与同模式 Kotlin／C# 的计算和纹理结果逐行一致，实例创建与释放各 13，待释放和持有引用归零。四份导出 PCK 同哈希，均排除 428 份 Kotlin 源码。七类交互及读回截图按类别逐字节相同。系统仍提示 separate 是实验功能。
- 只计入未激活、前台应用和指针位置不变、无超时、退出 0 的窗口。初始 apps、compute、mips 用于发现问题，带 desktop 的记录及重试日志保留，未计入通过数。最后一次对解压副本的 Release Forward+ 独立线程日志注入原告警，复核按 empty frame fence 拒绝。

## 重跑

[构建摘要](builds.json)列出控制组和候选组哈希。使用[后台模板构建流程](../stable-4.8-metal-profile/README.md)，四份构建统一应用以下组合。归档包含合并补丁、构建日志、窗口监视结果、截图与原始退出码，不含引擎二进制。

```sh
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device "$ENGINE" "$PATCH"
python3 -B parity/compute-readback/run.py --engine "$CONTROL/ordinary" --mono-engine "$CONTROL/mono" --official-mono-app "$MONO_APP" --expect-empty-fence-warning --logs "$RUN/idle-before"
for mode in safe separate; do
  python3 -B parity/compute-readback/run.py --engine "$RUN/ordinary" --mono-engine "$RUN/mono" --official-mono-app "$MONO_APP" --render-thread "$mode" --logs "$RUN/compute-$mode"
  python3 -B parity/texture-async-mip-readback/run.py --before "$MIP_CONTROL" --before-mono "$MIP_CONTROL_MONO" --after "$RUN/ordinary" --after-mono "$RUN/mono" --official-mono-app "$MONO_APP" --render-thread "$mode" --logs "$RUN/mips-$mode"
  python3 -B parity/macos_launchservices.py --compute-readback --render-thread "$mode" --debug-engine "$RUN/debug" --release-engine "$RUN/release" --logs "$RUN/apps-$mode"
done
```

离线复核在仓库根目录执行。

```sh
e=logs/development/stable-4.8-metal-empty-fence
(cd "$e" && shasum -a 256 -c SHA256SUMS)
out=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$out"
python3 -B parity/verify_export_compute.py "$out" > "$out/audit.json"
cmp "$out/audit.json" "$e/verified.json"
```

## 发布条件

本机严格签名校验通过。preflight.log 显示有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。仍需 Developer ID Application、公证配置及私有仓库 Actions 读权限。实体键鼠、触屏、系统弹窗、Vulkan 与 XR 真机未在本轮验收。本轮专项未重跑整套无头 CI。
