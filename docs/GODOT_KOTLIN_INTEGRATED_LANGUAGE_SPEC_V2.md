# Godot × Kotlin 语言集成规格 V2

状态：**现行方案**（取代 `GODOT_KOTLIN_NATIVE_FORK_BUILD_SPEC_V1.md`）
作者日期：2026-10-31
目标引擎：Godot 4.8-beta2（`cafc17a19`，MIT），向下兼容 4.7.2 列入 M3
度量口径：本文所有数字均为本机实测或官方源码行号，标注 `[已验证]`；推断标注 `[假设]`；未查证标注 `[未验证]`。

---

## 0. 决策日志（为什么和上一版不同）

| # | 决策 | 依据 | 结论 |
|---|---|---|---|
| D1 | 不 fork `kingg22/kogot` | 上游无 LICENSE 文件 | 维持。仅参考其 issue 列表作为风险清单 |
| D2 | 自研 Kotlin/Native → GDExtension ABI | 官方 `gdextension_interface.h` + MIT 引擎源码 | 维持，M1 已跑通 |
| D3 | 改用 Rust 1.99 + gdext | 性能/稳定性诉求 | **撤销**。理由见 §0.1 |
| D4 | 走引擎内 `modules/kotlin` fork 以达到"和 C# 一模一样" | 用户判断 | **修正**：C# 级语言能力的 97 个虚接口已通过 GDExtension 官方暴露，不需要 fork 即可获得。见 §0.2 |
| D5 | fork 保留为 M4 可选项 | 仅当 M2/M3 撞到"已证实的"GDExtension 硬边界 | 采用，并给出触发条件 §6.2 |
| D6 | M1B 通过后**继续** Kotlin 路线，不启动 M4 | B2 证明 refcount 全权引擎、K/N 侧不需参与；B6 证明 18,000 实例 create==free 且 GC 后 `stableReferences` 零增长 | 采用。§6.2 的四个 fork 触发条件全部未成立 |

### 0.1 D3 撤销原因

"性能"论据不成立：Kotlin/Native 与 Rust 都产出 ARM64 机器码，二者的运行时开销差异远小于回合制 MMORPG 的网络/数据层开销；本项目瓶颈不在语言运行时。真正差异是**生态成熟度**，而 gdext 是 MPL-2.0（可依赖），kogot 是无授权（不可依赖）——这一点在 D2 已经通过"只依赖官方 MIT 头文件"规避。切 Rust 等于放弃已跑通的 M1 证据链，换不到本项目的关键收益。

### 0.2 D4 修正原因（本规格最重要的一条）

上一轮讨论把"和 C# 一模一样"等价于"必须在引擎里有一个 `modules/kotlin`"。核对 4.8-beta2 源码后，这个等价关系不成立：

- `[已验证]` `core/object/script_language_extension.h`（1052 行）在引擎内部定义了三个桥接类：
  `ScriptExtension : Script`（:43）、`ScriptLanguageExtension : ScriptLanguage`（:237）、`ScriptInstanceExtension : ScriptInstance`（:785）。
- `[已验证]` `extension_api.json` 把 `ScriptLanguageExtension`（继承 `ScriptLanguage`，**60 个方法**）和 `ScriptExtension`（继承 `Script`，**37 个方法**）作为可被 GDExtension 继承的 ClassDB 类导出。`ScriptInstanceExtension` 不在 JSON 里，改由 C ABI 的 `GDExtensionScriptInstanceInfo3`（**26 个回调**，头文件 :663-691）承载。
- `[已验证]` `ScriptLanguageExtension` 内部自带 `EditorAdapter final : public EditorLanguage`（:294），即扩展语言的代码补全、`lookup_code`、`auto_indent_code`、调试栈帧、profiling 全部有官方转发路径——这些正是"只有 fork 才能做"的典型候选，实际不需要。
- `[已验证]` 官方组织自己就在走这条路：`godotengine/godot-dotnet`（MIT，2024-03-21 建仓，最近推送 2026-06-20，232 star）README 首句为 "the .NET bindings for Godot using the GDExtension APIs"，并标注 work-in-progress。C# 生态正在向 GDExtension 迁移，而不是只有引擎内 mono 模块。

因此 M2 的交付形态是**一个实现了 `ScriptLanguageExtension` 的 Kotlin/Native GDExtension**，而不是引擎 fork。fork 的成本仍然按 §2 的实测数字保留在 M4，作为已定价的后备方案，不是默认路径。

