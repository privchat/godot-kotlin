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

## 3. 扩展虚方法的调用约定 `[已验证]`——这是 M2 最容易写错的一层

引擎侧每个 `GDVIRTUALnRC` 展开成的调用点见 [make_virtuals.py:22-42](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L22)：

```cpp
PtrToArg<m_ret>::EncodeT ret;                       // 仅当有返回值
GDExtensionConstTypePtr argptrs[n] = { &argval0, … } // 每个 argval_i 是 PtrToArg<m_type_i>::EncodeT
call_virtual_with_data(instance, &sn, userdata, (GDExtensionConstTypePtr*)argptrs, &ret);  // 有返回值
                                                            // 无返回值时最后一步传 nullptr
```

由此得到四条硬规则：

1. **所有扩展虚方法共用一个函数指针签名** `void(*)(GDExtensionClassInstancePtr, const GDExtensionConstTypePtr* p_args, GDExtensionTypePtr r_ret)`（头文件 `:244`）。Kotlin 侧不需要为 60+37 个方法各写一种 C 签名，只需按方法名分派 ⇒ `get_virtual_func2(userdata, name, hash)`（`:260`，4.4+；旧的 `get_virtual_func` 已废弃）。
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

1. `KotlinScriptLanguage` 注册 + `Engine.register_script_language` 成功 ⇒ `$G --headless --quit` 打印里语言列表出现 "Kotlin"，且 `get_extension()` = `"kt"` 被 `ScriptServer::get_language_for_extension` 认到。**这一步同时验证 §1 的 RequiredParam 编码。**
2. `instance_create` + `notification_func`：脚本挂 `Node2D`，`NOTIFICATION_READY`(13) 打进 Kotlin ⇒ M2-A。
3. `get_property_list` + `set`/`get` + `get_property_state`：Inspector 显示并可存盘 ⇒ M2-B。
4. 每步都要过 `--editor --quit` 不崩（M1 的 editor-quit 教训）与 B7 的注册时机约束（类只在 `initialize` 里注册，不重注册）。

## 5. 尚未解决、且可能构成 §6.4 第三类的点

- `EditorAdapter`（`script_language_extension.h:294`）依赖 `TOOLS_ENABLED`；`extension_api.json` 里这 60 个方法有多少在 extension 的 `get_virtual_func` 名称表里可达，**还没逐个核对**（编辑器补全/模板/调试相关的那批尤其要确认）。
- K/N 编译产物无法原位换码 ⇒ R2/R3 级热重载的预期是**第二类**工具链限制，不是接口缺口（spec §0.3 第 2 条、§6.1 新增风险行）。
- 脚本级 `instance_create` 与 `ScriptInstanceExtension` 的关系：`ScriptInstanceExtension` 不在 `extension_api.json` 里（§0.2 已验证），扩展只能走 `ScriptInstanceInfo3` 的裸回调 ⇒ 没有 C++ 基类可继承，26 个回调全部自己按 §3 的约定实现。**这不是缺口**（信息足够），但要写对只能靠这张宽度表。
