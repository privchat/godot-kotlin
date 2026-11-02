# Qoder 持续执行状态（godot-kotlin ↔ C# 对等）

任务书：`docs/QODER_CSH_PARITY_EXECUTION.md`。完成判据：`docs/CSHARP_PARITY_MATRIX.md`。
本文件是上下文压缩后的续接入口：先读它，再读矩阵与 `TODO.md`，然后继续当前批次，不要重新计划或询问下一步。

## 基线核对（2026-11-03）

- 交接基线 `a1dfe4a`，工作树含被取消会话留下的 StringName/边界未提交改动 ⇒ 本会话按任务书**保留并完成**，未清空、未重复实现。
- 该批遗留两处编译断裂已修：`SignalArgs.object(i)` 撞 Kotlin 硬关键字 ⇒ 改名 `engineObject(i)`（含 `boundary_store.kt` 调用点），并补 `import godot.binding.unwrapGodotObject`。
- 实测 `python3 dev.py check`：**48 场全绿**，部署哈希 `eabd11ccdd7eb0a8`（新增第 48 场 `boundary_probe`）。iOS `python3 ios_simulator.py probes`：**5 场完整运行通过**（新增 `boundary_probe`；`simulator_acceptance.gd` 原来写死四场白名单，改为按 `*_probe` 后缀 + `ResourceLoader.exists()` 分发）。三个非 macOS 目标编译通过。
- 本机无 `dotnet`；`tools/Godot.app` 是 GDScript 版编辑器 ⇒ C# 对照环境未就绪（矩阵 C#-1）。

## 当前批次

**B4 — `extension_api.json` API 自动生成地基（矩阵 1.1/1.2/1.16）**：把 `NodeAccess`/`scripting/Node.kt` 的手写子集换成从引擎 API 生成的类型化类面，并给出覆盖率报告；先落地一类真实资源/控件面（1.5/1.7/1.9 之一）。

- 状态：**未开始**（B3 收口后立即开工）。
- 前置事实：本机 `tools/Godot.app` 是可用的 4.8-beta2 编辑器，`extension_api.json` 需由它 dump（`--dump-extension-api`）；K/N 无反射枚举面（§4 第 6bis 项）⇒ 只能构建期生成。

## 已完成批次

**B3 — 对象/容器作 `@Export`（矩阵 3.3/3.4 桌面机器侧）[已验证@2026-11-03]**：属性通道承载 `Node2D?`/`Node?`/`RefCounted?` 与容器拼法（生成器接受 14 种 = `List/Map` × 七个可导出类；本批实测 6 种：`queue`/`rates`/`allies`/`pack`/`buddies`/`styles`）；元数据与**同场派生的十三个 GDScript 孪生 `@export`** 逐格比对 `type/hint/hint_string/class_name`（唯一保留偏差：`RefCounted?` 报 `RefCounted`，GDScript 解析器只接受 `Resource`/`Node` 作导出类，已打印）。`PropertyRefs` 四条规矩（写前 `take`、静默拒绝 `giveBack`、`swap` 先新后旧、`releaseAll` 三路径归还）各有反例；拒绝由 `prop_set_fail` 差值证明而非引擎措辞。评审前置①–⑤全部实测：租约在调用方丢光引用后仍活、替换/置 null/换装/宿主销毁各归还、非法写入不丢旧值旧引用且连写同资源 8 次不逐次泄漏、**节点引用经存盘→释放 `PackedScene`→销毁原场景→`load()`+`instantiate()` 指向新场景节点**、容器元素与默认值/revert、`Script` 级与实例级列表逐格相等（占位/UndoRedo/运行态同一份契约）。**`CONNECT_PERSIST` 按评审要求实测到存盘重开**（f 组：重开后只剩带位那条、`hits` 5→8，未带位的 Helper 恒 0）。Kotlin 字段直写不经属性通道的后果作为**负例**断言下来（g 组 + `kotlin_style_refs_safe` 守卫）。驱动 `export_holder.kt` + `export_probe.gd` `EXPORT_RESULT failures=0`、`EXPORT_OK`、恰好 1 条被断言的引擎拒绝；机制、引擎事实表与未证明面见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5novemdecies。同批修生成器 `parseMethod` 的右括号配平潜伏 bug，退役一次性量具 `tmp_shape.gd`/`.tscn`。
- **同批未闭合（不得由机器数据顶替）**：Inspector 对象/资源槽位拖放与数组/字典行编辑的 GUI 点击、Connections 面板真实点击（#18）、编辑器 UndoRedo 对对象属性的点击级验收；`Callable`/`StringName`/枚举作导出属性；外部 `.tres`/`PackedScene`/`Script` 导出类型；`export_probe` 进 iOS `PROBES`/真机/Release。