---

## 1. 目标与非目标

**目标**
1. Kotlin 是 Godot 的一等脚本语言：能把 `.kt` 脚本挂到节点、重写 `_ready`/`_process`、暴露 `@Export` 属性到检查器、连接信号、在编辑器里补全和调试。
2. 游戏逻辑用 Kotlin 写，编译产物是 ARM64 原生码（不是 JVM、不是 IL+解释器）。
3. macOS → Android 真机 → iOS 真机三端可导出。
4. 全程只依赖官方 MIT 头文件与 JSON，不引入无授权代码。

**非目标（本阶段明确不做）**
- 不做 1069 个 Godot 类的完整自动生成（M2 只做语言骨架 + 手写样板，M3 之后按实际需要扩）。
- 不做 Kotlin 编译器插件/自定义语法（先用标准 Kotlin + 约定注解）。
- 不做热重载 IDE 体验优化（M3 只要求"重新编译 + reload 能工作"）。
- 不碰 PrivChat 项目（`privchat-godot/` 是 Godot 4.5 + C++ 的独立技术栈）。

---

## 2. 成本基线：C# 集成到底有多大 `[已验证]`

在本地 `godot/`（4.8.0-beta，commit `95c0fa5fe8`）实测：

| 项 | 量 | 说明 |
|---|---|---|
| `modules/mono` 总文件 | 416 | |
| 其中 C++/头文件 | 17,687 行 | 引擎侧胶水 |
| 其中 C# 源文件 | 314 个 / 58,021 行 | 托管侧 |
| `modules/mono/editor` | 213 个 `.cs` + 5 cpp/5 h，共 29,670 行 | 编辑器集成 |
| `modules/mono/glue` | 114 文件 / 1.7 MB，含 101 个生成的 `.cs` | `glider.py` 产物 |
| `csharp_script.cpp` 单文件 | 3,043 行 | ScriptInstance 生命周期核心 |
| `glue/runtime_interop.cpp` | 1,818 行 | unmanaged export |

语言接口本身的最小契约（不含任何 Kotlin 语义）：

| 接口 | 位置 | 虚函数 |
|---|---|---|
| `ScriptInstance` | `core/object/script_instance.h`（97 行） | 25 个，其中 **14 个纯虚** |
| `ScriptLanguage` | `core/object/script_language.h`（393 行，共 109 `virtual`） | 54 个 |
| `ScriptLanguageExtension` 暴露给扩展 | `extension_api.json` | 60 个（头文件里 51 个 `EXBIND` 宏） |
| `ScriptExtension` 暴露给扩展 | `extension_api.json` | 37 个 |
| `GDExtensionScriptInstanceInfo3` | 头文件 :663-691 | 26 个回调 |

**读法**：走 GDExtension 路线，需要实现的接口面是 60 + 37 + 26 = **123 个回调**，其中相当一部分（补全、profiling、global constants）可以先返回空实现。走 fork 路线，除同样 123 个之外还要维护 17,687 行 C++ 与引擎主干的持续合并。

---

## 3. 架构

```
游戏代码（Kotlin）
   │  标准 Kotlin 源码，@KtTool 注解标记可挂载类
   ▼
Kotlin 编译产物：libgodot_kotlin_binding.(dylib|so|a)
   ├── [L0] ABI 层    cinterop(gdextension_interface.h) → 运行时解析 proc
   ├── [L1] 绑定层    NativeHello / 类注册 / Variant 编组 / StableRef 生命周期
   ├── [L2] 语言层    KotlinScriptLanguage : ScriptLanguageExtension
   │                  KotlinScript : ScriptExtension
   │                  KotlinScriptInstance : ScriptInstanceInfo3(26 回调)
   └── [L3] 工具层    构建脚本、.kt 模板生成、global class 扫描
   ▼
Godot 4.8-beta2（官方发行版，未修改）
```

关键点：**游戏代码和绑定层在同一个 Kotlin/Native 二进制里**。这是和 C# 最大的结构差异——C# 是"引擎内宿主 + 程序集热加载"，Kotlin/Native 是 AOT，改代码必然重链接。M2 的 UX 目标不是消除这个差异（做不到），而是把它压到"一条 gradle 命令 + 编辑器 reload"。

