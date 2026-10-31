# M2 ABI：Kotlin 作为脚本语言的官方通路

对象：`ScriptLanguageExtension` / `ScriptExtension` / `ScriptInstanceInfo3` 的 C ABI 契约。
度量口径：`[已验证]` = 官方 `gdextension_interface.h`（4.8-beta2 快照）或本地引擎源码行号，或 `extension_api.json` 快照字段；`[假设]` = 推断，未经运行验证。
本地引擎 checkout 是 `4.7-stable-3417-g95c0fa5fe8`，用于查机制；**结论一旦涉及运行时行为，必须回 4.8-beta2 实测**。

---

## 1. 语言注册通路 `[已验证]`

C ABI **没有** `script_server_register_language` 这类 proc（在 4.8-beta2 头文件里 grep `register_language` 无命中）。官方给扩展留的是** scripting API 路径**：

- `Engine.register_script_language(language: ScriptLanguage /*required*/)` — `extension_api.json` 快照里 method 存在，compat hash `1850254898`；`Engine.unregister_script_language` 同 hash；`Engine.get_script_language_count`（`2455072627`）、`Engine.get_script_language(index: int /*int32*/)`（`2151255799`）。
- 引擎侧转发：[core_bind.cpp:2043-2046](file:///Users/brian/projects/MMORPG/godot/core/core_bind.cpp#L2043) `Engine::register_script_language` → `ScriptServer::register_language`。
- `ScriptServer::register_language` 的约束（[script_language.cpp:239-258](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L239)）：`MAX_LANGUAGES` 上限、**按 `get_extension()` / `get_name()` / `get_type()` 三者查重**，任一重复返回 `ERR_ALREADY_EXISTS`；若 `languages_ready` 已为真，注册时**立即调用 `p_language->init()`**（注释明确说这是"编辑器里首次导入 GDExtension"的路径）。

M2 的调用序列（`[假设]`，需在 4.8-beta2 上实测）：
1. 在扩展 `initialize` 回调里注册 `KotlinScriptLanguage` / `KotlinScript` 两个类（父类名分别是 `ScriptLanguageExtension`、`ScriptExtension`）；
2. 用 `classdb_construct_object("KotlinScriptLanguage")` 拿到引擎 `Object*`（与 M1 的 `create_instance3` 返回引擎指针这一事实一致）；
3. 经 `object_get_method` + `variant_get_ptr_constructor` 造一个持有该指针的 `ScriptLanguage` Variant，调用 `Engine.register_script_language`。

`RequiredParam<ScriptLanguage>` 的 ptrcall 编码是 `[未验证]` 项：`ptr_to_arg.h` 里 `PtrToArg<RequiredParam<T>>::EncodeT = RequiredParam<T>::persistent_type`（[method_ptrcall.h:296-310](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L296)），实际就是裸 `T*`。第 3 步必须用 `classdb_get_method_bind("Engine","register_script_language",1850254898)` 拿到 bind 后按 ptrcall 试，失败再看 `object_call_godot`。

## 2. 基类与回调数量 `[已验证]`

| 项 | 来源 | 数量/事实 |
|---|---|---|
| `ScriptLanguageExtension` | `extension_api.json`（inherits `ScriptLanguage`，非 RefCounted） | **60 个方法**；引擎侧定义在 [script_language_extension.h:237](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L237)，内部 `EditorAdapter final : public EditorLanguage`（`:294`） |
| `ScriptExtension` | `extension_api.json`（inherits `Script`，**RefCounted**） | **37 个方法** |
| `GDExtensionScriptInstanceInfo3` | 头文件 :663-691 | **26 个回调**。相对 Info2 新增 `get_class_category_func`（可置 NULL 走默认）、`get_method_argument_count_func`、`free_property_list_func`→`FreePropertyList2`、`notification_func`→`Notification2` |

`ScriptExtension` 是 RefCounted ⇒ 脚本对象的存活由引擎 refcount 决定，与 M1B 的 B2 同一模型。
`[已验证]` 但 **`ScriptLanguage` 直接继承 `Object`、不是 RefCounted**（快照：`Object → ScriptLanguage(inherits Object, is_refcounted=false, is_instantiable=false) → ScriptLanguageExtension(is_refcounted=false, is_instantiable=true, 60 methods)`）⇒ **语言实例的生命周期完全由扩展自己负责**：`ScriptServer::_languages[]` 只存裸指针（`script_language.cpp:249`），不接管所有权。因此 deinitialize 的顺序必须是先 `Engine.unregister_script_language`，再 `object_destroy` 我们自己的实例——反了就是退出崩溃（和 M1 的 editor-quit 同一类问题）。

`[已验证]` **虚方法名全部带下划线前缀**，权威名单是快照里那 60 个：`_get_name` / `_init` / `_get_type` / `_get_extension` / `_finish` / `_get_reserved_words` / `_get_comment_delimiters` / `_validate` / `_create_script` / `_get_recognized_extensions` / `_supports_builtin_mode` / `_has_named_classes` / `_can_inherit_from_file` / `_thread_enter` / `_thread_exit` / `_frame` / `_handles_global_class_type` / `_get_global_class_name` / `_reload_scripts` / `_debug_*` …。`get_virtual_call_data(name)` 收到的就是这些字面量。
`[已验证]` **扩展侧一律是"返回值风格"，不是引擎 C++ 里的出参风格**：头文件 :697 是 `GDVIRTUAL0RC(PackedStringArray, _get_recognized_extensions)`，JSON 也记为 `-> PackedStringArray`；`ScriptLanguage::get_recognized_extensions(List<String>*)` 那种 C++ 虚函数是 `EditorAdapter`/引擎内部的事。另外 **`_is_running` 不在这 60 个里**，不要照着 `ScriptLanguage` 的 C++ 接口去实现。

## 3bis. spike 1 之前必须实测的三个 ABI 点（都是第一/二类，不是接口缺口）

1. **返回槽是"未初始化存储"还是"已默认构造的对象"。**`make_wrappers.py:77` 展开出 `m_ret ret; ZeroInitializer<m_ret>::initialize(ret);`，而 `ZeroInitializer` **只对 scalar 生效**（[type_info.h:284-290](file:///Users/brian/projects/MMORPG/godot/core/variant/type_info.h#L284)）⇒ 返回 `String` 时槽里是一个**活着的默认构造 String**。可 4.8 头文件里**没有** `string_operator_assign`，`PackedStringArray` 只暴露 `packed_string_array_operator_index{,_const}`（`:2253`/`:2266`，无 append/resize）⇒ 既不能赋值，也不能扩容。现有 `gdNativeHelloPtrCall` 直接 `stringConstructInPlace(rReturn, …)`（就地构造）能跑通 50k 次调用，说明"槽可按未初始化对待"在实践中成立，但这是 `[推断]`。
   **实验**：返回 String 的方法连续调 1 万次，同时读回值 + 观测内存与 `ObjectDB` 泄漏计数；`PackedStringArray` 返回值另测（若确实无合法构造路径，则 `_get_recognized_extensions` 只能返回空数组并把扩展名注册改走 `_get_extension()` 单值路径）。**这条决定 M2 所有返回非 scalar 的虚方法写法，必须最先定。**
2. **`RequiredParam<ScriptLanguage>` 的 ptrcall 实参编码**：`PtrToArg<RequiredParam<T>>::EncodeT = RequiredParam<T>::persistent_type`（[method_ptrcall.h:296-310](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L296)）推定为裸 `T*`，未实测。`Engine.register_script_language` 一次调用即可判定。
3. **`classdb_get_method_bind(class, method, hash)` 的 hash 语义**：`Object.notification` 用的是快照里的 `4023243586`（M1 已跑通，成立）。但 `register_script_language` 与 `unregister_script_language` 在 JSON 里是**同一个 hash `1850254898`**（`get_script_language_count` = `2455072627`，`get_script_language` = `2151255799`）。**同 hash 的两个方法能否被正确区分，必须实测**——不能猜；若区分不了就改用 `object_call`（Variant 路径）注册。

`[已修 2026-10-31]` 顺带发现并改掉一处同类错误：`postInitialize` 曾把 `Object.notification` 的 `what` 写成 4 字节 `IntVar`，而 `PtrToArg<int32_t>::EncodeT` 是 **int64_t**（[method_ptrcall.h:156](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L156)，`convert` 按 `const int64_t*` 解引用）⇒ 引擎从 4 字节槽读 8 字节。见 [NativeHello.kt:189-194](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/NativeHello.kt#L189)。`reversed` 是真 `bool`（EncodeT=uint8_t），保持 `UByteVar` 正确。

## 3. 扩展虚方法的调用约定 `[已验证]`——这是 M2 最容易写错的一层

引擎侧每个 `GDVIRTUALnRC` 展开成的调用点见 [make_virtuals.py:22-42](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L22)：

```cpp
PtrToArg<m_ret>::EncodeT ret;                       // 仅当有返回值
GDExtensionConstTypePtr argptrs[n] = { &argval0, … } // 每个 argval_i 是 PtrToArg<m_type_i>::EncodeT
call_virtual_with_data(instance, &sn, userdata, (GDExtensionConstTypePtr*)argptrs, &ret);  // 有返回值
                                                            // 无返回值时最后一步传 nullptr
```

由此得到四条硬规则：

1. **GDExtension 类虚方法（`get_virtual_func` / `call_virtual_with_data` 这条路径）共用一个函数指针签名** `void(*)(GDExtensionClassInstancePtr, const GDExtensionConstTypePtr* p_args, GDExtensionTypePtr r_ret)`（头文件 `:244`）。⇒ Kotlin 侧不需要为 60+37 个方法各写一种 C 签名，只需按方法名分派，用 `get_virtual_call_data_func2` + `call_virtual_with_data_func`（`:262`/`:263`）最合适，因为一个不捕获的 `staticCFunction` 就能承载全部分派。
   **限定范围：这条不适用于 `GDExtensionScriptInstanceInfo3` 的 26 个回调。**它们各有独立 typedef（如 `GDExtensionScriptInstanceSet = void(*)(instance, GDExtensionConstStringNamePtr name, GDExtensionConstVariantPtr value)`，`:243`/`:599-600`/`:663-691`），**参数不是 `p_args[]` 数组而是逐个类型化形参，所有权也各自规定**。26 个必须逐个核对签名和引用归属，不能套用本节。
2. **`p_args[i]` 不是"参数本身"，是指向 `EncodeT` 槽的指针**；`r_ret` 同理是**指向 `EncodeT` 槽的指针**，不是 Variant。
3. **无返回值的虚方法 `r_ret == nullptr`** ⇒ 任何实现第一件事就是不要无条件写 `r_ret`。
4. 返回值最终由引擎做 `r_ret = (m_ret)ret;`（[make_virtuals.py:176](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L176)），所以扩展**只写槽，不构造 Variant**。

### 3.1 `EncodeT` 宽度表（M2 用到的部分）`[已验证]`

出处：[method_ptrcall.h:146-260](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L146)。写错宽度=直接踩坏相邻栈内存，cinterop 抓不到。

| C++ 类型 | `EncodeT` | 槽宽度 | Kotlin 写法 |
|---|---|---|---|
| `bool` | `uint8_t` | **1 字节** | `dest.ptr[0] = if (v) 1 else 0` —— **禁止**写 `ByteVarOf` 之外的 Int |
| `int8/16/32`、`uint8/16/32` | `int64_t` | 8 字节 | 32 位在 ptrcall 里被**提升成 int64**（`get_script_language` 的 index、`get_member_line` 的返回都是这种） |
| `int64_t` / `uint64_t` | 自身 | 8 字节 | — |
| `float` | `double` | 8 字节 | **禁止**按 4 字节写 |
| `double` | 自身 | 8 字节 | — |
| `enum`（含 `Error`）、`BitField<E>` | `int64_t` | 8 字节 | `validate`/`reload` 返回 `Error` 走这条 |
| `String` / `StringName` / `NodePath` / `Array` / `Dictionary` / `Callable` / `Signal` / `RID` | 自身（Direct） | 8 字节**指针** | 槽里是**引擎对象指针**，直接按不透明指针读；取出字符串要走 `string_*` interface |
| `Variant` / `Color` / `Vector3` / `Basis` / `Transform3D` / `AABB` / `Plane` | 自身（ByReference） | 8 字节指针 | 同上 |
| `T*`（如 `ScriptLanguage*`、`Object*`） | `Object*` / `const Object*` | 8 字节 | 存/取裸引擎指针 |
| **`Ref<T>`** | **`Ref<T>`（活的 C++ 对象）** | 8 字节指针 | **不能直接写指针**，见下 |

### 3.2 `Ref<T>` 返回值是唯一的真陷阱 `[已验证机制，未验证落地]`

`PtrToArg<Ref<T>>::EncodeT = Ref<T>`，且 `encode` 做的是 `*(Ref<T>*)p_ptr = p_val`——**赋值会 ref/unref**（[method_ptrcall.h:274-290](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L274)）。`ScriptExtension` 里 `get_base_script`、`make_template`、`instance_create` 等返回 `Ref<Script>`，都落在这里。

把裸对象指针直接写进槽会让引擎的临时 `Ref` 析构时把引用计数减回去，等于提前释放。**正确做法**是调用 `ref_set_object(GDExtensionRefPtr p_ref, GDExtensionObjectPtr p_object)`（头文件 `:2681`，since 4.1）——它由引擎内部完成计数迁移；读取侧对称用 `ref_get_object`（`:2670`）。`[假设]` 该函数对 `Ref<Script>` 槽可直接使用，M2 第一个 spike 就测这个。

## 4. M2 的第一个可执行 spike（顺序即依赖）

0. **实验 0（先做，它卡住 spike 1 的写法）**：判定**非 scalar 返回槽到底是"未初始化存储"还是"已默认构造的对象"**，以及返回值的 ref 迁移。三条互斥候选，各跑 10k 次读回值 + 泄漏计数 + 内存趋势：
   - (a) 就地构造：`string_new_with_utf8_chars_and_len2(slot, …)` —— 现有 `gdNativeHelloPtrCall` 走这条，已跑通 50k 次无崩溃、`ObjectDB instances leaked` 为 0 `[已验证]`，但不能排除只是 NIL/空 String 无资源可漏而**没暴露问题** `[推断]`。
   - (b) 赋值进活对象：4.8 **没有** `string_operator_assign` proc `[已验证]`；若槽是活对象则只剩"先析构再构造"一条路，而析构 proc 是 `variant_get_ptr_destructor(VARIANT_TYPE_STRING)`，它对 raw String payload 有效（`variant_destruct.h:39-48`，M1B 已用于 StringName）。
   - (c) 直接返回**非 String 的等价信息**：`_get_name`/`_get_type`/`_get_extension` 都是返回 String，绕不开，所以只能由 (a)/(b) 判定。
   **判据**：把一个**长**字符串（>16 字节，强制走堆分配而非 SSO/内联缓冲）返回 10k 次，比较 `OS.get_static_memory_usage()` 增量、进程 RSS 增量与 `GC.lastGCInfo.rootSet.stableReferences`（`[已验证]` 4.8 头文件**没有**任何 String `allocated_bytes` 类 proc，grep 无命中，所以只能靠这些外部指标 + 取值正确性）。`[注意]` M1 曾证明 56 B 静态内存指标不足以证明不泄漏（外部复核第 3 点，已采纳），所以必须用**重复批次相等**的判据，不能只看一次增量。
   **同类问题也适用于 `PackedStringArray` 返回值**：头文件里 PackedStringArray 只有 `packed_string_array_operator_index{,_const}`（`:2253`/`:2266`），没有 append/resize ⇒ 若不能就地构造，`_get_recognized_extensions` 只能返回空数组，`.kt` 文件识别需改走别的路径。

1. `KotlinScriptLanguage` 注册 + `Engine.register_script_language` 成功 ⇒ `$G --headless --quit` 打印里语言列表出现 "Kotlin"，且 `get_extension()` = `"kt"` 被 `ScriptServer::get_language_for_extension` 认到。**这一步同时验证 §1 的 RequiredParam 编码。**
   **spike 1 的验收不止"注册成功"，四条缺一不可**（外部复核第 3 条）：
   - **S1-a 注册与枚举**：`Engine.get_script_language_count()` 增加，`Engine.get_script_language(i)` 能取回该实例，`ScriptServer::get_language_for_extension("kt")` 命中（用 `Engine` 侧等价查询验证）。
   - **S1-b 引擎主动回调 Kotlin**：引擎自己调用我们实现的语言虚方法并拿到正确返回值——至少 `get_name()=="Kotlin"`、`get_extension()=="kt"`、`get_type()=="KotlinScript"`，且**这些值必须由 Kotlin 侧返回**（改一个常量、看到引擎输出跟着变，才算证明回调通路，不是靠缓存或默认值）。`is_running()`/`init()`/`finish()` 的调用次数要能被 Kotlin 侧计数读回。
   - **S1-c 干净退出**：`--editor --quit` 正常注销，无崩溃、无残留引用、**无重复释放**（`unregister_script_language` 在 deinitialize 里调用；`ObjectDB instances leaked` 与 `still registered` 都必须为零）。
   - **S1-d 错误路径不留半注册状态**：`register_script_language` 失败（重名/超重数，见 `script_language.cpp:242-248` 的三种 `ERR_ALREADY_EXISTS`）时，扩展必须回滚已创建的语言实例并让 `class_exists("KotlinScriptLanguage")` 与语言计数回到调用前状态；构造一个重名场景实测。
2. `instance_create` + `notification_func`：脚本挂 `Node2D`，`NOTIFICATION_READY`(13) 打进 Kotlin ⇒ M2-A。**这一步开始使用 §5 的 26 回调表，不再套用 §3 的通用槽约定。**
3. `get_property_list` + `set`/`get` + `get_property_state`：Inspector 显示并可存盘 ⇒ M2-B。
4. 每步都要过 `--editor --quit` 不崩（M1 的 editor-quit 教训）与 B7 的注册时机约束（类只在 `initialize` 里注册，不重注册）。
5. **M2-F 源码断点提前单独验证**（不等 M2.0 的 C# 基线）：拿一个已有的 K/N 可执行文件在本机试 LLDB 断点与调用栈，先确定"能做到哪一级"这个事实，再决定它是否构成第二类限制。

## 5. `ScriptInstanceInfo3` 26 回调逐个签名核对表 `[已验证，出处=头文件 typedef]`

**本节与 §3 是两套约定，不可互换**：脚本实例回调是**逐个类型化的 C 形参**、有返回值，不是 `(p_args[], r_ret)` 通用槽。返回值宽度同样受 §3.1 影响的地方只有一处需要注意：`GDExtensionScriptInstanceGetPropertyType` / `...GetMethodArgumentCount` 的返回是 `GDExtensionVariantType` / `GDExtensionInt`（都是 64 位枚举/整型 typedef），不是 `int`。

| # | 字段 | typedef（头文件行） | Kotlin 侧要点 |
|---|---|---|---|
| 1 | `set_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr name, ConstVariantPtr value)` | 返回 1 字节 bool 语义；`value` 是**指向 Variant 的指针**，取值要按 variant type 分派 |
| 2 | `get_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr name, VariantPtr r_ret)` | **写进调用方的 Variant 槽**，不是写裸值；Variant 构造/析构走 `variant_new_*` / `variant_get_ptr_destructor` |
| 3 | `get_property_list_func` | `const GDExtensionPropertyInfo *(*)(inst, uint32_t *r_count)` | 返回内存必须在 `free_property_list_func` 里可释放；数组元素是 §3.1 里那个 `hint_string` 类型陷阱的现场 |
| 4 | `free_property_list_func` | `void (*)(inst, const GDExtensionPropertyInfo *list, uint32_t count)` | Info3 用 **2** 版（带 count）；4.3 前的 1 版已废弃 |
| 5 | `get_class_category_func` | `GDExtensionBool (*)(inst, GDExtensionPropertyInfo *r_class_category)` | **可置 NULL 走默认行为**（结构体注释明示），M2 先留 NULL |
| 6 | `property_can_revert_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr)` | Inspector 的 revert 按钮 |
| 7 | `property_get_revert_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr, VariantPtr r_ret)` | 同 #2 的 Variant 槽规则 |
| 8 | `get_owner_func` | `GDExtensionObjectPtr (*)(inst)` | 返回引擎 `Object*`；**所有权**是 `[未验证]`：脚本实例是否持有 owner 的引用需实测 |
| 9 | `get_property_state_func` | `void (*)(inst, PropertyStateAdd add_func, void *userdata)` | **回调进引擎**：对每个要存盘的属性调 `add_func(name, value, userdata)`。存盘内容由此决定，M2-B 的关键 |
| 10 | `get_method_list_func` | `const GDExtensionMethodInfo *(*)(inst, uint32_t *r_count)` | Inspector/连接面板要看到 Kotlin 方法，靠它 |
| 11 | `free_method_list_func` | `void (*)(inst, const GDExtensionMethodInfo *, uint32_t)` | FreeMethodList**2** |
| 12 | `get_property_type_func` | `GDExtensionVariantType (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | 出参是指针，不是返回值 |
| 13 | `validate_property_func` | `GDExtensionBool (*)(inst, GDExtensionPropertyInfo *p_property)` | 可就地修改 property（hint/usage），用于动态隐藏属性 |
| 14 | `has_method_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr)` | 决定 `_ready` 等虚方法能否被引擎找到（§3 之外，这条走脚本实例） |
| 15 | `get_method_argument_count_func` | `GDExtensionInt (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | Info3 新增 |
| 16 | `call_func` | `void (*)(inst, ConstStringNamePtr method, const ConstVariantPtr *args, GDExtensionInt count, VariantPtr r_return, GDExtensionCallError *r_error)` | 这里才有 `args[]` 数组，但元素是**Variant 指针**且带显式 `count`；`r_error` 必须正确填 `GDExtensionCallError`，否则引擎认为调用成功 |
| 17 | `notification_func` | `void (*)(inst, int32_t what, GDExtensionBool reversed)` | **`what` 是 `int32_t` 不是 64 位**（与 #15 不同）；`reversed` 是 1 字节 bool |
| 18 | `to_string_func` | `void (*)(inst, GDExtensionBool *r_is_valid, GDExtensionStringPtr r_out)` | `r_out` 是**指向 String 的指针**，写入要 `string_new_with_utf8_chars` 之类；析构规则同 §3.1 |
| 19 | `refcount_incremented_func` | `void (*)(inst)` | M2-C 的观测点 |
| 20 | `refcount_decremented_func` | `GDExtensionBool (*)(inst)` | **`[已验证]` 返回 true 才表示 Ref 可以死**：引擎基类注释 `core/object/script_instance.h:84` `//return true if it can die`，消费点 `core/object/ref_counted.cpp:99`。扩展侧转发在 `script_language_extension.h:990-991`。M2-C 的判据就从这两行推出来 |
| 21 | `get_script_func` | `GDExtensionObjectPtr (*)(inst)` | 返回脚本对象；`Ref<Script>` 所有权规则适用 §3.2 |
| 22 | `is_placeholder_func` | `GDExtensionBool (*)(inst)` | 与引擎 placeholder 机制相关，M2 先恒 false |
| 23 | `set_fallback_func` | `void (*)(inst, ConstStringNamePtr, ConstVariantPtr)` | `set` 失败后的兜底；**不实现即静默吞属性** |
| 24 | `get_fallback_func` | `void (*)(inst, ConstStringNamePtr, VariantPtr)` | 同上，`get` 兜底 |
| 25 | `get_language_func` | `GDExtensionScriptLanguagePtr (*)(inst)` | 必须返回 §1 注册的那个语言实例指针；返回 NULL 会让引擎侧脚本实例判定失效 |
| 26 | `free_func` | `void (*)(inst)` | 释放 `GDExtensionScriptInstanceDataPtr` 本体 ⇒ K/N 侧 `StableRef` 在此 dispose，**早一次是 UAF，晚一次是泄漏** |

`[已验证]` 结构体字段顺序与"可置 NULL"标注：头文件 :663-691 + 上述 typedef 行。**所有权语义**（#8/#19/#20/#21/#26）是 `M2-C` 要实测的部分，表里标 `[未验证]` 的不得当已知用。

## 6. 尚未解决、且可能构成 §6.4 第三类的点

- `EditorAdapter`（`script_language_extension.h:294`）依赖 `TOOLS_ENABLED`；`extension_api.json` 里这 60 个方法有多少在 extension 的 `get_virtual_func` 名称表里可达，**还没逐个核对**（编辑器补全/模板/调试相关的那批尤其要确认）。
- K/N 编译产物无法原位换码 ⇒ R2/R3 级热重载的预期是**第二类**工具链限制，不是接口缺口（spec §0.3 第 2 条、§6.1 新增风险行）。
- 脚本级 `instance_create` 与 `ScriptInstanceExtension` 的关系：`ScriptInstanceExtension` 不在 `extension_api.json` 里（§0.2 已验证），扩展只能走 `ScriptInstanceInfo3` 的裸回调 ⇒ 没有 C++ 基类可继承，26 个回调全部自己按 §3 的约定实现。**这不是缺口**（信息足够），但要写对只能靠这张宽度表。
