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

M2 的调用序列 `[已验证@4.8-beta2 2026-10-31，spike 1]`（实现见 [ScriptLanguage.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt)）：
1. 在扩展 `initialize`（SCENE 级）回调里注册 `KotlinScriptLanguage : ScriptLanguageExtension`，虚方法通过 `GDExtensionClassCreationInfo6.class_userdata` + `get_virtual_func` 分派（`class_userdata` 存一张 `List<NativeVirtual>` 的 `StableRef`，见 [ClassRegistration.kt:162-167](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ClassRegistration.kt#L162)）；
2. `classdb_construct_object3("KotlinScriptLanguage")` 拿到引擎 `Object*`（create 回调照常走 `object_set_instance`，与 M1 同一模型）；
3. `global_get_singleton("Engine")` + `classdb_get_method_bind("Engine","register_script_language",1850254898)` + `object_method_bind_ptrcall(bind, singleton, [Object*], &int64Result)` ⇒ 返回 `0`。**不需要**构造 Variant，也不需要 `object_call_godot`。
4. 注销同 hash、方法名换成 `unregister_script_language`；必须在 `object_destroy` **之前**，因为 `ScriptServer::_languages[]` 存的是裸指针。

`Engine.get_script_language_count()` / `get_script_language(i)` 在脚本侧可直接用于枚举验证；注意 **`ScriptLanguage` 类对脚本暴露 0 个方法**（快照：`methods: []`），`ScriptLanguageExtension` 的 60 个全是 `_` 前缀虚方法 ⇒ 想从 GDScript 读回 Kotlin 状态必须自己在类上挂探针方法（spike 1 用了 `probe_state`/`probe_switch_names`/`probe_duplicate_register`）。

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

## 3bis. spike 1 之前必须实测的三个 ABI 点 —— 2026-10-31 全部落定 `[已验证@4.8-beta2]`

1. **返回槽是"已默认构造的对象本体"，就地构造即可，不需要赋值 proc。**
   `make_wrappers.py:69-71` 展开出 `m_ret ret; ZeroInitializer<m_ret>::initialize(ret);`，`ZeroInitializer` 只对 scalar 生效（[type_info.h:284-290](file:///Users/brian/projects/MMORPG/godot/core/variant/type_info.h#L284)），而 `PtrToArg<String>::EncodeT = String`（Direct）⇒ 槽里是一个**活的、默认构造的空 String**（`_cowdata == nullptr`）。因此：
   - 写它 = **就地构造**（`string_new_with_utf8_chars_and_len2(slot, …)`），**不需要**先析构（空串没有资源）；
   - "没有 `string_operator_assign`" 不构成阻塞：引擎在调用点自己做 `r_ret = (m_ret)ret;`（[make_virtuals.py:176](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L176)），扩展只需填 `ret`；
   - 同一规则覆盖方法 ptrcall 的返回槽（M1 的 `hello()` 5 万次 + 本次 `probe_state()` 都走这条路，无泄漏告警）⇒ 原 `[推断]` 升级为 `[已验证]`。
   **推论（本次实测到的写法）**：返回 `String` 的虚方法在 Kotlin 侧就一行 `stringConstructInPlace(rRet, value)`，见 [ScriptLanguage.kt `writeStringSlot`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt)。
   **仍然成立的那半**：`PackedStringArray` 槽是活的空数组，而 4.8 头文件只有 `packed_string_array_operator_index{,_const}`（`:2253`/`:2266`），**没有 append/resize/new** ⇒ 扩展无法把一个非空 `PackedStringArray` 交回去。`_get_recognized_extensions` 只能返回空数组。这属于 §6.4 **第三类候选**，本次未触发（这三轮运行里引擎没有调用它），留到 M2-B 与 `ResourceFormatLoaderExtension` 一起定夺。
   **未写返回值是安全的**：所有 EncodeT 要么被 `ZeroInitializer` 清零，要么默认构造，所以"什么都不写"= NIL/0/false/空对象。据此实现了 `_debug_get_current_stack_info` 的 no-op（`GDVIRTUAL0R_REQUIRED(TypedArray<Dictionary>, …)`，[script_language_extension.h:666](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L666)）：不注册回调时引擎会打 `Required virtual method … must be overridden`（[gdvirtual.gen.h:23 生成点](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L100)），注册 no-op 后日志干净且语义正确（空栈信息）。

2. **`RequiredParam<ScriptLanguage>` 的 ptrcall 实参 = 裸 `ScriptLanguage*`（8 字节）`[已验证]`。**
   `RequiredParam<T>::persistent_type` 在 T 非 RefCounted 时就是 `T*`（[object.h:1071-1075](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L1071)），`PtrToArg<RequiredParam<T>>::EncodeT = persistent_type`（[method_ptrcall.h:298-310](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L298)）。本次用 `classdb_get_method_bind` + `object_method_bind_ptrcall`，参数槽 `alloc<COpaquePointerVar>()`、返回槽 `alloc<LongVar>()`（`Error` 是 enum→int64），注册与注销各返回 `0` ⇒ 成立，不需要退回 Variant 调用路径。

3. **`register_script_language` / `unregister_script_language` 共用 hash `1850254898` 不产生歧义 `[已验证]`。**
   `classdb_get_method_bind` 的实现是 `ClassDB::get_method_with_compatibility(classname, methodname, hash, &exists)`（[gdextension_interface.cpp:1633](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1633)）——**方法名在 key 里**，hash 只做兼容性校验。同一进程内两个方法各自取 bind、各自 ptrcall，结果分别是 `OK` 与 `ERR_ALREADY_EXISTS(32)`，互不串味。

`[已修 2026-10-31]` 顺带发现并改掉一处同类错误：`postInitialize` 曾把 `Object.notification` 的 `what` 写成 4 字节 `IntVar`，而 `PtrToArg<int32_t>::EncodeT` 是 **int64_t**（[method_ptrcall.h:156](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L156)，`convert` 按 `const int64_t*` 解引用）⇒ 引擎从 4 字节槽读 8 字节。见 [NativeHello.kt:189-194](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/NativeHello.kt#L189)。`reversed` 是真 `bool`（EncodeT=uint8_t），保持 `UByteVar` 正确。
**反例（本次差点踩的坑）**：类虚方法里的 `int`/`bool` 宽度不同 ⇒ `_has_named_classes` 等返回 `bool` 必须写 **1 字节**（`gdVirtualReturnFalse` 用 `UByteVar`），而 `probe_duplicate_register` 返回 `int` 要写 **8 字节 int64**（`writeIntSlot`）。

`[已修 2026-11-01，spike 3]` **`classdb_register_extension_class_method` 的 `arguments_metadata` 在有参数时不得为 NULL——这条头文件没写、错了直接段错误。**
`GDExtensionClassMethodInfo.arguments_metadata` 是指向 `GDExtensionClassMethodArgumentMetadata` 数组的指针，头文件里只标了"per-argument metadata"没说可为空；引擎在 [core/extension/gdextension.cpp:211-215](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L211) 的循环里对每个入参做 `arguments_metadata.push_back(GodotTypeInfo::Metadata(p_method_info->arguments_metadata[i]))`（[:213](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L213)），**没有 null 检查** ⇒ 注册一个带参数的方法而 `arguments_metadata=NULL` 时在 `classdb_register_extension_class_method` 内部解引用空指针，崩溃点在扩展的 `initialize` 里（第一次编辑器加载即 SIGSEGV，backtrace `registerNativeMethod → KotlinScriptType.register → registerKotlinScript → onInitialize`）。M1/M2 前 5 个 spike 注册的方法全部**无参数**（返回值走 `return_value_metadata`），所以这条从未被触发过。
修法（[ClassRegistration.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ClassRegistration.kt)）：`arguments.isEmpty()` 才允许 NULL，否则 `nativeHeap.allocArray<GDExtensionClassMethodArgumentMetadataVar>(n)` 逐项填 `GDEXTENSION_METHOD_ARGUMENT_METADATA_NONE`（int/bool/enum 的默认元数据），并随注册记录一起 `nativeHeap.free()`。**归因：§6.4 第一类**（我方 ABI 用法错误），不是接口缺口。凡是后续自动生成 1069 个类的方法绑定的代码，必须默认生成 metadata 数组。

## 3. 扩展虚方法的调用约定 `[已验证]`——这是 M2 最容易写错的一层

引擎侧每个 `GDVIRTUALnRC` 展开成的调用点见 [make_virtuals.py:22-42](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L22)：

```cpp
PtrToArg<m_ret>::EncodeT ret;                       // 仅当有返回值
GDExtensionConstTypePtr argptrs[n] = { &argval0, … } // 每个 argval_i 是 PtrToArg<m_type_i>::EncodeT
call_virtual_with_data(instance, &sn, userdata, (GDExtensionConstTypePtr*)argptrs, &ret);  // 有返回值
                                                            // 无返回值时最后一步传 nullptr
```

由此得到四条硬规则：

1. **GDExtension 类虚方法（`get_virtual_func` / `call_virtual_with_data` 这条路径）共用一个函数指针签名** `void(*)(GDExtensionClassInstancePtr, const GDExtensionConstTypePtr* p_args, GDExtensionTypePtr r_ret)`（头文件 `:244`）。⇒ Kotlin 侧不需要为 60+37 个方法各写一种 C 签名，只需按方法名分派。
   **spike 1 落地选了简单的那半**：`GDExtensionClassCreationInfo6.class_userdata` 存一张 `List<NativeVirtual>`（`StableRef`），`get_virtual_func`（`:260`）按 StringName 线性查表返回 `GDExtensionClassCallVirtual`；引擎会按 (instance, virtual) 缓存返回的指针，所以查表只发生在首次。`get_virtual_call_data_func2`/`call_virtual_with_data_func`（`:262`/`:263`）留作后续优化（省一次间接调用），**不是必需**——`[已验证]` 只靠 `get_virtual_func` 就能让 11 个语言虚方法全部被引擎调到。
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
| `String` / `StringName` / `NodePath` / `Array` / `Dictionary` / `Callable` / `Signal` / `RID` | **自身（Direct）** | 按快照：`String`/`StringName`/`NodePath`/`Array`/`Dictionary`/`RID` = 8 B、`Callable`/`Signal` = 16 B、`PackedStringArray` = 16 B（`double_*` 下 Variant=40） | `PtrToArgDirect<T>::EncodeT = T`（[method_ptrcall.h:41-49](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L41)、`:172`/`:206`/`:208`/`:210`/`:213`）⇒ 槽里是**对象本体**，不是"指向引擎对象的指针"；`p_args[i]` 才是指向该本体的指针。**只能调引擎 proc 写入**（`string_new_with_utf8_chars_and_len2` 等），不要按自己算的宽度 memcpy |
| `Variant` / `Color` / `Vector3` / `Basis` / `Transform3D` / `AABB` / `Plane` | **自身（ByReference）** | 按快照：`Variant` 24/40、`Color` 16、`Vector3` 12（float）/24（double）、`Basis` 36/72、`Transform3D` 48/96、`AABB` 24/48、`Plane` 16/32 | 同上：`PtrToArgByReference<T>::EncodeT = T`（[method_ptrcall.h:63-72](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L63)）。宽度随 `real_t` 配置变，**任何内联结构体都要用 `extension_api.json` 的 `builtin_class_sizes` 查，不许写常量** |
| `T*`（如 `ScriptLanguage*`、`Object*`） | `Object*` / `const Object*` | 8 字节 | 存/取裸引擎指针 |
| **`Ref<T>`** | **`Ref<T>`（活的 C++ 对象）** | 8 字节指针 | **不能直接写指针**，见下 |

### 3.2 `Ref<T>` 返回值是唯一的真陷阱 `[机制已验证，落地已验证@spike 2]`

`PtrToArg<Ref<T>>::EncodeT = Ref<T>`，且 `encode` 做的是 `*(Ref<T>*)p_ptr = p_val`——**赋值会 ref/unref**（[method_ptrcall.h:274-290](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L274)）。

**本段原先举的三个例子，spike 2 核对后只有一个成立** `[已验证@4.8-beta2 + 本地源码]`：

| 返回槽 | `EncodeT` 实际类型 | 正确写法 | 证据 |
|---|---|---|---|
| `_instance_create` | `GDExtensionPtr<void>`（**裸指针**，不是 `Ref`）——`GDVIRTUAL1RC_REQUIRED(GDExtensionPtr<void>, _instance_create, Object *)`（[script_language_extension.h:63-68](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L63)） | 直接写指针，**不要** `ref_set_object` | `spike2-run` 里 `instance_create=3 instance_free=3`、退出 `freed` 平衡 ⇒ 没有计数错迁移 |
| `ScriptInstanceInfo3.get_script_func` | `GDExtensionObjectPtr`（裸返回，`typedef GDExtensionObjectPtr (*)(GDExtensionScriptInstanceDataPtr)`） | 同上 | 同上（`script=3`） |
| `Script` 的 `get_base_script` | `Ref<Script>`（真 `Ref` 槽） | **`ref_set_object(r_ret, object)`** | 见下 |
| `_inherits_script` / `_make_template` | `Ref<Script>` 入参 / 返回 | `ref_get_object` / `ref_set_object` | **对扩展可达但 spike 2 触发不了**：两者都有 `GDVIRTUAL_BIND`（[script_language_extension.cpp:54](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L54)、[:117](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L117)），但 `Script.inherits_script`/`make_template` 不在 `Script::_bind_methods` 的 21 条绑定里（[script_language.cpp:163-198](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L163)）⇒ GDScript 侧无入口，只能等引擎内部调用方（**spike 3 复查后改挂 M2-F 热重载**，见本段末） |

**`ref_set_object` 的落地实测（spike 2，S2-i）**：`_get_base_script` 用 `ref_set_object`（头文件 `:2673-2681`，since 4.1）把一个 Kotlin 自有的 `KotlinScript` 写进返回槽，GDScript 侧 `script.get_base_script()` 读回的对象 `get_class()=="KotlinScript"`、`is_instance_valid()==true`、还能直接调它的方法（`probe_state()` 返回 295 字节状态串）；计数器 `base_calls=2 base_sets=1`（第二次是对 base 自身调用，我们故意不写槽 ⇒ 空 `Ref` ⇒ 继承链在 GDScript 里读到 `null`，不会自循环）。base 对象由 `classdb_construct_object3` 创建（RefCounted 父类已在 `class_db.cpp:636-640` `init_ref()` 拿到计数 1），扩展 deinitialize 时 `object_destroy` 释放，`created=2 freed=2` 闭合。⇒ **写方向已验证**。

`[已验证@spike 3]` **读方向本身成立，但入口要换个方向找**。spike 3 在 `_get_base_script` 的**返回槽**上做了一次完整的"先读后写再读"：`ref_get_object` 在 `ref_set_object` 之前返回 `NULL`（计数 `ref_empty=1`，证明槽确实是空的）、之后返回我们刚写进去的那个对象指针（`ref_hit=1`，与 Kotlin 侧记录的 base 指针相等）。⇒ `ref_get_object` 的 typedef（头文件 `:2670`，`GDExtensionObjectPtr (*)(GDExtensionConstRefPtr)`）、K/N 侧的指针宽度、以及"槽是活的 `Ref` 本体"这三件事一起成立，读方向不再是 `[假设]`。

**读 `Ref<Script>` 入参这条路在 4.8-beta2 上没有 GDScript 可达入口** `[已验证@4.8-beta2 + 本地源码]`，三个候选逐个排除：`_inherits_script`/`_make_template` 的绑定不在 `Script::_bind_methods` 的 21 条里（[script_language.cpp:163-198](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L163)）；`Script.reload_from_file` 根本没绑定；`_reload_tool_script` 的调用方只有 [script_language.cpp:203](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L203)（`TOOLS_ENABLED` 且 `is_tool()` 为真）与 [editor/script/script_editor_plugin.cpp:1499](file:///Users/brian/projects/MMORPG/godot/editor/script/script_editor_plugin.cpp#L1499)，两者都轮不到我们（我们的 `is_tool()` 返回 false，且没有 `.kt` 资源进编辑器）。**处置：不再把它列为待验项，改挂到 M2-F 热重载**——届时 `_reload_tool_script` 一定会带着 `Ref<Script>` 调进来，读入参与读返回槽用的是同一个 proc，风险已经消掉。

## 4. M2 的第一个可执行 spike（顺序即依赖）

0. ~~实验 0~~ **已定，见 §3bis 第 1 条**：就地构造 + "不写=默认值" 两条规则覆盖 M2 全部返回槽写法；唯一残留是 `PackedStringArray` 不能扩容（第三类候选，M2-B 处理）。

1. **spike 1 `[已完成，2026-10-31 实测于 4.8-beta2]`** — 注册 `KotlinScriptLanguage` 并走通"引擎主动回调 → 干净注销"的闭环。
   驱动脚本 [test-project/scene/phase1c.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1c.gd)，日志 `logs/spike1-run-3.log`（`PHASE1C_RESULT failures=0`）、`logs/spike1-run-negative.log`（错误路径）、`logs/spike1-editor-{1..6}.log`（六次编辑器起停）、`logs/spike1-phase1.log`+`logs/spike1-phase1b.log`（回归）。四条验收逐条对号：
   - **S1-a 注册与枚举** `[已验证]`：`PHASE1C_LANGUAGE_COUNT_BASE=2`（GDScript + Kotlin），`Engine.get_script_language(1).get_class()=="KotlinScriptLanguage"`，`ClassDB.get_parent_class()=="ScriptLanguageExtension"`，`register_error=0`。
   - **S1-b 引擎主动回调且返回值被消费** `[已验证]`：注册成功后立刻 `name_calls=1 type_calls=1 ext_calls=1`（只有引擎的 `ScriptLanguageExtension::get_*()` 会调这些虚方法，Kotlin 侧没有任何自调用）；**决定性证据是引擎自己的日志**——`ERROR: A script language with extension 'kt' is already registered.`（[script_language.cpp:245](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L245)）里那个 `'kt'` 是 Kotlin 返回的 String，且 `init=1`（`ScriptServer::init_languages` 回调 `_init`）、编辑器一轮 `frame=2 thread_enter=5 thread_exit=5 finish=1`。
     值正确性还做了**双向**判定：名字按**实例**存（`LanguageInstance.alternate`），`probe_duplicate_register` 先注册第二个同名对象 ⇒ 引擎回 `32(ERR_ALREADY_EXISTS)`；`probe_switch_names` 把第一个实例改成 `KotlinAlt/ktx` 后，同一个基名候选对象再注册 ⇒ 引擎回 `0`。引擎按我们返回的字符串做了比较并改变了结论，缓存/默认值解释不了这个翻转。
   - **S1-c 干净退出** `[已验证]`：`unregister_script_language returned 0` × 6 次 `--headless --editor --quit`，6/6 exit=0（每个日志末尾都写入了 `### EXIT_CODE=0`，命令写在首行 `### RUN:`；phase1/phase1b/phase1c 三个驱动日志同样自描述），日志里没有 `ObjectDB instances leaked`、没有 `still registered`、没有崩溃或 double free；游戏运行（phase1/phase1b/phase1c）同样干净。`finish` 在 deinitialize 之前由引擎调用（main.cpp:5317 早于 5343），计数器印证了这个顺序。
   - **S1-d 错误路径不留半注册状态** `[已验证]`：临时把 `_get_extension` 改成 `"gd"` 与 GDScript 撞名重跑 —— 引擎回 `32`，扩展打出 `rolling back`，随后 `ClassDB.class_exists("KotlinScriptLanguage")==false`、语言计数回到 `1`、进程正常退出（exit=1 是断言脚本按预期失败）。**副产品**：该路径额外暴露一条引擎告警 `ERROR: Parameter "editor_help_remove_class" is null`（[gdextension.cpp:1119](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L1119)，TOOLS 构建里非编辑器运行才会）——只在**启动阶段**注销类时出现，退出阶段注销同一批类没有这条；`[未解释]`，不影响验收，M2-B 前顺手确认它是否意味着"注册早期注销扩展类"有别的清理没做完。
   - **附带发现**：类虚方法收到的 `p_instance` 就是我们交给 `object_set_instance` 的 `StableRef` 地址，全程非空（`null_instance=0`）⇒ 虚方法可以按实例存状态，这是"名字按实例"能成立的前提。
2. **spike 2 `[已完成，2026-11-01 实测于 4.8-beta2]`** — `KotlinScript : ScriptExtension` + `ScriptInstanceInfo3` 的 `instance_create`/`notification`，外加 §6.4 要求的绕过实验。驱动 [test-project/scene/phase1d.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1d.gd)（S2-a…S2-i），实现 [binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt)。日志：`logs/spike2-run-final.log`（`PHASE1D_RESULT failures=0`，`### EXIT_CODE=0`）、`logs/spike2-phase1.log`+`logs/spike2-phase1b.log`+`logs/spike2-phase1c.log`（回归，三条 `failures=0`）、`logs/spike2-editor-{1..6}.log`（六次编辑器起停，6/6 exit=0）。**本节用 §5 的 26 回调约定，不套用 §3 的通用槽规则。**
   - **S2-a/S2-b 脚本对象侧** `[已验证]`：`ClassDB.get_parent_class("KotlinScript")=="ScriptExtension"` 且 `is_parent_class("KotlinScript","Script")`；`script.can_instantiate()==true`、`get_instance_base_type()==&"Node2D"`、`has_source_code()==false`、`get_source_code()` 长度 0 ⇒ 引擎按我们返回的**值**做判断，不只是调用。
   - **S2-c M2-A 判据（决定性）** `[已验证]`：`Node2D.set_script(script)` 后 `instance_create=1 instance_create_fail=0`，进树后 **`ready=1`、`last_notification=13`**（`NOTIFICATION_READY`），一次进树共 `notification=7`；`null_instance=0` 说明回调里的 `p_instance`/`p_self` 全程有效。⇒ **Kotlin 已经能收到引擎的生命周期通知**，这是"Kotlin 脚本能作为脚本用"的最小充分证据。
   - **S2-d 方法派发** `[已验证]`：`node.has_method("kotlin_ping")==true`（走 `has_method_func`）、`node.call("kotlin_ping")=="pong"`（值从 Kotlin 跨回 GDScript）；`set_script(null)` 后 `instance_free=1`，第二次挂载 `instance_create=2 ready=2` ⇒ 回调表可复用，摘挂循环不留脏状态。
   - **S2-e `to_string`** `[已验证]`：`str(node)=="KotlinScriptInstance"`，`to_string=1` ⇒ 1 字节 `r_is_valid` + `GDExtensionStringPtr` 的写法成立。
   - **S2-g RefCounted 宿主** `[已验证]`：把同一个脚本挂到 `RefCounted` 上再丢弃 ⇒ `ref_dec=1 instance_free=3`。`refcount_incremented/decremented` **只对 RefCounted 宿主存在**（[ref_counted.cpp:80](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L80)/[:97-101](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L97)），`Node2D` 宿主永不触发——第一版驱动把断言放在 Node2D 上判红，是**判据写错**不是绑定缺陷。`ref_inc=0`：`RefCounted.new()` 计数 1，本流程没有 1→2 的再引用，属预期。
   - **S2-i `Ref<Script>` 返回槽** `[已验证]`：见 §3.2，`base_calls=2 base_sets=1`、读回对象 `get_class()=="KotlinScript"` 且能调方法、继承链在 base 自身处终止为 `null`。
   - **S2-h 退出侧** `[已验证]`：驱动末尾 `created=2 freed=2 base_live=0 instance_free=3 instance_create_fail=0 null_instance=0`（`base` 探针在扩展自己手里构造、在扩展自己手里 `object_destroy`，闭合）；编辑器六次起停同为 `created=2 freed=2` 且 `instance_create=0`。`unregister_script_language returned 0` 每条日志都有。
   - **绕过实验结论（§6.4 第一行要的第三件证据）** `[已验证]`：脚本对象全程由 `KotlinScript.new()` + `Node.set_script()` 产生，**没有经过 `ResourceLoader`**，M2-A 的判据照样成立 ⇒ 缺 `ResourceFormatLoaderExtension` 只挡"从磁盘加载 `.kt`"（M2-B 的导入通路），不挡语言/实例机制本身。见 §6 第 1 条的处置。
   - **`[未解释]`（编辑器额外构造）**：`--editor --quit` 一轮里 `KotlinScript` 被构造 **2** 次——除我们的 base 探针（`postinitialize=0`）外，注册刚返回时引擎还实例化一个（`postinitialize=1`，走 `ClassDB::instantiate`），调用方未查明；两者都在 deinitialize 前释放（`freed=2`），不影响验收，但"类一注册就有人造默认实例"在几百个 Godot 类自动生成之后会变成启动成本，M2-B 前确认一次。证据：`logs/spike2-editor-probe.log`（临时构造日志，第 12 与 14 行）。
3. **spike 3 `[已完成，2026-11-01 实测于 4.8-beta2]`** — `has_method`/`call` 改为**按脚本实例查 Kotlin 方法表**（M2-A 剩下的"语言语义"半部分）。驱动 [test-project/scene/phase1e.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1e.gd)（S3-a…S3-i），方法表 [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)，实例侧接线 [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt)。日志：`logs/spike3-phase1e.log`（`PHASE1E_RESULT failures=0`、`### EXIT_CODE=0`）、`logs/spike3-phase1{,b,c,d}.log`（M1/M1B/spike 1/spike 2 四条回归全绿，phase1 的 `PHASE1_OK` 与 phase1d 的 `ping=1` 契约未动）、`logs/spike3-editor-{1..6}.log`（6/6 exit=0、0 ERROR）、`logs/spike3-link-green.log`。
   - **本 spike 最重要的发现：`_ready` 不是语言该派发的东西** `[已验证@4.8-beta2 + 本地源码]`。`Node::_notification(NOTIFICATION_READY)` 自己做 `GDVIRTUAL_CALL(_ready)`（[scene/main/node.cpp:279](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L279)），而 `GDVIRTUAL_CALL` 对扩展脚本对象恰好落到 `ScriptInstance::has_method` + `call_func`（`GDVIRTUAL_IS_OVERRIDDEN` 生成的谓词第一件事就是 `_script_instance->has_method(sn)`，[make_virtuals.py:12](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L12)、[:43-45](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L43)）⇒ **方法表里写了 `_ready`，引擎进树时就会自己调进来**。第一版实现同时在 `notification_func` 里派发一次，中间运行的实测是每实例状态串 `ready=2`（引擎 1 次 + 语言 1 次），且语言侧派发**完全没被计数**——`count("notif_dispatch")` 写进了 `"ready_dispatch"` 分支、探针串里读的是 `notif_dispatch=`，两个键名对不上 ⇒ 计数器恒 0，差点把双倍派发的证据掩盖掉（与 spike 2 的 `base_calls` 同一类错误）。修法：删掉语言侧派发，并加一条**按方法名的派发直方图** `hits=`，让"引擎调了 `_ready` 两次（两个实例各一次）"变成可判定的断言；修后同一位置 `ready=1`、`hits=_ready:2`。这也解释了 `has_method` 为什么远多于驱动自己的调用数：S3-b 处 `has_method=15`、`table_miss=17`，而整个驱动到那里只显式问过 3 次（S3-a 的 `has_script_method`），其余全是引擎对 `_process`/`_physics_process`/`_unhandled_key_input` 等 GDVIRTUAL 名的探针（[node.cpp:268-276](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L268)）——**这些阴性答案正是"节点不空转"的机制本身**，所以语言侧绝不能对所有名字回 true。
   - **S3-a/S3-b 表驱动派发** `[已验证]`：`script.has_script_method("_ready"/"kotlin_ping")==true`、`("teleport")==false` 全部由表回答；两个 `Node2D` 挂同一个 `KotlinScript` ⇒ `instance_create=2 instances_alive=2 ready=2`，而两个实例各自回报 `ready=1 tag=player-ready`（`Player` 的 override，不是 shim），`hits=_ready:2,kotlin_state:2` 证明 `_ready` 各实例恰好一次由**引擎**发起。
   - **S3-c 双读回通道一致** `[已验证]`：`node.call("kotlin_state")`（走 `call_func`）与 `script.instance_state(node.get_instance_id())`（走类级注册表 + `object_get_instance_id`）字符串完全相等 ⇒ 派发命中的就是注册表里那个对象，没有影子副本；未知 id 读回 `"missing"`。
   - **S3-d 参数跨边界** `[已验证]`：`a.call("kotlin_bump", 3)` → `"bumps=3"`，再 `4` → `"bumps=7"`，`b` 仍是 `bumps=0`。取整数用 `get_variant_to_type_constructor(INT)`（`arg_reads=6`），返回串用就地构造；**没有 `variant_assign` proc**（4.8-beta2 实测），返回 Variant 一律按 §3bis 第 1 条"就地构造在引擎给的 NIL 槽上"。
   - **S3-e/S3-f/S3-g 实例级语义** `[已验证]`：`str(a)!=str(b)` 且各含自己的实例 id；`a.call("_ready")` 显式再走一次同一条表项 ⇒ `ready` 从 1 到 2（引擎派发 1 次 + 显式 1 次，恰好证明两条路进的是同一对象）；`b.set_script(null)` 后 `instances_alive=1 instance_free=1`、B 在注册表里读回 `missing`、A 的 `bumps=7` 不受影响。
   - **S3-h `ref_get_object` 读方向** `[已验证]`：见 §3.2 —— `ref_empty=1 ref_hit=1`。**S3-i 退出侧** `[已验证]`：`null_instance=0 dispatch_error=0 instance_create_fail=0`，摘完两个节点后 `instances_alive=0 instance_free=2`，进程退出计数 `created=2 freed=2 base_live=0`。
   - **§8 6.3 的两个"顺带补验项"实测结果 = 无法在 4.8-beta2 触发，已改挂而非假装验过** `[已验证]`：①`ref_get_object` 读 **`Ref<Script>` 入参**没有 GDScript 可达入口（`_inherits_script`/`_make_template` 未绑定、`reload_from_file` 未绑定、`_reload_tool_script` 的调用方只有 [script_language.cpp:203](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L203) 与 [script_editor_plugin.cpp:1499](file:///Users/brian/projects/MMORPG/godot/editor/script/script_editor_plugin.cpp#L1499)）⇒ 改在返回槽上验读方向，入参读取归 **M2-F 热重载**（§3.2 末）。②`get_owner_func` 在属性路径上没有消费者：`ScriptInstance::get_owner()` 的引擎调用点只有 [core/debugger/remote_debugger.cpp:509](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L509) 与 [:613](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L613)（本次运行 `owner=0`）⇒ 它的可观测性归 **M2-F 调试器**，M2-B 的 Inspector 路径不依赖它。两条都不是接口缺口，因此 §6.2 的触发条件与"不提前开工补丁"的结论不变。
   - **附带发现（`[部分验证@4.8-beta2]`，第一类未实现，非缺口）**：`_handles_global_class_type` 我们没注册，引擎在**文件系统扫描到新增脚本**的那一次编辑器 pass 里打了 `ERROR: Required virtual method KotlinScriptLanguage::_handles_global_class_type must be overridden before calling.`；调用点遍历所有语言逐个问（[editor/file_system/editor_file_system.cpp:2098](file:///Users/brian/projects/MMORPG/godot/editor/file_system/editor_file_system.cpp#L2098)/[:2573](file:///Users/brian/projects/MMORPG/godot/editor/file_system/editor_file_system.cpp#L2573)，`ScriptServer::get_language(i)->handles_global_class_type(...)`）。**已验证的是"告警存在 + 调用点只有这两处"**；**未验证的是复现条件**——那次 pass 之后再来 7 次（六次验收 + 一次专门复测 `logs/spike3-editor-import.log`）都是 0 ERROR，我们没有清 `.godot/` 缓存去复现，所以"每次冷扫描必现"只是 `[假设]`。语义上我们现在就该回 `false`（没有 Kotlin global class），修法就是 §3bis 第 1 条的 no-op 注册（一行），**随 M2-D/M3 的 global class 支持一起做**，本次不为它重跑验收。
4. `get_property_list` + `set`/`get` + `get_property_state`：Inspector 显示并可存盘 ⇒ M2-B。
5. 每步都要过 `--editor --quit` 不崩（M1 的 editor-quit 教训）与 B7 的注册时机约束（类只在 `initialize` 里注册，不重注册）。
6. **M2-F 源码断点提前单独验证**（不等 M2.0 的 C# 基线）：拿一个已有的 K/N 可执行文件在本机试 LLDB 断点与调用栈，先确定"能做到哪一级"这个事实，再决定它是否构成第二类限制。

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
| 8 | `get_owner_func` | `GDExtensionObjectPtr (*)(inst)` | 返回引擎 `Object*`；**所有权**是 `[未验证]`：spike 2/spike 3 里引擎**一次都没调**它（`owner=0`）。**spike 3 已查明原因**：`ScriptInstance::get_owner()` 的引擎调用点只有调试器两处（[remote_debugger.cpp:509](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L509)/[:613](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L613)），**属性/Inspector 路径根本不问它** ⇒ 它的可观测性属于 M2-F，不再当作 M2-B 的前置。钩子已挂（`siGetOwner`），语义仍待调试器实测 |
| 9 | `get_property_state_func` | `void (*)(inst, PropertyStateAdd add_func, void *userdata)` | **回调进引擎**：对每个要存盘的属性调 `add_func(name, value, userdata)`。存盘内容由此决定，M2-B 的关键 |
| 10 | `get_method_list_func` | `const GDExtensionMethodInfo *(*)(inst, uint32_t *r_count)` | Inspector/连接面板要看到 Kotlin 方法，靠它 |
| 11 | `free_method_list_func` | `void (*)(inst, const GDExtensionMethodInfo *, uint32_t)` | FreeMethodList**2** |
| 12 | `get_property_type_func` | `GDExtensionVariantType (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | 出参是指针，不是返回值 |
| 13 | `validate_property_func` | `GDExtensionBool (*)(inst, GDExtensionPropertyInfo *p_property)` | 可就地修改 property（hint/usage），用于动态隐藏属性 |
| 14 | `has_method_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr)` | `[已验证@spike 3]` **这就是引擎 GDVIRTUAL 派发找脚本方法的唯一入口**：`GDVIRTUAL_IS_OVERRIDDEN(m)` 生成的谓词第一步就是 `_script_instance->has_method(sn)`（[make_virtuals.py:12-15](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L12)），`GDVIRTUAL_CALL(_ready)` 同理 ⇒ 表里有 `_ready` 就会被调，表里没有 `_process` 就不进帧循环。**对不存在的名字必须回 false**，否则每个节点每帧都进 Kotlin |
| 15 | `get_method_argument_count_func` | `GDExtensionInt (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | Info3 新增 |
| 16 | `call_func` | `void (*)(inst, ConstStringNamePtr method, const ConstVariantPtr *args, GDExtensionInt count, VariantPtr r_return, GDExtensionCallError *r_error)` | 这里才有 `args[]` 数组，但元素是**Variant 指针**且带显式 `count`；`r_error` 必须正确填 `GDExtensionCallError`，否则引擎认为调用成功。**`[已验证@spike 3]`**：`args[i]` 是 `const Variant*`，取 int 用 `get_variant_to_type_constructor(GDEXTENSION_VARIANT_TYPE_INT)`（头文件 `:649-654`，写进一个 8 字节 `int64_t` 槽）；返回 Variant 只能就地构造（4.8-beta2 **没有 `variant_assign`**）。**错误分支要诚实记账**：`GDExtensionCallError{error,argument,expected}` 的五个枚举值（`INVALID_METHOD=1`/`INVALID_ARGUMENT=2`/`TOO_MANY_ARGUMENTS=3`/`TOO_FEW_ARGUMENTS=4`/`INSTANCE_IS_NULL=5`）Kotlin 侧都会填，但本轮 `dispatch_error=0`、`null_instance=0` ⇒ **除成功路径的 `ok()` 以外，没有任何一条错误分支被引擎实际消费过**，负例驱动留到 M2-B（判据：错参调用要让 GDScript 侧看到 `Invalid call` 而不是静默返回）。 |
| 17 | `notification_func` | `void (*)(inst, int32_t what, GDExtensionBool reversed)` | **`what` 是 `int32_t` 不是 64 位**（与 #15 不同）；`reversed` 是 1 字节 bool |
| 18 | `to_string_func` | `void (*)(inst, GDExtensionBool *r_is_valid, GDExtensionStringPtr r_out)` | `r_out` 是**指向 String 的指针**，写入要 `string_new_with_utf8_chars` 之类；析构规则同 §3.1 |
| 19 | `refcount_incremented_func` | `void (*)(inst)` | M2-C 的观测点 |
| 20 | `refcount_decremented_func` | `GDExtensionBool (*)(inst)` | **`[已验证]` 返回 true 才表示 Ref 可以死**：引擎基类注释 `core/object/script_instance.h:84` `//return true if it can die`，消费点 `core/object/ref_counted.cpp:99`。扩展侧转发在 `script_language_extension.h:990-991`。M2-C 的判据就从这两行推出来 |
| 21 | `get_script_func` | `GDExtensionObjectPtr (*)(inst)` | 返回脚本对象；**实测是裸对象指针返回**（头文件 `:601`），不适用 §3.2 的 `Ref` 迁移——`spike2-run` 的 `script=3` 且退出 `freed` 平衡，没有多余 unref |
| 22 | `is_placeholder_func` | `GDExtensionBool (*)(inst)` | 与引擎 placeholder 机制相关，M2 先恒 false |
| 23 | `set_fallback_func` | `void (*)(inst, ConstStringNamePtr, ConstVariantPtr)` | `set` 失败后的兜底；**不实现即静默吞属性** |
| 24 | `get_fallback_func` | `void (*)(inst, ConstStringNamePtr, VariantPtr)` | 同上，`get` 兜底 |
| 25 | `get_language_func` | `GDExtensionScriptLanguagePtr (*)(inst)` | 必须返回 §1 注册的那个语言实例指针；返回 NULL 会让引擎侧脚本实例判定失效 |
| 26 | `free_func` | `void (*)(inst)` | 释放 `GDExtensionScriptInstanceDataPtr` 本体 ⇒ K/N 侧 `StableRef` 在此 dispose，**早一次是 UAF，晚一次是泄漏** |

`[已验证]` 结构体字段顺序与"可置 NULL"标注：头文件 :663-691 + 上述 typedef 行。**所有权语义**（#8/#19/#20/#21/#26）是 `M2-C` 要实测的部分，表里标 `[未验证]` 的不得当已知用。

**spike 2 实测到的"可达性"**（`logs/spike2-run-final.log` 的一次运行计数）：真正被引擎调起来的是 #14 `has_method`(13)、#16 `call`(10)、#17 `notification`(16)、#18 `to_string`(1)、#20 `refcount_decremented`(1)、#21 `get_script`(3)、#26 `free`(3)；**没被调过**的是 #8 `get_owner`(0)、#25 `get_language`(0)、#19 `refcount_incremented`(0)。两个要点：
- #19/#20 只服务于 **RefCounted 宿主**——调用方是 `RefCounted::reference()`/`unreference()`（[ref_counted.cpp:80-101](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L80)），所以 `Node2D` 宿主永远不触发它们（第一版驱动就是在这里判错，不是绑定缺陷）；把同一个 `KotlinScript` 挂到 `RefCounted` 上再丢弃，`ref_dec=1 instance_free=3` ⇒ **宿主类型决定钩子可达性**，M2-C 的循环引用测试必须以 RefCounted 宿主为对象。
- #8/#25 在"挂脚本 → 收通知 → 调方法 → 摘脚本"这条主流程里**没有消费者**，所以计数为 0；这不代表它们可省。`ScriptInstanceExtension::get_owner()` 的实现是 `if (native_info->get_owner_func) return get_owner_func(instance);`（[:895-897](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L895)），而 `script_instance_create3` 根本不接收 owner 参数 ⇒ 基类的 `owner` 成员永远是空。**`[已修正@spike 3]` 本段原先推断"M2-B 的属性/Inspector 路径一定会问 owner"，实测不成立**：`get_owner()` 的引擎调用点只有 `core/debugger/remote_debugger.cpp:509`/`:613` 两处，属性读写走 #1/#2/#12 的 `StringName`，Inspector 不看 owner ⇒ **钩子保留（返回我们记的 owner 指针，成本为零），但它的验证挪到 M2-F 调试器**。
- 另一个 0：`Script._get_language`（`lang_virtual=0`）——`Script::get_language()` 有 `GDVIRTUAL_BIND`（[script_language_extension.cpp:80](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L80)）却没有 ClassDB 绑定，GDScript 调不到，引擎在这条流程里也不需要问脚本要语言。挂 `Node2D` 能成立不依赖它。

**spike 3 的增量**（`logs/spike3-phase1e.log`，两实例全程计数）`[已验证]`：#14 `has_method` 从 13 涨到 18、#16 `call` 到 33，且 #17 `notification` 依旧被调（`notification=14`）但**语言侧不再借它派发任何方法**（派发全部经 #14/#16 由引擎的 GDVIRTUAL 发起，见 §4 第 3 条）；新增可观测项是 `table_hits/table_miss/hits=/arg_reads/dispatch_error/instances_alive/ref_empty/ref_hit`，其中 `hits=_ready:3,kotlin_bump:2,kotlin_state:8` 是"引擎按方法名进表"的直接读数。#8 `get_owner` 与 #25 `get_language` 在 spike 3 里仍为 0，原因见上一条。

## 6. 尚未解决、且可能构成 §6.4 第三类的点

- **（M2-B 的第一道坎，spike 1 之后新确认）一个 `.kt` 路径怎么变成 `Script` 资源：GDExtension 侧目前没有通路。**
  `[已验证@4.8-beta2 快照 + 本地源码]` 三条依据：
  1. `ScriptLanguageExtension` 的 60 个方法里**没有 `_load`/`_unload`/`_can_instantiate`**，只有 `_reload_all_scripts`/`_reload_scripts`/`_reload_tool_script`；`ScriptLanguage::has_source_code()` 是纯虚（[script_language.h:159](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.h#L159)），但 `ScriptLanguageExtension` 里没有对应的 `load` 实现可转发。
  2. 真正决定"`res://x.kt` 能不能加载"的是 `ResourceFormatLoader`：GDScript 在 [modules/gdscript/register_types.cpp:147](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/register_types.cpp#L147) 用 `ResourceLoader::add_resource_format_loader`（[resource_loader.h:263](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.h#L263)）注册自己那个 **C++ 子类**。
  3. 快照里**只有 `ImageFormatLoaderExtension`，没有 `ResourceFormatLoaderExtension`**（`FormatLoader` 命中的类：`ImageFormatLoader` / `ImageFormatLoaderExtension` / `ResourceFormatLoader`）。`ResourceLoader.add_resource_format_loader` 虽然暴露在 scripting API，但参数是 `ResourceFormatLoader`，扩展没有可继承的基类 ⇒ 拿不到一个能被引擎识别的 loader。
  叠上 §3bis 第 1 条的"`PackedStringArray` 返回槽无法填充"（`_get_recognized_extensions` 只能空），语言扩展连"我认 `.kt`"都没办法声明。**这两条合起来是第一个真实的第三类候选**。M2-B 开工前要先定路线，两个选项各有代价：
  - (a) 小范围引擎补丁：补 `ResourceFormatLoaderExtension`（照 `ImageFormatLoaderExtension` 现成模式）或给 `ScriptLanguageExtension` 加 `_load`。补丁面小、有先例，但会让我们偏离官方构建，需要维护。
  - (b) 改载体：内置模块 `modules/kotlin`（GDScript/C# 自己就是这么做的），通路天然存在，代价在构建分发。
  `[已验证@spike 2]` **绕过实验已做，且把这条缺口的影响面缩小了**：`KotlinScript.new()` + `Node.set_script()` 全程不经 `ResourceLoader`，M2-A 的判据（`NOTIFICATION_READY` 进 Kotlin、方法可调用、可摘可挂）完整成立 ⇒ **缺口只挡"从磁盘把 `.kt` 变成 Script 资源"，即 M2-B 的导入通路，不挡语言与实例机制**。所以 `[假设]` 判定门槛收窄成一句：**M2-B 开工前**先实测"引擎在 `_get_recognized_extensions` 返回空数组时是否仍能通过别的通路（`_create_script` + 手工 `ResourceLoader` 注册）加载 `.kt`"，只有确认无解才谈 (a)。**不许提前开工 (a)**——spike 2 之后仍然没有任何一条 §6.4 触发条件成立。
- `EditorAdapter`（`script_language_extension.h:294`）依赖 `TOOLS_ENABLED`；`extension_api.json` 里这 60 个方法有多少在 extension 的 `get_virtual_func` 名称表里可达，**还没逐个核对**（编辑器补全/模板/调试相关的那批尤其要确认）。
  `[已验证@spike 1]` 补充两点，可减少这轮核对的量：60 个里 **55 个带 `is_required`**，非 required 的只有 `_get_doc_comment_delimiters`、`_create_script`、`_has_named_classes`、`_get_recognized_extensions`、`_preferred_file_name_casing` —— 不实现非 required 的虚方法引擎不报错（走默认值），不实现 required 的会打 `Required virtual method … must be overridden`；而 §3bis 第 1 条"不写槽=默认值"意味着 **required 的也可以用 no-op 注册消掉告警**（`_debug_get_current_stack_info` 已实测）。
- **`[未解释]`（spike 1 副产品）**：在**启动阶段**注销扩展类会触发 `ERROR: Parameter "editor_help_remove_class" is null.`（[gdextension.cpp:1119](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L1119)，`GDExtension::_unregister_extension_class` 在 TOOLS 构建里调 `GDExtensionEditorHelp::remove_class`）；退出阶段注销同一批类没有这条。不崩、不影响验收，但"注册早期注销扩展类是否有别的清理没做完"要在 M2-B 前确认一次——M2 的 `KotlinScript` 类同样要注册/注销。
- K/N 编译产物无法原位换码 ⇒ R2/R3 级热重载的预期是**第二类**工具链限制，不是接口缺口（spec §0.3 第 2 条、§6.1 新增风险行）。
- 脚本级 `instance_create` 与 `ScriptInstanceExtension` 的关系：`ScriptInstanceExtension` 不在 `extension_api.json` 里（§0.2 已验证），扩展只能走 `ScriptInstanceInfo3` 的裸回调 ⇒ 没有 C++ 基类可继承，26 个回调全部自己按 §3 的约定实现。**这不是缺口**（信息足够），但要写对只能靠这张宽度表。