### 3.1 L0/L1 已验证的 ABI 事实（M1 结论，不可回退）

详细行号见 `GDEXTENSION_ABI_4.8-BETA2.md`。此处只列影响架构的硬事实：

1. `[已验证]` `GDExtensionClassCreateInstance3` 必须返回**引擎 `Object*`**，不是扩展句柄（`core/object/class_db.cpp:531-560` 直接 `(Object*)create_instance3(...)`）。
2. `[已验证]` 引擎没有 proc 能发 `NOTIFICATION_POSTINITIALIZE`，绑定必须反射调用导出的 `Object.notification`（hash `4023243586`）自己补一发（`class_db.cpp:802-829` 的 `set_object_extension_instance` 不做 postinitialize）。
3. `[已验证]` `PROPERTY_USAGE_DEFAULT = 6`（4.x 里 STORAGE=1<<1、EDITOR=1<<2），不是 3.x 的 9。
4. `[已验证]` 4.8 没有 `string_del` / `variant_new_string`；析构 String 要走 `variant_get_ptr_destructor`。
5. `[已验证]` `staticCFunction` 只接受未绑定、无捕获的函数 → 所有引擎回调必须是顶层函数。
6. `[已验证]` 4.7.2 → 4.8 的 12 行头文件差异里，`GDExtensionInterfaceObjectSetScriptInstance` 从 `...DataPtr` 改成 `...ScriptInstancePtr`。在 M1（纯类注册）无关，**在 M2（ScriptInstance）直接相关**，proc 名相同但 typedef 变了，cinterop 需按版本分别生成。
7. `[已验证]` `string_name_new_with_latin1_chars` 的 `p_is_static=true` 让 StringName **直接复用**传入缓冲区而不拷贝，并要求该缓冲区存活到整个应用结束、且禁止调用析构（头文件 :1978-1983，原文 "can easily introduce undefined behavior... In case of doubt, set it to false"）。绑定早期传的是 `memScoped` 临时缓冲 + `1u`，属于文档级 UB；现已改为 `0u`（引擎拷贝），释放走 `variant_get_ptr_destructor(VARIANT_TYPE_STRING_NAME)`——4.8 **没有** `string_name_destroy` proc（grep 全头文件只有 3 个 `string_name_new_*`）。
8. `[已验证]` `GDExtensionPropertyInfo.hint_string` 是 **`GDExtensionStringPtr`（Godot String）**，而 `class_name` 才是 `GDExtensionStringNamePtr`（头文件 :208-217）。两个类型都是不透明指针，cinterop 拦不住混用；早期代码把 StringName 地址填进 `hint_string`，已在四处调用点（`ClassRegistration` ×2、`NativeHello`、`Phase1B` 属性表）统一改为进程级常驻的空 `String`。
9. `[已验证]` **类的"editor/runtime 分类"取决于注册时机，不取决于我们传的 flag**：在 `initialize` 回调之外注册，tools 构建会把类打成 `API_EDITOR_EXTENSION`，游戏里 `new()` 直接失败（详见 §4 M1B 的 B7）。
10. `[已验证]` 4.8 没有 `classdb_*` 之外的类生命周期保障：`ClassDB::unregister_extension_class` 会 `classes.erase()` 并把 `gdtype` 故意泄漏到退出（`class_db.cpp:2005-2016`，注释 "Leak the GDType until exit so potential consumers don't have dangling pointers"）。反注册本身实测安全（B7），但**不可逆地丢掉可实例化性**。

### 3.2 一次外部代码审查的复核结果（2026-10-31）

外部审查（GPT）对当时代码提出四条，逐条核对：