**B2 — `siGet` 方法回退（矩阵新增 2.14 / 3.8 前置 / 6.2、6.3、6.11 半段）[已验证@2026-11-03]**：`obj.method_name` 在 Kotlin 脚本对象上产出真实 `Callable`、`obj.signal_name` 产出真实 `Signal`（信号先于方法，顺序与构造方式对齐 `CSharpInstance::get`，`modules/mono/csharp_script.cpp:1522-1582`；句柄只持 `ObjectID`，不替宿主延命）；`get_method_argument_count` 由脚本表回答，未声明即 `not valid` 交回 ClassDB（新格 `arity_ok`/`arity_miss`）。跨帧（J）、死宿主由**引擎**拒（K）、`set_script` 换装后既有句柄按名字解析到新脚本（L）、`bind` 与 `CONNECT_PERSIST` 的 flag 位（M）全部字面实测；**`CONNECT_PERSIST` 只到 flag，存盘重开后连接是否还在当时没测**，归 B3——**已由 B3 的 f 组实测关闭**。驱动 `member_store.kt`+`member_store_b.kt`+`member_probe.gd`（A–M）`MEMBER_RESULT failures=0`、恰好 5 条被断言的引擎拒绝（`dev.py` 既列正则又要求**正好 5 条**）；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5octiesdecies。
- Codex 评审本批四处已修并复核：① `Signal.connect` 返回 `Error`（`OK==0`）⇒ 判据 `int(connected)==OK`；② `disconnect` 返回 void ⇒ 调用后断 `is_connected==false`；③ 矩阵 1.13 的"容器元素双向支持"是过满口径，生成器明确拒 `List<StringName>`/`List<Callable>`/嵌套容器 ⇒ 收回为"实测范围是标量面"；④ §1 C# 基线那句"SourceGenerator 从 `extension_api.json` 生成全部绑定"无证据 ⇒ 按本地 `modules/mono/editor/bindings_generator.cpp`（读运行时 ClassDB）与 `Godot.SourceGenerators`（用户脚本 Roslyn）更正并标 `[C#文档]`。
- 同批修评审记下的类型承诺缺口：`NodeAccess.construct` 除 `RefCounted` 之外再拒任何非 Node 类（`Godot.instantiate("Object")` ⇒ `is not a Node`，拒绝路径不泄漏），负例进 `desktop:creation_smoke` C-i，`Godot.instantiate` KDoc 随之改写。
- **同批未闭合**：#18 Connections 面板的鼠标点击与持久化到 `.tscn`（**机器方法列表 ≠ GUI**）；bind 过的连接在发射时把尾参追加进 `SignalArgs`（6.11 剩余一半）；`_get` 兜底（C# 有，本层无对应通道）。

**B1 — 边界类型补全（矩阵 1.11/1.13）**：`StringName` 作声明类型（参数 + 返回 + 发射 + 元数据）、`GodotObject` 作声明类型（参数 + 返回 + 容器元素）、`List<GodotObject>`/`Map<String, GodotObject>`、类型化 `Array[Node2D]` 参数断言、`Godot.connect/connectArgs` target 由 `Node` 放宽到 `GodotObject`。驱动 `boundary_store.kt`（22 方法）+ `boundary_probe.gd`（A–O）`BOUNDARY_RESULT failures=0`、退出码 0、清理归零；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5septiesdecies。**同批遗留**：嵌套容器仍被生成器拒（归 1.10/1.11 尾项）。

## 最新验收证据（2026-11-03，B3 收口）

- 桌面：`JAVA_HOME=/opt/homebrew/opt/openjdk@17/... python3 dev.py check` ⇒ **50 个会话全绿**，部署哈希 `4801105586574fb9`（新增第 50 场 `export-probe`；`EXPORT_RESULT failures=0`、`EXPORT_OK`、恰好 1 条被断言的引擎拒绝）。
- iOS：`python3 ios_simulator.py probes` ⇒ **6 场完整探针通过**（与 B2 同；`export_probe` **未**加入 `PROBES`，B3 的移动端面记 `[未验证]`）。
- 交叉目标：`compileKotlinAndroidNativeArm64` / `compileKotlinIosArm64` / `compileKotlinIosSimulatorArm64` 全部 BUILD SUCCESSFUL（JDK 17）。

## 后续批次（顺序与理由见矩阵末尾）

B4 `extension_api.json` API 自动生成地基 + 覆盖率报告 → B5 语义源码分析替代行文本子集 → B6 发布（Android APK / macOS 导出 / Release / 去源码 / 符号化）→ B7 调试与编辑器重编译循环（含 #18 GUI 点击与 #22 调试器协议）→ B8 C# 对照实测。

## 最近提交

- B3/#48 对象与容器作 `@Export` 批次（本批，见 TODO.md 2026-11-03 执行记录）
- B2/#47 属性通道句柄与 arity 批次（见 TODO.md 2026-11-03 执行记录）
- B1/#46 边界类型批次（`fea9b4b`）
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
