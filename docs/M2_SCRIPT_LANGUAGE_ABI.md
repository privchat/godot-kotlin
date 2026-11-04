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
   **`[就地更正@B7b]` "未写返回值是安全的"这句是错的，只对对象类 EncodeT 成立。** 原文写"所有 EncodeT 要么被 `ZeroInitializer` 清零，要么默认构造"，据此把 `_debug_get_current_stack_info` 实现成什么都不写的 no-op。B7b 逐层读回去发现 `ZeroInitializer` 清的是**包装器自己**的那个 `m_ret ret`（[ext_wrappers.gen.h:30-38](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/extension/ext_wrappers.gen.h#L30)，清零在 [:33](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/extension/ext_wrappers.gen.h#L33)），而真正交给扩展去填的槽是**内层** `GDVIRTUAL_CALL` 展开里的另一个变量：[gdvirtual.gen.h:424](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L424) 是裸声明 `PtrToArg<m_ret>::EncodeT ret;`，**没有任何初始化**，[:427](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L427) 直接 `r_ret = (m_ret)ret;` 拷出去。两层同名不同物，看包装器那一层会以为已经清零了。
   于是分两类：**对象类 EncodeT 安全**——`Dictionary`（[method_ptrcall.h:217](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L217)）、`Array`（[:219](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L219)）、`TypedArray<T>`→`Array`（[:402-406](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L402)）的 EncodeT 都是默认构造的类类型，不写=空容器；**标量类 EncodeT 必须显式写**——`int` 是 8 字节 int64（`PtrToArg<int32_t>`，[:160](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L160)）、`bool` 是 1 字节 `uint8_t`（[:147](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L147)）、`GDExtensionPtr<T>` 是裸 `T*`（[native_ptr.h:104-108](file:///Users/brian/projects/MMORPG/godot/core/variant/native_ptr.h#L104)）⇒ 不写就是把八字节栈垃圾当返回值交给引擎。
   `_debug_get_current_stack_info` 的 no-op 因此从"什么都不写"改成显式写一个空的 `TypedArray<Dictionary>`（`GDVIRTUAL0R_REQUIRED`，[script_language_extension.h:666](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L666)）；`_debug_*`/`_profiling_*` 里所有返回 int/bool/指针的虚方法同理（`gdVirtualReturnZero` 写 `writeIntSlot(rRet, 0L)`，不是留空）。**不注册回调仍然会打** `Required virtual method … must be overridden`（[生成点 make_virtuals.py:100](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L100)），这半没变。**归因：§6.4 第一类**（我方 ABI 用法错误），不是接口缺口。
   `[未验证]` 这次更正靠的是读生成代码 + 运行时无诊断，没有构造出"读到垃圾值"的正例：栈垃圾恰好为 0 时两种写法不可区分。要变成可测的负例，需要在 `ret` 未初始化时先往那段栈写字节，属于引擎侧改动，不在扩展的能力范围内。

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

0. ~~实验 0~~ **已定，见 §3bis 第 1 条**：就地构造 + "不写=默认值" 两条规则覆盖 M2 全部返回槽写法（`[更正@2026-11-01]` 这两条成立的**理由**是"槽是活的默认构造对象"，不是"槽是未初始化内存"；目的地分甲/乙/丙三类的完整判据见 spec §4 末尾的"返回槽初始化契约更正"）；唯一残留是 `PackedStringArray` 不能扩容（第三类候选，M2-B 处理）。`[已修正@M2-B 收尾]` 后半句的范围现在准确了：**`Array`/`Dictionary` 由扩展写得出来**（`variant_construct` + `variant_set_keyed` + `variant_call("append")`，见 §5bis），残留只有 `PackedStringArray` 这一种，且它不挡 M2 主路径。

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
4. **spike 4 `[已完成，2026-11-01 实测于 4.8-beta2]`** — 磁盘上的 `.kt` 变成一个真正的 `Script` 资源（§8 6.4 授权的第二级绕过实测）。驱动 [test-project/scene/phase1f.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1f.gd)（loader 用 **GDScript** 写，先回答"这是不是引擎问题"）与 [test-project/scene/phase1g.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1g.gd)（同一路线换成 Kotlin 的 [KotlinFormatLoader.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinFormatLoader.kt)）。日志：`logs/spike4-phase1f.log`、`logs/spike4-phase1g.log`（两条都 `failures=0`、`### EXIT_CODE=0`）、`logs/spike4-editor-import{,-2}.log`（两次 `--editor --quit`，exit=0、0 ERROR）、`logs/spike4-link-green.log`。
   - **`ResourceFormatLoaderExtension` 缺席 ≠ 没有导入通路** `[已验证@4.8-beta2]`：4.8-beta2 把 `ResourceFormatLoader` **本身**作为可实例化的 RefCounted ClassDB 类暴露（11 个 `_` 前缀可覆写虚方法，只有 `_load` required），`ResourceLoader.add_resource_format_loader()` 的参数就是它 ⇒ `KotlinFormatLoader : ResourceFormatLoader` 注册成功后，`ResourceLoader.load("res://scripts/player.kt")` 返回一个 `get_class()=="KotlinScript"` 的资源，挂到节点照样收 `NOTIFICATION_READY`、`kotlin_ping` 回 `pong`。**本文 §6 第一条原先那句"扩展拿不到一个能被引擎识别的 loader" `[已推翻]`**，见 §6 同一处的改写。
   - **调用顺序是量出来的，不是猜的** `[已验证@4.8-beta2]`：`_handles_type` → `_get_recognized_extensions` → `_recognize_path` → `_exists` → `_get_resource_type` → `_recognize_path` → `_load`。`ResourceFormatLoader::recognize_path()` 在 `_recognize_path` 答 true 后立刻返回（[core/io/resource_loader.cpp:64-67](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L64)），所以本路线绕开了下面那条缺口。
   - **两处刻意不实现，都是测量**：①`_get_recognized_extensions` 不应答 —— 4.8 不导出 `packed_string_array` 的 new/append/resize proc，扩展写不出非空 `PackedStringArray`（§3bis 第 1 条的第三类残留仍在，只是**不挡这条路径**）；实测 `get_recognized_extensions_for_type("Script")` 里没有 `kt`，而 `has_cached("res://scripts/player.kt")` 为真。②`_exists` 不应答，走引擎默认 `FileAccess::exists(p_path)`（[:147-153](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L147)）—— 加载仍成功，即从 Kotlin 侧确认了默认值生效。`[当时已验证，现已被 §5vigintiquattuor 取代：去源码的发布包里默认值会说谎，`_exists` 改由编译进二进制的路径注册表应答]`
   - **边界上第一次"读入参"与"返回对象"** `[已验证]`：`_recognize_path`/`_load` 用 `string_to_utf8_chars` 读 Godot `String`（Direct EncodeT，指向引擎活的字符串），`_handles_type` 用 `stringNameEquals` 比 `StringName` 入参，`_load` 用 `get_variant_from_type_constructor(OBJECT)` 把 `Object*` 就地写进引擎给的 NIL Variant 槽；`ResourceFormatLoader::load` 之后把非 INT 的结果当 `Ref<Resource>` 收养（[:165-182](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L165)）。
   - **同一个 spike 暴露两处我方缺陷（外部评审发现，均属 §6.4 第一类）**：①`_load` 归还给引擎的对象带着 `classdb_construct_object3` 给的构造引用，没人归还 ⇒ phase1g 退出时 `created=5 freed=3` + `ERROR: 1 resources still in use at exit`。②脚本实例只存 `Script` 的**裸指针**，而 4.8 的 `Object` 不替脚本保命（见下一条）⇒ 一旦外部引用被丢弃，挂着的脚本会先于节点死掉。两条都在 spike 5 修掉并由 phase1h 验收。
5. **spike 5 `[已完成，2026-11-01 实测于 4.8-beta2]`** — 评审 P1/P2 与 loader 构造引用三处修复。实现 [RefCountBridge.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/RefCountBridge.kt)（引用计数与延迟释放栈）+ [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt) + [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)；驱动 [test-project/scene/phase1h.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1h.gd)（H-a…H-f）。日志：`logs/spike5-phase1h.log`（`PHASE1H_RESULT failures=0` + `PHASE1H_OK`，`### EXIT_CODE=0`）、`logs/spike5-phase1{f,g}-regression.log`（spike 4 两条回归全绿，phase1g 退出计数从 `created=5 freed=3` 变 `created=5 freed=5`，**`ERROR: 1 resources still in use at exit` 消失**）、`logs/spike5-editor-cycle.log`（`--editor --quit` exit=0、0 ERROR）。
   - **P1 的前提是真的（这才是重点）** `[已验证@4.8-beta2 + 本地源码]`：4.8 里 `Object` 只有 `ScriptInstance *script_instance`（[core/object/object.h:451](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L451)），`set_script()` 的 `Ref<Script> s` 是**局部变量**、函数返回即析构（[core/object/object.cpp:1050-1085](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1050)），`get_script()` 从裸指针临时造一个 `Ref`（[:1089-1090](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1089)）⇒ **引擎侧没有任何人替挂载中的脚本保命**。GDScript 自己的实例类持有 `Ref<GDScript> script`（[modules/gdscript/gdscript.h:350](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.h#L350)），走的正是"实例自己持引用"这条路。`ResourceCache` 同样不持引用：`HashMap<String, Resource *>` + `ResourceCache::resources[path_cache] = this`（[core/io/resource.h:197-200](file:///Users/brian/projects/MMORPG/godot/core/io/resource.h#L197)、[core/io/resource.cpp:110](file:///Users/brian/projects/MMORPG/godot/core/io/resource.cpp#L110)），所以 `has_cached()` 为真不代表资源有人养。
   - **扩展侧唯一合规的引用计数入口** `[已验证@4.8-beta2]`：4.8 没有"给我一个 `Ref` 持有者"的 proc（`ref_set_object`/`ref_get_object` 只读写别人的槽，不产生引用）。可用的是 ClassDB 绑定的 `RefCounted.reference()` / `RefCounted.unreference()`（[core/object/ref_counted.cpp:63-67](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L63)，二者与 `init_ref` 同签名 ⇒ compat hash 同为 **2240911060**，`get_reference_count` 是 3905245786），`method_bind_ptrcall` 的返回槽是 1 字节 bool。销毁契约：`reference()` 对已死对象回 false（`rc_val != 0`，[:74-88](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L74)）⇒ 拿到 false 必须回滚；`unreference()` 回 true 表示"该死了"（`ref_counted.h:200-213` 的 `unref()` 正是这么做的：true 才 `memdelete`）⇒ 我们必须在同一处 `object_destroy`，早一次是 UAF、晚一次是泄漏。
   - **落地**：`_instance_create` 先 `reference(script)`，失败即写 NULL 回滚；`siFree` 里 `release(script)`，返回 true 就 `object_destroy`。`_load` 的构造引用**不能就地归还**（引擎已经收养，就地 unref 会与调用方的计数竞争），改推到延迟栈，由语言 `_frame`（主线程，[core/object/script_language.cpp](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp) 的 `ScriptServer::frame` 逐语言回调）和 `onDeinitialize` 头部排放；`_load` 本身可能在 WorkerThreadPool 线程上执行（[core/io/resource_loader.cpp:284-293](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L284)、`_run_load_task` 读线程号 [:339](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L339)）⇒ 栈是 `AtomicReference` CAS 无锁实现，每次排放只取一张快照。**不用 deprecated 的零引用构造**（`classdb_construct_object`/`_object2`，[core/extension/gdextension_interface.cpp:1658-1666](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1658) → `deinit_ref()`）：`Ref::ref_pointer<false>` 收养一个 0 引用对象后永远等不到第一次 `reference()`，反而制造不死对象。
   - **P2 的语义** `[已验证@4.8-beta2]`：`CallError::expected` 在 `INVALID_ARGUMENT` 时是 **Variant 类型**、在两条 arity 错误时是**参数个数**（[core/variant/callable.h:56-69](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.h#L56)）。填 `-1` 会让 GDScript 的诊断把 `Variant::get_type_name(-1)` 打出来，而它对未知值走 `default: {}` ⇒ `return ""`（[core/variant/variant.cpp:195-199](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L195)），于是出现"Cannot convert argument 2 from String to ."这种半句话。修法：`invalidArgument(index, expectedType)`，并把四类错误各自计数。实测引擎文本已完整：`Cannot convert argument 2 from String to int.`、`Expected 1 argument(s).`、`Expected 0 argument(s).`、`Nonexistent function 'kotlin_no_such_method (via call)'`（`logs/spike5-phase1h.log` 第 20/26/32/38 行）⇒ **四条错误分支第一次被引擎真正消费**，`dispatch_error=42 = err_invalid_method 39 + err_invalid_argument 1 + err_too_few 1 + err_too_many 1`。
   - **H-a…H-f 的判据与读数** `[已验证]`：两节点挂载 ⇒ 外部 `get_reference_count()` 从 1 涨到 3、`script_refs_held=2`、`ref_take=2`；丢弃 GDScript 侧唯一外部引用后两节点仍 `kotlin_ping()=="pong"`、`get_script()` 非空且 `get_class()=="KotlinScript"`、实例状态串一模一样（`bumps=5 tag=player-ready` 保留）⇒ 评审要求的"释放所有外部脚本引用后，两个节点仍能工作"成立；`b.set_script(null)` ⇒ `ref_release+1`、`script_refs_held` 2→1、`ref_destroy=0`（评审要求的"最后一个实例销毁前 Script 不得释放"）；两节点 free ⇒ `script_refs_destroyed` +1、`held=0`、`instances_alive=0`（"最后一个实例销毁后 Script 才释放"）；注册期的 base 探针没被引用计数误杀（`base_script_gone=0`）；`ref_take_fail=0 ref_bind_fail=0`。四类错误调用后 `kotlin_state` 逐字符不变、注册表读回同串，之后一次正常调用仍返回 `bumps=5`。
   - **顺带把"错误计数是否可信"做实** `[已验证@4.8-beta2]`：`err_invalid_method` 光看聚合数无法判定（第一次把 H-b 的窗口断言从 `>=1` 收紧成 `==1` 就判红了，实测窗口内动了 2 次）。新增 `miss_names=` **按名字**统计表外调用，判据改成"驱动自己那一次显式负例在直方图里恰好 +1"，其余名字（`call`/`get_script`/`_enter_tree`…）是引擎先问脚本再问 ClassDB 的正常后果，逐条解释见 §5 末段。**方法论记一笔**：聚合计数器"等于 0 不代表没有"与"不等于 0 不代表是我们的错"是同一枚硬币，判据必须落在名字上。
   - **注释修正（评审第 3 条）**：`ScriptCallFrame.returnString()` 的文档不再把"只能就地构造在 NIL 槽上"推广成通用限制。已验证的部分只有一条：4.8-beta2 没有 `variant_assign`，而引擎交来的返回槽是**活的默认构造 Variant**（`ScriptInstanceExtension::call` 把 `Variant &r_ret` 直接透传）。对**可能已带值**的槽，正确写法是"先析构旧值再构造新值"（`variant_get_ptr_destructor(type)` + `get_variant_from_type_constructor(type)`），这条是 **M2-B 属性返回**要用的，本轮未实测 `[待验]`。
   - **回归批次与一处语义变更** `[已验证 2026-11-01]`：对当前 dylib 全量重跑 `logs/spike5-regression-*.log`（phase1/1b/1c/1d/1e/1f/1g/1h + `--editor --quit` ×6 = 14 条，全部 exit=0，`### DYLIB_MD5: 1832ce25…`）。**phase1e 头两轮判红是预期内的**：S3-d/S3-i 的 `dispatch_error==0` 断言编码的是修复前的错误语义（P2 之前未知方法不进 `dispatch_error`），修好后引擎自身那些结构性问名（`call:11 has_method:3 _enter_tree:2 get_instance_id:2 set_script:2`）如实计入 `err_invalid_method`。断言已改成三条可归因的判据：直方图里**声明过的方法名必须为 0**、`err_invalid_argument/err_too_few/err_too_many` 必须为 0（驱动不做坏调用）、`dispatch_error == err_invalid_method`（总额等于分项之和）⇒ 重新全绿。**这正好是评审那句话的反向验证**："等于 0 不代表没有"——计数器修对之后，0 这个取值本身就不再出现在有结构性表外查询的路径上。
   - **仍未覆盖的两处，保持原样**：`ref_get_object` 读 **`Ref<T>` 入参**（无 4.8 可达入口，挂 M2-F，见 §3.2）；`get_owner_func`/调试器侧的引用行为（挂 M2-F）。**方法表仍是手写的** ⇒ "用户写一个独立 `.kt`，注册信息自动生成并参与构建"仍未证明，那是 M2-B 的正题。
6. ~~`get_property_list` + `set`/`get` + `get_property_state`：Inspector 显示并可存盘 ⇒ M2-B~~ `[已完成 2026-11-01]`：八条属性回调全部接通并被引擎消费，Inspector 真的为 `speed`/`lives` 建行，改值→存盘→重开恢复。驱动 `phase1i.gd`（I-a…I-h，`logs/m2b-phase1i.log` `failures=0`）+ 编辑器进程插件 `logs/m2b-editor-probe.log`。**两处与原计划的差别**：①`get_property_state_func` **不实现**也仍能存盘——引擎默认实现 `ScriptInstance::get_property_state`（[script_instance.cpp:61-72](file:///Users/brian/projects/MMORPG/godot/core/object/script_instance.cpp#L61)）就是"走我们的 list + 调我们的 get"，多挂一条反而是要我们重复；②`get_property_type_func`（#12）**在游戏进程里零调用**，实测原因见下表该行。细节见 §5 表与本文 §4 的"M2-B 实测结论"。
6bis. **spike 6 `[已完成 2026-11-01，与引擎无关]`** — #17「表从哪来」的第一道测量：**Kotlin/Native 的反射到底能到什么程度**，即"运行时扫一遍编译好的 `Player` 类、把方法/属性/信号表建出来"这条路是否存在。答案是**不存在**，而且这是 §6.4 **第二类**（K/N 工具链限制）、不是第三类：判据是换一个语言运行时（JVM + `kotlin-reflect`）这条限制就消失，与 Godot 版本无关 ⇒ 引擎补丁与 M4 都帮不上。
   - **载体**：[binding/spikes/kn-reflection-probe/KotlinReflectionProbe.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/kn-reflection-probe/KotlinReflectionProbe.kt)（可编译的正半区）与同目录 `KotlinReflectionProbeEnumerating.kt`（**故意编译不过**的负半区；它的编译器输出就是证据）。两者都放在所有 source set 之外，靠临时拷贝进 `src/nativeMain/kotlin/godot/binding/` 运行，跑完删除并确认 dylib md5 逐字节回到基线 ⇒ `binding/build.gradle.kts` 净变更为零。KMP 2.4.21 没有 `executable(compilation, name)` 重载（配置期失败："actual type is 'KotlinNativeCompilation', but 'String' was expected"），所以做不到"探针常驻一个独立 compilation"。
   - **不可用的面**（`logs/spike6-ktprobe-compile-errors.log`，46 行，GRADLE_EXIT=1）`[已验证]`：`import kotlin.reflect.full.*` 整条不可解析（原生 stdlib 里没有这个包），`KClass.members`/`functions`/`properties`/`declaredMembers`/`constructors`/`supertypes`/`annotations`/`cast`、`KCallable.call`、`KFunction.parameters`/`kind`/`visibility`、顶层 `kotlin.version` 逐条 unresolved。
   - **可用的面**（`logs/spike6-ktprobe-reflection.log`，34 行读数，exit 0）`[已验证]`：`KClass.simpleName`/`qualifiedName`/`isInstance`；callable reference 的 `.name`（`bump`、**`_ready` 不会被改写**）与 `.returnType`（`kotlin.String`/`kotlin.Unit`/`kotlin.Float`）；经值调用 `(ProbePlayer::bump)(instance, 5)`、存进变量再调、带默认参数的 `(ProbePlayer::withDefault)(instance, 1, 40)`；`KProperty1.get/set` 与 `KMutableProperty1` 强转；`::ProbePlayer` 工厂引用；**基类声明的引用配派生类接收者命中 override**（`ProbeBase::_ready` + `ProbeDerived` ⇒ `called _ready on ProbeDerived`），这正是引擎 `GDVIRTUAL_CALL(_ready)` 的形状。
   - **对本项目的方向性结论**：表必须**构建期**由 `.kt` 源码文本生成（`@Export` 之类注解在 K/N 上运行时读不到，所以也没有"编译后再筛选"这条路），运行时仍只按名字查表 ⇒ **派发层与 `ScriptInstanceInfo3` 那套回调一行都不用改**，被替换的只是 `playerScriptClass` 那张手抄常量表。
   - **代价（增量已验证、归因未测）**：把正半区探针编进主 compilation 时 debug dylib 2,377,968 → 2,529,920（**+151,952 B**）。其中多少来自"callable reference 钉进反射元数据"、多少只是探针自身代码没被裁掉，本批未量 ⇒ 生成器在铺开 `.name` 引用之前要先做一次"全引用表 vs 纯字符串表"的 A/B（尤其考虑 1069 类自动生成）。
   - **副产品**：这条链路会产出一个真正的 K/N 可执行文件（`build/bin/macosArm64/ktProbeDebugExecutable/ktProbe.kexe`），可直接充当第 8 项 M2-F LLDB 探针的载体（**尚未做**）。

7. 每步都要过 `--editor --quit` 不崩（M1 的 editor-quit 教训）与 B7 的注册时机约束（类只在 `initialize` 里注册，不重注册）。
8. **M2-F 源码断点提前单独验证**（不等 M2.0 的 C# 基线）：拿一个已有的 K/N 可执行文件在本机试 LLDB 断点与调用栈，先确定"能做到哪一级"这个事实，再决定它是否构成第二类限制。

## 5. `ScriptInstanceInfo3` 26 回调逐个签名核对表 `[已验证，出处=头文件 typedef]`

**本节与 §3 是两套约定，不可互换**：脚本实例回调是**逐个类型化的 C 形参**、有返回值，不是 `(p_args[], r_ret)` 通用槽。返回值宽度同样受 §3.1 影响的地方只有一处需要注意：`GDExtensionScriptInstanceGetPropertyType` / `...GetMethodArgumentCount` 的返回是 `GDExtensionVariantType` / `GDExtensionInt`（都是 64 位枚举/整型 typedef），不是 `int`。

| # | 字段 | typedef（头文件行） | Kotlin 侧要点 |
|---|---|---|---|
| 1 | `set_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr name, ConstVariantPtr value)` | 返回 1 字节 bool 语义；`value` 是**指向 Variant 的指针**，取值要按 variant type 分派。**`[已验证@M2-B]` 脚本优先于 ClassDB**：`Object::set`（[object.cpp:198](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L198)）先 `script_instance->set`（:203-209），命中即返回，**不再查原生 setter** ⇒ 未声明的名字必须回 false，否则 `Node2D.position` 这类原生属性被我们遮蔽（I-d 实测：`position` 仍能移动节点，`prop_miss` 计 1，`prop_set_fail` 不动）。同批实测：**不匹配类型的写入回 false 且不改动对象**（I-c：`"fast"` 与 INT-for-FLOAT 各计一次 `prop_set_fail`，`speed` 保持原值） |
| 2 | `get_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr name, VariantPtr r_ret)` | **写进调用方的 Variant 槽**，不是写裸值；Variant 构造/析构走 `variant_new_*` / `variant_get_ptr_destructor`。**`[已更正@2026-11-01，原判据撤回]` 槽是引擎的**活对象**、到达时为 NIL，而不是未初始化内存**：`Object::get` 声明 `Variant ret;` 并按 `Variant &r_ret` 传下来（[object.cpp:271-275](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271)），`Variant` 的成员写了默认初始化器 `Type type = NIL;`（[variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)），构造函数虽是空体也照样执行它（[variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)）；类型名同样印证契约——`GDExtensionScriptInstanceGet` 的 `r_ret` 是 `GDExtensionVariantPtr`（已初始化）而非 `GDExtensionUninitializedVariantPtr`（[gdextension_interface.h:578](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L578)，两型区别见 :121-138，那里明写"清零不算合法初始化"且混用会 segfault/泄漏）。⇒ **不写 = 回 NIL（良定义）**；写 = `memnew_placement` 在活对象上就地构造（[variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)），安全条件是它当前是 NIL；4.8-beta2 **没有 `variant_assign`**，所以若某条路径交来带脏值的槽，唯一合规写法是 `variant_destroy` 再构造。原句"先析构再构造不可用（读没写过的字节是 UB）"随判据一起改写：槽是活的，destroy 可用，只是"活且 NIL"时不必。同一条规则同时修掉了 `call_func`：其返回槽同样来自 `Variant ret;`（[script_language_extension.h:949-959](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L949)），四类错误分支与 `returnVoid()` 原先"不写"其实是留未初始化 ⇒ 现在一律 `variant_new_nil`（4.8-beta2 有导出：头文件 :1003-1010，实现 `memnew_placement(..., Variant)` 于 [gdextension_interface.cpp:320-322](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L320)） |
| 3 | `get_property_list_func` | `const GDExtensionPropertyInfo *(*)(inst, uint32_t *r_count)` | 返回内存必须在 `free_property_list_func` 里可释放；数组元素是 §3.1 里那个 `hint_string` 类型陷阱的现场。**`[已验证@M2-B]` 可以永久持有、free 只计数**：引擎逐元素拷进自己的 `List<PropertyInfo>` 后才调 `free_property_list_func`（[script_language_extension.h:815-836](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L815)），所以 `nativeHeap` 上按类建一份 `PropertyInfoTable` + no-op free 合法（实测 `prop_list == prop_free` 恒等）。计数由 `*r_count` 给出，**不需要哨兵**。`hint_string` 必须是引擎 String 的**存活**指针（`String("0.0,20.0,0.1")` 的 interned 表项，进程生命周期）；实测引擎回读 `type=3 hint=1 hint_string="0.0,20.0,0.1" usage=6`。**顺序也是判据**：`Object::get_property_list` 先 push `script` 再追加实例列表（[object.cpp:601-605](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L601)），实测 `script=55 speed=57` ⇒ 实例化时脚本先挂上、属性后设置，存盘才能重放 |
| 4 | `free_property_list_func` | `void (*)(inst, const GDExtensionPropertyInfo *list, uint32_t count)` | Info3 用 **2** 版（带 count）；4.3 前的 1 版已废弃。`[已验证@M2-B]` 实测每轮都收到与 `get_property_list_func` 相同次数（`prop_list=6/prop_free=6`，编辑器轮 `61/61`），因此 no-op 计数是安全的 |
| 5 | `get_class_category_func` | `GDExtensionBool (*)(inst, GDExtensionPropertyInfo *r_class_category)` | **可置 NULL 走默认行为**（结构体注释明示），M2 先留 NULL |
| 6 | `property_can_revert_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr)` | Inspector 的 revert 按钮。**`[已验证@M2-B]` 经 `Object` 的 ClassDB 绑定可达**（[object.cpp:1915-1916](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1915)），`property_can_revert("speed")` 回 true；未声明的名字回 false 且**不挡住**引擎继续问下一个 owner（I-d 实测 `position` 的 native revert 仍被询问）。编辑器进程同样命中（`can_revert=30`，Inspector 每行问一次） |
| 7 | `property_get_revert_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr, VariantPtr r_ret)` | 同 #2 的 Variant 槽规则。**`[已验证@M2-B]`** 回的是声明的默认值而不是当前值：`speed→1.0`、`lives→3`，且在 `set("lives", 9)` 之后仍回 `3`（I-e）。槽同样只在成功时构造 |
| 8 | `get_owner_func` | `GDExtensionObjectPtr (*)(inst)` | 返回引擎 `Object*`；**所有权**是 `[未验证]`：spike 2/spike 3 里引擎**一次都没调**它（`owner=0`）。**spike 3 已查明原因**：`ScriptInstance::get_owner()` 的引擎调用点只有调试器两处（[remote_debugger.cpp:509](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L509)/[:613](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L613)），**属性/Inspector 路径根本不问它** ⇒ 它的可观测性属于 M2-F，不再当作 M2-B 的前置。钩子已挂（`siGetOwner`），语义仍待调试器实测 |
| 9 | `get_property_state_func` | `void (*)(inst, PropertyStateAdd add_func, void *userdata)` | **回调进引擎**：对每个要存盘的属性调 `add_func(name, value, userdata)`。**`[已验证@M2-B]` 我们留 NULL，存盘照样成立**：`ScriptInstance::get_property_state` 的引擎默认实现就是"走 `get_property_list()`、按 `PROPERTY_USAGE_STORAGE` 过滤、对每个调 `get()`"（[script_instance.cpp:61-72](file:///Users/brian/projects/MMORPG/godot/core/object/script_instance.cpp#L61)），自己再实现一遍只会多一处可能出错的地方。存盘内容实际由 #3 的 usage 位 + #2 的 getter 决定 |
| 10 | `get_method_list_func` | `const GDExtensionMethodInfo *(*)(inst, uint32_t *r_count)` | Inspector/连接面板要看到 Kotlin 方法，靠它。**`[已验证@M2-B 收尾]` 交回的是 C 结构体数组，不是 `Array`/`Dictionary` Variant**（本批开工时的推断作废）：`ScriptInstanceExtension::get_method_list(List<MethodInfo>*)`（[script_language_extension.h:913-928](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L913)）逐元素 `MethodInfo(minfo[i])` 拷进自己的 `List` 后才调 #11 ⇒ 与 #3/#4 **同一条所有权规则**，按类常驻一张 `MethodInfoTable` + no-op free 合法（J-a 实测 `method_list=1 method_free=1`）。两个解引用陷阱：`MethodInfo(const GDExtensionMethodInfo&)`（[method_info.h:76-89](file:///Users/brian/projects/MMORPG/godot/core/variant/method_info.h#L76)）会读 `default_arguments[j]` ⇒ 无默认值时必须 `default_argument_count=0` **且数组指针为 null**；参数条目里的 `hint_string` 按 #3 同规则必须是活的引擎 `String`。**面板的筛法决定表里要写什么**：`ConnectDialog::_filter_method_list`（[connections_dialog.cpp:311-350](file:///Users/brian/projects/MMORPG/godot/editor/scene/connections_dialog.cpp#L311)）按 `arguments.size() - default_arguments.size()`（下界）~`arguments.size()`（上界，非 VARARG）加逐位 `PropertyInfo::type` 比较 ⇒ 参数名/类型与 `flags=METHOD_FLAG_NORMAL` 齐全，方法才在"Method"下拉里可选。**需要构造容器 Variant 的是 `Script` 侧虚拟方法**，见下方新增条目 |
| 11 | `free_method_list_func` | `void (*)(inst, const GDExtensionMethodInfo *, uint32_t)` | FreeMethodList**2**（带 count）。**`[已验证@M2-B 收尾]`** 与 #4 同理：实测每次 `get_method_list_func` 之后都收到一次、次数恒等，表本身按类常驻 ⇒ no-op 计数即可 |
| 12 | `get_property_type_func` | `GDExtensionVariantType (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | 出参是指针，不是返回值。**`[已验证@M2-B]` 已挂钩但在游戏进程里零调用**（`prop_type=0`，`logs/m2b-phase1i.log`）：唯一入口是 `Object::get_static_property_type`（[object.cpp:2089-2101](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L2089)），而它在 `extension_api.json` 里**没有脚本绑定**，所以 GDScript 无法触发；树内唯一调用方是 `get_static_property_type_indexed`，用于**动画轨道编辑器**（[animation_track_editor.cpp:2879](file:///Users/brian/projects/MMORPG/godot/editor/animation/animation_track_editor.cpp#L2879)/[:7837](file:///Users/brian/projects/MMORPG/godot/editor/animation/animation_track_editor.cpp#L7837)）。⇒ 这条回调的验收属于动画/关键帧路径（M2-D 之后），**不是 Inspector 的前置**；原表里"M2-B 要测它"的隐含预期撤销 |
| 13 | `validate_property_func` | `GDExtensionBool (*)(inst, GDExtensionPropertyInfo *p_property)` | 可就地修改 property（hint/usage），用于动态隐藏属性。**`[已验证@M2-B]` 它不是编辑器专属**（本批开工时的假设被推翻）：一次 headless 游戏运行 `prop_validate=312`，编辑器进程 `3172`。通路是 `Object::_get_property_list_inner` → `_get_property_list_from_classdb(class, list, true, this)`（[object.cpp:2069-2072](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L2069)、:1865）→ [class_db.cpp:1385](file:///Users/brian/projects/MMORPG/godot/core/object/class_db.cpp#L1385)，最后才问脚本实例（object.cpp:646-649），**且只遍历 owner 的原生条目**（我们自己的条目由 #3 直接给出，不经这条）。**契约是"只看不改"**：引擎栈上的结构体其 `name`/`hint_string` 指向它自己的局部量（[script_language_extension.h:859-877](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L859)），写进去就是破坏调用方内存 ⇒ 现在只计数并回 false。I-d 用"和未挂脚本的同名节点逐字段比对 `position` 条目"来证明我们没改过它，而**不是**写死一个期望 hint 值（第一次就写死了 `PROPERTY_HINT_NONE`，而 `Node2D` 实际注册的是 `PROPERTY_HINT_RANGE, "-99999,99999,…,suffix:px"`，见 [node_2d.cpp:504](file:///Users/brian/projects/MMORPG/godot/scene/2d/node_2d.cpp#L504) ——判据要从引擎读，不能靠记忆） |
| 14 | `has_method_func` | `GDExtensionBool (*)(inst, ConstStringNamePtr)` | `[已验证@spike 3]` **这就是引擎 GDVIRTUAL 派发找脚本方法的唯一入口**：`GDVIRTUAL_IS_OVERRIDDEN(m)` 生成的谓词第一步就是 `_script_instance->has_method(sn)`（[make_virtuals.py:12-15](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L12)），`GDVIRTUAL_CALL(_ready)` 同理 ⇒ 表里有 `_ready` 就会被调，表里没有 `_process` 就不进帧循环。**对不存在的名字必须回 false**，否则每个节点每帧都进 Kotlin |
| 15 | `get_method_argument_count_func` | `GDExtensionInt (*)(inst, ConstStringNamePtr, GDExtensionBool *r_is_valid)` | Info3 新增 |
| 16 | `call_func` | `void (*)(inst, ConstStringNamePtr method, const ConstVariantPtr *args, GDExtensionInt count, VariantPtr r_return, GDExtensionCallError *r_error)` | 这里才有 `args[]` 数组，但元素是**Variant 指针**且带显式 `count`；`r_error` 必须正确填 `GDExtensionCallError`，否则引擎认为调用成功。**`[已更正@2026-11-01]` `r_return` 是已初始化的活槽**（`GDExtensionScriptInstanceCall` 的返回参数类型是 `GDExtensionVariantPtr`，头文件 :595），错误分支一律 `variantWriteNil` 属于**显式化**而不是修 UB（见本文 §5 #2 与 spec §4 末尾的"返回槽初始化契约更正"）。**`[已验证@spike 3]`**：`args[i]` 是 `const Variant*`，取 int 用 `get_variant_to_type_constructor(GDEXTENSION_VARIANT_TYPE_INT)`（头文件 `:649-654`，写进一个 8 字节 `int64_t` 槽）；返回 Variant 只能就地构造（4.8-beta2 **没有 `variant_assign`**）。**错误分支要诚实记账**：`GDExtensionCallError{error,argument,expected}` 的五个枚举值（`INVALID_METHOD=1`/`INVALID_ARGUMENT=2`/`TOO_MANY_ARGUMENTS=3`/`TOO_FEW_ARGUMENTS=4`/`INSTANCE_IS_NULL=5`）Kotlin 侧都会填。spike 3 时 `dispatch_error=0` ⇒ 除成功路径的 `ok()` 以外没有任何一条错误分支被引擎消费过。**`[已验证@spike 5]` 四条负例全部经引擎消费**：`Invalid type in function 'kotlin_bump (via call)'`（`expected` 必须是 Variant 类型，`-1` 会让诊断打成 `from String to .`）、`Invalid call ... Expected 1 argument(s).`、`Expected 0 argument(s).`、`Invalid call. Nonexistent function ...`，且错误调用不改实例状态；计数器按类拆分（`err_invalid_method/err_invalid_argument/err_too_few/err_too_many`），`dispatch_error` 是四者之和，不再"等于 0 就当没事"（`logs/spike5-phase1h.log`）。 |
| 17 | `notification_func` | `void (*)(inst, int32_t what, GDExtensionBool reversed)` | **`what` 是 `int32_t` 不是 64 位**（与 #15 不同）；`reversed` 是 1 字节 bool |
| 18 | `to_string_func` | `void (*)(inst, GDExtensionBool *r_is_valid, GDExtensionStringPtr r_out)` | `r_out` 是**指向 String 的指针**，写入要 `string_new_with_utf8_chars` 之类；析构规则同 §3.1 |
| 19 | `refcount_incremented_func` | `void (*)(inst)` | M2-C 的观测点 |
| 20 | `refcount_decremented_func` | `GDExtensionBool (*)(inst)` | **`[已验证]` 返回 true 才表示 Ref 可以死**：引擎基类注释 `core/object/script_instance.h:84` `//return true if it can die`，消费点 `core/object/ref_counted.cpp:99`。扩展侧转发在 `script_language_extension.h:990-991`。M2-C 的判据就从这两行推出来 |
| 21 | `get_script_func` | `GDExtensionObjectPtr (*)(inst)` | 返回脚本对象；**实测是裸对象指针返回**（头文件 `:601`），不适用 §3.2 的 `Ref` 迁移——`spike2-run` 的 `script=3` 且退出 `freed` 平衡，没有多余 unref。**`[已验证@spike 5]` "裸指针"的代价是所有权**：4.8 的 `Object` 只存 `ScriptInstance*`（[core/object/object.h:451](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L451)），`set_script` 的 `Ref<Script>` 是局部量、`get_script()` 临时造 `Ref` ⇒ 引擎不替脚本保命；`ScriptInstanceData` 因此必须自己持有一条 `RefCounted` 引用（GDScript 同理，`Ref<GDScript> script`，[modules/gdscript/gdscript.h:350](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.h#L350)），见 §4 第 5 项 |
| 22 | `is_placeholder_func` | `GDExtensionBool (*)(inst)` | 与引擎 placeholder 机制相关，M2 先恒 false |
| 23 | `set_fallback_func` | `void (*)(inst, ConstStringNamePtr, ConstVariantPtr)` | `set` 失败后的兜底；**不实现即静默吞属性** |
| 24 | `get_fallback_func` | `void (*)(inst, ConstStringNamePtr, VariantPtr)` | 同上，`get` 兜底 |
| 25 | `get_language_func` | `GDExtensionScriptLanguagePtr (*)(inst)` | 必须返回 §1 注册的那个语言实例指针；返回 NULL 会让引擎侧脚本实例判定失效 |
| 26 | `free_func` | `void (*)(inst)` | 释放 `GDExtensionScriptInstanceDataPtr` 本体 ⇒ K/N 侧 `StableRef` 在此 dispose，**早一次是 UAF，晚一次是泄漏**。**`[已验证@spike 5]`** 同一处还是归还"实例持有的那条 Script 引用"的唯一时机（`Object::_predelete()` 也走这里，[core/object/object.cpp:150](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L150)）：`RefCounted.unreference()` 回 true 就必须 `object_destroy`，不回 true 却去 destroy 是双释放 |

`[已验证]` 结构体字段顺序与"可置 NULL"标注：头文件 :663-691 + 上述 typedef 行。**所有权语义**（#8/#19/#20/#21/#26）是 `M2-C` 要实测的部分，表里标 `[未验证]` 的不得当已知用。

**spike 2 实测到的"可达性"**（`logs/spike2-run-final.log` 的一次运行计数）：真正被引擎调起来的是 #14 `has_method`(13)、#16 `call`(10)、#17 `notification`(16)、#18 `to_string`(1)、#20 `refcount_decremented`(1)、#21 `get_script`(3)、#26 `free`(3)；**没被调过**的是 #8 `get_owner`(0)、#25 `get_language`(0)、#19 `refcount_incremented`(0)。两个要点：
- #19/#20 只服务于 **RefCounted 宿主**——调用方是 `RefCounted::reference()`/`unreference()`（[ref_counted.cpp:80-101](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L80)），所以 `Node2D` 宿主永远不触发它们（第一版驱动就是在这里判错，不是绑定缺陷）；把同一个 `KotlinScript` 挂到 `RefCounted` 上再丢弃，`ref_dec=1 instance_free=3` ⇒ **宿主类型决定钩子可达性**，M2-C 的循环引用测试必须以 RefCounted 宿主为对象。
- #8/#25 在"挂脚本 → 收通知 → 调方法 → 摘脚本"这条主流程里**没有消费者**，所以计数为 0；这不代表它们可省。`ScriptInstanceExtension::get_owner()` 的实现是 `if (native_info->get_owner_func) return get_owner_func(instance);`（[:895-897](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L895)），而 `script_instance_create3` 根本不接收 owner 参数 ⇒ 基类的 `owner` 成员永远是空。**`[已修正@spike 3]` 本段原先推断"M2-B 的属性/Inspector 路径一定会问 owner"，实测不成立**：`get_owner()` 的引擎调用点只有 `core/debugger/remote_debugger.cpp:509`/`:613` 两处，属性读写走 #1/#2/#12 的 `StringName`，Inspector 不看 owner ⇒ **钩子保留（返回我们记的 owner 指针，成本为零），但它的验证挪到 M2-F 调试器**。
- 另一个 0：`Script._get_language`（`lang_virtual=0`）——`Script::get_language()` 有 `GDVIRTUAL_BIND`（[script_language_extension.cpp:80](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L80)）却没有 ClassDB 绑定，GDScript 调不到，引擎在这条流程里也不需要问脚本要语言。挂 `Node2D` 能成立不依赖它。

**spike 3 的增量**（`logs/spike3-phase1e.log`，两实例全程计数）`[已验证]`：#14 `has_method` 从 13 涨到 18、#16 `call` 到 33，且 #17 `notification` 依旧被调（`notification=14`）但**语言侧不再借它派发任何方法**（派发全部经 #14/#16 由引擎的 GDVIRTUAL 发起，见 §4 第 3 条）；新增可观测项是 `table_hits/table_miss/hits=/arg_reads/dispatch_error/instances_alive/ref_empty/ref_hit`，其中 `hits=_ready:3,kotlin_bump:2,kotlin_state:8` 是"引擎按方法名进表"的直接读数。#8 `get_owner` 与 #25 `get_language` 在 spike 3 里仍为 0，原因见上一条。

**spike 5 的增量**（`logs/spike5-phase1h.log`）`[已验证]`：#16 的四类错误分支第一次被引擎消费（`dispatch_error=42`，四类分别计数）；#21/#26 的所有权缺口补上后，探针串多出一段 `refcount[ref_take= ref_take_fail= ref_release= ref_destroy= pending_release= ref_bind_fail=]` 与 `script_refs_held=/script_refs_destroyed=/script_ref_fails=/base_script_gone=`。这组数字是本轮的判据载体：**"held 从 2→1→0""destroyed 只在最后一个实例时 +1""pending_release 跨帧归零"三件事都能直接从一行串里读**，不再依赖退出日志。另：`err_invalid_method` 的最终 39 次**已按方法名解码**（新增的 `miss_names=` 直方图）`[已验证@4.8-beta2]`：`call:19 / get_script:4 / _enter_tree:3 / get_instance_id:3 / _draw:3 / _top_level_raise_self:3 / _exit_tree:2 / kotlin_no_such_method:1 / set_script:1`。原因是一条结构性事实——**`Object::callp` 在查 ClassDB 之前先把名字问一遍脚本实例**（[core/object/object.cpp:883](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L883)），所以 GDScript 里每一次 `node.call(...)`、`node.get_script()`、`node.get_instance_id()` 都会先到我们的表里问 `call`/`get_script`/`get_instance_id`，问不到才走引擎实现（这也解释了 H-b 那个窗口一次显式负例带来 +2：`call` 一次 + `kotlin_no_such_method` 一次）。**对 M2-B 的直接含义**：`_enter_tree`/`_exit_tree`/`_draw` 这类"用户会 override 的引擎虚方法"必须真的进表，否则脚本永远答 no、引擎拿不到；而 `call`/`get_script` 这类引擎自身的方法，答 no 正是正确行为（GDScript 也走同一条问法）。`variant_stringify`（头文件 :1309）是 4.8 里把 `StringName` 变成文本的唯一通路，写法见 `Marshalling.stringNameText`。

**M2-B 的增量**（`logs/m2b-phase1i.log` + `logs/m2b-editor-probe.log`，dylib `230c38b5…`）`[已验证@4.8-beta2]`：属性侧 #1/#2/#3/#4/#6/#7/#13 七条第一次被引擎消费，一次 headless 游戏运行的读数是 `prop_set=14 prop_get=63 prop_list=6 prop_free=6 prop_validate=312 can_revert=4 get_revert=5 prop_miss=33 prop_set_ok=11 prop_set_fail=2 prop_get_ok=31 prop_get_fail=0 prop_type=0`，`props=lives:18,speed:24` 给出按名分布（`prop_type=0` 的原因见 #12 行）。存盘/重开两端都通：`PackedScene.pack` + `ResourceSaver.save` 写出的文本里就是 `speed = 12.5` / `lives = 7`（usage 位过滤 + `Object::get` 读值，[packed_scene.cpp:942-963](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L942)），重开后进 Kotlin 对象；手写的 `.tscn`（`speed = 4.25`/`lives = 11`）同样能灌进来。**"Inspector 显示"这条量到了编辑器进程**：`--headless --editor --quit` 里 `get_property_list=60`、读写与 revert 全部命中，且 `EditorInspector`（挂在 `EditorInterface.get_base_control()` 下才能过 `is_visible_in_tree()`，[editor_inspector.cpp:4415-4418](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L4415)）真的为这个实例建出 `["speed", "lives", "position", …]` 这样的行 —— 前两行就是我们的脚本属性。这条不是靠推断：`set_hide_script` 在 4.8 未绑定脚本（`_bind_methods` 只有 `edit`/`get_edited_object` 等，:6486-6492），写错一次就整段中止并泄漏节点，所以清理挪进了 `_exit_tree`。**编辑器进程新暴露的 M2-C 账**：Inspector 逐行问 `_get_property_warning`(29) 与 `_is_read_only`(1)，这些名字和 `_enter_tree`/`_exit_tree` 一样经 `Object::callp` 先问到我们的表、由 `miss_names=` 记为负例 ⇒ 用户可 override 的引擎虚方法必须进表这件事多了一批新名字。**生命周期在这一批仍然是干净的**：`instances_alive=0`、`script_refs_held=0`、`pending_release=0`、`null_instance=0`、`created=freed`、退出码 0，回归 14/14 与 spike 5 基线的 ERROR 集逐条相同（`logs/m2b-regression-*.log`）。

**M2-B 收尾的增量**（`logs/m2bj-phase1j.log` + `logs/m2bj-editor-{1..6}.log`，dylib `2a2106f9…`）`[已验证@4.8-beta2]`：#10/#11 第一次被引擎消费（`method_list=1 method_free=1`，J-a 读回 8 条含参数名与返回类型），`Script` 侧三条虚拟方法补全（`signal_list=2 signal_appended=2 has_signal=7 has_signal_true=5 script_methods=1 script_methods_appended=8 container_fail=0`，写法见 §5bis）。**表里 #15 `get_method_argument_count_func` 仍是 `null`**，没有计数器所以调用频率未测，不当已验证。**carry-forward 关账**：`_enter_tree`/`_exit_tree`/`_get_property_warning`/`_is_read_only` 从 `miss_names` 挪进 `hits`（游戏侧 J-d `enter=2 exit=2`；编辑器侧 `hits=_is_read_only:1,kotlin_state:1`，`err_invalid_method 99→69`、`err_too_few 0→29`——那 29 次正是 Inspector 用 0 参调 `_get_property_warning` 的 `TOO_FEW`，与 GDScript 的同签名声明行为同源 `[机制同源，GDScript 侧未实测]`）。**生命周期仍干净**：J-e 收尾 `instances_alive=0 script_refs_held=0 script_refs_destroyed=1 pending_release=0 null_instance=0 created=freed=11`，回归 10/10 exit=0、编辑器 6/6 且 0 ERROR 0 leak；phase1i 里那条"两个树钩子不得再是 miss"的断言与其余运行同批重跑（`hits=_enter_tree:4,_exit_tree:4`）。**未取到的实证**：headless 编辑器里 `method_list=0`/`signal_list=0` ⇒ `ConnectionsDialog` 从未构造，面板 widget 渲染仍是 `[假设]`，需要一次人工 GUI 核对（数据通路本身已按面板的三条调用逐条测到）。

## 5bis. `Script` 侧的信号/方法列表虚方法与容器构造 `[已验证@M2-B 收尾 2026-11-01]`

**GDExtension 里"脚本有信号"只有一个问处，而且不在 §5 那张 26 回调表上**：`ScriptLanguageExtension`/`ScriptExtension` 侧的

| 虚方法 | 声明 | 实测 |
|---|---|---|
| `_get_script_signal_list` | `GDVIRTUAL0RC_REQUIRED(TypedArray<Dictionary>, …)`（[script_language_extension.h:150-161](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L150)） | J-b：`get_script_signal_list()` 回 1 条 `kotlin_damaged`，`signal_list=2 signal_appended=2 container_fail=0` |
| `_has_script_signal` | `EXBIND1RC(bool, has_script_signal, const StringName &)`，绑定名 `signal`，**REQUIRED**（[script_language_extension.cpp:82](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L82)） | J-c：`has_signal=7 has_signal_true=5`；未注册时 `ZeroInitializer<bool>` 让它**静默答 false**（[make_wrappers.py:56-85](file:///Users/brian/projects/MMORPG/godot/core/extension/make_wrappers.py#L56)）⇒ `emit_signal` 直接判"信号不存在" |
| `_get_script_method_list` | `GDVIRTUAL0RC_REQUIRED(TypedArray<Dictionary>, …)`（头文件 :178） | J-b：`script_methods_appended=8`（含 `_ready`/`_enter_tree`/`_exit_tree`）——答"脚本没有方法"与实例侧 #10 矛盾，所以本批一并补 |
| `_get_script_property_list` | 同形状（头文件 :188） | **仍是 no-op**：属性实例侧 #3 已经把 Inspector 需要的列表给了；脚本侧这份的消费者（脚本差异比对/"查看脚本属性"）未测 ⇒ carry-forward |

**返回值槽是活的 `Array`，不是 `Variant`**（这是本批最大的写法纠正）：`PtrToArg<TypedArray<T>>::EncodeT = Array`（[method_ptrcall.h:401-410](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L401)）+ `make_virtuals.py:19-40` ⇒ 引擎传进来的 `r_ret` 指向一个默认构造的**无类型 `Array`**；`get_variant_from_type_constructor(ARRAY)` 得到的 Variant 与它**共用同一个 `ArrayPrivate`**（[array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)，`push_back` 不 detach，[array.cpp:280-286](file:///Users/brian/projects/MMORPG/godot/core/variant/array.cpp#L280)）⇒ **通过 Variant 副本追加对引擎槽可见**；随后 `TypedArray(const Array&)` + `set_typed` + `assign`（[typed_array.h:43-50](file:///Users/brian/projects/MMORPG/godot/core/variant/typed_array.h#L43)）逐个 `Dictionary(element)` ⇒ 元素类型写错是引擎侧崩，不是我们回错值。

**4.8-beta2 没有 array 的 new/append/size proc，但容器写得出来**：`array_operator_index` 明确拒绝扩容（[gdextension_interface.cpp:1281-1287](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1281)）⇒ 实测可用的三件套是 `variant_construct`（0 参构造永不 deref `p_args`，用来造空 `Dictionary`/`Array`）、`variant_set_keyed`（Dictionary 的 `operator[]` 即插入）、`variant_call("append")`（Array 的绑定方法）。**`variant_get_ptr_constructor` 是错工具**：它构造裸 payload，不设置 Variant 的 `type`。⇒ §3bis 第 1 条的"扩展写不出非空容器"只对 **`PackedStringArray`** 成立，`Array`/`Dictionary` 不在此列，本批**没有动用任何引擎补丁**。

**两种 dict 形状的差异**（`MethodInfo::operator Dictionary` / `from_dict`，[method_info.cpp](file:///Users/brian/projects/MMORPG/godot/core/variant/method_info.cpp)）：键为 `name`/`args`/`default_args`/`return`/`flags`，其中 `name` 与 `class_name` 是 `StringName`、其余是 `String`；**信号**的返回值 `name` 是 `"result"`、`type` 是 `NIL`，**方法**的返回值 `name` 是空串。属性条目键为 `type`/`name`/`class_name`/`hint`/`hint_string`/`usage`（`PropertyInfo::from_dict`）。J-a/J-b 断言的是引擎**回读**后的这些字段，而不是我们写进去的字面量。

**可达性纠偏（一条判据错误）**：`Object.get_signal` 在 4.8 **不存在**（绑定表见 [object.cpp:1905-1975](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1905)），第一版驱动照着 GDScript 的 `node.my_signal` 写就中止在 `Nonexistent function 'get_signal'`。`node.ready` 那种拿到 `Signal` 对象的糖来自 `GDScriptInstance::get` 的分支（[gdscript.cpp:1671-1677](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1671)），**扩展语言的 `get_func` 没有对应规则** ⇒ 归 M2-C 的账，判据改用 `emit_signal`/`connect`/`is_connected`/`disconnect` 四条绑定方法。



## 5ter. 后台加载线程与扩展共享表 `[已验证@M2-C 2026-11-02]`

**结论先行：`_load` 确实跑在 WorkerThreadPool 线程上，而且扩展没有任何拒绝的余地。** 证据 = 驱动 `test-project/scene/threaded_load.gd`（`dev.py check` 第 5 个会话，`logs/development/threaded-load.log`）：十次 threaded 请求（2 次 `CACHE_MODE_REUSE` + 4 轮 × 2 次 `CACHE_MODE_IGNORE`）之后，loader 自报 `load=10 load_off=10 load_main=0 last_main=0 thread_recorded=1`，语言侧同一批 `thread_enter=10 thread_exit=10`。`thread_recorded` 是 `KotlinFormatLoaderType.start()` 里记下的 `pthread_self()`，即"引擎打开这个扩展的那个线程"，所以 `load_off` 是比较出来的，不是猜的。

通路逐段可指：`ResourceLoader::load_threaded_request` → `_load_start(…, LOAD_THREAD_SPAWN_SINGLE, …)`（[resource_loader.cpp:700-703](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L700)）→ `WorkerThreadPool::add_native_task(&ResourceLoader::_run_load_task, …)`（:845）。**4.8 没有 per-loader 线程安全门**：`is_thread_safe` 在 `core/io/resource_loader.cpp` 里 grep 不到，worker 只调 `set_current_thread_safe_for_nodes(true)`（:532）⇒ 没有"我这个 loader 不认线程"可声明的接口，选项只有"做对"或"拒绝加载"。语言层倒是有引擎的通告：每个 pool task 进出各调一次 `ScriptServer::thread_enter()`/`thread_finish()`（[worker_thread_pool.cpp:75](file:///Users/brian/projects/MMORPG/godot/core/object/worker_thread_pool.cpp#L75)），新起的线程则在 `thread.cpp:60` / `thread_apple.cpp:52` 调 —— 这两条虚方法我们本来就注册了，计数即证据。

**被这一层写的共享状态，全部进锁**（`binding/src/nativeMain/kotlin/godot/binding/BindingLock.kt`，一把进程内全局互斥量）：

| 状态 | 为什么是共享的 |
|---|---|
| `cachedStringName` 的 map | `_recognize_path`/`_handles_type`/`_get_resource_type` 都读它；`getOrPut` 与主线程的 `put` 撞上就是 HashMap 扩容踩踏，不是"计数少 1" |
| `scriptObjectToClass` | `_load` 在 worker 上写，主线程每次分发读、每次 `scriptFree` 删 ⇒ 唯一跨线程的指针键表，最尖锐的一处 |
| loader 与 `KotlinScript` 的计数器 + 名字直方图 | 驱动按**绝对值**断言（`bind_ok`、`load_off`、`err_invalid_argument`），丢一次自增就是一次红验收 |
| `RefCountBridge` 的引用计数 | 链本身是 CAS 栈，只有旁边的 `Long` 有两个写者（worker push、`_frame` drain） |
| `ScriptLanguage` 的 `thread_enter`/`thread_exit` 等 | 这两个回调本身就跑在 worker 上 |

**没进锁的三样，各有理由，不是遗漏**：`Gd` proc 表在 `boot()` 写完、之后只读；`generatedScriptPaths`/`generatedScriptClasses` 是生成器产出的 `mapOf`，注册后无人写；`registeredClasses` 只在 initialize/deinitialize 两级里增删，那时不可能有在飞的加载。

**锁的两条硬约束**（写在 `BindingLock.kt` 头注释里，这里给出处）：
1. **锁区里不许调引擎**。引擎调用会回来——release 触发的析构、对我们自己类的 `get_virtual_func` 探测——同线程二次上锁就是挂死。`RefCountBridge.drainDeferred` 因此改成"CAS 摘链 → 出锁后再逐个 `release`"；`noteMissName` 把 `variant_stringify` 移到锁外，只锁那一次 map 写。唯一例外是 `cachedStringName` 的冷分支（每个新名字一次 `string_name_new_with_latin1_chars`），因为 4.8 没有 `string_name_destroy`，双检版本在首用竞争里会漏掉一个 StringName；引擎侧那把 StringName 互斥量不会在持有时回调扩展，所以没有序反转可用。
2. **锁区不许套锁区**。互斥量是 `pthread_mutex_init(…, NULL)`（默认，非递归）：`PTHREAD_MUTEX_RECURSIVE` 这条路在共享 `nativeMain` 里走不通——bionic 的 `pthread_mutexattr_t` 不是 struct，`compileKotlinAndroidNativeArm64` 直接拒绝 `pthread_mutexattr_settype(attr.ptr, …)`（Darwin/glibc 能过），四个目标只能取共同子集。于是 `probeState` 里的 `hitNamesReport`/`missNamesReport`/`bindMissReport`/`unboundReport`/`RefCountBridge.stateUnderLock` 都改成"只在已持锁时读"的裸版本，`noteBaseScriptDestroyed` 调未加锁的 `counted` 而不是 `count`。将来谁破坏了这条规则，症状是**同线程自锁**，由 `dev.py` 的 60 秒会话超时兜住，而不是数据悄悄坏掉。

**跨线程可见性的一处论证（标边界）**：`ScriptState.objectPtr` 由创建线程写、由释放线程读（`gdScriptFreeInstance` 可能就在 worker 上）。这里没有我们自己的栅栏，靠的是发布顺序——写发生在指针进入引擎对象表之前，而释放线程必须先做 `RefCounted::unreference()` 的原子减才走到这里，那对它是 acquire。`Deferred.objectPtr`/`next` 两个 `val` 同理（CAS 发布 + CAS 摘取）。`[假设]` 成分：这条链没有做弱内存序实测，arm64 上"读到旧指针"的后果目前无人能观察到。

**驱动里两条 4.8 行为，写下来省下一轮试错**：① `load_threaded_request` 的 `cache_mode` 必须给 `CACHE_MODE_IGNORE` 才真的再进一次 `_load`——`CACHE_MODE_REUSE` 命中 `ResourceCache` 时引擎直接把已有资源填进 task 返回（:800-811），loader 根本不被调用，那种"通过"什么也没测；② 同一个 path 在 token 未回收前再次请求会被 `_load_threaded_request_reuse_user_token`（:705-715）合并成同一个 token，所以并发压轮的两次请求（player + enemy）必须先各自 `load_threaded_get` 再进下一轮。身份判据读的是引擎侧的 `has_method`/`call`，不是 loader 自己的字符串——并发写花了表会答成另一个类的方法集，这正是 T-c 要抓的东西。



## 5quater. 用户代码的异常边界 `[已验证@M2-C 2026-11-02]`

**结论先行：能到达*用户* Kotlin 代码的入口恰好三个，现在全部经同一个漏斗 `userBoundary`；属性通道审计后确认不需要守卫，理由是可生成的，不是"看着没崩"。** 为什么这是硬要求：`staticCFunction` 是 C 边界，逃逸的 Kotlin 异常不是"这一次调用失败"，是进程终止。证据 = 驱动 `test-project/scene/fault_probe.gd`（`dev.py check` 的 4 个会话：`GODOT_KOTLIN_FAULT` 未设/`1`/`2`/`3`，日志 `logs/development/fault-probe-{baseline,1,2,3}.log`）。

| 入口 | 到达的用户代码 | 失效应答 | 实测（对应模式） |
|---|---|---|---|
| `siCall`（`KotlinScript.kt:1161`）| 表里的每个方法，**含生命周期覆写**——引擎用 `GDVIRTUAL_CALL` 探到 `has_method`+`call_func`，`_ready` 就是从这里进用户代码（见 §3 的 `siNotification` 说明）| `invalidMethod` ⇒ 引擎侧 `Invalid call. Nonexistent function 'kotlin_ping (via call)'`，返回 null | mode 3：`boundary_sites=FaultProbe.kotlin_ping:2`，同一实例继续应答（`kotlin_fault_mode` 回 `"method"`） |
| `gdVirtualInstanceCreate`（`:1000`）| `ScriptClass.newState` = 用户构造器 + 属性初始化器 | `null` ⇒ `instance_create_fail=1`、`last_create_error=-4`；节点活着但 `has_method` 假、`instance_state` 回 `"missing"`，且**没有**持有 Script 引用 | mode 1：`instance_create=0 instance_create_fail=1 script_refs_held=0 instances_alive=0`，同进程 Player 照常分发 |
| `instance_state` 通道（`:1519`、ptrcall 版 `:1616`）| 生成的 `snapshot()` 调用户的 `kotlin_state()` | `"state-error"`（String 通道路径同值）| mode 2：`boundary_sites=FaultProbe.kotlin_state:1,FaultProbe.snapshot:1` —— 一次用户故障命中两个入口，所以归因必须是**站点直方图**而不是一个总数 |

**属性通道为什么可以没有守卫**：`siGet`/`siSet` 只做 `lookupProperty` → `readPropValue` → `property.write(instance.state, incoming)`，而 `write` 是生成器为每个 `@Export` 字段渲染的 `::XxxPropYyyWrite`（`binding/script-tables.gradle.kts:813-814`），函数体是字段赋值。生成器只把 plain field 认作属性，Kotlin 侧不存在用户 getter/setter ⇒ **属性路径上没有用户代码可抛**。这条结论的形状是"生成器保证的"，将来谁给 `@Export` 加访问器语义，就得同时把这里包进 `userBoundary`——否则症状不是报错，是退出时的 SIGSEGV。

**新增的观测面**（`KotlinScript.kt`）：`boundary_error` 计数 + `boundarySites` 直方图（`noteBoundary` 在锁内写 map，`boundaryText()` 只在 `probeState` 持锁时读），探活行是 `boundary=<总数> boundary_sites=<站点>:<次数>`。诊断行给开发者读：`[godot-kotlin] Kotlin script FaultProbe.<init> failed: NumberFormatException` —— 消息取 `failure.message`，**为 null 时退回异常类名**，实测（已验证）`"ctor-boom".toLong()` 抛的 `NumberFormatException` 的 `message` 就是 null，只读 message 会输出 `failed: null`。

**两条本轮踩到的坑，都是"验收绿了但没测到东西"这一类，值得写在案头**：
1. **失效应答会中断 GDScript 自己的帧**。首轮四个会话全 `failures=0`，但 mode 2/3 的 `FAULT_STATE=` 行根本没打印——`node.call("kotlin_state")` 触发 `Invalid call` 后，引擎中断**发起调用的那个 GDScript 帧**，`_state_fault`/`_method_fault` 里其后的断言一条都没执行。修法：故障调用包进 `func _call(node, method)`（只中断 `_call` 这一帧并回 null，调用方继续），断言才真的跑；`dev.py` 另外要求 ① `FAULT_STATE=` 必须出现、② `FAULT_TAIL_STATE` 的 `boundary=` 等于该模式应驱动的故障数（`{未设:0, 1:1, 2:2, 3:2}`），把"绿但空断言"变成红。
2. **故障注入脚本不能默认抛**。`phase1l` 枚举**每个**部署的 `.kt`，挂上后要求 `kotlin_state` 答 `script=<Class>` ⇒ 一个默认抛的故障脚本要么让 phase1l 红，要么掩盖它本该测的边界。所以武装走进程 env（`platform.posix.getenv`），未设时 `fault_probe.kt` 是普通脚本，baseline 会话专门断言 `boundary=0` 来证明这件事。

**生成器子集再加两条硬约束**（本轮撞到，均为已验证）：① 单引号字符字面量在**整份文件**里被拒（`character literals are outside the subset`，报在 `:39/:40/:41` 三行），因为注释剥离器按 `'` 同步、注释里的撇号也算 ⇒ 故障脚本改成比较 ASCII 码 `49.toByte()`；② `fun f(): String = if (mode == "method") …` 这种单行表达式体里的 `(` 被当成参数列表 ⇒ `default argument values are outside the subset`，改成块体即可。另：从用户代码读 env 在 K/N 2.4.20 的可用形状是 `platform.posix.getenv("X") ?: return ""` 配 `import kotlinx.cinterop.get` 和 `ptr[0L]`（`kotlin.system.getenv` 不存在，`toKotlinString`/`pointed.value` 在本工程 cinterop 配置下 unresolved）。

**顺带补上的一处漏锁**（§5ter 的收尾）：`KotlinScriptProperties.internedString` 的 map 是上一轮加锁时漏掉的共享状态，现在进 `withBindingLock`。它和 `cachedStringName` 一样落进"锁区内调引擎"的例外——4.8 没有导出 `String` 的析构，双检版本在首用竞争里输掉的那份无法交还给引擎，只能让它进表；`BindingLock.kt` 的例外清单因此从"唯一一条"改成两条（`cachedStringName` + `internedString`）。

**边界（尚未证明的）**：`[假设]` 只测了"用户代码抛异常"这一类，没测"用户代码里再开协程/线程抛异常"（语言层本来禁止 Kotlin 侧起线程调引擎，README 已写）；**已闭合（见 §5sexies）**：异常穿越**信号回调**的现场有独立驱动了。闭包走自己的守卫站点 `Callable.<signal>`，实测抛异常的处理器只留下一条 `boundary_sites` 计数与引擎的调用错误，投递不中断——`_emit_signal` 的槽循环在 `callp` 报错后既不 break 也不返回（[core/object/object.cpp:1367-1386](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1367)，循环体到 :1391 才收尾），失败只把 `err` 记成 `ERR_METHOD_NOT_FOUND`。



## 5quinquies. `RefCounted` 跨边界的所有权、账本与引用环 `[已验证@M2-C 2026-11-02]`

**结论先行：跨进来的引用默认是"借用"；要留住就必须显式拿一条，而且每条拿到的引用都登记在某个脚本实例名下，该实例释放时由 `siFree` 统一归还。** 这条规则的存在理由不是风格：这一层语言没有环收集器（GDScript 有、C# 有托管 GC），所以**闭合的环无法自动解开**——账本的作用是把"忘了 `release()`"从永久泄漏降级成 wart，环本身仍必须由还能到达的那一端拆掉。证据 = 驱动 `test-project/scene/refcount_probe.gd`（R-a..R-h，`dev.py check` 会话 `refcount-probe`，日志 `logs/development/refcount-probe.log`），脚本 `binding/src/scripts/kotlin/ref_store.kt`。

| 通路 | 机制 | 代码 | 实测 |
|---|---|---|---|
| 参数/返回值 | **借用**：`refCountedArg` 只读实例 ID，不做 `reference()`；包装器留不下对象 | `KotlinScriptMethods.kt:399`、`scripting/RefCounted.kt:34-38` | R-c `kotlin_count(pin)==1`（GDScript 传对象参数不额外加引用，已测）；R-d 借用包装器在对象死前不 pin（`temp=null` 后 `_alive=false`），事后读答 `borrowed_alive=false` |
| 创建 | 在 `ClassDB.instantiate` 的 Variant 还活着时 `reference()` 一次，于是扩展持住唯一那条 | `NodeAccess.kt:107-129`（`withInstantiated`）、`:152`（`constructRef`）、`scripting/Node.kt:143`（`Godot.instantiateRef`） | R-b `class=LabelSettings count=1 owns=true`，且 `owned_open=1` |
| 留住 | `retainFor(owner)` = `RefCounted.reference()` + 登记 | `scripting/RefCounted.kt:50-59` | R-c `count=2`，`pin=null` 之后仍活（引用确实跨过了 GDScript 句柄） |
| 归还 | `release()` = `unreference()`；返回 true 意味着"删除责任在这个调用者"，随后才 `object_destroy` | `scripting/RefCounted.kt:66-74`、`RefCountBridge.kt` 的 `release` | R-b/R-c `released=true died=true alive=false`；重复 `release()` 返回 false 且不触碰内存 |
| 兜底 | 实例释放时把它名下每条还没还的引用还给引擎 | `KotlinScript.kt:1499`（`siFree` → `OwnedRefs.releaseAll`） | R-e `owned_dropped_on_free=1`：`left` 死亡时把还登记的边交还，`right` 随即消失 |

**账本**（`binding/src/nativeMain/kotlin/godot/binding/RefCountBridge.kt:212-265`）：`byOwner: HashMap<ownerId, MutableList<handleId>>` + 四个计数 `owned_open / owned_released / owned_dropped_on_free / owned_gone`，全部在 `BindingLock` 下改；`releaseAll` 只在锁内摘下列表，`unreference` 这些引擎调用一律在锁外做（§5ter 的同一纪律，因为 `siFree` 可能在任意线程落下）。`owned_live` 是**退出断言**：进程结束时它还非 0，就说明扩展拿过引用没还。本轮尾部实测 `owned[owned_open=4 owned_released=3 owned_dropped_on_free=1 owned_gone=0 owned_live=0]`，即 `4 = 3 + 1` 且无双还（`owned_gone` 只在重复归还时增加）。
**为什么平衡断言不写在 `ref_take`/`ref_release` 上**：`RefCountBridge.release` 是共享出口，Script 引用（`KotlinScript.kt:1503`）和 loader 的构造引用（`KotlinFormatLoader.kt:54`、`:70`）也从这里走，所以那一对计数天然不等（实测 `ref_take=7 ref_release=10`）；账本才是"这条边界的引用"的准确计量。

**顺带闭合的一条基类缺口**（同一次改动里做的，因为它挡住"脚本挂在 RefCounted 主人上"这件事）：`Object::set_script`（[core/object/object.cpp:1049-1072](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1049)）只做 `can_instantiate()` 然后 `instance_create(this)`，拿到 null 就静默地不建实例 ⇒ **拒绝必须发生在语言的 `_instance_create` 里，引擎不会替你做**。现在生成器从 `class X : Node2D()` / `: GodotScript()` 解析出 `baseType`（`script-tables.gradle.kts`），`_get_instance_base_type` 按类作答（`KotlinScript.kt:822`），`_instance_create` 用 `is_class` 校验主人（`:985`，拒时记 `base_refused` 并写 `last_create_error=-5`）。实测两面：R-a `: GodotScript()` 挂 `Resource.new()` → `instances_alive=1`、`base_refused=0`；R-f `: Node2D()` 挂 `Resource.new()` → `base_refused=1`、`last_create_error=-5`、`instances_alive` 仍是那 1 个。这也是 **`refcount_incremented_func`/`refcount_decremented_func` 第一次为"我们"的类触发**（以前只有 phase1d 的探针）：R-e 断 `ref_inc>=2 ref_dec>=2`，尾部实测 `ref_inc=4 ref_dec=7`。引擎侧的形状（`core/object/ref_counted.cpp:74-105`）：`reference()` 在 rc≤2 时通知脚本实例，`unreference()` 在 rc≤1 时通知，且 `die = (rc==0) && script_ret`。

**本轮踩到的一条真实 API 陷阱，值得单独记**（实测，不是推断）：**GDScript 的 `is_instance_valid()` 对实例 ID 整数恒为 false**。`VariantUtilityFunctions::is_instance_valid`（[core/variant/variant_utility.cpp:1134-1139](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_utility.cpp#L1134)）第一件事就是 `p_instance.get_type() != Variant::OBJECT → return false`，而 `pin.get_instance_id()` 是 INT Variant ⇒ 活的对象也答"死"。当时同一个对象两个读法并存：`VALID_OBJ=true VALID_ID=false`（`ID=27564967420`）。后果不是小坑：**驱动的先验判据坏了**，第一版 R-c/R-e 因此报出三条失败，看起来像"所有权模型没生效"，实际是 oracle 说谎。正确通路是引擎的活对象表 `ObjectDB::get_instance`（GDExtension 的 `object_get_instance_from_id`），绑定侧包成 `Godot.isAlive(id)`（`scripting/Node.kt:167`）和 `RefCounted.isAlive`（`scripting/RefCounted.kt:35`）。凡是"按 id 判断存活"的代码都必须走这里，`is_instance_valid(id)` 不能用。

**边界（尚未证明的）**：`[未验证]` R-h 证明的是"本驱动交还了它拿的每条引用"，**不等于**"任意残留引用都能安全退出"（与 §5quater/#32 的边界是同一句话）；`[未验证]` 从 WorkerThreadPool 线程归还一条 owner 仍在主线程存活的引用（账本允许，没有专门驱动）；`[未验证]` `Array`/`Dictionary` 里装 `RefCounted` 的移交语义（A3 剩余项，当前边界类型只有 Long/Double/Boolean/String/Node/Node2D/RefCounted）。闭合环**没有任何自动救济**，这是设计事实而非待办：`retainFor` 之后必须显式 `release()`，或者让环的一侧保持借用。



## 5sexies. Kotlin 闭包变成引擎 `Callable`：句柄、断开次序与错误回写 `[已验证@M2-C 2026-11-02]`

**结论先行：闭包连接的对外句柄是一个连接 id（整数），不是引用，也不 pin 任何东西；它的所有权只有一条——挂在"宿主脚本实例"名下，宿主实例释放时连接跟着消失。** 这一层不做 GC，所以"闭包捕获了什么"永远不需要析构推理：捕获的是 Kotlin 值，被捕获的包装器在调用时按 id 重新查引擎对象，查不到就不调。三条契约决定实现形状，全部实测过：

| 契约 | 机制 | 代码 | 实测 |
|---|---|---|---|
| **注册先于引擎调用** | `Object::connect` 会问这个 `Callable` 的 `is_valid_func`（[core/object/object.cpp:1596](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1596)），而这发生在 connect 内部——id 还没进表就会拒绝自己的连接。现在先 `byId[id]=conn` 再调引擎，被拒则回滚（`detach` + `refused_connect++`）并交还 `Callable` | `CallableBridge.kt:92-135`，`isLive` `:141` | CLOSURE 会话 A/B：`CLOSURE_FIRST=conn=1 connected=true`；H：不存在的信号 → `CLOSURE_REFUSED=conn=-1 connected=false`、`conn_refused_connect=1`，回滚后仍满足 `conn_engine_freed == conn_created` |
| **`call_func` 必须显式写回 `GDExtensionCallError`** | `CallableCustomExtension::call` 把 `GDExtensionCallError error;` **声明为未初始化**，调用后无条件把三个字段拷出去（[core/extension/gdextension_interface.cpp:166-174](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L166)）；头文件不会告诉你这件事 | `callableCall` 第一件事写 `CALL_OK/0/0`（`CallableBridge.kt:320-360`） | **删掉这次写回实测到的症状**：完全健康的一次 `emit_signal` 报 `Method expected 1 argument(s), but called with 1`——栈残留被当成调用错误读回来。脚本实例通道没有这个坑（它的 error 结构来自构造好的 `Callable::CallError`），所以 `siCall` 可以不写 |
| **宿主先死是安全路径，不是事故** | `_predelete` 先释放脚本实例（[object.cpp:150](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L150)），`~Object` 才走连接表（[:2402](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L2402) 静默收外部连接、[:2419](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L2419) 强制断自己的）⇒ `siFree` 还来得及向引擎**显式** `disconnect`，引擎不会看到半个被摘掉的槽 | `KotlinScript.kt:1505`（`siFree` → `releaseOwner`）、`CallableBridge.kt:160-179` | F：`host.free()` 后 `conn_dropped_on_free=1`、发射体的连接列表回到 1 条、`emit_signal` 成功投递给幸存者（`hits=6 total=4232`）；I：发射体先死时 `conn_live` 归零且 `kotlin_alive(actor_id)=false`，**从不向已释放的对象调方法**（`signalMethod` 在 `pointerOrNull` 为空时直接返回 false） |

**为什么用 id 而不是 `StableRef` 当 `callable_userdata`**：这一层存在的理由正是"回调可能在其宿主消失之后才落下"。pinned 引用把那种现场变成一次 use-after-free，成败取决于有没有人记得 `dispose()`；id 把它变成注册表未命中，答"没有这个方法"并记一条计数。`Long.toCPointer()` 交给引擎的是"穿着指针的整数"，本层从不解引用它——每个回调先查 `byId`。

**账本**（`CallableBridge.stateUnderLock()`，`CallableBridge.kt:181-203`；由 `KotlinScript.probeState()` 以 `conn[…]` 段导出）：`byId`/`byOwner` 两张表 + `created / opened / disconnected / droppedOnFree / refusedConnect / live / calls / miss / dead_owner / bad_arg / engine_freed / bind_fail`。三条不变式都在驱动尾部断言，实测 `conn[conn_created=6 conn_open=5 conn_disconnected=3 conn_dropped_on_free=2 conn_refused_connect=1 conn_live=0 conn_calls=8 conn_miss=1 conn_dead_owner=0 conn_bad_arg=1 conn_engine_freed=6 conn_bind_fail=0]`：
- `conn_open == conn_disconnected + conn_dropped_on_free`（每条打开的连接要么被显式断，要么随宿主掉）；
- `conn_engine_freed == conn_created`（`callable_custom_create2` **构造**出一条引用，`free_func` 在**最后一条**引用死时才落，`CallableCustom` 出生即 `ref_count.init()`，见 [core/variant/callable.cpp:484-486](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L484)）——被拒绝的连接也会触发 `free_func`，所以 `created` 与 `refusedConnect` 必须分开计，否则这条等式被拒绝路径污染；
- 退出时 `conn_live=0`、`instances_alive=0`。

**异常与 arity 的现场**（闭合 §5quater 留的 `[未验证] 异常穿越信号回调`）：闭包统一走 `userBoundary("Callable.<signal>")`，实测 G 用例里抛异常的处理器只留下 `[godot-kotlin] Kotlin script Callable.kotlin_damaged failed: NumberFormatException` + `boundary=1 boundary_sites=Callable.kotlin_damaged:1` + `started=1`（`total` 停在抛出前），引擎那边收到 `Method not found` 而**不是崩溃**；参数数量不符（0 个参数）在越过边界前被挡下，记 `conn_bad_arg=1`，闭包一次没跑。E 用例证明"过期句柄"的处置：id 已掉 → `called=false`、totals 不动、`conn_miss=1`。

**边界（尚未证明的）**：`[未验证]` `Callable` 作为**边界类型**还不存在（TODO A3）——GDScript 目前拿不到我们造出来的那个 `Callable`，无法把它存进自己的变量、跨帧传递或 `Callable.callv()`；本层的"延迟回调"是 `Godot.callConnection(id, value)`，从 Kotlin 侧按 id 调用，不是引擎 `Callable` 的延迟。`[未验证]` 零参数与多参数信号：类型化信号层现在只发 1 个 `Long`（`@Signal fun damaged(amount: Long)`），`callableCall` 里 `argumentCount >= 1` 的分支之外只有拒答路径。`[假设]` `to_string_func`/`hash_func`/`equal_func` 留空走引擎默认即可——实测依据是 `default_compare_equal` 比较 `call_func` + `userdata`，所以同一闭包点连两个不同对象得到两个不同 id、不会合并成"already connected"（C 用例 `conn_created` 与 `get_signal_connection_list` 都是 2）；调试器里那个 `Callable` 会显示成 `<CallableCustom>` 而不是可读名字（H 用例的错误消息里就是这样），这是可读性缺口不是正确性缺口。`[未验证]` 非主线程 `emit_signal` 直接落到闭包。


## 5septies. 重复创建/销毁：账本增量归零与内存上界的测法 `[已验证@M2-C 2026-11-02]`

**结论先行：判"有没有泄漏"要用同一场进程内的账本**增量**（每段循环前后各读一次 `probe_state()`），判"内存稳不稳"要在被测窗口里**排除驱动自己的流量**。尾态绝对值会被历史计数污染，包含 `probe_state()`/`ps` 的窗口会被工具流量污染——两者都会给出假信号，第 3 条就是先踩出来再改掉的。**

驱动：`test-project/scene/stress_probe.gd` + `binding/src/scripts/kotlin/stress_store.kt`（部署到 `test-project/scripts/`）。一轮把边界上四类对象各造再拆一次：`Godot.instantiate2D("Node2D")` 用完 `free()`、`Godot.instantiateRef("LabelSettings", this)` 用完 `release()`、`Godot.connect()` 的闭包先 `callConnection` 再 `disconnect()`、以及脚本实例本身。规模：S-b/S-f 合计 **600 轮**，S-c 额外 **100 次 `set_script` 换装**（这就是 TODO 里"重复创建/销毁"的主体），S-d **200 次孤儿节点**造拆，S-e 打开 **8 条**连接后不逐条断、直接 `free()` 宿主。证据：`logs/development/stress-probe.log`（`STRESS_RESULT failures=0`，`dev.py check` 里作为第 8 个会话，退出码 0）。

**1. 尾态账本内部自洽，不是"碰巧小"**（`STRESS_TAIL_STATE`，实测值）：

| 账本 | 实测 | 断言 |
|---|---|---|
| 连接 | `conn_created=608 conn_open=608 conn_disconnected=600 conn_dropped_on_free=8 conn_refused_connect=0 conn_live=0 conn_calls=600 conn_miss=0 conn_bad_arg=0 conn_engine_freed=608` | `conn_open == disconnected + dropped_on_free`（600+8）、`conn_created == conn_open + refused_connect`、`conn_engine_freed == conn_created`、`conn_live=0` |
| 引用所有权 | `owned_open=600 owned_released=600 owned_dropped_on_free=0 owned_gone=0 owned_live=0` | 与 §5quinquies 同一条闭合等式；本轮没有宿主带引用死掉，所以 `dropped_on_free=0`（S-e 掉的是连接不是引用） |
| 引用计数 | `ref_take=703 ref_take_fail=0 ref_release=703 ref_destroy=600 pending_release=0 ref_bind_fail=0` | 只断 `pending_release=0` 与 `ref_bind_fail=0` |
| 实例 | `instance_create=103 instance_free=101 instance_create_fail=0 base_refused=0 instances_alive=2 script_refs_held=2 script_refs_destroyed=0` | 换装窗口增量 `instance_create`/`instance_free` 各 100（S-c），尾态 `script_refs_held == instances_alive` |
| 引擎侧 | `objects` 增量 `+2`、`nodes` 增量 `0`、`kotlin_orphans(200) == "orphans=200 stale=0"`、S-e 后发射体 `get_signal_connection_list` 回 0 条 | 节点数必须**恰好**回到基线；孤儿节点造拆不留下按 id 还能查到的残骸（`stale=0`） |
| 异常边界 | `boundary=0 boundary_sites=` | 600 轮里一次 Kotlin 异常都没有，闭合 §5quater 的"压力不产生新边界洞" |

`StableRef` 这一面在这里是**每实例一个 `ScriptInstanceData` 单元**：`_instance_create` 建、`siFree` 销（[binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt:1048](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt#L1048) 与 `:1491`），所以它的归零判据就是 `instance_create`/`instance_free` 成对 + `instances_alive` 回基线；类注册表那个 `StableRef`（`ClassRegistration.kt:165`/`:100`）是**每类一次、只在 shutdown 销**，不参与逐轮账本，别把它算进增量。

**2. `ref_take != ref_release` 不是判据，也不该是。** 本场两条计数恰好相等（703/703），但单场景手跑曾出现 `ref_release` 比 `ref_take` 多 3——差的正是 `_load` 交出来的**构造引用**：它不经 `reference()`（所以不计入 `ref_take`），却由 `deferRelease` 挂进待释放栈、在语言 `_frame` 归还时计一次 `release`（[RefCountBridge.kt:153-187](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/RefCountBridge.kt#L153)）。因此这一层的硬判据是 `pending_release=0`（栈真的排空）与 `ref_bind_fail=0`，而不是两条计数互等。

**3. 内存测量法（本节真正的方法产出）**：初版按"第二批增长的 RSS 应小于整场上界的一半"来断言，结果**测到了假泄漏**：`ROUNDS := 1000` 与 `:= 200` 两次跑，第二批都长出约 **2.8 MiB**——与轮数无关，说明涨的不是循环。改成只读 `probe_state()`（每次 `new()` 一个 `KotlinScript` 资源）和 `/bin/ps`（每次 fork）都不进窗口的干净测量：**S-f 的 400 轮窗口实测 `rss_kib=-272.0 static=0.0`**，即循环本身在 4.8-beta2 上连 KiB 级累积都没有（负值是分配器把空闲页还给系统）。S-g 保留整场宽松上界（`RSS_GROWTH_LIMIT_KIB=8192`、`STATIC_GROWTH_LIMIT=4 MiB`，实测 `static=60948 rss_kib=3920`），并在断言里明写"这个数含驱动流量"。**规矩：任何"内存稳定"的断言，窗口内不得有采样动作本身；采样动作要单独有上界。** 另有一条已经踩过的坑：待释放栈只由语言 `_frame` 排空，`await get_tree().process_frame` **一帧不够**（首跑就死在这里，`pending_release=2`），驱动用有界 8 帧轮询，排不空照样失败。

**边界（尚未证明的）**：`[未验证]` 长时间（数千轮以上、跨场景切换）的分配器碎片——本节只证明 600+100+200 规模的窗口内无累积，不证明"跑一天不涨"。`[未验证]` Release 构建与 iOS/Android 上的内存上界（本机全部数字来自 macOS debug/linkDebug 构建）。`[假设]` `-272 KiB` 是分配器归还而非测量噪声，理由是同一测量在多个轮数下都落在 ±1 MiB 内、且 `MEMORY_STATIC` 严格为 0；未做重复次数统计。#32 的那句话仍然成立且不在本节范围：**干净释放后正常退出，不等于"任意残留扩展对象都能安全退出"**——本节的 600 轮里扩展从不遗留对象。

## 5octies. 一条引用跨过线程：worker 线程取、主线程还，以及 siFree 兜底 `[已验证@M2-C 2026-11-02]`

**结论先行：`owned` 账本条目只认"哪个脚本实例名下"，不认"哪条线程动的"——取、还、被 `siFree` 收走这三步可以各自发生在不同线程，只要落笔时那把进程级锁还在。** 这条以前只是"账本允许"，现在有驱动：`scene/thread_ref.gd` + `scripts/thread_ref_store.kt`，四种组合各测一遍，每种都读引擎自己的答案（`RefCounted.get_reference_count`、经脚本转发的 `Godot.isAlive`）而不只是 Kotlin 返回的字符串。

| 用例 | 谁取 | 谁还 | 实测 |
|---|---|---|---|
| T-b 全程 worker | worker 线程 `instantiateRef` | 同一 worker 线程 `release()` | 40 轮，`Thread.is_main_thread()` 恒为 false；末轮 `"rounds=40 seed=39 born=1 owns=true died=1 alive=false"`（对象就在 worker 线程上死掉）；`owned_open=40 == owned_released=40`、`owned_live=0`、`ref_take==ref_release`、`OBJECT_COUNT` 回窗口基线 |
| T-c 主线程的对象，worker 取、主线程还 | worker 线程 `retainFor(owner)` | 主线程 `kotlin_return_all()` | 取完 `get_reference_count()==1+3`；归还后回到 `1`，`released=3 died_here=0` |
| T-d worker 取、**没人还** | worker 线程 `retainFor(owner2)` | 主线程 `siFree`（owner2 死亡） | GDScript 先放掉自己那条引用 → 对象**仍然活着**（`kotlin_alive(id)=true`，靠 worker 取的那 2 条）；`owner2 = null` 后 `owned_dropped_on_free` +2、`owned_live=0`、对象**恰好在这一刻**死 |
| T-e 主线程取、worker 还 | 主线程 `retainFor` | worker 线程 `kotlin_return_all()` | `count=2` → 归还后 `1`，`released=1 died_here=0`，`owned_live=0` |

尾态：`owned[owned_open=46 owned_released=44 owned_dropped_on_free=2 owned_gone=0 owned_live=0]`、`ref_take=48 ref_release=48 ref_destroy=41`、`pending_release=0`、`ref_bind_fail=0`、`boundary=0`、`instances_alive=1`、`script_refs_held == instances_alive`（`46 = 44 + 2`）。计数不进 `dev.py` 的期望错误表——这一场没有任何 ERROR 行。

**两条测量陷阱（都是踩出来的，不是推的）**：
- **`Callable.bind(对象)` 自己就是一条引用**。第一版 T-c 用 `WorkerThreadPool.add_task(_hold_many.bind(target, 3))`，引擎计数比预期多 1：池子持有那个 `Callable`，`Callable` 持有绑定的 `Variant`，而绑定引用的寿命由任务对象决定、`wait_for_task_completion()` 返回并不等于它已经落地。改成把对象放在驱动的成员变量里、任务体读成员、join 之后立刻置 null，引用数才变成可断言的整数。**规矩：跨线程传对象时，驱动的持有者必须是自己能定生死的那一个，不要用 bind。**
- **计数是每脚本实例一份**。T-d 的"取而不还"发生在第二个实例（owner2）名下，所以 `kotlin_totals()` 在见证实例上读到 `leaked=0` 是对的；驱动改为在 owner2 上读它自己的 totals（`leaked=2`），再在尾态用账本（`owned_dropped_on_free=2`）收口。`probe_state()` 是进程级的，`kotlin_*` 计数是实例级的——两者混在一条断言里就会假失败。

**边界（尚未证明的）**：`[未验证]` **并发**取还——四个用例都是"主线程 join、worker 干活"的串行交错，账本在 `BindingLock` 下确实安全，但没有驱动让主线程与 worker 同时改同一个 owner 的账。`[未验证]` 非主线程 `emit_signal` 直接落 Kotlin 闭包（§5sexies 同一条）。`[未验证]` 两个方向同时跨线程的引用环（A 在 worker 取 B、B 在另一条 worker 取 A）——§5quinquies 的环规则本身与线程无关，但没人并发跑过。`[假设]` worker 线程上 `unreference()` 返回 true 时立刻 `object_destroy` 是安全的，依据是本层只销毁**由这条线程自己创建**的资源（T-b），与 4.8 加载线程自删资源同形；跨线程销毁别人创建的对象没有测过。与 #32 的分界仍然成立：**这里每条引用都有主，所以能收口；"任意残留引用都能安全退出"依旧未证明。**

## 5novies. 容器作为边界类型：`List<Long>`/`Map<String, String>` 这一层的读、写与拒绝 `[已验证@A3 2026-11-02]`

**结论先行：四个拼写——`List<Long>`、`List<String>`、`Map<String, Long>`、`Map<String, String>`——现在都是脚本可以声明的参数与返回类型，读是快照、写是引擎自己的 `variant_duplicate`，元素集合只有四个标量；`List<Node2D>` 这类"容器里装对象"仍然是拒绝，因为引用计数元素的移交语义没设计（TODO A3 把这条留在原处）。** *〔本节"元素集合只有四个标量/容器装对象被拒"的判据已由 §5quinquiesdecies（2026-11-02）替换：对象元素现在被携带，`scalarValue` 也因此改名 `containerElement`。本场其余四条语义（快照、全有或全无、返回值不是调用方的）不变。〕* 驱动：`scene/array_probe.gd` + `scripts/array_store.kt`（10 个方法），`dev.py check` 的第 4c 个会话。

这一层不需要任何新的容器专用 proc，两侧都走 §5bis 已经点验过的普通 Variant 通路：

| 方向 | 用的 proc | 引擎侧依据（本地源码，非推测） |
|---|---|---|
| 读数组 | `variant_get_indexed(self, index, r_ret, r_valid, r_oob)` | `core/extension/gdextension_interface.cpp:440-448` 每次调用都 `memnew_placement(r_ret, Variant(...))`，**越界那次也一样**，只是内容是 NIL（`core/variant/variant_setget.cpp:1160-1175`）⇒ 4.8 不导出 `array_size`，遍历用 `r_oob` 收尾，且每次读必须先 destroy 复用的那只槽；`r_valid` 也要看，因为没有 indexed getter 的类型是 `valid=false, oob=false` |
| 读字典 | 键用 `variant_call(dict, "keys", nullptr, 0, …)`，值用 `variant_get_keyed` | `variant_call` 的实现在 :329-343——`p_argcount==0` 时那个参数循环一次不跑，所以 `p_args = NULL` 是合法输入；`get_keyed` 走 `:431-438` |
| 写容器 | `variant_construct` + `variant_call("append")` + `variant_set_keyed`（§5bis 那一套） | `array_set_typed`/`dictionary_set_typed` 设的是**元素类型**不是元素；`gdextension_array_operator_index` 明确拒绝长大（:1281-1287） |
| 交给引擎的返回槽 | `variant_duplicate(slot, r_ret, 0)` | `core/extension/gdextension_interface.cpp:503-506` = `memnew_placement(r_ret, Variant(self->duplicate(p_deep)))`；`Array` 是"写时复制 + 一个 `ArrayPrivate *_p`"（`core/variant/array.h:47-56`），所以浅拷贝就够，我们那只槽随后 destroy，元素内存从来没进过我们的所有权 |

实测（A-b..A-l，全部经 `store.call(...)` 走生成表，不经任何绑定内部 helper）：

| 用例 | 内容 | 实测 |
|---|---|---|
| A-b/A-c | 数组进、标量出；数组进、数组出 | `6 / 7 / 0`；`ARRAY_SCALED=[2, 4, 6]`；`input.append(99)` 之后答案仍是 `[2,4,6]`，`scaled.append(7)` 之后 `input == [1,2,3,99]` ⇒ 返回的 Array 与参数**不共享**；空数组原样回空 |
| A-d | 文本容器双向 + 容器与标量混排 | `ARRAY_UPPER=["ABLE", "BAKER"]`；`kotlin_join(["a","b","c"], "-") == "a-b-c"`；`kotlin_join([], "-") == ""` |
| A-e/A-f | 字典进、标量出；字典出 | `{"hp":30,"mp":12} → 42`、`{} → 0`、8 键 → 28；`ARRAY_TALLY={ "a": 3, "b": 2, "c": 1 }`（**按内容比，不按顺序**——`Dictionary` 是哈希表，键序是引擎的）；`ARRAY_PREFIX={ "k": "n_1", "j": "n_two" }`；给 `source` 加键之后 `renamed.size()==1` |
| A-g | 五个参数，其中一个的类型文本里带着分隔逗号 | `ARRAY_MIXED=name=hero items=3 total=6 words=2 letters=5 scores=2 score=42 flag=true` ⇒ 位置、类型、值三者都对 |
| A-h | 九次拒绝 | `err_invalid_argument` 增量 **9**、`container_fail` 增量 **4**（只有对象元素、嵌套数组、数组值、非文本键这四类"引擎交回的元素不在携带集合里"才抬 `container_fail`；`[1, "two"]` 与 `[1]→List<String>` 是**类型不符的合法元素**，只计 `err_invalid_argument`）；`rounds=` 不变 ⇒ 被拒的参数一次都没进方法体；`err_too_few` 不动 ⇒ 容器拒绝没被记成 arity 错误。**〔#44 后重测为增量 3：对象元素被携带了，`[Node2D]`→`List<Long>` 的拒因从"带不动"改成"元素规则不符"，只抬 `err_invalid_argument`；A-z 的总量随之 5→4，实测 `container_fail=4 obj_gone=0`。〕** |
| A-i | 发布给编辑器/`callv()` 的元数据 | `ARRAY_METHOD_SCALE` 的 `args[0].type == 28`（ARRAY）、`args[1].type == 2`（INT）、`return.type == 28`；`ARRAY_METHOD_MIXED` 五个参数名字依次 `items/name/words/scores/flag`，类型 `28/4/28/27/1` ⇒ 逗号没有撕坏参数表 |
| A-j | 读是快照不是别名 | 传 `[10,20,30]` 得 60，**随后 `watch.clear()`**，再从脚本自己的字段读回 `ARRAY_SNAPSHOT=… rounds=21 last_total=60 last_size=3`；再传空数组得 0 ⇒ 没有任何引擎数组被留在实例里 |
| A-k | 长数组无人为上界 | 64 个元素求和 `2016`，`kotlin_probe` 报 `64` |
| A-l | 800 次容器跨界只测内存 | `ARRAY_LOOP_ONLY=800 crossings rss_kib=-5184.0`（窗口前后各一次 `ps`，中间没有别的采样，规则来自 §5septies）；同一窗后 `container_fail` 仍是 4、`owned_live=0` ⇒ 健康的容器路径既不失败也不漏 |

尾态：`err_invalid_argument=9 container_fail=4 arg_reads=1838 boundary=0 pending_release=0 ref_bind_fail=0 instances_alive=0 script_refs_held=0 created=6 freed=6`，`owned` 全零（容器从不产生 `RefCounted` 元素），`conn` 全零。九行 `SCRIPT ERROR: Invalid type in function 'kotlin_\w+ \(via call\)'` 逐条进 `dev.py` 的期望错误表，不许整体忽略。

**三条写下来才知道的事实**：
- **拒绝的措辞是引擎的，不是我们的**。`modules/gdscript/gdscript_vm.cpp:138-143`：当 `expected == ARRAY`（或 `DICTIONARY`）而实参本身也是 Array/Dictionary 时，GDScript 只有"does not have the same element type as the expected typed array argument"这一句。我们发布的是**无类型** ARRAY，`[1, "two"]` 因此被描述成"类型化数组元素类型不符"。判据没坏（`err_invalid_argument`/`container_fail` 才是判据），但它说明**光靠引擎报错文本没法定位到 `.kt` 声明**——A4/#30 那条"诊断要指到 `.kt:line`"的需求又多一处证据。
- **参数切分必须按尖括号深度，类型查表前必须归一空白**。`Map<String, Long>` 的声明文本里就有那个逗号；`Map<String,Long>` 与 `Map<String, Long>` 在 Kotlin 里是同一个类型，而生成器的键是字符串。两条都是 `script-tables.gradle.kts` 里的 `splitParameters`/`canonicalType`，不是可选的美化。
- **一次拒绝会中断驱动当前函数，退出码却仍然是 0**。第一场跑 A-l 时我把 `{"a": 1}`（String→INT）传给了 `Map<String, String>` 参数，`_ready` 在第 190 行中止，Godot 干净退出、`ARRAY_RESULT` 缺失。验收如果只看退出码就是假绿——`run_scene(..., expected="ARRAY_RESULT failures=0")` 与 §5septies 的"缺结果即失败"这条规则在这里救了一次。

**边界（尚未证明的）**：~~`[未验证]` **容器里装对象**——`List<Node2D>`、`Map<String, RefCounted>` 在生成器与 `scalarValue` 两处都是拒绝，引用计数元素的"谁持有、谁归还"语义与 §5quinquies 的账本还没对接，这条留在 TODO A3 原文里~~ **〔已补，§5quinquiesdecies 2026-11-02：六种对象容器拼法双向实测，移交是"每元素恰好一条引擎引用、归容器"，死对象在两个方向都成为可归因的拒绝（`obj_gone`）〕**；`[未验证]` `List<Double>`/`List<Boolean>` 未接（读侧 `CValue.Decimal/Flag` 已经能出，只差拼写与严格 cast）；`[未验证]` 属性/Inspector 通道不承载容器（`propValueClass = null`，`@Export …: List<Long>` 由 `parseProperty` 明确拒绝并指向 task #21）；`[未验证]` 信号参数声明容器目前只影响发布出去的元数据，`emitSignal` 的类型化发射仍是一个 Long（§5sexies）；`[假设]` `Dictionary.keys()` 的返回永远是无类型 ARRAY——四个用例里引擎都这么答，但没在 4.8 源码里找到"键数组不会是类型化数组"的硬约束。与 #32 的分界不变：**容器跨界不产生引用，所以这场没有引用可收口**；"任意残留扩展对象都能安全退出"仍未证明。

## 5decies. 残留对象退出实测：谁留下的、引擎报什么、绑定为什么不再清账 `[已验证@#32 2026-11-02]`

**结论先行：六种残留全部以退出码 0、`boundary=0`、无崩溃走完关闭流程；但"能安全退出"不等于"没有代价"，也不等于"以前的退出快照说的是真话"。** 驱动 `scene/leak_probe.gd` + `scripts/leak_store.kt` 用 `GODOT_KOTLIN_LEAK` 一次造一种残留，每种一个独立进程（一种形状崩掉不能被别的形状的成功退出掩盖）。case 的分界就是 GPT 那条要求：**用户遗留的对象**与**扩展拥有的残留**是两件事。

| case | 留下什么 | 引擎退出报告 | 本层退出快照 |
|---|---|---|---|
| `none` 控制 | 什么都没留（每个动作都做反动作） | 无 | `instances_alive=0 script_refs_held=0 owned_live=0 conn_live=0 created=5 freed=5` |
| `plain` | GDScript 自己 `Node2D.new()`，不入树不 `free()`——绑定从未碰过它 | `WARNING: 1 ObjectDB instance was leaked at exit`、`WARNING: 1 RID of type "CanvasItem" was leaked` | **与 `none` 一字不差** |
| `kotlin` | 节点由 `Godot.instantiate2D("Sprite2D")` 造出，谁都没放 | 同上（1 instance + 1 RID） | 同样与 `none` 相同（借用句柄不进任何账） |
| `instance` | 脚本实例的主人被 `remove_child` 后不 `free` ⇒ **`siFree` 永远不会来** | 2 instance + 1 RID + **`ERROR: 1 resources still in use at exit`** | `instances_alive=1 script_refs_held=1 instance_free=0 created=5 freed=4` |
| `reference` | 上一行再加一条 `instantiateRef` 取的引用，不归还 | 3 instance + 1 RID + 1 resource | `owned[owned_open=1 owned_released=0 owned_dropped_on_free=0 owned_live=1]` |
| `closure` | 上一行再留一条连着且发射过一次的闭包，不断开 | 2 instance + 1 RID + 1 resource | `conn[conn_created=1 conn_open=1 conn_live=1 conn_calls=1 conn_engine_freed=0]` |

**为什么之后没人再调用我们**（这是"安全退出"的机制根据，三条都是源码事实）：`ObjectDB::cleanup` 只计数和告警，**从不删除**残留实例（[object.cpp:2605-2642](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L2605-L2642)，`:2611-2613` 的注释自己说明理由——语言已经结束，不能经脚本虚方法调进去；`--verbose` 的明细走 `ClassDB::get_method("Node","get_path")` 这种原生 MethodBind）；`ResourceCache::clear` 只 `resources.clear()`（[resource.cpp:814-827](file:///Users/brian/projects/MMORPG/godot/core/io/resource.cpp#L814-L827)）；关闭顺序是 `delete_main_loop`（[main.cpp:5306](file:///Users/brian/projects/MMORPG/godot/main/main.cpp#L5306)，树上的节点在这里才释放，所以**在树上的主人不叫泄漏**）→ `ScriptServer::finish_languages`（:5317）→ 我们的 `deinitialize`（:5343）。`instance` 一族的 `instance_free=0` 与 `call=9/11/13` 在尾态与退出快照两次读取之间不动，就是这条顺序的现场证据。

**四条实测才知道的东西**：
- **`instanceStates.clear()` 是本次唯一被撤掉的"自我安慰"**。旧注释写"The nodes are gone with the scene"，前提是**残留节点也随场景消失**，`plain`/`instance` 两行证明它不成立。清账把 `instances_alive` 抹成 0，正好是"靠测试驱动的严格清理掩盖产品退出问题"的那类代码；现在账本保留，退出快照直接印出 `instances_alive=1 owned_live=1 conn_live=1`。安全性不依赖这个 clear：`siFree` 里 `data.asStableRef` 解出的 `StableRef` **没有被 dispose**（dispose 只发生在 `siFree`），K/N 的 StableRef 会把引用对象 pin 住，所以引擎那个 `ScriptInstance` 指针指向的是活内存而不是悬垂指针——**这点是被"退出快照之后进程不再进我们代码"这条顺序保护的，不是被清账保护的**。
- **`Performance.OBJECT_COUNT` 不能当残留判据**。第一个 `process_frame` 无条件 +2（实测 1530→1532，其后六帧不动），而窗口里 `free` 掉一个窗口开始时就在的节点会读成 −1；六个 case 的净增量（−1/0/0/0/1/0）与引擎绝对报告（0/1/1/2/3/2）之间的这种差，说明逐帧监视器含引擎自己的流量。判据改用两条绝对量：**引擎退出报告**（`dev.py` 的 `LEAK_RESIDUE` 逐条核数，`none` 必须一条都没有）+ **本层账本**。
- **绑定看不见用户遗留对象**：`plain` 与 `none` 的本层尾态一字不差。这就是"区分扩展拥有的对象和用户遗留对象"的可操作定义——不是话术，是两张账本对照得出来的。
- **漏一个 CanvasItem 还漏一个渲染 RID**（`renderer_canvas_cull.cpp:2733`）。对长时运行的客户端和移动端这是有实义的代价，不只是"一条 WARNING"。

**与 §5quinquies/§5octies 的分界**：那两节证明的是"**每条引用都有主 ⇒ `siFree` 能收口**"；本节证明的是**它的否命题**——主人不被释放时 `siFree` 不来，账本于是诚实显示未收口的引用，进程仍然安全退出。A5 的规则没有被削弱，它的前提（"每条持有的引用都属主明确"）第一次被从反面试了一遍。

**边界（尚未证明的）**：`[未验证]` 存在一条**用户代码可达**的路径，让某个挂着本绑定脚本实例的对象在 `deinitialize`（main.cpp:5343）之后才被销毁——本轮构造不出来（引擎不删残留对象，`--quit-after` 之前的 `delete_main_loop` 早于关闭语言），但"构造不出来"不等于"不存在"，编辑器路径与 `--export` 路径没跑过这一条；`[未验证]` 泄漏实例上的 `script_methods`/属性列表在退出后被别处读取（例如 `--verbose` 明细扩展成经脚本取值）；`[未验证]` 数千次遗忘累积下来的 K/N 堆增长（本层只测了六种**一次**的形状）；`[未验证]` Release 构建与移动端（本节的六个进程都是 macOS debugShared）。**"当前干净释放后正常退出，不等于已经证明'任意残留扩展对象都能安全退出'"这句仍然保留**，但它的含义变窄了：现在实测的是六种形状都安全，未知的是**第七种形状**与**上面四条路径**，不再是"完全没测过"。

## 5undecies. 容器元素补齐 DOUBLE 与 BOOL：元素规则就是标量参数规则 [已验证@2026-11-02]

**结论先行**：八个拼写进得了方法边界，四个标量各一个 list、各一个 map 值类型。*〔本场当时的集合是八个；#44（§5quinquiesdecies，2026-11-02）把三种对象类也接进容器，现共十四条拼写。〕*新增的只有 `doubleListArg`/`booleanListArg`/`doubleMapArg`/`booleanMapArg` 四个解析器和四个写回器，读侧一行没动——`scalarValue` 早就认得 `CValue.Decimal`/`CValue.Flag`，缺的只是拼写表和严格 cast。

| 声明 | 接受的元素 | 拒绝的元素 | 对应标量参数规则 |
| --- | --- | --- | --- |
| `List<Long>` | INT | FLOAT、BOOL、STRING、对象、嵌套 | `longArg` 只认 INT |
| `List<Double>` | FLOAT、INT（加宽） | BOOL、STRING、对象、嵌套 | `doubleArg` 的 §0.4 第 7 条受控转换 |
| `List<Boolean>` | BOOL | INT（含 `0`/`1`）、STRING、对象、嵌套 | `boolArg` 只认 BOOL |
| `List<String>` | STRING、STRING_NAME | INT、FLOAT、BOOL、对象、嵌套 | `stringArg` 的宽容文本规则 |

`Map<String, …>` 四种用同一张值规则表，键仍只认文本；整数键在**walk 里**就被拒，所以它抬 `container_fail`，而值类型不符在**解析器里**被拒，只抬 `err_invalid_argument`——这两个计数器分开地点的用途，这一场又用上了四次。

**三条只有跑起来才知道的**：
- **加宽是单向的，且代价是可测的**。`List<Double>` 吃 INT，`List<Long>` 不吃 FLOAT（`kotlin_sum([1.5])` 拒）。INT→DOUBLE 到 2^53 以上会丢精度，实测 `kotlin_dsum([9007199254740993])` 答 `9007199254740992.0`。属性通道有 `PROPERTY_HINT_RANGE` 和"精度损失即拒"的规矩（§0.4 第 7 条），方法参数**没有任何 range 可校验**，所以这里选择"照标量参数的规则加宽、把丢掉的位断言下来"，而不是临时造一条只有数组才有的严格规则——一条只在容器上成立的转换规则会让 `Double` 参数和 `List<Double>` 元素变成两种语言。
- **BOOL 严格不是保守，是"不替 GDScript 做真值判断"**。`[1]` 与 `["true"]` 都拒，和 `boolArg` 对齐；接受 `0` 意味着边界自己发明一套 truthiness，而 4.8 的 `Variant::operator bool` 与各类型转换表都不是这条边界的所有物。
- **用例自己的成功调用会污染用例自己的基线**。A-m 第一版假失败：`rounds` 基线取在 case 开头，而 case 前半段的 `kotlin_dsum`/`kotlin_dscale` 成功调用各抬一次 `rounds`，于是"拒绝不执行方法体"变成"拒绝执行了方法体"。规矩：**计数器基线取在成功调用与拒绝之间**，A-h 一开始就是对的只因它整个 case 只有拒绝。这一条对以后所有"用同一个字段做前后差分"的用例都成立。

**实测尾态**（macOS debug，`ARRAY_RESULT failures=0`、退出码 0）：逐用例拒绝增量 A-m `3/0`、A-n `2/0`、A-o `3/1`、A-p `2/0`；整场总数 `err_invalid_argument=19`、`container_fail=5`（A-z 断言总数，用例少跑即露）；`arg_reads=1874`、`boundary=0`、`instances_alive=0`、`script_refs_held=0`、`pending_release=0`、快照 `last_total=2 last_size=3` 在源数组清空后不变。三个非 macOS 编译目标同时通过。

**边界（尚未证明的）**：`[未验证]` ~~容器装引用计数对象（`List<Node2D>`、`Map<String, RefCounted>`）仍是生成器与运行时两处拒绝，移交语义没设计和 §5quinquies 的账本对接~~ **〔已补，§5quinquiesdecies〕**；`[未验证]` 容器作为 `@Export` 属性（`propValueClass = null`，属性通道不承载容器）；`[未验证]` 浮点元素的**累积**误差（本场每个值都是 dyadic 有理数，故意不让 epsilon 进入判据；`0.1+0.2` 这类值仍会按 IEEE 相加，但没有用例声称它等于 `0.3`）；`[未验证]` Release 构建与移动端跑 A-m..A-q（iOS 模拟器 check 跑的是既有场景集）。与 §5novies 的分界不变：那一节立的是容器的四条语义，本节只是把元素集合补满，没有改读法、写法或所有权。

## 5duodecies. `Callable` 作为边界类型：16 字节的引擎对象、随 real_t 变的 Variant 槽、三种生命期 [已验证@A3/#42 2026-11-02]

**结论先行：把 `Callable` 送过边界要同时解决三件事，其中两件是这次现形、现修的。** 一、`Callable` 是 16 字节而不是一个指针——第一版按 `void*` 分配槽，`callable_custom_create2` 往 8 字节里写了 16 字节，是堆溢出。二、`Variant` 的字节数随 `real_t` 变，而本层所有 scratch 槽写死 32 字节，这只在单精度引擎上成立；现在向引擎要尺寸、双精度构建直接不注册语言。三、入方向的 `Callable` 参数是**指向调用方参数数组的裸指针**，它属于那一次调用，不属于那张全局表——逐帧记账之前，嵌套调用会把外层还活着的 borrow 一起清掉（M 用例反证过）。

| 形态 | 谁持有 | 何时失效 | 代码 | 实测 |
|---|---|---|---|---|
| **borrow（入参）** | 调用方的 Variant，本层只存地址 | 那一次 `siCall` 结束（`ScriptCallFrame.borrowIds` → `CallableBridge.endCall(ids)`） | `KotlinScriptMethods.kt` `callableArg`/`endCall`、`CallableBridge.kt:261-269,373-390` | B/C 当场调通（GDScript 侧计数 `fires=1 total=7`、lambda 也 1 次）；E 存字段不过期→`valid=false called=false`、`cb_stale=1`；M 嵌套调用后仍 `valid=true second=true` |
| **retained（留用）** | 本层的 `VariantSlot.permanent()`（`nativeHeap`），记在**请求方实例**名下 | `release()` 或宿主 `siFree`（`releaseIncoming`） | `CallableBridge.kt:281-309,391-401` | F 跨一帧 `called=true`、GDScript `total=10`；G 释放后同一包装器 `again=false`；K 证明"目标对象死了但拷贝仍注册且 `is_valid()` 假"——`cb_held_drops` 留在 1、`cb_held_live` 仍是 1，因为这张副本归 `store` 不归 `host` |
| **handout（发还）** | 我们造的 `CallableCustom`，出生引用在自己槽里 | `release()` 或宿主 `siFree`（`releaseOwner`）；**GDScript 的副本按引用自活** | `makeHandout`/`handoutSource`/`returnCallable`、`Node.kt` `Godot.makeCallable` | H `typeof==TYPE_CALLABLE`、`str=="<CallableCustom>"`、`get_object_id()==store.get_instance_id()`、跨帧两次调用命中闭包；I GDScript 把它 `connect` 到**另一个对象**的信号并发射成功；J `first==second`、`first!=other`；K 宿主死后 `is_valid()=false`，GDScript 直接调用被**引擎**拒（`conn_miss=0`，压根没进 `dispatch`） |

**这一层的引擎事实，逐条读源码**（都已落在注释里）：
- `Callable` = `alignas(8) StringName method` + `union {uint64_t object; CallableCustom *custom}`，**16 字节**（[core/variant/callable.h:46-53](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.h#L46)），`callable_custom_create2` 就地放置构造它（[gdextension_interface.cpp:1617-1619](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1617)）。所以槽是 `CALLABLE_WORDS=2`，并且**回读** `slot[1] != null` 才算建成（`conn_slot_bad`）——第一版就是没回读，症状是高 8 字节（那个 `CallableCustom*`）靠借来的内存活着。
- 交回给 GDScript 用的是 `variant_get_ptr_from_type_constructor(CALLABLE)`，即 `memnew_placement(r, Variant(*(Callable*)p))`（[core/variant/variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)）——引擎自己的拷贝，**会取引用**；这就是"我们还掉出生引用之后，GDScript 手里那个仍然能用"的机制。
- `Callable::callp` 对 custom 先问 `is_valid()`，假则 `CALL_ERROR_INSTANCE_IS_NULL` 且**不调** `custom->call`（[core/variant/callable.cpp:51-58](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L51)）⇒ 死宿主的手发 callable 由引擎挡住，`conn_miss`/`conn_calls` 都不动。`Callable::operator==` 对两个 custom 用 `default_compare_equal` 比 `call_func`+`userdata`（[:263-287](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L263) + [gdextension_interface.cpp:65-73](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L65)）⇒ J 的相等/不相等是引擎规则；`get_as_text()` 没有 `to_string_func` 时固定 `<CallableCustom>`（[同文件:110-119](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L110)），`get_object()` 回 `info.object_id`（[:143-145](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L143)）。
- **`Variant` 尺寸随 `real_t`**：引擎注释写"real_t 为 float 时 24 字节，double 时 40"（[core/variant/variant.h:163-167](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L163)）。原先那句"`extension_api.json` 的 `builtin_class_sizes` 说明所有 64 位配置都是 24"是**错的**：那个数组按配置逐个列，double 配置报 40。`VARIANT_LONGS=4`=32 字节只在单精度下成立。
- **尺寸见证的问法与时点**：`Variant`、`Callable`、`Vector2` 都不是 `GDREGISTER_NATIVE_STRUCT` 名，问它们一律答 0 并打一条 `!native_structs.has` 错误——第一次尝试正是在这里把 0 读成"尺寸是 0"。可用的名字里 `CaretInfo` 含两个 `Rect2`，随 `real_t` 在 40/72 之间翻（[servers/register_server_types.cpp:167](file:///Users/brian/projects/MMORPG/godot/servers/register_server_types.cpp#L167)），而 `ObjectID` 恒 8。**时点必须在 SCENE 级 initialize**：库打开早于 `register_server_types()`（[main.cpp:755](file:///Users/brian/projects/MMORPG/godot/main/main.cpp#L755) vs `INITIALIZATION_LEVEL_SERVERS` 的 :760、SCENE 的 :793），entry 函数里问什么都还没有。实测本机 `abi witness: ObjectID=8 CaretInfo=40 variant=24 slot=32 real_t=float`；若算出 `variant > slot`（双精度构建）就**不注册 Kotlin**，因为每一个槽都短 8 字节，那是静默堆破坏而不是可读的失败。

**只有跑起来才知道的四条**：
- **`Object::disconnect` 在 4.8-beta2 返回 void**（[core/object/object.h:794](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L794)，`connect` 仍返回 `Error`）⇒ 驱动里 `actor.disconnect(...) == OK` 是**解析期错误**（"Cannot get return value of call to disconnect() because it returns void"），判据只能换成 `get_signal_connection_list(...)` 计数——本来那也是更强的判据。
- **`host.kotlin_noop` 拿不到 callable**：索引访问走 `Object::get`，而本层属性通道只答 `@Export`，方法名读回来是 `Invalid access to property or key 'kotlin_noop'`。可用写法是显式 `Callable(host, "kotlin_noop")`——它经 `has_method`，即 Kotlin 表。**这是一条待补缺口**（`siGet` 在属性未命中且方法表命中时回 `Callable(owner, name)`），不是驱动该绕过去的细节：C# 那边 `Callable` 由静态类型给出，Kotlin 用户现在只能显式构造。
- **引擎打印的参数下标含 bound 参数**：`store.call("kotlin_fire", 123, 1)` 报的是 "Cannot convert argument **2** from int to Callable"，而我们写的 `CallError.argument = 0` 是对的——`Object.call` 把方法名绑成了第 0 个参数（[gdscript_vm.cpp:147-152](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L147) 的 `_get_callable_call_error` 路径）。**报错文本不可当判据**（§5novies 那条规则在这里再成立一次），断言只看计数器。
- **GDScript 的运行时错误中止的是"当前这一帧"**，不是整个驱动：D 和 K 的两次故意拒绝必须各自包进独立函数（`_fire_wrong_type`/`_call_dead`），直接写在 `_ready` 里会砍掉后面所有用例、只留下一个看起来像通过的短日志。array_probe 的 `_call1/_call2` 早就用同一手法，这次是第二次为它付学费。

**账本**（`CallableBridge.stateUnderLock()` 新增 `conn_handouts / conn_handout_drops / conn_handout_live / conn_slot_bad` 与 `cb_held / cb_held_drops / cb_hold_fail / cb_held_live / cb_borrowed / cb_invoke / cb_invoke_fail / cb_stale`）：`conn_created` 统计**所有** custom callable（连接 + 手发，`free_func` 分不开它们），`conn_handouts` 是分解项，三条不变式在手发方向变成
`created == disconnected + dropped_on_free + handout_drops`、`created == engine_freed`、`live == handout_live == 0`；入方向是我们自己的内存，只跟自己平：`cb_held == cb_held_drops`。实测尾态（`CALLABLE_RESULT failures=0`、退出码 0）：
`conn[conn_created=4 conn_open=0 conn_disconnected=0 conn_dropped_on_free=0 conn_live=0 conn_calls=3 conn_miss=0 conn_bad_arg=0 conn_engine_freed=4 conn_bind_fail=0 conn_handouts=4 conn_handout_drops=4 conn_handout_live=0 conn_slot_bad=0 cb_held=2 cb_held_drops=2 cb_hold_fail=0 cb_held_live=0 cb_borrowed=8 cb_invoke=7 cb_invoke_fail=1 cb_stale=2]`，另有 `err_invalid_argument=1`（只有 D 那一次）、`boundary=0`、`instances_alive=0`、`created=18 freed=18`。回归会话数 42→43，全套 `dev.py check` 与三个非 macOS 编译目标同时通过。

**边界（尚未证明的）**：`[未验证]` 多参数与零参数 callable（还是那条 1 个 `Long` 的类型化限制）；`[未验证]` callable 作为 `@Export` 属性、作为容器元素（`List<Callable>` 进不了生成器）、`Callable` 与 `StringName` 作为返回类型仍缺；`[未验证]` 手发 callable 交给**另一条线程**或跨 `Resource` 序列化后的行为；`[未验证]` 双精度引擎上"拒绝注册"这条路径本身——本机只有 float 构建，那个分支是被读出来的而不是被跑出来的；`[未验证]` Release 与 iOS 模拟器跑 `callable_probe`（`ios_simulator.py check` 用既有场景集）。`[假设]` `hold()` 拷进来的 CALLABLE Variant 里若含 bound arguments（`bind()`），引用规则与 `variant_from_type` 那条一致——没有用例专门断言 bound 参数的生命周期。


## 5terdecies. 信号发射的 arity 与类型：引擎不核对，所以只有声明处能核对 [已验证@A3/#43 2026-11-02]

**结论先行：`emit_signal` 是一条 vararg MethodBind，4.8-beta2 的发射路径从头到尾不看信号声明。** `Object::emit_signalp`（[core/object/object.cpp:1256-1340](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1256)）只做三件事：查 `signal_map`、把连接槽快照到栈上、把**发射者自己的** `p_args/p_argcount` 原样交给每条连接（`args = p_args; argc = p_argcount;`）。既没有 arity 断言，也没有类型断言——GDScript 里 `emit_signal("x", 1, 2, 3, 4, 5)` 对一个只声明了一个参数的信号照样跑下去，出错的是被叫到的那个 callable。所以本层把校验放在**唯一还持有声明信息的地方**：`emitSignal(::damaged, ...)` 收的是 `@Signal` 声明本身的引用，泛型重载是 `KFunction0..KFunction4`，arity 和每个参数类型在 Kotlin 编译期就成了类型错误；生成器再往前挡一步（超过四个参数、或声明了容器/`Callable` 参数）在**声明行**给出人话，而不是让用户面对一条 `overload resolution candidate` 之类的编译噪声。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| 发射不校验 arity/类型，参数数组归发射帧所有 | [object.cpp:1320-1340](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1320) | 参数必须是**快照**：每个参数写进自己的 Variant（`SArg.build`），处理方拿到的是引擎那份拷贝；绑定点没有任何"借来的指针"需要 `endCall` 式的收尾，这与 §5novies 容器读为快照是同一理由 |
| `SignalData` 只在第一次 `connect` 时建立；`emit_signalp` 查不到它就 `return ERR_UNAVAILABLE`，声明过的信号也一样（且**不打印**） | [object.cpp:1274-1281](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1274)、[object.cpp:1600-1616](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1600) | "没人听"和"没这个信号"在引擎是**同一个返回码**，只有声明表能分开：账本因此是 `sig_emits`（被收到的）/`sig_emit_quiet`（声明了但没连接）/`sig_emit_refused`（写不出参数）三格，而不是成功/失败两格 |
| `emit_signal` 的 MethodBind 只声明了 `signal` 一个必填参数，vararg 走 Variant 路径 | §5bis 的 `ptrcall` 规则（`get_argument_count()` 精确读取，默认值只在 Variant 路径补） | 发射只能走 `method_bind_call`，参数个数是 `1 + arity`；旧的 1 个 Long 版本恰好也满足，所以这条限制此前看不见 |
| `Variant(Object)` 对引用计数主人跑 `init_ref()`，对普通 `Object` 只存指针 | [core/variant/variant.cpp:2540-2547](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2540) | 对象参数发出去之后**引用由引擎的拷贝自己平衡**，本层既不取也不还；`RefCounted` 参数因此可以走同一条 `SArg.Object`，不需要 §5octies 的账本 |

**只有跑起来才知道的两条**：
- **监听方若把引用计数参数存进自己的变量，就把引用留下了**——F 组第一版在 GDScript 处理函数里 `last_resource = resource`，测到 `before=1 after=2`，看起来像"发射泄漏了一条引用"，实际是测试自己钉住了对象。判据改成只记 `get_instance_id()` 与处理期间的计数后为 `before=1 inside=3 after=1`。**测生命周期时，测试自身必须不留引用**（与 §5novies "报错文本不可当判据"同一条纪律的另一面）。
- **`emitSignal` 挂在 `GodotScript` 而不是 `Node`**：`emit_signalp` 是 `Object` 的方法，`NodeAccess.emitSignal` 里的对象取回也不再 cast 成 `Node`。挂在 `Resource` 上的脚本（`: GodotScript()`，§5decies 已支持其所有权）于是同样能声明与发射；本场的驱动主人是 `Node`（非 Node2D），`Resource` 主人发射**尚未实测**。

**账本**：`probe_state()` 新增 `sig_emits / sig_emit_refused / sig_emit_quiet`（§5bis 的 `count()` 漏斗，进程级）。驱动 `scene/signal_probe.gd` A–I 实测（`SIGNAL_RESULT failures=0`、退出码 0、无意外 ERROR）：0 元、2 元、4 元混合类型（`types=[2, 4, 1, 3]` = INT/STRING/BOOL/FLOAT，声明顺序即交付顺序）、`Node2D` 对象参数（`id=28168947194 seen=28168947194`）、`RefCounted` 参数（上面那组计数）、无人监听（`sig_emits` 不动、`sig_emit_quiet=1`、监听方一次不跑）、已 `free()` 的对象参数（脚本内 `try` 拿到拒绝、返回 `refused`、`sig_emit_refused=1`、`boundary=0`——异常没越过边界，因为用户代码自己 catch 了；若不 catch 就是 §5quater 那条"方法答无此方法"的路径）。尾态 `sig_emits=5 sig_emit_quiet=1 sig_emit_refused=1`，`conn_created=0 conn_open=0 owned_open=0`（发射通道不建 callable、不留引用），`instances_alive=1`。回归会话数 43→44，部署哈希 `acd5d84cceae04e6`。

**边界（尚未证明的）**：`[未验证]` "声明表判 false"那一支（发一个本机脚本没声明的信号）在类型化 API 下不可达——`::name` 引用必须由声明给出，所以 `refused(name, "no script on this node declares it")` 这条分支目前只是读到、没跑到；要驱动它需要一个按名字发射的入口，而那正是本层刻意不给的形状。`[未验证]` `Resource` 主人发射信号；`[未验证]` 5 参数信号（生成器拒绝，但没有用例证明拒绝消息在真实文件上足够定位）；`[未验证]` 对象参数在**发射与监听之间**死亡（同一帧内不可能，跨帧要等 43b 的闭包侧）；`[未验证]` Release 与移动端；`[未验证]` `SArg.Decimal` 在 `real_t=float` 引擎上的精度损失（方法参数侧 §5sexies 已记过"固定快照的 float32 精度"，信号参数没有 range 提示也没有用例）。

## 5quaterdecies. 闭包接收任意 arity 的发射：这一侧没有声明可查，所以判据只能长在 getter 上 [已验证@A3/#43 第二半 2026-11-02]

**结论先行：接收侧的校验位置和发射侧相反，而且更窄。** §5terdecies 那一半能把自己校验干净，是因为 `emitSignal(::damaged, …)` 手里握着**声明本身**；连接（closure ↔ signal）这一侧什么都没有——连接是按**字符串**建立的，值得连的信号还多半是 GDScript 或引擎声明的（`Timer.timeout()` 零参数、`Area2D.body_entered(Node)` 一个对象参数，Kotlin 侧没有它们的 `@Signal`）。而引擎照样不核对：`Object::emit_signalp` 把发射者的 `p_args/p_argcount` 原样交给连接的可调用物，只有等被叫到的那个 callable 自己报，才在 [core/object/object.cpp:1384](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1384) 打一条 `Error calling from signal 'gd_tricky' to callable: ... Method not found.`（本场实测到这条，见下面 F 组）。所以本层把接收侧的判据放在**唯一还认得类型的地方**：处理方请求的那个 getter。`SignalArgs`（`binding/src/nativeMain/kotlin/godot/scripting/SignalArgs.kt`）是它的公开形状——`size()`/`kind(i)`/`isNil(i)` 永不失败，`long(i)`/`double(i)`/`boolean(i)`/`string(i)`/`node(i)`/`node2D(i)`/`refCounted(i)` 只在形状不对时 `error(...)`，并先计 `sig_arg_refused`。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| `emit_signalp` 不核对 arity/类型，错误只在被叫到的 callable 报回来 | [object.cpp:1256-1340](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1256)、报错点 :1384 | 接收侧的校验只能是**按需求值**：本层拿到一条 emission 时并不知道"处理方想要几个什么"，只有它调 `long(0)` 那一刻才知道要的是 INT |
| `CallableCustomExtension::call` 把发射帧的 `p_args`/`p_argcount` 直接交给扩展，且**它的 `GDExtensionCallError` 是未初始化的**（§5sexies 已实测） | [gdextension_interface.cpp:166-174](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L166) | 参数数组归**发射帧**所有 ⇒ 接收侧必须先快照再用：`readSignalArguments` 逐个 `variantToTypeConstructor` 读出成 `SArg`，处理方拿到的是这份拷贝，`returnSlot` 一律不写（`Unit` 返回没东西可写，引擎给的是活 NIL，script_language_extension.h:950）。**`[就地更正@#45]`**："快照"覆盖除 `Callable` 外的所有形状——CALLABLE 参数带不动，只能记成随处理帧作废的票据（§5sexiesdecies） |
| 连接的可调用物就是 §5sexies 那只 `CallableCustom`：`connect` 前引擎先问 `is_valid_func`，`_emit_signal` 跳过 `is_valid()==false` 的连接且不打印 | [object.cpp:1596](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1596)、[object.cpp:1328](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1328) | 接收通道与发射通道共用一套注册表 ⇒ 多参数**没有**引入新的生命期：所有权、`siFree` 先 `disconnect`、过期 id 答 `INVALID_METHOD` 全按 §5sexies 走，本场只需断言 `conn_*` 与 `cb_*` 的账没被新通道搅动 |
| 对象参数在 Variant 里是 `ObjData`（`obj` + `id`）。**更正（2026-11-02，读源码 + `object_list_probe` 实测）**：4.8-beta2 **不会**在主人死亡时把 `obj` 清掉，也没有任何登记表能通知到那些 Variant，所以指针是**悬垂的**，拿它问 id 是一次 use-after-free 读 | [`core/variant/variant.cpp:1395,1445-1451`](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1395)（`_clear_internal` 的 OBJECT 支只是"镜像" `ObjData::unref`，本身还要解引用）、`grep -rn InstanceVariant core/object/` 为空 | `node(i)`/`refCounted(i)` 拿到的是**实例 ID**，且只能从 `variant_get_object_instance_id` 拿（它是唯一不解引用的访问器，见 §5quinquiesdecies），再按 §5quinquies 那条实测过的通路判活（`is_instance_valid(<整数ID>)` 不可信，只能用 `ObjectDB::get_instance`，即 `Godot.isAlive`），绝不解引用引擎给的指针。**本行原先的"引擎把指针清掉"是错的**，那条纪律（不解引用）本来就对，理由要说对才立得住 |

**三条规矩是这场测出来的，不是设计时想出来的**：
- **`sig_reads` 只数引擎交付的参数**，因此它同时是"这条通道被走了几次"的探针，且**两处不该涨**：① 走不通/读不出的形状（`Vector2`，以及 walk 失败的 ARRAY）在 `SArg.Unsupported` 处不计——`[就地更正@#45]` 本场第一版写的是"ARRAY 参数不计"，因为那时 ARRAY 整体读不出（F 组差值 0）；#45 之后 `[1,2,3]` 是能读的，F 组差值变 **1**，只有 walk 失败的数组才继续不计（§5sexiesdecies 的 Q/R 组各计 0）；② Kotlin 侧自己发起的 `Godot.callConnectionArgs(id, …)` 不碰引擎数组（`callValues → dispatchValues` 直接进守卫后的分发），J 组实测差值 0。**但**一只 handout 被 GDScript 用 `Callable.call(...)` 直接调用**会**涨，因为它走的就是同一个 `callableCall` 入口——I 组 `given.call(3,"x")` 贡献 2 次读。
- **legacy `(Long) -> Unit` 的门保持原位**，不是历史包袱：`callableCall` 先查 `isLegacy(id)`，收到 0 个参数或非 INT 的第 0 个参数时在**进入闭包前**答 `INVALID_ARGUMENT`（`expected=INT`）并计 `conn_bad_arg`。这条正是 `closure_probe` 案例 G1 一直在断言的东西；若把它接到新通道上，"零参数发射"会变成一次在边界内 raise 的 `long(0)`，症状从"引擎拒绝"变成"Kotlin 异常"。**代价是明说的**：对 legacy 连接发两个参数，处理方只拿到第一个（G 组实测 `legacy_hits=1 legacy_total=12`，第二个 `"ignored"` 看不见）——这是旧通道的既定形状，本层选择在文档里写清而不是偷偷兼容。
- **接收侧不写发射侧的账**：K 组断言整场 `sig_emits`/`sig_emit_quiet`/`sig_emit_refused` 全程为 0（这三个格子属于 §5terdecies 的发射通道），接收侧只有 `sig_reads`/`sig_arg_refused`。混在一起的话，一次 GDScript→Kotlin 的发射会被读成"Kotlin 发了一次信号"。

**驱动** `binding/src/scripts/kotlin/signal_args_store.kt` + `scene/signal_args_probe.gd`（A–K，11 组）实测（`ARGS_RESULT failures=0`、退出码 0）：零参数 `hits=1 size=0`（旧通道此前**根本做不到**——会被当成缺 INT 而拒绝，定时器/鼠标进入类信号到不了 Kotlin 闭包）；二元 `kinds=INT|STRING values=20|seven`；四元 `kinds=INT|BOOL|FLOAT|STRING values=7|true|0.25|aoe`（发射顺序即交付顺序）；快照跨帧——C 组第二次 `kotlin_recall()` 与第一次**逐字节相等**，且 `emit_signal` 已返回；INT→Double 加宽 `widened=3.0`（与 §0.4 第 7 条方法参数的加宽规则同一条，反向 `long()` 收 FLOAT 仍拒）；对象参数 `object_ids=27816625657,-9223372009021372934` 与发射方 `get_instance_id()` 一致、`RefCounted` 计数 `before=1 after=1`；ARRAY 参数（F 组）`kinds=ARRAY` 可命名、`long(0)` 拒绝 → `sig_arg_refused=1 boundary=1 boundary_sites=Callable.gd_tricky:1`，**且实例之后照常应答**（`kotlin_state` 非空，§5quater 的边界守卫吃下异常但不停用宿主）；legacy 双向（G 组）`conn_bad_arg=1` 且 `legacy_hits=0`；N 参数调用 GDScript callable（H 组，`callWith(vararg)`）三元 `[1, "two", true]`、零元 `pings=1`；handout 当监听方（I 组）一次发射两个监听方读 4 个参数；尾态 `sig_reads=15 sig_arg_refused=1`、`conn[conn_created=10 conn_open=9 conn_disconnected=9 conn_live=1 conn_calls=12 conn_bad_arg=1 conn_handouts=1 conn_handout_live=1 cb_borrowed=2 cb_invoke=2 cb_stale=0]`（**#45 之后同一场景扩到 A–U、这些数字重算为 `sig_reads=33 sig_arg_refused=4 cb_borrowed=6 cb_invoke=5 cb_stale=1`，见 §5sexiesdecies**）、`owned_open=0`、`created=21 freed=19`。`conn_live=1` 与 `conn_handout_live=1` **是同一件事**：I 组交给 GDScript 存进变量那只 handout 仍在它手里，所以判据写作 `conn_live == conn_handout_live`——照 §5duodecies 的"退出时归零"写会假失败（第一版就是这样，见下面踩到的那条）。退出快照 `conn_created=10 == conn_engine_freed=10`、`conn_live=conn_handout_live=cb_held_live=0`、`created=21 freed=21`。回归会话数 44→**45**（`dev.py check` 全绿），部署哈希 `b20437944fc461f2`（文档批只动注释，重构建后整套会话与 `signal_args_probe` 逐条重跑，`sig_reads=15`/`failures=0` 与首版一致）。

**两场踩到、并写进判据纪律的**：
- **测试自己留下的注册会被读成泄漏**——K 组第一版断言 `conn_live==0`，实际 `conn_live=1`，根因是 I 组故意把 handout 交给 GDScript 变量存着。生命周期断言必须按"**谁**还拿着"分开写，不能只看总数（与 §5terdecies "监听方把引用计数参数存进变量就留下引用"是同一条纪律的两面）。
- **两条引擎 ERROR 是预期文本，不是回归**——F 组（形状不对的 getter）与 G 组（legacy 收到零参数发射）都会让引擎打 `Error calling from signal '…' to callable`，因为拒绝发生在**引擎的发射循环**里、由它打印。`dev.py` 的 `expected_errors["signal_args_probe"]` 因此显式列出这条正则：**被断言过的拒绝要留下打印证据**，把它静音就等于把"引擎确实拒了"这条判据删掉。

**边界（尚未证明的）**：`[未验证]` Release 与移动端跑 `signal_args_probe`（三个非 macOS 目标只做编译验证）；`[未验证]` `real_t=double` 构建上 FLOAT 参数的精度（本机 float 实测 `0.25`，双精度构建没有可跑的引擎）；`[未验证]` 引擎自己声明的信号（`body_entered`/`timeout` 这类）——本场全部连的是 GDScript 声明的 `signal`，走的是同一条 `Object.connect`，但**没有字面测过**引擎信号那侧的形状（尤其 `Node2D`/`Area2D` 的对象参数是引擎给的 `ObjData`，与我们自己写的 id 不同来源）——`[已验证@#45]` 除 2D 物理信号外的三条（`tree_entered`/`child_entered_tree`/`Timer.timeout`）已由 §5sexiesdecies 的 S 组字面测过；`[未验证]` `SArg.Nil` 的发射侧新支（nullable `@Signal` 参数发 `null`）只有间接用例；`[未验证]` 容器/`Callable` 作为信号参数：接收侧现在能用 `kind()` 命名它们（F 组的 `ARRAY`），但**读不出值**，`arrayArg`/`callableArg` 那套元素规则还没接到 `SignalArgs` 上——`[已验证@#45]` 本节写完后由 §5sexiesdecies 补上，容器读值与 `Callable` 借用都已实测；`[未验证]` 一条连接在其宿主死亡**与**发射之间跨帧的时序（§5sexies 的"发射体先死"已测，"处理方宿主先死 + 多参数"这个组合没有用例）；`[假设]` 一个 CONNECT_PERSIST/`bind` 过的 callable 交给我们的通道时，bound 参数会作为额外元素出现在同一个 `p_args` 尾部——没有用例断言过它。

## 5quinquiesdecies. 容器里装引擎对象：六个新拼法，以及"对象已死"为什么只能是一次拒绝 [已验证@A3/#44 2026-11-02]

**结论先行：这场真正的内容不是"多六个类型"，是把三条通道上的对象读法全部改成按实例 ID 读。** `List<Node>`/`List<Node2D>`/`List<RefCounted>` 与 `Map<String, ·>` 的同三个值类型现在双向可跨，但支撑它们的那条事实是先被读错过的：4.8-beta2 在对象死亡时**不会**清掉 `Variant::ObjData::obj`，也没有任何登记表能把死亡通知到指向它的那些 Variant，所以一个还活着的 ARRAY Variant 里可以装着**悬垂指针**；而 `Variant::operator Object *()`（[core/variant/variant.cpp:2056](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2056)）把它原样交出来，"拿这个指针问一下 id"（`object_get_instance_id`）本身就是一次 use-after-free **读**。唯一的例外访问器是 `variant_get_object_instance_id`，它只读 `ObjData::id`、不解引用，头文件明说对已释放对象仍然有效。本层此前在标量参数、信号参数、容器元素三处都有过那个指针式读法，这场一次性改掉，并把"对象已经死了"变成**可归因的拒绝**而不是崩溃（新格 `obj_gone`）。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| 对象死亡不清 `ObjData::obj`；`Variant::_clear_internal` 的 OBJECT 支只是"镜像" `ObjData::unref`，而且它自己还要解引用 | [variant.cpp:1395, 1445-1451](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1395)、`grep -rn InstanceVariant core/object/` **为空** | 悬垂指针是本层读对象值的**默认风险**，不是边缘情况：任何"从 Variant 拿指针再动它"的写法（问 id、问类名、cast）都在解引用一块可能已归还的内存 ⇒ 全部改走 id |
| `variant_get_object_instance_id` = `self->operator ObjectID()` → `return _get_obj().id`，非 OBJECT 答 `0`，而 `0` 从来不是合法的 ObjectDB id | [gdextension_interface.cpp:537-543](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L537)、[variant.cpp:1549-1557](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1549)；头文件注释标 "since 4.4" | 三条通道共用一个 `liveObjectId(slot)`：读 id → `0` 或 `!NodeAccess.isAlive(id)` 则计 `obj_gone` 并答 null。判活仍是 §5quinquies 那条实测通路（`object_get_instance_from_id` = `ObjectDB::get_instance`，`is_instance_valid(<整数ID>)` 不可信） |
| 写一个 OBJECT Variant 走 `variant_get_ptr_from_type_constructor(OBJECT)` = `memnew_placement(r_ret, Variant(*(Object **)p_from))`，`Variant(Object *)` 对引用计数主人跑 `init_ref()` | [variant.cpp:2540-2547](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2540) | 两件事：`p_from` 是**指针的地址**（所以 build 里要 `mem.alloc<COpaquePointerVar>()` 一个 holder，不能直接把指针当参数传）；且**每个元素恰好带一条引擎引用**。`variant_construct(OBJECT, …)` 没有对应条目，永远失败 ⇒ 构造对象元素只有这一条路 |
| `Array` 是 COW（一个 `ArrayPrivate *_p`），`variant_duplicate(deep=0)` 是 4.8 唯一整体搬运 Variant 的 proc | [core/variant/array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)、[gdextension_interface.cpp:503-506](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L503) | 返回侧沿用 §5bis 的"自有内存 build → duplicate 进引擎槽 → 立刻 destroy"：中间那次元素拷贝随我们的 slot 一起还回去，**净移交正好是容器自己那一条引用**（I 组实测，见下） |
| GDScript 读一个元素（`arr[0]`、`dict["k"]`）返回的是 Variant **拷贝**，它自带一条引用 | 实测：`given[0].get_reference_count()` = 脚本自身 1 + 数组 1 + 这次读 1 = `base+2` | 生命周期判据**不能**从驱动侧的元素读上取数——那会把 GDScript 自己的拷贝算进边界。可比的读法是参数通道：把容器原样交给一个 `List<RefCounted>`/`Map<String, RefCounted>` 方法，让 walk 在里面读 `referenceCount`（wrapper 一律 borrow，不多不少）。与 §5terdecies"监听方把引用计数参数存进变量就留下引用"是同一条纪律 |

**四条本层规矩，都是这场定下来的**：
- **元素规则只有一个声明的对象类**。容器能带的东西是封闭的：四个标量（INT/FLOAT/BOOL/STRING）+ 一个声明类（`Node`、`Node2D`、`RefCounted` 之一）。`List<List<Long>>`、`Map<String, List<Long>>`、`List<Callable>` 在生成器处就被拒（没有运行时形状可猜），`Map` 的键永远是文本。元素类不匹配（`List<Node2D>` 里放一个普通 `Node`）走的是**声明处拒绝**：`err_invalid_argument` +1，方法体一次不跑。
- **坏一个就整个拒**。入方向 walk 里任何元素不合格 ⇒ 整个容器不合格 ⇒ `INVALID_ARGUMENT` 升起，Kotlin 侧不保留半份列表；出方向 build 里任何元素拿不到活指针 ⇒ 回滚已构造的部分、写 NIL、`container_fail` +1，GDScript 读到 `null`。半份容器不是一个值，这条与 §5novies 的"读为快照"是同一条保守性。
- **一格只记一件事**。`returnContainer` 原先在元素已经归因的地方还会再计一次通用 `container_fail`，于是"一个死元素"读成两格失败；现在双计去掉了，驱动读 `container_fail=1` 就是**一处**出了问题。`arg_reads` 同理数的是**容器参数**而不是元素，所以一次五元素读只贡献 1。
- **对象已死要能被单独指认**。`container_fail`（走不通）与 `err_invalid_argument`（声明处拒）都不能说明"是因为主人死了"，所以新增 `obj_gone`：入方向 G 组实测三格同时 +1，出方向 J 组只有 `obj_gone`+`container_fail`（写路径不经过声明处校验，**也不打印任何引擎 ERROR**——这正说明为什么判据必须是账本而不是文本）。

**驱动** `binding/src/scripts/kotlin/object_list_store.kt` + `scene/object_list_probe.gd`（A–L，12 组）实测（`OBJLIST_RESULT failures=0`、退出码 0、六条预期 ERROR 全在 `expected_errors` 白名单内）：B `size=3 ids=27682407929,27699185146,27715962366`（顺序即数组顺序）且 `arg_reads` 差值恰好 1；C 快照——调用方之后再 `append` 不动脚本已记的 `last_size=3`，四次再读答 4；D `names=alpha,beta`（只有真 `Node2D` 给得出 `name`）；E `refs=LabelSettings:2,Gradient:2` 且 walk 之后 GDScript 自己的计数仍是 2；F 五次元素拒绝 `err_invalid_argument=5`、`container_fail=1`（只有非文本键落在"带不动"那一侧）、`obj_gone=0`、`calls` 分毫不动；G 数组里装一个已 `free()` 的节点 → `obj_gone=1 container_fail=1 err_invalid_argument=1`、方法体不跑、dispatcher 之后照常应答（`size=1 ids=…`）；H 对象出方向 `NODES_OUT=[alpha:<Node2D#27682407929>, beta:<Node2D#27699185146>]`、`Map` 版 `{ "a": …, "b": … }`、两个 map 参数拼法回读 `keys=x,y`；I 是**移交的实测而不是断言**：`kotlin_own` 起的 `base=1`，返回的数组交进 `kotlin_refs` 后 walk 读到的正是 `:2`（list 与 map 两个拼法各自 `base+1`，一条不多），驱动侧 `given[0]` 读到 `base+2`（上面那条 GDScript 自己的拷贝），`kotlin_ref_counts` 在容器存活期间是 `:2:true`、`given=[]`/`map_refs={}` 之后回到 `:1:true`，`released=2 left=0` 且 `owned[owned_open=2 owned_released=2 owned_dropped_on_free=0]`；J 返回一个死元素 → GDScript 读 `null`、`obj_gone=1 container_fail=1`、进程与 dispatcher 仍在；K `get_method_list()` 对四个新签名公布 `TYPE_ARRAY`/`TYPE_DICTIONARY`（连接面板与 `callv()` 看到的类型就是声明写的那个）；尾态 `created=10 freed=9`、`instances_alive=0`、`boundary=0`、`script_refs_held=0`、`pending_release=0`、`conn_open=0`、`cb_held_live=0`、`container_fail=3`、`obj_gone=2`、`err_invalid_argument=6`、`arg_reads=22`。

**同一场改动必须重算的既有判据**：`array_probe` 的 A-h 以前把"`[Node2D]` 交给 `List<Long>`"算作一次"带不动的容器"（`container_fail`），现在**活对象元素是能被携带的**，拒它的是声明的元素规则，所以那一格从 4 降到 3、A-z 总量从 5 降到 4，`obj_gone` 全程 0。实测 `ARRAY_RESULT failures=0`、`container_fail=4 obj_gone=0`。这不是回归，是把原来记错的归因记对——回归会话数 45→**46**（`dev.py check` 全绿），部署哈希 `d0e25b980f700405`，`compileKotlinAndroidNativeArm64`/`compileKotlinIosArm64`/`compileKotlinIosSimulatorArm64` 三目标同时通过（JDK 17）。

**三条撞上后写进纪律的**：
- **生成器子集里"每行至多一个花括号"是逐行的，不是逐函数的**——`sortedBy { it.key }` 这类 lambda 第一次以"这一行超出子集"的形式撞上（`script-tables.gradle.kts` 的解析规则），`mapValues { (id, _) -> … }` 更把 `id` 绑到 map 的**键**而不是预期的元素。用户脚本因此一律写成显式收集 + `sort()`。这是 #17"每个方法生成具名函数（内联 lambda 是断点死区）"那条约束第一次产生可见的用户侧后果，值得写在这里而不是只写在生成器注释里。
- **判据要挑不留引用的观察点**（本段上面那条引擎事实的另一面）。第一版从 `given[0]` 断"数组只带一条引用"，测到 3，看起来像边界多取了一条；真正可比的读法是让 walk 在参数通道里读计数。
- **打印标签不能撞 harness 的失败正则**。`OBJLIST_FAIL_TAIL_STATE=` 被 `(?:…|OBJLIST)_FAIL` 命中，会话**实际 `failures=0`** 却被判为失败——第一版 `dev.py check` 就是这样红的。驱动里的状态打印一律用 `OBJLIST_STATE_AFTER_<组>` 这类形式。

**边界（尚未证明的）**：`[未验证]` **类型化** GDScript 数组（`Array[Node2D]`）作为**方法参数**——本场全部传非类型化字面量；`[已验证@#45]` 作为**信号参数**已由 `signal_args_probe` N 组字面测过（类型化与非类型化在 walk 里无差别），两条通路共用同一个 `walkIndexed`，所以剩下的只是方法侧没有断言过；`[未验证]` `List<Object>`（引擎基类 `Object` 作元素类）没有生成器条目，只放了 `Node`/`Node2D`/`RefCounted`；`[未验证]` 对象元素作 `@Export` 属性、`List<Callable>`、容器作 `@Export`（三条都仍在生成器处被拒）；`[假设]` `Map<String, RefCounted>` 的 value 与 `List<RefCounted>` 的元素走同一个 `CValue.Instance` 构造，引用规则相同——I 组两组数字同时成立是间接支持，没有独立的"map 值死亡"用例；`[已验证@#45]` wrapper 在 Kotlin 侧长期持有、其节点**跨帧**死亡后再被读进容器——本节写作时还没有用例，`signal_args_probe` U 组补上了（handler 从数组参数里存的 `Node2D` wrapper，宿主 `free()` 后跨一帧再回填数组交回 GDScript：`alive=false`、`called=false`、`obj_gone`+`container_fail`+`cb_invoke_fail` 各 +1）；`[已验证@#45]` 对象元素出现在**信号参数**的 ARRAY 里（N/O 读活元素、R 读死元素，三条都有用例）；`[未验证]` **标量**信号参数里的对象在发射与读取之间死亡——`readSignalArgument` 的 OBJECT 支现在与容器元素共用 `liveObjectId`（同一处 `obj_gone` 归因），但 §5terdecies 的死对象用例测的是**发射侧写不出参数**（`sig_emit_refused`），读取侧这一支只是被同一行代码覆盖，没有专门断言过；`[未验证]` Release 与移动端跑 `object_list_probe`（三个非 macOS 目标只做编译验证）。

## 5sexiesdecies. 闭包读容器、读 `Callable`、读引擎写的参数：一条通道上的三种寿命 [已验证@A3/#45 2026-11-02]

**结论先行：这一场改的不是"多十四个 getter"，是把"元素规则"变成一份实现，并让接收侧第一次拥有需要收尾的借来指针。** `SignalArgs` 现在能读出 `ARRAY`/`DICTIONARY`（四个标量元素 + `Node`/`Node2D`/`RefCounted` 三种对象元素，list 与 map 两拼法）和 `CALLABLE`，共十四加一个 getter；它们背后的规则与 `ScriptCallFrame` 那十四个容器参数 reader 是**同一个 `ContainerRules`**，所以"元素规则＝同名标量参数规则逐元素套用"这句从文档承诺变成了一份不可能各自漂移的代码。§5quaterdecies 整段建立在"参数全是快照，所以绑定点没有需要 `endCall` 收尾的东西"上——`Callable` 进来之后这句话**不再成立**：这一侧第一次有了随处理帧过期的指针票据，机制与 §5duodecies 的方法参数借用同一套（`borrowArgument` 记账、`endCall` 收口），只是收口的位置从 `siCall` 的帧尾搬到了 `CallableBridge.dispatchArgs` 的 `finally`。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| `Object::emit_signalp` 把发射者的 `p_args/p_argcount` 原样交给每一条连接 | [core/object/object.cpp:1256-1340](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1256) | 容器**每次投递都重新 walk 一遍**：两条监听方、两个参数 ⇒ 4 次读（I 组实测），一次发射的 walk 成本按监听方数量线性增长。这是这一层的既定代价，写在这里而不是藏起来 |
| 类型化数组（`Array[Node2D]`）的元素校验长在 `Array::set`/`append`，`variant_get_indexed` 读出来的是元素 Variant 的**拷贝**，不再校验 | [core/variant/array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)、实测 N 组 | 一个类型化数组和一个非类型化数组在我们的 walk 里没有任何区别；`node2DList(0)` 对 `Array[Node2D]` 与 `[hero]` 答同一个 id。类型信息在交给 Kotlin 之前就被引擎用掉了 |
| 一个 CALLABLE Variant 的"可调用性"就是 `StringName` + `union{uint64_t; CallableCustom*}`，即**指向发射者数组里那只 `Callable` 的指针** | [core/variant/callable.h:46-53](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.h#L46) | 快照在这里没有可快照的东西：拷贝 `Callable` 值意味着替引擎持有一个 `CallableCustom*`，而它的宿主可能已经死。所以这一支**故意不做快照**，改成"票据 + 帧末作废"：处理方存下来再调用读到 `valid=false called=false`，并计 `cb_stale`（P 组实测），永远不读发射者的栈 |
| `Node::add_child` 在子节点入树后向**父节点**发 `child_entered_tree(node)`；`tree_entered` 向**入树的节点自己**发 | [core/object/object.cpp `Node::add_child_nocheck` / `propagate_enter_tree`] | 引擎声明的信号也走同一条 `Object::connect`，参数是引擎自己写的 `ObjData`（来源与我们的发射不同），所以必须字面测。测的时候第一个坑是**连错主人**：连在 store 上却 `add_child` 到场景根，`child_entered_tree` 永远不会来（第一版 S 组三条断言同时红就是这个） |

**四条本层规矩**：
- **一格只在一个地方计数，拒绝在"被问到的那一侧"归因**。`ContainerRules` 自己一次都不计：参数通道拒的是 `err_invalid_argument`（分发前、方法体不跑），信号通道拒的是 `sig_arg_refused`（handler 内、被边界吃下）。同一个坏元素在两条通道上留下**不同的格子**，这是"两条通道共用一份规则"之后唯一还能区分现场的办法。
- **walk 失败和形状不对是两件事**。`[[1,2]]` 走不通 walk ⇒ 计 `container_fail`，`kind(0)` 仍答 `ARRAY`，`longList(0)` 再拒一次并计 `sig_arg_refused`；一个装死节点的数组另计 `obj_gone`；`Vector2` 从来没有 reader，只 `kind()` 命名它、不计 walk 失败。三个格子各自能单独解释（Q 组实测 `container_fail`+1/`sig_reads`+0/`sig_arg_refused`+1）。
- **快照规则的唯一例外要在类型注释里写死**。`SignalArgs` 的文档以前一句"参数是快照"结束，现在必须写成"除 `Callable` 外是快照"，因为编译器帮不上忙——`args.callable(0)` 返回的是一只可以存进字段的 `Callable`，能存就意味着有人会存。
- **发射侧的容器只走动态 vararg 通道**。`@Signal` 声明容器/`Callable` 参数仍在生成器处被拒（§5terdecies 那条不变），所以 `SArg.Items/Entries/CallableArg.build` 这些写出 Variant 的支路只从 `Callable.callWith(...)` 到达；T 组的 `round=ARRAY|7,8|DICTIONARY|9` 因此**不涨** `sig_reads`（Kotlin 侧自发起，不碰引擎数组），而 P 组的容器**写回 GDScript** 才是 `build` 的实测现场。

**驱动** `binding/src/scripts/kotlin/signal_args_store.kt` + `scene/signal_args_probe.gd`（A–U，18 组）实测（`ARGS_RESULT failures=0`、退出码 0）：L 四个标量列表 `list=1,2,3|a,b|1.5,2.5|true,false`——数组是 `emit_signal` 的匿名参数，返回时已经不存在，字段仍读得出，比 C 组的"再读一次"更强；M 四个标量字典 `map=30|hero|0.5|true`（按键取数，因为 `Dictionary` 是哈希表，断言顺序等于断言哈希）；N `array=28168947198|2|1`，`2` 是 handler 里读到的 `LabelSettings` 计数（脚本自身 1 + 数组 1），发射返回后 GDScript 自己读回 `tex_before=1`，**净移交只有容器那一条**；`typed: Array[Node2D]` 与非类型化 `[tex]` 在同一次发射里读法一致；O `map_obj=hero=28168947198;tex=2;`；P `kinds=CALLABLE|CALLABLE borrowed=true/true first=true second=true`，GDScript 收到 `taken=[[1, 2, 3], {"hp": 5}]`（容器写出侧的实测）与 `got_callable=true`（本层 handout 当参数递给引擎 callable），随后 `kotlin_call_late` 答 `valid=false called=false borrowed=true`、`cb_stale` 恰好 +1；Q `deep=ARRAY|VECTOR2`；R `gone=ARRAY` 且三格同涨；S 引擎信号 `engine=OBJECT|engine_child|true|refused|1|0`——`node(0)` 读出引擎写的那只 `Node`、`name`/`isInsideTree`/`childCount` 全可问，`node2D(0)` 在 `try` 里拒（计 `sig_arg_refused`、**不**计 `boundary`，与 Q/R 的"逃出边界"正面对照），`tree_entered` 与 `Timer.timeout` 两次零参数引擎发射都是 `size=0`；T `round=ARRAY|1,2|DICTIONARY|3`（GDScript 发）→ `ARRAY|7,8|DICTIONARY|9`（Kotlin 发）；U 是 §5quinquiesdecies 留下的跨帧面：handler 从容器里存的 `Node2D` wrapper，先回填数组交回 GDScript（`called=true alive=true`、`taken=[hero:<Node2D#28168947198>]`），GDScript `free()` 掉节点**并跨一帧**之后再回填 → `alive=false`、`called=false`、`obj_gone`+`container_fail`+`cb_invoke_fail` 各 +1，GDScript 一次都没被调用。整场尾态 `sig_reads=33 sig_arg_refused=4 container_fail=3 obj_gone=2 cb_borrowed=6 cb_invoke=5 cb_invoke_fail=1 cb_stale=1 boundary=3 boundary_sites=Callable.gd_deep:1,Callable.gd_gone:1,Callable.gd_tricky:1`、`conn_live=1==conn_handout_live=1`、`owned_open=0`、退出 `created=46 freed=46`、`conn_created=21==conn_engine_freed=21`。

**既有判据随之重算（不是回归，是 F 组那条现在读得通了）**：§5quaterdecies 写的是"不支持的形状不计 `sig_reads`"，F 组的 `[1,2,3]` 当时正是不支持的形状；现在它支持，所以 F 的差值从 0 变 **1**，整场总数 15→**33**（16 来自原 A–K，19 来自新增的 L–U 各组，其中 Q/R 两个失败 walk 与两次 Kotlin 侧自发仍不计）。同一条改动让 `array_probe`/`object_list_probe`/`callable_probe`/`closure_probe` 四场保持 `failures=0`（`container_fail=4 obj_gone=0`、`container_fail=3 obj_gone=2`、`conn_created=4==conn_engine_freed=4`、`boundary=1` 全部与 #44 收口时逐字一致——把十四个 reader 改成委托 `ContainerRules` 没有改动任何一条规则，这是那场重构唯一的验收标准）。回归会话数 **46** 不变（`dev.py check` 全绿），部署哈希 `e25ea85da4f2ab03`，`compileKotlinAndroidNativeArm64`/`compileKotlinIosArm64`/`compileKotlinIosSimulatorArm64` 三目标同时通过（JDK 17）。

**边界（尚未证明的）**：`[未验证]` 一次发射里 **容器参数的重复 walk** 只在两条连接时测过（I 组），一条发射 N 条连接的成本没有量化；`[未验证]` 处理方把 `args.callable(i)` 用 `retainFor` 留存后跨帧调用——本场只测"借来即过期"，留存支路在 `callable_probe` 的方法参数侧测过，信号侧没有；`[未验证]` `Callable.bind(...)`/`CONNECT_PERSIST` 过的连接把 bound 参数追加在同一个 `p_args` 尾部（§5quaterdecies 就标注过这条 `[假设]`，本场仍未断言）；`[未验证]` 引擎信号里 `Area2D.body_entered(Node2D)`/`PhysicsBody2D` 这一族需要物理场景，`child_entered_tree`/`tree_entered`/`Timer.timeout` 三条是纯 `Object`/`Node`/`Timer` 通路，**2D 物理信号那侧的对象参数形状仍未字面测过**；`[未验证]` 非主线程 `emit_signal` 带着容器落进闭包（§5octies 的线程用例都是标量）；`[未验证]` `Map` 的键非文本（`{1: 2}`）在信号侧只由 `array_probe` A-o 的方法参数用例覆盖；`[未验证]` Release 与移动端跑 `signal_args_probe`（三个非 macOS 目标只做编译验证）。

## 5septiesdecies. `StringName` 与 `GodotObject` 作声明类型：名字写入为什么不能走 intern，无类对象为什么只保证 id [已验证@B1/#46 2026-11-03]

**结论先行：这一场把"声明类型表"里最后两个能靠一条签名表达的东西补上，并且让连接信号这一侧第一次不再假设主人是节点。** `StringName` 与 `GodotObject` 各占一条 `engineTypes` 表项（参数 reader + 返回 writer + 容器元素类），因此它们和 `Node`/`Double` 是同一类声明——**没有新增任何手写镜像表**，而这正是矩阵 1.1 要求"生成的东西不许靠手写冒充"的前提下唯一允许的加法。两个类型各自的难点都不是"能不能写这个签名"，而是**写入时选哪条 ABI** 和**读取时能承诺什么**。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| `StringName` 的构造路径里，`string_name_new_with_latin1_chars` 只吃 Latin-1；而 `variant_construct(TYPE_STRING_NAME, dest, {String}, 1)` 走 `String` → UTF-8 | [core/string/string_name.cpp `StringName::_assign` / gdextension_interface 的构造器表]，实测 `BOUNDARY_NAME_STATE` | 元数据那条路（`cachedStringName`）为类名/属性名服务，一直用 Latin-1 缓存；边界写入**不能**复用它——`&"待机"` 一旦被 mangle，它不报错，只是**和谁都不相等**。所以 `variantWriteStringName` 显式构造 Variant，并在失败时返回 false 计 `name_fail`。驱动因此**比对文本而不只比对 kind**：`renamed_kind == TYPE_STRING_NAME` 与 `renamed_text == "待机"` 两条都要成立 |
| GDScript 把 `CallError{error=INVALID_ARGUMENT, argument=i, expected=ARRAY}` 渲染成 "The array of argument *n* ... does not have the same element type as the expected typed array argument" | [modules/gdscript/gdscript_vm.cpp:138-143](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L138) | I 组那三条 `Array[Node]`/`Array[Resource]`/`[alpha, plain]` 的拒绝**是本层做的**，引擎只负责措辞；所以判据照样只能长在 `err_invalid_argument` 上（§5novies 那条"报错文本不可当判据"在这里第三次生效） |
| `Object::connect`/`emit_signalp` 定义在 `Object` 上，不在 `Node` 上；C# 的对应面是 `GodotObject.Connect` | [core/object/object.cpp]、C# `GodotObject.cs` 的 `Connect(StringName, Callable, ulong)` | `Godot.connect`/`connectArgs` 的 `target` 参数从 `Node` 放宽到 `GodotObject`（`instanceId` 本来就是唯一的输入，`CallableBridge` 一直按 id 工作）。**装 Kotlin 脚本的 `Resource` 从此也能连**：K 组实测 `BOUNDARY_LISTEN=conn=1 connected=true`，`sig_reads` 按监听方×参数累加到 4（两条二元发射，GDScript 与 Kotlin 各一个监听方） |
| `Dictionary` 的键必须是文本才能进 `CValue`；非文本键在 **walk 阶段**就断 | [binding/src/nativeMain/kotlin/godot/binding/GodotContainers.kt:555-558](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/GodotContainers.kt#L555) | H 组三条拒绝留下**两种格子**：`[alpha, 5]` 与 `{"a": 5}` 走完整 walk 后撞元素规则 ⇒ 只涨 `err_invalid_argument`；`{1: alpha}` 在 walk 就断 ⇒ 另计 `container_fail`+1。整场 `err_invalid_argument` 因此是 1→4→7（B/E-H/I 三批），`container_fail` 恰好 1 |

**`GodotObject` 这一支的保证边界写死在类型里。** `Node : GodotObject()`、`RefCounted : GodotObject()`，`Godot.objectOf(id)`（C# 写 `GodotObject.InstanceFromId`）只带 id 与一次重验证：`isAlive` 走 `ObjectDB` 查 id、`className` 走引擎自己的 `get_class`，`asNodeOrNull`/`asNode2DOrNull`/`asRefCountedOrNull` 是"类由调用方问"的那一步。§5quinquiesdecies 定的 `liveObjectId`（永不解引用 `ObjData::obj`）在这里继续是唯一读法，所以**死 id 不会崩，只会答 `isAlive=false`**：F 组留着的那只 borrow 在 `free()` 之后答 `BOUNDARY_KEPT=kept=… alive=false cast=true`。返回通道另有一条自己的规矩，而且是好消息：活的 id 交回 GDScript 是**那只对象本身**（`looked == alpha`，`str()` 打出来是 `alpha:<Node2D#28017952249>`），死的 id 交回 NIL（`dead == null`）——一次调用同时断言两半。

**`SignalArgs` 补到 28 个成员**：`stringName(i)` 与 `engineObject(i)` 两支新读法，加上 11 个标量/对象 + 16 个容器（`objectList`/`objectMap` 是 `List<GodotObject>`/`Map<String, GodotObject>` 的镜像）+ `callable(i)`。`engineObject` 这个**名字**本身是一条 Kotlin 约束：`object` 是硬关键字，不能作成员名，所以文档里必须写明它想写的其实是 `object(i)`。

**驱动踩到的四条（都进判据，不是脚注）**：
1. **返回 `GodotObject` 的调用不能按字符串断言**。第一版 F 组把 `str(store.call("kotlin_object_of", id))` 拿去比 `class=Node2D alive=true id=…`，实测拿到 `alpha:<Node2D#28017952249>`——那是**正确**行为，期望写错了。改成身份比较 `looked == alpha`，比文本断言更强（文本只证明打印，身份证明的是交回的就是那只对象）。
2. **`calls=` 基线必须在拒绝块前重取**。I 组沿用 H 组开头的基线，而自己三条成功调用夹在中间；GDScript 的 `_check(cond, case, detail)` **参数是急切求值**，detail 里那句 `store.call("kotlin_typed_nodes", …)` 也会真的跑方法体（实测 `kotlin_typed_nodes:9` 而断言只有 3 条成功的），于是"拒绝不跑体"被自己的报错文本证伪。
3. **连接要挪到发射之前**。K 组第一版先发射、后连接，`sig_reads` 只涨 2，与 §5quaterdecies 定的"按监听方×参数累加"对不上；断言 4 是对的，错的是连接位置。
4. **被断言的拒绝若直接写在 `_ready` 里会吞掉整帧**（§5duodecies 那条规矩本批又踩了一次）：`store.call("kotlin_listen", store, …)` 对 `target: Node` 的参数校验失败后，GDScript 中止整个 `_ready`，**没有 `BOUNDARY_RESULT`、会话看起来"没跑"**。拒绝一律走 `_call1` 辅助函数；同时这也说明 `dev.py` 必须用 `expected=` 标记而不是退出码判定——那次异常运行仍然 `EXIT=0`。

**元数据面（编辑器与 Connections 面板读的就是这几格）**：N 组实测 `kotlin_track` 的参数槽与返回槽都公布 `TYPE_STRING_NAME`，`kotlin_object_class` 的参数槽公布 `TYPE_OBJECT`，`kotlin_mixed`/`kotlin_mixed_out` 分别公布 `TYPE_ARRAY`/`TYPE_DICTIONARY`，`kotlin_renamed` 的两个信号参数公布 `STRING_NAME`+`INT`、`kotlin_any` 公布 `OBJECT`。

**实测**：桌面 `dev.py check` 47→**48 个会话**全绿，部署哈希 `eabd11ccdd7eb0a8`；`boundary_probe` 单独 `BOUNDARY_RESULT failures=0`、退出码 0、尾态 `instances_alive=0 script_refs_held=0 name_fail=0 obj_gone=0 sig_emits=3 sig_reads=7 sig_arg_refused=1 boundary=1 boundary_sites=Callable.gd_bad:1 conn_open=3 conn_disconnected=3 conn_live=0 conn_created=3 conn_engine_freed=3 pending_release=0 owned_live=0`（M 组那次 getter 拒绝仍是全场唯一一次边界事件）。**iOS 模拟器**：把 `boundary_probe` 加进 `ios_simulator.py` 的 `PROBES` 之后，`simulator_acceptance.gd` 原来那份写死的四场白名单必须换掉（第一版因此根本没加载新场景，只跑了 preview），现在按 `*_probe` 后缀 + `ResourceLoader.exists()` 分发；重新导出并重跑 ⇒ **5 场完整探针通过**，`PROBE_CLEANUP scene=boundary_probe failures=0`、清理七格全 0、`conn_created == conn_engine_freed`。三个非 macOS 目标（android arm64 / ios arm64 / ios sim arm64，JDK 17）同时编译通过。

**边界（尚未证明的）**：`[未验证]` `StringName` 与 `GodotObject` 作 `@Export` 属性（Inspector 侧的 `PROPERTY_*` 通路本批没动，属矩阵 3.x/B3）；`[未验证]` 引擎**声明**的信号带 `StringName` 参数（本场测的是 Kotlin 声明的 `kotlin_renamed` 与 GDScript 声明的 `gd_bad`/`gd_containers`，后者参数是容器）；`[未验证]` `Map<GodotObject, ·>`（键仍只认文本，这是 `readDictionary` 的既有规矩，本批没扩）；`[未验证]` 嵌套容器（`List<List<Long>>`）在生成器处仍被拒；`[未验证]` 非主线程发射带 `StringName`/`GodotObject` 参数；`[未验证]` Release 与真机（iOS 设备未配对、Android APK 未运行）跑 `boundary_probe`。`obj.method` 直接产出 `Callable`（本段的最后一项 `[未验证]`）已在 §5octiesdecies 字面测过，不再是未证明面。

## 5octiesdecies. 属性通道的第二个答案：`obj.kotlin_hello` 交出真实 `Callable`/`Signal`，arity 由脚本表回答 [已验证@B2/#47 2026-11-03]

**结论先行：这一批补的不是新通道，是 `siGet` 少答的那一半。** Kotlin 方法一直能经 `store.call("kotlin_state")` 走到，但 `store.kotlin_state` 走不通——因为对扩展脚本来说，**引擎根本不提供"这个名字是方法，给你一只 `Callable`"的回退**。现在 `siGet` 在属性之后依次查信号表与方法表，用 `variant_construct` 造出真的 `SIGNAL`/`CALLABLE` Variant，并第一次回答 `get_method_argument_count`。C# 侧这段不是我们发明的形状：`CSharpInstance::get` 就是属性 trampoline → `Signal(owner->get_instance_id(), p_name)` → `Callable(owner->get_instance_id(), p_name)` → `_get`（[modules/mono/csharp_script.cpp:1522-1582](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.cpp#L1522)），顺序与构造方式（id＋名字，不持引用）逐字对齐，唯一没跟上是 `_get` 兜底（下面记进未验证面）。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| GDScript 的 `obj.anything` 是一条 `OPCODE_GET_NAMED`；OBJECT Variant 落到 `Variant::get_named` → `Object::get`，它**先问脚本实例**、答案 false 才继续走扩展/原生 getter；而"名字是方法 ⇒ 造 `Callable`"那一支长在**原生** getter 里，只对 ClassDB 成员生效 | [modules/gdscript/gdscript_vm.cpp:1227-1254](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L1227)、[core/variant/variant_setget.cpp:280-289](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L280)、[core/object/object.cpp:271-294](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271) 与 [:435-448](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L435) | 回退只能本层做。GDScript 自己在它的 `get` 里做同一件事（信号 [:1672-1676](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1672)、方法 [:1679-1684](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1679)），C# 亦然，所以**三家都是语言侧负责**，引擎不提供 |
| C# 的回答是 `r_ret = Signal(owner->get_instance_id(), p_name)` / `r_ret = Callable(owner->get_instance_id(), p_name)`，且**信号先于方法** | [modules/mono/csharp_script.cpp:1554-1564](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.cpp#L1554) | `variantWriteObjectMember` 照这个语义写：OBJECT 槽由 owner 指针经 `variant_from_type_constructor(OBJECT)` 取出，再 `variant_construct(TYPE_SIGNAL|TYPE_CALLABLE, dest, {对象, 名字}, 2)`。信号必须先查——Kotlin 的 `@Signal fun` **同时**在方法表里（函数体就是发射器），一个名字两张表，不排优先级则 `store.kotlin_pinged.connect(…)` 永远拼不出来 |
| `GDExtensionScriptInstanceGetMethodArgumentCount`（Info3 字段）→ `ScriptInstanceExtension::get_method_argument_count` → `Object::get_method_argument_count`，`r_is_valid` 为 false 时才落 `ClassDB::get_method_argument_count` | [gdextension_interface.h:594/679](file:///Users/brian/projects/MMORPG/godot/gdextension/gdextension_interface.h#L594)、[core/object/script_language_extension.h:936-947](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L936)、[core/object/object.cpp:764-791](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L764)、[core/class_db/class_db.cpp:1539-1551](file:///Users/brian/projects/MMORPG/godot/core/class_db/class_db.cpp#L1539)；C# 同一形状（[:1736-1762](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.cpp#L1736)：命中发布的方法 ⇒ `true`＋`arguments.size()`，否则 `false`＋0） | 本批把 `info.get_method_argument_count_func` 从 `null` 换成 `siGetMethodArgumentCount`。关键在**未声明的名字要说 not valid**：`host` 带 Kotlin 脚本，于是 `host.get_child` 的 arity 问题先落到我们头上，答 0 就是把原生方法谎报成零参；F 组因此同时断言"我们的 `arity_miss` 恰好 +1"与"拿到的数 == 引擎公布的 ClassDB 条目参数数" |
| `Callable::callp` 在**调用时**经 `ObjectDB` 解对象，宿主没了答 `CALL_ERROR_INSTANCE_IS_NULL`；`Signal::connect` 返回 `Error`（`ERR_FAIL_NULL_V(obj, ERR_UNCONFIGURED)`），`Signal::disconnect` 返回 **void**，`is_connected` 才返回 bool | [core/variant/callable.cpp:44-70](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L44)、[:541-559](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L541) | K 组"宿主死亡 ⇒ 句柄失效"是引擎语义，不需要也不允许本层加持有；E 组的两条判据因此是 `int(connected) == OK` 与"`disconnect` 之后 `is_connected == false`"，**不是**把返回值当真假（`OK == 0`，成功会被判成失败）——这是评审当场指出、当场改掉的一处 |
| `Object::get_method_list()` 把脚本实例的列表并进结果；Connections 面板的方法树就是从这份合并列表填的 | [core/object/object.cpp:689-692](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L689)、[editor/scene/connections_dialog.cpp:401-413/407](file:///Users/brian/projects/MMORPG/godot/editor/scene/connections_dialog.cpp#L401) | I 组读得到 `kotlin_add`（两个参数 `left`/`right`，`TYPE_INT`）、`kotlin_hello` 与 `get_signal_list()` 里的 `kotlin_pinged`，是 #18 的**可测前置**；面板的鼠标点击仍然没做，机器列表不等于 GUI 通过，本批不打这个勾 |

**本层五条规矩（都进了判据）**：
- **句柄只持 `ObjectID`，不持引用**：OBJECT Variant 在这一次调用里自己 `init_ref()`、随槽销毁，所以取到 `store.kotlin_hello` 不会让脚本实例多活一秒（K 组实测 `freed` 照常走、`instances_alive` 归零）。
- **写入前先把 `GDExtensionCallError` 预置成 `INVALID_METHOD`**（`variantWriteStringName` 同一条）：构造被拒时不能读回 OK，否则 `signal_get_fail` 会漏计。
- **属性优先、未声明不计数**：`siGet` 先跑属性分支（F 组 `store.label` 仍是文本 `"memberstore"`、`host.position` 仍是 `Vector2(3, 4)` 未被遮蔽），名字既不是属性也不是信号/方法时返回 false 且**一条句柄计数都不涨**（G 组 `method_get_ok`/`signal_get_ok` delta 0）。
- **拒绝留在账本上，不留在措辞上**：H 组两只坏调用（零参句柄塞参数、`String` 塞给 `int`）留下 `err_too_many`+1 与 `err_invalid_argument`+1，且 `kotlin_state` 的 `calls=` **一字不变**——"方法体没跑"是这条断言，不是引擎那句报错。
- **每个引擎可见的读都要在账本快照之前做完**：B/C 第一版把 `get_argument_count()` 写在 `after_*` 之后，delta 量在错误的窗口上，`MEMBER_FAIL C: 0 arity answers` 就是这么来的（`_check` 的 detail 还会再跑一次，把计数翻倍）。

**驱动** `binding/src/scripts/kotlin/member_store.kt`（`@Export var label`、`kotlin_hello/kotlin_add/kotlin_describe/kotlin_invoke/kotlin_doubled/kotlin_on_ping`、`@Signal fun kotlin_pinged`、`kotlin_state`）＋ `member_store_b.kt`（换装用，同名 `kotlin_hello` 答 `"hello-from-b"`）＋ `scene/member_probe.gd`（A–M 十三组）实测 `MEMBER_RESULT failures=0`、退出码 0、全场恰好 5 条引擎错误且逐条进 `dev.py` 的 `expected_errors`（零参句柄被塞参、`StringName`→`int` 转换拒、`null::kotlin_hello` 在空实例上调用、`Parameter "obj" is null`、`Node2D::kotlin_hello` 函数不存在）。要点逐组：**B/C** 属性形态取到句柄，`get_method()` 自报 `kotlin_hello`/`kotlin_add`、`get_object()` 就是那只脚本对象、`hello == Callable(store, "kotlin_hello")`（属性给的与手工构造的**同一只**），arity 答 **0 / 2**（`arity_ok` 各 +1），B 组另断 `prop_miss` 恰好 +1——证明这条路确实是"属性先落空、回退再接住"；**D** 句柄作为声明的 `Callable` 参数交回 Kotlin 并在脚本内 `call()` ⇒ `valid=true borrowed=true called=true saw=42`、`cb_borrowed=2 cb_invoke=1`；**E** `store.kotlin_pinged` 是真 `Signal`，`connect(store.kotlin_on_ping)`（对侧也是属性句柄，没有 `connect(String, String)` 拼法）返回 `OK`、发射后 `pings=1 ping=7`、`disconnect` 后 `is_connected=false`；**F** 见上表第三行；**I** `MEMBER_EDITOR_LIST=[{name:left,…},{name:right,…}] hello=true signal=true`；**J** 方法句柄、`Signal`、handler 三只字段跨**两个** `process_frame` await：`held.call(5)` ⇒ `doubled=10`，连接返回 `OK`，发射 ⇒ `pings=2 ping=11`，`disconnect` 后未连接（`method_get_ok`+2/`signal_get_ok`+1）；**K** 句柄在手时 `free()` 掉宿主再跨帧 ⇒ `MEMBER_DEAD_HOST=false object=<Object#null>`，调用被拒答 `null`，对新 `Signal` 的 `connect` 返回**非** `OK`，`instance_create`/`instance_free` 各 +1、`instances_alive=0`、`obj_gone=0`（本层一次都没有替引擎留住对象）；**L** 同一节点 `set_script` 换装后**既有句柄**答 `"hello-from-b"`（句柄是 `(对象, 名字)`，不是捕获的闭包——与 Godot 标准语义对齐），换装后新属性同样答 `"hello-from-b"`，`get_script() == script_b`，再 `set_script(null)` ⇒ 句柄调用被拒、`get("kotlin_hello")` 答 `null`，`instance_create=5`/`instance_free=3`/`instances_alive=2`（绝对值，两只宿主都在场）；**M** 面板的两个尾参：`store.kotlin_add.bind(2, 40).call()` == **42** 且 `bound.is_valid()`（引擎把我们的句柄包进它自己的 bind-callable，`method_get_ok` 只 +1——包一层没有再问一次属性通道），`connect(on_ping, Object.CONNECT_PERSIST)` 返回 `OK` 后 `get_signal_connection_list("kotlin_pinged")` 里 `flags & CONNECT_PERSIST != 0`（打印 `"flags": 2`）、发射 ⇒ `pings=3 ping=3`。**这一条只证明运行时连接记录里的持久位保住了**：`SceneState::pack` 只为带这一位的连接往 `.tscn` 写条目，而「存盘→重开→连接仍在并且发射命中」这条路径本节没有测——**已由 §5novemdecies 的 f 组测掉**（重开后只剩带位那条、两次发射把 `hits` 推到 5 再到 8）。尾态：`method_get_ok=13 signal_get_ok=3 arity_ok=2 arity_miss=1 method_get_fail=0 signal_get_fail=0 prop_get_ok=2 prop_miss=21 obj_gone=0 name_fail=0 container_fail=0 boundary=0 script_refs_held=0 pending_release=0 owned_live=0 conn_*=0 created=26 freed=25 instances_alive=0`（`bind_ok=2` 是路径登记表那两笔，与 `Callable.bind` 无关）。

**同批一处类型承诺的修复（不属于本通道，是评审记下的 API 缺口）**：`Godot.instantiate("Object")` 以前会返回一只 `Node` 包装器，而原生对象并不是 Node——`NodeAccess.construct` 只拒 `RefCounted`。现在 `construct` 按**返回类型的承诺**拒绝（`check(isClass(created, "Node"))`，消息指名改用 `instantiateRef` 或直接问引擎），`withInstantiated` 的 catch 已经销毁 created，所以拒绝不泄漏；负例进 `desktop:creation_smoke` C-i（断言消息含 `is not a Node`）。完整 API（B4）不得沿用旧的承诺。

**实测（回归面）**：桌面 `dev.py check` 48→**49 个会话**全绿，部署哈希 `81f9fc13259d40d1`；iOS 模拟器 `PROBES` 加入 `member_probe` 后 **6 场完整运行通过**（`ios-member_probe: passed`）；`compileKotlinAndroidNativeArm64`/`compileKotlinIosArm64`/`compileKotlinIosSimulatorArm64` 三目标同时通过（JDK 17）。既有 48 场的判据一字未改（只有 `creation_smoke` 按上述缺口**增加**一条 C-i 负例）即全部通过——`siGet` 新增的两支只在名字命中信号/方法表时生效，属性、原生成员与 `set_script(null)` 之后的行为保持原判据。

**边界（尚未证明的）**：`[未验证]` Connections 面板的鼠标点击（#18 仍开，I 组只证明面板的输入数据齐了）；`[未验证]` **持久连接的存盘重开**——M 组只断言了运行时连接记录里 `flags` 的 `CONNECT_PERSIST` 位保住且发射命中，没有把带这一位的连接存进 `.tscn` 再重开读回（`SceneState::pack`/`unpack` 那条路径）；**这一条已由 §5novemdecies 的 f 组关闭**（存盘→释放 `PackedScene`→销毁原场景→`load()`+`instantiate()` 后连接仍在、`flags` 仍在、发射照样命中）。`[未验证]` `_get` 兜底——C# 在属性/信号/方法都查不到时还会调脚本自己的 `_get`（[csharp_script.cpp:1566-1579](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.cpp#L1566)），本层没有对应通道；`[未验证]` 脚本继承链上的 arity（C# 沿 `base_script` 逐层找，我们的方法表是单类表，Kotlin 脚本目前也不继承另一个 Kotlin 脚本）；`[未验证]` `Callable` 的其余方法面（`bind_dead`/`bind_interrupt`/`call_deferred`/`get_argument_type`，M 组只测 `bind`）；`[未验证]` **一条 bind 过的连接**在发射时把绑定尾参追加进同一个 `p_args`、从而落进 Kotlin 闭包的 `SignalArgs`（§5quaterdecies 标注过的那条 `[假设]`；M 组只测 `bind(...).call()` 与 flags 落表，矩阵 6.11 因此只升一半）；`[未验证]` `Signal` 对象**作值**跨界（矩阵 1.13 尾项，本场产出的 `Signal` 只被 `connect/disconnect` 消费过）；`[未验证]` 属性名与方法名同名（`label` 与 `fun label()`）时两条通道的优先级实测；`[未验证]` 真机与 Release 跑 `member_probe`。

## 5novemdecies. 对象与容器进 `@Export`：属性通道第一次承载引用，并且存盘重开后指向新场景 [已验证@B3/#48 2026-11-03]

**结论先行：这一批把属性通道从"四个标量"扩到"标量 + 对象 + 容器"，并第一次跑完 `.tscn` 往返。** 之前 `exportable=false`，`@Export` 只认 `Long/Double/Boolean/String`；现在 `Node2D?`、`Node?`、`RefCounted?` 三只标量对象导出与容器拼法（`List/Map` × 四标量 + 节点/资源元素）都进表，元数据不是照抄而是**跟同一份 GDScript 孪生 `@export` 逐格比对**（`type/hint/usage/hint_string/class_name` 五格双向钉死）。引用寿命与节点寿命是两件事，所以场里分开证：资源用**账本**（`owned_live` 加引擎自己的 `get_reference_count()`），节点用**存盘→销毁原场景→重开→id 必须变**，`CONNECT_PERSIST` 也走同一条往返而不是只读 flag。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| GDScript 的 `@export` 元数据由解析器自己算：标量 ⇒ `hint=NONE`＋空 `hint_string`；`Node2D`/`Node` ⇒ `type=OBJECT, hint=34(NODE_TYPE), hint_string=<类>, class=<类>`；`Resource` ⇒ 同一格但 `hint=17(RESOURCE_TYPE)`；`Array[Node2D]` ⇒ `type=ARRAY, hint=23(TYPE_STRING), hint_string="24/34:Node2D", class=""`；`Dictionary[String,Node]` ⇒ `"4:;24/34:Node"`。每个脚本声明的变量再被 `gdscript_compiler.cpp:2908` 统一加上 `PROPERTY_USAGE_SCRIPT_VARIABLE`，所以 `usage` 恒为 `6|4096=4102` | [modules/gdscript/gdscript_parser.cpp:4810-4831/4945-4955](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_parser.cpp#L4810)、[modules/gdscript/gdscript_compiler.cpp:2908](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_compiler.cpp#L2908)、[core/object/property_info.h:41-105](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.h#L41) | 生成器的 `ExportShape` 与 `parseProperty` 按这张表产出，并且**在配置期就断言 `engine.exportable == (exportShape(type) != null)`**——表与生成面若漂移，Gradle 直接失败而不是运行时才发现。`class_name` 对容器为空不是遗漏：ARRAY/DICTIONARY 属性的元素类只活在 `hint_string` 里 |
| `SceneState::pack` 只做两件事：为**带 `PROPERTY_HINT_NODE_TYPE` 的对象**和 `hint_string` 里声明为 OBJECT 的**元素/值**写 `NodePath`，其余对象原样写；而且**只有 `owner` 指向场景内的节点才会被打包** | [scene/resources/packed_scene.cpp:640-720/964-1085](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L640) | 提示写错就把活对象指针存进 `.tscn`，重开必为 null。首跑 16 条失败里绝大多数是同一件事：`add_child` 不等于 `owner`，第一版没写 `a.owner = bag`，存下来的场景**只有根节点**，于是 `NodePath("A")` 无处可解 |
| `SceneState::instantiate` 把那些 `NodePath` 变回节点的条件是：它通过 `base->get(prop)` 读到的值**确实是类型化容器**（`get_typed_key/value_builtin() == OBJECT` 且 `ClassDB::is_parent_class(class, "Node")`）才做路径转换 | [scene/resources/packed_scene.cpp:673-720](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L673) | 读通道必须交出**类型化**的 `Array`/`Dictionary`。`ArrayValue`/`DictionaryValue` 因此走带类型的容器构造函数（新账格 `typed_array_fail`/`typed_dict_fail`，本场双 0）；否则引擎会把列表当普通 Variant 原样塞回，节点槽位永远是 `NodePath` |
| `Object::set` 在脚本实例答 false 之后**继续往下找**扩展表与 ClassDB，并且**不打任何错误**；`Object::_set_bind` 返回 void | [core/object/object.cpp:203-224](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L203) | 非法写入是**沉默的**，所以"被拒"只能由账本证明：`prop_set_fail` 恰好 +1 且 `prop_set_ok` +0，同时旧值旧引用一字不变（d2/e1–e6 每条拒绝都成对断言这三件事） |
| `PackedScene` 以 `Ref<Resource>` 持有它打包进去的 sub-resource；`load()` 会**重建**一份全新的 | [scene/resources/packed_scene.h:60](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.h#L60)、[core/io/resource_loader.cpp:400](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L400) | "销毁原场景"的负例差点被自己的驱动变量骗过去：局部 `packed` 还活着时四条 sub-resource 全部合法，`is_instance_id_valid` 反过来成立。判据因此改成 `packed = null` 之后再断死，并且**重开后的资源 id 必须与旧的不同**（拿同进程旧 id 蒙混正是评审点名的做法） |
| 连接只有在带 `Object.CONNECT_PERSIST` 时才被 `pack` 写进 `.tscn` | [scene/resources/packed_scene.cpp:1050-1085](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L1050) | 存盘前对 `bag` 连两条：一条带持久位（根自己）、一条不带（Helper）。重开后**只剩带位的那条**，并且 `emit_signal` 两次把 `hits` 推到 5 再到 8，Helper 恒 0——这是 B2 的 M 组明确没测的那一半 |

**本层引用规矩（`PropertyRefs`，四条都进了判据）**：
- **取在写之前，还在写之后**：`siSet` 的顺序是 读值 → `PropertyRefs.take`（每只 `RefCounted` 一条引用，按属主身份登记）→ `property.write` → `PropertyRefs.swap`。写被拒就 `giveBack`，所以**拒绝不花任何引用**，旧值旧账原样留着（d2 实测 `refs=1` 且 `owned_live` 不动）。
- **先给新的、再放旧的**：`swap` 是 new-before-old，所以"把同一个资源再赋给自己"这条路上计数走 1→2→1，**永不为 0**，对象不会在中间被销毁（d2 连写 8 次，`prop_set_ok` +8、`owned_live` 一字不动）。
- **节点不取引用**：`refCountedIds` 先 `NodeAccess.isRefCounted` 过滤。节点属性是**归属**问题（`owner`/`NodePath`），不是引用计数问题，给节点加租约会造出引擎自己没有的寿命。
- **属主死了就全部交回**：租约按 `referenceIdentity` 记，`siFree`/换装走 `OwnedRefs.releaseAll`，所以宿主 `free()`、`set_script(null)`、`set_script(别的)` 三条路都把旧引用还给引擎（d1 三条各自断言 `is_instance_id_valid == false`）。`owned_dropped_on_free` **不是错误格**——它就是这条归还路径的计数，本场 `owned[owned_open=28 owned_released=17 owned_dropped_on_free=11 owned_gone=0 owned_live=0]` 里那 11 全部来自"故意带着租约死掉的宿主"，判据因此是闭合等式 `open == released + dropped_on_free` 且 `owned_gone == 0`。

**驱动** `binding/src/scripts/kotlin/export_holder.kt`（13 只 `@Export`、`@Signal fun joined`、`kotlin_hit`、一组 `kotlin_*` 读回方法，含 `kotlin_style_refs_safe` 这条 `isAlive` 守卫）＋ `test-project/scene/export_probe.gd`（同一份 13 只 GDScript 孪生 `@export`；b/d1/d2/e/f/g/h/j 八组）实测 `EXPORT_RESULT failures=0`、`EXPORT_OK`、退出码 0，全场**恰好 1 条**引擎 ERROR（`g` 组那条故意触发的跨界拒绝，经 `call_deferred` 发出以便驱动活到下一帧），进 `dev.py` 的 `expected_errors["export_probe"]`。要点逐组：**b** 五格元数据双向钉死，只留一条**明写的**偏差：`RefCounted?` 报 `RefCounted`，而 GDScript 的解析器只接受 `Resource`/`Node` 作导出类，所以孪生只能写 `Resource`（三格：`style`/`pack`/`styles`）；**c** 十三格 `can_revert` 全 true，标量回默认，`target`/`style` 回 `null`，`allies`/`buddies` 回**类型化空容器**（不是空 Array——`property_get_revert` 读到的容器类型就是保存与 instantiate 依赖的那个）；**d1** 释放调用方最后一条引用后资源仍活（`refs=1`），替换→旧死、置 null→死、宿主 `free()`→死、换装→死并且新实例读到 null；**d2** 类写错两种方向、Variant 类型写错、INT 无损升 FLOAT 接受、同资源连写 8 次不逐次泄漏；**e1–e6** 容器元素级拒绝（`Array` 里塞 `LabelSettings`、`Map` 值塞资源）各自保留旧值、空容器、INT 进 FLOAT 图、类型化读回 `get_typed_*`、`pack`/`styles` 的替换清理；**f** 上面那张表的完整往返，含 `target = NodePath("A")`、`allies = [NodePath("A"), NodePath("C")]`、`pack = Array[RefCounted]([SubResource(…), SubResource(…)])` 这些**从引擎写出的文本**里读出的形状（打印在 `EXPORT_SAVED_TEXT` 标记之间，不进判据但留证据）；**h** `Script` 级列表与实例级列表逐格相等，方法/信号列表描述 `kotlin_hit` 与 `joined(amount: INT)`；**j** 尾态 `owned_live=0 instances_alive=0 pending_release=0 conn_live=0 script_refs_held=0`、`prop_get_fail=0 container_fail=0 typed_array_fail=0 typed_dict_fail=0 prop_lease_fail=0`、`prop_get_dead` 恰好 +1，`props=` 十三格全部点名（每张表都真的被消费过）。

**Kotlin 侧字段写入的诚实边界（g 组，作为负例写进判据而不是藏起来）**〔**历史形状，已被 §5untriginties 关闭：本段描述的悬垂包装器不再出现，g1 现为正例；原样留档以说明当时为什么这么记**〕：`style = fresh` 是一条 Kotlin 字段赋值，**不经 `set()`**，因此一条租约都不取。实测三件事：① 局部引用一放，引擎对象立刻死，属性通道读回 NIL 并且 `prop_get_dead` +1；② 字段里留下的是一条**悬垂包装器**，任何读它的方法（`kotlin_state`）在跨界处抛 `Godot object … is no longer alive` 并被记进 `boundary`/`boundary_sites`，而同宿主的标量读仍然正常——问题在字段，不在这只实例；③ 用受支持的通道 heals 它：`set("style", null)` 之后同一个方法重新答话。守卫是 `RefCounted.isAlive`（继承自 `GodotObject`），`kotlin_style_refs_safe` 就是它的用法；`Godot.instantiateRef(name, this)` 已经登记**一条属主拥有的**引用，所以字段写这条引用就够（`owned_live` +1，宿主死时交回），不需要再 `retainFor`——第一版做了 `instantiateRef` + `retainFor`，实测 `owned_live` +2，正是那条双记账负例抓出来的。**①②③ 三步的因都在"赋值不取租约"**：写入时访问器把 `take` 放到 `field = value` 之前，三步一次消失，`prop_get_dead` 也因此只可能来自 `Node`/`Node2D` 导出（无引用计数，什么都保不住它），j 组那条 `prop_get_dead == begin + 1` 的不变量改由一个**被释放的 `Node2D`**（赋给 `target`）来满足，见 g2。

**测量陷阱（每条都改成了判据）**：`add_child` 不等于 `owner`；`PackedScene` 自己持有 sub-resource；**GDScript 读回一只 RefCounted 会把引用装进 Variant**，所以 `obj.get("style").get_reference_count()` 恒多算 1，场里改用 `kotlin_state` 的 `refs=`（借用不计数）；4.8-beta2 的属性列表键是 `class_name` 而不是 `class`（读错不是失败而是**整段静默跳过**，b 组第一版就这样绿了）；`RefCounted` 没有 `free()`；`_check(cond, case, detail)` 的 detail 急切求值；`Object.set()` 在 4.x 返回 void，`var x = node.set(...)` 会报"想取 void 方法的返回值"；跨界抛错在 GDScript 里**中止当前函数**，所以那条负例走 `call_deferred` 由下一帧的账本读回。

**实测（回归面）**：桌面 `dev.py check` 49→**50 个会话**全绿（部署哈希 `4801105586574fb9`，`export-probe` 排在 `threaded-load` 之后），`compileKotlinAndroidNativeArm64`/`compileKotlinIosArm64`/`compileKotlinIosSimulatorArm64` 三目标同时通过（JDK 17）；iOS 模拟器仍是 **6 场完整探针通过**，`export_probe` **没有**进 iOS 的 `PROBES`（见下面边界）。生成器那处潜伏 bug 一并修在 `parseMethod`：找参数表右括号时没有"第一次配平就停"，于是 `= queue.size.toLong()` 这种表达式体会在自己的调用里被截断、把 `=` 读成默认参数值——旧脚本没有一条表达式体带括号调用，所以从没触发。

**边界（尚未证明的）**：`[未验证]` **Inspector 的鼠标路径**——对象/资源槽位的拖放、数组/字典的行编辑控件、从 `SceneTree` dock 拖节点进槽；本批证明的是元数据、属性通道、存盘往返与编辑器读的**同一份表**，GUI 验收与 #18 一样仍开着；`[未验证]` 编辑器 UndoRedo 对对象/容器属性的实际点击（3.6 那条绿是机器探针）；`[未验证]` **外部 `.tres` / `PackedScene` / `Script` 作导出类型**（本场只测了场景内 sub-resource，`load()` 的缓存模式与跨资源引用没进判据）；`[未验证]` `@Export` 承载 `StringName`、`Callable`、枚举（矩阵 1.13/1.12 的缺口原样保留）；`[未验证]` `Map<GodotObject, ·>` 与嵌套容器（生成器仍拒）；`[未验证]` `export_probe` 在 iOS 模拟器/真机/Release 上运行（iOS 的 `probe-result.json` 通路要给驱动加探针尾部，桌面哈希与 iOS 哈希因此不同批）；`[假设]` "重开后资源 id 必不同"依赖 `load()` 重建 sub-resource 这条已核对的引擎行为，若改走缓存（`ResourceLoader.set_cache_mode`）该结论不成立，未进判据。

## 5viginties. 引擎 API 由 pinned dump 生成，而不是由人抄：261 个类型化成员、一份覆盖率报告、一条双通道判据 [已验证@B4/#49 2026-11-03]

**结论先行：这一批把"游戏脚本能调用引擎的哪一面"从手写子集换成了从 `godot-api/4.8-beta2/extension_api.json` 生成的表。** `NodeAccess` 里那批手写的 `(class, name, hash)` 三元组仍在，但**每个三元组现在都要先和 dump 对上，对不上就配置期失败**；在此之上新增 `godot.api` 包：9 个引擎类、**171 个方法 + 90 个属性**（另有 179 个方法由属性的 getter/setter 覆盖）由 dump 逐条产出，`.kt` 游戏脚本从此能写 `timer.waitTime = 2.5`、`label.text`、`node.findChild(pattern)`、`res.resourcePath` 而不是只能调本层手写的那几十个。剩下的 262＋51 条不是遗漏，是**带名字的拒绝**，逐条写进 `logs/development/api-coverage.json`。验收方式只有一种：**同一个值经生成的 Kotlin 成员读一次，再经 GDScript 自己的属性/方法对同一只对象读一次，两格必须相等**——`api_probe` 的 B/C/D/E/F/G 六组全是这个形状，它当场抓出两处真缺陷和四条我自己写错的期望（下面逐条；第三处缺陷是复查生成路径的记账时发现的）。

| 引擎事实 | 出处 | 对本层形状的作用 |
|---|---|---|
| `ClassDB::get_method_with_compatibility` 先按 **`p_name`** 查（`members(true).getptr(p_name)`，再查同名兼容表），**哈希只在同名候选里比较** | [core/object/class_db.cpp（`get_method_with_compatibility` 全文）](file:///Users/brian/projects/MMORPG/godot/core/object/class_db.cpp#L466) | dump 的兼容哈希覆盖的是**签名**而不是名字，所以 `is_one_shot`/`has_autostart`/`is_paused`/`is_stopped`/`is_built_in` 共享 `36873697L`、全部 `set_*` bool setter 共享 `2586408642L`。共享**不会**串成另一个方法：名字先定死。这一点不靠推理，`Bf` 用例两只 Timer × 两种布尔模式 × 三格读回逐格比对引擎自己读的 `one_shot/autostart/paused` |
| `MethodBind::ptrcall` 只读 `get_argument_count()` 个槽、不填默认值；`MethodBind::call` 收**参数个数**并替调用方补引擎声明的默认值 | [core/object/method_bind.h/.cpp（`ptrcall` 的定长读取）](file:///Users/brian/projects/MMORPG/godot/core/object/method_bind.h#L188) | 生成的调用**一律走 Variant 路径**（`EngineCall`）。`Node.add_child` 声明 3 个参数（`getNodeArgumentCount` 实测 `args=3 args_child=2 args_count=1`），`get_child(i)` 的 `i` 有默认值 ⇒ 用 `ptrcall` 就得把引擎的默认值抄进生成的函数体；抄错不会报错，只会静默改变语义 |
| `gdextension_variant_get_object_instance_id` 对**非 OBJECT 的 Variant 返回 0**；`Variant::operator ObjectID()` 返回 `_get_obj().id`，对象死后这个 id 仍读得出 | [core/extension/gdextension_interface.cpp:537-543](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L537)、[core/variant/variant.cpp:1549-1557](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1549) | `liveObjectId` 原来把"答案 0"一律记进 `obj_gone`，于是** void 方法返回的 NIL、以及任何"这里根本没有对象"的答案都算一次死对象**。这条格是 8 场已验收场景的判据（`object_list_probe`/`signal_args_probe` 各断 `==2`，`member/boundary/array/…` 各断 `==0`），所以修在绑定里：0 就是没有对象，只有**先拿到非 0 id 再发现不活**才算 `obj_gone`。修完那两场的 2 一字未变 |
| `variant_get_to_type_constructor` 对 `NIL`/`VARIANT_MAX` 是 `ERR_FAIL_V_MSG(nullptr, "Getting Variant conversion function with invalid type")` — **既返回 null 又打一条引擎 ERROR** | [core/extension/gdextension_interface.cpp:728-730](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L729) | `readSignalArgument` 原来对**每种**类型无条件取转换函数，而 `void` 方法的答案就是 NIL ⇒ 每次生成的调用都往日志里塞一条 `ERROR:`（实测 24 条）。判据长在"引擎报错行数"上的驱动从此分不清这条噪音和一次真故障。改成只在 INT/FLOAT/BOOL 三支取 |
| 一个**过期的三元组**不是崩溃也不是静默：引擎打 `Method 'Label.get_text' has changed and no compatibility fallback has been provided.` 并返回 null | [core/extension/gdextension_interface.cpp:1650](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1650) | `J` 用例故意用一个 dump 里哈希对不上的三元组，断的是**这条引擎措辞 + Kotlin 侧 `Missing Godot method`**，且 `dev.py` 把本场允许的 ERROR 行数钉成**恰好 1**。这一条也是 `verifyEngineApi` 存在的理由：漂移要在构建期被抓住，而不是等运行时打印这行 |
| `Timer::stop()` 顺手把 `autostart` 置 false；`Node::find_child` 在 `p_owned` 为真时**跳过没有 `owner` 的孩子**；`Resource::is_built_in()` 对**空 `path_cache`** 返回 true | [scene/main/timer.cpp:129-133](file:///Users/brian/projects/MMORPG/godot/scene/main/timer.cpp#L129)、[scene/main/node.cpp:2013-2015](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L2013)、[core/io/resource.h:147](file:///Users/brian/projects/MMORPG/godot/core/io/resource.h#L147) | 三条**驱动期望**被引擎事实驳回后各自改成断引擎自己的行为：`B` 组必须在 `start()/stop()` **之前**读 `autostart`，并同时断 `autostart_after_stop=false`（两通道都要一致）；`E` 组 `findChild(pattern)` 用引擎默认 `owned=true` ⇒ 运行时 `new()` 出来的孩子没有 owner ⇒ **必须**读不到，另用 `findChild(pattern, true, false)` 读得到；`F` 组不再猜 `builtin`，改成与 `res_f.is_built_in()` 逐字比对。`dev.py check` 的价值就在这里：它把"我以为引擎是这样"变成负例 |

**生成面的数字（`api-coverage.json` 的 `totals`，与二进制自报的 `API_STATS` 逐格相等）**：dump 共 **1069 个类**，本批为 **9 个**建了成员面。其中 4 个成员挂在**已有手写包装**上、以扩展属性/扩展函数产出（`Object→GodotObject`、`RefCounted`、`Node`、`Node2D`），5 个由生成器**产出类本身**并附 `asXxx()` 运行时下转（`Resource`、`CanvasItem`、`Control`、`Label`、`Timer`）。方法 **171 生成 / 612 总**，另有 **179 由属性覆盖**（`get_X`/`set_X` 折成一对 Kotlin 属性，不重复产方法），**262 跳过**；属性 **90 生成 / 141 总**，**51 跳过**。`verifyEngineApi` 另外比对 **22 条手写三元组**。**`RefCounted` 这一行贡献 0 个成员**——它的 4 个方法按规则全归手写包装的引用计数（`init_ref/unreference/get_reference_count/…`），报告逐条留名，所以"9 个类"里真正新增成员面的是 8 个。

**跳过的都是什么（族，不是零散清单）**：`Vector2` 作参数 33 次 / 作返回 32 次，`virtual`（`_draw`、`_process` 这类**要被覆盖**的方法，不是调用目标）31 次，返回一个**本批还没建 wrapper 的类**（`Window`/`SceneTree`/`Theme`/`Texture2D`/`InputEvent`…）19 次，`Variant` 9＋8 次，`NodePath` 参数 7 / 返回 5，`vararg` 7 次，`Transform2D` 7 次，`PackedVector2Array` 7 次，`enum::Side` 类参数 7 次，已在手写包装上 6 次，`RID` 4 次，`Rect2` 4 次。属性侧同一族：`Vector2` 14、`NodePath` 6、`typedarray::NodePath` 4、`Color` 2、`Transform2D` 2，加 4＋4 条"getter 实际返回 `float` 而属性表说的是别的"。**每一条都是一个明确的类型缺口，不是一张沉默的名单**——下一步扩 `Vector2`/`Color`/`Rect2` 这些内建结构体时，`api-coverage.json` 直接给出能收回多少。

**三处真缺陷（前两条由双通道判据抓出，第三条由复查生成路径的记账抓出，都修在绑定而不是放宽驱动）**：
1. **NIL 取转换函数 ⇒ 每次生成的调用打一条 ERROR。** 见上表第四行。修法是把取转换函数下移到真的用它的三支里；`api_probe` 全场因此从 24 条 ERROR 降到 1 条，而那 1 条是 `J` 组故意要的。
2. **`obj_gone` 混计"没有对象"与"对象已死"。** 触发它的正是 `E` 组：`findChild(owned=true)` 返回 NIL，旧代码记一次 `obj_gone`。这条格被 8 场**已验收**的场景当判据，所以它的语义只能收紧、不能放宽；`liveObjectId` 改成先看 id 是否为 0，只有非 0 且不活才计数。收口后 `object_list_probe`/`signal_args_probe` 的 `obj_gone=2`、其余五场的 `obj_gone=0` **一字未变**（这才是"收紧没有改坏别人"的证据）。同时 `I` 组把另一件事断下来：**经死 id 读成员在 `objectOf()` 就抛，引擎从未被调用、Variant 从未被读**，所以 `obj_gone` 本来就该不动——第一场我把断言写成 `==1`，是被这条事实驳回的那一类错误。
3. **`count("api_call_refused")` 记进了一张不存在的格。** `KotlinScriptType.counted` 是一条**没有 default 的 `when` 语句**：未登记的键名不是报错，是**什么都不做**。生成路径的参数拒绝因此计了却看不见——而这正是"判据长在账本上"这条规矩唯一会被悄悄破掉的地方（写代码的人 `count` 了，读日志的人以为没有）。现在补上字段、`when` 分支与 `probeState()` 的输出，`api_probe` 的 `L` 组断它**绝对值 0**：今天生成的每个参数形状都写得出去，非 0 只能是"表里声明了一个边界没实现的类型族"，那正是 `Vector2` 作参数时该有的样子。这条不是运行时行为缺陷，是**账本完整性**缺陷，修法只能靠复查每个 `count()` 的键名有没有对应格。

**驱动** `binding/src/scripts/kotlin/api_store.kt`（15 个方法，A–K 每组一个真实引擎对象）＋ `test-project/scene/api_probe.gd`（同场孪生：每组读完 Kotlin 立刻用 GDScript 的属性/方法读**同一只对象**）实测 `API_RESULT failures=0`、退出码 0、全场恰好 1 条被断言的引擎 ERROR。逐组：**A** 载入＋`API_STATS` 交叉核对；**B/Bf** `Timer` 的 `wait_time`/三个 bool/`process_callback`/`time_left`/`stopped`，含 `stop()` 清 `autostart` 那条与共享哈希的两种模式互不串；**C** `Label` 的 `text`/`horizontal_alignment`（enum 走 INT）/`visible_ratio`/`clip_text`/`uppercase`/`get_class`，加两只**继承自 `Control`** 的 `tooltip_text`/`focus_mode`（生成的是 Kotlin 类链，不是把成员抄第二份）；**D** `Control` 的 `mouse_filter`/`cursor`/`text_direction`/主题覆盖的**加与删**（`has_theme_font_size` 先 true 后 false）；**E** `Node` 的 `findChild` 两向、`isAncestorOf`、`getChildCount`/`getChild`/`getIndex`、`getName`、`getPath`；**F/Fb** `Resource` 的 `resourceName`/`resourcePath`/`isBuiltIn`/`isLocalToScene`/`get_class`/`get_reference_count`，**Fb 专门测"没有外部持有者时 `release()` 真的让对象死掉"**（`before=1 released=true alive=false`），F 则测驱动还持有时不误销（`released=false alive=true engine_valid=true`）；**G** `Object` 继承面，含被保留名规则改写过的那个参数；**H–K** 四条拒绝：`Label` 成员打在 `Timer` id 上、经死 id 读成员、过期三元组、声明类型与引擎答案不符（`Timer.get_wait_time expected STRING but the engine answered FLOAT`），四条都在 Kotlin 内部抛出并被脚本内部捕获 ⇒ `boundary` 全程 0。**L** 逐只归还后读尾态：`instances_alive=0`、`boundary=0`、`obj_gone=0`、`owned_open==owned_released`。每组之间打一行 `API_LEDGER <case> obj_gone= delta= boundary=`，所以任何一格动了都能归到具体用例；本场期望是 `delta` 永远 0，`L` 再断绝对值 0（先动再动回来的跑法过不了这一关）。

**测量陷阱（每条都改成了判据）**：`Timer.time_left` 在 `stop()` 后是 `-1`，不是 `0`；`start(-1)` 用 `wait_time`，所以 `left_positive` 必须在 `start` 之后立刻读；`findChild` 的默认 `owned=true` 让运行时 `new()` 的孩子**注定**找不到；`Godot.instantiateRef("LabelSettings", this)` 登记的是一条**属主拥有的**引用，所以 `F` 组里"释放后仍活"是驱动持有，而 `Fb` 组必须用一只没人持有的；`Resource.is_built_in()` 对未保存资源返回 **true**；`add_child` 声明的是 **3** 个参数；`KotlinScript.probe_state()` 是这一场唯一能读账本的入口，GDScript 侧只能靠它，所以逐用例快照而不是只在尾部读一次。

**实测（回归面）**：**"表漂移 = 构建期失败"本身有一条负例**：把 `NodeAccess.kt:484` 手写的 `Node2D.get_position` 哈希末位 +1，`./gradlew verifyEngineApi` 退出 1 并逐条点名（`NodeAccess.kt:484: Node2D.get_position says 3341600328, the dump says 3341600327`，尾行 `22 hand-written hashes checked against 1069 classes.`），改回后 BUILD SUCCESSFUL。同一批还跑 `dev.py verify-rebuild`（编辑器持着工程时改码重编译：`revision-original/changed/restored` 三段通过，部署哈希回到 `34e092b7399cb608`）与 `dev.py verify-failure`（两类坏源码被拒且**已部署版本不变**）。桌面 `dev.py check` 50→**51 个会话**全绿（部署哈希 `34e092b7399cb608`，`api-probe` 在场，`dev.py` 对这场既白名单那条引擎措辞、又要求**恰好 1 条** ERROR，并把 `API_STATS` 与 `api-coverage.json` 逐格比对）；iOS 模拟器 **6→7 场完整探针通过**（`api_probe` 进 `PROBES`，同一个 `validate_scene_output` 通路，生成的表在 ARM64 模拟器的引擎上跑）；`compileKotlinAndroidNativeArm64`/`compileKotlinIosArm64`/`compileKotlinIosSimulatorArm64` 三目标 BUILD SUCCESSFUL（JDK 17）⇒ 生成面在四个目标同一份输入。

**边界（尚未证明的）**：`[未验证]` **1069 类里其余 1060 类**——本批的 9 类是"游戏脚本最先碰到的"，扩面是**逐类**的活，`api-coverage.json` 已经给出每类能收回多少条；`[未验证]` `Vector2`/`Color`/`Rect2`/`Transform2D`/`NodePath`/`String` 数组等内建结构体跨界（这是 262 条跳过的主族，也是下一批的靶子）；`[未验证]` `virtual` 那 31 条：引擎的 `_draw`/`_process` 类方法作为**调用目标**没有意义，但"Kotlin 脚本能不能覆盖引擎的 virtual"是另一件事，走的是脚本表通道，本批没测；`[未验证]` **静态方法**（3 条 `static (no receiver)` 被拒）与 `ClassDB` 构造；`[未验证]` `ptrcall` 快路径的性能对比——现在所有生成的调用都付一条 Variant per argument，与 GDScript 同级，但没有数字；`[未验证]` 生成的属性进 **Inspector**（这里生的是**引擎自身**的属性面，脚本 `@Export` 面是 B3 的事，两者不是一回事，别混着宣称）；`[未验证]` 真机与 Release 跑 `api_probe`（模拟器已绿，设备未配对）；`[假设]` `EngineCall.double` 接受 INT 升 `Double` 只对"当前恰好是整数的 `real_t`"这一条成立，尚未穷举哪些 getter 真的这么答。

## 5unviginties. 脚本源码改由分词 + 声明语法分析读：逐行文本子集退役，拒绝项变成跑过的负例 [已验证@B5a/#50 2026-11-03]

**结论先行：`binding/script-tables.gradle.kts` 不再逐行匹配文本，它先把整份 `.kt` 变成带 offset 与行号的 token 流，再按**声明**读。** 这一批改的是**限制的来源**。此前"签名必须写在一行""每一行至多一个 `{` 或 `}`""字符字面量整份文件被拒""插值里不能出现引号""不能有顶层或 `private` 辅助声明"这些条款里，**没有一条来自 Godot**——引擎只知道 `MethodInfo` 里那三个字段，它不关心参数列表在源码里换了几行。它们全部来自一个不会跨行的扫描器：`substringBefore("(")` 无法知道参数列表在哪里结束，逐行数花括号无法知道一个 lambda 的 `{` 属于谁。B5a 之后，这些规则连同它们需要的四个 helper（`stripComments`、`maskStrings`、`splitParameters`、`canonicalType`）一起从文件里消失，取而代之的是 `tokenize`（[binding/script-tables.gradle.kts:705](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L705)）加 `Cursor` + `parseClassShape`/`parseFunction`/`parseExportProperty`/`buildScript`（同文件 :1084/:1295/:1420/:1636）。

**这不是类型解析，而且刻意不是。** 分析器只回答"这里声明了什么"：哪个类、导自哪个基类、哪些成员带 `@Export`/`@Signal`、每个签名的参数名/类型/arity。这些全是**关于声明的事实**，一次文件内的扫描就够。方法体里的调用由**同一个 Kotlin 编译器**负责——同一份 `.kt` 就编进这个二进制，所以体内一个不解析的调用是编译失败，不是生成期猜测；这条等价关系是"不建类型解析器"的全部依据。反过来，需要类型推断才能回答的问题一律**点名拒绝**而不是猜：继承链（"这个类从另一个脚本类继承了哪些成员"要读全文件集）、第二个基类到底是 interface 还是类、泛型实参。

| 退役的逐行规则 | 新读者靠什么回答 | 实测它的用例 |
|---|---|---|
| 参数列表必须单行（`substringBefore("(")`） | `readType` 在括号组里逐个读 `name: Type`，直到配平的 `)` | B：`kotlin_spanned(first: Long,⏎ second: Long,⏎ third: Long,)` — 值 9、表里三参 `first/second/third` 全 INT、返回 INT、`Callable.get_argument_count()==3`（**尾随逗号合法**，这是 Kotlin 允许而旧读者必拒的形状） |
| 每一行至多一个 `{` 或 `}` | `skipGroup()` 数**括号深度**，与行无关 | C：`map { }`/`filter { }`/返回 lambda 的 lambda/带花括号的 `when`/`when` 分支里的插值 — 三个 seed 的**整串文本**逐字节比对，不是"没崩" |
| 字符字面量整份文件被拒（一个 `'` 就能让扫描器错位） | `scanCharLiteral` 与 `scanStringLiteral` 是两条独立支路，`'` 不再被当成引号 | D：`val delimiter = ','` |
| 插值里不能有引号；三引号串不在子集内 | `skipInterpolation` 递归处理串内的串/字符面量/注释，`plain` 标记留在 token 上 | D：`"value=\"${secret}\""`、三引号 banner、文本里的 `{` |
| 表达式体不能含 `{`（旧 `parseMethod` 的头注点名过这一条） | 表达式体是"到下一个成员开始或体边界为止"的 token 区间 | E：`fun kotlin_brace(): String = "{"` 答 `{` |
| 顶层与 `private` 辅助声明被拒（"a nested declaration at brace depth N"） | `parseScriptSource` 认出 `fun`/`val`/`var`/`object`/`interface`/`typealias` 后 `skipMember()` 跨过；`private` 只是 modifier | F：`for`、一行 `try/catch` 表达式、`private fun secretPlus()`、顶层 `syntaxTag()` 三处调用同一答案；G **反向**断言 `kotlin_hidden`/`syntaxTag` 在 `has_method`、`get_script_method_list()`、`Object.get_method_list()` 三处都不出现 |
| 注解必须与声明同行 | `readAnnotations` 读 `@Name(…)` 的完整 token 区间 | H：`@Export(\n range = "0.0,10.0,0.5"\n)` 跨三行仍公布 `PROPERTY_HINT_RANGE` + `hint_string="0.0,10.0,0.5"` + `PROPERTY_USAGE_SCRIPT_VARIABLE`；I：跨行 `@Signal` 的两参名字/类型进信号表 |

**换读者的判据是"先对拍、再换形状"**，因为这一批的真正风险不是新形状跑不通，而是**旧脚本在新读者手里悄悄变表**：先用旧解析器（HEAD 版本，留在 `/tmp/old-script-tables.gradle.kts`）跑一遍 19 份既有脚本源，产表存 `/tmp/b5-tables-old`；换上新读者再跑一遍存 `/tmp/b5-tables-new`；`diff -rq` 到 **IDENTICAL** 之后，才允许加入第 20 份 `binding/src/scripts/kotlin/syntax_store.kt`。对拍在前、新用例在后，顺序本身就是判据——反过来的话，一次错位会被"新形状确实跑通了"掩盖掉。

**三处读者 bug 全都是"读者"的**，其中最后一条是这一批最危险的：

1. **`skipGroup()` 必须**站在**开括号上调用。** 三处调用点先 `pos++` 再调，深度因此从 2 起算，19 份文件全报同一条假拒绝。这类症状值得记名：**新读者把每一份旧文件都拒了**，看起来完全像"规则写严了"，实际是索引错位。
2. **`bodyStart` 要在跨过 `{` **之后**取。** 取早一位，成员循环的第一个 token 还是类体自己的开括号——解析器站在声明边界**之内**而不是之上，与第 1 条是同一类错位：错的不是规则而是索引，报出来的却像规则变严了。
3. **`readExportRange` 用 `null` 同时表示"没写 range"和"这里要拒绝"。** 于是**每一个裸 `@Export`**（工程里绝大多数属性都是裸的）都把整个文件丢掉且**一声不吭**：19 份文件只剩 3 张表，因为当时的判据是 `report.hasProblems()`，那是**跨文件**的一张报告，第一个文件失败后其余文件被静默跳过。修法是 `""` 表示"没写"、拒绝走**每文件**的 `Cursor.failed`（[:818](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L818)），并在 `parseExportProperty` 里显式 `if (c.failed) return null`（:1436）。这是 §5viginties"编译不等于运行"的**生成期版本**：**生成器成功但少了 16 个类，一样是零报错**——所以"报告是不是每个文件各一份"这种看起来只是工程美学的选择，实际决定了漏项能不能被看见。

**拒绝项从"头注里的话"变成"跑过的负例"**：`python3 dev.py verify-generator`（[dev.py:468](file:///Users/brian/projects/MMORPG/godot-kotlin/dev.py#L468)）逐条把一条声明写成临时 `.kt` 放进脚本源目录、跑 `:generateScriptTables`，断三件事：**退出码非 0**、**`tmp_<case>.kt:<行>: <规则措辞>`**（措辞是断言的一部分，规则漂移会在断言上响）、**已部署 dylib 与 `test-project/scripts/*.kt` 逐字节不变**（[:449](file:///Users/brian/projects/MMORPG/godot-kotlin/dev.py#L449) 前后各取一次 digest）。十六条实测行号：`default-argument`:8、`overload`:9、`primary-constructor`:7、`annotation-typo`:8、`unknown-annotation`:7、`second-script-class`:11、`script-inheritance-chain`:7、`nested-container`:8、`int-parameter`:8、`varargs`:8、`generic-class`:7、`generic-method`:8、`init-block`:8、`companion-object`:8、`unclosed-comment`:8、`interpolated-export-default`:10。**两条配套判据缺一不可**：**正向控制**——同一生成器拿到一份合法文件必须出表（`generator-accepted-shapes`: `21 source file(s) → … SyntaxStore(7 methods, 3 properties), TmpAcceptedShapes(3 methods, 1 properties)`），否则"把每个新文件都拒掉"这种坏法也能骗过十六条；**一条走完整 `dev.py build` 的部署拒绝**——只有生成任务通过时，"产物不变"可能只是产物压根没被碰。

**本批新增一条守卫（同名重复）**：`buildScript` 里加 `declaredNames: HashMap<String, Tok>`（[:1652](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L1652)）。此前两次同名声明会静默生成两张同名表项，而 `ScriptClass.lookup` **只按名字**，于是第二个体永远跑不到——这是"作者写了、表里有、引擎不叫"的三无事故，且新读者让跨行重复比旧读者更容易写出来。现在生成期拒绝并点名第一次声明的行（`kotlin_add` is declared twice in `TmpOverload` (first on line 8)）。注意这条拒绝**不是说**重载不行，而是说清今天缺什么：调用点带 arity、分发表按名字键，缺的是运行时的 `lookup(name, argcount)`，随 B5c 一起补。

**驱动** `test-project/scene/syntax_probe.gd`（A–J）实测 `SYNTAX_RESULT failures=0`、退出码 0、无意外 ERROR。I 组把跨行 `@Signal` 的完整生命周期走完：`connect`（`Error`，断 `== OK`）→ 两次发射各命中一次且参数为 `5/"note"`、`7/"again"` → `disconnect` → 第三次**处理方一次不跑而属性体仍在计数**（`emissions == before + 3`）。**本批当场修掉驱动自己的一处错，症状值得记**：4.x 的 `Object::disconnect` 返回 **void**（`Signal.connect` 返回 `Error` 是另一件事），第一版写成 `var disconnect_error = store.disconnect(...)` ⇒ `SCRIPT ERROR: Trying to get a return value of a method that returns "void"`，整个 `_signal()` 在断言之前中止，而**最后一行打印的仍是 `SYNTAX_RESULT failures=0`**。"绿在 `failures` 上却没跑到最后一条"是这一层驱动的固有陷阱，唯一的补救是判据不只看 `failures`：`dev.py` 的 `validate_scene_output` 对本场**没有** `expected_errors` 白名单，所以那条 SCRIPT ERROR 让 `dev.py check` 直接失败——这条判据这次真的接住了自己写驱动的人。

**实测（回归面）**：桌面 `dev.py check` 51→**52 个会话**全绿（`syntax-probe: passed` 在场，部署哈希 `ea0391c54ebc1ca4`）；其余场次的账本判据**逐格复核过没有漂移**（各驱动断的是绝对值，动了就红）：`boundary-probe` `obj_gone=0 name_fail=0 container_fail=1`、`member-probe` `obj_gone=0`、`object-list-probe`/`signal-args-probe` `obj_gone=2`、`array-probe` `container_fail=4`、`api-probe` `api_call_refused=0`、`export-probe` `prop_set_fail=10`，而 `syntax-probe` 全场零引擎 ERROR（本场**没有** `expected_errors` 白名单，任何一条意外打印都会红）；`syntax_probe` 走 `probe_result.finish` 进 `ios_simulator.py` 的 `PROBES` ⇒ **7→8 场完整探针通过**（第一场 iOS 就抓出这个尾态判据没接上：不走共享 finisher 就没有 `user://probe-result.json`，`probes` 只报 `got None`——桌面的"退出码 + 标记"在移动端不构成验收）。`dev.py verify-rebuild`（编辑器持着工程时改码重编译，`revision-original/changed/restored`）与 `dev.py verify-failure`（两类坏源码被拒、**已部署版本不变**）复跑通过；`compileKotlinAndroidNativeArm64`/`IosArm64`/`IosSimulatorArm64` 三目标 BUILD SUCCESSFUL ⇒ 新读者在四个目标同一份输入。

**边界（尚未证明的）**：`[未验证]` **继承链**（B5b，矩阵 2.4）——`resolveBase` 今天只认 `GodotScript`/`Node2D`，跨文件合并继承成员、链上 arity 一起收都还没做，本批只把它钉成点名拒绝（**这一条已被 §5vigintiduæ/#51 越过，保留在此只记录 B5a 当时的边界**；链上不同 arity 仍是拒绝，归 B5c）；`[未验证]` **默认参数与按 arity 的重载**（B5c，2.5/2.6）——运行时缺 `ScriptMethod.requiredCount`、`frame.hasArgument(i)`、`lookup(name, argcount)` 与新格 `arity_ambiguous`，且 `MethodInfoTable` 公布的 `default_argument_count` 目前固定 0，即"表里说没有默认值"是**谎报**而不是空值；`[未验证]` **多文件同一个类**（2.3）的结论；`[未验证]` **两个基类里哪一个是 interface**（同上，靠类型解析）；`[未验证]` `@Suppress`/`@Deprecated` 判为"惰性注解"跨**所有**形状都成立——理由只覆盖"注解不改声明的形状"，`@Suppress("UNCHECKED_CAST")` 与类型解析耦合时没验过；`[未验证]` **泛型方法/泛型类的实参**今天一律拒，"Kotlin 允许但表无法表达"的具体面（`reified`、协变逆变）没逐个测过；`[假设]` **token 级拒绝的行号一定落在作者看到的那一行**：`failAt(token, …)` 用的是被拒绝声明的 token，十六条各断了一行号，但一处"拒绝发生在正确的 token 上"（行对而列指错成员）没有独立判据；`[未验证]` Inspector 与编辑器 GUI 面**未因这一批改变**——参数列表换行不改变任何引擎可见元数据，但这一点是靠"逐字节对拍"证明的，不是靠鼠标点的。

## 5vigintiduæ. 脚本类之间可以继承：三趟全文件集扫描把父类成员并进子类的表 [已验证@B5b/#51 2026-11-03]

**结论先行：`:generateScriptTables` 现在读的是**整个脚本源目录**，不是一份一份孤立文件。** `: GodotScript()` 与 `: Node2D()` 之外第一次出现第三种合法基类：**另一个脚本类**。`ChainBase` → `ChainMiddle` → `ChainChild` 三份文件，叶子拿到的是**并起来的表**：9 个方法、7 条属性、以及一条它自己从没写过的 `chain_pinged` 信号——因为引擎只读**一张摊平的表**（`get_script_method_list()` 分不清哪条是并进来的），而 Kotlin 作者已经在源码里用 `open`/`override` 回答了"谁替换谁"。**这仍然是声明级答案，不是类型解析**：合并只需要"每个类声明了什么、按名字谁覆盖谁"，而名字与 `override` 关键字都在文件里；需要类型解析才能回答的（接口与第二个基类、泛型实参、同名不同 arity 到底选哪个体）照旧点名拒绝。

| 生成器的三趟 | 位置 | 回答什么 |
|---|---|---|
| 头一趟：只读**文件头** | [`parseScriptFile`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L1265) → `FileShape`（:1251） | 类名、`modifiers`、导自谁、包名。成员体一律不解析，因为"这个类能不能进链"不该被它自己的方法签名卡住 |
| 第二趟：定链 + 建表 | [`resolveChain`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L1351) → `Chain(baseType, parent, ancestors)`（:1341），再 [`buildScript`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L1779) | 沿 `index: Map<类名, FileShape>` 迭代走到引擎根；**引擎基类取自链根**（`GodotScript`→`Object`、`Node2D`→`Node2D`），于是"`Node`/`Node2D` 导出要求宿主是 Node 派生脚本类"这条规则自动从根流到叶子；每条声明由 `ownedBy`（:1940/:1946）钉上**拥有者、文件、行号、是否 `open`/`override`** |
| 第三趟：合并 | [`mergeInherited`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L1974) | 祖先的方法/属性/信号按**近者优先**并进子类的表，`stateMethod` 合并后重算，`@Signal` 同时进方法表与信号表（`signalNames` 去重） |

**运行时一行没改**，这是这一批最重要的结构性事实：叶子的表里已经躺着 `ScriptMethod("base_only", …)` 与 `ScriptSignal("chain_pinged", …)`，调用照旧发 `state.user.<name>(args)`，而 Kotlin/Native 对 `user` 的动态调用**本身就是虚分发**。所以 `base_tagged()`——叶子从未提及、体在根里、体内调 `greet()`——在 `ChainChild` 节点上答 `tier=1/child`、在根节点上答 `tier=1/base`（`chain_probe` C 组）。祖先的 `private fun chain_secret()` 不在**任何**表里（私有成员在 `buildScript` 就被 `skipMember()` 跨 over），因此子类既不可能遮蔽它也不会经它到达：G 组在 `has_method`、`get_script_method_list()`、`Object.get_method_list()` 三处反向断它的缺席。**"没有运行时代码"不等于"没有代价"**：合并把检查全部推到构建期，所以每条拒绝都必须有负例，见下。

**九条链上拒绝，每条都是跑过的负例**（`python3 dev.py verify-generator`，实测 `logs/development/generator-refusals.json` 26 键；链用例写**两份**文件，所以断言把措辞在**该用例写过的每一份文件**里找，行号取报告指向的那一份）：

| 拒绝 | 为什么不能靠猜 | 实测（文件:行） |
|---|---|---|
| 父类既不是引擎基类也不是脚本源里的类 | 只能靠文件集里的类名表；猜一个基类等于猜整张表 | `tmp_chain_missing_base.kt:7` |
| 父类没写 `open`（final） | Kotlin 也拒绝，但编译器报错点在后继阶段；这里的职责是把"哪一份文件的哪一行声明了 final"一起报出来 | `tmp_chain_final_base.kt:7` |
| 链成环（A→B→A，两边都 `open`） | 迭代走链而不是递归，走到已在链里的类名即停；否则是 JVM 栈溢出而不是开发者可读的一行 | `tmp_chain_cycle_b.kt:7` |
| 子类重声明父类的 `open` 成员却不写 `override` | 名字相同、签名相同 ⇒ 表里只能有一条，作者意图（替换 or 冲突）无法从形状判断 | `tmp_chain_shadow_no_override.kt:8` |
| 子类对父类的 **final** 成员写 `override` | 与上一条是同一格的两面：写 `override` 而父类没 `open` 同样没有可替换的体 | `tmp_chain_override_final.kt:8` |
| ~~同名不同签名（arity 不同的重载）~~ | **本行已被 §5vigintitres 取代**：当时分发表只按名字键控，两个体只能有一个应答，所以先拒绝。B5c 补上 `requiredCount`/`hasArgument(i)`/`resolve(name, count)` 后，这条形状改为**接受**（窗口不相交即可），负例退役成正向控制 `accepted-chain-windows`；重叠的那一侧现在由 `chain-overload-windows-overlap` 拒绝 | ~~`tmp_chain_arity_clash.kt:8`~~ |
| 继承的 `@Export` 被改成不同形状（类型或 `val`/`var`） | 一条属性表项不能既是 `Long` 又是 `String`、既只读又可写；`usage/hint/class_name` 三格也就无从取谁的 | `tmp_chain_export_shape_clash.kt:8` |
| 子类重复声明继承来的导出且无 `override` | 继承项**已经**在子类表里；再声明一次等于两份默认值、两个 Inspector 行 | `tmp_chain_export_no_override.kt:8` |
| 子类 `override` 父类的 final 导出 | 与成员面同构，但代价是 Inspector 少一行而不是少一个方法 | `tmp_chain_export_override_final.kt:8` |
| `abstract`/`sealed` 脚本类 | 生成的状态体要 `pkg.ClassName()` 实例化，正是这两个修饰符禁止的事；可继承的基类写成 `open class` + 真实体 | `tmp_abstract_script_class.kt:7` |

正向控制同批跑两条（**没有正向控制，拒绝清单也能被"把每个新文件都拒掉"骗过**）：`TmpAcceptedShapes(3 methods, 1 properties)` 与 **`TmpAcceptedChainChild(3 methods, 2 properties, inherits TmpAcceptedChainRoot)`**——数字就是判据：3 方法是子类两个 + 根的一个，2 属性是子类导出 + 根导出，而根里那条 `private fun tmpRootOnly()` 没被并进来（并进来就是 4）。

**顺带修掉一处潜伏 bug，它是继承的前置**：`render()` 此前对**每一条**属性生成 `user.<name> = <literal>`，于是 `@Export val` 在生成的 `init` 里给自己的 `val` 赋值 ⇒ 编译期 `Cannot assign to 'tag': it is immutable`。改成只对可写属性发（[:2282](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L2282)）。这条为什么属于本批：**只读导出只有被继承时才会暴露**——根上写 `@Export val tag`、叶子从不提它，而叶子的表里必须有它，`chain_probe` E 组逐格比对 `type/hint/hint_string/class_name/usage` 之后断"写它被拒"（`prop_set_ok=8`、`prop_set_fail=1`，判据取账本差值而非引擎措辞）。

**两条教训记在这里，因为它们都不是生成器的错**：
1. **`get()` 交回的 Variant 自带一条引用。** 生命周期判据不能从 GDScript 侧 `node.get("badge")` 读——第一版 `chain_probe` H 组因此报出 3/3 而不是 2/1。改成 Kotlin 侧读字段（新增 `fun badge_count(): Long = badge?.referenceCount ?: -1L`），并让驱动放掉自己的引用，实测 −1 → 2 → 1 → −1。这与 `signal_args_probe`/`object_list_probe` 早已付过的学费是同一笔。
2. **`Object.set()` 在 GDScript 里取值即报错。** `var refused: bool = child_node.set("tag", …)` 触发 `SCRIPT ERROR: Trying to get a return value of a method that returns "void"`，函数在断言之前就中止——而 `failures` 仍是 0。绑定那边 `Object::set` 确实答 `false`，但这条拒绝只能由账本证明（`prop_set_fail` 差值 + 值没变），与 4.x `disconnect` 返回 void 是同一类驱动自身错误。

**加源必须过老判据，这条当场红过一次**：`scene/phase1l.gd` 的 L-c 会挂载 `res://scripts/` 下**每一份** `.kt`，断"每份文件报出自己的类名"且**两个文件不得解析到同一个类**。链上三个类最初只有叶子带 `script=`，于是 `chain_base.kt` 与 `chain_middle.kt` 都答空 ⇒ 3 failures。修法是让链上每一层的 `kotlin_state()` 都以自己的 `script=ChainX` 开头再拼 `super` 的文本，于是叶子的快照是 `script=ChainChild script=ChainMiddle script=ChainBase tier=1 … greet=child … note=middle hits=0 extra=0`（三段都命名自己，`script=` 取第一次出现＝叶子）。顺带记一条**测量卫生**：`phase1l` 依赖 `GODOT_KOTLIN_MANUAL_LOADER=1`（`Entry.kt:90`），手工裸跑该场景会多出一个自动 loader，未注册路径的 `_load` 尝试从 1 次变 2 次，L-d 的 `load_unbound +1` 就假红——`dev.py` 里 `manual=True` 才是该场景的跑法。

**判据顺序仍是"先对拍、再换形状"**：20 份既有脚本源在 HEAD 读者与新读者下产表 `diff -rq /tmp/b5b-tables-old /tmp/b5b-tables-new` ⇒ **IDENTICAL**（含 registry），此后才加入三份链源。风险不是新形状跑不通，而是**旧脚本在新生成器手里悄悄变表**。

**实测（回归面）**：`dev.py check` 52→**53 个会话**全绿（新增 `chain-probe: passed`，部署哈希 `15dadbdd454dd87d`；`regression-1l: passed` 在场）；`chain_probe`（A–J）`CHAIN_RESULT failures=0`、全场**零**意外引擎 ERROR（本场无 `expected_errors` 白名单），账本 `arity_ok=2`、`prop_set_ok=8 prop_set_fail=1`、`props=allies:3,badge:4,tag:4,target:3,tier:6`、`sig_emits=2`、`hits=badge_count:7,base_only:4,base_tagged:2,chain_pinged:2,child_method:2,describe:4,kotlin_state:9,middle_only:2`，走 `probe_result.finish` ⇒ iOS `PROBES` 8→**9 场完整探针通过**（`ios-chain_probe: passed`，尾态 `instances_alive=0 script_refs_held=0 pending_release=0 owned_live=0 conn_live=0`，`owned_open=1==owned_released=1`）；`verify-generator` 25 条拒绝 + 2 条正向控制 + 1 条全流水线拒绝；`verify-rebuild`/`verify-failure` 复跑通过；`compileKotlinAndroidNativeArm64`/`IosArm64`/`IosSimulatorArm64` 三个交叉目标 BUILD SUCCESSFUL（JDK 17）。

**边界（尚未证明的）**：`[未验证]` **继承导出的 GUI 面**——Inspector 是否把叶子节点的 `tier`/`target`/`badge` 行列出来、能不能编辑、`val tag` 在 Inspector 里是否只读，本批只证明了**属性通道**（脚本级与实例级列表逐格相等），没点过鼠标；`[未验证]` **继承导出经 `.tscn` 存盘重开**（B3 的存盘往返只覆盖 `ExportHolder` 自己的导出）；`[未验证]` **`get_base_script()` 语义**：链上的类仍答**引擎基类**（`ChainMiddle` 答 `Node2D`），因为表已摊平、运行时不沿链走——这与 GDScript/C# 的"脚本基类"不同，若编辑器要靠脚本链推导继承属性，这里是对不齐的第一现场；`[未验证]` **深链与菱形**：只验过三级线性链，`resolveChain` 的环检测在 4 层以上、以及"两份文件声明同一个类名"以外的重复形状没测；`[未验证]` **`super.` 调用图**：除这三个体外，"祖先体内调自己的私有辅助"这类形状没有独立用例；`[未验证]` **链上 arity 的另一半**——同名**同**签名的继承已实测（`base_only` 的 `get_argument_count()==1`），不同 arity 现在是拒绝而不是分发，真正的按 arity 分发归 B5c（矩阵 2.5/2.6）；`[未验证]` 移动端只跑到模拟器，真机与 Release 仍开；`[假设]` 合并顺序（先声明序、后继承序）就是 Connections 面板与 Inspector 的列出顺序——表顺序由 `mergeInherited` 的数组顺序决定并已实测其内容，但"编辑器按数组顺序显示"没在编辑器里验过；`[未验证]` **形状相同但提示不同的继承**：方法签名只比参数**类型**与返回类型（参数名不比，Kotlin 允许 `override` 改名，表发布赢家的拼法），属性形状只比**类型与 `val`/`var`**（`range`/hint 不比），所以子类带着自己的 `range` 写 `override` 就能盖掉祖先的提示，这是否等于 C# `[Export]` 的隐藏行为没验过，也没有用例断"祖先的 hint 消失"是想要的语义；`[未验证]` **声明层合并的天花板**——合并靠作者写的 `open`/`override` 而不是类型解析，因此"Kotlin 合法但表无法表达"的链形状（继承来的类型写成 typealias、带泛型实参）没有对应拒绝也没有对应用例。



- **（M2-B 的第一道坎，spike 1 之后新确认）一个 `.kt` 路径怎么变成 `Script` 资源：GDExtension 侧目前没有通路。**
  `[已验证@4.8-beta2 快照 + 本地源码]` 三条依据：
  1. `ScriptLanguageExtension` 的 60 个方法里**没有 `_load`/`_unload`/`_can_instantiate`**，只有 `_reload_all_scripts`/`_reload_scripts`/`_reload_tool_script`；`ScriptLanguage::has_source_code()` 是纯虚（[script_language.h:159](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.h#L159)），但 `ScriptLanguageExtension` 里没有对应的 `load` 实现可转发。
  2. 真正决定"`res://x.kt` 能不能加载"的是 `ResourceFormatLoader`：GDScript 在 [modules/gdscript/register_types.cpp:147](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/register_types.cpp#L147) 用 `ResourceLoader::add_resource_format_loader`（[resource_loader.h:263](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.h#L263)）注册自己那个 **C++ 子类**。
  3. 快照里**只有 `ImageFormatLoaderExtension`，没有 `ResourceFormatLoaderExtension`**（`FormatLoader` 命中的类：`ImageFormatLoader` / `ImageFormatLoaderExtension` / `ResourceFormatLoader`）。`ResourceLoader.add_resource_format_loader` 虽然暴露在 scripting API，但参数是 `ResourceFormatLoader`，扩展没有可继承的基类 ⇒ 拿不到一个能被引擎识别的 loader。
  叠上 §3bis 第 1 条的"`PackedStringArray` 返回槽无法填充"（`_get_recognized_extensions` 只能空），语言扩展连"我认 `.kt`"都没办法声明。**这两条合起来是第一个真实的第三类候选**。M2-B 开工前要先定路线，两个选项各有代价：
  - (a) 小范围引擎补丁：补 `ResourceFormatLoaderExtension`（照 `ImageFormatLoaderExtension` 现成模式）或给 `ScriptLanguageExtension` 加 `_load`。补丁面小、有先例，但会让我们偏离官方构建，需要维护。
  - (b) 改载体：内置模块 `modules/kotlin`（GDScript/C# 自己就是这么做的），通路天然存在，代价在构建分发。
  `[已验证@spike 2]` **绕过实验已做，且把这条缺口的影响面缩小了**：`KotlinScript.new()` + `Node.set_script()` 全程不经 `ResourceLoader`，M2-A 的判据（`NOTIFICATION_READY` 进 Kotlin、方法可调用、可摘可挂）完整成立 ⇒ **缺口只挡"从磁盘把 `.kt` 变成 Script 资源"，即 M2-B 的导入通路，不挡语言与实例机制**。所以 `[假设]` 判定门槛收窄成一句：**M2-B 开工前**先实测"引擎在 `_get_recognized_extensions` 返回空数组时是否仍能通过别的通路（`_create_script` + 手工 `ResourceLoader` 注册）加载 `.kt`"，只有确认无解才谈 (a)。**不许提前开工 (a)**——spike 2 之后仍然没有任何一条 §6.4 触发条件成立。
  `[已验证@spike 4，2026-11-01]` **上面第 3 条依据与"拿不到可被引擎识别的 loader"这句结论一起作废**。4.8-beta2 把 `ResourceFormatLoader` **本身**注册成了可实例化的 RefCounted ClassDB 类（`extension_api.json`：`is_instantiable=true`，11 个 `_` 前缀虚方法，`_load` required），`ResourceLoader.add_resource_format_loader()` 收的就是它 ⇒ 我们自己派生的 `KotlinFormatLoader` 直接被引擎识别、被调用、加载出 `Script`；`logs/spike4-phase1f.log`（GDScript 版，先证明这是引擎能力而非 Kotlin 能力）与 `logs/spike4-phase1g.log`（Kotlin 版）都是 `failures=0`。**残余缺口只有一条，且不在主路径上** `[已验证]`：`PackedStringArray` 仍无法由扩展写出（**范围到此为止**：`Array`/`Dictionary` 可以，见 §5bis） ⇒ `_get_recognized_extensions` 只能空 ⇒ `ResourceLoader.get_recognized_extensions_for_type("Script")` 里没有 `kt`、编辑器"识别扩展名"那一层看不到 Kotlin。这条缺口的**功能性影响已被实测限制**：路径识别走 `_recognize_path`（`resource_loader.cpp:64-67` 早退）、`_exists` 走引擎默认（** `[当时已验证，现已被 §5vigintiquattuor 取代：去源码的发布包里这个默认值会说谎，注册表成为唯一答案]`**）、加载照常成功，M2-B 的"从磁盘到 Script"不依赖它。**(a) 补丁与 (b) 改载体都不必开工**：§6.4 的第三类候选在此降级为"编辑器枚举可见性"这一条待观察项，若后续 M3/M3-F（编辑器新建 `.kt`、补全列表）确实需要非空 `PackedStringArray`，届时再按 §6.4 规则 2 提**窄补丁**（补 `packed_string_array` 的 new/append proc，比补一个 loader 基类更小）。
- `EditorAdapter`（`script_language_extension.h:294`）依赖 `TOOLS_ENABLED`；`extension_api.json` 里这 60 个方法有多少在 extension 的 `get_virtual_func` 名称表里可达，**还没逐个核对**（编辑器补全/模板/调试相关的那批尤其要确认）。
  `[已验证@spike 1]` 补充两点，可减少这轮核对的量：60 个里 **55 个带 `is_required`**，非 required 的只有 `_get_doc_comment_delimiters`、`_create_script`、`_has_named_classes`、`_get_recognized_extensions`、`_preferred_file_name_casing` —— 不实现非 required 的虚方法引擎不报错（走默认值），不实现 required 的会打 `Required virtual method … must be overridden`；而 §3bis 第 1 条"不写槽=默认值"意味着 **required 的也可以用 no-op 注册消掉告警**（`_debug_get_current_stack_info` 已实测）。
- **`[未解释]`（spike 1 副产品）**：在**启动阶段**注销扩展类会触发 `ERROR: Parameter "editor_help_remove_class" is null.`（[gdextension.cpp:1119](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L1119)，`GDExtension::_unregister_extension_class` 在 TOOLS 构建里调 `GDExtensionEditorHelp::remove_class`）；退出阶段注销同一批类没有这条。不崩、不影响验收，但"注册早期注销扩展类是否有别的清理没做完"要在 M2-B 前确认一次——M2 的 `KotlinScript` 类同样要注册/注销。
- K/N 编译产物无法原位换码 ⇒ R2/R3 级热重载的预期是**第二类**工具链限制，不是接口缺口（spec §0.3 第 2 条、§6.1 新增风险行）。
- **（M2-F 探针新确认，第二类）K/N 的 DWARF 里没有 Kotlin 类型信息 ⇒ 源码断点与调用栈可用，对象字段级展开不可读** `[已验证 2026-11-01]`：`file:line` 断点能命中引擎调用的 Kotlin 帧（`-f KotlinScriptMethods.kt -l 264` → `kfun:godot.binding.PlayerObject#_ready`，7 次命中，`bt` 全程符号化），基元业务值可读（`kfun:godot.binding.ScriptObject#<set-bumps>(kotlin.Long){}` 的 `frame variable` = `(long) <set-?> = 3`，第二次命中 `= 7`）；但 `p _this->bumps` 失败——`ObjHeader` 在 DWARF 里是 `DW_TAG_structure_type` + `DW_AT_declaration = 0x01`（前向声明，无成员），CU 语言是 `DW_LANG_C89`，于是 LLDB 报 "Expression evaluation in pure C not supported" + "member access into incomplete type 'ObjHeader'"，`frame variable -A -D 2` 展开不出任何东西；K/N 自带的 `konan_lldb.py` 只给身份 `godot.binding.PlayerObject@c479050`，它的 `type_by_address` 返回 `DEBUG: []`。`x/14gx _this` 能看到字节（两次命中只差一个字 0x0→0x3），**可定位、不可命名**。判据与缓解见 spec §4「M2-F 源码断点探针实测结论」第 4/5/9 条；证据 `logs/m2f-f5-business-value.log`、`logs/m2f-f6-konan-lldb.log`、`logs/m2f-f7-field-inspection.log`、`logs/m2f-f8-raw-memory.log`。**这是 K/N 工具链限制，不是 Godot 接口缺口**：Godot 自己的 `debug_get_stack_level_*`/`debug_get_variable_*` 语言虚方法是**另一条尚未开工的路线**，与 LLDB 无关，不能据此申请引擎补丁。可用的现场做法 = 调试对象自己的 `kotlin_state()`；#17 生成器另有条硬约束：**每个方法生成具名函数**（内联 lambda 是断点死区，见下一条缓解与 spec §8 6.8 第 ⑦ 条）。
- **（M2-F 新确认，属构建/发布约定，不是阻碍）Darwin 上 K/N 的 DWARF 不在 dylib 里，在同名 `.dSYM` 包里** `[已验证 2026-11-01]`：`libgodot_kotlin_binding.dylib` 无 `__DWARF` segment（`.debug_info` 为空），调试信息全在 `libgodot_kotlin_binding.dylib.dSYM`（1,196,091 B，UUID `058C8643-6EF2-35B5-A6D5-7E6FEC5C69FB` 与 dylib 一致）⇒ 可调试构建必须把**两个文件一起**放进 Godot 实际加载的目录（`test-project/addons/godot-kotlin/bin/debug/`），已在 spec §5 加 `cp -R` 步骤与 M2-G 发布要求；`.dSYM` 摆在加载目录里**不会**触发导入器噪音（`--editor --quit` exit=0、0 ERROR，`logs/m2f-editor-import-with-dsym.log`）⇒ 无需 `.gdignore`。另两条环境前提（同为已验证事实，非接口缺口）：CommandLineTools 的 debugserver 在本机无法暂停任何进程（连自家 `ktProbe.kexe` 都不行），必须用 `/Applications/Xcode.app/Contents/Developer/usr/bin/lldb`；官方 `Godot.app` 是 Developer ID + hardened runtime（`flags=0x10000(runtime)`、无 `get-task-allow`）⇒ native attach 被拒，需 `ditto` 副本后 `codesign -s - --force --entitlements binding/spikes/m2f-source-breakpoint/get-task-allow.plist`（原始 `tools/Godot.app` 不动；plist 已随 harness 入库，`/tmp` 里的 `GodotDebug.app` 与旧 plist 属可重建临时产物，可清），或用自构建引擎。证据 `logs/m2f-f1-debugserver-denied.log`。
- **（spike 6 新确认，第二类）K/N 没有反射枚举面 ⇒ "从编译产物在运行时生成脚本方法/属性/信号表"做不到** `[已验证 2026-11-01]`：`kotlin.reflect.full` 整包与 `KClass.members/functions/properties/annotations/cast`、`KCallable.call`、`KFunction.parameters/kind/visibility` 在原生 stdlib 里全部 unresolved（46 行编译器证据，`logs/spike6-ktprobe-compile-errors.log`；判据与可用面见 §4 第 6bis 项）。**它不构成 Godot 接口缺口**：引擎侧要的只是 `GDExtensionMethodInfo`/`GDExtensionPropertyInfo` 数组与 `Script` 侧的两条列表虚方法，Kotlin 侧能不能"自描述"与 Godot 无关。允许的绕过（语言层）= 构建期生成器；**不允许**据此申请补丁，也不构成 M4 触发条件。
- 脚本级 `instance_create` 与 `ScriptInstanceExtension` 的关系：`ScriptInstanceExtension` 不在 `extension_api.json` 里（§0.2 已验证），扩展只能走 `ScriptInstanceInfo3` 的裸回调 ⇒ 没有 C++ 基类可继承，26 个回调全部自己按 §3 的约定实现。**这不是缺口**（信息足够），但要写对只能靠这张宽度表。


## 5vigintitres. 默认参数与按 arity 的重载：一条声明有两半，一次拒绝要占一格 [已验证@B5c/#52 2026-11-03]

**结论先行：`fun arity_default_sum(a: Long, b: Long = 5L)` 和"一个名字、三条 arity"现在都能挂载、能被调用、能在表里被读出来。** `binding/script-tables.gradle.kts` 的 `parseFunction` 读尾随默认值，`ScriptMethod` 带 `requiredCount`/`defaults`，生成的调用点用 `frame.hasArgument(i)` 补值，`MethodInfoTable` 公布真实的 `default_arguments`（此前固定 0 ⇒ "表里说没有默认值"是**谎报**而不是空值），分发从 `lookup(name)` 换成 `resolve(name, count)`。**#50 留下的最后一块语义缺口由此闭合**：矩阵 2.5/2.6 从"点名拒绝"变成"实测行为"。

**默认参数是两台机器，只查返回值的一部查不到另一部。**

| 哪一半 | 谁负责 | 引擎依据 | 实测证据 |
|---|---|---|---|
| **元数据**（Inspector、文档、`get_method_list()` 读的默认值） | `MethodInfoTable` 把每条项的 `defaults` 排成一段 `Variant` 数组并计 `default_argument_count` | `ScriptInstanceExtension::get_method_list` 逐格拷进 `MethodInfo`，而 `MethodInfo(const GDExtensionMethodInfo&)` 把 `default_arguments[j]` 当**活 Variant** 读（`core/object/method_info.h:77-89`） | `arity_probe` D 组按 `DEFAULT_SHAPES` 逐格比 `required/width/defaults`；E 组再经 `Object.get_method_list()` 读回一次——同一段字节走**内联数组**那条路（`core/object/object.cpp:689-692` 把脚本项追加进引擎列表） |
| **替换**（调用方少给时必须写回声明的值） | 生成的方法体逐参 `if (frame.hasArgument(i)) … else <字面量>` | **`callp` 原样转发 `p_args/p_argcount`**（`core/object/script_language_extension.h:950-958`）：引擎侧没有任何一处替脚本实例填默认值 | 新格 `defaults_applied` ＝ **被接受的**短调用条数。驱动自己数 `omitted_calls`，两处**逐场相等**（B/G/H 后 19、F 后 21）；C/I 另断"被拒的调用一格都不加"。只断返回值的话，"公布 5 但补 0"和"公布 0 但补 5"都可能答对值而答错这一格 |

**分发的形状是窗口，不是名字。** `resolve(name, count)` 扫一遍同名项：某条的 `requiredCount..argumentCount` 含 `count` 就跑它，否则把**所有**同名项的窗口并起来当答案的两个数。这直接抄 GDScript 自己的口径（`modules/gdscript/gdscript_vm.cpp:526-534`）：多了 `expected = _argument_count`，少了 `expected = _argument_count - _default_arg_count`。生成器只在**窗口互不相交**时接受两条同名项——同 arity 必然相交；`arity_over()`/`(a)`/`(a,b)` 是 0..0、1..1、2..2，`arity_window()`/`(a, b=2L)` 是 0..0、1..2，后者那条**第二窗口是默认参数造出来的**，不是第二次声明。窗口外的三条拒绝各有负例：`overload-windows-overlap`、`overload-same-arity`、`overload-identical-signature`（后者连 Kotlin 自己都不接受，措辞分开是因为两者的修复动作不同）。

**四条通道把同一次拒绝报成四种样子，所以判据只能长在账本上。** 本批最值得记的是这张表，不是某个数字：

| 通道 | 引擎路径 | 账本动了哪几格 | 引擎打印 |
|---|---|---|---|
| `store.call("arity_mixed")` | 先问脚本表有没有名叫 `call` 的方法（`object.cpp:880` 无条件转发**任何**名字）⇒ `INVALID_METHOD` ⇒ **break 到 ClassDB**，再由 `Object::_call_bind` 带着 `r_error` 二次进 `callp`（`object.cpp:696-713`，错误照传） | `table_miss`+1、`err_invalid_method`+1 **和** `err_too_few`+1 | `Invalid call to function 'arity_mixed (via call)' … Expected 1 argument(s).`；值错误报告的 argument index **再加 1**（`gdscript_vm.cpp:1984`）⇒ 同一次拒绝在两条通道上是 `argument 3` 与 `argument 2` |
| 直接调用 `store.arity_mixed()` | 一条 `callp` | 只动 arity 那一格 | `Invalid call to function 'arity_mixed' …`（无 "(via call)"） |
| `obj.method` 交出的 `Callable`（B2 的 `siGet` 兜底） | `Callable` 自己的 `call_func` | 只动 arity 那一格 | `… 'Node2D(arity_store.kt)::arity_greet (Callable)'. Expected 2 argument(s).` |
| `store.callv("arity_plain", [1, 2])` | `Object::callv` 把 `CallError` 留在**局部**（`object.cpp:843-848`）后 `ERR_FAIL_V_MSG` ⇒ 内层错误**不回传** | `err_too_many`+1 只在账本上可见 | `Error calling method from 'callv': … Method expected 1 argument(s), but called with 2.` |

**驱动自己踩的坑，比运行时的坑更贵：一次调用错误会终止当前那个 GDScript 函数。** `arity_probe` 第一版把七条越界调用连着写在 `_refusals()` 里，尾账读到 `err_too_few=1 err_too_many=0`——看起来像"运行时只拒短调用、不拒长调用"。真相是 `OPCODE_BREAK`＝`goto OPSEXIT`（`modules/gdscript/gdscript_vm.cpp:401`）：第一条 `store.call(...)` 报错后**整个函数就地返回**，剩下六条从没执行。改成**每条拒绝一个 `func()` 帧**（lambda 是另一个 GDScript 函数，错误只终止它自己）并把绝对值断言换成**差值断言**之后，11 条跑出 `err_too_few=4 err_too_many=7`、`table_hits` 一格不动、`defaults_applied` 一格不动。这与"拒绝要由账本证明而不是由引擎措辞证明"（评审口径）是同一条纪律的两个方向：**措辞会随通道变（argument index +1、`callv` 干脆不回传），帧会随 VM 终止，只有账本两样都记得住。** 场里 14 条引擎打印由 `dev.py` 的 `expected_errors["arity_probe"]` 白名单**并按条数钉死**（14 条＝11 次 arity ＋ 3 次值拒绝），措辞对不上或多一条都判红。

**继承侧只加了一条规则：`override` 不许重抄祖先的默认值。** Kotlin 自己就规定 override 不声明默认值，而摊平后**叶子的表是唯一来源**，所以 `carryInheritedDefaults` 把祖先的字面量搬到叶子的表项上；重抄是生成期拒绝（`override-restates-default`，措辞"declares a default argument on top of"）。两处实测：生成的 `aritychild_base_sum` 里躺着 `} else 7L` 与表项 `requiredCount = 1, defaults = listOf(IntValue(7L))`；跑起来 `base_sum(1)` 在根上答 8、在叶子上答 9（叶子加 1），而 1 是**祖先**声明的 `b = 7L`，`base_omitted()` 在根 11、在叶 13。跨文件的链上重载同批合法：`base_pair()`（根 0..0）与 `base_pair(a)`（叶 1..1）。

**名字键控的通道答不了 arity，就把它记账。** `Script::get_script_method_argument_count` 只按名字查（`core/object/script_language.cpp:122-136` 答 `mi.arguments.size()`），一个名字多条时它只能代表其中一条；新格 `arity_ambiguous` 在真正撞上这种查询时 +1（`arity_probe` F 组对 `arity_over` 实测 1），而不是静默给一个看起来合理的数。

**ABI 步长这一批被读回了一次。** 本机这份 4.8-beta2 是**单精度**构建：启动打印 `abi witness: ObjectID=8 CaretInfo=40 variant=24 slot=32 real_t=float` ⇒ `engineVariantLongs = 3`，公布的默认值块按**引擎的 `sizeof(Variant)`** 而不是本绑定的槽宽排。E 组让 `Object.get_method_list()` 把 `arity_mixed`（STRING＋BOOL）与 `arity_float`（**FLOAT**＋INT）两条混排默认值读回来——步长错一格不会崩，会答邻格，所以这一格必须由值断言而不是"跑通了"。`float64` 这条特性串在本引擎没有可查询的 builtin（只有 `extension_api_dump.cpp` 的 `build_config_name`），因此驱动断**绝对值 3** 并把理由写在该格旁边：换引擎构建时这一格先红，而不是让 E 组静默读错。

**两处当场红的都是"读者"自己的 bug，其中一条是历史欠账**：① `isIntegerLiteral` 不剥前导负号 ⇒ `step = -2L` 被判"不是整数字面量"，而它同时服务 `@Export` 的整数默认值——**即负数导出默认值一直就被拒**，头注却写着 `-7` 合法（文档与实现相反，是这一批把它逼出来的）；修成 `removePrefix("-")` 后 `arity_negative()` 答 `step=-2 marker=- on=false`，同场还放了 `marker = "-"`（**内容**是减号）以区分符号与文本。② `describeArity()` 把 `$arguments.size` 写在模板里没加花括号 ⇒ 拒绝消息印出 `[Script_tables_gradle$ParsedArgument@1a2b3c].size args`，措辞失去可读性；随后按 `"${'$'}词法.字段` 的形状全仓扫了一遍，无第二处。

**拒绝与正向控制的账**：`python3 dev.py verify-generator` 现在 **37 条拒绝 + 5 条正向控制 + 1 条走完整 `dev.py build` 的部署拒绝**（`logs/development/generator-refusals.json`）。本批**退役**了 B5b 的一条拒绝 `chain-arity-clash`——它的形状（根 `(a)`、叶 `(a,b)`）正是现在要接受的链上重载，保留它等于把已闭合的缺口再钉一遍；替换成正向控制 `accepted-chain-windows`（根 1..2 带默认、叶 3..3，判据 `TmpAcceptedChainWindowsChild(3 methods, 0 properties, inherits TmpAcceptedChainWindowsRoot)`），重叠的那一侧仍由 `chain-overload-windows-overlap` 守着。**§5vigintiduæ 的拒绝表里那一行就地标注取代**，防止有人照着旧文档把它加回拒绝清单。矩阵 2.3 的结论同批落下：**一个文件一个脚本类**，两份文件声明同一个类名是生成期拒绝并**同时报两处 `文件:行`**（`class-name-collision`），因为引擎的脚本类注册表按类名键控、名字不带包——`partial` 的两种动机各有通路（跨文件复用成员走 2.4 的继承链）。

**对拍在先**：新增三条脚本源（`arity_base.kt`/`arity_child.kt`/`arity_store.kt`）之前，23 份既有表在新旧生成器下 `diff -rq /tmp/b5c-tables-old binding/build/generated/godotScripts` ⇒ **除 `generated-script-registry.kt` 外逐字节相同**，此后才加新形状。风险从来不是新形状跑不通，而是**旧脚本在新生成器手里悄悄变表**。

**实测（回归面）**：`dev.py check` 53→**54 个会话**全绿（新增 `arity-probe: passed`，部署哈希 `b05bfae90d99e666`）；`scene/arity_probe.gd`（A–J）`ARITY_RESULT failures=0`，`variant_longs=3`、`defaults_applied=21`、`err_too_few=4 err_too_many=7 err_invalid_argument=3`、`arity_ok=2 arity_ambiguous=1`、尾账 `boundary=0 instances_alive=0 conn_open=0 owned_live=0 obj_gone=0 prop_lease_fail=0`；`ios_simulator.py` 的 `PROBES` 9→**10 场完整探针通过**（`ios-arity_probe: passed`，同批数字 `err_too_few=4 err_too_many=7`、清理账本七格归零）；`verify-generator` 37/5/1、`verify-rebuild`（`revision-*-probe` 三场＋哈希复原）、`verify-failure`、`verify-editor` 复跑通过；`compileKotlinAndroidNativeArm64`/`IosArm64`/`IosSimulatorArm64` 三交叉目标 BUILD SUCCESSFUL（JDK 17）。

**边界（尚未证明的）**：`[未验证]` **Inspector 怎么显示默认参数**——D/E 组证明的是**元数据通路**（脚本级与实例级两份列表逐格相等），"方法签名里的默认值在编辑器里有没有地方看/改"没点鼠标；`[未验证]` **重载在 Connections 面板的列出顺序**（表顺序由 `mergeInherited`/声明顺序决定，内容已实测，编辑器按什么顺序显示没验）；`[未验证]` **`@Signal` 默认参数**只有生成期拒绝（`default-on-signal`），没有运行用例——这条本来就是"运行时无处可填"（`Object::emit_signalp` 从不看声明）；`[未验证]` **`Int`/`Float` 作参数类型**仍拒绝（矩阵 1.x 的受控转换 #21），因此 32 位整数默认值目前拼不出来，Kotlin 侧要写 `Long`；`[未验证]` **表达式默认值**是设计上的拒绝而非缺口（公布时刻早于场景运行），但没有一条用例去过"作者真想要表达式默认值"的现场；`[假设]` **`Object::callv` 的 `CallError` 不回传**是引擎行为而非本绑定可修的部分（已读源码确认，`object.cpp:843-848`）——若未来要求 `callv` 也报 arity，需要的是引擎侧改动；`[未验证]` **四条通道之外的入口**：`Callable.bind`/`unbind`、`Object.call_deferred`（`_call_deferred_bind` 走消息队列，arity 判定发生在**下一帧**）、信号发射带默认参数（已拒），都没单独测；`[未验证]` **深链上的重载**（>3 层、同一名字跨三层窗口）；`[未验证]` 移动端只到模拟器；`[未验证]` C# 侧的默认参数对照需 .NET 编辑器（本机无 dotnet SDK）。

## 5vigintiquattuor. 去源码发布：`_exists` 改由编译进二进制的路径注册表回答，PCK 里一份 `.kt` 都不留 [已验证@B6b/#54 2026-11-03]

**结论先行：发布包可以完全不携带 `.kt` 源码，场景里的 `ext_resource` 照样加载、照样派发到正确的类。** 靠的是两半同时改：运行时的 `_exists` 从"问磁盘"换成"问注册表"，打包的 `include_filter` 从 `scripts/*.kt` 换成空。任一单独做都不成立——只改打包，引擎在加载前就回答"文件不存在"；只改 `_exists`，源码仍然躺在 PCK 里。

**默认值为什么在发布包里会说谎** `[已验证@4.8-beta2 本地源码]`：`ResourceFormatLoader::exists`（[core/io/resource_loader.cpp:146-152](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L146)）是 `if (GDVIRTUAL_CALL(_exists, p_path, success)) return success; return FileAccess::exists(p_path);`。我们此前不应答 `_exists`（§4 spike 4 第②条），于是走 `FileAccess::exists` —— 它回答的是"这份源码在不在包里"，而加载真正需要的是"这个路径有没有编译进来的表"。**去源码的包里这两句话相反**，而且不加载就看不见矛盾，因为 `_load`（[:276-291](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L276)）只按 `recognize_path` 派发，唯一的 `FileAccess` 存在性检查（[:319-321](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L319)）包在 `#ifdef TOOLS_ENABLED` 里。**实测的裂缝**（改动前，编辑器二进制，把 `player.kt` 从磁盘挪走再放回）：文件在 ⇒ `exists=true`；文件不在 ⇒ `exists=false` **而同一路径 `load()` 仍返回绑定好的 `KotlinScript`**。也就是说 desktop 开发路径永远碰不到这条，只有真去源码的包才会暴露——这正是 B6a 之后剩下的那个缺口。

**不能要"注册表 ∪ 磁盘"的并集** `[已验证]`：`Object::_gdvirtual_init_method_ptr`（[core/object/object.cpp:960-983](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L960)）按 **(class, name)** 解析虚方法指针，与实例、与路径无关，所以一个 `KotlinFormatLoader` 只有一份 `_exists` 实现，无法对 A 路径应答、对 B 路径退回默认值（一旦应答，`GDVIRTUAL_CALL` 就吃掉了 fallback）。契约只能整体选边，选定为：

```kotlin
// exists ⇔ loadable，两个问题同一个答案
_exists(path) == generatedScriptPaths.containsKey(path)
```

**代价明说**：磁盘上有 `.kt` 但注册表里没有（过期部署、手写文件没跑 `dev.py build`）的路径，现在 `ResourceLoader.exists()` 直接答 `false`——以前它答 `true`（因为文件确实在），然后到 `load()` 才被拒。**这条改动当场把已有的守卫染红，且染对了**：`scene/phase1l.gd` 的 L-d 原来断言 `ResourceLoader.exists(STRAY_PATH)` 为真（拿引擎默认值当"文件真的落盘了"的证据）。改法不是削弱它，而是拆成两格——`FileAccess.file_exists` 证明写入确实落盘（磁盘的真话由磁盘的 API 问），`not ResourceLoader.exists` 证明注册表是唯一答案（加载器的真话由加载器问）。`load_unbound +1` 的账原样保留。

**三态测量**（同一份 `sourceless_probe`，桌面源工程 / 导出产物 / iOS 模拟器三处同判据）：

| 路径状态 | 改动前 `exists()` | 改动后 `exists()` | `load()` |
| --- | --- | --- | --- |
| 注册表有、磁盘也有（开发期） | `true`（FileAccess 蒙对） | `true`（注册表） | 成功 |
| 注册表有、磁盘没有（去源码包） | `false`（说谎） | `true`（注册表） | 成功并正确派发 |
| 注册表没有（过期部署/乱写路径） | `false` | `false` | 拒绝并计 `load_unbound` |

**哪一行是哪一处，由场景自己在进程内说**（A2）：`OS.has_feature("template")` 只在非 TOOLS 构建为真（`core/os/os.cpp:485-508`），拿它当"我在不在包里"的判据，再和 `FileAccess.file_exists(PLAYER_PATH)` 对撞——`_check(packed or on_disk)`（源工程必须有文件，否则注册表的 `true` 无从对照）与 `_check(not packed or not on_disk)`（包里必须没有文件，否则这轮根本没测去源码）。实测三处打印 `PACKED/FILE_PRESENT/REGISTRY` = 桌面 `0/1/1`、macOS 产物 `1/0/1`、iOS 模拟器 `1/0/1`：**第三列恒为 1 就是这条契约的全部内容**，而前两列证明 1 不是磁盘蒙来的。计数落在三格上（`exists` / `exists_registered` / `exists_missing`，`probeState()` 里紧跟 `load_defer=` 输出），因为"打印出正确布尔"本身可能是巧合：三次查询必须恰好产生 `+3 / +2 / +1`。

**打包那一半**：`test-project/export_presets.cfg` 两个 preset 的 `include_filter` 从 `"scripts/*.kt"` 改为 `""`。`.kt` 从来不会被自动收进包（`_get_recognized_extensions` 不应答 ⇒ 导出器的依赖扫描看不见它，`editor_export_platform.cpp` 只用 `ResourceLoader::exists` 取图标），**当初就是靠 `include_filter` 才进去的**，所以清空它即等于移除。`dev.py export-macos` 的断言随之**反转**：旧版要求 PCK 里能看到 `Storing File: res://scripts/*.kt`，新版见到任何一个就失败，并同时要求一条**正向对照**——项目里确实部署着 26 份 `.kt`，否则"扫出 0 份"什么也没证明。产物内的 `scripts/` 只剩 `kt_format_loader.gdc` 与 `.gd.remap`；PCK 仍保留**路径字符串**（`scripts/player.kt` 可 grep 到），源码文本（`package game`）不在。

**实测（回归面）**：`dev.py check` 54→**55 个会话**全绿，部署哈希 `b05bfae90d99e666`→**`5ffb309e95251021`**；`scene/sourceless_probe.gd`（A–D 19 条断言）`SOURCELESS_RESULT failures=0 assertions=19`，`SOURCELESS_EXISTS player=true enemy=true absent=false`、`SOURCELESS_PACKED`/`FILE_PRESENT`/`REGISTRY` 桌面 `0/1/1`、macOS 产物 `1/0/1`、iOS 模拟器 `1/0/1`、`SOURCELESS_DISPATCH player=pong enemy=enemy attacks for 15`、`SOURCELESS_ABSENT=<Object#null> load_unbound=0->1`，退出码 0，ERROR 恰好两条且都在 `expected_errors` 里按名钉数（`Failed loading resource:` / `Error loading resource:`，各 1）；`dev.PROBES` 10→**11 场**，导出产品跑同一张表（`macos-product-sourceless_probe: passed`，数字与桌面逐格相同，含 A2 那一行）；`ios_simulator.py` 的 `PROBES` 直接引用 `dev.PROBES` ⇒ **11 场完整模拟器通过**（`ios-sourceless_probe: passed`，`cleanup` 七格全 0）。**去源码这一半在 iOS 上同样成立，且是量出来的**：模拟器装的是导出产物（`binding/build/ios-simulator/DerivedData/.../KotlinPreview.app/KotlinPreview.pck`，397,396 B），`ios-export.log` 的 `Storing File:` 只有 `kt_format_loader.gdc`/`.gd.remap`，PCK 字节里能 grep 到路径字符串 `scripts/player.kt`、grep 不到源码文本 `package game`，而场内 `PACKED=1 FILE_PRESENT=0 REGISTRY=1` 是同一件事在进程内的读法；`phase1l` 改后仍 `PHASE1L_RESULT failures=0`（`load_unbound 0.0->1.0`）；`dev.py export-macos`：PCK **530,312→397,348 B**（−132,964 B，即那 26 份源码），包体 78,545→**78,417 KB**，冒烟 **1.17 s**，产物 dylib `LC_UUID` `F4B248E1-C89B-3D91-96F6-11B4FBDD8462` 与 `deployment.json.debug_uuid` 同值（重签名后字节哈希不同，身份仍由 UUID 认定）。

**方法学（本批踩到的）**：Kotlin/Native 的 dylib **不能用 `strings -a` 验绑定改动**——`probeState()` 里的 `load_unbound=` 这类字面量在产物里一个都搜不到（计数为 0），所以"部署哈希变了没有"不等于"改动进进去了"。第一次构建就因此只带了计数器、没带上 `NativeVirtual("_exists", …)` 注册；判据换成行为（`SOURCELESS_EXISTS absent=false` + `exists=` 三格出现）后，干净重建才确认可信。

**边界（尚未证明的）**：`[未验证]` **编辑器 GUI 对"注册表里没有但磁盘上有"的 `.kt` 怎么显示**——L-d 测的是 `ResourceLoader.exists` 这个 API 的答案，Inspector/新建脚本对话框/文件系统 dock 会不会因此少列一个文件，没点鼠标；`[当时未验证，现由 §5vigintiquinque 补上]` **`--export-release`**（本批只跑 debug preset）与 **patch/增量 PCK**（后者仍未做）；`[未验证]` **Android APK**（iOS 只到模拟器，Android 归 B6e）；`[未验证]` **`ResourceLoader.exists(path, "Script")` 带类型提示**——本 loader 的 `_exists` 只收一个路径参数，类型提示那一支（`ResourceLoader::exists` 的另一个重载）没单独走；`[未验证]` **去源码后调试器仍能回吐源码文本**（表里带着 `文件:行`，但产物内没有 `.kt` 可读，`has_source_code`/`debug_get_stack_level_*` 那一侧会不会要文件内容没测）；`[未验证]` **C# 侧对照**（.NET 发布包天然去源码，`GodotSharp` 的 `ResourceFormatLoader` 对照需要 dotnet SDK，本机没有）；`[未验证]` **`FileAccess::exists` 的直接调用方**——导出器、翻译器之类谁还指望 `ResourceFormatLoader::exists` 回答磁盘问题，本批改的是我们自己的 loader，不是引擎的默认值，任何第三方 loader 不受影响。

## 5vigintiquinque. Release 变体：同一份 manifest 两条库目录，产品跑同一张 11 场账，而 release 引擎对同样的拒绝一句话都不说 [已验证@B6c/#55 2026-11-03]

**结论先行三条。** ① `--export-release` 出的产品加载的是**另一个二进制**：`bin/release/libgodot_kotlin_binding.dylib`，UUID `B91094EA-9CFF-387E-A14C-56474CBEE6A8`，与 debug 的 `F4B248E1-C89B-3D91-96F6-11B4FBDD8462` 不同值——两行确实各自被选中，不是同一份文件换了名字。② 它跑完与 debug 产品**逐字相同**的 11 场账：每场 `failures=0`、`PROBE_CLEANUP failures=0`、七格清理归零、`probe-result.json` 逐字段相等，`SOURCELESS_RESULT failures=0 assertions=19` 且 A2 那一行仍是 `PACKED=1 FILE_PRESENT=0 REGISTRY=1`。③ 本批最要紧的发现是判据口径：**release 模板里 11 场的引擎诊断行从 42 条降到 9 条**，而**被拒绝的调用一次没少**——少的是引擎的说法，不是我们的行为。

**库是怎么被选中的：两处选择，都以源码为准** `[已验证@4.8-beta2 本地源码]`。导出器**不看**编辑器进程自己的 features：`EditorExportPlatform::get_features`（[editor/export/editor_export_platform.cpp:756-794](file:///Users/brian/projects/MMORPG/godot/editor/export/editor_export_platform.cpp#L756)）按变体旗标拼集合——`--export-debug` 塞 `template`+`debug`+`template_debug`，`--export-release` 塞 `template`+`release`+`template_release`，再由 `gdextension_export_plugin.h:130-143` 用这个集合调 `find_extension_library` 决定往 `Contents/Frameworks` 拷哪一份。产品进程内则是第二次选择：`OS::has_feature`（[core/os/os.cpp:485-508](file:///Users/brian/projects/MMORPG/godot/core/os/os.cpp#L485)）在非 TOOLS 非 DEBUG 的二进制里只答 `release`，`GDExtensionLibraryLoader::find_extension_library`（[core/extension/gdextension_library_loader.cpp:83-115](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_library_loader.cpp#L83)，判据在 :295）取**标签最长**的匹配项。**两行永远只有一行命中**，所以 `.gdextension` 的 `[libraries]` 里两行都必须落在盘上。实测这六行的存在性：B6c 之前 `macos.release.arm64` 与 Android 两行、`ios.release.arm64` 共四行指向不存在的文件；本批之后 macOS 两行都实（`.so` 两行与 `.a` 一行仍悬空，归 B6e/#20）。

**一键路径新增两条**：`dev.py build-release`（Gradle `:deployReleaseMacos` → `bin/release/`，发布 dylib **4,262,896 B** 对 debug 的 7,196,944 B，sha256 `760aa8cc1dfe35b9…`，`dwarfdump --uuid` 库与 `.dSYM` 互校后写 `logs/development/deployment-release.json`）与 `dev.py export-macos-release`（负例 → 正例 → 产物内 11 场）。`build(release=True)` 不重跑编辑器导入：编辑器只可能加载 debug 那一行，导入缓存与发布变体无关。preset 侧 `[preset.2] name="macOS Release"` 是 preset.1 的逐键副本，只改 `name`/`export_path`，并由导出开始处的**双 preset 逐键比对**钉住——`include_filter`/`exclude_filter`/`export_filter` 任何一键单独漂移都会红。

| 目标 | 模板可执行文件 | 包体 | PCK | 冒烟 | 11 场 | 引擎行数 |
| --- | --- | --- | --- | --- | --- | --- |
| Debug 产品（`--export-debug`） | 72,615,104 B | 78,417 KB | 397,348 B `0e4c4278…` | 0.97 s | 全绿 | **42** |
| Release 产品（`--export-release`） | 70,231,072 B | 73,240 KB | 397,348 B **同一个 sha256** | 0.82 s | 全绿 | **9** |

**[就地更正@#65 2026-11-05]** 上表是 B6c 当时的测量，保留不改；本轮 `export_probe` 进 `dev.PROBES`、公共运行时重链接后同一张账变成 **12 场**：Debug 产品包体 `79,088 KB`（模板可执行仍 72,615,104 B ＋ dylib 7,845,936 B）、Release `73,714 KB`（模板可执行仍 70,231,072 B ＋ dylib 4,707,872 B），PCK 两侧同为 **439,464 B / `f4e92b64bb6cf0e7…`**（逐字节相同），冒烟 Debug `1.17 s`／Release `1.13 s`，引擎行数 **44 → 12**。常设测量与三端复跑见 §5octotriginties。

**PCK 逐字节相同是本批评据之一**：变体旗标选的是"跑什么"（模板二进制）和"加载哪份扩展"（Frameworks 里的 dylib），不该伸手进打包。两条断言都进 `export_macos`：与另一变体的 `pck_bytes` 相同、`pck_sha256` 相同（另一份摘要没记录时只比长度，不做沉默降级）。

**负例的形状变了**（实测，别照抄 debug 的说法）。把 manifest 的 `bin/release/…dylib` 指向不存在的名字再导出：退出码仍是 0，但打印的是拷贝步骤的 `LipO: Can't open file: "…bin/release/libNOT_BUILT_kotlin_binding.dylib"`、`MachO: Can't open file: …`、`Failed to open …`，**没有** debug 变体那句 `Can't open dynamic library`——因为编辑器自己加载的是 debug 那一行，它这批次根本没被要求 dlopen 这个文件。于是负例判据换成"某条诊断同时含 `Can't open`、这一变体的目录名、`libNOT_BUILT`"，两变体共用，并要求 `Contents/Frameworks` 里空空如也。

**release 为什么沉默，以及判据搬到哪一边** `[已验证@4.8-beta2 本地源码]`：arity、参数类型、null 实例那一类 `SCRIPT ERROR:` 文本由 `GDScriptFunction::_get_call_error` 生成，而**整段函数在 `#ifdef DEBUG_ENABLED` 里**（[modules/gdscript/gdscript_vm.cpp:121-176](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L121)）。release 模板不带 DEBUG_ENABLED，于是同样一次拒绝**返回同样的错误码、不产生任何文本**。不受这个 ifdef 约束的核心运行时诊断照旧逐字打印：信号发射（`Error calling from signal …`，`Object::emit_signalp`）、`callv`、`Label.get_text` 兼容性、`ResourceLoader` 的加载失败两行。逐场实测：

| 场景 | Debug 产品 | Release 产品 | 差额来源 |
| --- | --- | --- | --- |
| defect / syntax / chain / member | 0 / 0 / 0 / 5 | 0 / 0 / 0 / **0** | member 那 5 条里 4 条是 `SCRIPT ERROR:`，另 1 条 `Parameter "obj" is null.` 也出自 debug 分支 |
| callable / object_list | 2 / 6 | **0 / 0** | 全是 `SCRIPT ERROR:` |
| boundary | 8 | **1** | 7 条 `SCRIPT ERROR:` 消失，信号发射那条留下 |
| arity | 14 | **1** | 13 条 `SCRIPT ERROR:` 消失，`callv` 那条留下 |
| signal_args | 4 | 4 | 全是 `emit_signalp`，与变体无关 |
| api | 1 | 1 | 同左 |
| sourceless | 2 | 2 | 同左（加载器那两行不是 debug 专属——这条推翻了我第一版的猜测） |
| **合计** | **42** | **9** | |

这张表就是 `dev.RELEASE_ERROR_LINES` 的来历，也是**"按引擎文本钉数"这套方法论的边界**：它只在 debug 引擎里等价于行为。发布变体的拒绝证据整体搬到场景自己的账上——`_check` 逐条计数、`failures=0`、`PROBE_CLEANUP`、`probe-result.json` 七格（member_probe 在发布产品里 `MEMBER_REFUSAL_STATE` 仍报 `call=25`、`refusal` 计数器照旧推进，只是引擎不再替它喊）。表外新增的场景如果在发布变体里缺计数会直接 KeyError：**必须先量，才能跑**。而"仍然打印的那几行内容对不对"两变体都由 `expected_errors` 按名钉住，行数判据从来不是唯一防线。

**实测（回归面）**：`dev.py export-macos-release` 全绿——发布部署哈希 `760aa8cc1dfe35b9`（新文件 `deployment-release.json.release_uuid` `B91094EA-…` ＝ 其 dSYM）；负例 `macos-release-export-without-library.log` 3 条诊断点名 `libNOT_BUILT`；正例导出 0 诊断；单可执行文件 arm64、`Contents/Frameworks/libgodot_kotlin_binding.dylib` 的 `LC_UUID` 对上发布 manifest 且**不等于** debug 的 UUID（这条是防"发布产品偷偷装了 debug 库"）；`codesign --verify --deep --strict` 与 `disable-library-validation`；PCK 内 0 份 `.kt`、26 份源码在盘上作正向对照；冒烟 `SIMULATOR_RESULT failures=0` 且与源项目跑的**诊断行逐字相同**（那两条 `!is_ancestor_of` 在 release 里也打，正好证明未加 ifdef 的行不受变体影响）、无引擎残留；11 场全绿。`dev.py export-macos` 复跑仍全绿（42 行、`78,417 KB`、`0.97 s`），两条 JSON 都记 `engine_error_lines` 逐场计数。

**方法学（本批踩到的）**：数引擎行数的工具**必须与 dev.py 一样把 stderr 并进 stdout**。我第一版量出"release 全场 0 行"并把它当结论写了注释——因为量计数用的临时脚本用 `capture_output=True`，而 `subprocess` 那样是把 stdout 与 stderr **分开**收的，我只读了 stdout。引擎诊断走 stderr，合并之后真实分布是 9 行且逐场不同（`sourceless_probe` 的 2 行根本没消失）。教训不是"release 更干净"，而是**口径不同的两次测量会把同一件事量成两个结论**；判据落回场景自己的账，正是因为它是进程内的、与流的分配无关。

**边界（尚未证明的）**：`[未验证]` ~~**发布包内的符号化**——两变体的 `debug/export_debug_symbols=1`（"Debug Only"）都不往包旁放 `.dSYM`（实测包外两变体均无），扩展自己的 dSYM 只在 `bin/release/*.dSYM`，拿它解一次发布产品崩溃是 B6d/#56~~ **已由 B6d 闭合**（见下一节：崩在 `.app` 里、按 UUID 对上留存的 `.dSYM`、`atos` 把偏移解回 `fault_probe.kt` 的当前行）；`[未验证]` **Windows/Linux 的 release 模板**；`[未验证]` **`--export-release` 出的包被 Gatekeeper/隔离属性拦不拦**（未公证，本批只用命令行直跑 `Contents/MacOS/*`）；`[未验证]` **Android `.so` 两行与 `ios.release.arm64` 那行 `.a`**：路径形状对不对、K/N 的 iOS release 产物到底是不是那个名字，都没量过，归 B6e/#20；`[未验证]` **iOS 的 release 变体**（模拟器至今装的是 debug 模板，`ios_simulator.py` 未走 `--export-release`）；`[未验证]` **发布变体的启动耗时是否代表窗口出现的感知时间**（口径仍是 headless 秒表）。

## 5vigintisex. 产物崩溃的符号化：名字是廉价的，行才是判据——`.dSYM` 按 UUID 对上报告里的镜像，把偏移解回当前源码的那一行 [已验证@B6d/#56 2026-11-03]

**结论先行四条。** ① 两个发布产品都真的崩在了自己的 Kotlin 帧里，且都能被**留存的** `.dSYM` 归因：debug 产品 `10` 帧在本扩展镜像内，release 产品 `3` 帧，`atos` 按 UUID 匹配的那一份 DWARF 把 `FaultProbe#kotlin_ping` 解回 `fault_probe.kt:37`（`return kotlin_crash()` 那一行），debug 一侧还把 `FaultProbe.kotlin_crash` 解回 `:51`（`return page[0L].toString()`）。② 与预期相反的那一半：**名字根本不需要 dSYM**。macOS 从随包镜像里就把每一帧都点了名（`10/10`、`3/3`，Kotlin/Native 即使不带 `-g` 也保留符号表——实测包内 debug 库 `nm -a` 74,253 条含 `kfun:` 10,722 条，release 库 17,817 条含 `kfun:` 1,978 条），**报告里缺的是源码行**（`sourceLine` 出现 0 次）。所以"发布崩溃只能靠 dSYM"这句话要说准：靠它拿到的是**位置**，不是函数名。③ 判据因此长在会上：行号不写死数字，运行时从**部署出去的那份 `.kt`** 按文本找 `return kotlin_crash()` / `return page[0L].toString()` 当前落在第几行，再要求 DWARF 答出同一个数——名字能穿过一次改动保持不变，行会走，只断名字等于没断。④ **负例是真负例**：`atos` 不校验你递给它的 UUID，拿错变体的 DWARF 解同一批地址**照样给出答案**，但给的是另一个故事——release 的偏移用 debug 包答 `ScriptCallFrame#returnObjectList`（`KotlinScriptMethods.kt:1066`）、`exportholder…PropBuddiesRead$40`、`SignalArgs$objects$ids$1`；debug 的偏移用 release 包答 `kotlin::gc::internal::MainGCThread<CmsGCTraits>::PerformFullGC`、`$init_global$generated-script-registry.kt:64`、`ApiStore#api_resource_alone`。两边都**不提 `FaultProbe` 一个字**，UUID 那一步才不是装饰。

**注入的是内存故障，不是异常**——这是本批唯一的入口条件。M2-C 证过的 `userBoundary` 会把抛出到 C 边界的 Kotlin 异常变成拒绝（返回 NIL、计一格 `boundary=`），拒绝不会产生任何崩溃报告，所以拿异常做符号化输入会得到"什么都崩不了"的空场。`fault_probe.kt` 的模式 4 用 `0x1000L.toCPointer<ByteVar>()` 构造指针再读第 0 个字节（写作指针运算而不是 null 解引用，因为 Kotlin 自己的 null 检查会抛可捕获异常而不是产生活内存故障），得到 `EXC_BAD_ACCESS / KERN_INVALID_ADDRESS at 0x0000000000001000`。驱动 `scene/fault_probe.gd` 的 `_memory_fault()` 挂脚本、`node.call("kotlin_ping")`，然后打一行"永远不该打到"的对照标记。

| 变体 | 库 sha256 / LC_UUID | 崩溃退出 | 本扩展镜像内帧数 | 镜像自带帧名 | 报告自带源码行 | DWARF 解出的链 |
| --- | --- | --- | --- | --- | --- | --- |
| Debug 产品 | `ed0cb5eee225d1da` / `338F83FB-C65E-3B21-B269-41E0960C3ED1` | `-6`（Godot `handle_crash` 打印后 abort） | 10 | 10 | **0** | `cinterop#<get-value>` → `FaultProbe.kotlin_crash`(`:51`) → `FaultProbe#kotlin_ping`(`:37`) → `faultprobe_kotlin_ping`(`faultprobe-script.generated.kt:55`) → 桥(`:98`)×2 → `Function1#invoke` → `siCall`(`KotlinScript.kt:1415`) → `buildScriptInstanceInfo$siCall`(`:1284`) → `knbridge1` |
| Release 产品 | 同批发布库 / `C6EBB3D0-992E-36C5-B974-EA7C14C10307` | `-11`（直接死于 SIGSEGV，无任何 handler 输出） | 3 | 3 | **0** | `FaultProbe#kotlin_ping`(`:37`) → `$<bridge-DNNN>invoke`(`faultprobe-script.generated.kt:98`) → `kncfun2`（只有 `+5272`，无行） |

**两个变体的必现帧清单不一样，而且是优化器决定的**：release 把 `kotlin_crash` 进了 `kotlin_ping`（于是读那一帧不存在，行号由调用点给出），又把 `siCall` 折进 C thunk（链上只剩 `kncfun2` 的偏移）。所以 `CRASH_FRAMES` 按变体给：debug 三条（含 `godot.binding.siCall`），release 两条（含生成的 `faultprobeScriptClass$$FUNCTION_REFERENCE_FOR$faultprobe_kotlin_ping`）。这不是放宽判据，是把"跨 ABI 边界的归因"这句话按每个变体真实拥有的帧重写。`[未验证]` debug 的 `-6` 与 release 的 `-11` 之差我只量到行为（后者连 `handle_crash` 那行都不打印，形状与 B6c 的 `DEBUG_ENABLED` 一致），没有回源码核对崩溃处理器的安装条件。

**归因链每一环都是量出来的**：`~/Library/Logs/DiagnosticReports/godot-kotlin-phase1-*.ips` 的第一行是头 JSON、其余是体，体里 `usedImages[].{name,uuid,base,size}` 给出镜像加载地址，`threads[triggered].frames[].{imageIndex,imageOffset}` 给出帧；`crash_report_image` 按 `name == libgodot_kotlin_binding.dylib` 取镜像，**报告里的这个 uuid 必须等于 `deployment.json.debug_uuid` / `deployment-release.json.release_uuid`**，而 `build()` 早就把库与 `.dSYM/Contents/Resources/DWARF/…` 用 `dwarfdump --uuid` 互校过——三段相等，才允许把 `base + imageOffset` 交给 `atos -o <DWARF> -arch arm64 -l <base>`。ReportCrash **异步落盘**，所以取报告的姿势是"跑之前先快照目录，跑之后只认新出现且带我们这个 UUID 的那份，多于 1 份就拒绝归因"（上限 30 s）。

**踩到的三个陷阱（都不是符号化本身的）**：① **驱动标记会被信号吃掉**。第一版 release 侧什么都没打印就退出 `-11`：管道里的 stdout 是全缓冲的，SIGSEGV 直接终止进程，`print("FAULT_CRASH_ARMED")` 连同整段启动日志一起留在缓冲区里；debug 侥幸活下来只是因为崩溃处理器往 stderr 写了大量行把缓冲区冲了出去。判据要长在**被断言之物一定能落地**的通道上，于是标记改 `printerr()`。② **地址的零填充**。报告写 `at 0x0000000000001000`，用 `"0x1000" in subtype` 断会把一次货真价实的注入读判成"这不是我们造成的崩溃"；改成把 `at 0x…` 后的数取出来按整数比。③ **改一份打包的 GDScript 会让两变体互相比 PCK 的断言先杀死"先重导出的一方"**：`397,348 → 397,668 → 397,524 B` 三步里，库哈希两次都没变，变的是 `.gdc`。导出摘要因此新增 `project_state`（对 `test-project` 里 `.gd/.tscn/.tres/.cfg/.godot/.gdextension` 逐文件折出的 sha256，实测 9 ms/93 份文件），过期的一侧**跳过交叉断言并把原因写进 JSON 与日志**，`symbolicate` 再用同一个指纹挡住"产品里的驱动还是旧的"——这一条正好是②之后我最容易伪造成功的地方。

**一键路径**：`dev.py symbolicate`（先 `build()`，两个变体各跑一遍"新鲜度 → 崩溃 → 取报告 → UUID 三段相等 → atos → 帧名+行号 → 拿错变体 DWARF 的负例"），产出 `logs/development/product-symbolication.json` 与每变体的 `-product-crash.log`、`-symbolicate-atos.log`、`-symbolicate-dsym-uuid.log`、`-symbolicate-other-dsym-uuid.log`、`-symbolicate-wrong-dsym.log`；两条库 UUID 相同则整场失败（两个 DWARF 无法区分就等于没归因）。

**边界（尚未证明的）**：`[未验证]` **别人机器上的崩溃**：这条链要求发布流程把 `.dSYM` 留存下来并带版本，本批只证明"工程内留存的 DWARF 能对上自己刚导出的产品"，没有量"上传到 App Store Connect / 从崩溃聚合服务回填"；`[未验证]` **iOS 真机与 Android 的符号化**（iOS 模拟器里的崩溃不走 macOS `.ips`；Android 的 `ndk-stack`/`llvm-symbolizer` 路线要等 B6e/#57 的 APK 才存在）；`[未验证]` **非触发线程的帧**（判据只看 `triggered` 那条线程）；`[未验证]` **`kncfun2` 这一帧为什么没有行**（`atos` 对 C thunk 只给偏移，我没有核对 K/N 生成物是否本来不带该行的 DWARF）；`[未验证]` **签名/公证后的产物**（本批产品是 ad-hoc 签名，符号化用的是同一份库，未量过公证后 UUID 是否不变）；`[未验证]` **Release 变体里的 Godot 侧崩溃（非 Kotlin 帧）能否归因**——判据要求"至少一帧在本扩展镜像内"，纯引擎崩溃不在本批射程。

## 5septviginties. Android APK：一场一个签名包，命令行是唯一的入口，产品的身份只能是文件哈希 [已验证@B6e/#57 2026-11-04]

**结论先行五条。** ① `.gdextension` 里 B6c 留下的两行悬空（`android.debug.arm64`/`android.release.arm64`）现在都有真产品跑过：两个变体各导出、各签名、各装上 arm64 模拟器、各在产品内跑完十一场同源探针（**[就地更正@#65/#60]** 现为**十三场**、两变体共 **26 场设备会话**），每场 `failures=0`、`PROBE_CLEANUP … failures=0`、设备上的 `probe-result.json` 七格归零。② **打进包里的库必须当场对账**：Android 的 `.so` 两个变体都没有 `.note.gnu.build-id`（`objdump -h` 实测），macOS 那条 `LC_UUID` 三段相等的归因链在这里没有对应物，所以 `export_android()` 在导出前比对"部署目录里那份的 sha256"与 `deployment-android.json` 记录的那份，不等就拒绝——否则产品会带上一份没有任何构建验证过的库。③ **场景名只有一条通道**：`GodotActivity.kt:120-146` 为已导出（sanitized）的 Activity 剥掉 `command_line_params` intent extra，`am start --es GODOT_KOTLIN_PROBE=…` 到不了安装好的产品；能进去的只有导出器写进包里的 `assets/_cl_`。于是**一场一个 APK**（`--probe=<scene>` 打进预设的 `command_line/extra_args`），产品自己印 `PROBE_REQUEST channel=argv scene=…` 证明它读的是哪条通道。④ **负例的形状是"0 字节的占位文件 + 退出 0"**：`save_apk_so`（export_plugin.cpp:798-830）打不开文件时只印 `ERROR: Can't open file from path`，APK 里留一个**名字被破坏过的 0 字节条目**，导出成功。⑤ **本批最重要的测量纠错**：`RELEASE_ERROR_LINES` 里 `member_probe` 记的是 0，实测是 **1**——`Signal::connect` 的 `ERR_FAIL_NULL_V`（`core/variant/callable.cpp:543`）不看 `DEBUG_ENABLED`，release 引擎照印；旧值是**扫描器的产物**：判据把诊断锚在行首，而合并了 stdout/stderr 的管道没有行边界义务。

| 变体 | 库（sha256 / 字节 / DWARF） | APK 字节 | 签名者 | 包里的 `lib/arm64-v8a/…` | `assets/_cl_` 解码 | 工程资产折叠 |
| --- | --- | --- | --- | --- | --- | --- |
| Debug（`Android Debug` 预设） | `f0b711b9…` / 10,859,592 B（带 `.debug_info`/`.debug_line`，`kfun:` 6005） | 38,682,970 B | `CN=Godot, OU=Godot Engine, O=Stichting Godot`（`c676c046…`，模板自带键） | `libgodot_kotlin_binding.so`，不压缩存入，与部署的那份哈希相等 | `++ --acceptance-exit --xr_mode_regular --xr-mode off --fullscreen --background_color #000000` | 183 条，`1e532b5c…` |
| Release（`Android Release` 预设） | `5332deb9…` / 5,229,952 B（无 DWARF，`kfun:` 1904） | 31,465,339 B | `CN=Godot Kotlin test release`（`c93afb56…`，本地一次性测试键） | 同名同存法，命中的是 `.gdextension` 的 `android.release.arm64` 那一行 | 与 debug 逐字相同（变体旗标不改命令行） | 与 debug **同一个 183 条折叠** |

**两处只有 Android 才有的口径**：① **`_cl_` 里我们写的参数排在引擎自己生成的参数之前**（`get_command_line_flags`，export_plugin.cpp:3001-3075：XR 模式给 `--xr_mode_regular --xr-mode off`，`screen/immersive_mode` 给 `--fullscreen`，背景色给 `--background_color #000000`），`++`（`main.cpp:2044` 的 "adding_user_args"）把两边都留在 `OS.get_cmdline_user_args()` 一侧而不是被当引擎选项解析；摘要逐字断"我们写的 + 引擎生成的"这个序列，任何一侧漂了就红。② **跨变体的 `assets/` 折叠不能包含模板自己的东西**：官方 `android_release.apk` 模板里带 `assets/dexopt/baseline.prof`/`.profm`（debug 模板不带，反而带 13 份 `.dex`），于是两变体第一次比折叠时 `43855c0d… ≠ 1e532b5c…` 当场失败——逐条 diff 证明唯一的差别是这两份模板自带文件，`ANDROID_NON_PROJECT_ASSETS` 把它们和 `assets/_cl_`（导出写的命令行，本来就不是工程内容）一起排除后才对齐。**这是一条真拒绝救下的口径**：折叠的目的正是"变体旗标不许伸手进打包器"，而模板差异本来就在旗标之外。

**设备侧的判据为什么长成这样**：`am start` 对坏产品也返回成功，所以启动命令的退出码不在判据里。三样同时成立才算过——logcat（`-v threadtime -s godot:V Godot:V AndroidRuntime:E DEBUG:V tombstoned:V`；引擎的 `WARNING:` 也以 `E` 优先级打印，所以剥掉列前缀后**由文本决定严重性**，原始件另存 `-logcat.log`）里 `PROBE_REQUEST channel=argv`、本场 `<MARKER> failures=0`、`PROBE_CLEANUP … failures=0` **来自同一个 PID**（否则上一条产品留下的标记就能自证这一条）；`/data/user/0/io.godotkotlin.preview/files/probe-result.json`（引擎的 `user://`，经 `adb root` 读，`google_apis` 镜像允许 adbd 提权，所以不需要 `run-as`——而 release 产品不可 debuggable，`run-as` 那条路本来就走不通）与期望 dict **逐格相等**；无非预期诊断。跨变体切换必然触发 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`，脚本卸载后重装并记 `reinstalled_for_new_key`——卸载连带清掉 `files/`，正好在最危险的时刻（旧账本还在设备上）把这条风险物理消掉。

**GUI 那一跑的证据是像素**：不带 `--acceptance-exit` 的 APK（`simulator_acceptance.gd` 只在该旗标或 `failures>0` 时退出），断 `SIMULATOR_RESULT failures=0` + 新写的 `simulator-result.json` + 恰好两条 `PackedScene.pack` 诊断（同 macOS/iOS 那两条）+ 一张真实 framebuffer。**这里踩的是判据本身**：第一版按 PNG 字节数判"有没有帧"，而 2400×1080 的静止画面只压出 53 KB，于是把真帧判成失败——改成读 IHDR 宽高并要求它达到这块屏的像素量。另外，首次进入沉浸模式时系统会在产品的表面上盖一层"Viewing full screen / Got it"确认窗（这是系统窗口，不是产品缺陷），脚本用 uiautomator dump 找到按钮 bounds、`input tap` 点掉后再拍第二张，两张都留档。**焦点这条判据在本批被收紧过一次，并配了同批自跑的负例**：原来那句"焦点窗口必须指向 `io.godotkotlin.preview/com.godot.game.GodotAppLauncher`"写在 `if tapped:` 里面，而实测通过的运行里 `immersive_confirmation_tapped` 是 `False`（确认窗只在卸载后的那一次出现，答过一次就没了）——也就是说这条判据在最常走的路径上从没执行，一张 launcher 的帧也能满足上面所有断言。现在它无条件生效，并且**判决帧之后 `am force-stop` 再抓一张**：同一套 `screencap`/`dumpsys` 必须交回一张**被拒绝**的帧（实测 2026-11-04 焦点是 `com.google.android.apps.nexuslauncher/…NexusLauncherActivity`），记进 `frame_after_force_stop_refused`。这一步把"焦点指向产品"从一句可以伪造的成功变成一条可证伪的判据——如果哪天停止后的帧仍然报产品的窗口，脚本会拒绝而不是放过。

**负例两层都有，且"负例不是崩溃"**：导出侧断退出 0 + 包里 0 字节占位 + 日志点名被破坏的文件名；设备侧装上它等 20 s，断三行 C++ 的话（`Can't open dynamic library: addons/godot-kotlin/<entry_dir>/libNOT_BUILT_kotlin_binding.so`、`dlopen failed`、`Error loading extension: 'res://addons/godot-kotlin/godot_kotlin.gdextension'`）都在，**任何一条通过的行长都不许出现**，两个结果文件都不许存在。这里也有一次实测纠错：第一版把 `SIMULATOR_FAIL` 也列进禁止清单，release 的坏产品当场"失败"在这个断言上——真相是 debug 的驱动到不了 `_ready`、release 的驱动会跑 `_ready` 并逐条失败（实测 8 条），那是**失败报告而不是判决**。禁止清单因此只放通过的形状（`PROBE_REQUEST`/`PROBE_CLEANUP`/`SIMULATOR_RESULT`/`failures=0`），并把 `simulator_fail_checks`（release 8 / debug 0）作为实测差记进 JSON。`#ifdef DEBUG_ENABLED` 的门只盖住 `SCRIPT ERROR:` 的调用拒绝文本（`gdscript_vm.cpp:121-176`），`ERROR:` 打印不门控——所以设备侧的三行在两个变体里都断，`SCRIPT ERROR:` 的文本不断。

**扫描器修正的 before/after 证据**（同批落下）：`engine_diagnostic_lines`/`export_log_errors` 以前要求标记在行首，现在从标记处截到下一个换行、**不要求行首**。全量重扫 `logs/development/*.log`（不含 `-logcat.log`，那是未剥前缀的原始件，两种扫法都是 0）只有一个文件的数字变了：`macos-release-product-member_probe.log` 0→1，那一条正是被粘在 `MEMBER_REFUSAL_STATE=…typed_dict_fail=0` 尾巴上的 `ERROR: Parameter "obj" is null.`。release 全场合计因此是 **42→10** 而不是 42→9；debug 侧一场未变（42），因为同一份文本在 debug 日志里本来就独占一行。判据未放宽：`expected_errors` 的内容白名单照旧逐条匹配，粘住的 span 与前缀完整的 span 文本相同，所以白名单不需要新增条目；`RELEASE_ERROR_LINES["member_probe"]` 从假设值改成两个产品各自量出来的 1。

**设备与桌面的诊断表逐格相同**：Android debug 十一场是 `{defect 0, callable 2, object_list 6, signal_args 4, boundary 8, member 5, api 1, syntax 0, chain 0, arity 14, sourceless 2}`＝**42**，release 是 `{0, 0, 0, 4, 1, 1, 1, 0, 0, 1, 2}`＝**10**；`macos-export.json`/`macos-release-export.json` 的 `engine_error_lines` 与这两行**逐格相等**。这不是新判据，是同一张 `RELEASE_ERROR_LINES` 在第三个宿主（logcat，一行一条）上重量的结果——也正因为它在 logcat 上重量，才暴露了上面那条漏检。**[就地更正@#65 2026-11-05]** `export_probe` 进 `dev.PROBES` 后这张表变成 12 场：Android debug `{defect 0, callable 2, object_list 6, signal_args 4, boundary 8, member 5, api 2, syntax 0, chain 0, arity 14, sourceless 2, export 1}`＝**44**、release `{0, 0, 0, 4, 1, 1, 2, 0, 0, 1, 2, 1}`＝**12**；`macos-export.json`／`macos-release-export.json` 的 `engine_error_lines` 与这两行**逐格相等**（Python `==` 两次都 `True`），release 那 12 场又逐场等于 `dev.RELEASE_ERROR_LINES`（`==` `True`），所以不需要 `ANDROID_RELEASE_ERROR_LINES` 表。`api_probe` 那格由 1 变 **2** 是 M5 改走 `Object.call` 的直接后果（引擎多印一句拒绝文本），新增的 `export_probe` 那格 1 来自 `CallQueue::_call_function` 的 `ERR_PRINT`；三端常设测量见 §5octotriginties。**[就地更正@#60 2026-11-05]** `debugger_probe` 进场后这张表变成 13 场：Android debug `{defect 0, callable 2, object_list 6, signal_args 4, boundary 8, member 5, api 2, syntax 0, chain 0, arity 14, sourceless 2, export 1, debugger 2}`＝**46**、release `{0, 0, 0, 4, 1, 1, 2, 0, 0, 1, 2, 1, 1}`＝**13**；`macos-export.json`／`macos-release-export.json` 的 `engine_error_lines` 与这两行仍**逐格相等**，release 那 13 场仍逐场等于 `dev.RELEASE_ERROR_LINES`，所以还是不需要 `ANDROID_RELEASE_ERROR_LINES` 表。`debugger_probe` 那格 **debug 2 / release 1**，差的正是 case F 的 `SCRIPT ERROR:`（`_get_call_error` 在 `#ifdef DEBUG_ENABLED` 里，`gdscript_vm.cpp:121-176`）；46→13 差的 33 行逐场归因仍是同一条。详见 §5novemtriginties。

**成对重导出把交叉断言救回来**（同批收尾）：B6d 之后本批改过一份打包的 GDScript（`probe_result.gd` 的两通道场景选择器），于是 release 摘要里的 `cross_variant_checks` 变成了它自己设计出来的那种诚实状态——`skipped: project ba5688e0… against a current bd4c2a1c… — re-export both variants`，`other_variant_pck_sha256` 记 `None`：**PCK 字节相等这条断言那一次没有执行**，只是没有假装执行。按提示成对重跑 `dev.py export-macos` 与 `export-macos-release`（2026-11-04，都 exit 0，各 11 场 `passed`）后两侧都记 `both variants exported from the current build and the current project`，`project_state` 同为 `bd4c2a1c9f91…`，`pck_bytes`/`pck_sha256` 同为 **397,892 B / `540ea025a352…`**（比 B6d 那次的 397,524 B 大 368 B，就是那份 `.gdc` 变长了——库哈希两侧都没动，这正是 `project_state` 存在的理由）。
**一键路径**：`dev.py build-android`（两个变体各链接、各部署、各读 ELF 自己的话 → `logs/development/deployment-android.json`）、`dev.py export-android` / `export-android-release`（导出 + 内容对账 + 负例 → `logs/development/android{,-release}-export.json`）、`python3 android_emulator.py check`（两变体各一次产品内游戏预览 + 一次缺库产品）/ `probes`（再加十一场 × 两变体；**[就地更正@#65/#60]** 现为**十三场** × 两变体＝26 场设备会话）→ `logs/development/android-probes.json` 与逐场 `android{,-release}-device-<scene>.log`。

**边界（尚未证明的）**：`[未验证]` **Android 的崩溃符号化**：`.so` 无 build-id、release 无 DWARF，`/data/tombstones/` + `ndk-stack`/`llvm-symbolizer` 这条链最多只能解到函数名，`file.kt:行` 需要 debug 变体的 DWARF 或另行留存；本批一条崩溃都没制造。`[未验证]` **真机**：全部数字来自本机 arm64 模拟器（`google_apis` API 36，软件渲染 `-gpu swiftshader_indirect`），GPU 路径、`armv7`/`x86_64` ABI 与其他厂商 ROM 的 logcat 行为未测。`[未验证]` **正式签名与上架**：release 变体用的是一把一次性本地测试键（`tools/keystores/release-test.keystore`，不入库），它证明的是发布模板这条通路能打包/能装/能跑，签名身份与 Play 的 AAB 流程属于发布方。`[未验证]` **gradle 构建（`gradle_build/use_gradle_build=true`）**：本批走的是引擎自带的 APK 模板路径，与 C# 工作流对照时那条通路要重开。`[未验证]` **`export_probe` 与 `stress_probe` 在 Android 产品内**：iOS 同样没跑过这两场（见 7.3 的缺项）。`[未验证]` **多点/手势交互**：帧与焦点是证据，不是"玩家能玩"；触摸注入没有做进判据。`[假设]` **`--background_color`/`--fullscreen` 这类引擎生成参数以后不会换顺序**：摘要把它们逐字钉死，顺序变了会红——这是刻意的，红的时候需要重新测量而不是改判据。

## 5octoviginties. 内置调试器协议：栈是真答的，断点那一半从扩展够不着——判据因此长在引擎自己造的 `ScriptBacktrace` 上 [已验证@B7b/#22 2026-11-04]

**做了什么**：`ScriptLanguageExtension` 的 11 个 `_debug_*` 与 5 个 `_profiling_*` 虚方法全部注册（[ScriptLanguage.kt:123-141](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt#L123)），配一个**按线程**的帧栈 [ScriptDebugStack.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ScriptDebugStack.kt)：`pthread_key_create`/`getspecific`/`setspecific` + `StableRef`（不用 `@ThreadLocal`，因为要能在 `_thread_exit` 里显式归还），`siCall` 在派发表命中后 `push`、在 `finally` 里 `pop`（[KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt)）。局部变量是**零拷贝**的：帧借用调用方那份 `CPointer<GDExtensionConstVariantPtrVar>`，长度以 `supplied` 为界，所以它只在帧活着的时候有效——`finally` 的 `pop` 不是清理习惯，是这条借用的寿命边界。成员变量走 `property.read(state)`，表达式求值只认裸标识符。

**before/after**（`logs/qoder-parity/b7b-debugger-{before,after}.log`）：改之前同一个问题问旧库，`probe_debug_state` 这个方法根本不存在（`has_method` 假），引擎打 `Required virtual method …_debug_get_globals must be overridden`，Kotlin 那一份 `ScriptBacktrace` 是 `empty=true frames=0 format=''`，而同一次捕获里 GDScript 答 `frames=2`。改之后整场运行**没有任何一条 `Required virtual method`**，六个用例全绿。

**判据为什么长在 `ScriptBacktrace` 上，不长在我们自己的计数器上**：`ScriptServer::capture_script_backtraces`（[script_language.cpp:565-582](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L565)）**不受任何 debug 门控**，在调用线程上、`languages_mutex` 之下逐语言各造一个 `ScriptBacktrace`，并由 `Engine.capture_script_backtraces(include_variables)` 暴露成 `ScriptBacktrace[]`（[core_bind.cpp:2061](file:///Users/brian/projects/MMORPG/godot/core/core_bind.cpp#L2061)、绑定在 [:2158](file:///Users/brian/projects/MMORPG/godot/core/core_bind.cpp#L2158)）。驱动读的是**引擎用我们的答案造出来的对象**的 `get_frame_count`/`get_frame_function`/`get_frame_file`/`get_frame_line`/`get_local_variable_*`/`get_member_variable_*`/`get_global_variable_*`/`format`，所以"通过"不等于"我们的注册表自己同意自己"。计数器只用在一处：用例 E 在 `push_error` 前后取 `current_stack_info=` 的**增量**（`error_path_delta=1`），证明是**引擎**在错误打印路径上要了这份栈——`error_macros.cpp:126` 把 `capture_script_backtraces(false)` 交给 `OS::print_error`，`Logger::log_error` 逐语言只在 `!is_empty()` 时打 `format(3)`（[logger.cpp:72-76](file:///Users/brian/projects/MMORPG/godot/core/io/logger.cpp#L69)）⇒ 日志里那块 `   Kotlin backtrace (most recent call first):\n       [0] debug_capture (res://scripts/debug_store.kt:33)` 只能是我们的答案被消费的结果。dev.py 把这块文本**按驱动自己报出的 `declared` 行号**钉死，两头都不能漂。

**行号是从文件里读的，不是写死的**：驱动用 `FileAccess.get_file_as_string` 打开 `.kt`，找 `fun debug_capture(` 所在行，再要求 `get_frame_line(0)` 等于它。这条设计当场自证了一次：为了补语料契约（见下）在 `debug_capture` 上面插了一个方法，报告里的行号从 24 变成 33，**驱动一行没改**。写死数字的话这次就会假红，而假红的修法通常是把数字改对——那就是把判据喂给实现。

**断点那一半是够不着的，这一条是读出来的不是猜的**：一次"停住"只可能由语言自己调 `ScriptDebugger::debug()` 发起，GDScript 的发起点在 `OPCODE(OPCODE_BREAKPOINT)` 里（[gdscript_vm.cpp:3898-3936](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L3898)，整段在 `#ifdef DEBUG_ENABLED` 内，`is_breakpoint(line, source)` 在 [:3927](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L3927)、`debug_break` 在 [:3932](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L3932)）；而 `ScriptDebugger`（[script_debugger.h:38](file:///Users/brian/projects/MMORPG/godot/core/debugger/script_debugger.h#L38)）与 `EngineDebugger`（[engine_debugger.h:43](file:///Users/brian/projects/MMORPG/godot/core/debugger/engine_debugger.h#L43)）都是**普通 C++ 类、不是 Object**，`gdextension_interface.json` 里 6 处 `debug` 字样全在 `print_error`/`log_*` 的描述文字里，**没有任何断点或栈协议的入口函数**。⇒ 扩展无法自己触发一次中断，也无法在中断时被问话。同理 `_debug_get_error` 的消费者只在**中断时**读它（[local_debugger.cpp:136](file:///Users/brian/projects/MMORPG/godot/core/debugger/local_debugger.cpp#L136)、[:149](file:///Users/brian/projects/MMORPG/godot/core/debugger/local_debugger.cpp#L149)、[remote_debugger.cpp:423](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L423)），所以本批只断**记录**那一半（用例 F：抛出之后 `depth=0` 且 `script_error=Kotlin script DebugStore.debug_throw failed: debug-boom`），并在驱动头注释与 `probe_debug_state` 的 KDoc 里**明写这半不可达**，不冒充能力。

**消费者的形状要求是硬约束**：`ret.is_empty()` 表示"没有信息"；locals/members/globals 三个虚方法把名字写进 `PackedStringArray`、值写进 `Array`，而 `remote_debugger.cpp` 对两者长度不一致直接 `ERR_FAIL_COND`（[:507-518](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L507)，两条分别在 :512 与 :517）⇒ `fillVariableDictionary` 的签名收 `List<Pair<String, CValue>>`，让"长度不一致"在类型上不可表示，而不是写完再校验。`_debug_get_current_stack_info` 的元素缺 `file`/`func`/`line` 会被 `ERR_CONTINUE` 丢掉整帧。

**标量返回槽的更正**（写进 §3bis 第 1 条）：原先"未写返回值是安全的"只对对象类 EncodeT 成立。包装器 `EXBIND*` 的 `ZeroInitializer` 清的是它自己那个 `m_ret ret`（[ext_wrappers.gen.h:33](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/extension/ext_wrappers.gen.h#L33)），真正交给扩展填的是内层 `GDVIRTUAL_CALL` 展开里**未初始化**的另一个同名变量（[gdvirtual.gen.h:424](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L424)，[:427](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L427) 直接 `r_ret = (m_ret)ret;`）。`_debug_*` 里返回 int/bool/指针的那些因此全部显式写（`gdVirtualReturnZero` = `writeIntSlot(rRet, 0L)`），不留空。

**三个负例，其中一个是计划外真抓到的红**：
1. **帧序**：把 `frameAt` 的层级顺序反过来（`frames.getOrNull(level)`），`DEBUGGER_RESULT failures=4`、四条 `DEBUGGER_FAIL C`、退出码 1；还原后摘要逐字节回到原值。证据 `b7b-debugger-negative-frame-order.log`。这条必须有，因为"两帧都在"和"内层在外"是两件不同的事——用例 C 的两帧是**同一个方法**的两次调用，只有值（`note=inner/outer`、`times=2/1`）能区别它们，名字不能。
2. **判据自身**：对通过日志做六处篡改（删掉 Kotlin backtrace 块、让 `line`/`declared` 不同步、把 frames 归零、加第三条 ERROR、删掉抛出诊断、注入一条 `DEBUGGER_FAIL`），`validate_scene_output` 六次全部拒绝 ⇒ 新加的断言没有一条是空的。
3. **部署语料契约（计划外）**：新增的 `debug_store.kt` 一开始没有 `kotlin_state`，而 `phase1l.gd:42-66` 会枚举 `res://scripts/` 下**每一个** `.kt`、各建一个 Node2D 并 `node.call("kotlin_state")`。引擎印 `Invalid call. Nonexistent function 'kotlin_state (via call)' in base 'Node2D (debug_store.kt)'`，GDScript 就地中止 `_ready` ⇒ `PHASE1L_MAP`/`_STRAY`/`_TAIL_STATE`/`_RESULT` 四行全消失、`frame=600` 说明进程是被 `--quit-after` 结束的，而没跑 `_cleanup()` 的场景把 Script 引用带到了静态析构：**`1 ObjectDB instance was leaked at exit` 之后 `DEVELOPMENT_EXIT_CODE=-11`**，正是 `phase1l.gd:16-19` 自己写明的那条崩溃。修法是补契约（`DebugStore.kotlin_state()`），不是放宽断言。证据 `b7b-corpus-negative.log`。**这一条的普遍含义**：往 `binding/src/scripts/kotlin/` 放任何新脚本都自动进入 phase1l 的语料，必须声明 `kotlin_state`；而"驱动中止"这种失败形状不会报 `failures=N`，它以段错误收场——`dev.py` 的 `Leaked instance|leaked at exit` 那条正则在这里是唯一先出声的判据。

**与 C# 4.8 基线的对照**：C# 侧只有帧是真的，`debug_get_stack_level_locals`/`_members`/`debug_get_globals`/`debug_parse_stack_level_expression` 四个都是空实现（[csharp_script.h:595-600](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.h#L595)，行首就写着 `/* TODO */`），`get_member_line` 直接 `return -1`（[csharp_script.cpp:2980-2982](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.cpp#L2980)，注释 `// TODO omnisharp`）。⇒ **变量查看这一格本实现领先基线**，断点这一格两边都不是"扩展能自己做"的事（C# 靠 OmniSharp/调试代理，走的是另一条通路）。

**实测数字**：`dev.py check` **56 场全绿、exit 0**，部署摘要 `84c65f435b6840a8`；`debugger_probe` 逐格 `A frames=0 empty=true globals=0 key_error=0` / `B frames=1 func=debug_capture file=res://scripts/debug_store.kt line=33 declared=33` / `C frames=2` / `D worker_frames=0` / `E error_path_delta=1` / `F depth=0` + 抛出文本，尾巴 `thread_enter=1 thread_exit=1`（用例 D 那条 Thread 被引擎登记并由 `_thread_exit` 归还）、`boundary=1 boundary_sites=DebugStore.debug_throw:1`、`instances_alive=0 pending_release=0 script_refs_held=0`。这一场**不进 `dev.PROBES`**（与 `phase1*`/`editor_rebuild_probe`/`revision_probe` 同列），因为它驱动的是桌面编辑器侧的语言对象，不是产物内的分派器。

> **`[纠错@#60 2026-11-05]` 上面这一段里的 `F depth=0` 引的是注释，不是运行输出。** 用例 F 当时把断言写在**做出那次被拒绝调用的同一个 GDScript 函数**里，而 GDScript VM 在引擎拒绝之后**中止当前函数**、控制权回到调用者继续（`_ready` 因此照样走到 `_finish()` 并印 `DEBUGGER_RESULT failures=0`）⇒ 那些断言从来没执行过，归档的 `b7b-debugger-after.log` 里根本没有运行期的 `DEBUGGER_F` 行。同一句里"这一场不进 `dev.PROBES`"也已被 #60 推翻：它现在进 `dev.PROBES`，在三端六个产物里各跑过一次。详见 §5novemtriginties。

**边界（尚未证明的）**：`[未验证]` **断点命中**——不可达，见上；要证明它需要引擎侧改动或另一条通路。`[未验证]` **编辑器 GUI 里的调试会话**（在编辑器里点行号槽设断点、看变量面板、单步）：本批全部在 headless 下由 GDScript 驱动，属于 #18 同一条鼠标面。`[未验证]` **远程调试器的线上往返**：`remote_debugger.cpp` 的形状约束是按读码满足的，没有真的连过一个编辑器前端。`[未验证]` **`_profiling_*` 五个虚方法**：注册了、引擎没要过（本场计数器为 0），所以只证明"不再打 `Required virtual method`"，不证明 profiler 数据正确。`[未验证]` **`_get_member_line` 的真行号**：现在答的是能自圆其说的值，不是源码行，属于下一批。`[未验证]` **`debug_parse_stack_level_expression` 的复合表达式**：只支持裸标识符，`a.b`/`f(x)` 交回空串。**`[已更正@#60]` 产物内（macOS/iOS/Android）**：原文写"这场没进 PROBES，产物里的调试协议一次都没跑过"——现在它进 `dev.PROBES`，六个产物（macOS debug/release、iOS 模拟器、Android debug/release）里各跑过一次并全绿，见 §5novemtriginties；仍**未**验证的是编辑器 GUI 调试会话与远程往返那半。

## 5novemviginties. Variant 槽的构造状态：三个引擎 proc 无条件 placement-construct，"没崩"不是判据，复用槽要重新武装 [已验证@P0-1 2026-11-04]

**缺陷的形状（评审 P0-1）**：`NodeAccess.callGenerated` 先申请一块未构造的 32 字节，再在 `try` 里解析 `method(type, name, hash)` 与 `objectOf(id, type)`——两者都能抛（哈希不在 dump 里、类不认识、对象已死、cast 失败），而 `finally { result.destroy() }` 无条件把那块内存交给 `variant_destroy`。评审的判据要求是原话："**错误hash/错误class/死receiver重复负例要证明未构造槽不析构，正常/引擎拒绝槽恰好析构一次，不能只凭未崩。**"

**为什么"没崩"在这里恒真**（这一条是本批最贵的测量）：单精度构建下 NIL Variant 是四个零字节，而 `memScoped` 帧留下的通常就是零 ⇒ `variant_destroy` 读回一个 NIL、析构它、什么都不打。**改前那一版跑完 56 场全绿、退出码 0、引擎一条诊断都没有**（`logs/qoder-parity/p0-1-slot-before.log`，构建 `5dba03f923f372d1`）。唯一能命名这个形状的是"**carve**"计数：一次拒绝居然雕出了一个返回槽。所以返回槽必须是**自己的一对计数器**，不能钉进程级总数。

**三条引擎事实（都读了 pinned 源码，不是推理）**：

| proc | 行 | 事实 | 后果 |
|---|---|---|---|
| `object_method_bind_call` | [gdextension_interface.cpp:1335-1348](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1335)（`:1341`） | `memnew_placement(r_return, Variant(mb->call(o, args, p_arg_count, error)))`，`r_return` 是 `GDExtensionUninitializedVariantPtr`，**无条件** | proc 返回之后槽里必有活 Variant，**包括 `CallError` 非 OK 的那条路** ⇒ 恰好欠一次释放；proc 之前欠零次 |
| `variant_construct` | [:837-849](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L837)（`:838`） | `memnew_placement(r_base, Variant);` **在匹配之前** | 类型不匹配被拒也留下一个构造好的 NIL，仍要释放 |
| `variant_get_keyed` / `variant_get_indexed` | [:431-438](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L431)（`:436`）/ [:440-448](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L440)（`:445`） | 两个都收 `GDExtensionUninitializedVariantPtr r_ret` 并**无条件** placement-construct；越界那次答的是构造好的 NIL（`variant_setget.cpp:1160-1175`） | 一个被**循环复用**的槽每次迭代都是一次新构造 ⇒ N 个元素欠 N 次释放，不是一次 |

**实现**：`VariantSlot` 带两个字段（`constructed` / `released`），四个工厂把承诺写进类型——`uninitialized`/`permanent`＝"下一句就是无条件构造的 proc"，`raw`＝"不承诺，欠一次 `markConstructed()`"，`returnSlot`＝`raw` 但单独记账（`NodeAccess.callGenerated` 是唯一调用者）。`callGenerated` 的顺序改成**先 `built` 参数 → 再 `method()` → 再 `objectOf()` → 最后才雕返回槽**，proc 回来立刻 `markConstructed()`；同类调用点一并审计（`NodeAccess` 六处、`SignalArguments` 两处、`Marshalling` 三处都从 `uninitialized` 换成 `raw` + 显式标记）。账本从两格长到六格：`slot_alloc` / `slot_destroyed` / `slot_destroy_skipped` / `slot_destroy_repeat` / `slot_return_carved` / `slot_return_unconstructed`，计数器用 `kotlin.concurrent.AtomicLong` 而不是 `BindingLock`——`destroy()` 要调 `variant_destroy`，而锁的第一条规矩是**锁内不得触达引擎**（`BindingLock.kt:29-33`），且 `ResourceFormatLoader::_load` 在 worker 线程上也会雕槽。

**测量窗口必须在 Kotlin 里，不能在驱动里**：GDScript 一句 `store.call("slot_read", id)` 在到达 `callGenerated` 那一个返回槽之前，派发路径自己就要花掉约 110 个槽。所以 `api_store.kt` 新增 `measured { }`（`SlotLedger.reading()` 前后取差），驱动只读它交回来的 `slots=a/b/c/d ret=e/f`。

**引擎的诊断路径会重入本层**（本批第二条只有实测才知道的事实）：向 `classdb_get_method_bind` 问一个 pinned 引擎没有的哈希，引擎在 `gdextension_classdb_get_method_bind`（[:1650](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1650)）`ERR_PRINT`；`_err_print_error` → `ScriptServer::capture_script_backtraces(false)`（`core/error/error_macros.cpp:126`）向**每一个已注册语言**要栈 ⇒ B7b 那 11 个 `debug_*` 虚方法在同一个测量窗口里雕出 **9 个**槽。九个都构造并释放、都不是返回槽——这正是 M4（过期哈希）只钉 `ret=0/0` 而不钉 `slots` 的理由，也是"返回槽必须单独一对计数器"的第二个理由。

**驱动 `api_probe.gd` 用例 M（五次测量调用 + 一个 M0→M6 括号）**：

| 用例 | 调用 | `slots=carved/released/skipped/repeat` | `ret=carved/unconstructed` | 答案 |
|---|---|---|---|---|
| M1 | `Label.get_text`（正常） | `1/1/0/0` | `1/0` | `slot` |
| M2 | 错类（Timer 当 Label） | `0/0/0/0` | `0/0` | `ERROR … is not a Label` |
| M3 | 死 receiver | `0/0/0/0` | `0/0` | `ERROR … is no longer alive` |
| M4 | 过期哈希 | `9/9/0/0` | `0/0` | `ERROR Missing Godot method Label.get_text` |
| M5 | 引擎拒绝调用（`set_text` 少参数，`CallError=4`） | `1/1/0/0` | `1/0` | `ERROR …(engine call error 4)` |

M2/M3 的 `0/0/0/0 ret=0/0` 就是评审要的"**未构造槽不析构**"，M1/M5 的 `1/1 … ret=1/0` 就是"**正常/引擎拒绝槽恰好析构一次**"；`_slot_call` 对每一次调用另断 `skipped == 0`、`repeat == 0`、`ret_unconstructed == 0` 且 `carved == released`，M0→M6 括号再断总量相等且 `>= 11`（两次应答 + 九次诊断）。`dev.py` 侧把 M 的七个 `API_SLOTS` 格与五个 `API_SLOT_CALL` 格逐条钉死（`expected = {"M1": (1,1), "M2": (0,0), "M3": (0,0), "M5": (1,1)}`、`returns["M4"] == 0`），数字用 `\d+(?:\.\d+)?` 读——Godot 4 的 `print()` 把整值浮点印成 `2899.0`。

**[已更正@#65/P0-5 2026-11-05]** 上表 M5 那一行与这一段里的三个数字**已被重切，不是被推翻**：本节当时用 `Label.set_text` 少参数去要一次"引擎自己拒绝"，而 P0-5 查出 release 模板下那条路根本不是拒绝而是 UB（引擎的 arity 检查在 `#ifdef DEBUG_ENABLED` 里，见 §5octotriginties），于是①M5 换成一条**不受 DEBUG 门控**的引擎拒绝（`Object.call` 的 vararg 绑定，`object.cpp:696-708`），实测 `slots=3/3/0/0 ret=1/0`、答案 `(engine call error 1)`——3 而不是 1，因为 `SArg.Name` 经 `variantWriteStringName` 的 String 中间体（`SignalArguments.kt:224-234`）花掉两个槽，加返回槽一个；②新增 **M6** 钉绑定自己的 arity 守卫，实测 `slots=0/0/0/0 ret=0/0`、答案 `declares 1 argument(s) but this call site passed 0`，另加一格 `api_call_arity_refused=1`（`API_ARITY_REFUSED=1`）；③括号改名 M0→M7、下限由 `>= 11` 改 `>= 13`，`dev.py` 的 `expected` 里 `"M5": (1,1)` 改 **`(3,1)`**（这对数是 `(雕出的槽, 雕出的返回槽)`，不是 `(雕出, 释放)`；`slots=3/3/0/0 ret=1/0` 里"释放"那一格由上面那条 `carved != released` 的独立断言管）并加 `"M6": (0,0)`。六个测量调用与 `slot_alloc`/`slot_destroyed` 的括号对账本身一字未动。

**三个负例都跑出来了**：

1. **改前重建**（`p0-1-slot-before.log`，`5dba03f923f372d1`）：`failures=3`，而 `slot_destroy_skipped`/`slot_destroy_repeat` **全是 0**、引擎一句话都不说 ⇒ 释放侧的格子抓不到这个缺陷，只有 carve 计数抓得到。
2. **顺序错、跟踪对**（`p0-1-slot-negative.log`，变异构建 `695e51513927ff7f`）：把 `returnSlot` 的雕法挪回 `method()`/`objectOf()` 之前 ⇒ `failures=19`、`slot_return_unconstructed` 非 0、退出码 1。这是同一句话的另一半：**先雕后验**会被 `ret_unconstructed` 点名。
3. **复用槽的回归（本批自己踩到的红，也是最有价值的一条）**：`released` 一开始写成**粘性**的，于是 `walkIndexed`（`GodotContainers.kt`）那个被循环复用的元素槽在第一次 `destroy()` 之后再也释放不了任何东西 ⇒ `object_list_probe` `failures=5`、`slot_destroy_repeat=20→21`、`Gradient:3`（多一条活引用）、`2 ObjectDB instances were leaked at exit`（`p0-1-slot-objlist-regression.log`）。定位靠一次临时的 `traceRepeat()` 栈打印（**已在提交前删除**），六条栈全指向同一处：`walkIndexed` ← `ScriptCallFrame.arrayElements` ← `nodeListArg` ← 生成的 `objectliststore_kotlin_ids`。修法是让复用合法：`markConstructed()` **重新武装**槽（`released = false`），两个复用点（`walkIndexed` 的元素槽、`readDictionary` 的值槽）改用 `raw` + 每次 proc 之后标记。修完 `Gradient:2`、`released=2 left=0`、`ref_destroy=4`（与 HEAD 基线逐格相同）、`failures=0`、无泄漏。**普遍含义写进账本 KDoc**：`slot_alloc` 与 `slot_destroyed` **互不封顶**——前者按存储块数，后者按释放次数，一个被复用的槽一次分配、N 次释放，所以跑过容器遍历的进程 `slot_destroyed > slot_alloc` 是对的；任何拿这两格相等的断言都必须先说清它排除的是哪一种。

**最终实测**：构建 `80fc259ec5190dbf`，`python3 dev.py check` **exit 0、56 场全绿**（`p0-1-slot-check.log`）；`api_probe` `API_RESULT failures=0` 且 M 五格如上（`p0-1-slot-after.log`）；`object_list_probe` `OBJLIST_RESULT failures=0`、`OBJLIST_REFS=size=2 refs=LabelSettings:2,Gradient:2`、`OBJLIST_RELEASED=released=2 left=0`、六格 `slot_destroy_skipped=0 slot_destroy_repeat=0 slot_return_unconstructed=0`（`p0-1-slot-objlist-after.log`）。**产物侧未重跑**（macOS/iOS/Android 的库与 `project_state` 指纹落后于工作树），与 #60 那条成对重导出的账一起收。**[已更正@#65]** 产物侧已在 #65 随新公共运行时重跑：macOS 两个变体各 12 场、iOS 模拟器 12 场全部 `failures=0`、七项清理账本归零，六格槽账本在两端产物里都被观测到；Android 见 §5octotriginties 的常设测量。
## 5triginties. 派发出口对账：写入时所有权（§5untriginties）落地之后，这一趟降级为防线 [已验证@P0-2 2026-11-04；粒度已被 §5untriginties 取代]

> **本节现在的地位**：写入时契约（赋值那一瞬 take→install→release）由 §5untriginties 的生成访问器实现并验收，两条写通道都走它。本节描述的派发出口对账**保留为防线**，它剩下的唯一正当对象是"两次属性访问之间被改动的可变别名"以及任何将来出现的、生成器没有改写到的声明拼写。本节原文里"一致性在派发结束时恢复，不在赋值那一瞬"那句**粒度声明已被推翻**——评审拒绝了把"立即"重定义为"回到引擎之前"，理由与实测见 §5untriginties。

§5novemdecies 让属性通道第一次承载引用，并定下"一层一条租约"的规则；但那条规则当时只有**一个**执行点：`siSet`。而字段有两条改写通道，第二条根本不经过任何回调。

**缺陷（改前实测）**：`@Export var style: RefCounted? = null` 是用户类里的一个普通 Kotlin 字段。`style = null` / `style = other` / `pack = listOf(a, b)` 写的是那个字段本身，引擎的 `Object::set` 不在路径上，`siSet` 收不到任何通知。于是 `PropertyRefs` 在引擎 `set` 时取的租约就此**过期**：字段已不再指名 A，而租约还持着 A 的一条引用。唯一纠正它的地方是 `siFree` 里的 `OwnedRefs.releaseAll`——也就是宿主的整个生命周期。这正是评审判据点名要拒的答案："不能以宿主死亡最终归零或 isAlive 守卫代替所有权修复"。反方向同理：Kotlin 侧赋进去的 B **没有**任何租约，只有调用方局部变量那一条引用，局部一走 B 就死，而字段还指着它——一个 use-after-free 窗口。

**为什么不能靠生成访问器/委托/编译器改写**：字段属于**用户的类**。生成器产出的是 `ExportHolderState`，它持 `val user = ExportHolder()` 并通过 `user.style` 读写；要拦截赋值就得改写用户类里的访问器，那需要 Kotlin 编译器插件，本项目没有。逐样例手写 setter 更不行——评审明确要求"不用逐样例手工 setter 冒充通用实现"。

**采用的形状：在每次进入用户代码的派发出口做一次对账。** `PropertyRefs.reconcile(state, properties)`：

1. 用**生成器已经产出的同一个 `read` 访问器**读回字段——就是 `siGet` 用的那个 lambda。两条通道因此不可能对"属性现在持有什么"各说各话，没有任何第二份读实现。
2. `refCountedIds` 把读回的值化成**活着的引用计数 id 的多重集**（多重集，因为容器可以把同一个资源指名两次，而引擎通道的 `take` 就是按出现次数逐条取的）。
3. 把已持票据**按 handle id 与多重集匹配**：仍被指名的票据**保留**（`OwnedRefs.handleIdOf` 是为此新加的读，一张票据只是个不透明数字，没有它就只剩"全放全取"一种做法，而那会让资源在两步之间少一条引用）；
4. 给未匹配上的名字取新引用，然后释放未匹配上的票据。**先取后放**，与 `swap` 的 new-before-old 同一条纪律。

**要不要读回由声明拼写决定**，不需要改生成器：可导出的对象拼写是**封闭集** `{Node, Node2D, RefCounted}`（`binding/script-tables.gradle.kts:383` `objectExportTypes`），生成器把它看见的那一个写进 `className`（标量引用）或 `elementClass`（容器元素）。所以 `ScriptProperty.holdsReferences = className == "RefCounted" || elementClass == "RefCounted"` 是**完备**的判定，`Node`/`Node2D` 没有引用计数可言。没有资源导出的类拿到空列表，整条对账跳过（`ScriptClass.refBearingProperties` 每类算一次）。这只是**预筛**：真正取引用前 `refCountedIds` 仍向引擎问一遍 `NodeAccess.isRefCounted`，所以声明是 `RefCounted` 而对象已死的情形一样不取。

**两个入口都挂了**，因为用户代码有两条路进来：

- `siCall` —— 方法体。挂在 `frame.endCall()` **之后**：释放租约可能把资源降到 0，其析构可能重入本语言，而重入的派发不能看见本帧还活着的 `Callable` 借用。体抛出时**也**对账（`ranUserBody` 在 `userBoundary` 之外置位）：写了字段再抛的体留下的正是同一条过期租约，而 `userBoundary` 已经把异常接住了，这里是唯一能回滚的地方。arity 拒绝与名字未命中不跑——没有用户代码跑过，无账可对。
- `CallableBridge.invokeHandler` —— 闭包。信号处理器**不是** `siCall`，所以只挂前者的话，闭包里的改写要等到下一次方法调用碰巧到来才被收回。连接只带 owner id，故走 `KotlinScriptType.reconcilePropertyLeases(ownerId)`：类由**实例自己的 `scriptName`** 解析（与 `declaresSignal` 同一个问法），换过脚本的宿主对的是它实际携带的那张表。

**粒度必须写明，不能含糊**（**已被 §5untriginties 推翻，原样留档**）：一致性在**派发结束时**恢复，不在赋值那一瞬。没有编译器插件、字段属于用户类，所以"立即"的含义是"回到引擎之前"——由**调用**界定，而不是由宿主寿命界定。跨调用留存的别名（`private var packAlias: MutableList<…>`，字段始终指名同一个容器对象）其改动由下一次派发收回；再没有下一次派发时由 `siFree` 的 `releaseAll` 兜底。这不是"宿主死亡归零"的旧答案：k1–k6 的每一格都在**宿主存活**期间测。——评审不接受这个粒度：它把"立即"重定义成了"回到引擎之前"，而窗口是真实可观察的（见 §5untriginties 的三条触发）。别名那半句仍然成立，但现在是 getter 上的 `settle` 在**下一次读**时收回，不是下一次派发。

**四格账本**（`KotlinScriptType.count`，未登记的键名会静默什么都不做——§5viginties 那条教训）：`prop_reconcile_take` / `prop_reconcile_drop` / `prop_reconcile_fail`（字段指名的资源取不到引用）/ `prop_reconcile_skip`（引用型属性没有访问器可读回）。后两格**必须为 0**，`_ledgers()` 把它们钉成进程级不变量：任一格非 0 都是一条**静默地永远不还**的租约。

**判据为什么取存活而不是引用计数**：从 GDScript 读 `get_reference_count()` 会把读它的那个 Variant 也算进去（`_refs()` 因此绕道脚本自己的字段），而 k 组要测的是"调用方那一条放掉之后还剩谁"。所以每一格都先把 GDScript 侧引用降到只剩租约，再断 `is_instance_id_valid` 的真假——资源**当场死**就是租约当场还了，宿主全程活着。

**三份负例**（都是真跑出来的，不是"没崩"）：

1. **两个钩子都关**（`p0-2-ownership-before.log`，变异构建 `7dec5acd6792e3ff`）＝改前状态：`failures=31`，k1 3 格 / k2 7 格 / k3 5 格 / k4 5 格 / k5 3 格全红，`j` 组 5 格（含 `owned_live` 不归零、owned 账不平），g 组 3 格（本批按修复改过的两格＋新增的 `prop_reconcile_take` 一格）。**k6 一格未执行**：k5 留下的死包装器使 `kotlin_pack_text` 读 `item.referenceCount` 时在边界内抛出被拒（`SCRIPT ERROR: Invalid call. Nonexistent function 'kotlin_pack_text (via call)'`），GDScript 就地中止函数。这不是判据变弱，而是额外一条证据——**缺租约两个用例之后会变成一次硬调用失败**。
2. **只关闭包钩子**（`p0-2-closure-negative.log`，`ad3c3654a4bbe193`）：`failures=2`，**只有 k6 红**，k1–k5 与 g 全绿 ⇒ 两个入口互相独立，方法通道的对账盖不住闭包通道。
3. **把对账改成"全放全取"**（`p0-2-retake-negative.log`，`7804bfe526729e0d`）：`failures=7`——k5 的 take/drop 计数 4 格、k6 的"未改写字段"2 格、g 的 take 1 格，而**所有存活断言全绿**。这条负例的意义是双向的：变异**不泄漏、只 churn**，所以它证明的是那几格计数判据**承重**（一条"全放全取"的实现能骗过所有存活断言），同时也说明票据保持是可单独测量的性质，不是存活断言的副产品。

**g 组随修复改变的两格，改的是期望而不是判据**：`kotlin_keep_style_direct` 之后 `refs` 由 1 变 2、`owned_live` 由 +1 变 +2。原因正是本条：属性现在为 Kotlin 侧的写取了**自己的一条**引用，与引擎 `set` 同形（GDScript `var a = LabelSettings.new(); obj.set("style", a)` 也是 2）。两条引用都在 `siFree` 由同一个 owner 身份归还，`holder.free()` 之后 `owned_live` 仍回到组起点。

**g 组记录的另一方向缺口——已由 §5untriginties 关闭，`kotlin_hold_style_direct` 从悬空负例变成正例**：该用例是 Kotlin 侧 `instantiateRef` 之后自己 `release()` 掉创建引用。在派发出口对账的形状下它仍留下悬空包装器（对账跑到时该 id 已死，`isRefCounted` 过滤掉它，故不取租约），当时按"原样保留、未宣称修好"记录，属 §5novemdecies 的既有边界。评审指出这恰好证明**新凭证取得晚于一次合法的创建凭证释放**：`style = fresh; fresh.release()` 里 `release()` 是完全合法的，而字段此刻已指名 B，属性却还没有自己的引用。写入时访问器把顺序倒过来——`take` 在 `field = value` **之前**跑——所以 `fresh.release()` 放掉的是调用方那一条，属性那一条已在手，字段里的 B 存活。实测见 §5untriginties 的 g1。

**最终实测**：构建 `f0a382cca0ee13d7`（恢复实现后与首次绿run同哈希），`python3 dev.py check` **exit 0、56 场全绿**（`p0-2-check.log`），`export_probe` `EXPORT_RESULT failures=0`（`p0-2-ownership-after.log`）；尾态 `prop_reconcile_take=8 prop_reconcile_drop=12 prop_reconcile_fail=0 prop_reconcile_skip=0`、`owned_open=42 = owned_released 29 + owned_dropped_on_free 13`、`owned_live=0`、`owned_gone=0`。**产物侧未重跑**（macOS/iOS/Android 指纹落后于工作树），与 #60/#65 一起收。

- 旧登记按 owner ObjectID + resource ObjectID 匹配，不能区别同一节点 set_script 后的新旧脚本，也不能区分同一资源的多条持有引用。现由 OwnedRefs 产生唯一 ticket；每个 Kotlin GodotScript 有独立 referenceIdentity。生成的 ScriptObject.scriptUser 暴露实际用户对象，登记在 BindingLock 内核对 instanceStates[id].scriptUser === owner。检查与登记之间若宿主失效，登记失败并归还刚取得的引用。siFree 按旧脚本身份移除该实例全部 ticket，显式 release 只原子认领一个 ticket；引擎 unreference 在锁外执行，避免重入死锁。
- 包装器 ownsReference 从 ticket 登记表读取，不保留宿主回收后仍为 true 的过期布尔值。release 不按 owner/resource 猜测哪条引用属于自己。公开 Callable 宿主入口也拒绝已卸载或已被替换的 Kotlin 用户对象。
- classdb object_destroy 是直接 memdelete，不是 unreference。withInstantiated 的返回 Variant 仍持有 RefCounted 时，异常分支必须让 Variant 析构归还该引用；只对不受 Variant 管理的普通对象执行显式销毁。反例包含 instantiateRef(Node/Node2D) 及 instantiate(Resource/RefCounted)，预热后各循环 100 次，对比孤儿节点集合和引擎对象数。
- defect_probe 的旧版本既未接入回归，又把 KotlinScript 资源当节点，子函数提前报错后仍打印 failures=0。已彻底重写，使用实际挂载的 DefectProbeStore 用户类；5 组 443 条断言，整场任何中止都缺少成功标记。桌面回归现为 47 场。
- iOS 的 OsLogLogger 把脚本输出写入 Apple 统一日志；不能把空 stdout 当作通过，也不能用之前的结果 JSON。新 probes 入口按每次启动 PID 获取日志，并使用四个独立应用进程执行桌面原始断言（没有模拟器跳过分支）。ProbeResult 等调用栈退出后释放当前场景，等待八帧排空队列，再核对实例、引用和 Callable 的七条零值账本及 conn_created == conn_engine_freed。JSON、原始成功标记与非预期错误检查同时成立才通过。终止残余 UIKit 进程不算引擎 shutdown 验证；真机、Release 与系统终止路径仍待验收。

## 5untriginties. 写入时所有权：构建期**保行**源码改写把 take→install→release 装进用户自己的字段，两条写通道从此共用一份逻辑 [已验证@P0-2 2026-11-04]

§5triginties 把一致性放在派发出口。评审拒绝了这个粒度，理由是可观察的：契约是**赋值那一瞬**先取新凭证→装字段→还旧凭证，而"回到引擎之前"把窗口留在了方法体内部。三条现成触发，全部必须在**同一个 Kotlin 方法内部**看到：

1. `style = fresh; fresh.release()`——`release()` 放掉创建凭证是完全合法的，字段此刻已指名 B，而属性还没有自己的引用 ⇒ 悬空。把 g 组保留为缺口恰好证明**新凭证取得晚于一次合法的创建凭证释放**。
2. 引擎 `set` 唯一持 A，同一方法内 `style = null` 后立刻查 A 的存活/计数 ⇒ A 仍被旧票据持有到方法出口。k1 只在 GDScript 调用**返回后**观察，漏掉这个窗口。
3. 外部可变别名（`packAlias.add(x)`）或另一个脚本改目标字段 ⇒ 不保证目标实例的派发出口会跑。

**为什么这次能用生成访问器（上一节说不能）**：上一节的论断是"改写用户类里的访问器需要 Kotlin 编译器插件，本项目没有"。前半句对，后半句的推论不对——**不需要编译器插件，构建期改写源码就够了**。字段属于用户的类这一点没有变，变的是拦截发生的时刻：不在编译期插桩，而在编译**之前**改文本。

**机制：`generateScriptTables` 除引擎侧表外另出一份改写副本。**

- 输出到 `binding/build/generated/godotScriptSources/`；`binding/build.gradle.kts` 的 `sourceSets.named("nativeMain")` 用 `kotlin.srcDir(rewrittenScriptDir)` 取代原来的 `src/scripts/kotlin`，所以**编译器看见的是副本**。
- `deployScriptSources` **仍部署作者的原字节**，引擎侧那张表也**仍从原文解析**。加载器拿到的是作者的文件，编译器拿到的是改写副本，两者在每一个行号上一致。
- 改写是**只追加、且只追加到声明所在的最后一行**：

  ```
  @Export var style: RefCounted? = null; set(value) { val leases = ExportedRefs.take(this, "style", value); field = value; ExportedRefs.install(this, "style", leases) }
  @Export var pack: List<RefCounted?> = emptyList(); get() = ExportedRefs.settle(this, "pack", field); set(value) { … }
  ```

  ⇒ **零行号漂移**。这是承重的，不是整洁癖：`dev.py:2066` 断言 `atos` 输出里出现 `(fault_probe.kt:{call_site})`、`dev.py:543` 断言 `player\.kt:\d+:\d+`，两处都按 basename + 行号取；调试器的声明表、编译错误报告、符号化全读同一批行号。任务里因此有一条 `check(改写副本行数 == 原文行数)`，任何漂移直接变成**构建失败**而不是静默的证据腐坏。
- 行内初始化式（或 getter）之后必须补 `;`，否则 `set` / `get` 被 Kotlin 解析成中缀调用。这是本批踩到的第一个红：不加 `;` 时 `compileKotlinMacosArm64` 解析失败。
- `ParsedProperty` 因此新增 `declarationEnd`（分词器给出的声明末 token 的 `end` 偏移），`rewriteSources` 按 `declarationEnd` 排序后带 `shift` 逐个 `insert`。

**改写谓词是完备的，因为可导出对象拼写是封闭集。** `objectExportTypes = setOf("Node", "Node2D", "RefCounted")`（`binding/script-tables.gradle.kts:383`），于是

```
holdsReferences() = writable && (type == "RefCounted" || containerElementType(type) == "RefCounted")
```

覆盖了全部会承载引用的声明：`Node`/`Node2D` 没有引用计数，标量与 `String`/`StringName` 不是对象。实测**27 个脚本文件里只有 2 个被改写、共 4 个属性**（`chain_base.kt` 的 `badge`，`export_holder.kt` 的 `style`/`pack`/`styles`），四份文件行数逐一未变。生成日志为此加了一行：`generateScriptTables: N source file(s) carry M ownership accessor(s) in godotScriptSources/`。

**容器额外在每次读时 settle。** `List`/`Map` 字段可以在**不发生赋值**的情况下改变内容——`packAlias.add(x)` 改的就是字段已经指名的那个容器对象，没有任何 setter 会跑。所以容器的 getter 也改写：`; get() = ExportedRefs.settle(this, name, field)`，它把票据与值**此刻**指名的 id 多重集对齐。这是无编译器插件时 Kotlin 能给的最细粒度，且**写明为边界而不是藏起来**：从别名改动到下一次任何人读这个属性之间，票据对应的是旧元素集。标量只加 setter（没有别名可改）。

**运行侧 `godot.binding.ExportedRefs`**（新文件；`PropertyRefs.take`/`giveBack` 已删）：

- `take(owner, name, value)`：`refCountedIds` 化出活着的引用计数 id（逐个 occurrence，`[B, B]` 取两条，与引擎通道逐条一致）→ 每个 `RefCountBridge.reference` + `OwnedRefs.registerIdentity`，计 `prop_write_take`。两种空答分别计数：`prop_write_detached`（incarnation 不是当前挂载的那一个）与 `prop_lease_fail`（对象在 take 之前就死了，`core/object/ref_counted.cpp:74-89` 以返回 false 报告且不动计数）；后者已取到的票据当场全部归还。
- `install(owner, name, fresh)`：`PropertyRefs.swap(state, name, fresh)`，返回值是**被替换掉的票据数**，逐个计 `prop_write_release`。`swap` 在 `BindingLock` **内**改表、**放锁之后**才 release——`unreference` 可能把资源降到 0、其析构可能重入本语言，而重入的派发不能看见半成品表。
- `settle(owner, name, value)`：`PropertyRefs.align`（按 handle id 的多重集 diff：keep/drop/fresh），有变化计 `prop_settle_changed`，然后**原样返回**值。
- `stateOf(owner)` 用**引用相等** `state.scriptUser === owner` 判定：它拒掉被重新挂过脚本的宿主（注册表此时对该 owner id 答另一个 state）和已被释放的实例。替这两者取引用是一条**谁都收不回**的租约——`OwnedRefs.releaseAll` 按"死掉的那个 state 的身份"排空，脱落的 incarnation 不是它。
- 这里**任何东西都不许抛**：这些调用夹在引擎的 `Object::set` 与一次 Kotlin 字段写之间，4.8 两侧都没有异常通道。失败一律是"一个答案 + 一格计数"。

**顺序就是设计**：new-before-old。它同时买到了两件事——`style = style` 不会把唯一引用掉到零（N3 就是反着做的负例），以及被替换进来的资源在整个交换过程中始终有引用。

**引擎通道不需要回滚。** `siSet` 里原先私有的 take/rollback 整段删除，改为完全委托生成访问器：它的两处拒绝（`readPropertyValue` 解析 Variant、生成 `property.write` 落字段）都发生在**赋值之前**，所以没有"已经装上又要拆下来"的形状。两条通道共用一份逻辑 ⇒ 不可能漂移；N1 实测确认了这一点（把 setter 摘掉时**引擎侧的 d1/d2/e5 也一起红**）。

**重入不需要额外守卫。** `align`/`swap` 都在 `BindingLock` 下改 `propertyLeases`、放锁后才 release；票据通过 `leases.remove` **只被认领一次**，所以析构重入回来时那张票据已不在表里。

**四格新账本**（`KotlinScriptType.count`；`counted()` 是一个没有 default 的 `when`，所以每格都要在字段、`counted()`、`probeState()` 三处登记）：`prop_write_take` / `prop_write_release` / `prop_write_detached` / `prop_settle_changed`。

**验收全部在同一个 Kotlin 方法内部观察**，`export_probe` 新增 **w 组**，观察文本由 `_observe(tag, text)` 打成 `EXPORT_OBSERVE <tag> …` 行存档；`_id(state, key)` 是新加的读法——GDScript 的 `_cell`/`_value` 经 `float` 解析，扛不住 64 位负 instance id（第一版就是这么红的：4 条引擎 ERROR `Condition "slot >= slot_max" is true … core/object/object.h:920`，因为 `is_instance_id_valid` 收到了 ObjectDB 从未发过的 id），改用 `int(String)`（`String.to_int()`，64 位）。

正例构建 `6e01d184ef51b33f`，`EXPORT_RESULT failures=0`、退出码 0、全场恰好 1 条白名单 ERROR：

```
EXPORT_OBSERVE w1        id=-9223372006773225980 before=1 alive=false after=-1 field=0
EXPORT_OBSERVE w2        id=-9223372006689339904 created=1 died=false alive=true refs=1 prev=-9223372006722894332 prevAlive=false
EXPORT_OBSERVE w2-self   id=-9223372006689339904 before=1 alive=true refs=1
EXPORT_OBSERVE w2-clear  id=-9223372006689339904 before=1 alive=false after=-1 field=0
EXPORT_OBSERVE w3-list   id=-9223372006555122176 settled=1 added=2 died=false heldAlive=true held=1 removed=0 dead=true
EXPORT_OBSERVE w3-map    id=-9223372006504790528 settled=1 added=2 died=false heldAlive=true held=1 removed=0 dead=true
EXPORT_OBSERVE w4        id=-9223372006454458880 died=false before=true after=false field=0
EXPORT_OBSERVE w6-remount id=-9223372006253132287 created=1 died=false alive=true refs=1 prev=0 prevAlive=false
EXPORT_OBSERVE w6-doomed  id=-9223372006202800639 created=1 died=false alive=true refs=1 prev=0 prevAlive=false
```

逐条对应的判据：**w1** 触发 2——引擎 set 唯一持 A，方法内清 null，A **当场** `alive=false`、属性通道读回 `after=-1`、字段 `field=0`；**w2** 触发 1——方法内建 B、`style = fresh`、`fresh.release()`，字段里的 B 仍 `alive=true refs=1`，再**跨两帧**存活，并经导出通道读回同一个 id；**w2-self** 自重赋值不掉零（N3 的红点）；**w3-list / w3-map** 触发 3——别名在一次调用内 add 再 remove，getter 的 settle 当场收齐，`held=1`、`died=false`；**w4** 嵌套派发：本帧内被 `joined(7L)` 连上的闭包把字段清掉，`before=true after=false field=0`；**w5** 写后故意 `error(...)`，经 `userBoundary` 展开票据仍在（`boundary_sites=ExportHolder.kotlin_write_then_fail:1`）；**w6** `set_script(null)` 换装与宿主死亡两条路票据全部匹配，`prop_write_detached` 全程 0。

`release()` 那一格叫 **`died=`** 而不叫 `released=`：`RefCounted.release()` → `OwnedRefs.release(ticket)` → `RefCountBridge.release(pointer)` 返回的是 `unreference()` 自己的答案，即"对象是否**死在这里**"，不是"凭证是否交回"。`false` 且字段仍活才是成功形状。

`RefCounted.referenceCount` 从 **Kotlin** 读是安全的（按 id 的 ptrcall，不取引用），从 **GDScript** 读不安全（读它的那个 Variant 会持一条）——所以 w 组的方法内计数可信，而 `_refs()` 在 GDScript 里仍绕道 `kotlin_state`。

**k 组判据整体改向**：k1/k2/k3/k4/k6 现在断 `prop_write_take`/`prop_write_release`，并附 `prop_reconcile_take == 0 && prop_reconcile_drop == 0`——语义是"边界那一趟**不得不去修**写入时访问器已经做过的事"。k5 反过来**只**认 `prop_reconcile_take/drop`（settle 的 `align` 计这两格）加上 `prop_settle_changed == 2`、`prop_write_take == 0 && prop_write_release == 0`——语义是"一次别名改动**没有**被当成一次赋值"。

**g 组重写**：**g1**（原悬空负例）现为正例——`is_instance_id_valid(held_id)`、`_refs(holder) == 1`、导出通道读回一致、`prop_write_take == 1`、`prop_write_detached == 0`、`prop_reconcile_take == 0`、`kotlin_state` 含 `style=<id> refs=1`、`kotlin_style_refs_safe == 1`，随后 `set("style", null)` 让它死并 `prop_write_release == 1`。**g2** 是新的悬空负例，主体从 `RefCounted` 换成一个赋给 `target` 的 `Node2D`：`victim.free()` → `holder.get("target") == null`、`prop_get_dead == 1`、`prop_get_fail == 0`、`kotlin_state` 仍点名那个死 id，`set("target", null)` 治愈。换主体是**诚实保住**不变量的做法而不是删判据：写入时所有权之下 `prop_get_dead` 只可能来自 `Node` 导出（无引用计数，没有任何东西能保它），j 组那条 `prop_get_dead == begin + 1` 因此照旧成立。**g3**（保留创建凭证那条）加断 `prop_write_take == 1` 且 `prop_reconcile_take == 0`。

**三份负例**（都是真跑出来的；每份日志头记录了脚手架原文、构建摘要、退出码与决定性观察行）：

1. **N1 摘掉生成的 setter**（`p0-2-write-time-negative-setter.log`，构建 `b6b083abf666e272`）＝上一轮的出货形状：`failures=39`。价值在于**引擎侧的 d1/d2/e5 也一起红**——两条通道确实统一在同一个访问器上，不是各修一半。
2. **N2 摘掉容器 getter 的 settle**（`p0-2-write-time-negative-settle.log`，`23b774c1d51c5e6b`）：`failures=10`，**只有** w3-list/w3-map 8 格 + k5 2 格，全部标量用例保持绿 ⇒ 隔离成立。方法内 `added=1 died=true heldAlive=false` 对正例的 `added=2 died=false heldAlive=true`——正是触发 3 那个"别名加进来的元素在字段指名它之前就被释放"的窗口，而且是在方法**内部**看到的。
3. **N3 改成先还旧再取新**（`p0-2-write-time-negative-order.log`，`e9deb076dc09b80c`）：`failures=13`，含 `w2-self before=1 alive=false refs=-1`（正例是 `alive=true refs=1`）与 `prop_lease_fail=1`，以及 j 组三格（`prop_lease_fail`/`script_refs_held`/`instances_alive`）。第一版只红 4 格（全是计数格、没有存活格），因为调用方侧的 Variant 把死亡掩盖了；补上 `kotlin_write_self_assign` / w2b 之后才让这条负例长出承重判据。

剥掉 N3 脚手架重建，部署摘要**逐字节回到当时的正例值 `4ae9c90f7a4daa8e`（此后为修正三处**注释里**的过期行号引用，摘要变为 `6e01d184ef51b33f`；两个摘要之间只有注释差异，`EXPORT_OBSERVE` 九行与全部账本格逐字节相同，56 场在两者下都 `CHECK_EXIT=0`）** ⇒ 脚手架没有留在货里。

**最终实测**：`python3 dev.py check` **exit 0、56 场全绿**（`logs/qoder-parity/p0-2-write-time-check.log`），`export_probe` `EXPORT_RESULT failures=0`（`p0-2-write-time-after.log`，含 9 条 `EXPORT_OBSERVE`）；尾态 `prop_write_take=47 prop_write_release=33 prop_write_detached=0 prop_settle_changed=8 prop_reconcile_take=4 prop_reconcile_drop=4 prop_reconcile_fail=0 prop_reconcile_skip=0 prop_lease_fail=0 prop_get_dead=1 owned_live=0 instances_alive=0 boundary=1`，`owned` 账闭合（`owned_open = owned_released + owned_dropped_on_free`，`owned_gone=0`）。ABI 指纹 `ObjectID=8 CaretInfo=40 variant=24 slot=32 real_t=float`、`godot=4.8-beta2 (official)`、`DEVELOPMENT_EXIT_CODE=0`。**产物侧未重跑**（macOS/iOS/Android 指纹落后于工作树），与 #60/#65 一起收。

**留下的边界（明写，不用防线冒充契约）**：可变别名从改动到**下一次任何人读该属性**之间，票据对应旧元素集；再没有下一次读时由派发出口对账、最后由 `siFree` 的 `releaseAll` 兜底。生成器只改写它认识的声明拼写——封闭集之外的新拼法出现时，`check(行数)` 与 k5 的 `prop_settle_changed` 会先红，而派发出口对账仍是那之后的防线。**（这一条容器边界已被 §5duotriginties 关闭；标量侧的 new-before-old 与两条通道共用一份访问器仍然成立。）**

## 5duotriginties. 变更时所有权：容器不能在"下一次读"才对齐——工厂拼写改写让作者手里那个对象**本身**就是持有者 [已验证@P0-2 容器子项 2026-11-04]

§5untriginties 把标量与**整体赋值**关闭在赋值那一瞬，但给容器留了一条读时对齐（`settle` 挂 getter），并把它明写为边界。评审拒绝了这个边界，理由同样是可观察的：

- 原 w3-list/w3-map 在 `alias.add(fresh)` 之后**特意读了一次** `pack.size`/`styles.size`，那一次读触发 settle，然后才 `fresh.release()`——测试自己把票补上了。
- 合法顺序 `alias.add(fresh); fresh.release(); 查 isAlive` 全程不读属性 ⇒ 资源在方法**返回之前**就死，而 getter 之后不可能复活它；`alias.remove` 之后不读，旧元素票据同样滞留。
- 于是"settle 只拥有别名这一个形状"的负例只证明 getter 钩子生效，**不证明变更时所有权**。

**为什么装在字段旁边的包装器不够（不可能性论证）。** 被改动的对象是作者自己造的那一个，作者手里留着它的裸引用：`packAlias = mutableListOf(); pack = packAlias; packAlias.add(fresh)`。Kotlin 层只有三条路：**(a)** 让作者手里那个对象**本身**成为持有者——构建期改写工厂拼写；**(b)** 把内容复制进绑定自己的存储——评审明令禁止（静默复制破坏别名语义，`pack === packAlias` 不再成立）；**(c)** 读时对齐——被拒绝的那条。所以机制是 (a)。这也正是 C#/引擎自己的形状：`Array<Resource>` 里**装着就是持有**，元素寿命跟随 containment，而不是跟随一张另外记的票据表。

**改写谓词：五个覆盖拼写 + 九个拒绝拼写。**

**[已更正@子项 C]** 下面三条 bullet 里的 `factoryEdits` 是**按名字**替换/拒绝的：它不看调用的实际指向，也不看元素类型，于是 `ArrayList<String>(4)` 这种普通辅助代码一起被拒，而 `val xs: ArrayList<RefCounted> = arrayListOf()` 被改成答 `MutableList` 的替换之后**声明的类型不再成立**。子项 C 把它换成类型指向的 `ownershipEdits`（`script-tables.gradle.kts:994`），谓词是 `holdsMutableReferences(有效类型)`：只有元素类型确为 `RefCounted` 的站点才被改写或拒绝，普通代码的拼写、类型与调用绑定一律不动。下面关于**覆盖集/拒绝集的内容**仍然成立，成立的**范围**变了；逐条对照与实测见 §5tretriginties。

- `coveredMutableFactories`（`binding/script-tables.gradle.kts:543`）：`mutableListOf`/`arrayListOf` → `godot.binding.OwnedContainers.listOf`，`mutableMapOf`/`linkedMapOf`/`hashMapOf` → `…mapOf`。
- `factoryEdits`（`:604`）是**同行替换**，所以零行号漂移由 §5untriginties 那条 `check(改写副本行数 == 原文行数)`（`:783`）一并守着；它跳过前面是 `.`/`fun`/`::` 的拼写（`x.mutableListOf` 不是构造），跳过非构造（`isConstruction` 先跳过一个配平的 `<…>` 组再要求 `(`，于是 `MutableList<RefCounted>` 作类型不欠任何东西）。
- `refusedMutableFactories`（`:562`）：`toMutableList`/`toMutableMap`/`ArrayList`/`LinkedList`/`ArrayDeque`/`HashMap`/`LinkedHashMap`/`MutableList`/`MutableMap` ⇒ **构建失败**，报文点名 `文件:行` 并给出补救（换成覆盖拼写，或同时扩 `coveredMutableFactories` 与 `OwnedContainers`）。`report.raiseIfFailed()`（`:790`）在任何写入（`:791`）**之前**跑，且两个输出目录在 `:687-690` 已清空 ⇒ 一次拒绝留下**零份**生成源码，不可能编译或部署一棵半改写的树（fail-closed）。
- 拒绝是真的跑出来的：树里原本有四处 `ArrayList<String>(capacity)`（`api_store.kt:352`、`object_list_store.kt:95/120/145`）在第一批构建就被点名。修法是**照报文换拼写**，不是把 `ArrayList` 加进覆盖集——单个 vararg `listOf(Int)` 重载会把 `mutableListOf(4)` 从"装着 4 的列表"静默变成"容量 4"，而分开的重载名（`listFrom()`/`listFrom(Int)`/`listFrom(Collection)`）对四处草稿站点是范围蔓延。
- `MutableSet` 两边都不在：`objectExportTypes = setOf("Node","Node2D","RefCounted")`（`:383`）把导出拼写封在 `List`/`Map`，类型系统已经 barred 一个 set 去背引用属性。只读构造（`listOf`/`mapOf`/`buildList`/`buildMap`）谁都不能改，无物可持有。
- **这条拒绝现在是一条常设测量，不是一次性负例**：`dev.py` 的 `CASE_REFUSALS` 加了两个族（`refused-mutable-factory-extension` 用 `listOf(1L).toMutableList()`，`refused-mutable-factory-constructor` 用 `ArrayList<String>(4)`，对应 `factoryEdits` 的两个分支），`python3 dev.py verify-generator` 现共 **39 条拒绝 + 5 条正向控制 + 1 次全流水线拒绝**，两条新案例都实测 `exit 1`、点名 `tmp_….kt:8`、措辞 `builds a mutable List/Map the ownership rewrite does not cover`、且**已部署的 dylib 与 `test-project/scripts/*.kt` 逐字节不变**；同一次运行的收尾 `build()` 摘要仍是 `547260d8e79eea42`（`p0-2-container-verify-generator.log`、`logs/development/generator-refusals.json` 40 格）。
  **[已更正@子项 C]** 这一条按名字拒绝的谓词本身被评审判为标准 Kotlin 回归，两个案例的**拼写也随之换掉**（`ArrayList<String>(4)` 在格式化辅助函数里是合法 Kotlin，不该欠任何东西）。现测量为 **48 条拒绝 + 5 条表格正向控制 + 1 条改写正向控制（17 行编译副本断言）+ 1 次全流水线拒绝**，见 §5tretriginties。

**实测改写量**：29 处工厂调用、分布在 8 个文件（`api_store`/`array_store`/`export_holder`/`leak_store`/`object_list_store`/`ref_store`/`signal_args_store`/`thread_ref_store`）；所有权访问器仍是 2 个文件 4 个属性（`chain_base.badge`，`export_holder.style`/`pack`/`styles`）。生成日志为此多一行：`generateScriptTables: N source file(s) carry M ownership accessor(s) and K carry L owning-container factory call(s) in godotScriptSources/`。

**容器 setter 因此换成 `rebind`**（`ExportedRefs.kt:82`；访问器文本见 `ownershipAccessors`，`script-tables.gradle.kts:520`）：

```kotlin
; get() = ExportedRefs.settle(this, "pack", field)
; set(value) { val previous = field; val adopted = ExportedRefs.rebind(this, "pack", previous, value);
               val leases = ExportedRefs.take(this, "pack", adopted); field = adopted;
               ExportedRefs.install(this, "pack", leases) }
```

`rebind` 回答"字段即将指名的那个值"，并把本属性的 claim 挂上去、从 `previous` 上摘下来。三种形状：已是 `OwnedContainer` 的**就地挂**（属性与作者自己的变量指名**同一个对象**，这正是重点：`packAlias.add(x)` 从此是一次被持有的变更）；其它可变 `List`/`Map` **在它自己的存储上包一层**（别名仍看得见每次改动，什么都不复制，计 `prop_container_wrap`）；根本不是可变容器的值**原样装入**（仍可能持引用，`take` 覆盖，但没人能背着属性往里加）。摘 `previous` 让 claim 跟着属性而不是跟着对象：`pack = listOf()` 之后，`pack` 原先指名的那个列表不再欠 `pack` 任何东西。`previous === value` 时跳过，是 `pack = pack` 无害的原因。

**[已更正@子项 C]** 上面"包一层"那一种形状**已删除**，`rebind` 随之改名 `reattach`（`ExportedRefs.kt:82`）。评审的反驳是可验证的、也验证过了：包装器装在**原始存储旁边**，作者手里那个 `rawAlias` 调的是原容器的方法，永远走不到 `OwnedList`/`OwnedMap` 的钩子——共享 backing ≠ 变更可观测，更 ≠ 对象身份相同（`pack === packAlias` 在包一层之后是 false）。运行期也**不可能**可靠地检出"这是个可变容器"：`listOf(1,2)` 在 Kotlin/Native 里返回的就是一个 `ArrayList`，`value as? MutableList<Any?>` 对只读值同样成功。所以这一支换成了构建期的两条规则（声明处 Rule I、赋值处 Rule II），在危险绑定**发生之前**拒绝；`reattach` 只剩两种形状——已是 `OwnedContainer` 的就地挂/摘，和"根本不是可变容器"的原样装入，后者计 `prop_container_raw`（**不是**全局零格：只读字面量合法地落在这里，k5 断的是别名各步的**增量为 0**）。setter 文本同时改成 `take(...) ?: return`，见 §5tretriginties。

`settle`（`ExportedRefs.kt:191`）**降级为容器自己钩子之后的防线**，不再是契约。

**运行侧 `godot.binding.OwnedContainers.kt`（新文件，643 行）**：`OwnedList`/`OwnedMap` 委托到作者自己的存储（`MutableList<E> by backing`），每一个能被接口够到的变更都走 **take → mutate → give back**，与属性 setter 同一个顺序、同一个理由：进来的元素的凭证在容器指名它**之前**就存在，出去的元素的凭证只在容器**不再**指名它之后才归还，所以两端都不曾无持有，`set(index, sameResource)` 不可能掉到零。被 backing 拒绝的变更先 `giveBack` 已取到的票、再**重抛集合自己的异常**（吞掉它会把 `UnsupportedOperationException` 变成静默 no-op）。

- **视图共享父容器的 claims**：`subList(…)`、`iterator()`/`listIterator()`、`entries`/`keys`/`values` 都答同一批属性，所以 `subList(…).clear()`、`iterator().remove()`、`entries` 的 `setValue`、`keys.remove`、`values.remove` 由同一条规则持有。`MutableList.sort()` 在 stdlib 里就是用 `listIterator().set()` 实现的，于是排序也被覆盖。
- **`ContainerClaims` 是写时复制**：`snapshot()` 无锁读、写在 `BindingLock` 下。承重原因是 `BindingLock` **不可重入**，而容器可以在 WorkerThreadPool 线程上被改（`.kt` 加载会到用户代码），所以一次变更依据的快照取一次、不会在它脚下变。挂两次是 no-op（`pack = packAlias` 跑两遍不许让属性欠元素两条引用），摘下答"是否真摘掉了什么"，于是 `prop_container_attach`/`prop_container_detach` 数的是真转移。
- **未挂载的容器什么都不做**：claim 表在属性装入之前是空的，所以同一个改写后的工厂服务每一个脚本里的每一个普通列表（交给边界调用的 `arrayListOf(1L,2L,3L)`、`var held = mutableListOf<RefCounted>()` 读了就还）——纯委托、零记账。挂载才是打开记账的开关。
- **每 claim 一条凭证**：两个属性指名同一个资源就欠它两条，与 `ExportedRefs.take` 对整值写的规则、与引擎容器的形状都一致。`give` 按 **handle id** 找票而不是按位置（一个容器可以把同一个资源指名两次，删掉任一个只还一条）；找不到票计 `prop_container_unheld` 而不是忽略——那意味着容器指名了属性从未持有的东西。
- `equals`/`hashCode`/`toString` **逐个写明**：Kotlin 的 `by` 委托不覆盖从 `Any` 继承的三个成员，而一个按身份比较的列表会改变 `pack == listOf(a, b)` 的答案。
- 这里**任何东西都不许抛**：容器变更夹在用户代码与引擎一次 `unreference` 之间，失败一律是"一个答案 + 一格计数"（`prop_lease_fail`/`prop_write_detached`/`prop_container_unheld`）。

**六格新账本**（每格都要在字段、`counted()`、`probeState()` 三处登记，`counted()` 是没有 default 的 `when`）：`prop_container_take`/`prop_container_release`/`prop_container_attach`/`prop_container_detach`/`prop_container_wrap`/`prop_container_unheld`。

**[已更正@子项 C]** 现**七格**：`prop_container_wrap` 随"包一层"那一支一起删除，换成 `prop_container_raw`（`reattach` 里"根本不是 `OwnedContainer`、但是个 `List`/`Map`"的那一支，`ExportedRefs.kt:93`），另加 `prop_take_dead`（死元素被明确拒绝时计，容器路径与访问器路径共用一格）。`prop_container_raw` **不是**全局零格——只读字面量合法地落在这里；k5 断的是别名各步的**增量为 0**。

**已知静默路径（明写）**：元素在 take 之前就已经死时，`ContainerRefs.refCountedId` 先问 `NodeAccess.isRefCounted(id)`（即 `isClass(id,"RefCounted")`），对死 id 答 false，于是**在 `RefCountBridge.pointerOf` 之前**返回 null、不计数、`prop_lease_fail` 保持 0。抓住它的是 take/release 的**算术**断言，不是某一格计数。

**[已更正@子项 C]** 这条静默路径**已关闭**，评审点名要求"明确拒绝/计数并验证状态一致"。判据不能用 `isAlive`（那会把节点导出与 g2 的悬挂节点负例一起打断），而是包装器自己的 Kotlin 类型：`ContainerRefs.freed`（`OwnedContainers.kt:162`）＝`candidate is RefCounted && id != 0L && !NodeAccess.isRefCounted(id)`——**只有** `RefCounted` 才可能"已死却还被人指名"。两条通道两种答法，因为 4.8 给它们的出口不同：容器路径 `ContainerRefs.take`（`:178`）**抛** `IllegalStateException`（只可能从用户 Kotlin 到达，被 `KotlinScript.kt` 的派发边界接住），且只在 `claims.isNotEmpty()` 时抛——未挂载的普通容器行为不变；访问器路径 `ExportedRefs.take`（`:130`）**答 null**，因为 `Object::set` 没有异常通道，生成的 setter 是 `?: return`，于是旧字段与旧票据原样保留。两条都计 `prop_take_dead`。实测 w16/w17 见 §5tretriginties。

**验收：w 组重排 + 七组新用例，全部在同一个 Kotlin 方法内部、不插任何属性读取。** 别名方法改为返回 `packAlias.size`/`stylesAlias.size`（不再读导出属性）；w3 变成 `add → release 创建凭证 → 查存活 → remove → 查死`，全程不读属性。正例构建 `547260d8e79eea42`，`EXPORT_RESULT failures=0`、退出码 0、全场恰好 1 条白名单 ERROR，18 条 `EXPORT_OBSERVE`：

```
w3-list  id=… created=1 added=2 died=false heldAlive=true held=1 dead=true
w3-map   id=… created=1 added=2 died=false heldAlive=true held=1 dead=true
w7-list  id=… created=1 added=2 died=false alive=true      ← 评审点名的正例
w7-map   id=… created=1 added=2 died=false alive=true
w8       id=… died=false held=true  dead=true               ← iterator().remove()
w9       id=… died=false held=true  dead=true               ← subList(0,size).clear()
w10      first=… second=… firstDied=false firstHeld=true firstDead=true secondAlive=true
         secondBefore=2 secondDied=false secondHeld=true secondDead=true   ← Map.Entry.setValue
w11      first=… second=… firstDied=false secondDied=false bothHeld=true firstDead=true
         secondAlive=true secondDead=true                   ← putAll / keys.remove / values.remove
w12      one=… oneDied=false oneHeld=true oneDead=true twoDied=false twoHeld=true
         threeDied=false threeHeld=true twoDead=true threeDead=true   ← add / set(0,·) / addAll / clear
w12b     id=… died=false before=1 alive=true refs=1         ← 自重赋值不掉零（list）
w10b     id=… died=false before=1 alive=true refs=1         ← 自重赋值不掉零（entry）
w13      id=… added=1 died=true dead=true                   ← 脱离属性后不再持有
```

**w7 就是评审要的那一条**：`alias.add(fresh)` → `fresh.release()` 放掉创建凭证 → 元素 `alive=true`，并且**跨两帧**仍活、经导出通道读回同一个 id；`alias.remove`/`clear` 之后直接观察旧 id **立即失效**（`dead=true`），不读任何属性。w13 是脱离的一半：`pack = listOf()` 之后 `packAlias.add(fresh)` 不取票（`added=1 died=true dead=true`），随后恢复属性。

**尾态账本**：`prop_container_take=19 prop_container_release=19`（**恰好闭合**）、`prop_container_attach=31 prop_container_detach=21 prop_container_wrap=16 prop_container_unheld=0`，而三条防线一格都没动：`prop_settle_changed=0`、`prop_reconcile_take=0`、`prop_reconcile_drop=0`、`prop_reconcile_fail=0`、`prop_reconcile_skip=0`、`prop_lease_fail=0`、`prop_write_detached=0`。`prop_get_dead=1`（只可能是那个被 `free()` 的节点导出）、`owned_live=0`、`instances_alive=0`、`conn_live=0`、`script_refs_held=0`，`owned` 账闭合（`owned_open=89 = owned_released=74 + owned_dropped_on_free=15`，`owned_gone=0`）。`prop_settle_changed=0` 是这一批**最要紧的一格**：读时对齐已经无事可做，所有权确实搬到了变更时。

**[已更正@子项 C]** 上面是构建 `547260d8e79eea42` 的尾态。子项 C 之后（构建 `775411e653b3af2e`、`c-after-check.log`）为：`prop_container_take=22 prop_container_release=22`（仍恰好闭合）、`prop_container_attach=31 prop_container_detach=21 prop_container_raw=29 prop_container_unheld=0 prop_take_dead=2`，防线仍一格未动（`prop_settle_changed=0`、`prop_reconcile_take/drop/fail/skip=0`、`prop_lease_fail=0`、`prop_write_detached=0`、`prop_write_take=47 prop_write_release=33`），`prop_get_dead=1`、`owned_live=0 instances_alive=0 conn_live=0 script_refs_held=0 boundary=1`，`owned` 账闭合（`owned_open=97 = owned_released=82 + owned_dropped_on_free=15`，`owned_gone=0`）。take/release 从 19 长到 22 是 w15/w16/w17 三组新用例，`prop_take_dead=2` 是 w16（容器路径抛）与 w17（访问器路径答 null）各一次。

**k 组改向**：k5 的别名段改认 `prop_container_take/release/attach/detach`，并在 begin 阶段断 `prop_container_wrap` 的**增量为 0**——语义是"属性指名的就是作者手里那一个对象，没有被复制、没有被换掉"。**[已更正@子项 C]** 那一格现在是 `prop_container_raw`，断言语义不变（增量 0），并且不再由计数独担：w15 直接断对象身份（`listSame=true mapSame=true againSame=true`）。

**六份负例**（都是真跑出来的，日志头记录脚手架原文、构建摘要、退出码与决定性观察行）：

**[已更正@子项 C]** N4/N5 里那条 `prop_container_wrap == 0` 断言已随计数改名成 `prop_container_raw`，两份日志是**改名之前**跑的，原样保留作当时的记录、不再声称可原样重跑；本轮新加的负例是 `c-negative-dead.log`（死元素两通道，`failures=10`）与 `c-before-cases.log`/`c-after-cases.log`（生成器逐案例前后对照），见 §5tretriginties。N1/N6/N7/N8 的脚手架与结论不受影响。

1. **N4 工厂改写关掉**（`p0-2-container-negative-factory.log`）：`failures=51`，红的**只有**容器别名用例，且 `prop_container_wrap == 0` 那条断言也一起红。
2. **N5 工厂改写开着、容器钩子变 no-op**（`…-negative-hooks.log`）：`failures=50`，而 `wrap == 0` **保持绿**——把两半隔离开；同时 `prop_settle_changed`/`prop_reconcile_*` 开始有数，证明防线最终会接住，但那不是契约。
3. **N6 摘掉 detach**（`…-negative-detach.log`）：`failures=5`，**全部**是 w13，观察从"脱离后不持有"翻成泄漏。
4. **N7 拒绝拼写**（`…-negative-refusal.log`）：在 `export_holder.kt` 里放一个 `toMutableList()` ⇒ **构建失败**，报文 `export_holder.kt:501` 点名行号（生成器报的行号是 1-based 且正确：`tokenize` 的 `lineOf` 给 1-based，`GeneratorReport.add` 打 `number + 1`，调用方传 `token.line - 1`——已按真实行号核对），且**一份生成源码都不留**。
5. **N8 容器顺序反过来（先还旧再取新）**（`…-negative-order.log`，构建 `f2f3adf9636b3c13`）：`failures=8`，**恰好** w12b×4 + w10b×4，观察从 `before=1 alive=true refs=1` 翻成 `before=1 alive=false refs=-1`。这是 take→mutate→give-back 的承重证明。附带诊断：N8 之下那次"对象已死之后的 take"是**静默跳过**的（`prop_lease_fail` 仍为 0），原因就是上面那条 `isRefCounted(死 id) == false` 的路径——所以抓住 N8 的是存活格与算术格，不是失败计数格。
6. **N1 重测：摘掉生成的访问器**（`…-negative-accessors.log`，构建 `e0b52d43dc601a04`）：`failures=44`，`prop_container_attach=0 prop_container_take=0` ⇒ **挂载只可能来自生成的访问器**，作者手里那个 `mutableListOf()` 本身不会自动安全。但这一份**不是干净隔离**，不拿它当主证：访问器摘掉之后整张脚本表连带退化，方法在跑到一半时变成 `Nonexistent function 'kotlin_state (via call)'`、`instances_alive=4`、w 组的 `EXPORT_OBSERVE` 一条都没打出来。容器机制的隔离由 N4/N5/N6/N8 承担。

**N2 重测（诚实上报）**：把容器 getter 的 settle 摘掉，现在是**退出码 0、`failures=0`**（`p0-2-container-negative-settle.log`），而上一轮同样的脚手架是 `failures=10`。这不是"负例没了"，而是**所有权从读时搬到了变更时**的直接测量：评审允许"保留 getter/dispatch 对账作为防线"，防线被摘掉而契约仍全绿，正是防线已不承重的定义。

**摘要等值约定照旧成立**：剥掉 N8 脚手架重建，部署摘要**逐字节回到 `547260d8e79eea42`**；剥掉 N1 脚手架重建，同样回到 `547260d8e79eea42` ⇒ 脚手架没有留在货里。`python3 dev.py check` **exit 0、56 场全绿**（`logs/qoder-parity/p0-2-container-check.log`），`python3 dev.py verify-generator` 的 39 条拒绝与 `generator-full-build`（`deploy refused, library and sources byte-identical to the last good build`）在同一摘要下全部照旧。**[已更正@子项 C]** 正例摘要现为 **`775411e653b3af2e`**，拒绝数为 **48**，另有 1 条改写正向控制；剥掉 `c-negative-dead.log` 的脚手架重建后摘要逐字节回到 `775411e653b3af2e`。

**留下的边界（明写）**：
- **[已关闭@子项 C]** ~~**不是**覆盖拼写造出来的可变容器（例如作者自己写的一个 `MutableList` 实现类、或从引擎侧交进来的可变列表）走 `rebind` 的"包一层"分支，别名语义与身份都保留；但 Kotlin/Native 的 `is MutableList` 运行期答案不可靠，所以那里是 `as? MutableList` **失败即原样装入**——这一支只有防线覆盖，没有变更时钩子。`prop_container_wrap` 数的是走通的那一支。~~ 评审拒绝把这一条只留成文档："C 仍是当前可接受输入的可靠性缺口，先关闭或可靠拒绝危险绑定"。现改为构建期**在危险绑定发生之前**准确拒绝（Rule I/Rule II，§5tretriginties），运行期不再尝试"包一层"；引擎通道交进来的容器由生成的写语句自己造成 `OwnedContainer`（`owningList`，`script-tables.gradle.kts:3366`），于是"本进程里每一个 `RefCounted` 的可变容器都是 `OwnedContainer`"这句话对两条通道都成立。
- **[已关闭@子项 C]** ~~死元素在 take 时被静默跳过（上面那条 `refCountedId` 路径），靠算术断言抓。~~ 现明确拒绝并计 `prop_take_dead`，两通道各自的状态一致性由 w16/w17 断言。
- `[未验证]` 产物侧（macOS/iOS/Android）未随本批重跑，与 #65/#60 一起收。
- Inspector 里数组/字典行编辑的**鼠标**路径仍未 GUI 实测（#18），与 3.3/3.4/3.8 同一条边界。

## 5tretriginties. 子项 C：非覆盖拼写造出的可变容器**在危险绑定之前**被拒绝，而普通 Kotlin 一处不动 [已验证@P0-2 子项 C 2026-11-04]

评审对 §5duotriginties 的两条 P1 是同一件事的两面，都指向"按名字"这个谓词：

1. **可靠性缺口**：`factoryEdits` 按点前缀跳过覆盖工厂，于是 `kotlin.collections.mutableListOf<RefCounted>()`、`import … as`、`::mutableListOf`、以及"外部函数返回原始 `MutableList`/`Map`"四条路都能绕过改写/拒绝；而 `rebind` 的"包一层"装在原始存储**旁边**，`rawAlias.add(fresh)` 调的是原容器的方法，永远走不到 `OwnedList`/`OwnedMap` 的钩子——**共享 backing ≠ 变更可观测，更 ≠ 对象身份相同**。死元素在 take 时被静默跳过也算在这一条里。
2. **标准 Kotlin 回归**：按名字替换/拒绝没有解析调用实际指向，于是普通非导出辅助代码里的 `ArrayList<Long>()`/`HashMap<String, Long>()` 一起被拒；`val xs: ArrayList<Long> = arrayListOf()` 被改成答 `MutableList` 的 `OwnedContainers.listOf` 之后**声明的类型不再成立**；用户自己的同名工厂会被误改，而限定名反倒漏过。

**运行期为什么检不出来（不可能性论证的运行期一半）。** Kotlin 的只读 `List`/`Map` 是同一个对象上的**编译期视图**：`listOf(1, 2)` 在 Kotlin/Native 里返回的就是一个 `ArrayList`，它**确实**实现 `MutableList`，所以 `value as? MutableList<Any?>` 对只读值同样成功，`value is MutableList` 也一样。setter 因此不可能是执行点——它拿到的信息不足以区分"作者还能改"与"没人能改"。执行点只能在构建期，而且必须**类型指向**。

**类型指向的 `ownershipEdits`（`script-tables.gradle.kts:994`）** 替掉 `factoryEdits`。一个工厂调用的**有效类型**＝它自己的显式 `<…>` 实参，否则是它所初始化的那个声明/赋值目标上的注解（`enclosingEquals` 向外找 `=`，遇 `(`/`[`/`{`/`,`/`;` 停；**深度为零处跨行也停**，只放行 `=` 结尾的续行——不跨行的话 `pack = mutableListOf<RefCounted>()` 之后一句 `return mutableListOf()` 会继承前一句的类型，正是评审点名的"按名字"病）。只有有效元素类型确为 `RefCounted` 的站点才被改写或拒绝；`declaredElementType`（`:632`）按 `mapContainerNames` 取第二个类型实参，`MutableMap<String, RefCounted>` 因此和 `MutableList<RefCounted>` 同等对待。

**两条规则，都在危险绑定发生之前**：

- **Rule I（声明处，`:1179`）**：每一个 `val`/`var`、参数、函数返回类型、`as`/`is` 类型测试，只要声明类型是 `RefCounted` 的可变容器，就必须由一个**被改写过的**覆盖工厂调用造出来，否则在它自己那一行被拒。这一条关掉的正是那四条绕过路：import alias、`::mutableListOf`、外部函数返回原始容器、以及 `as`/`is`。
- **Rule II（赋值处，`:1193`）**：`[已更正@子项 C 续]` 原文写的是「`:1193` + `classifyWrite` `:1238`，四种可证明形状之一是 `readOnlyBuilders` 调用或有已知声明类型的裸名字」。`classifyWrite` 与 `readOnlyBuilders` 两处**已整体删除**（`git grep` 两个名字都无输出），因为评审在独立临时副本里证明了两条误判：`object Fake { fun listOf(): List<RefCounted> = rawFactory<RefCounted>() }` 这种**限定名**撞上 `readOnlyBuilders` 就直接 `return null` 放行，而**声明返回 `List<T>` 并不证明它交出的不是原始可变对象**。现在的接受/拒绝由 `writeRefusals`（`:2094`）调 `Provenance.owning`（`:1867`）回答，**接受分支只有四条**，逐条可复核：
  - `:1881` 单 token 名字，且它的**声明作用域**能解析（`resolvedKey`）→ 该 key 已被不动点证明（`owningNames`），或等于本轮假设的 key（打破 `x = x` 这种自指环）；
  - `:1885` 没有任何作用域声明它（跨文件顶层名、继承来的属性）→ `everyKeyOwning(拼写)`，即该拼写的**每一个**声明都被证明过才接受；
  - `:1888` 这次调用的 head 在 `creation[fileName].ownedCalls` 里 —— 创建遍**把这次调用本身**改写成了持有容器；`[已更正@子项 C 再续：这一条与下面那条原来只看**首调用**，于是 `mutableListOf<RefCounted>() + rawFactory<RefCounted>()` 被放行——`plus` 交出的是新的原始容器。现在两条都在**主表达式覆盖整个表达式**（或其后缀全部答其接收者）的前提之下才回答，见 §5quattuortriginties]`
  - `:1889` `resolveAt` 认出这次调用绑定到本源集声明的函数（`CallBinding.SOURCE`），且 `owner|name` 在 `owningFunctions` 里 —— 该函数体**每一个交出的值**（表达式体，或每个不带标签的 `return`，跳过嵌套 `fun` 的体）都被证明过。
  其余一律 `return false` ⇒ 在那一行拒绝，也就是**在属性被写之前**：旧字段、旧票据、旧容器的 claim 一样都不动，因为构建就停了。**名字是不是持有容器**由不动点回答（一个名字的每条入口——声明初始化、每一次赋值、以及它作为形参时的每一个调用点实参——都是持有的，才算持有；`basis`/`closed` 两个集合打破环），**不是**由它的声明类型回答；四个只读工厂 `listOf/emptyList/mapOf/emptyMap` 因此被 `ownedReadOnlyFactories` **改写**成持有容器，而不是被当成"谁也改不动"的证据（Kotlin 的只读 `List` 只是编译期视图，`listOf(1,2)` 在 Kotlin/Native 里就是 `ArrayList`，`(xs as MutableList<T>).add(v)` 会成功）。

**解析规则**（评审要的"可靠符号/类型语义或限定受影响数据流"）：`kotlin.collections.mutableListOf` 解析到 stdlib 工厂并**被改写**；任何别的限定名（`something.mutableListOf(…)`）是 `something` 的成员，**改写面一律不动**——改写它会改变表达式的含义。`[已更正@子项 C 续]` 「一律不动」只说的是**改写**：**归属**面现在会解析它。`resolveCall` 对限定名的回答是——只有 `kotlin.collections`（或它的 import 别名）算 STDLIB；`this`/`super` 取 `scopeAt` 给出的所在类；类限定名（`Fake.listOf()`）要求 `declaresMember(scope, name)`，成立就是 SOURCE（于是那个函数体会被不动点读到，读不出持有就拒绝），不成立是 UNRESOLVED（拒绝）；接收者是**值**的调用（`alias.subList(…)`）根本不可归属，`resolveAt` 直接答 null（拒绝）。非限定名先查 `index.shadowed`（顶层遮蔽，或所在类**及其祖先**的成员遮蔽）→ AMBIGUOUS，否则只有在 `topLevelFunctions` 里才是 SOURCE，其余是 STDLIB。名字/函数/调用点分别按 `scope|name`、`owner|name` 键入，**不再按拼写**——这条修掉的正是"源码集里别处有同名函数就要全局换拼写"的假拒绝。`import kotlin.collections.mutableListOf as makeList` 由 `importAliases` 解析，`makeList<RefCounted>()` 同样被改写。源码集里另有一个同名函数时（`index.shadows`），**只在有效元素类型是 `RefCounted` 的地方**拒绝，报文同时给出两个补救（改名，或写限定拼写——限定拼写是被解析的）；元素不是 `RefCounted` 时同名调用原样通过。声明头不是替换所能满足的（`val ys: ArrayList<RefCounted> = arrayListOf()`）也拒绝，因为改写会破坏声明的类型——**拒绝**比"改写完再让用户全局换拼写"更保住标准 Kotlin。

**引擎通道也造成 owning container**（`owningList`，`:3366`）：生成的 siSet 写语句在元素类型是 `RefCounted` 时是 `godot.binding.OwnedContainers.listOfElements(ids.map { … })` / `mapOfEntries(values.mapValues { … })`，于是"本进程里每一个 `RefCounted` 的可变容器都是 `OwnedContainer`"对**两条**通道都成立，`reattach` 不再需要"包一层"那一支。配套的两个工厂是 `OwnedContainers.listOfElements(Collection<E>)` / `mapOfEntries(Map<K,V>)`（参数是 `Collection` 而不是 `Iterable`，`ArrayList(Iterable)` 在 Kotlin/Native 上没有那个重载）。

**死元素两通道**（判据是包装器自己的 Kotlin 类型，不是 `isAlive`——用 `isAlive` 会把节点导出与 g2 的悬挂节点负例一起打断）：`ContainerRefs.freed`（`OwnedContainers.kt:162`）＝`candidate is RefCounted && id != 0L && !NodeAccess.isRefCounted(id)`。容器路径 `ContainerRefs.take`（`:178`）**抛** `IllegalStateException`，且只在 `claims.isNotEmpty()` 时抛（未挂载的普通容器行为不变），异常由派发边界接住；访问器路径 `ExportedRefs.take`（`:130`）**答 null**（4.8 的 `Object::set` 没有异常通道），生成的 setter 是 `?: return`。两条都计 `prop_take_dead`。

**实测改写量反而变小**：14 处工厂调用、5 个文件（`export_holder` 9、`object_list_store` 2、`leak_store`/`ref_store`/`thread_ref_store` 各 1），上一轮是 29 处、8 个文件——`api_store`/`array_store`/`signal_args_store` 整体退出改写面，因为它们一处 `RefCounted` 元素都没有。所有权访问器仍是 2 个文件 4 个属性（`chain_base.badge` 是标量形状，不带 `reattach`）。树里那四处 `ArrayList<String>(capacity)`（`api_store.kt:352`、`object_list_store.kt:95/120/145`）**已改回原拼写**：它们是上一轮为了绕过按名字拒绝而换的，现在不需要换了。

**逐案例前后对照**（同一份案例正文，前＝提交 `392522c` 的生成器跑在临时 worktree 里，后＝本工作树；`c-before-cases.log` / `c-after-cases.log`）：

| 案例 | 前（392522c） | 后 |
| --- | --- | --- |
| `refused-factory-callable-reference` | **exit 0**，`::mutableListOf` 直通 | 拒于 `:9` |
| `refused-concrete-declared-head` | **exit 0**，且改写成 `val items: ArrayList<RefCounted> = godot.binding.OwnedContainers.listOf()`（类型不成立） | 拒于 `:9` |
| `refused-same-named-factory` | **exit 0**，且把用户自己那个 `fun mutableListOf(): Long` 的调用改成 `return godot.binding.OwnedContainers.listOf()`（调用绑定被改） | 拒于 `:13`，**自己文件里恰好 1 条**拒绝行（下面那句 `return mutableListOf()` 原样通过） |
| `refused-widened-factory` | **exit 0** | 拒于 `:9` |
| `refused-external-mutable-return` | **exit 0** | 拒于 `:7`（点名 `the return type \`tmpExternal: MutableList<RefCounted>\``） |
| `refused-view-of-alias` | **exit 0**，`pack = alias.subList(…)` 直通 | 拒于 `:12` |
| `refused-untyped-name` | **exit 0** | 拒于 `:15` |
| `refused-cast-to-mutable-references` | **exit 0** | 拒于 `:11` |
| `refused-mutable-factory-extension` / `-constructor` / `refused-raw-list-constructor` | exit 1，但措辞是**按名字**的 `builds a mutable List/Map the ownership rewrite does not cover`，对 `ArrayList<String>(4)` 同样成立 | exit 1，措辞点名 ``RefCounted`` |
| `accepted-ownership-rewrite`（正向控制） | **exit 1**，拒掉 4 行普通代码（`:15`/`:52` `HashMap<String, Long> = HashMap(4)`、`:51` `ArrayList<Long> = arrayListOf()`、`:54` `listOf(1L).toMutableList()`），**一份编译副本都不写** | exit 0，表格 `TmpAcceptedOwnershipRewrite(6 methods, 2 properties)`，**17 行编译副本逐行断言**通过 |

前两项的编译副本原样存档：`c-before-concrete-head-compiled.kt`、`c-before-same-named-factory-compiled.kt`（文件头记录退出码、构建摘要与作者原文）。

**17 行编译副本断言**（`CASE_REWRITE_POSITIVES`，读 `build/generated/godotScriptSources/`，先断"行数与作者原文相等"再逐行比对）：被改写的四行——`private var alias = mutableListOf<RefCounted>()`（类型在调用里、不在注解里，靠改写成功后**回填推断类型**才不被 Rule II 误拒）、`private var tableAlias: … = makeMap()`（import alias）、`pack = kotlin.collections.mutableListOf<RefCounted>()` 与 `styles = kotlin.collections.mutableMapOf<String, RefCounted>()`（限定名）、`pack = makeList<RefCounted>()`；原样不动的十二行——`ArrayList<Long> = arrayListOf()`、`ArrayList<String>(4)`、`HashMap<String, Long> = HashMap(4)`、`MutableList<Long> = mutableListOf()`、`listOf(1L).toMutableList()`、`MutableMap<String, Long> = mutableMapOf()`、两个顶层辅助函数的 `ArrayList<Long>`/`HashMap<String, Long>` 返回类型、`::tmpReadOnly`（不是工厂的函数引用）、`pack = alias`、`pack = tmpReadOnly()`（答 `List<RefCounted>` 的辅助函数）；再加 `@Export var pack` 那一行必须带 `?: return; …reattach(this, "pack", field, value)` 且**不含** `rebind`。

**运行侧三组新用例**（`export_holder.kt` 的 `kotlin_alias_identity`/`kotlin_alias_add_dead`/`kotlin_write_dead_value`，全部在同一个 Kotlin 方法内部完成、不插属性读取；观察行原样打进 `c-after-check.log`）：

```
w15 id=-9223372005464603133 listSame=true mapSame=true againSame=true throughAlias=1 died=false alive=true
w16 deadId=-9223372005363939830 liveId=-9223372005380717053 deadDied=true liveDied=false refused=yes size=1 liveAlive=true liveRefs=1
w17 deadId=-9223372005296830966 liveId=-9223372005313608189 deadDied=true liveDied=false before=1 after=1 same=true liveAlive=true liveRefs=1
```

w15 是**身份**那一半：改写之后 `pack === packAlias` 为真（`listSame`/`mapSame`），`pack = packAlias` 再写一次仍为真（`againSame`），并且经别名新增的元素从属性那侧看得见（`throughAlias=1`）而**全程没有读过属性**——`prop_container_raw` 在这一段的增量为 0。w16 是容器路径的死元素：`alias.add(dead)` 抛 `IllegalStateException`（`refused=yes`），容器状态与票据一致（`size=1`，只有那个活元素；活元素 `liveAlive=true liveRefs=1`，没被顺手多持一条），`prop_take_dead` +1。w17 是访问器路径的死元素：`pack = listOf(dead, live)` 整体写入被 `?: return` 挡下，字段**保留旧值**（`same=true`、`before=1 after=1`）与旧票据，活元素计数不变，`prop_take_dead` +1。

**负例**：`c-negative-dead.log`——把 `ContainerRefs.freed`/`namesFreed` 那两处的拒绝摘掉（恢复静默跳过），`EXPORT_RESULT failures=10`、`DEVELOPMENT_EXIT_CODE=1`，十条**恰好**是 w16 四条（静默跳过而不是拒绝、被拒的 add 改动了容器、拒绝没有计数、经别名移除时活元素的引用被留下）＋ w17 六条（被拒的写入换掉了脚本持有的容器、丢掉了字段原本指名的元素、改了活元素的凭证数、访问器的拒绝没有计数、归还了字段的旧凭证、摘掉了它留着没动的容器的 claim），一条都不在别处；剥掉脚手架重建，部署摘要**逐字节回到 `775411e653b3af2e`**。

**验收**：`[已更正@子项 C 续]` 正例构建现为 **`38604b3994a206fd`**（`775411e653b3af2e` 是上一轮的摘要）；`python3 dev.py check` **exit 0、56 场全绿**（`c-after-check.log`），`export_probe` `EXPORT_RESULT failures=0`、**23** 条 `EXPORT_OBSERVE`、`DEVELOPMENT_EXIT_CODE=0`（`c2-qualified-readonly-after.log`），尾态 `prop_container_take=24 release=24 attach=38 detach=28 raw=24 unheld=0 prop_take_dead=2`、`owned` 账闭合（`101=86+15`，`owned_gone=0 owned_live=0`）、三条防线一格未动；`python3 dev.py verify-generator` **53 条拒绝 + 5 条表格正向控制 + 3 条改写正向控制（18+11+4＝33 行编译副本断言）+ 1 次全流水线拒绝**，全部在同一次运行里，收尾 `build()` 摘要仍是 `38604b3994a206fd`（`logs/development/generator-refusals.json` 87 格）。**红→绿对**：红例 `c2-qualified-readonly-before.log`（评审输入在旧生成器上 exit 0、`build` exit 0、`export_probe failures=3`、`raw=30`），绿例 `c2-qualified-readonly-after.log`（同一份输入 `build` **exit 1**、拒绝定位 `export_holder.kt:656`、29 个部署物 md5 逐字节未变、剥离后摘要逐字节回到 `38604b3994a206fd`）。**新增永久运行期正例 w18**（`kotlin_generic_alias_add`）：泛型 helper 的声明面只有 `T`/`K,V`，所有权遍既不改写也不拒绝，它们却照样取到凭证，因为收到的对象是 `OwnedList`/`OwnedMap`（它们**就是** `MutableList`/`MutableMap`）——`died=false mapDied=false alive=true mapAlive=true listSame=true mapSame=true size=1 mapSize=1 refs=1 mapRefs=1`，take 增量 2.0、raw 增量 0.0、attach/detach 增量各 2.0、`prop_settle_changed` 增量 0.0，返回后两 id 有效、移除后失效且 release 增量 2.0。`raw` **29→24 是改善，如实报告**（两条已验证的机制原因：只读工厂写被改写；引擎派发的 `List/Map<RefCounted>` 实参改为构建持有容器），逐站点分摊 `[未验证]`。w13 的 attach/detach 增量由 1.0 变 2.0 是按机制**重新推导**的结果（中途那个 `listOf()` 现在也是持有容器），并在该点新增 `raw` 增量 0.0 的常设断言。`refused-same-named-factory` 额外带一条**自有拒绝行数＝1** 的断言（`own_refusal_lines`）：一条规则若把它点名那行旁边的普通行一起拒了，那不是更窄的规则，只是更吵的规则。

**留下的边界（明写）**：
- `[已更正@子项 C 续]` 原文写的是「Rule I/Rule II 按裸名字键入、不做跨文件符号解析，代价是假拒绝」。赋值面（Rule II）现在做**作用域精确的绑定解析**并按 `scope|name` / `owner|name` 键入（见上面的解析规则段），那条假拒绝已消失，正向控制 `accepted-shadow-scope` 把它变成常设测量。仍然保守的一侧收窄为：**跨文件顶层名与继承来的属性**走 `everyKeyOwning`（该拼写的每个声明都要被证明），以及创建遍（Rule I）仍是 token 级、按有效元素类型定向。
- 从引擎侧/GDScript 侧交进来的可变容器由生成写语句造成 `OwnedContainer`；一个作者自己写的 `MutableList` **实现类**（不是 stdlib 容器）仍不在改写面内，但它要被 Rule I 拒绝才能到达一个承引用的导出。
- `[未验证]` 产物侧（macOS/iOS/Android）未随本批重跑，与 #65/#60 一起收。
- Inspector 里数组/字典行编辑的**鼠标**路径仍未 GUI 实测（#18）。

## 5quattuortriginties. 子项 C 再续：一个表达式答的是它**最后**一个运算——完整右侧来源证明 [已验证@P0-2 子项 C 再续 2026-11-05]

评审 `38aa40c` 在独立临时副本 `/var/folders/k6/zx9csytj0fsdlgtqf78_dlsw0000gn/T/codex-kotlin-tail-srblc83n` 里只跑 `generateScriptTables`（exit 0、自报 2 owning factories，未跑 native/engine），复现出一条**与上一轮不同的**错误放行。输入/生成副本/日志已入库（`logs/qoder-parity/codex-c-expression-tail-{input.kt,generated.kt,.log}`，登记于 `0eb04c3`）：

```kotlin
fun <T> rawFactory(): MutableList<T> = mutableListOf<T>()
fun <T> appendRaw(xs: List<T>, value: T) { (xs as MutableList<T>).add(value) }

fun kotlin_expression_tail(): Boolean {
    pack = mutableListOf<RefCounted>() + rawFactory<RefCounted>()   // 被放行
    val fresh = Godot.instantiateRef("Gradient", this)
    appendRaw(pack, fresh)
    fresh.release()
    return fresh.isAlive                                            // false：新增没有变更时票据
}
```

生成副本是 `godot.binding.OwnedContainers.listOf<RefCounted>() + rawFactory<RefCounted>()`。**左操作数被拥有不等于整个表达式被拥有**：stdlib 的 `plus` 逐元素拷进一个**新的原始** `ArrayList`，装进 `pack` 的是那个副本，所以 `appendRaw` 打不到 `OwnedList` 的钩子。上一轮把归属从"按拼写"改成"按绑定解析 + 值来源不动点"是对的，但不动点回答的那个问题本身问窄了。

**病根定位在 `script-tables.gradle.kts:1887-1889`**：`Provenance.owning` 先用 `resolveAt`/`calleeNameAt` 解析**首调用**，只要 `call.head in creation[fileName].ownedCalls`，或首调用绑定到本源集一个已被证明的函数，就 `return true`。整个右侧表达式从未被核验。名字不动点与函数返回不动点因为都调 `owning` 回答，**继承同一个误判** ⇒ `val staged = mutableListOf<RefCounted>() + raw(); pack = staged` 与 `fun helper() = mutableListOf<RefCounted>() + raw()` 两条传播路一起漏。

### 修法：不是补后缀名单，而是换掉被问的那个问题

一个表达式答的是它**最后**一个运算。所以证明的对象是**整个右侧**：

- **主表达式**（primary）＝整个首调用，或者单个裸名字。`primaryEnd` 从 `from` 起读一个完整调用（含类型实参组与实参表），只有一个 token 时 primary 就是那个名字。
- primary 必须**覆盖整个表达式**；否则它后面的每一个后缀都必须是**答其接收者**的。`receiverReturningSuffixes` = `{also, apply}`，而且**本源集没有同名函数声明**时才读通——这与 `resolveCall` 对遮蔽的处理是同一条道理：本文件里有一个自己的 `also`，这一遍就没有资格替它担保。
- 其余一律 `return false`，于是在赋值那一行拒绝，**在危险绑定发生之前**：字段、旧票据、旧容器的 claim 一个都不动，因为构建就停了（`report.raiseIfFailed()` 在任何写入之前）。

`plus`/`minus` 逐元素拷进新的原始容器，`filter`/`map`/`toMutableList()` 直接建一个，中缀调用交给被调函数——四种都不是"答其接收者"，所以都被拒；`also`/`apply` 返回接收者本身，所以被读通。这不是名单，而是**一条判据**加一个只有两个成员的封闭集合。

新增三个成员：`Provenance.primaryEnd`、`Provenance.receiverReturningTail`（primary 到 end 之间是否**只**由答其接收者的后缀组成）、`Provenance.effectiveEnd`（见下）。`owning` 的顺序变成：先算 primary → `effectiveEnd` → `primary != end` 时要求 `receiverReturningTail` → 再走原有的四条接受分支。`explain` 新增"不是它所开始的那个表达式"那一支，报文里**逐字引出 head 与 tail**，并给出补救 `mutableListOf<RefCounted>().also { it.addAll(source) }` —— 那句补救**本身是合法输入**（w19 就是它的形状），不是空头补救。

### 本轮自查出的第二个洞：Kotlin 的点续行

`expressionEnd` 原来把**深度为零的换行**一律当语句边界。但 Kotlin 允许下一行以 `.`/`?.` 开头来续同一个表达式，所以

```kotlin
pack = mutableListOf<RefCounted>()
    .toMutableList()
```

被读成"表达式＝`mutableListOf<RefCounted>()`，已经证明" ⇒ 同一条错误放行，而且**评审没有点名它**。修法是那条边界只在下一行**不**以 `.`/`?.` 开头时成立。这是本轮自己找到的（红例的 13 形状真值表里 `:19` 那一格），不是评审交回项。

### `effectiveEnd`：类型实参里的逗号（本轮自己踩到的红）

第一版修法要求 `primary <= end`，把原有的正向控制 `accepted-ownership-rewrite` 打坏了：

```
tmp_accepted_ownership_rewrite.kt:28: `kotlin.collections.mutableMapOf<String` answers a container this pass did not create ...
```

原因是 `expressionEnd` 在**深度零的逗号**处截断，而 `mutableMapOf<String, RefCounted>()` 的类型实参里就有一个逗号 ⇒ "表达式"在类型实参中间结束，primary 放不进去。`effectiveEnd` 的回答是：**primary 对自己的范围是权威的**，被截断时从 primary 末尾重新读它后面还有什么。这不是放宽规则——同一形状后面接 `+ tmpRawTail<...>()` 仍然有尾巴、仍然被拒（`refused-expression-tail-plus`/`-minus` 复测通过）。修好后全部正向控制复测通过（`accepted-ownership-rewrite` 18 行、`accepted-generic-helper-ownership` 11 行、`accepted-shadow-scope` 4 行）。

`oneLine`（顶层）配套：报文里引用的源码把空白/换行折成单个空格。拒绝是按 `文件:行: 报文` **单行**打印、并被 `dev.py` 按 `file:line:[^\n]*phrase` 匹配的，点续行的表达式不能把原始换行带进报文。

### 端到端红绿（同一份评审输入）

- **红**（`c3-expression-tail-before.log` @ `0eb04c3`）：生成器 exit 0 且把左操作数改写成持有容器（编译副本 diff `11c11`/`14c14`）、`python3 dev.py build` exit 0（`0792696031b56d99`）、`export_probe` **exit 1 / `EXPORT_RESULT failures=5`**，五条全是 w19 脚手架，观察行 `EXPORT_OBSERVE w19 id=-9223372005145836022 died=true alive=false size=1`，`prop_container_take` 增量 **0**、`raw` 24→**25**，三条防线一格未动。
- **绿**（`c3-expression-tail-after.log`）：`python3 dev.py build` **exit 1**，`export_holder.kt:652:` ＝ `pack = ...` 那一行、且这次运行**没有第二条** `export_holder.kt:` 拒绝；行号是真实 1-based 文件行，与部署副本 `test-project/scripts/export_holder.kt` 同行号；**28 个部署物 md5 逐字节未变**。

**永久正例 w19**（`export_holder.kt` 的 `kotlin_expression_also_add` / `kotlin_expression_also_clear`，+48 行）装的是补救自己的形状，且**写在续行上**：

```kotlin
pack = mutableListOf<RefCounted>()
    .also { it.add(first) }     // 点续行；also 答其接收者 ⇒ 装进去的就是被改写的那个对象
tmpAppendGeneric(pack, second)  // 装完之后经泛型 helper 增删（w18 的机制），拿的是变更时票据
tmpClearGeneric(pack)           // 经泛型 helper 清空，两条凭证都要还回来
```

实跑 `EXPORT_OBSERVE w19 id=-9223372005145836022 secondId=-9223372005129058813 died=false secondDied=false alive=true secondAlive=true size=2 refs=1 secondRefs=1`，15 条断言全过：段内增量 `prop_write_take` +1.0（安装时给 `first` 的租约）、`prop_container_take` +1.0（安装后经 helper 加 `second` 的变更时票据）、`prop_container_raw` **+0.0**（装进去的不是原始容器）、`attach`/`detach` 各 +1.0、`prop_settle_changed` **+0.0**（防线没被惊动）；清空后两个 id 都失效且 `prop_container_release` **+2.0**。`refs==1` 而不是 2：没有被多持一条。

### 常设测量（评审要的九种形状）

`verify-generator` 拒绝 53→**59** 条，新增六条，每条另带 `own_refusal_lines: 1`（案例文件里的两个泛型 helper 与中缀声明**一行都没被拒** ⇒"不全局禁用普通非导出辅助代码"是测量出来的，不是口径）：

| 案例 | 形状 | 拒绝行 |
| --- | --- | --- |
| `refused-expression-tail-plus` | 评审输入逐字形状（含 `appendRaw`/`release()`，名字换 `tmp*` 以免撞树里的 helper） | `:20` |
| `refused-expression-tail-minus` | `mutableListOf<RefCounted>() - raw` | `:15` |
| `refused-expression-tail-newline` | 续行 `.toMutableList()` | `:13` |
| `refused-expression-tail-infix` | 自定义中缀 `tmpMergedWith` | `:22` |
| `refused-expression-tail-local` | 经局部变量传播（措辞是名字那一支） | `:16` |
| `refused-expression-tail-helper` | 经 helper 返回传播（措辞是函数体那一支） | `:17` |

改写正向控制 3→**4** 条，新增 `accepted-expression-tail`（`TmpAcceptedExpressionTail(6 methods, 1 properties)`，**13 行**编译副本断言，先断"行数与作者原文相等"）：5 行确实改写（同行 `.also`、换行 `arrayListOf` + `.also`、换行 `kotlin.collections.mutableListOf` + `.apply`、helper 表达式体里的 `.also`、局部变量 `val staged = ...also {...}`），8 行 `OwnedContainers` **确实不出现**（泛型 helper 的 `(xs as MutableList<T>).add(value)`、中缀声明、`val numbers = listOf(1L) + listOf(2L)`、`val text = listOf(1L).toMutableList()`、`val merged = mutableListOf(1L) tmpMergedWith listOf(2L)`、helper 的声明行、以及两个**调用点** `pack = staged` / `pack = tmpTailedRemedy(this)`——被证明的名字与函数调用点本身不需要改写）。全量 **59 拒绝 + 5 表格正向 + 4 改写正向（46 行编译副本断言）+ 1 全流水线拒绝**，`generator-refusals.json` **106 格**，收尾摘要 `f691d2646b73b6eb`。

**没有误报评审已自证正确的那一条**：同行直写的 `.toMutableList()` 仍由创建遍的 `refusedMutableFactories` 拒绝，措辞与行号与改前逐字相同（`refused-mutable-factory-extension` 复测通过）；Rule II 因 `refusedLines` 去重不在同一行再说一遍。

### 验收与账本

`python3 dev.py check` **exit 0、56 场全绿**，`export_probe` `EXPORT_RESULT failures=0`、**24** 条 `EXPORT_OBSERVE`、`DEVELOPMENT_EXIT_CODE=0`，`Build and deployment verified: f691d2646b73b6eb`。尾态：

```
prop_write_take=48 prop_write_release=33 prop_write_detached=0 prop_settle_changed=0
prop_container_take=25 prop_container_release=26 prop_container_attach=39 prop_container_detach=29
prop_container_raw=24 prop_container_unheld=0 prop_take_dead=2 prop_get_dead=1
prop_reconcile_take=0 prop_reconcile_drop=0 prop_reconcile_fail=0 prop_reconcile_skip=0 prop_lease_fail=0
owned[owned_open=105 owned_released=90 owned_dropped_on_free=15 owned_gone=0 owned_live=0]
```

与基线 `38604b3994a206fd`（write_take=47、container take=24 release=24 attach=38 detach=28 raw=24、owned 101=86+15）的差额逐项归因：write_take +1、container_take +1、container_release +2、attach +1、detach +1、raw **±0**，全部由 w19 段内的 6 条增量断言逐格钉住。**`take=25 / release=26` 这一对不再相等，如实报告**：w19 清空时两条凭证都走容器路径归还，而 `first` 的那一条当初是经 `prop_write_take` 取的（元素在 `.also` 里、安装之前就已在容器里）⇒ 差额出现在**格与格之间**，不在账上；总 take 48+25=73 对总 release 33+26=59，差 14，与基线（71 对 57，同样差 14）**逐格相同**。那 14 的逐站点组成、以及 owned_open/released 各 +4 的分摊 `[未验证]`（探针结束时仍持有的部分随 `host.free()` 走 `owned_dropped_on_free`，本轮没有逐站点对账）。`prop_container_raw=24` 与基线相同（红例是 25）：这一次装进属性的不再是原始容器。剥离脚手架后重建，摘要**逐字节回到 `f691d2646b73b6eb`**，`export_holder.kt` 相对 HEAD 只有 +48 行，树里已无 `tmpRawTail`/`kotlin_expression_tail`。

### 留下的边界（明写）

- 只有 `also`/`apply` 被读通，且本源集无同名声明时才读通；`run`/`let`/`takeIf` 等任何别的后缀、任何中缀、任何 `+`/`-` 都拒绝。代价是**过拒**：一个真会答其接收者的自定义后缀（例如作者自己的 `fun <T> MutableList<T>.fill(): MutableList<T>`）也会被拒，补救按报文改用 `also`/`apply`。这是可靠性一侧的取舍，不是漏洞。
- 以运算符结尾的续行（`pack = mutableListOf<RefCounted>() +` 换行接 `rawFactory<...>()`）：`expressionEnd` 在换行处截断，尾巴只剩 `+`，仍然**拒绝**（安全侧）。截断使报文引到的表达式不完整，但结论正确——这种形状答的就是 `plus` 的原始副本。
- 跨文件顶层名与继承来的属性仍走 `everyKeyOwning` 的保守一侧；作者自己实现的一个 `MutableList` 类若声明类型不是 `RefCounted` 可变容器，Rule I 无从拒绝（只有防线覆盖）。
- `[未验证]` 产物侧（macOS/iOS/Android）未随本批重跑，与 #65/#60 一起收。
- Inspector 里数组/字典行编辑的**鼠标**路径仍未 GUI 实测（#18）。

## 5quinquatriginties. 子项 C 三续：inline 后缀里的裸 `return` 是**非局部**返回——控制流来源证明，外加原始容器在绑定前被拒 [已验证@P0-2 子项 C 三续 2026-11-05]

评审 `da3cdf2 / 848fff3` 在独立临时副本 `/var/folders/k6/zx9csytj0fsdlgtqf78_dlsw0000gn/T/codex-kotlin-nonlocal-tgcayx8r` 里只跑 `generateScriptTables`（exit 0、自报 2 owning factories，未跑 native/engine），复现出第五条错误放行。输入/生成副本/日志已入库（`logs/qoder-parity/codex-c-nonlocal-return-{input.kt,generated.kt,.log}`）：

```kotlin
fun <T> rawFactory(): MutableList<T> = mutableListOf<T>()

fun escapedFactory(): List<RefCounted> {
    return mutableListOf<RefCounted>().also { return rawFactory<RefCounted>() }
}

fun kotlin_nonlocal_dangle(): String {
    pack = escapedFactory()
    val fresh = Godot.instantiateRef("Gradient", this)
    appendRaw(pack, fresh)
    fresh.release()
    return if (fresh.isAlive) "alive" else "dangling"   // dangling
}
```

生成副本只把**外层**工厂改成 `godot.binding.OwnedContainers.listOf<RefCounted>()`，泛型 `rawFactory` 原样保留。而标准 Kotlin 里，传给 **inline** 函数（`also`/`apply`）的 lambda 中一个**裸** `return` 是从**外层函数**返回的：`escapedFactory` 交出去的是 `rawFactory` 那个原始 `ArrayList`，被改写的那个持有容器**从来没有离开过这个函数体**。上一轮的判据"一个表达式答的是它最后一个运算"在这里是对的、却不够：这一条不是后缀答什么的问题，而是**这个体答几个值**的问题。

### 病根两处（评审定位，都改了）

**① `answersOf`（评审定位 `script-tables.gradle.kts:2073-2076`）**：改前它遇到函数体最外层的 `return` 就把整个被返回的表达式**跳过**，于是 lambda 里那个真正决定返回值的 `return` 从没有人看过。改后它记录体内**每一条无标签 `return`** 的表达式（含 lambda 内的），`return@label` 仍算 lambda 局部，嵌套 `fun` 的体由共用的 `pastNestedFunction` 整段跨过（那是另一个函数的体，不是这个函数的答案）。`answersOwning` 因此在里面那个原始答案上失败 ⇒ 不动点永远不会把这个 helper 标成持有 ⇒ 写入那一行被拒。

**② `receiverReturningTail`**：改前它确认了后缀的名字是 `also`/`apply`，却没有确认这个后缀**会正常返回它的接收者**。lambda 能提前离开时它就不返回。改后第一句是 `if (tailEscape(fileName, at, end) != null) return false`；`tailEscape → escapingReturn → lambdaLabel` 的允许标签集合＝{后缀名, 该 lambda 上的显式标签}，并按每一层嵌套 lambda 自己的标签逐层放宽；裸 `return` 与**外层** lambda 的标签都算逃逸。

`explain` 因此有两句新报文：写入行那一支说"这个后缀只有在它的 lambda 跑到结尾时才答它的接收者，而 `$escaped` 在其中离开了外层函数"；SOURCE 那一支**逐个点名**证明不了的答案，并把道理说出来——"a `return` inside a lambda is a **non-local** return out of the enclosing function in standard Kotlin, so a body answers every one of them, not just its outermost"。

### 运行期防线：原始容器在 take 之前被拒（评审定位 `ExportedRefs.kt:82-94`）

评审要求"在危险绑定前可靠拒绝"之外，还要求"在生成 setter/统一绑定入口增加原始引用容器拒绝防线，先验证再 take/改字段/拆旧 claim，失败保留旧字段/票据/身份；不能静默复制破坏别名"。`ExportedRefs.take` 现在对承引用属性上的 `List`/`Map` **先**判它是不是 `OwnedContainer`：不是就计新格 `prop_write_raw_refused` 并答 `null`，生成的访问器 `?: return` ⇒ 字段、旧票据、旧 claim、旧身份**一样不动**，而且**不做复制**（`pack === packAlias` 照旧成立）。这一格是长期为 0 的防线格：`export_probe` 的 `_ledgers()` 新增两条**绝对**断言（`prop_container_raw==0`、`prop_write_raw_refused==0`），缺格读 -1 会**故意**失败。

### 本轮量出来的第二个洞：状态构造器的**播种**

生成的状态构造器给每个可写导出赋它的声明默认值，而这条赋值走该属性**自己的访问器**。改前它播的是声明字面量 `listOf()`，而 `listOf()` 答的是 `kotlin.collections.EmptyList`——它既不是持有容器，**也不是 `MutableList`**：

```
[godot-kotlin] Kotlin script ExportHolder.kotlin_seed_take failed: class kotlin.collections.EmptyList cannot be cast to class kotlin.collections.MutableList
SCRIPT ERROR: Invalid call. Nonexistent function 'kotlin_seed_take (via call)' in base 'Node2D (export_holder.kt)'.
```

比"没有凭证"更硬：播种把源码改写已经装进字段的持有容器**换成了一个既不可变又没人拥有的对象**，任何经属性容器的变更路线当场抛。`seedLiteral`（`:4541`，用于 `:4615`）现在对承引用容器播 `OwnedContainers.listOf()/mapOf()`——字面量本身不保留，因为决定权在**头**上：`@Export` 容器默认值必须为空（生成器拒绝任何别的对象/容器默认值），所以 `listOf()`/`emptyList()`/`mapOf()` 播的是同一个值，只有它的持有拼写可以装。`c3-raw-site-attribution.log` 把绿例里 24 次 `prop_container_raw` **逐站点**归因到这一行、别无其它。

**而"只有防线不够"是量出来的、比预期更硬的结论**（`c3-seed-defence-negative.log`，构建 `91de916b318577f6`）：我预期只开拒绝、把播种改回字面量也能保住 w20。实测不是——原始容器确实一个都装不进去（`prop_container_raw=0`、`prop_write_raw_refused=26`＝13 次构造 × pack/styles），字段也确实保住了初始化器那个已被改写的持有容器，**但 w20 仍红**（`died=true alive=false size=1 refs=-1`，`failures=9`）。原因是**归属**：用户类的初始化器是**直接赋字段**、从不经过访问器，所以那个容器**没有本属性的 claim**；而 `OwnedContainers` 对未挂载的容器是纯委托、零记账（§5duotriginties），于是一次 `add` **一张票都不取**（`attach` 39 对绿例 65，差的 26 恰好＝被拒的 26 次播种；`container_take` 25 对 26，差的正是 w20 那一个元素）。

⇒ **两半都承重**：`seedLiteral` 让播种经访问器装上 claim（正解），`take` 的拒绝让任何其它通道造出的原始容器在绑定之前失败（防线）。防线不能替代正解，正解也不能替代防线。

### 端到端红绿（同一份评审输入）

- **红**（`c3-nonlocal-return-before.log`，树的生产文件回退到 `848fff3`、脚手架只在两处）：生成器 exit 0 且自报 **22** owning factories（比绿例的 21 多的那一次，就是永远交不出去的外层工厂改写），编译副本 `:780` 逐字是 `return godot.binding.OwnedContainers.listOf<RefCounted>().also { return tmpEscapedFactory<RefCounted>() }`；`build` exit 0（`6882a490ccbac3a2`）；`export_probe` **exit 1 / `failures=14`**，观察行 `EXPORT_OBSERVE w21 … died=true alive=false size=1 refs=-1` ⇒ 调用方自己的 `release()` 就是那个元素的最后一条引用，属性里留着一个 ObjectDB 已经没有的 id。
- **绿第一步**（`c3-nonlocal-return-refused.log`）：同一份脚手架下 `python3 dev.py build` **exit 1**，拒绝定位 `export_holder.kt:729` ＝ `pack = tmpEscapedPack()` 那一行；行号三处可核对（作者原文 / 编译副本 / **已部署**副本 `test-project/scripts/export_holder.kt` 同一行，因为改写不增删行）；报文点名 `tmpEscapedFactory<RefCounted>()` at `:780`，也就是裸 `return` 真正交出去的那个原始列表，**不是**被改写的外层工厂。拒绝发生在任何写入之前 ⇒ 部署 dylib 与全部 `test-project/scripts/*.kt` 前后同摘要。
- **绿**（`c3-nonlocal-return-after.log`，脚手架全部剥离、`seedLiteral` 恢复）：`Build and deployment verified: 3034d311023930a7`，`export-probe: passed`。

### 永久正例 w20：在一台**新建**宿主上量播种

`kotlin_seed_take` / `kotlin_seed_clear`（`ExportHolder` 52 → **54 methods**）。窗口自己 `Node2D.new()` + `set_script` + `add_child`，**不读属性**，方法内部自己看：

```
EXPORT_OBSERVE w20 id=-9223372005028395510 died=false alive=true size=1 refs=1
```

段内增量（全部由断言量出）：`prop_container_take` +1.0（经播种装上的容器在变更时取票）、`prop_container_attach` **+2.0**（新建宿主自己的 pack/styles 两次播种经访问器挂 claim）、`prop_container_detach` **+0.0**、`prop_write_take` +0.0、`prop_container_raw` **+0.0**、`prop_write_raw_refused` **+0.0**、`prop_settle_changed` +0.0；清空后 id 失效且 `prop_container_release` +1.0。

`attach` +2 / `detach` +0 这个不对称**是归属，不是漏账**，如实记：`ExportedRefs.reattach:87-93` 只在 `from.claims.detach(claim)` 为真时计 detach，而用户类初始化器直接赋字段装进去的那一次没有 claim 可摘。

### 本轮自己找到并修掉的另一个缺陷（评审未点名）

两条本应放行的对照样例被误拒（`accepted-return-at-nested`、`accepted-nested-fun-return`），用 `/tmp/probe-cases2.py` 追到多行 lambda 块，根因在 `expressionEnd`：**深度为零的换行**判断写在括号深度**自减之后**，所以一个在自己那行收尾的 `}` 会把表达式截短一个 token ⇒ 每一条跨行的 `.also { … }` 写入都被当成"is not the expression it starts with"拒绝。修法是把该判断挪到 PUNCT 处理**之前**（深度取该 token **所处**的那一层）。修完 `multiline-plain` 放行，生产计数不变（27 sources / 4 accessors / 21 owning factories）。这与上一轮的 `effectiveEnd` 是同一族问题的另一面：那次是类型实参里的逗号，这次是自己那行收尾的括号。

### 常设测量（评审要的对照）

`verify-generator` 拒绝 59→**64** 条，新增五条，每条另带 `own_lines=1`（案例文件里的普通辅助代码一行都没被拒）：

| 案例 | 形状 | 拒绝行 |
| --- | --- | --- |
| `refused-nonlocal-return-also` | 评审输入逐字形状（`also { return rawFactory<…>() }`） | `:19` |
| `refused-nonlocal-return-apply` | 换一个答接收者的后缀 | `:19` |
| `refused-nonlocal-return-label` | `return@tmpEscapedLabel`，标签指向**外层函数** | `:19` |
| `refused-nonlocal-return-outer-label` | 嵌套 `forEach { return@outer … }` | `:21` |
| `refused-nonlocal-return-at-write` | 逃逸发生在**写入那一行**的后缀里（报文换一句话） | `:13` |

改写正向控制 4→**5** 条，新增 `accepted-nonlocal-return-local`（`TmpAcceptedNonlocalReturnLocal(4 methods, 1 properties)`，**10 行**编译副本断言，先断"行数与作者原文相等"）：`return@also`（lambda 局部，放行）、嵌套 `return@forEach`（放行）、嵌套 `fun` 里的裸 `return`（是那个 `fun` 的局部返回，放行）、跨行 `also { }` 块（放行），以及**没被改写的普通辅助代码**（`xs.forEach { return 0 }`、`fun counted(): Int { return 1 }`、`private fun <T> tmpFillLocal…`）。全量 **64 拒绝 + 5 表格正向 + 5 改写正向（56 行编译副本断言）+ 1 全流水线拒绝**，`generator-refusals.json` **121 格**，77 行，首尾两次摘要都是 `3034d311023930a7`（部署物在整个 harness 期间逐字节未变）。

### 验收与账本

`export_probe` `EXPORT_RESULT failures=0`、exit 0、**25** 条 `EXPORT_OBSERVE`、`DEVELOPMENT_EXIT_CODE=0`，`Build and deployment verified: 3034d311023930a7`。尾态：

```
prop_write_take=48 prop_write_release=33 prop_write_detached=0 prop_settle_changed=0
prop_container_take=26 prop_container_release=27 prop_container_attach=65 prop_container_detach=39
prop_container_raw=0 prop_container_unheld=0 prop_take_dead=2 prop_get_dead=1 prop_write_raw_refused=0
prop_reconcile_take=0 prop_reconcile_drop=0 prop_reconcile_fail=0 prop_reconcile_skip=0 prop_lease_fail=0
owned[owned_open=107 owned_released=92 owned_dropped_on_free=15 owned_gone=0 owned_live=0]
instances_alive=0 created=137 freed=135   （进程退出那一行 freed=137）
```

与上一轮绿例 `f691d2646b73b6eb`（write_take=48、container take=25 release=26 attach=39 detach=29 **raw=24**、owned 105=90+15、created/freed=133）的差额逐项归因：`attach` 39→65（**+26**＝13 次实例构造 × pack/styles 两个承引用容器导出的播种，改后每次播种都经访问器挂 claim）、`detach` 29→39（+10，播种挂上的 claim 后续被正常摘掉）、`take` 25→26 与 `release` 26→27（各 +1＝w20 那一个元素）、`created/freed` 133→137（w20 那台新建宿主与它窗口里造的实例；**逐站点分摊 `[未验证]`**）。**`prop_container_raw` 24→0 是本轮最大的一处改善**：播种不再装原始容器，防线格 `prop_write_raw_refused` 保持 0 ⇒ 没有别的通道在造原始容器。`owned` 账闭合（107=92+15，`owned_gone=0 owned_live=0`），三条防线一格未动。剥离脚手架、恢复 `seedLiteral` 后重建，摘要**逐字节回到 `3034d311023930a7`**。

### 留下的边界（明写）

- **过拒**：一个自己写的、名字撞上 `receiverReturningSuffixes` 又真会非局部返回的后缀会被拒；这是"证明不了就拒绝"的方向，不是漏放行。
- 以运算符结尾的续行仍按 `expressionEnd` 的换行规则读边界，本轮没有为它加样例（沿用上一轮的边界）。
- 防线负例里 `detach` 29 对 39（差 10）的**逐站点**分摊 `[未验证]`：本轮没有拿两版 dylib 对跑。
- `[未验证]` 产物侧（macOS/iOS/Android）未随本批重跑，与 #65/#60 一起收。
- Inspector 里数组/字典行编辑的**鼠标**路径仍未 GUI 实测（#18）。

## 5sextriginties. P1-3/#63：`override` 是**隐式开放**的——三层继承链与 `final override` 的收口 [已验证@2026-11-05]

### 病根

`mergeInherited`（`binding/script-tables.gradle.kts`）判断"祖先那个成员能不能被子类换掉"时只读 `open` 修饰符：

```kotlin
if (existing.overrides && !candidate.open) { …"is not `open`, so there is nothing to override"… }
```

这不是 Kotlin 的规则。Kotlin 里 `open` 是作者写在**首次声明**上的拼法；一个 `override` **自己就是开放的**——编译器把它替换掉的那个成员重新打开，除非作者写 `final override` 把链再关上。于是三层链

```kotlin
open class Root : GodotScript()   { open fun kotlin_layer(): Long = 1L }
open class Middle : Root()        { override fun kotlin_layer(): Long = 2L }   // 没有 open，仍然开放
open class Leaf   : Middle()      { override fun kotlin_layer(): Long = 3L }   // 合法
```

在 Kotlin 里完全合法（整条链只有一个 `open`），而生成器拒掉第三层，报文还说"nothing to override"——把一条**能编译、能虚分发**的声明说成不存在的成员。反面同样错：`final override` 真正关掉了链，第四层该被拒，而旧报文只能说"not `open`"，指不出作者写的那个 `final`。

### 修法

三个纯函数把"能不能被换掉"与"怎么点名"分开，`ParsedMethod`/`ParsedProperty` 各多带一个 `final` 字段（两个成员解析点都传 `final = "final" in modifiers`，`ownedBy`/`carryInheritedDefaults` 原样转发，所以合并出来的表项不会把它丢掉）：

- `overridable(m) = m.open || (m.overrides && !m.final)`（属性同一条）——**Kotlin 的规则，不是对类层次的猜测**；
- `finalityOf(open, overrides, final)`：`overrides && final` → "is marked `final override`, which closes the chain"，否则 → "is not `open`"；
- `mergeInherited` 的两处判定（方法 `:4279`、导出属性 `:4352`）改成 `!overridable(candidate)`，两处报文改用 `finalityOf`。

`!existing.overrides` 那条"重声明却没写 `override`"的分支从两句话变三句：基类成员是 `open`（"say `override` to replace it"）、基类成员**自己是个 `override`**（"is itself an `override`, which Kotlin leaves open, so say `override`"）、或真的关着（`finalityOf`＋"rename one of them"）。三种情况引擎侧行为不同，所以不能共用一句措辞。

`final` 写在**非** `override` 的成员上在 Kotlin 里是空操作（普通成员本来就 final），因此 `overridable` 不看它——这条不是省事，是语义：一个 `final fun f()` 的首次声明与 `fun f()` 的可替换性完全相同，都靠"没有 `open`"被拒。

### 红绿

同一套四例在**改前/改后**两版生成器上各跑一遍（改前版由 `/tmp/red63.py` 把上面三处就地拼回旧形状，跑完按 sha256 断逐字节还原）：

| 案例 | 形状 | 改前 | 改后 |
| --- | --- | --- | --- |
| `accepted-implicit-open` | 三层：`open` → `override` → `override`，方法与 `@Export var` 各一条 | **exit 1**，两条 "is not `open`" | exit 0，`TmpAcceptedImplicitLeaf(4 methods, 1 properties, inherits TmpAcceptedImplicitMiddle → TmpAcceptedImplicitRoot)` |
| `chain-override-final-implicit` | 第四层去覆盖一个 `final override` 方法 | exit 1 但报文是 "is not `open`"（**指不出 `final`**） | exit 1，`tmp_chain_override_final_implicit.kt:8` "is marked `final override`, which closes the chain"，`own_lines=1` |
| `chain-export-final-implicit` | 同上，`@Export var depth` | 同上 | 同上（`:8`，`own_lines=1`） |
| `accepted-final-override` | 中层写 `final override`，本身要被**放行** | exit 0（这条改前就对） | exit 0，`TmpAcceptedFinalMiddle(1 methods, 1 properties, inherits TmpAcceptedFinalRoot)` |

第四例是**防过修**的正向控制：把判定从 `candidate.open` 换成 `overridable(candidate)` 之后，`final override` 那一层自己仍然进表（它覆盖的是一个 `open` 的根成员），只有**再下一层**被拒。两条拒绝都另带 `own_lines=1`，即案例文件里的普通辅助声明一行都没被顺手拒掉。日志 `logs/qoder-parity/p1-3-override-implicit-{before,after}.log`（改前 1/4 通过、改后 4/4，两份都记录 `script-tables.gradle.kts` 的 sha256 与还原后逐字节相同）。

### 常设测量

`verify-generator`：拒绝 64→**66** 条、表格正向控制 5→**7** 条、改写正向控制仍 5 条（56 行编译副本断言）、全流水线拒绝 1 条 ⇒ **81 行**输出，`generator-refusals.json` **123 格**。生产计数一字未动（27 份源 / 4 个所有权访问器 / 21 处拥有容器工厂），首尾两次 `Build and deployment verified: 3034d311023930a7`。`dev.py check` exit 0、**56 场**全绿、部署摘要仍是 `3034d311023930a7`（本轮只改生成器的判定与措辞，不改任何运行时字节）。

### 留下的边界（明写）

- 这条判定读的仍是**声明头上的修饰符**，不是全量类型解析：一个成员可替换与否，若取决于生成器看不到的类型（例如基类在脚本链之外的普通 Kotlin 类里），本轮不回答——脚本链只沿脚本类走（`resolveChain`），链外基类的成员本来就不进表。
- `expect`/`actual`、`abstract` 成员、以及"子类把 `var` 收窄成 `val`"这三类形状沿用既有拒绝（属性形状不同那条在 `mergeInherited` 里另有报文），本轮没有为它们加样例。
- `[未验证]` 产物侧（macOS/iOS/Android）未随本批重跑，与 #65/#60 一起收。

## 5septentriginties. P0-4/#64：覆盖率报告从"四个数字"改成"逐成员清单"，并带输入/生成两条摘要 [已验证@2026-11-05]

**病根**：`api-coverage.json` 原先按类只记 `total/generated/coveredByProperty/skipped{原因→条数}`，于是那份"清单"其实是四个数字。而验收通路比的也正是数字：二进制自报 `API_STATS=classes=9 methods=171 properties=90 skipped=313`，`dev.py` 逐格与 JSON 相等即通过。**四个计数相等证明不了两个面是同一个面**——生成器完全可以把 `Timer.start` emit 成别的签名、或者干脆漏掉一个成员而多生成一个别的，只要总数凑上就一路绿。这条缺口是任务书点名的（"API_STATS数字相同不能证明生成内容相同"）。

**修法分三半，都在 `binding/godot-api.gradle.kts`**：

1. **逐成员清单**。`MemberReport(kind, engineName, signature, status, reason, kotlin)`，状态只有 `generated` / `coveredByProperty` / `skipped`；`buildModel` 的两个循环每走一条成员就 `members.add(...)` 一次，包括每一条跳过（带具名原因）与每一条被属性覆盖的访问器（带"是哪个属性的 accessor"）。当前 **753 条**（612 方法 + 141 属性），类级与 `totals` 的数字**全部改成这份清单的汇总**，不再是并行维护的第二套计数。
2. **构建内对账 `reconcile`**。`generateEngineApi` 在写报告之前重新推导：每个类的清单按状态分组必须等于该类公布的数字、`totals` 必须等于各类之和、`membersListed` 必须等于清单长度；再把**报告里登记为 generated 的 Kotlin 拼写**与**这一趟真正 emit 出来的那一批**按**多重集**比对（`kotlinSignatureOf` 同时喂报告和 emitter，所以两侧是同一个函数的两次调用，不是两份手写规则）。不符就抛，报文以 `the coverage report does not describe this build:` 开头逐条点名，**报告一个字节都不写**。
3. **两条摘要**。`manifest.input` = 对 dump 里每个声明成员一行**规范文本**取 SHA-256（类内排序、类按 `apiClasses` 顺序；规范行里包含每一个能决定跳过的字段：参数类型/名字/默认值、返回类型、compat hash、`const/deprecated/editor/static/vararg/virtual` 六个旗标、属性的 getter/setter 名）。`manifest.generated` = 对每个产出 `.kt` 的 `"<文件名>\t<该文件字节的 SHA-256>\n"` 取 SHA-256，**除 `engine-api-stats.kt`**——它自己携带这条摘要，不能把自己装进去。后者被编进二进制的 `EngineApiStats.MANIFEST`，`engineApiStatsLine()` 因此多出 ` manifest=` 一段：**产物在自报它是从哪份源码建出来的**。当前 `input 628128686cd08d72…`、`generated 62d080317a85654c…`。

**验收 `dev.py verify-coverage`（新子命令）用自己的第二套实现**：`coverage_input_manifest` 用 Python 独立读一遍 `extension_api.json` 并按同一条规则重算输入摘要，`coverage_generated_manifest` 独立重算生成摘要——规则在两侧各写一次，任何一侧漏看一个字段就会对不上，这正是"两份实现比一份实现自证强"的地方。`coverage_problems` 再把报告的每个数字从它自己的清单里重推一遍，并对每条 generated 成员断言**它登记的那一行 Kotlin 拼写真的在产出的 `.kt` 里**（扩展成员带 receiver 逐字比；生成类的成员写在类体内，去掉 receiver 再比）。

**五条负例，全是真实输入而不是开关**：

| 负例 | 输入 | 抓住它的判据 |
| --- | --- | --- |
| `edited-source` | 给 `engine-timer.kt` 追加一行注释 | `manifest.generated` 变成 `dc2d305c0631a1e8…`；**四个 API_STATS 计数一动不动**，所以能抓住它的只有摘要 |
| `inflated-total` | `totals.methodsGenerated += 1` | "totals.methodsGenerated is 172 but the per-class summaries add to 171" |
| `dropped-member` | 从 Timer 的清单里 `pop()` 一条成员 | "the classes list 752 member(s) but totals.membersListed says 753"（另有点名 Timer 的类级不符） |
| `malformed` | 把报告改成非 JSON | 明确报文而不是 traceback |
| `unlisted-member` | splice 生成器：`if (className != "Timer") members.add(…)`，即**emit 了却不登记** | **构建**失败（不是本命令失败）："the report lists 168 generated method(s) but this build emitted 171; emitted and not listed: fun Timer.isStopped(): Boolean, fun Timer.start(timeSec: …" |

第五条是这一批的主判据：它正是"数字凑得上、内容不是同一批"那台戏法，而它现在在**生成器自己那一趟**就失败。`finally` 把三个文件逐字节放回并断 `godot-api.gradle.kts` 的 sha256，再 `build()` 断两条摘要回到基线；最后跑 `api_probe`，断产物打印的 `manifest=` 与报告记录的相等（`API_STATS=classes=9 methods=171 properties=90 skipped=313 manifest=62d080317a85654c`）。证据 `logs/development/coverage-{evidence.json,negatives.log}`、`logs/development/coverage-generator-negative.log`。

**这台 harness 第一次跑就抓出我自己写的两个缺陷（如实记）**：

1. `manifest.rule` 那段散文我是按 Kotlin 的多行字符串拼接写的，`append` 把**源码里的 `+` 和换行**一起写进了 JSON ⇒ 报告根本不是合法 JSON（`Expecting ',' delimiter: line 8`）。修法是把它变成一个真正的 Kotlin 值再经 `jsonString` 输出；并且**给它补了一条常设负例**（`malformed`），因为"报告不是 JSON"这件事原先只会以 traceback 的形式出现。
2. `coverage_problems` 无条件地把 receiver 从拼写里剥掉再找，而**扩展成员本来就带 receiver 写**（`fun GodotObject.canTranslateMessages(): Boolean` 逐字在 `engine-object.kt` 里）⇒ 基线当场红 24 条。修法是按 `wrapperKind` 分支：`extension` 逐字比，`class` 去 receiver 比。

两个缺陷都是**验收代码自己的**，而它们被这条通路当场抓出来，正说明它不是摆设。

**部署摘要这一轮变了**：`3034d311023930a7` → **`2affffbef79f83b3`**。原因正是本批的目的——`MANIFEST` 被编进二进制，所以 dylib 的字节必然随生成摘要变。这与前几轮"只改生成器判定、部署摘要不动"相反，是**期望中的变化**。

**常设测量**：`dev.py check` exit 0、**56 场**全绿、部署摘要 `2affffbef79f83b3`（`api_probe` 那场现在连 `manifest=` 一起逐格比）；`verify-generator` **81 行**输出、`generator-refusals.json` **123 格**、生产计数一字未动（`ExportHolder(54 methods, 13 properties)`），首尾两次摘要都是 `2affffbef79f83b3`。753 条清单里 **102 种不同的具名跳过原因**（`coverage-evidence.json` 的 `distinctSkipReasons`）。日志 `logs/qoder-parity/p0-4-coverage-after.log`（绿例全程）、`p0-4-coverage-harness-defects.log`（上面两个自抓缺陷的原始失败输出）、`p0-4-check.log`（56 场）。

**留下的边界（明写）**：

- 清单覆盖的是 **`apiClasses` 那 9 个类**，不是 dump 的 1069 类；其余 1060 类连"被跳过"都没进清单（它们整类不在面上）。`manifest.input` 因此只对这 9 类的声明成员取摘要——它证明的是"报告与它声明覆盖的那部分 dump 一致"，不是"报告覆盖了整个 dump"。
- `kotlin` 拼写与产出文件的比对是**子串**判定：它证明"报告点名的那行声明确实在文件里"，不证明"文件里没有多出别的声明"。后者由 `manifest.generated` 兜（任何多出的字节都改摘要），但两条判据的强度不同，不要混着说。
- `reconcile` 的多重集比对只看**拼写**，不看函数体：一个成员拼写不变而体内的 hash/`EngineCall` 种类被改坏，这条通路不回答（那是 `verifyEngineApi` 的 22 条手写三元组与 `api_probe` 的双通道在管）。
- `[已更正@#65]` 产物侧（macOS/iOS/Android）已在 #65 随新公共运行时重跑：macOS 两个变体各 12 场、iOS 模拟器 12 场全部通过，`manifest=` 因此在 release 产物与模拟器上也各被观测到一次（`logs/development/macos-release-product-api_probe.log`、`ios-api_probe.log`）；Android 见 §5octotriginties 的常设测量。

## 5octotriginties. P0-5：release 模板下欠参 bind 调用不是"被拒绝"而是 UB —— 守卫搬到绑定自己这一层 [已验证@2026-11-05]

### 病根：一次只在 release 产物上出现的崩溃

本轮第一次把 `api_probe` 放进 release macOS 产物跑，进程死在 M5，`EXC_BREAKPOINT/SIGTRAP`。证据 `logs/qoder-parity/p0-5-release-arity-before.log`（那次运行的完整输出）与 `p0-5-release-arity-before-crash.txt`（从 `.ips` 抽出的异常/终止原因、14 帧、两个映像基址与 UUID）。**发布模板是 strip 过的**（70,231,072 B），`atos` 只答偏移不答符号名，所以归因是**读引擎源码**做出来的，不是靠帧名猜的——这条比符号名更硬：

`MethodBind::call`（`core/object/method_bind_common.h:78-88`，`:83`/`:85` 两个分支都落到同一个函数）调 `call_with_variant_args_dv`（`core/variant/binder_common.h:176-206`），而那两道 arity 守卫**都在 `#ifdef DEBUG_ENABLED` 里面**：

```cpp
#ifdef DEBUG_ENABLED
	if ((size_t)p_argcount > sizeof...(P)) { r_error.error = …TOO_MANY_ARGUMENTS; … return; }   // :177-183
#endif
	int32_t missing = (int32_t)sizeof...(P) - (int32_t)p_argcount;                              // :185
	int32_t dvs = p_default_values.size();                                                      // :187
#ifdef DEBUG_ENABLED
	if (missing > dvs) { r_error.error = …TOO_FEW_ARGUMENTS; … return; }                        // :188-194
#endif
	…
		args[i] = &p_default_values[i - p_argcount + (dvs - missing)];                          // :201
```

`Label.set_text` 声明 1 个参数、调用点给 0 个 ⇒ `sizeof...(P)=1`、`p_argcount=0`、`dvs=0`、`missing=1`，release 模板上 `missing > dvs` **没人检查**，`:201` 就对那个空的默认参数 `Vector<Variant>` 取下标 `-1`。debug 引擎走的是另一条路：`CALL_ERROR_TOO_FEW_ARGUMENTS`（`=4`，`core/variant/callable.h:56-69`，`TOO_FEW` 在 `:62`）。类型校验同样只在 debug 侧（`call_with_variant_args_helper`，`binder_common.h:53-63`：`DEBUG_ENABLED` 下用 `VariantCasterAndValidate<P>::cast(p_args, Is, r_error)`，否则是裸的 `VariantCaster<P>::cast(*p_args[Is])`）。

**这不是引擎的 bug 要找上游，而是本绑定把自己的调用点建在了一个 debug-only 的检查上**：`binding/build.gradle.kts:71-78` 把 `rewrittenScriptDir`/`generatedScriptDir`/`generatedApiDir` 一起并进 `nativeMain`，所以**每一份用户 `.kt` 脚本都与 `internal object EngineCall` 同模块**，作者手写一个欠参调用是完全合法的 Kotlin，编译通过、debug 下"被拒绝"、release 下 UB。

### 修法：守卫是静态的，长在调用点上

- `godot-api.gradle.kts`：`GenMethod` 多带一个 `declaredArgs`（`:348-349`，值就是 dump 自己的 `method.arguments.size`，`:544`），`triple()`（`:875-876`）把它作为**字面量**发在 hash 旁边；方法用 `member.declaredArgs`（`:902`），属性读用 `getter.second.arguments.size`（`:921`）、写用 `accessor.second.arguments.size`（`:930`）。
- `EngineCall` 九个入口都在 `vararg args: SArg` **之前**多一个 `declaredArgs: Int`（`:47`/`:51`/`:55`/`:61`/`:67`/`:77` …），所以少传一个数是**编译错误**，生成器不可能忘记发它。
- `NodeAccess.callGenerated`（`:422`，形参 `:427`）在**任何东西被 carved 之前**比较 `values.size != declaredArgs`（`:435`），不等就 `count("api_call_arity_refused")`（`:436`）并 `error(…)`（`:438`）⇒ 这条拒绝**一个槽都不花**。
- `KotlinScript` 新增独立计数格 `apiCallArityRefused`（`:89`，`counted()` 分支 `:664`，进 `probeState()` 尾部 `:855`）。它**不折进** `apiCallRefused`：那一格回答"引擎那边没答上来"，这一格回答"我们自己在到引擎之前拦下了"，两者混在一起就分不清一次拒绝是谁做的。

**守卫在生成面上不会误触发**（已验证，不是论证）：覆盖率报告里 7 条成员以 `vararg` 为由被跳过，所以没有任何生成调用点是变参的；`generatedMethod` 按 `method.arguments` 逐项加一个形参与一个写入器，生成体**总是把声明的每个参数都传下去**（`fun start(timeSec: Double = -1.0) = EngineCall.void(instanceId, "Timer", "start", 1392008558L, 1, SArg.Decimal(timeSec))`），引擎因此从不需要替它补默认值；`getterFits` 要求 `accessor.arguments.isEmpty()`、`setterFits` 要求恰好 1 个（`:529`）。**多给**参数是良性的（release 忽略多余的，debug 答 `TOO_MANY_ARGUMENTS`），所以只有**少给**是 UB，守卫也就只需要一个相等判断。

### 红绿：把一个崩溃换成两条被断言的行为，而不是删掉那份覆盖

原来的 M5 用的是 `Label.set_text` 少给参数——它想测的是"proc 跑了但调用失败"，而在 release 上它测到的是崩溃。两条现在分开：

- **M5 保留"proc 跑了但调用失败"**，改用一个**两个变体都会拒绝**的调用：`Object.call`（dump：`is_vararg: true`、`hash 3400424181`、一个声明参数 `method: StringName`、返回 Variant）。它的 bind `Object::_call_bind` 在**任何 debug 守卫之外**检查 `p_argcount < 1` 与 0 号参数类型（`core/object/object.cpp:696-708`），而 `Object::callp`（`:902-906`）对一个不存在的成员名置 `CALL_ERROR_INVALID_METHOD`（`=1`），同样不受 debug 门控 ⇒ 交给它一个查不到的名字，两个变体都答同一个错误。（`Object.callv` **不能**当这个用例：`object.cpp:845-847` 只做本地 `ERR_FAIL_V_MSG`，不把 `ce` 传回 bind 的 `r_error`。）`gdextension_object_method_bind_call`（`core/extension/gdextension_interface.cpp:1335-1348`）**无条件** placement-construct `r_return`（`:1341`），所以一次调用出错仍然欠恰好一次释放——这就是 M5 断 `ret=1/0` 的理由。
  M5 的 `carved` 实测是 **3 不是 2**：`SArg.Name` 由 `variantWriteStringName` 经一个 String Variant 中转写出（`SignalArguments.kt:224-234`），中转自己花 2 个槽（在写入器内部析构），加返回槽 1 个。
- **M6 保留欠参那个形状**，但由**本绑定**的守卫回答（`api_store.kt:360` 的 `slot_arity_refused`，驱动 `api_probe.gd:401-421`）：`slots=0/0/0/0 ret=0/0`，报文 `Godot method Label.set_text declares 1 argument(s) but this call site passed 0; the engine's own arity check is DEBUG-only, so the call is refused here`，并且 `api_call_arity_refused=1`。

`dev.py` 的 `api_probe` 校验块按规矩**整块重推导**而不是放宽（`:502` 账本名 `M0`/`M7`、`:537` `expected = {"M1": (1,1), "M2": (0,0), "M3": (0,0), "M5": (3,1), "M6": (0,0)}`、窗口下限 11→13＝M1 的 1 + M5 的 3 + M4 那 9 个诊断槽），并新增一条**独立于场景自己 `_check`** 的复核：读 `API_ARITY_REFUSED=` 那条短标记，必须恰好是 1（`:557-562`）。

### 本轮自己踩到的第二个红：iOS 统一日志会截断长消息

那条复核第一版是从 `API_TAIL_STATE=` 里正则取 `api_call_arity_refused=`，桌面与 macOS 产物都绿，**iOS 模拟器上却报 "the running binary reports no api_call_arity_refused cell"**——而那个二进制明明有这一格（同一行的 `hits=` 里就有 `slot_arity_refused:1`）。原因是 Apple 统一日志**按消息长度截断**，`logs/development/ios-api_probe.log` 里的 `<…>` 就是通道自己的标记，而这一格正好在那条约三千字符行的**尾部**，从来没送达。修法是让场景把它另打在一条短行上（`api_probe.gd:415-421`，`int()` 是因为 `_value` 对没有的键答 `-1.0`，那个 `-1` 必须作为**拒绝**送到校验器而不是让整行不匹配），校验器改读短行。**这条通路在模拟器上是被观测到的**：`ios-api_probe.log:54` 就是 `API_ARITY_REFUSED=1`。三条负例各自按自己的理由失败（`logs/qoder-parity/p0-5-arity-marker-negative.log`）：截断前那份 iOS 日志 → `printed no API_ARITY_REFUSED marker`；把标记改成 `-1`（＝没有这一格的二进制）→ `accounted for -1 refusals`；改成 `2`（守卫多触发了一次）→ `accounted for 2 refusals`。

### `RELEASE_ERROR_LINES` 的两行是量出来的，不是抄来的

那张表是**实测计数**，缺键即 `KeyError`（设计如此），行的**文本**另由 `expected_errors` 逐字钉住。本轮动了两行：

- `api_probe` 由 1 改 **2**：该行是 B6c/#55 量的，当时只有 case J 问引擎要一个过期的 `Label.get_text` 哈希；P0-1/#61 加的 M4（`slot_stale_hash`）问的是同一个，debug 侧当时改成 2 而这一行没改，**中间没有一次 release 导出 `api_probe` 跑完**（本轮那次死在 M5 之前）。按 `logs/development/macos-release-product-api_probe.log` 重新量得 2，都是 `ERROR: Method 'Label.get_text' has changed…`，与 debug 侧要求的是同两条，此变体不打别的。
- `export_probe` 新进表，值为 **1**：`Error calling deferred method: 'Node2D(export_holder.kt)::kotlin_write_then_fail': Method not found.`——case w5 故意让引擎去调一个会抛出的延迟方法，`CallQueue` 报这次拒绝用的 `ERR_PRINT` 不在任何 `#ifdef DEBUG_ENABLED` 里（`core/object/message_queue.cpp:218-220`），所以 release 与 debug 打的是同一句。

### 常设测量

`dev.py check` exit 0、**56 场**全绿；桌面 `api_probe` `API_RESULT failures=0`、`API_ARITY_REFUSED=1`、窗口 `M0 alloc=3001 → M7 alloc=3704`（703 个槽，`carved == released`，`ret` 84→86 恰好是两次真的到了 proc 的调用）。macOS **两个变体成对重导出**后各跑 12 场探针：debug 产物 `EXIT=0`（模板可执行 72,615,104 B、77 MB、PCK 439,464 B、smoke 1.17s、部署摘要 `81db55dfefdc530a`），release 产物 `EXIT=0`（模板可执行 70,231,072 B、71 MB、PCK 逐字节同为 439,464 B、smoke 1.13s、部署摘要 `5a9606f0286acf10`），两者都报 "no 27-file Kotlin source set in it"；成对跑完第二次时 `cross_variant_checks` 是 `both variants exported from the current build and the current project`（第一次按既有规矩报 skip，因为另一侧当时还是旧库）。**两个产物里 M5/M6 都是被观测到的**：`macos-product-api_probe.log:66-68` 与 `macos-release-product-api_probe.log:64-66` 各印 `M5 slots=3/3/0/0 ret=1/0 …(engine call error 1)`、`M6 slots=0/0/0/0 ret=0/0 … declares 1 argument(s) but this call site passed 0`、`API_ARITY_REFUSED=1`，release 产物**没有崩**——这正是本轮要换掉的那个 `EXC_BREAKPOINT`。iOS 模拟器 **12 场**完整会话通过（`ios-probes.json`，模拟器库 `ed7a5486ef9a2a13`、PCK 439,512 B，`export_probe` 首次进这份名单，`ios-api_probe.log:53-54` 同一对 M6/短标记）。

Android **24 场设备会话**（12 场 × 两个变体，`emulator-5554`／Android 16 API 36／`google_apis`／arm64-v8a／`swiftshader_indirect`）`python3 android_emulator.py probes` exit 0（`logs/development/android-probes.json`）：库 debug `19c478fc7bb33da0`（11,741,888 B、6656 kfun、DWARF=True）、release `46828bbc00d311e2`（5,713,248 B、2161 kfun、DWARF=False），APK 39,609,450 B／31,990,411 B、各 191 个 asset 条目、都"no 27-file Kotlin source set"；两个变体各带一次抓到帧的游戏预览与一次 0 字节库负例。**`export_probe` 与带 M 块的 `api_probe` 都是第一次在 Android 产品里跑**，`API_ARITY_REFUSED=1` 在设备上也各被观测到一次。

**引擎诊断行数在两个平台上逐场相同，这不是巧合而是被断言的**：Android release 的十二格与 `dev.RELEASE_ERROR_LINES` **逐场相等**（`{defect 0, callable 0, object_list 0, signal_args 4, boundary 1, member 1, api 2, syntax 0, chain 0, arity 1, sourceless 2, export 1}`），所以 `android_emulator.py:257-259` 要求的那张 `ANDROID_RELEASE_ERROR_LINES` 表**这一轮不需要建**——"release 模板少打的那些行"是模板的属性，不是 macOS 的属性；Android debug 的十二格也与 macOS debug 的十二格**逐场相等**（`{… callable 2, object_list 6, boundary 8, member 5, arity 14 …}`），两份字典在 Python 里 `==` 为真。

**本轮在 Android 上先踩到的红（如实记，它改的是驱动器而不是判据）**：第一次 `probes` 打进去的 `.so` 是 **P0-1 之前**链接的（sha `f0b711b971ed4c3e`、10,859,592 B、6005 kfun，对上现在的 6656），设备答 `SCRIPT ERROR: Invalid call. Nonexistent function 'slot_read (via call)'` 与 `API_SLOTS M0 alloc=-1.0 …`，`probe-result.json` 180s 内没出现。病根是 `android_emulator.prepare()` **只导出不构建**，而 `ios_simulator.build()` 是先 `dev.build()` 再链接的；`export_android` 那道"部署库摘要 == `deployment-android.json` 记录的摘要"（`dev.py:3931-3935`）抓不到它，因为**一份旧库和一份旧记录彼此完全一致**。修法是把构建搬进 `prepare()`（`android_emulator.py:178-179`，与 iOS 同形），并把 `run_scene()` 的 `logcat` 挪进 `finally`（`:214`）——原来它在 `wait_for_file()` 之后，于是一次超时的失败会拿**前一天那个文件**的行数去描述本次产品（那次报文说"1 engine error line"，本次产品其实打了 4 条）；`scenes()` 的白名单建议也改成只在计数比较本身失败时才附（`:254-259`）。红例存档 `logs/qoder-parity/p0-5-android-stale-library.log`。

### 留下的边界（明写）

- 守卫比的是**个数**，不是类型：release 模板上 `VariantCaster<P>::cast` 不做校验（`binder_common.h:53-63`），所以一个**个数对、类型错**的手写调用点在 release 上仍然是引擎那条无校验的转换路径。生成面上这不会发生（写入器按声明类型逐个发出），但手写调用点在这一格上仍只有 debug 侧的回答。
- `declaredArgs` 是**调用点上的一个字面量**，它证明的是"这个调用点传的个数等于生成器当时从 dump 读到的个数"。若有人手改生成产物里的这个数，守卫会照着改后的数判——那是 `manifest.generated` 与 `verifyEngineApi` 的 22 条手写三元组在管的面，不是这一格。
- 发布模板 strip 过，`atos` 只答偏移；本节的帧归因是**源码级**的（`binder_common.h:201` 那条下标算式），不是符号级的。要在 release 产物上拿到符号名，需要一份带符号的模板，本轮没有。


## 5novemtriginties. #60：`debugger_probe` 进产物——以及过程中查出的两条比它严重的缺陷（VM 在坏调用处中止当前函数；Android 捕获看不见绑定自己的标签）[已验证@2026-11-05]

这一批的交付物只有一句话：把 B7b 那场桌面探针放进 `dev.PROBES`，让它在 macOS/iOS/Android 的 Debug 与 Release 产物里各跑一次。做完之后账是 6 份产物内捕获、26 场 Android 设备会话、13 场 iOS、56 场桌面。**但它值得单列一节的原因是过程中量出来的两件事——两件都比"再加一场探针"严重，而且都不是靠读码能发现的。**

### P0-7：GDScript VM 在引擎拒绝一次调用之后**中止当前函数**，写在其后的断言全是死码

`debugger_probe` 的 case F 要让一个 Kotlin 方法抛出，然后断言"抛出之后帧栈已经清空、`_debug_get_error` 答的正是这句文本"。B7b 把这些断言写在**做出那次调用的同一个 GDScript 函数里**：

```gdscript
func _case_throw() -> void:
	var answer = store.call("debug_throw", gd_throwing, "boom")   # 引擎拒绝它
	print("DEBUGGER_F answer=", str(answer))                      # ← 从来没印过
	_check(_value(state_after, "depth=") == 0.0, "F", ...)        # ← 从来没跑过
```

链是这样接上的：`Object.call` → 我们的 `siCall` 答 `INVALID_METHOD` → GDScript 用 `GDScriptFunction::_get_call_error`（[modules/gdscript/gdscript_vm.cpp:122-154](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L122)，整段在 `#ifdef DEBUG_ENABLED` 里，`:121`–`:176`）把它措辞成 `Invalid call. Nonexistent function 'debug_throw (via call)'` → **VM 中止 `_case_throw`，控制权回到 `_ready`，`_ready` 继续往下走**。日志里的证据是这三行的组合：

```
SCRIPT ERROR: Invalid call. Nonexistent function 'debug_throw (via call)' in base 'Node (debug_store.kt)'.
          at: _case_throw (res://scene/debugger_probe.gd:228)
          GDScript backtrace (most recent call first):
              [0] _case_throw (res://scene/debugger_probe.gd:228)
              [1] _ready (res://scene/debugger_probe.gd:86)
...
DEBUGGER_RESULT failures=0
```

回溯只有两帧、`at:` 指的是 `_case_throw` 自己、而 `_ready` 之后照样走到 `_finish()` 并印 `failures=0`。**所以场景是绿的，而 case F 的断言一条都没执行过。** 归档的 `logs/qoder-parity/b7b-debugger-after.log` 里同样没有运行期的 `DEBUGGER_F` 行（只有文件头 `:39` 提到过这个标记），这说明它不是某一次偶发，而是**整个里程碑期间都是这个形状**；§5octoviginties 里那句 `F depth=0` 引的是注释而不是输出，已就地加了纠错块。

修法不是"多打一行日志"，是把形状改对：

```gdscript
func _case_throw() -> void:
	var answer = _throwing_call()          # 被拒绝的调用单独一层
	print("DEBUGGER_F answer=", str(answer))
	...                                    # 断言留在上一层，于是真的会跑

func _throwing_call():
	return store.call("debug_throw", gd_throwing, "boom")
```

并加了三条**只有跑起来才有值**的检查：`throw_frames == 1`（抛出点自己看得见一帧）、`throw_line > 0`、以及 `throw_line != frame_line_b`——最后这条是 case B 单独证明不了的东西：**帧的行号是"每方法一个"而不是"整张表一个常量"**，因为它拿的是 case F 那个*第二个*方法的行去和 case B 的行比。三端实测都是 `DEBUGGER_F frames=1 line=43 case_b_line=33`。

`dev.py` 现在**要求**这条标记存在，并且逐格等于宿主从构建输入 `binding/src/scripts/kotlin/debug_store.kt` 重推的 `fun debug_throw(`／`fun debug_capture(` 两行。红：`logs/qoder-parity/p0-7-debugger-case-f-dead-assertions.log` 里存着修前那次真跑，并附了"dev.py 现在拒绝这份归档日志"的复现命令。

**一般化**：任何 GDScript 驱动，只要在一串断言中间做了一次引擎会拒绝的调用，那次调用之后的断言就都是死码，而场景仍然报绿。这一条不是 `debugger_probe` 的私事，是所有负例驱动的公共陷阱；`fault_probe` 之所以没踩到，是因为它的白名单本来就预期那句措辞、且断言分布在别的函数里。

### P0-8：Android 的 logcat 过滤器从来没有携带绑定自己的标签

`debugger_probe` 进产物之后第一次跑 Android，门禁红在：

```
FAILED: android-device-debugger_probe: 0 throw diagnostics, expected the one case F asks for
```

case F 要数的那条 `[godot-kotlin] Kotlin script DebugStore.debug_throw failed: debug-boom` 是**绑定自己**打的。绑定走 Kotlin 的 `println`（`binding/src/nativeMain/kotlin/godot/binding/Marshalling.kt:269`），而 Kotlin/Native 在 Android 上把它送到一个以**打印线程名**命名的标签下——`Konan_main`，既不是 `godot` 也不是 `Godot`。`android_emulator.logcat()` 的过滤器是 `-s godot:V Godot:V AndroidRuntime:E DEBUG:V tombstoned:V`，于是这条从来没进过任何一份捕获。

量下来的规模：**96 份已归档的设备捕获里，`[godot-kotlin]` 行数为 0**。（不带方括号的 `godot-kotlin` 会误中两类东西——`android-*probe-*.log`／`android-*export*.log` 里各 17 条是**宿主侧** Gradle 输出，`android-*-device-without-library.log` 里各 3 条是引擎错误行里含 `addons/godot-kotlin/` 这个路径子串——所以计数必须带方括号，红档里把这三类分开记了。）

修法有两半，第二半才是重点：

1. 过滤器加 `Konan_main:V`；
2. 加一条**自 policing** 的 `dropped_kotlin_tags()`：`logcat()` 先抓一份**不带过滤器**的同缓冲区参照件，再抓过滤件，然后逐行比对——参照件里任何一条含 `[godot-kotlin]` 的行只要不在过滤件里，就以它所在的标签名当场失败。

第 2 半的存在理由：第 1 半修的是"这一次这个标签"，而真正的缺陷是**过滤器可以静默地丢掉一整类输出，而门禁只会以"某个计数是 0"的形式间接报出来，看起来像产品缺陷**。有了这条，下一次换个标签（换线程名、换 Kotlin/Native 版本）会直接点名是哪个标签被丢了。

**没有放宽 `thrown != 1` 那条计数**——共享判据只重新推导，不放松。缓冲区轮转也不构成风险：`run_scene` 每次启动前都 `logcat -c`（`android_emulator.py:237`），所以每次读到的只有本场的行；参照件在过滤件**之前**抓，时间上过滤件只可能是超集。红：`logs/qoder-parity/p0-8-android-logcat-dropped-kotlin-diagnostics.log`（同一份缓冲区的过滤件与那 18 条被丢的行并排存着，含 `11-05 07:05:45.860 27326 27355 I Konan_main: [godot-kotlin] Kotlin script DebugStore.debug_throw failed: debug-boom`）。

### 进产物之后，那条行号证明**弱一档**，并且被点名成弱一档

case B 断言"帧 0 报出的行号等于 `fun debug_capture(` 在 `.kt` 里的声明行"。这条在桌面成立是因为驱动**自己回读了那份 `.kt` 文本**（`_declared_line`）。它进了产物就不成立了，理由不是工程上的将就，而是 B6b 的主题本身：**导出不打包 `.kt`**，所以产物里的 `_declared_line` 只能答 `-1`。而帧的行号来自构建期生成的表（`ScriptDebugStack.kt:63`，`val line: Int get() = method.line`）——**产物内没有任何独立通道能重推它**。

两条路：写死一个数字（第一次移动那个方法就冻结了期望值，而且证明不了任何东西），或者把两半分开并各自钉住。选了后者，形状沿用 `sourceless_probe.gd:58-70`：

- 场内印 `DEBUGGER_SOURCE packed=<0|1> source_text=<0|1>`，并且**两条 `_check` 让每一半漂进另一半时都失败**（源工程必须有文本、产物必须没有）；
- `dev.py` 要求这条标记存在，**拒绝 `packed == source_text`**，拒绝"无源却报出 `declared != -1`"；
- 真正的重推发生在**宿主侧、对构建输入**（`source_line("fun debug_capture(", SCRIPT_SOURCES / "debug_store.kt")`），要求*运行中二进制报出的行*等于它。

最后一条是这一批里唯一能抓到"库是更早的源码编出来的"的检查——驱动读部署副本抓不到，因为一份旧库配一份旧副本是自洽的（与 §5octotriginties 的 Android 旧库缺陷同一形状，那边是 sha256 自洽，这边是行号自洽）。

**产物自己证明的东西因此更弱，并且被明写成更弱**：只有"每方法一个行号而不是一个常量"，由 case F 的第二个方法供给（`line=43` vs `case_b_line=33`）。

### 引擎诊断行数：debug 2 / release 1，差的那条正是 `_get_call_error`

`debugger_probe` 在 debug 产物里印两条引擎诊断（case E 的 `push_error` ＋ case F 的 `SCRIPT ERROR:`），在 release 产物里只印一条（case E）。原因就是 P0-7 那条链的措辞函数整段在 `#ifdef DEBUG_ENABLED` 里。全场合计因此从 44→12 变成 **46→13**，差的 33 行逐场归因仍是同一条（`RELEASE_ERROR_LINES` 的引子注释里那两个数字与"33 行"都当场更新了）。

**但引擎消费我们帧的那条路不看调试开关**——这一点必须分开说，否则很容易误推成"release 里栈也没了"：

- `ScriptServer::capture_script_backtraces`（[core/object/script_language.cpp:565-582](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L565)）
- `_err_print_error` 对它的调用（[core/error/error_macros.cpp:126](file:///Users/brian/projects/MMORPG/godot/core/error/error_macros.cpp#L126)，`capture_script_backtraces(false)`）
- `Logger::log_error` 的 backtrace 循环（[core/io/logger.cpp:72-76](file:///Users/brian/projects/MMORPG/godot/core/io/logger.cpp#L72)，只在 `!is_empty()` 时打 `format(3)`）

三处都没有 `DEBUG_ENABLED` 守卫 ⇒ `   Kotlin backtrace (most recent call first):\n       [0] debug_capture (res://scripts/debug_store.kt:33)` 在 release 产物里连缩进照印，macOS/iOS/Android 各一份实测。`ScriptBacktrace` 的构造在 `core/object/script_backtrace.cpp:77-112`，`format()` 在 `:177-198`（`format(3)` ⇒ 头 3 空格、帧 3+4=7 空格）。

### 常设测量（本轮全部实跑，非推断）

| 面 | 命令 | 结果 |
|---|---|---|
| 桌面 | `dev.py check` | exit 0，**56 场**通过，部署 `81db55dfefdc530a`；`debugger-probe.log:43-45` 三行 `DEBUGGER_F`，`DEBUGGER_SOURCE packed=0 source_text=1`，`line=33 declared=33` |
| macOS debug 产物 | `dev.py export-macos` | 13 场，`engine_error_lines_total=46`，`debugger_probe=2`，app 79,090 KB，冒烟 1.04 s，PCK 440,776 B／`b4f25a4517132095…`，`project_state 2c64352d5827ec43`，`cross_variant_checks=skipped: project 6161180d… against a current 2c64352d…` |
| macOS release 产物 | `dev.py export-macos-release` | 13 场，总 13，`debugger_probe=1`，app 73,715 KB，冒烟 1.01 s，PCK 字节与 sha **与 debug 完全相同**，`cross_variant_checks=both variants exported from the current build and the current project` |
| iOS 模拟器 | `ios_simulator.py probes` | exit 0，**13 场**，PCK 440,824 B，模拟器库 `ed7a5486ef9a2a13`；`ios-debugger_probe.log:6/11/22-23/25/33/36` |
| Android 两变体 | `android_emulator.py probes` | exit 0，`android device ledger: 26 scene sessions`；debug 46／release 13，与 macOS **逐格相同**；APK debug 39,609,450 B（`.so` 11,741,888 B／`kfun:` 6656）、release 31,990,411 B（`.so` 5,713,248 B／`kfun:` 2161），191 条工程资产两变体折叠相同 |

iOS 那条还顺带自证了 P0-7 的修法在**另一个宿主**上同样成立：统一日志里的措辞是 `SCRIPT ERROR: res://scene/debugger_probe.gd:253:_throwing_call(): Invalid call. …`——`_throwing_call` 声明在 `:252`、`:253` 是它里面那次 `store.call`，引擎点名的是**这一层**，所以被中止的是它，而断言所在的 `_case_throw`（`:228`）活着。

`cross_variant_checks` 这两行是"成对重导出"这条账被真读到的地方：先跑的那条记 `skipped`（工程已经动过），后跑的那条记 `both variants…`。只跑一个变体永远拿不到第二句。

### 负例

- **归档的修前日志被拒**：`p0-7-…log` 里存着修前那次真跑，并附复现命令说明 `dev.py` 现在拒绝它（缺 `DEBUGGER_F` 标记）。
- **18 格篡改电池，跨两半，全部被拒，无一格坏接受**：`logs/qoder-parity/p0-60-debugger-validator-tamper.log`。A 组打桌面 `debugger-probe.log`（`error_lines=None`），B 组打 `macos-release-product-debugger_probe.log`（`error_lines=1`）；18/18 适用格被拒，2 格 n/a（形状上不适用于该半）。文件尾附了可复跑的脚本。
- **P0-8 的红是门禁自己报出来的**，不是事后构造的：第一次 Android 跑就红在 `0 throw diagnostics`，debug 那遍跑到第 12 场失败，release 那遍根本没起来。

### 留下的边界（明写）

- `[未验证]` 5.1 断点命中与 5.2 单步：从 GDExtension 够不着，需要引擎侧改动。
- `[未验证]` 编辑器 GUI 里的调试会话（点行号槽、看变量面板、单步）与远程调试器的线上往返：归 #18 同一条鼠标面；`remote_debugger.cpp:507-518` 的形状约束是按读码满足的，没连过真前端。
- `[未验证]` `_profiling_*` 五个虚方法的真实数据：注册了、引擎没要过（计数器 0）。
- `[未验证]` `_get_member_line` 的真源码行；`[未验证]` `debug_parse_stack_level_expression` 的复合表达式（只认裸标识符）。
- **`stress_probe` 仍不在 `dev.PROBES` 里**，所以它一次也没在产物内跑过。
- Windows/Linux（7.10）、iOS release 模板与真机（7.3/7.4）、Android 崩溃符号化未做。
- `[故意推迟]` `KotlinScript.kt:1634` 注释里的 `gdscript_vm.cpp:121-152` 应为 `:122-154`。改它会动绑定源码 ⇒ Gradle 判定链接输入过期 ⇒ 重链接换 dylib 字节 ⇒ 部署哈希、PCK 哈希与本轮三端全部产物证据一起失效；按节奏要求折进下一次真的要改绑定源码的批次。同一处引用在 `dev.py`、README、矩阵、TODO、STATUS、ABI、SPEC_V2 里已当场改对。