| 主张 | 核对结论 | 处置 |
|---|---|---|
| `makeStringName` 用 `memScoped` 临时缓冲配 `p_is_static=true` | **成立**，且是头文件明文禁止的 UB（§3.1 第 7 条） | 已修，M1B 重跑全绿 |
| `NativeHello.kt:84` 给 `hint_string` 传 StringName 地址 | **成立**，且同样存在于 `ClassRegistration`/`Phase1B`，共 4 处（§3.1 第 8 条） | 已修 |
| "`nativeHeap` 分配未见完整释放路径；`StringNameRef.release()` 不调析构" | **成立**（`release()` 只 free 外层句柄） | 已修：析构补上；每个方法注册的 name/scratch/result/arg-name/PropertyInfo/MethodInfo/userdata 都登记到 `NativeMethodRegistration`，`unregisterNativeClass` 统一释放。新增 B7 专门跑这条释放路径 |
| "56 字节不能证明 K/N 无泄漏，`OS.get_static_memory_usage()` 覆盖不到 K/N GC 堆" | **成立，方法学批评正确**。M1B 因此改为同时读进程内存 + `GC.lastGCInfo.rootSet.stableReferences` + 三类 create/free 计数（见 §4 B6） | 已按此口径重测 |
| "已记录的 editor 退出崩溃要追" | 补反注册后 8/8 rc=0；根因仍标 `[未证实]` | 已复核 |
| "内置模块不必以 Mono 1.77 万行为下限" | **同意**。§2 的数字是"复杂度参照"，不是工时下限；已在 §2 口径上补注 | 见 §2 |
| "V2 里'一条 Gradle 命令 + 编辑器 reload'应先标待验证" | **成立，且现在被 B7 实测否证**：类级重注册不可用。M2 的 reload 必须是**脚本实例级**或**整库卸载/重启**，不能是"重注册类" | 已写进 §4 M2 与 §6.1 |

---

## 4. 里程碑

### M1 — ABI 打通 `[已完成 2026-10-31]`

验收标准：真机 Godot 4.8-beta2 里 `NativeHello.new().hello()` 返回 `Hello from Kotlin/Native`。

实测证据（`logs/`）：
- `[已验证]` `nm -gU` 导出 `_game_library_init`，产物 `libgodot_kotlin_binding.dylib` 1,462,752 字节，`Mach-O 64-bit dynamically linked shared library arm64`。
- `[已验证]` headless 运行：`PHASE1_CLASS_REGISTERED=true` / `PHASE1_INSTANCE_CLASS=NativeHello` / `PHASE1_HELLO=Hello from Kotlin/Native` / `PHASE1_HELLO_TYPE=4 (STRING=4)` / `PHASE1_HAS_METHOD=true` / `PHASE1_CALL_VARIANT` 一致。
- `[已验证]` 窗口模式（OpenGL 4.1 Metal - 91.7 / Apple M3 Max）同样全绿；渲染帧存为 `logs/phase1-render.png`，画面实际显示 "Hello from Kotlin/Native"。
- `[已验证]` 压力：20,000 个实例批量 create→call→free（`TOTAL_LEN=480000`，长度精确等于 20000×24，说明每个实例都真实返回了正确字符串）；50,000 次 create/free 抖动后 `OS.get_static_memory_usage()` delta = **56 字节**（headless）/ **320 字节**（窗口）。
- `[已验证]` 泄漏检测有效：驱动脚本漏写一次 `obj.free()` 时引擎报 `1 ObjectDB instance was leaked at exit`，补上 `free()` 后归零——说明回调链在销毁路径上确实被引擎走到。
- `[已验证]` 一次性构建产物可复现：cinterop / compile / link 三段日志带 `exit=N elapsed=Ns`。

一个**未归因**的观测，记录以免被后续当成"已解决"：初次导入 + `--editor --quit` 期间出现过 2 次 SIGSEGV（当时 `main.gd` 带语法错误）。修掉脚本错误后，带扩展的 editor-quit 连跑 8 次 0 崩溃；无扩展对照 8 次 0 崩溃。相关性指向"脚本解析失败 + 编辑器退出"，**未证实**，M1B 的生命周期用例专门覆盖它。

> M1B 复核 `[已验证 2026-10-31]`：补上 `classdb_unregister_extension_class` 反注册后，`--editor --quit` 连跑 **8 次全部 rc=0，0 崩溃**，且 `logs/editor-pass-{1..8}.log` 里 `still registered` 与 `ObjectDB instance` 两条告警**各 0 次**。上述 SIGSEGV 不再复现，归因仍保留为"脚本解析失败 + 编辑器退出"的相关性，不升级为结论。

### M1B — 证明架构成立，而不只是"加载成功" `[已完成 2026-10-31]`

用户明确要求不把首次加载当架构验证。六项，每项都要真机日志：

