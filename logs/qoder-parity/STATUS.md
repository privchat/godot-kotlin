# Qoder 持续执行状态（godot-kotlin ↔ C# 对等）

任务书：`docs/QODER_CSH_PARITY_EXECUTION.md`。完成判据：`docs/CSHARP_PARITY_MATRIX.md`。
本文件是上下文压缩后的续接入口：先读它，再读矩阵与 `TODO.md`，然后继续当前批次，不要重新计划或询问下一步。

## 基线核对（2026-11-03）

- 交接基线 `a1dfe4a`，工作树含被取消会话留下的 StringName/边界未提交改动 ⇒ 本会话按任务书**保留并完成**，未清空、未重复实现。
- 该批遗留两处编译断裂已修：`SignalArgs.object(i)` 撞 Kotlin 硬关键字 ⇒ 改名 `engineObject(i)`（含 `boundary_store.kt` 调用点），并补 `import godot.binding.unwrapGodotObject`。
- 实测 `python3 dev.py check`：**48 场全绿**，部署哈希 `eabd11ccdd7eb0a8`（新增第 48 场 `boundary_probe`）。iOS `python3 ios_simulator.py probes`：**5 场完整运行通过**（新增 `boundary_probe`；`simulator_acceptance.gd` 原来写死四场白名单，改为按 `*_probe` 后缀 + `ResourceLoader.exists()` 分发）。三个非 macOS 目标编译通过。
- 本机无 `dotnet`；`tools/Godot.app` 是 GDScript 版编辑器 ⇒ C# 对照环境未就绪（矩阵 C#-1）。

## 当前批次

**B2 — `siGet` 方法回退（矩阵 3.8 前置）**：`obj.method_name` 在 Kotlin 脚本对象上产出真实 `Callable`，而不是 `null`/报错；同批验证编辑器 Connections 面板能列能连（并做任务 #18 的 GUI 实测）。

- 状态：未开始
- 验收：新驱动用例（取得 callable、跨帧 `call()`、死亡宿主 `is_null`、bind 尾部参数进 `SignalArgs` 的既有缺口一并处理）+ `dev.py check` 会话数增加且全绿 + iOS 探针同步；`[未验证]` 面写进 §5octiesdecies。

## 已完成批次

**B1 — 边界类型补全（矩阵 1.11/1.13）**：`StringName` 作声明类型（参数 + 返回 + 发射 + 元数据）、`GodotObject` 作声明类型（参数 + 返回 + 容器元素）、`List<GodotObject>`/`Map<String, GodotObject>`、类型化 `Array[Node2D]` 参数断言、`Godot.connect/connectArgs` target 由 `Node` 放宽到 `GodotObject`。驱动 `boundary_store.kt`（22 方法）+ `boundary_probe.gd`（A–O）`BOUNDARY_RESULT failures=0`、退出码 0、清理归零；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5septiesdecies。**同批遗留**：嵌套容器仍被生成器拒（归 1.10/1.11 尾项）。

## 后续批次（顺序与理由见矩阵末尾）

B3 对象/容器作 `@Export` → B4 `extension_api.json` API 自动生成地基 + 覆盖率报告 → B5 语义源码分析替代行文本子集 → B6 发布（Android APK / macOS 导出 / Release / 去源码 / 符号化）→ B7 调试与编辑器重编译循环 → B8 C# 对照实测。

## 最近提交

- B1/#46 边界类型批次（本批，见 TODO.md 2026-11-03 执行记录）
- `a1dfe4a` Track reference leases by script incarnation and verify full iOS probes（交接基线）

## 外部阻塞

- C# 对照：缺 dotnet SDK + Godot 4.8-beta2 .NET 编辑器下载（`brew` 可用；cask 安装需要 sudo，故走官方 tarball 路线）。不阻塞其他批次。
- iOS 真机：`devicectl list devices` 无已配对设备；需用户提供设备与签名。
- Android：`.so` 已链接，APK 运行验收需 SDK/模拟器（可在授权范围内准备）。

## 规矩提醒（每次实现都适用）

- 逐条唯一引用凭证、按当前 Kotlin 用户对象身份校验宿主、按脚本身份回收；旧包装器不能领取换装后新脚本的引用。
- RefCounted 不得在返回 Variant 仍持有时 `object_destroy`。
- 通过 = 实际断言 + 结果标记 + 退出码 + 尾态同时成立；缺标记/解析失败/意外 ERROR/超时/崩溃 = 失败。负例必须真的触发原缺陷。
- 判据长在账本上，不靠引擎报错文本；被断言的拒绝要保留引擎 ERROR 打印（在 `dev.py` 的 `expected_errors` 显式列出）。
- 公共代码变更：桌面全回归 + iOS 探针；每批更新矩阵、TODO、文档并本地提交；不推送（远端未提供）。