| # | 用例 | 通过判据 | 风险 | 实测（`logs/phase1b-run-4.log`，exit=0，failures=0） |
|---|---|---|---|---|
| B1 | `Node2D` 子类：创建、`add_child`、`free` | `_ready` 触发顺序正确；无 ObjectDB 泄漏 | 中 | 通知序列 `0,18,32,31,10,2010,27,13`——`0`(POSTINITIALIZE) < `10`(ENTER_TREE) < `13`(READY)；`get_class()="NativeNode2D"`、`is Node2D=true`；退出无 ObjectDB 告警 |
| B2 | `RefCounted` 子类 | 引擎 refcount 与 K/N `StableRef` 不双持；循环不崩 | **高** | `IS_REF_COUNTED=true`，`get_reference_count()=1`；`bump()`×3 → `value()=3`；置 null 后 `freed` delta=**1**；`reference/unreference` 回调计数 10/11。**K/N 侧完全不参与 refcount**，无双重所有权 |
| B3 | `Sprite2D` 属性读写 + 方法调用 | 属性往返一致，检查器可见 | 低 | 扩展自有 `label = "kotlin-owned"` 往返一致、`has_label()=true`；继承属性 `frame=5 / position=(30,40) / centered=false` 走引擎 setter 未被拦截；`label` 出现在 `get_property_list()` |
| B4 | Signal：Godot → Kotlin 回调 | 连接、发射、断开后不野指针 | 中高 | `SceneTree.process_frame` 6 帧 → `hits=6`；`disconnect` 后再等 4 帧 → `hits=0`；`Timer.timeout`（另一条引擎发射路径）→ `hits=1` |
| B5 | 生命周期：`_ready`/`_process`/销毁 | 帧回调计数单调；节点 free 后不再收到 `_process` | 中 | 6 帧 `ticks=6`；`remove_child` 后日志 `30,2000,17×6,11,33,19` 含 `11`(EXIT_TREE)；重新 `add_child` 后 `ticks 6→10`（恢复） |
| B6 | 压力：create/free 混合三类 | 无崩溃、内存有界、ObjectDB 泄漏 0 | 中 | 3 批 ×6000 = **18,000 实例**：`NODES 6000/6000`、`SPRITES 6000/6000`、`COUNTERS 6000/6000`（created/freed 精确相等）；进程内存 delta 第 1 批 **1,299,308 B**、第 2 批 **0**、第 3 批 **0**；显式 `GC.collect()` 后 K/N root set `stableReferences 3 → 3`（**delta=0**），`markedCount=73` |

**判据结论**：
- `[已验证]` B2 通过，**不需要任何 K/N 侧 GC 暂停协调**——refcount 全权在引擎，扩展的 `reference/unreference` 只是观察。§6.2 的 fork 触发条件**未成立**。
- `[已验证]` B4 的 connect→emit→disconnect 全链路无野指针，断开后回调归零。
- `[已验证]` 上一轮遗留的 "+1,356,364 字节到底是 K/N GC 滞后还是真泄漏"已有答案：三批同构压力下第 2、3 批进程内存 **0 增长**，`stableReferences` 在完整 GC 后仍是 **3**，存活对象 **73** 个 → 那 1.3 MB 是**一次性分配器扩容（arena/容量），不是泄漏**。
- `[部分验证]` 需要如实记录的测量缺陷：`gc_heap_bytes` 在批间三次读数完全相同（`6029312`），因为 `GC.lastGCInfo` 只在**周期结束后**刷新，批间没有强制周期 → 那三个数只是同一次采样的复读，不能当作"堆在批间稳定"的证据。真正的证据是 `stableReferences` delta 和第 2/3 批的进程内存 delta。
- `[已验证]` 生命周期反注册：`classdb_unregister_extension_class` 必须在 deinitialize 里调用，否则退出时报 `Extension class 'NativeNode2D' is still registered at exit`（本轮已消除）。

**B7 — 追加用例（不属于原六项判据）**：因为反注册现在真的会释放 nativeHeap/StringName 存储，而这条释放路径原本只在进程退出时跑一次、错了也看不见，所以加了一个进程内 `unregister → 读 ClassDB → register` 的探针，探针方法挂在永不反注册的 `NativeHello` 上。

| 时刻 | `ClassDB.class_exists("NativeNode2D")` | `ClassDB.can_instantiate(...)` |
|---|---|---|
| 反注册前 | true | true |
| `phase1b_unregister()` 后 | **false** | false |
| `phase1b_register()` 后 | **true** | **false** |

- `[已验证]` 释放路径本身安全：反注册后 `class_exists` 变 false、无崩溃、无 ObjectDB 泄漏告警、exit=0，说明引擎没有留着我们释放的指针。
- `[已验证现象]` **重注册后类重新出现在 ClassDB，但不可实例化**（`Cannot get class` → `can only be instantiated by editor` → `not instantiable`）。
- `[机制已定位，源码版本有偏差]` 根因不在"重注册"本身，而在**注册的时机**。本地 `../godot` checkout（`4.7-stable-3417-g95c0fa5fe8`，不是完全同一棵树，结论按 4.8-beta2 行为实测反推）里：
  - `core/object/class_db.cpp:1967` — `c.api = p_extension->editor_class ? API_EDITOR_EXTENSION : API_EXTENSION;`
  - `core/extension/gdextension.cpp:513` — `extension->gdextension.editor_class = self->level_initialized == INITIALIZATION_LEVEL_EDITOR;`（即 **editor 与否取自注册那一刻的初始化层级，不是我们传的 `is_exposed`/`is_runtime`**）
  - `main/main.cpp:797-800` — tools 构建的 `Main::setup()` 无条件跑到 `initialize_extensions(INITIALIZATION_LEVEL_EDITOR)`，所以**用编辑器二进制跑游戏时 `level_initialized` 停在 EDITOR**；此时任何后注册的类都会被打成 editor-only
  - 层级顺序取自我们自带的 4.8-beta2 头文件（`:52-56`）：CORE=0 < SERVERS=1 < SCENE=2 < **EDITOR=3**
  - `class_db.cpp:589-591` 的 `(ti->api == API_EDITOR || API_EDITOR_EXTENSION) && !Engine::is_editor_hint()` 正是那句报错
  - 推论：**类注册只应在 `initialize` 回调内完成**。延后注册的分类由"当时恰好处在哪个层级"决定，与扩展自己的意图无关。
- `[已验证]` 这条直接否证了"编辑器内重载 = 重新注册类"的设想。M2 的 reload 只能是**脚本实例级**（`ScriptLanguageExtension::_reload_scripts` 是 GDVIRTUAL2_REQUIRED，`script_language_extension.h:686-688` 确实转发给扩展；`ScriptExtension::_editor_can_reload_from_file` 也在导出面里）或**整库卸载 + 重启**（`gdextension.h:46 bool reloadable = false`、`:132 editor_can_reload_from_file() { return false; } // Reloading is handled in a special way.`、`gdextension_manager.cpp:176` 对 `!is_reloadable()` 直接报错）。§8 的"一条 Gradle 命令 + reload"降级为待验证目标。

### M2 — Kotlin 成为可挂载的脚本语言（不 fork）

交付：`KotlinScriptLanguage`（60 方法，先实现 ~15 个关键：`get_name`/`get_type`/`get_extension`/`init`/`finish`/`validate`/`create_script`/`get_recognized_extensions`/`frame`/`thread_enter`/`thread_exit`/`get_global_class_name`/`handles_global_class_type`/`debug_get_stack_level_count`/`debug_get_error`）+ `KotlinScript`（37 方法，关键：`can_instantiate`/`instance_create`/`get_instance_base_type`/`has_method`/`get_method_info`/`get_script_method_list`/`get_script_property_list`/`is_tool`/`reload`）+ `ScriptInstanceInfo3` 26 回调。

验收：在**未修改的官方 Godot 4.8-beta2 编辑器**里，新建 `player.kt`，挂到 `Node2D`，重写 `_ready()` 打印，按 F5 运行看到输出；`@Export var speed: Float` 出现在检查器并可改；信号能在 Connections 面板里选到 Kotlin 方法。

明确不做：完整 API 生成、Android/iOS。

### M3 — 编辑器体验 + 三端导出

- 编辑器：模板生成（`make_template`）、补全（`complete_code`/`lookup_code`）、global class 列表（`get_global_class_name` → "New Class" 对话框能看到 Kotlin 类）。
- 导出：macOS / Android `.so` / iOS `.a`。iOS 走 apple_embedded 路径，`[已验证]` 引擎导出器自己生成 `register_dynamic_symbol` 垫片并加 `-Wl,-U,_game_library_init`（`editor/export/gdextension_export_plugin.h:145-163`），所以 Kotlin 侧只需保证 `@CName` 符号名一致。
- 4.7.2 兼容：注册时按运行时探测选择 `classdb_register_extension_class6`（4.8）/ `4`（4.7.2），`GDExtensionInterfaceObjectSetScriptInstance` 的 typedef 差异按版本分别 cinterop。
- 真机：Android 设备 + iPhone 各跑通一个含 Kotlin 脚本的最小场景。

### M4 —（可选，需触发条件）引擎内 `modules/kotlin`

只有 §6.2 的硬边界被**实测**撞到才启动。届时基线按 §2 计：胶水 ~17.7k C++ 行起步，且要长期跟随主干。

---

## 5. 构建与复现

```sh
# 不需要 sudo，不需要改 Xcode 全局激活
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer   # Xcode 27.1 (27A9275)
# Gradle 自带 provisioning 的 Temurin 24；系统里没有其它 JDK，`/usr/libexec/java_home` 找不到
export JAVA_HOME="$HOME/.gradle/jdks/eclipse_adoptium-24-aarch64-os_x.2/jdk-24.0.1+9/Contents/Home"

cd godot-kotlin/binding
./gradlew linkDebugSharedMacosArm64                    # 产物 build/bin/macosArm64/debugShared/
cp build/bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib \
   ../test-project/addons/godot-kotlin/bin/debug/

G=../tools/Godot.app/Contents/MacOS/Godot              # 4.8.beta2.official.cafc17a19
$G --headless --path ../test-project --editor --quit   # 生成 .godot/extension_list.cfg
$G --headless --path ../test-project --quit-after 2000 # M1 NativeHello 驱动
$G --headless --path ../test-project res://scene/phase1b.tscn   # M1B 六项，exit=0 即全绿
```

ABI 复核工具（不是猜测类型/成员名的替代手段）：

```sh
# cinterop 生成的 Kotlin 类型
~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/bin/klib dump-abi \
    binding/build/classes/kotlin/macosArm64/main/cinterop/godot-kotlin-binding-cinterop-godot
# Kotlin/Native stdlib 运行时 API（GC、MemoryUsage、StableRef 统计）
~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/bin/klib dump-abi \
    ~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/klib/common/stdlib
```

`dump-metadata` 对 `klib/common/stdlib/default` 会报 "Not a Kotlin library"——klib 根是 `klib/common/stdlib`，`default/` 只是它的 target 分层目录。

坑（均已实测）：
1. `.godot/extension_list.cfg` 不存在时，`--path` 直接跑游戏**不会加载任何 GDExtension**，且**不报错**——只表现为 `ClassDB.class_exists()` 为 false。必须先跑一次 `--editor`。
2. cinterop 找不到头文件：`gdextension_interface.h` 必须与 `.def` 同目录，并在 `build.gradle.kts` 里 `includeDirs(cinteropDir)`。
3. 所有引擎回调必须顶层函数（§3.1 第 5 条）。
4. `tools/`（680 MB 引擎发行包）与 `test-project/.godot/` 已进 `.gitignore`；`godot-api/` 的 API 快照**保留入库**，它是 ABI 回归的唯一对照物。

---

## 6. 风险与止损

### 6.1 风险登记

| 风险 | 影响 | 缓解 | 状态 |
|---|---|---|---|
| K/N GC 与引擎所有权互不知晓 | 随机崩溃、UAF | B2/B6 早测；必要时对象只由引擎持有、Kotlin 侧仅存 `StableRef` 句柄 | **已缓解**（B2：refcount 全权引擎；B6：18,000 实例 create==free、GC 后 `stableReferences` delta=0） |
| K/N 运行时线程模型 vs Godot 多线程 | 跨线程调用崩 | 实现 `thread_enter`/`thread_exit`；M2 强制 | 未测 |
| K/N 二进制体积（M1B dylib debug 未 strip 1811856 字节） | 移动端包体 | release + `-Xbinary=...` 调优；量级可接受 | 待测（M3） |
| 无上游先例（K/N→GDExtension 语言集成） | 踩坑无人参考 | M1 已自建先例；`godot-dotnet` 证明 GDExtension 语言层路线本身成立 | 部分缓解 |
| 4.8 beta ABI 再变 | 重编 | API 快照入库 + proc 名运行时探测 | 已缓解 |
| K/N 无 iOS 静态库 + Godot apple_embedded 组合的符号可见性 | iOS 导出失败 | M3 首项即测 | 未测 |
| 类级重注册不可用（B7 实测：重注册后 `can_instantiate=false`） | 编辑器内热重载做不到，只能整库卸载/重启 | M2 的 reload 走 `ScriptExtension.reload`（脚本实例级），不碰 ClassDB 类注册 | **已证实，需绕开** |
| StringName/String 生命周期误用（曾两处 UB） | 随机崩溃、检查器脏数据 | §3.1 第 7/8 条已固化；注册结构体统一由 `NativeMethodRegistration` 释放 | 已修 + B7 覆盖 |

### 6.2 启动 M4（fork）的**触发条件**——必须是实测失败，不接受"感觉不行"

1. `ScriptLanguageExtension` 无法让 `instance_create` 返回的 ScriptInstance 在 `add_child` 路径上正确收到 `_ready`（B1/B5 失败且确认是桥接层缺失，不是我们的实现 bug）；或
2. `GDExtensionScriptInstanceInfo3` 的 refcount 回调不足以让 RefCounted 与 K/N GC 共存（B2 失败且给出最小复现）；或
3. 编辑器 `--editor --quit` 崩溃被证明只在使用 GDExtension 语言时出现且无法绕过；或
4. iOS 静态 GDExtension 无法承载脚本语言（M3 实测）。

`[已验证]` 2026-10-31 M1B 结束时：条件 1、2 未触发（B1/B5/B2 全绿），条件 3 未复现（补上反注册后 editor-quit 8/8 rc=0）。M4 仍然只是备选项。

### 6.3 项目级止损

- 若 M1B 的 B2 + B4 两项在 **两周内** 无法同时通过，暂停 Kotlin 路线，把游戏逻辑退回 GDScript/C#，Kotlin 侧只保留已验证的类绑定层作为工具库。
  `[已解除 2026-10-31]` B2 与 B4 同时通过（`failures=0`，exit=0），该止损线未触发。
- 任何时候出现"需要改引擎源码才能继续"的结论，先复核 §0.2 的 123 个接口清单是否真的用尽，再决定是否进 M4。

---

## 7. 许可合规

| 来源 | 许可 | 用法 |
|---|---|---|
| Godot 引擎 / `gdextension_interface.h` / `extension_api.json` | MIT | 直接依赖，头文件原样入库 |
| `kingg22/kogot` | **无授权** | 禁止复制任何文件；仅其 issue 列表作为公开风险清单 |
| `godot-rust/gdext` | MPL-2.0 | 本方案不使用；若未来使用需按文件级 MPL 义务处理 |
| Gradle wrapper 脚本 | Apache-2.0 | 从 kogot 仓库复制的仅是 Gradle 官方 wrapper 工具文件，非其实现代码 |
| 本项目产物 | 待定 | 建议 MIT，与引擎一致 |

---

## 8. 待办（按优先级）

1. ~~M1B 六项（B2/B4 为判据）~~ — `[已完成 2026-10-31]`，六项全绿，`failures=0`
2. ~~归因 editor-quit SIGSEGV~~ — `[已消除]` 反注册补齐后 8/8 rc=0；根因结论仍标"未证实"，见 §4 M1 末尾复核
3. ~~两处 StringName/String 生命周期 UB~~ — `[已修 2026-10-31]`（§3.1 第 7/8 条），M1B 重跑仍全绿；B7 覆盖新增的释放路径
4. **M2 硬约束**：类必须在 `initialize` 回调内注册完；语言层的 reload 走 `_reload_scripts`/`_reload_tool_script`，不得重注册类（§3.1 第 9 条、§4 B7）
5. M2 语言层骨架（`ScriptLanguageExtension` + `ScriptExtension` + `ScriptInstanceInfo3` 26 回调）
6. M1B 遗留的测量缺陷：`gc_heap_bytes` 批间复读。若 M2 需要逐批堆趋势，改为读 `GC.lastGCInfo.epoch` 前后差，或在每批后强制 `collect_garbage()`
7. K/N 二进制体积：release link + strip 后重新量一次（当前 debug 1.81 MB 不是发布数据）
8. 本地引擎源码在 `../godot`（`4.7-stable-3417-g95c0fa5fe8`）。查机制可以用，但**每次引用都要重新区分"这份 checkout 的写法"和"4.8-beta2 的实测行为"**，不要混为一谈
9. 远端仓库：用户未提供，**不猜测地址、不声称已推送**
