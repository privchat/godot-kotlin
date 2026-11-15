# -*- coding: utf-8 -*-
import re
F,P,B,O='完整','部分','阻塞','范围外'
rows={
'1.1':(F,'`dev.py verify-coverage`（manifest 与产物 `API_STATS` 一致）',''),
'1.2':(P,'`desktop:api_probe` 双通道逐格；`verify-coverage` 1058 类/15700 方法/4264 属性（当前产物 `API_STATS`，数量只作清单依据；清单与阻断原因 `docs/API_SURFACE.md`）；X6（P5-128）、X7（P5-136 成批类与 GDScript 逐值相等）、X8（P5-137 Array/Dictionary/typedarray 参数）、X9（P5-144 容器属性：Kotlin 写、GDScript 读，非 String 键在调用前拒绝且值不变，错型元素与 GDScript 同被引擎拒绝）、X10（P5-145 RefCounted 属性经访问器：设置、owned 读取并释放、以 null 清除，weakref 证实清除后无残留引用）、X11（P5-150 RefCounted 元素类型化数组：owned 列表读取、写入、替换、清空，替换与清空后旧元素已释放；死包装写入在调用前被拒、原数组不变；错类元素使整次 owned 读取失败且不留引用；签名清单 `logs/development/refcounted-array-signatures.json`）、X12（P5-155 `Object` 与 `Callable` 返回经 owner：碰撞体按 id 借用、释放后按名拒绝，RefCounted 答复取票据并归还；Callable 为保留副本，空值/持有/替换/过期/释放逐项与引擎对照，`cb_held_live`/`owned_live` 前后相等；清单 `logs/development/callable-object-signatures.json`；P5-158 `verify-native-menu` 在真实 macOS 窗口（非 headless、隔离副本）中实测 DisplayServer/NativeMenu 其余 6 个 Callable 读取）、X13（P5-156 vararg：`call`/`callDeferred`/`SceneTree.callGroup`/`GDScript.new` 尾参经 Variant 路径，未知方法与参数不足答引擎调用错误 1/4，RefCounted 的 Variant 答复在存活期间按名拒绝——修复了此前读取晚于返回槽销毁、拒绝落空的缺陷）、X14（P5-164 编辑器 API 在编辑器外按名拒绝：桌面游戏与 Debug/Release 产品内实测，产品中编辑器类不存在；编辑器内工具脚本实测选择/文件系统/路径/撤销重做）','dump 中未生成 11 类，逐类原因见 `logs/development/ungenerated-classes.json`（其他平台桥 5、服务器注册单例 4、单例派生 2）；编辑器类在导出产品中不存在（实测）；成员级仍跳过 **6** 条属性：均已在手写包装（`Node.name`、`Node2D.position`／`global_position`／`rotation`／`scale`、`AudioEffectHardLimiter.release`，不是缺口）；【就地更正：P5-301 起 RefCounted 类型属性与 RefCounted 元素类型化数组属性的**属性语法**已生成（372 条＝344 标量＋28 列表，读经环境所有者取租约）；P5-302 起 2 条 `Callable`（`MultiplayerSpawner.spawn_function`、`SceneMultiplayer.auth_callback`，读经 `EngineCall.heldCallable` 保留副本）与 2 条只读未知 `Object`（`PhysicsIntersectRayResult2D.collider`、`PhysicsIntersectRayResult3D.collider`，读经 `EngineCall.ownedObject`）的属性语法已生成，均不再是缺口；访问器拼写自 P5-300 起与属性并存】；`emit_signal` 走手写 `emitSignal`'),
'1.3':(P,'`desktop:game_probe` A–C、J；`creation_smoke`；`query_probe`（2D/3D 物理查询，查询参数的 `exclude` 自 P5-144 起为类型化属性）','同 1.2 的成员级跳过（现为 6 条属性：均已在手写包装）；【就地更正：P5-137 起 Array/Dictionary/typedarray 参数已生成，P5-144 起容器属性已生成，P5-301 起 `Sprite2D.texture`、`MeshInstance3D.mesh` 等 RefCounted 属性已有属性语法，P5-302 起 `PhysicsIntersectRayResult2D.collider`／`PhysicsIntersectRayResult3D.collider` 只读未知 Object 属性已有属性语法，均不再是缺口】'),
'1.4':(F,'`desktop:math_probe`（16 种结构体全通道）；P5-39 参数默认值；P5-56/P5-80 全部数学结构体作 `List<T>`、P5-85 作 `Map<String, T>`（方法与导出，`container_export_probe`）；P2-7/P2-15 Packed/NodePath/RID',''),
'1.5':(F,'`game_probe` F；`query_probe`（P5-26 AnimatedSprite2D；P5-54 AnimationTree 状态机 travel/start，红例 p5-54；P5-61 BlendTree/BlendSpace1D 参数摆位，灵敏度 p5-61）；`demo.py check`',''),
'1.6':(F,'`game_probe` A–C、J；`query_probe`（P5-26 2D 射线；P5-53 2D 点/形状查询与 3D 射线，红例 p5-53；P5-60 3D 点/形状查询，红例 p5-60）；`demo.py check`',''),
'1.7':(F,'`desktop:game_probe` G；`demo.py check` 命中音效',''),
'1.8':(F,'`desktop:game_probe` E/H/K；`base_probe` B；`lifecycle_probe`',''),
'1.9':(F,'`desktop:game_probe` D/L（P5-5 FileAccess/DirAccess）；`base_probe` D',''),
'1.10':(F,'`desktop:array_probe`、`object_list_probe`',''),
'1.11':(F,'`desktop:array_probe`；`base_probe` F（P5-9 包装类/脚本类容器参数）；P5-187 翻译回调形态 `List<List<String>>` ↔ 类型化 `Array[PackedStringArray]`（`verify-editor-translation` 真实 .pot 与拒绝例）；P5-193 `SceneImportOptions` 只读深拷贝（`verify-editor-scene-importer`）。P5-262 至 P5-271 实测有界 Int64 行容器的方法与仅存储导出，含可空 Int64 二维列表和 String、Int64 键可空行字典','通用嵌套容器及未验收形状仍拒绝'),
'1.12':(F,'`base_probe` H（P5-14 脚本 enum class）；`api_probe` Y/Y2（P5-29 引擎枚举强类型）、Y3（P5-58 面外类枚举强类型，红例 p5-58）；`base_probe` H（P5-99 脚本常量 + `CLASS_IS_ENUM`/`Loadout.Stance`；P5-100 嵌套枚举与带构造参数枚举）',''),
'1.13':(F,'`callable_probe`（P5-92 N：`Callable?`/`GodotSignal?` 作 `@Export`；P5-95 O：Callable/Signal 作容器元素与信号参数；P5-96 P：Callable/Signal 容器作 `@Export`）、`boundary_probe`；`base_probe` H（P5-27/28 StringName；P5-49 `GodotSignal` 作值）；`editor-tool`＋`verify-editor-gui`（P5-36 `@ExportToolButton`）',''),
'1.14':(F,'`desktop:api_probe` X/X2/X3（P5-40、P5-55：16 个单例）、X4（P5-104：再 13 个）、X5（P5-117：WorkerThreadPool 等最后 4 个，Callable 参数）、`game_probe` K',''),
'1.15':(P,'`desktop:lifecycle_probe`（P5-17 生命周期/输入/`_notification`/`_draw`；P5-57 `_get_minimum_size`/`_get_tooltip`/`_has_point` 经引擎调用方；P5-101 拖放 `_get_drag_data`/`_can_drop_data`/`_drop_data` 经视口）；`editor-tool`（P5-102 `_get_configuration_warnings` 经编辑器场景树面板）；`base_probe` B；`physics_virtuals_probe`（P5-129 `_integrate_forces` 经物理服务器、`_input_event` 经物理拾取；P5-139 3D `_integrate_forces`、3D 拾取 `_mouse_enter`/`_input_event` 经 Camera3D、Kotlin Texture2D 的 `_get_width`/`_get_height`/`_has_alpha`/`_is_pixel_opaque`/`_draw_rect`/`_setup_local_to_scene` 经 TextureRect、Sprite2D 与 PackedScene，红例 p5-139；P5-146 `_to_string` 经 `str()`、`_get_property_list` 经 `get_property_list()`、`_property_can_revert`/`_property_get_revert` 经引擎同名调用、`BaseButton._pressed`/`_toggled` 经视口点击、`Range._value_changed` 经值设置、3D `_mouse_exit`，与引擎信号/默认值对照，C# 参照同驱动逐行相同，红例 p5-146；P5-151 `_validate_property` 经受控可写 PropertyInfo 桥：Kotlin 以值语义返回修改后的副本，`get_property_list()` 可见改动，格式错误的答复整体拒绝、条目不变，红例 p5-151；P5-160 `extension_virtuals_probe`：Kotlin StyleBox 由 Panel 绘制、PanelContainer 取最小尺寸、`test_mask` 经原生方法；Kotlin RichTextEffect 在 RichTextLabel 绘制时逐字形调用，与 GDScript 孪生效果同得 `relative_index`；`_get_cursor_shape` 经视口指针移动；`SubViewportContainer._propagate_input_event` 放行/拦截；AnimationTree 处理 Kotlin AnimationRootNode，红例 p5-160）','其余 ClassDB 虚方法未逐个实测（同一通用分派）'),
'1.16':(F,'`dev.py verify-coverage`（逐成员拒绝原因）',''),
'2.1':(F,'`desktop:syntax_probe`；`verify-generator`',''),
'2.2':(F,'`verify-generator`',''),
'2.3':(F,'`verify-generator:class-name-collision`；`regression-1l`（明确拒绝即设计答案）',''),
'2.4':(F,'`desktop:chain_probe`（P5-41 `get_base_script()` 答父脚本；P5-64 Q 按脚本分节）、`arity_probe` H；`verify-editor-gui`（P5-63 继承导出 GUI 编辑；P5-64 Inspector 三个脚本分节，截图）',''),
'2.5':(F,'`desktop:arity_probe` A–J；`verify-editor-gui`（P5-109 Connections 方法选择器逐重载一行、兼容过滤只留匹配重载）','无 Kotlin 侧缺口：`get_script_method_argument_count` 按名只能答一条是引擎接口形状，C# 同样只答首条匹配（P5-305 源码裁定，判据见 SPEC）'),
'2.6':(F,'`verify-editor-gui`（P5-109 默认参数在 Connections 方法选择器：签名不画默认值同 GDScript，兼容过滤计入默认值）；`arity_probe`、`base_probe` G/H（P5-30/P5-45/P5-46/P5-47 窄数值与可空、P5-70 `Any?`、P5-86 无符号、P5-97 无符号容器元素）、`container_export_probe`（P5-48）；vararg P5-11、P5-98（Callable/容器/数学/StringName/窄数值元素，`callable_probe` Q）',''),
'2.7':(F,'`syntax_probe` N（P5-31 value class/自定义注解辅助类；P5-81 起不用 `@JvmInline`）；`verify-generator`','需编译器插件的注解（`@Serializable`）取决于用户构建是否启用插件'),
'2.8':(F,'`base_probe` G（P5-10）、H（P5-32 可空信号参数）；P1-6 可空对象；P5-196 不含对象的 OBJECT Variant 按 null（`arity_probe` N2）','C# 对照见“C# 对照环境”'),
'2.9':(F,'`desktop:syntax_probe`（P1-7 访问器）、`chain_probe` E；`base_probe` H（P5-103 引用型导出的访问器组合）；`verify-editor-gui`＋`editor-gui-run`（P5-108 Inspector 选择器给带 setter 的导出赋值，运行时 setter 1 次、持有与释放）',''),
'2.10':(F,'`verify-generator`；`syntax_probe`；`editor-tool`',''),
'2.11':(F,'`desktop:base_probe`、`syntax_probe`',''),
'2.12':(F,'`verify-generator` 全部拒绝用例',''),
'2.13':(F,'`desktop:syntax_probe`（表由源码生成）',''),
'2.14':(F,'`desktop:member_probe` I/E/M、`arity_probe`；`base_probe` H（P5-71 用户 `_get`/`_set`）；`bind_probe` G/H（P5-76 Callable 名字/元数/对象/延迟调用，P5-77 Kotlin 侧 bind/unbind），红例 p5-71/p5-76/p5-77',''),
'3.1':(F,'`dev.py verify-editor-new-script`（P5-72：语言下拉与 Create 全程注入输入，模板与构建输入一致、下一次构建编译出该类）；P5-165 `.kt` 进入 EditorFileSystem（加载器与语言回答 `_get_recognized_extensions`，红例 p5-165）',''),
'3.2':(F,'`verify-editor-gui`（P5-34 键入数值）；`editor-placeholder-check`',''),
'3.3':(F,'`dev.py verify-editor-gui`（P5-15）；`base_probe` F',''),
'3.4':(F,'`verify-editor-gui`（P5-108 Resource 行；P5-124 脚本类行 `List<KotlinItem?>`：空槽＋行选择器，运行时为脚本对象、持有与释放）；`container_export_probe`（P5-18/P5-48；P5-93 Resource 类容器 `List<Texture2D>`/`Map<String, LabelSettings>`/`List<Texture2D?>`；P5-94 脚本类容器 `List<KotlinItem>`/`Map<String, KotlinItem?>`）；`base_probe` F＋`verify-editor-gui` 数组行编辑（P5-23）与字典行编辑（P5-42）；P5-305 `export_probe._null_slot_twin` n1–n4（GDScript `Array[Node2D]`/`Array[Resource]` 孪生写 `[x,null]` 保留空槽且仍类型化 vs Kotlin 非空 `allies`/`pack` 整次拒绝、存表不动，改前红把 n1 翻成「丢空槽」实证断言非空）＋`verify-editor-gui` 强化 `strictLooks` 占位断言（两种拼写都存 `[null]`，运行期 `looks=16 strict=0`）','无 Kotlin 侧缺口：非可空对象容器拒空槽是 Kotlin 非空类型契约、与 C# 平级——GDScript `Array[W]` 与 C# `Array<T>` 运行期都允许 null（引擎接纳 NIL，`container_type_validate.h:59-62`），`List<W?>` 给出同形行为，元数据三语言全等、空性不进类型形状（P5-305 源码裁定＋孪生逐格实测，判据见 SPEC）'),
'3.5':(F,'`verify-editor-gui`（P5-34 enum 下拉）；`editor-placeholder-check`（默认/revert）',''),
'3.6':(F,'`verify-editor-workflow`；`verify-editor-gui`（P5-34 Cmd+Z/Shift+Cmd+Z）',''),
'3.7':(F,'`dev.py verify-editor-workflow`（两进程）',''),
'3.8':(F,'`dev.py verify-editor-gui`（P5-15，`--single-window`）','原生子窗口真人指针未测（注入事件按不到原生对话框，已归因）'),
'3.9':(F,'`editor-tool`；`verify-editor-hot-reload`（P5-16 工具实例迁移）；`verify-editor-plugin`（P5-169 Kotlin EditorPlugin 经 plugin.cfg 正常启用/禁用/再启用，回调、工具栏按钮与账本均实测；导出产品内按名拒绝）；P5-171 主屏幕插件（4.8 由遗留主屏幕容器移入 EditorDock，切屏可见性与 `main_screen_changed` 实测；引擎每轮泄漏一个 dock，GDScript 孪生同样）；P5-172 Kotlin EditorInspectorPlugin 由 Kotlin 插件注册，检视 Sprite2D 时引擎触发 `_can_handle`/`_parse_begin`/`_parse_property`/`_parse_end`，卸载后不再触发；`verify-editor-pipeline`（P5-174）Kotlin EditorImportPlugin/EditorExportPlugin 经标准 addon 注册：真实导入、改源与改选项重导入、禁用后无回调（两轮账本平衡），真实 Debug/Release 导出中 `add_file` 标记入包、`skip()` 的文件不在包内、`is_debug` 正确，禁用时导出无回调；`verify-editor-gizmo`（P5-177）Kotlin EditorNode3DGizmoPlugin：引擎请求创建 gizmo 并在变换改变/选中时 `_redraw`，禁用后无 Kotlin gizmo、无回调（两轮账本平衡）；`verify-editor-debugger`（P5-178）Kotlin EditorDebuggerPlugin：三次真实本机调试会话（开/关/开），`_setup_session`、started/stopped、`_has_capture`/`_capture` 消息与数据分派、回发给游戏、结束会话，关闭时无回调，无残留游戏进程；`verify-editor-translation`（P5-181）Kotlin EditorTranslationParserPlugin：经 Localization 页真实生成 .pot，`_parse_file` 条目（上下文/复数/注释）入产物，禁用时无回调无条目（`_customize_strings` 止于嵌套数组参数，GDScript 孪生对照）；`verify-editor-import-presets`（P5-183）导入面板应用 Kotlin 预设，按文件隔离选项；P5-187 `_customize_strings` 经类型化 Array[PackedStringArray] 修改模板；`verify-editor-scene-importer`（P5-188/192/193：Kotlin 场景格式导入器经只读选项深拷贝真实导入与重导入，坏形状整体拒绝，GDScript 孪生核准引擎选项语义）；`verify-editor-converter`（P5-189）Inspector 资源菜单经 Kotlin 转换资源，禁用后无回调；`verify-editor-post-import`（P5-197）真实 .escn 导入经 Kotlin 后处理插件改写保存的场景、随 .import 选项变化；`verify-editor-post-import-script`（P5-198）`import_script/path` 指定的 Kotlin 后处理脚本；`verify-editor-context-menu`（P5-201）FileSystem 右键菜单经 Kotlin 提供并执行菜单项；`verify-editor-script`（P5-202）命令面板运行 Kotlin EditorScript 改动被编辑场景','【就地更正：`_process` 在编辑器内运行（P3-2b）、热重载迁移（P5-16）已完成】'),
'3.10':(F,'`syntax_probe` L；`verify-editor-gui`（KotlinItem 选择器）；`editor-tool`（`is_tool`）','【就地更正：`is_tool` 已于 P1-9、选择器 GUI 已于 P5-15 完成】'),
'3.11':(F,'`dev.py verify-editor-build`（外部编辑器 argv）；`verify-editor-opener`（P5-138 无编辑器配置：非模态提示、无系统弹窗；测试经隔离记录器）',''),
'3.12':(F,'`dev.py verify-editor-build`',''),
'4.1':(F,'`ci.py`；`p5-4-clean-clone.json`',''),
'4.2':(F,'`dev.py verify-rebuild`',''),
'4.3':(F,'`dev.py verify-failure`',''),
'4.4':(F,'`dev.py check` 部署摘要；`export-macos` UUID 比对',''),
'4.5':(F,'`dev.py verify-editor-rebuild`、`verify-editor-loop`',''),
'4.6':(F,'`dev.py verify-editor-hot-reload`（P5-16）；`reload_limit_probe`（P5-116 运行中游戏调用 reload_extension 被引擎拒绝，源工程与两种产品实测）','无 Kotlin 侧缺口：运行中游戏不做进程内换码是引擎限制，C# 自身同样只在编辑器重载（P5-305 源码裁定，判据见 SPEC）'),
'5.1':(P,'`verify-debugger-break`（P5-25 终端调试器）；`verify-editor-debug-panel`（P5-44 编辑器 Debugger 面板 GUI，红例 p5-44）；`verify-ide-debug`（LLDB）；P5-111 语句行钩子：函数体内的行断点（`verify-debugger-break` 第二段，红例 p5-111）；P5-127 无花括号体与 when 分支体（`kotlin.run` 包裹，红绿证明语义不变）；P5-161 `for`/`while` 作无花括号体（循环自身的 break/continue 仍归该循环，红例 p5-161）；P5-147 跨行的无花括号体（括号在首行打开、后续行闭合，整条语句包进 `kotlin.run`，红例 p5-147）','`if`/`when`/`try`/`do` 作无花括号体（包裹 `if` 会改变下一行 `else` 的归属）、尚未覆盖任意 when 条件、一般续行与有歧义的无花括号体；内置编辑器断点槽与完整 Kotlin 编译器级位置映射另验收'),
'5.2':(P,'`verify-debugger-break`（P5-111 step 逐语句行：入口→:17→:18→GDScript lambda→kotlin_inner；next 跨过含调用的行落到 :19）；`verify-ide-debug`；P5-127 无花括号体与 when 分支体；`verify-editor-debug-panel`（P5-130 面板 Step Over 按钮逐行）；P5-147 跨行无花括号体上 `next` 越过整条两行语句','不可安插钩子的行（同 5.1）不计为单步落点'),
'5.3':(F,'`desktop:debugger_probe`；产物同场',''),
'5.4':(P,'`desktop:debugger_probe` B/C；`verify-debugger-break`（P5-112 函数体局部变量 `inner` 在帧 Locals 中）；P5-113 复合表达式经引擎 Expression（只读调用）；P5-119 解构/循环变量/lambda 参数；P5-125 隐式 `it`（函数体引用时）；P5-140 无初值声明的局部（同一块内首次赋值后列出，红例 p5-140）；P5-148 在 if/else if/else 每个分支都赋值的无初值局部于该链之后列出（无 else 的仍不列，红例 p5-148）；P5-152 带显式 else 的 when 每个分支都赋值的无初值局部（无 else 的 when 不列，红例 p5-152）；`verify-macos-app`（P5-126 Debug 导出产品内断点/next/局部/表达式，行号来自编译进库的钩子）','委托局部只显示占位值，保留 getter 惰性、只在部分分支或无 else 的 when 分支内赋值的无初值局部、未引用的隐式 `it` 不列'),
'5.5':(F,'`debugger_probe` B（P5-24 嵌套；P5-43 公有标量、P5-66 private/protected、P5-67 对象/容器/数学字段，红例 p5-43/p5-66/p5-67）；`verify-editor-gui` go to method；`verify-debugger-break`（P5-114 动态读取无静态类型字段，`lateinit` 不列，修复读取未赋值 lateinit 的崩溃）；P5-115 `by lazy` 字段经 `DebugLazy.peek` 显示而不初始化',''),
'5.6':(F,'`desktop:debugger_probe`；产物同场',''),
'5.7':(P,'`desktop:debugger_probe`（机器侧）；`verify-editor-debug-panel`（P5-44 面板 GUI；P5-52 Errors 页；P5-65 构造器/闭包抛出，红例 p5-52/p5-65）','官方引擎只取首个有栈语言。可选补丁在 Errors 树中显示各语言帧，跨语言交错顺序仍未知'),
'6.1':(F,'`desktop:refcount_probe` 等',''),
'6.2':(F,'`desktop:stress_probe`',''),
'6.3':(F,'`desktop:closure_probe`、`callable_probe`',''),
'6.4':(F,'`desktop:fault_probe`',''),
'6.5':(F,'`desktop:threaded_load`',''),
'6.6':(F,'`desktop:thread_ref` T-b..T-f（P5-19 并发＋变异红例）',''),
'6.7':(F,'`desktop:thread_signal_probe`（P5-6）',''),
'6.8':(F,'`stress_probe`（桌面＋P5-33 Debug/Release 产物内）',''),
'6.9':(F,'`desktop:leak_probe`、`leaked-loader`、`leaked-saver`',''),
'6.10':(F,'每场打印 `abi witness … real_t=float`；`parity/abi_precision.py`（P5-143：自建 `cafc17a19` precision=double 编辑器载入标准精度库，见证 `real_t=double` 后拒绝注册、不崩、exit 0；同源 precision=single 与官方引擎作正对照）','自建引擎未带 ANGLE/AccessKit 驱动（依赖未装，无头不涉及）'),
'6.11':(F,'`member_probe` M、`export_probe` f、`bind_probe`（P5-20；P5-50 发射中途被打断 E/F，修发射者被失败监听者拖垮，红例 p5-50）',''),
'6.12':(F,'`desktop:api_probe`（`slot_alloc == slot_destroyed`）',''),
'6.13':(F,'`desktop:export_probe`',''),
'6.14':(F,'`desktop:export_probe`；`verify-generator`',''),
'6.15':(F,'`verify-generator` C 组；`c3-*` 红绿；`verify-editor-gui`＋`editor-gui-run`（P5-108：拥有型容器 `looks: List<LabelSettings?>` 在 Inspector 行编辑——空槽、行选择器新建资源——运行时持有、Kotlin 清空后释放，经同一所有权规则）',''),
'6.16':(F,'`export-macos-release` 产物内（P0-5）',''),
'6.17':(F,'`leaked-loader`/`leaked-saver`（P2-12/P5-7）；`leaked-script`（P5-74：KotlinScript 与脚本实例遗留到退出，残留逐项钉住，exit 0）',''),
'7.1':(P,'`dev.py export-macos`（产物内 23 场）；`dev.py verify-macos-app`（P5-110 LaunchServices 启动两种 .app 到真实窗口，经 Input 入口点击/拖放 Kotlin 控件，自存帧）','OS 级指针事件需本机“发送事件”权限（实测未授予，须用户决定）'),
'7.2':(O,'历史记录保留',''),'7.3':(O,'历史记录保留',''),'7.4':(O,'历史记录保留',''),'7.5':(O,'历史记录保留',''),
'7.6':(F,'`dev.py export-macos-release`',''),
'7.7':(F,'`dev.py export-macos{,-release}`（PCK 内无 `.kt`）',''),
'7.8':(F,'`dev.py symbolicate`（两变体）',''),
'7.9':(F,'`macos-export.json` 无头启动秒数与包体；`demo-product.json` 窗口化首帧 485 ms（P5-38）',''),
'7.10':(O,'历史记录保留',''),
'8.1':(F,'本文件＋`CSHARP_PARITY_MATRIX.md`＋README','【就地更正：矩阵化缺口清单即本文件】'),
'8.2':(F,'`demo.py check`（Kotlin Dodge，P5-3）','【就地更正：示例游戏已于 P5-3 完成】'),
'8.3':(F,'`get_godot_version2` 校验；`tools.lock.json`',''),
'8.4':(F,'`ci.py` 干净副本（`p5-4-clean-clone.json`）','【就地更正：P5-4 已完成】'),
'8.5':(P,'`ci.py` 本地全绿；`.github/workflows/ci.yml`','待核对对应远端提交的 GitHub Actions 与产物'),
'8.6':(F,'`release.py pack/verify`（`p5-4-release-verify.json`）','【就地更正：P5-4 已完成】'),
}
for row, evidence in {
    '1.3': 'Camera2D 和 OmniLight3D 索引属性与 GDScript 逐值比对',
    '1.2': '类型化索引属性与实际 owner 清理见 p5-api-indexed.log。P5-225 增补八个编辑器包装类及 Array[PackedXArray] 调用。api-probe.log 双通道对照三种 Packed 元素，editor-tool.log 核对 Inspector 和 Command Palette 实例。P5-226 覆盖清单中的全部 84 个编辑器类，另实测 Array[Array] 网格及 Ogg 数据。P5-227 实测 GraphEdit 和 DPITexture 的类型化 Dictionary，以及 ArrayMesh、ImporterMesh 和 RenderingServer 的 LOD 字典。ImporterMesh 也通过公开入口读取 Kotlin Mesh 的 LOD 虚方法。P5-228 实测信号 Tween、GraphEdit 类型化连线与六种 Packed 脚本桥接。P5-229 增加 Node 静态诊断和编辑器单例访问。P5-230 补齐 Object 动态访问与 Callable 默认参数。P5-231 补齐 80 处 StringName、RID 与 Variant 默认实参',
    '1.15': '真实 Control 约束调用触发 Kotlin _get_maximum_size。P5-227 验证 AStar 代价与过滤、GraphEdit 路径、Multiplayer 数据包与 peer ID 虚方法。P5-228 通过 AnimationTree 和 XRInterface 公开入口核对打包参数与虚返回。P5-229 实测 PackedScene 本地 Resource 虚方法及 RID 释放。P5-230 验证多人联机轮询、RPC、配置和 peer 释放。P5-231 实测 Kotlin 图片加载器注册、真实解码及注销。P5-232 验证类型化枚举和位标志虚方法、64 位值与元数据。P5-233 验证枚举命名默认值和可空标量。P5-234 验证枚举 List 和 Dictionary、标量导出及资源持久化。P5-235 实测枚举集合导出和可空方法容器。P5-236 实测非空默认值、回退、编辑器占位与资源重载。P5-237 实测标量和数学集合的字面量默认值与回读。P5-238 实测无符号与 StringName 集合的非空默认值和场景回读。P5-239 实测标量位标志命名常量组合及资源回读。P5-241 实测位标志列表和字典组合、回退与保存重载。P5-242 实测命名组合用作方法默认值，保留显式 NIL。P5-243 实测方法容器的可空枚举及位标志元素和错型拒绝。P5-244 实测整数键枚举／位标志方法字典和清理。P5-245 实测整数键方法字典可空值与键存在性。P5-246 实测整数键枚举及位标志的存储导出、回退和持久化。P5-247 实测可空枚举值与键存在性。P5-248 实测字符串键可空枚举字典存储导出。P5-249 实测可空枚举与位标志列表存储导出。P5-250 实测可空 Long 集合的方法与存储导出。P5-251 实测可空 Double 列表和字符串键字典。P5-252 实测整数键可空 Double 字典。P5-253 实测可空布尔列表及字典。P5-254 实测可空文本列表及字典。P5-255 实测可空 StringName 列表及字典。P5-256 实测可空 Int 集合与越界拒绝 P5-257 实测可空 Byte、Short 的列表、两类键字典、溢出拒绝和存储。 P5-258 实测可空 UByte、UShort、UInt 的列表、两类键字典、溢出拒绝和存储。 P5-259 实测可空 NodePath 的列表、两类键字典、错型拒绝和存储。 P5-260 实测可空 Vector2 的列表、两类键字典、错型拒绝和存储。 P5-261 实测可空 Vector2i 的列表、两类键字典、错型拒绝和存储。',
    '3.9': 'P5-206/208 及新版菜单实跑见 editor-syntax-highlighting.log、editor-filesystem-tooltip.log、editor-context-menu.log。P5-219 可选补丁实测无头 CPU 预览。新 Kotlin 代理实测工作线程、空闲调度、重载及所有权，见 kotlin-resource-preview.json。P5-220 原生 VCS 适配器只读状态见 p5-220-vcs.json。P5-221 自定义数据 PCK 见 p5-221-custom-export-platform.json。独立 Apple Silicon 应用和工具菜单见 custom-standalone-app.json。P5-225 在公开 VCS 入口实测未保存缓冲区差异，见 vcs-buffer-diff.json。P5-226 真实 ScriptEditor 缓冲区经 Tools 菜单显示 Git 底部面板，见 p5-226-vcs-buffer-panel.log。P5-228 实测授权裸仓库 Push、Fetch 及同树 Pull，见 p5-228-vcs.json。P5-229 增补认证 HTTPS 与异树切换，见 p5-229-vcs.json。P5-230 增补 SSH、只读 Git daemon 与异树快进 Pull，见 p5-230-vcs-protocols.json。P5-231 实测授权分叉合并，见 p5-231-vcs.json。P5-232 实测逐文件冲突解决与过期拒绝，见 p5-232-vcs.json。P5-233 实测合并评审面板，见 p5-233-vcs.json。P5-234 实测原生工具栏和结构冲突，见 p5-234-vcs.json。P5-235 实测交叉历史多合并基和二进制冲突，见 p5-235-vcs.json。P5-236 实测重叠结构布局、原生面板及冲突拒绝。P5-237 实测共享暂存记录的文件／目录与被移位修改／删除冲突。P5-238 实测共用暂存记录的被移位重命名冲突。P5-239 实测多合并基下的重叠重命名布局与祖先不一致拒绝。P5-240 实测十六个实际合并基和十七个合并基的安全拒绝，以及编辑器 GridMap 选择与状态恢复。P5-241 实测 IPv6 Git daemon 的授权 Fetch、同树 Pull 及安全拒绝。P5-242 实测 IPv6 HTTPS／SSH 的授权 Push、Fetch、同树 Pull 和拒绝路径。P5-243 实测授权 IPv4／IPv6 CONNECT 代理及证书拒绝。P5-244 实测三十二个实际合并基及三十三个拒绝。P5-245 实测 HTTPS CONNECT 代理及双层证书检查。P5-246 实测 Basic 代理鉴权和凭据助手隔离。P5-247 实测 Digest SHA-256 代理挑战和模式拒绝。P5-248 实测 IPv4／IPv6 回环 SOCKS5h 转发及源站证书拒绝。P5-249 实测两种地址的回环 SOCKS5 Fetch 与同树 Pull。P5-250 实测六十四个实际合并基与六十五个的拒绝。P5-251 实测私有 Unix 套接字 SOCKS5／SOCKS5h。P5-252 实测私有套接字账号密码认证。P5-253 实测 128 个合并基共享两棵树与独立上限。P5-254 实测接口标识限定的直连 IPv6 HTTPS。P5-255 实测接口标识限定的 SSH 和 Git daemon。P5-256 实测带接口标识的 TLS CONNECT 代理 P5-257 实测带接口标识的 TLS 代理 Basic 和 Digest 鉴权。 P5-258 实测 IPv4／IPv6 回环 TCP SOCKS5h 鉴权取回及 SOCKS5 鉴权同树快进。 P5-259 实测带接口标识的匿名 IPv6 SOCKS5 和 SOCKS5h 取回。 P5-260 实测显式仓库授权下的 256 合并基冲突预览、拒绝和应用。 P5-261 实测含空格的规范文件远端推送、取回和同树快进。 P5-262 实测百分号、井号及问号的文件远端推送、取回和同树快进。 P5-263 实测含 Unicode 的本机文件远端推送、取回和同树快进。 P5-264 实测带标点的标准文件 URL 推送、取回和同树快进。 P5-265 实测授权后的未跟踪文件及文本差异预览。P5-266 实测独立授权暂存、撤回及原生丢弃拒绝。P5-267 实测新文件暂存遵守 Git 可执行位跟踪和换行规则。P5-268 实测标准编码的 Unicode 空格文件远端。P5-269 实测 intent-to-add 的原生丢弃拒绝、暂存及撤回。P5-270 实测标准编码制表符的本机文件远端。P5-271 实测标准编码换行符的本机文件远端。P5-272 实测折叠目录内精确单文件的预览、暂存与撤回。P5-273 实测有界多文件预览、去重和超限拒绝。',
    '5.1': 'P5-207 结构化控制流的断点与 10 个有序落点。P5-225 另测 15 个条件与分支落点，见 debugger-break-conditions.log。P5-226 使用编译器 IR 验证 13 个续行停点，见 p5-226-debugger-continuations.log。P5-227 再测内联 lambda、短路及展开实参，见 p5-227-debugger-inline.log。P5-228 实测跨行绑定引用与 SAM，见 p5-228-debugger-callable.log。P5-229 实测显式转换和类型检查，见 p5-229-debugger-type.log。P5-230 验证解构、模板与索引复合赋值，见 p5-230-debugger-synthetic.log。P5-231 实测其他索引更新和分行 Elvis，见 p5-231-debugger-lowered-updates.log。P5-232 实测短路左操作数和分行选择器，见 p5-232-debugger-split-operators.log。P5-233 实测行尾操作符和块注释，见 p5-233-debugger-trailing-operators.log。P5-234 实测无花括号一元及分组分支，见 p5-234-debugger-unbraced-operators.log。P5-235 实测无花括号循环和分组循环体，见 p5-235-debugger-unbraced-loops.log。P5-236 实测跨行循环条件和解构循环体的九次停点。P5-237 实测跨行 for 区间与自定义迭代表达式在求值前停一次。P5-238 实测两个跨行异常操作数求值前停点。P5-239 实测两个跨行 return 构造器求值前停点',
    '5.2': 'P5-207 结构化控制流的 Step/Next。P5-225 断点验证受限续行、短路和嵌套 if/else。P5-226 Next 穿过参数续行并保留求值顺序',
    '5.4': 'P5-207 catch 局部以类型摘要显示。委托局部显示占位值，getter 副作用负例通过。P5-226 续行用最近一次语句的局部快照。P5-240 在匹配的函数帧刷新已初始化的可变标量，实测内联调用后续行读取更新值。P5-241 验证花括号作用域、遮蔽及恢复外层绑定。P5-242 验证延迟初始化变量在证明赋值后刷新，赋值前隐藏。P5-243 实测标准库 run 直接内联闭包捕获和本地标量刷新。P5-244 实测 let、also、apply、with 与遮蔽参数。P5-245 实测同文件自定义直接内联与 crossinline 对照。P5-246 实测同模块跨脚本文件内联和运算对照。P5-247 实测两个分支各直接调用闭包一次时的续行局部值。P5-248 实测穷尽嵌套分支内联后的续行局部值。P5-249 实测纯布尔短路条件的四条路径。P5-250 实测 Long 主体常量分支及 else。P5-251 实测 Int 和 Char 分组常量标签及 else。P5-252 实测字面量闭区间 LongRange。P5-253 实测 Int、Char、Long 字面量开闭区间。P5-254 实测直接读取参数的区间端点。P5-255 实测具体类的 is 和 !is 续行。P5-256 实测内置整数计算区间端点 P5-257 实测具体可空 reified 类型实参的四条续行路径。 P5-258 实测内置整数乘法范围端点的十个续行停点。 P5-259 实测非零字面量除数的范围端点续行停点和动态除数回退。 P5-260 实测整数按位运算范围端点的十二个续行停点。 P5-261 实测整数位移范围端点和有副作用参数的语句快照。 P5-262 实测整数窄化及扩宽范围端点与有副作用接收者的快照。 P5-263 实测整数关系比较条件的续行停点与短路顺序。 P5-264 实测内置整数相等条件及自定义 equals 的续行快照。 P5-265 实测内置 Boolean 和 Char 相等条件续行停点。P5-266 实测可空内置基本类型与字面 null 比较的续行局部值。P5-267 实测纯 Int 和 Long 计算型 when 主体的续行局部值。P5-268 实测同宽度纯 Int 和 Long 计算型 when 标签的续行局部值。P5-269 实测已解析泛型 reified 类型测试的续行局部值。P5-270 实测混合 Int 和 Long 加减乘法范围端点的续行局部值。P5-271 实测非零字面除数的混合整数除法和取余范围端点。P5-272 实测计算型 Char 范围端点的续行局部值。P5-273 实测 Char 计算型 when 主体及标签。',
    '5.7': 'P5-207 在同一引擎日志捕获 Kotlin 和 GDScript 两种栈。P5-222 用无头分析器验证主线程 Kotlin 帧样本、累计样本、嵌套 self 时间和启停复位',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.15': 'P5-274 通过 GLTFDocument 实际生成场景触发 Kotlin 节点导入虚回调，验证分离 JSON 快照、拒绝和注销，见 p5-274-gltf-runtime.log。',
    '3.9': 'P5-274 验证独立仓库根授权下 512 个合并基的冲突预览与应用，并拒绝 513 个合并基和 65 棵不同树，见 p5-274-vcs.json。',
    '5.1': 'P5-274 实测计算型 Boolean when 主体及标签的 21 个有序停点。',
    '5.4': 'P5-274 实测十四次局部值刷新及七次含副作用标签的语句快照，见 p5-274-debugger-computed-boolean-cases-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.15': 'P5-275 实测 glTF 解析节点扩展 JSON、实际生成节点的变换、拒绝和注销，见 p5-275-gltf-parse-runtime.log。',
    '3.9': 'P5-275 实测 macOS 回环接口 SOCKS5 和 SOCKS5h 的独立用户名密码助手、TLS 核验及拒绝边界，见 p5-275-vcs-advanced.json。',
    '5.1': 'P5-275 实测无主体分支类型测试的 21 个停点。',
    '5.4': 'P5-275 验证十四次局部值刷新和七次不透明操作数的语句快照，见 p5-275-debugger-subjectless-type-guard-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.15': 'P5-276 实测 glTF 纹理解析回调、源图像索引及实际像素，见 p5-276-gltf-texture-runtime.log。',
    '3.9': 'P5-276 验证含 Unicode 行和段落分隔符的规范 file URL，见 p5-276-vcs-file-remotes.json。',
    '5.1': 'P5-276 实测急切求值 Boolean 分支的 21 个停点。',
    '5.4': 'P5-276 实测内置 Boolean and、or、xor 两端求值及局部快照，见 p5-276-debugger-eager-boolean-guard-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

status, previous, gap = rows['3.9']
rows['3.9'] = status, f'{previous}。P5-277 实测指定目录的有界 Git 预览及原生丢弃拒绝，见 p5-277-vcs-file-remotes.json。', gap

for row, evidence in {
    '1.15': 'P5-277 通过 AudioStreamPlayer 实测 Kotlin 参数列表虚回调、默认值、编辑和移除，见 p5-277-audio-parameters-runtime.log。',
    '5.1': 'P5-277 实测 Char 关系比较条件的 21 个停点。',
    '5.4': 'P5-277 验证 Char 条件中十四次局部值刷新和七次语句快照，见 p5-277-debugger-char-relation-guard-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-278 实测可写 List<Long?> 无损 Inspector 编辑、撤销重做及保存，见 p5-278-int64-inspector.log。',
    '3.9': 'P5-278 实测含制表符的 Git 冲突预览、面板显示及应用，见 p5-278-vcs.json。',
    '5.1': 'P5-278 实测 Char 转换用于范围端点和分支的 21 个停点。',
    '5.4': 'P5-278 验证 Char 转换条件中十四次局部值刷新和七次语句快照，见 p5-278-debugger-char-conversion-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

status, previous, gap = rows['3.9']
rows['3.9'] = status, f'{previous}。P5-279 实测审查面板 CRLF 手工编辑、字节预算及混合换行整侧选择，见 p5-279-vcs.json。', gap

for row, evidence in {
    '3.4': 'P5-279 实测 Map<String, Long?> 无损 Inspector 编辑及持久化，见 p5-279-int64-inspector.log。',
    '5.1': 'P5-279 实测浮点比较分支的 21 个停点。',
    '5.4': 'P5-279 验证浮点比较分支的十四次局部值刷新和七次语句快照，见 p5-279-debugger-floating-guard-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

status, previous, gap = rows['3.9']
rows['3.9'] = status, f'{previous}。P5-280 实测回环 HTTP CONNECT Digest 鉴权及独立 HTTPS 源站校验，见 p5-280-vcs-advanced.json。', gap

for row, evidence in {
    '3.4': 'P5-280 实测 Int64 键可空 Int64 字典的无损编辑、撤销、重做及保存，见 p5-280-int64-inspector.log。',
    '5.1': 'P5-280 实测浮点 when 主体和标签的 21 个停点。',
    '5.4': 'P5-280 实测十四次浮点 when 局部值刷新和七次语句快照，见 p5-280-debugger-floating-subject-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

status, previous, gap = rows['3.9']
rows['3.9'] = status, f'{previous}。P5-281 实测有界嵌套目录 Git 预览、深度与扫描预算，见 p5-281-vcs-file-remotes.json。', gap

for row, evidence in {
    '3.4': 'P5-281 实测可空 Int64 二维列表无损编辑、撤销重做及持久化，见 p5-281-int64-inspector.log。',
    '5.1': 'P5-281 实测同宽浮点算术条件的 21 个停点。',
    '5.4': 'P5-281 验证十四次浮点算术局部值刷新及七次语句快照，见 p5-281-debugger-floating-arithmetic-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-282 实测生成枚举和位标志可空列表无损编辑与持久化，见 p5-282-enum-inspector.log。',
    '3.9': 'P5-282 实测 Git 历史面板的纯重命名和带编辑重命名，见 p5-282-vcs-file-remotes.json。',
    '5.1': 'P5-282 实测浮点宽度转换与混合精度比较的 21 个停点。',
    '5.4': 'P5-282 验证十四次转换后的局部值刷新及七次语句快照，见 p5-282-debugger-floating-conversion-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-283 实测字符串键的可空枚举和位标志字典无损编辑，见 p5-283-enum-inspector.log。',
    '3.9': 'P5-283 实测 Git 历史面板的二进制、纯模式及空文件记录，见 p5-283-vcs-file-remotes.json。',
    '5.1': 'P5-283 实测 Float 和 Double 转 Int 或 Long 的 21 个停点。',
    '5.4': 'P5-283 验证十四次转换后的局部值刷新及七次语句快照，见 p5-283-debugger-floating-integer-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-284 实测 Int64 键可空枚举和位标志字典无损编辑，见 p5-284-enum-inspector.log。',
    '3.9': 'P5-284 实测 Git 历史中删除文件的原路径，见 p5-284-vcs-file-remotes.json。',
    '5.1': 'P5-284 实测 Int 和 Long 转 Float 或 Double 的 21 个停点。',
    '5.4': 'P5-284 验证十四次转换后的局部值刷新及七次语句快照，见 p5-284-debugger-integer-floating-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-285 实测可空生成枚举及位标志二维列表无损编辑，见 p5-285-enum-inspector.log。',
    '3.9': 'P5-285 实测 Git 历史中的复制来源和文本差异，见 p5-285-vcs-file-remotes.json。',
    '5.1': 'P5-285 实测有界整数窄化与符号扩展的 21 个停点。',
    '5.4': 'P5-285 验证十四次转换后的局部值刷新及七次语句快照，见 p5-285-debugger-narrow-integer-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-286 实测可空 Boolean 和 String 二维列表编辑，见 p5-286-value-rows-inspector.log。',
    '3.9': 'P5-286 实测纵向制表符和换页符文件远端的规范编码，见 p5-286-vcs-file-remotes.json。',
    '5.1': 'P5-286 实测 Byte 和 Short 转 Float 或 Double 的 21 个停点。',
    '5.4': 'P5-286 验证十四次转换后的局部值刷新及七次语句快照，见 p5-286-debugger-small-floating-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.3': 'P5-287 实测 String 或 Int64 键可空枚举行字典的方法与存储，见 p5-287-enum-row-maps-runtime.log。',
    '3.9': 'P5-287 实测非 NUL ASCII 控制字符文件远端，见 p5-287-vcs-file-remotes.json。',
    '5.1': 'P5-287 实测按位或证明非零的动态除数及 28 个停点。',
    '5.4': 'P5-287 验证十四次局部值刷新及十四次回退，见 p5-287-debugger-masked-divisor-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.3': 'P5-288 实测非空 Boolean 二维列表及 String 压缩行存储，见 p5-288-nonnull-rows-runtime.log。',
    '3.9': 'P5-288 实测 C1 控制字符文件远端及十八个路径用例，见 p5-288-vcs-file-remotes.json。',
    '5.1': 'P5-288 实测无符号右移后加一的非零除数及 28 个停点。',
    '5.4': 'P5-288 验证十四次局部值刷新及十四次回退，见 p5-288-debugger-shift-divisor-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-289 实测非空 Boolean 和 String 二维列表编辑，见 p5-289-nonnull-rows-inspector.log。',
    '3.9': 'P5-289 实测 C1 路径的冲突解决、目录重命名和面板，见 p5-289-vcs.json。',
    '5.1': 'P5-289 实测按位与非全一掩码后加一的非零除数及 28 个停点。',
    '5.4': 'P5-289 验证十四次局部值刷新及十四次回退，见 p5-289-debugger-and-divisor-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-290 实测可空 Int64 行字典的无损编辑，见 p5-290-exact-row-maps-inspector.log。',
    '3.9': 'P5-290 实测除 LF 和 CR 外的非 NUL ASCII 控制字符冲突路径，见 p5-290-vcs-conflict-paths.json。',
    '5.1': 'P5-290 实测布尔条件选择纯 Int 区间端点和 Char 值的 28 个停点。',
    '5.4': 'P5-290 验证十四次局部值刷新及十四次回退，见 p5-290-debugger-conditional-value-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-291 实测可空生成枚举行字典编辑，见 p5-291-exact-enum-row-maps-inspector.log。',
    '3.9': 'P5-291 实测子模块指针历史面板的新增、更新和删除，见 p5-291-vcs-gitlinks.json。',
    '5.1': 'P5-291 实测短路布尔选择器驱动条件值的 28 个停点。',
    '5.4': 'P5-291 验证十四次局部值刷新及十四次回退，见 p5-291-debugger-short-circuit-value-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '3.4': 'P5-292 实测非空 Int64 二维列表及行字典编辑，见 p5-292-nonnull-int64-rows-inspector.log。',
    '3.9': 'P5-292 实测末尾换行历史差异，见 p5-292-vcs-eof.json。',
    '5.1': 'P5-292 实测纯无主体 when 值的 28 个停点。',
    '5.4': 'P5-292 验证十四次局部值刷新及十四次回退，见 p5-292-debugger-subjectless-value-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '1.3': 'P5-293 实测非空生成枚举行容器桥接，见 p5-293-nonnull-enum-rows-runtime.log。',
    '3.4': 'P5-293 实测非空生成枚举行容器无损编辑，见 p5-293-nonnull-enum-rows-inspector.log。',
    '3.9': 'P5-293 实测 3000 行缓冲区的局部差异，见 p5-293-vcs-large-buffer.json。',
    '5.1': 'P5-293 实测内置比较选择条件值的 28 个停点。',
    '5.4': 'P5-293 验证十四次局部值刷新及十四次回退，见 p5-293-debugger-comparison-value-locals.log。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-294's four sentences were written straight into MACOS_SIGNOFF.md, so regenerating dropped them. They live here now.
for row, evidence in {
    '1.3': 'P5-294 实测 String、Int64 键的可空和非空布尔行字典，覆盖调用、保存回读和拒绝。',
    '3.9': 'P5-294 实测 3000 行未保存缓冲区的稀疏差异与超预算拒绝。',
    '5.1': 'P5-294 核对纯内置布尔守卫的 21 个续行停点。',
    '5.4': 'P5-294 刷新纯内置布尔守卫的局部值，保留含副作用急切操作数的执行顺序。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

for row, evidence in {
    '2.5': 'P5-305 源码裁定（未新增运行）：引擎按名键控（`core/object/script_language.cpp:122-136`）、C# 首条匹配即返回（`modules/mono/csharp_script.cpp:2741-2762`）、Kotlin `lookup` 同形并另计 `arity_ambiguous`（`KotlinScriptMethods.kt:380-396`、`KotlinScript.kt:1772`），本行由部分改判为完整。',
    '4.6': 'P5-305 源码裁定（未新增运行）：扩展重载只在编辑器进程开启（`core/extension/gdextension_manager.cpp:161-169`、`main/main.cpp:2210-2213`、`core/config/engine.h:189-190` 对 `:177-178`），C# 自身另有编辑器门禁（`modules/mono/csharp_script.cpp:625`、`:631-635`、`:580`），本行由部分改判为完整。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-312 — the hand-written Node2D wrapper bypassed CanvasItem, so 51 classes could not see its 108 generated
# members. Both rows stay 部分: the 372 RefCounted property-syntax refusals are untouched by this batch.
for row, evidence in {
    '1.2': 'P5-312 手写 `Node2D` 改继承 `CanvasItem`，51 个类（Node2D 自身＋50 个后代）恢复可见 CanvasItem 的 108 条已生成成员；X19 五条判据行在 `Marker2D` 上双通道实测（标量与枚举、绘制材质与 shader 参数写读清、变换 36 值、8 条调用、32 条 `draw_*` 经真实 `_draw`），GDScript 对同一只对象独立核对，`visible` 改由生成成员提供，手写 witness 三元组 45 → 43。',
    '1.3': 'P5-312 同上：`CanvasItem.material` 仍因 RefCounted 所有权跳过属性语法（经访问器读写已实测），本批未改属性拒绝面（3888 生成／382 跳过逐字未变）。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-301 — the 372 RefCounted properties the ambient owner unlocked. Both rows stay 部分: the 1114 virtuals and the
# 11 ungenerated classes are untouched, and 4 property refusals remain (2 Callable, 2 read-only unknown Object).
for row, evidence in {
    '1.2': 'P5-301 给 RefCounted 属性读一个可证明的所有权入口：属性读就是返回值，getter 的 Variant 是引擎交给本侧的唯一引用，故新增 `ScriptOwner` 环境所有者，读经 `EngineCall.ownedRef`／`ownedRefList` 为当前脚本实例取租约（**372** 条＝344 标量＋28 列表），属性面 **3888 → 4260 生成／382 → 10 跳过**（6 条已在手写包装、2 条 `Callable`、2 条只读且类未知的 `Object`）。X20 在 **9** 条属性上双通道实测（`CollisionShape2D.shape`、`Sprite2D.texture`、`Label.label_settings`、`CanvasItem.material` 经 `Sprite2D`、`MeshInstance3D.mesh`、`Path2D.curve`、`Line2D.gradient`、`Node.multiplayer` 只读、`Shortcut.events`），GDScript 对同一只对象独立核对，租约在属性清空后仍存活、随脚本实例销毁而归还，构造期读按名拒绝；另补**错型整次拒绝**（死包装经属性语法写入，拒绝文本钉住 `NodeAccess.callGenerated` 的参数守卫，`api_call_refused` 恰 +1、`boundary=0`、原值不变）与**存盘重载**（`CircleShape2D` radius 2.5 经属性写入 → `PackedScene.pack`／`ResourceSaver.save` → `CACHE_MODE_IGNORE` 重载出另一只对象 → 属性读回 `circle=true radius=2.5 owns=true`，GDScript 独立核对）。X21 补齐 **9** 处非普通调用的用户代码边界（调用通道与闭包通道的属性 reconcile、`instance_state` 的 call 与 ptrcall 两条），逐个点名并各配改错 owner 的负例。`verify-coverage` **37** 条变异负例逐条 caught（accessor-type 6、accessor-method 7、refcounted-property 8、owner-mount 11，另 5 条报告级负例各用自己的名字：`edited-source`／`inflated-total`／`dropped-member`／`malformed`／`unlisted-member`）；与 `logs/qoder-parity/p5312-coverage-after.json` 逐条对账 **21107** 键两侧相等、0 丢失／0 新增、372 条 `skipped → generated`、`kotlin` 变化 384＝372 属性＋12 条 OpenXR 方法拼写（取访问器类型后获得 owner 形参与具体元素类型）。改前编译红 **42** 条去重 `e:` 行＝39 `Unresolved reference`＋3 `Cannot infer type`，其中 34 条直接落在这 9 条属性上；改前断言红 `failures=5` 全为 X20、0 条 `SCRIPT ERROR`（`logs/qoder-parity/p5301-refcounted-red.log`、`p5301-x20-mutation-red.log`）。',
    '1.3': 'P5-301 同上：`Sprite2D.texture`、`MeshInstance3D.mesh`、`CanvasItem.material` 等 RefCounted 属性现在有属性语法（此前只能经访问器），X20 九条双通道实测含错型整次拒绝与存盘重载；剩余 **4** 条属性拒绝（`MultiplayerSpawner.spawn_function`、`SceneMultiplayer.auth_callback` 为 `Callable`，`PhysicsIntersectRayResult2D.collider`、`PhysicsIntersectRayResult3D.collider` 为只读且类未知）留给 P5-302。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-302 — the last four ownership refusals (2 Callable, 2 read-only unknown Object). Both rows stay 部分: the 1114
# virtuals and the 11 ungenerated classes are untouched; the 6 remaining property refusals are all hand-written wrappers.
for row, evidence in {
    '1.2': 'P5-302 关闭最后 4 条所有权拒绝：2 条 `Callable`（`MultiplayerSpawner.spawn_function`、`SceneMultiplayer.auth_callback`）读经 `EngineCall.heldCallable` 取保留副本（与 `retainFor` 同一 `CallableBridge.hold`），2 条只读且类未知的 `Object`（`PhysicsIntersectRayResult2D.collider`、`PhysicsIntersectRayResult3D.collider`）读经 `EngineCall.ownedObject`（RefCounted 取票据、节点按 id 借用），均挂 `ScriptOwner` 环境所有者；属性面 **4260 → 4264 生成／10 → 6 跳过**（剩 6 条均已在手写包装），方法面 **15700／1137／0** 与 `handWrittenHashesChecked` 43 逐字未动。X22 双通道实测：Callable 属性读→调用所设 lambda→引擎侧替换后旧副本仍调旧 lambda／新读调新 lambda→目标释放后 `isValid()` false→`release()` 先真后假→空值答 null（`API_CALLABLE_PROPERTY` 八阶段全 true）；collider 2D/3D 各经真实射线命中（`collider=true` 右类 StaticBody2D/3D）与未命中（NIL），错型整次拒绝按名钉住（`refused=true named=true`）、`boundary=0`。`verify-coverage` **44** 条变异负例逐条 caught（accessor-type 6、accessor-method 7、refcounted-property 8、callable-object-property 7、owner-mount 11，另 5 条报告级负例），`verify-generator` **227** 拒绝＝**227** 部署产物未变。与 `logs/qoder-parity/p5301-coverage-after.json` 逐条对账 **21107** 键两侧相等、0 丢失／0 新增、**4** 条 `skipped → generated`（kotlin/reason/status 各 4、signature 0、方法拼写 0），input 摘要 `0cbfa0d2cffa47b0` 不变、generated `716bc4533cfdad6e → b27aff8497662a9d`。改前编译红 **24** 条去重 `e:` 行＝23 `Unresolved reference`＋1 `Cannot infer type`；改前断言红 `failures=5` 全为 X22、0 条 `SCRIPT ERROR`、`boundary=0`（红由断言而非崩溃判定），链尾还原源码逐字相符并复验绿。',
    '1.3': 'P5-302 同上：`PhysicsIntersectRayResult2D.collider`／`PhysicsIntersectRayResult3D.collider` 只读未知 Object 属性现在有属性语法（读经 `EngineCall.ownedObject`），X22 在 2D/3D 真实射线命中与未命中上双通道实测；属性拒绝面 10 → 6（剩 6 条均已在手写包装），1114 虚方法与 11 未生成类未动。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-303 — the one Dictionary channel property whose engine answer keys are Arrays (Translation.messages). Both rows
# keep their verdict: 1.2 stays 部分 (the 1114 virtuals and 11 ungenerated classes are untouched, the 6 property
# refusals are all hand-written wrappers), 1.11 stays 完整. The other 4 String-key Dictionary properties are unchanged.
for row, evidence in {
    '1.2': 'P5-303 给引擎答案 Array 键 Dictionary 一个**命名 opt-in** 读：35 条通道属性里 5 条 Dictionary 逐个读源码核定 **4** 条 String 键（`Image.data`／`BitMap.data`／`LightmapGIData.probe_data`／`PolygonPathFinder.data`，仍走 `readDictionary` 逐字未动）、**1** 条 Array 键（`Translation.messages`，`_get_messages` 恒以 `[msgctxt, msgid]` Array 作键、元素 StringName，`core/string/translation.cpp:60-73`）。新增 `EngineCall.arrayKeyDictionary`（`EngineCall.kt:367`）→`readArrayKeyDictionary`（`GodotContainers.kt:1671`）：值查找用引擎 `keys()` 取回的**原始键 Variant**（`Array[StringName]` 与引擎键逐类型相等——`StringLikeVariantComparator::compare` 只在顶层等价 String↔StringName、不递归进 Array，`variant.cpp:3437-3448`；`Array::recursive_equal` 逐元素 `hash_compare` 类型严格，`array.cpp:154`），Kotlin 面 Map 键经 `containerElement` 产 `List<String>`（Kotlin List 相等逐元素、与引擎类型无关）；`containerElement`／`cvalueToKotlin` 逐字未改，写路径未改（String 键照写、非 String 键整次拒绝「HashMap has no Variant spelling on this boundary」）。X23 双通道实测：多上下文同 msgid（ctx1/ctx2 共享 `shared`）、空字典、键错型整次拒绝且原值不变，GDScript 经引擎 `get_message` 对同一只对象独立核对（不直接 `messages[[String 字面量]]` 查找——引擎键是 `Array[StringName]`），`boundary=0`，Translation 是 Resource 故置 null 即释放；X16 同通道 `messages` 读由拒绝转成功（`messages=size=2 hello=bonjour bye=adieu`）。读经 `ContainerNesting.allowing` 有界（`MAX_CONTAINER_NESTING=8`、自引用越界拒绝）。属性面 **4264 生成／6 跳过**、方法面 **15700／1137／0**、`handWrittenHashesChecked` **43** 逐字未动。`verify-coverage` **44** 条变异负例逐条 caught（accessor-type 6／accessor-method 7／refcounted-property 8／callable-object-property 7／owner-mount 11＋报告级 5），`verify-generator` **227** 拒绝＝**227** 部署产物未变（28 案例／22 正例）。与 `logs/qoder-parity/p5302-coverage-after.json` 逐条对账 **21107** 键两侧相等、0 丢失／0 新增／0 变化，input `0cbfa0d2cffa47b0` 不变、generated `b27aff8497662a9d → 98f06305ff96ca3e`（唯一差异 `engine-translation.kt` 的 messages reader）。改前断言红 `failures=3`（`p5303-x23-before-red.log`）→改后绿 `failures=0`；整份回归 `CHECK_RC=0`、**85** 条 `: passed`、九类失败标记各 **0**。',
    '1.11': 'P5-303 同上：`Translation.messages` 的 Array 键 Dictionary 读经命名 opt-in（`EngineCall.arrayKeyDictionary`）双通道实测（多上下文同 msgid、空字典、键错型整次拒绝），键与值的所有权及元素映射有界（`ContainerNesting.allowing`，`MAX_CONTAINER_NESTING=8`、自引用 Array 越界拒绝、整次拒绝）；其余 4 条 String 键 Dictionary 与通用嵌套容器拒绝面逐字未动。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-304 — the two singleton-derived classes (PhysicsServer2DExtension / PhysicsServer3DExtension). 1.2 stays 部分
# (the 11 ungenerated classes and 1114 virtuals remain; this batch rules the 2 singleton-derivation classes as a named
# refusal with an untriggerability proof, not a silent drop). 1.14 stays 完整 (the singletons themselves are unchanged).
for row, evidence in {
    '1.2': 'P5-304 把单例派生 2 类（`PhysicsServer2DExtension`／`PhysicsServer3DExtension`）由泛化拒绝改为**点名拒绝＋不可触发证明**（TODO 明许的「证明当前范围不可触发并点名拒绝」一支）。自定义服务器注册→回调→注销链在无头单进程不可触发、C# 同样：活动服务器只在启动时由 `PhysicsServer2DManager::initialize_server`（`main/main.cpp:3893`，先于 `ScriptServer::init_languages` `:3902` 与任何游戏脚本）按 `physics/2d/physics_engine` 设置创建，创建回调只经 `new_server`／`new_default_server`（`servers/physics_2d/physics_server_2d_manager.cpp:142/154`）调用，二者都不向脚本绑定（`_bind_methods` 只绑 `register_server`／`set_default_server`，`:94-95`），设置 restart-if-changed（`:89`，默认 "DEFAULT"，`register_server_types.cpp:322`），引擎无 `unregister_server`／`remove_server` API。X24（`api_probe._physics_server_registration`）实测 `fired_on_register=false fired_on_default=false active_ok=true`、`boundary=0`、引擎错误行仍恰 **4**；改前红模拟回调触发证明断言非空（`API_FAIL X24`、`failures=1`、`PROBE_RC=1`，非崩溃），存储证明（重复名 `ERR_FAIL_COND(find_server_id != -1)`）见 `p5304-registration-probe.log`。生成器拒绝点 `bulkCoreClasses.add`（父类在 `apiSingletons` 即拒）逻辑未动，精确理由记入 `docs/API_SURFACE.md` 与 `docs/SPEC.md`。本批不改 Kotlin 与生成器行为（只 GDScript 探针＋文档＋拒绝理由），属性面 **4264／6**、方法面 **15700／1137／0**、`handWrittenHashesChecked` **43** 逐字未动。可继承表示（C# `<Name>Instance` 拆分，`bindings_generator.cpp:4443-4454`）连同 334 条含原生指针出参（`RayResult*` 等）的虚方法 marshalling 留待可触发环境；11 未生成类与 1114 虚方法仍是 1.2 缺口，本批只把其中单例派生 2 类裁定为引擎范围限制下的点名拒绝。',
    '1.14': 'P5-304 澄清：33 个单例本身（含 `PhysicsServer2D`／`PhysicsServer3D`）的访问与调用验收不变（仍完整）；其派生链 `PhysicsServer2DExtension`／`PhysicsServer3DExtension` 的可继承表示按引擎范围限制点名拒绝（自定义服务器回调启动期唯一、不向脚本绑定、无注销 API，无头不可触发，C# 同样），证明与裁定见 1.2 的 P5-304 条与 `docs/SPEC.md`，不影响单例本身的核销。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-306 — 14 user-script virtuals reached through the engine's own public callers (resource loader/saver + translation),
# proven via the generic script-table dispatch, not the hand-written native loaders. 1.15 stays 部分: the 1114-virtual
# denominator is untouched (zero generator/binding change), only these 14 are now driven one by one; _get_resource_uid is
# a measured editor-gated boundary, not driven in game mode.
for row, evidence in {
    '1.15': 'P5-306 经引擎自己的公开调用方实测 **14** 个用户脚本虚方法（同一通用脚本表分派，`set_script` 挂载，非手写原生加载器）：ResourceFormatLoader **7**（`_recognize_path`/`_handles_type`/`_exists`/`_get_resource_type`/`_get_recognized_extensions`/`_get_dependencies`/`_load`，经 `ResourceLoader.load`/`exists`/`get_resource_type`/`get_recognized_extensions_for_type`/`get_dependencies`，`core/io/resource_loader.cpp:285-291`/`1257-1263`/`1390`/`1354`）、ResourceFormatSaver **5**（`_recognize`/`_recognize_path`/`_get_recognized_extensions`/`_save`/`_set_uid`，经 `ResourceSaver.save`/`get_recognized_extensions`/`set_uid`，`core/io/resource_saver.cpp:113-129`/`66`/`54`）、Translation **2**（`_get_message`/`_get_plural_message`，经 `TranslationServer.translate`/`translate_plural`、`Translation.get_message`/`get_plural_message` 与 `Object.tr`，`core/string/translation.cpp:166`/`181`）。`resource_virtuals_probe` 三族各正例＋GDScript 对同一只对象双通道＋静默返回拒绝（loader `accept=false` 三个 bool 查询拒答；saver `_save` 答 `ERR_UNAVAILABLE` 引擎传播 `fail_err=2` 且文件未写、`_recognize=false` 跳过 `decline_err=15`）＋注册/注销生命周期（引用计数 +1→还原、对象 freed、translation 移除后回退源消息 `after=hello`）。`_get_resource_uid` 声明且可分派，但唯一脚本调用方 `ResourceLoader.get_resource_uid` 编辑器门禁（`resource_loader.cpp:1414-1416` 非编辑器答 `ResourceUID::get_path_id`），游戏模式实测为**有界边界**（`uid=-1`、计数 0），非分派失败。绿 `RESOURCE_VIRTUALS_RESULT failures=0`／`PROBE_CLEANUP failures=0`、`table_hits=35 table_miss=0`、`boundary=0`、`instances_alive=0`、`owned_live=0`、引擎 ERROR 行 **0**；改名负例（`_load`/`_save`/`_get_message` 改名）`failures=7` 由断言判定而非崩溃（引擎报 `Required virtual method ResourceFormatLoader::_load must be overridden`，`miss_names=_get_message:5,_save:2,_load:1`，未改名的 `_get_plural_message` 仍 `plurals=2`）。分母仍 `api-coverage.json` 的 **1114** 条虚方法跳过（本批不改生成器/绑定，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e` 逐字未动）；整份 `dev.py check --headless` `CHECK_RC=0`、`resource-virtuals-probe: passed`。证据 `logs/qoder-parity/p5306-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-307 — matrix 3.4 null-slot cell upgraded from [C#文档] to [C#实测]: a fifth shared driver (null_slot_probe) runs
# in BOTH the official 4.8-beta2 .NET reference and the Kotlin product over the engine's real property path. 3.4 stays
# 完整 (the Kotlin non-null contract is unchanged); 8.1 stays 完整 (the coverage doc is recomputed). The prior four
# drivers' identical-line count is corrected from the stale 27 to the measured 31 (lifecycle grew in P5-146/P5-151).
for row, evidence in {
    '3.4': 'P5-307 把 3.4 空槽的 C# 列由 [C#文档] 升为 **[C#实测]**：第五个共享驱动 `null_slot_probe`（`NullSlotStore.kt`／`NullSlotStore.cs`／同文件 GDScript 孪生 `Array[LabelSettings]`/`Array[Node2D]`），经引擎真实属性通道（`Object.set`/`get`/`get_property_list`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。**4 行共享格逐字相同**（版本见证 `godot=4.8-beta2 (official)`、声明元数据 `looks/strict=24/17:LabelSettings`＋`squad/strictSquad=24/34:Node2D`、替换读回 `looks=9`、`failures=0`）；**5 行语言差异如实记录而非当作共享断言**：① 非空拒绝 Kotlin 整次拒 `size=1 null_kept=false read=strict=7`／C# 保留 `size=2 null_kept=true read=strict=7+-`（Kotlin 拒绝点 `KotlinScript.kt:1995-1998` 静默 `prop_set_fail` 返回，引擎 ERROR 行 0）；② 运行期原生读回类型化 Kotlin `true:LabelSettings`/`true:Node2D`／C# `false:`——C# setter `ConvertToArray<T>` 经 `Array<T>(Array)` 包裹未类型化入参副本、**不重设类型**（`GodotSharp Core/Array.cs:1188-1197` 该构造器只 `_underlyingArray=array`、不调 `SetTypedForUnderlyingArray`，`VariantUtils.cs:576-577`），声明元数据仍三语言全等；③ 所有权 `held=true` 两侧同、`refs` Kotlin 1／C# 2；④ 清空后 Kotlin 确定性释放 `id_alive=false`／C# GC 延迟 `id_alive=true`。C# 负对照把 `kotlin_looks()` 改成错值后 `dotnet build -c Debug` exit 0／0 错误 0 警告、引擎照常启动打印 BEGIN/META、驱动 3 条 `NULL_SLOT_FAIL` 断言失败 `failures=3`、进程 exit 1（无 handle_crash/SIGSEGV），**区分断言失败与编译/环境失败**。此前四驱动同次重跑仍 **31 行**逐字相同（C#-only 0／Kotlin-only 0；更正 P5-142 旧记 27——lifecycle 在 P5-146/P5-151 加 OBJECT/VALIDATE/BUTTON/RANGE 四行）。本批不改 Kotlin 与生成器行为（只新增共享驱动＋C# 脚本＋探针注册），属性面/方法面/`handWrittenHashesChecked` 逐字未动；`null_slot_probe` 进 `dev.PROBES` 与 `RELEASE_ERROR_LINES`（实测 0）。整份 `dev.py check --headless` `CHECK_RC=0`、**83** 条 `: passed`（含 `null-slot-probe: passed`）、`verify-scene-uids`/`verify-native-only` 通过、窗口探针无头跳过，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e` 与 `handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5307-*`、`logs/development/csharp-reference.json`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-307 真实 C# 实测对照由四驱动扩到五驱动（新增 `null_slot_probe`，矩阵 3.4 空槽升 [C#实测]）：此前四驱动 31 行逐字相同（更正 P5-142 旧记 27 行）、3.4 的 C# 列由 [C#文档] 升 [C#实测]，C# 负对照区分断言/编译/环境失败；本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-308 — LF-in-filename untracked staging boundary. git apply --summary emits the created path verbatim
# (control characters included), so the old "'\n' in summary" guard wrongly refused a previewable file whose
# name contains a line feed. The guard is now a whole-line exact match (strictly stronger than the prefix
# check). 3.9 stays 完整: this is one more measured staging shape, not a denominator change; the generated
# surface and handWrittenHashesChecked are untouched (only the hand-written KotlinGitStatus.kt guard changed).
for row, evidence in {
    '3.9': 'P5-308 实测文件名含换行符（LF）的未跟踪文件经原生 VCS 入口预览并暂存：`git apply --summary` 逐字发出创建路径（含控制字符），原 `\'\\n\' in summary` 守卫误拒可预览的 LF 名文件，改为整行精确匹配（` create mode 100644/100755 <path>\\n`，严格强于前缀检查）；正例暂存到 Git 自身 OID `c9ff2130…`／模式 100644，权限拒绝（仅预览授权、无暂存授权）时分支、索引、工作区逐项无副作用，既有未跟踪暂存回归 10 条预览守卫 `ok=true` 不回退。改前红 `RED_EXIT=3`（正例 `AssertionError: b\'\'`）、改后绿 `GREEN_EXIT=0`，整份 `editor_vcs.py` `EDITOR_VCS_EXIT=0`、`dev.py check --headless` `CHECK_RC=0`／83 条 passed，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动，见 `p5308-editor-vcs.json`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-313 — matrix 3.2 (Inspector scalar properties) + 3.5 (hints & defaults) C# columns upgraded from [C#文档] to
# [C#实测]: a sixth shared driver (export_scalar_probe) runs in BOTH the official 4.8-beta2 .NET reference and the
# Kotlin product over the engine's real property path (Object.set/get/get_property_list/property_can_revert/
# property_get_revert). 3.2/3.5 stay 完整 (the Kotlin behavior is unchanged; only the C# column is now measured);
# 8.1 stays 完整 (the coverage doc is recomputed). 7 shared cells + 4 recorded language differences; the generated
# surface and handWrittenHashesChecked are untouched (only a new shared driver + C# script + probe registration).
for row, evidence in {
    '3.2': 'P5-313 把 3.2 Inspector 标量属性的 C# 列由 [C#文档] 升为 **[C#实测]**：第六个共享驱动 `export_scalar_probe`（`ExportScalarStore.kt`／`ExportScalarStore.cs`／同文件 GDScript 孪生 9 个 `@export` 标量），经引擎真实属性通道（`Object.set`/`get`/`get_property_list`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。**标量声明元数据**（7 行 `type`/`hint=NONE`/`hint_string=""`/`usage` 与孪生全等：String=4／Int=2／Float=3／Bool=1／StringName=21）与 **set/get 往返**（8 个属性引擎写→Kotlin `kotlin_*` 读回逐字相同）为共享格；Float 收窄为共享格（两侧都存 32 位、`0.1` 读回 `0.10000000149012`、`exact=false approx=true`），Int 越界写入是语言差异（Kotlin 拒 `1<<40` 保 7／C# 截断为 0）。C# 负对照改错 `kotlin_count()` 后 `dotnet build` exit 0／0 错误 0 警告、引擎照常启动打印 BEGIN/META、`EXPORT_SCALAR_FAIL r count=0`⇒`failures=1` exit 1（无 handle_crash/SIGSEGV），区分断言/编译/环境失败；Kotlin 负对照同形、还原后两侧 `failures=0`。整份 `dev.py check --headless` `CHECK_RC=0`、**84** 条 passed（含 `export-scalar-probe: passed`），覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5313-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '3.5': 'P5-313 把 3.5 提示与默认值的 C# 列由 [C#文档] 升为 **[C#实测]**：第六个共享驱动 `export_scalar_probe` 经引擎真实属性通道逐格实测。**默认值**（9 个属性声明默认读回）、**range 提示**（`PROPERTY_HINT_RANGE`＋`hint_string="0,100,1"`，Kotlin/C# 同拼写；GDScript 孪生拼作 `0.0,100.0,1.0`，只断 hint 类型）、**enum 提示类型**（`TYPE_INT`＋`PROPERTY_HINT_ENUM`）为共享格；**4 行语言差异如实记录而非当作共享断言**：① revert 虚方法——Kotlin `property_can_revert`/`property_get_revert` 答 true/声明默认／C# `[Export]` 字段不实现 revert 虚方法（false/`<null>`）；② enum `hint_string` 拼写——Kotlin `IDLE:0,GUARD:1,CHARGE:2`（`script-tables.gradle.kts:1525-1527`）／C# 默认值枚举名字-only `IDLE,GUARD,CHARGE`（`ScriptPropertiesGenerator.cs:778-784`）；③ enum `class_name`＋`CLASS_IS_ENUM` usage 位——Kotlin `ExportScalarStore.ScalarStance`＋usage **69638**（＝4102＋65536）／C# 空 `class_name`（仅 Object variant 才设，`:632-636`）＋usage **4102**（不设 `CLASS_IS_ENUM`，`:697`；GDScript 孪生亦 4102）；④ enum 越界序数——Kotlin 拒 3/-1 保 CHARGE（`at3=2 atneg1=2`）／C# 存原值（`at3=3 atneg1=-1`）。C# 与 Kotlin 负对照各 `failures=1` exit 1 无崩溃、还原后 `failures=0`。整份 `dev.py check --headless` `CHECK_RC=0`、**84** 条 passed，覆盖面 `manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5313-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-313 真实 C# 实测对照由五驱动扩到六驱动（新增 `export_scalar_probe`，矩阵 3.2 Inspector 标量属性＋3.5 提示/默认值的 C# 列升 [C#实测]）：六驱动共 **42 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7，双路核对），export_scalar 另有 4 行语言差异如实记录（revert 虚方法、enum 提示拼写/class_name/`CLASS_IS_ENUM` usage 位 69638 vs 4102、enum 越界序数拒绝、Int 越界截断）；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-314 — matrix 3.3 (Inspector object/resource properties) C# column upgraded from [C#文档] to [C#实测]: a seventh
# shared driver (export_object_probe) runs in BOTH the official 4.8-beta2 .NET reference and the Kotlin product over
# the engine's real property path (Object.set/get/get_property_list). 3.3 stays 完整 (the Kotlin behavior is unchanged;
# only the C# column is now measured); 8.1 stays 完整 (the coverage doc is recomputed). 6 shared cells + 1 ownership
# difference + a wrong-class engine-ERROR divergence; the generated surface and handWrittenHashesChecked are untouched
# (only a new shared driver + C# script + probe registration).
for row, evidence in {
    '3.3': 'P5-314 把 3.3 Inspector 对象/资源属性的 C# 列由 [C#文档] 升为 **[C#实测]**：第七个共享驱动 `export_object_probe`（`ExportObjectStore.kt`／`ExportObjectStore.cs`／同文件 GDScript 孪生 3 个 `@export` 对象/资源 `icon: Texture2D?`/`body: Node2D?`/`settings: LabelSettings?`），经引擎真实属性通道（`Object.set`/`get`/`get_property_list`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。**6 行共享格逐字相同**（版本见证、声明元数据 `icon=24:17:Texture2D:Texture2D:4102 body=24:34:Node2D:Node2D:4102 settings=24:17:LabelSettings:LabelSettings:4102` 三语言与孪生全等〔资源 hint=17 RESOURCE_TYPE、节点 hint=34 NODE_TYPE、usage=4102，无 `CLASS_IS_ENUM` 分歧〕、set/get 往返 `icon=8x4 body=Body settings=24` 三 `same=true`、错类写入两侧都保留旧值 `icon_after=8x4 same=true`、置 null `icon=none body=none settings=none`、`failures=0`）；**1 行所有权差异＋错类引擎 ERROR 差异如实记录**：① `refs_after_set=2` 两侧同、`refs_after_null` Kotlin 1（确定性释放）／C# 2（GC 延迟）；② 错类写入 C# 抛 `InvalidCastException` 引擎 1 条 ERROR／Kotlin 静默 `prop_set_fail=1`、0 条 ERROR（拒绝行为共享，都保留旧值）。C# 负对照改错 `kotlin_icon()` 后 `dotnet build` exit 0／0 错误、引擎照常启动打印 BEGIN/META、`EXPORT_OBJECT_FAIL r icon=0x0`⇒`failures=1` exit 1 无崩溃，Kotlin 负对照同形、还原后两侧 `failures=0`，区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**85** 条 passed（含 `export-object-probe: passed`），覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5314-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-314 真实 C# 实测对照由六驱动扩到七驱动（新增 `export_object_probe`，矩阵 3.3 Inspector 对象/资源属性的 C# 列升 [C#实测]）：七驱动共 **48 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6，双路核对 8+7+10+6=31），export_object 另有 1 行所有权差异（`refs_after_null` Kotlin 1／C# 2）与错类引擎 ERROR 差异（C# 1 条 `InvalidCastException`／Kotlin 0）如实记录；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-315 — matrix 2.5 (overloads) + 2.6 (default arguments / vararg) C# column upgraded from [C#文档] to [C#实测]: an
# eighth shared driver (method_meta_probe) runs in BOTH the official 4.8-beta2 .NET reference and the Kotlin product
# over the engine's real method-metadata path (Script.get_script_method_list / Callable.get_argument_count / dispatch).
# 2.5 stays 完整/平级 and 2.6 stays 完整 (the Kotlin behavior is unchanged; only the C# column is now measured);
# 8.1 stays 完整 (the coverage doc is recomputed). 7 shared cells + 4 language differences (default metadata, omitted
# arg, vararg metadata, vararg positional call); the generated surface and handWrittenHashesChecked are untouched
# (only a new shared driver + C# script + probe registration).
for row, evidence in {
    '2.5': 'P5-315 把 2.5 重载的 C# 列由 [C#文档] 升为 **[C#实测]**：第八个共享驱动 `method_meta_probe`（`MethodMetaStore.kt`／`MethodMetaStore.cs`／同文件 GDScript 孪生），经引擎真实方法元数据通道（`Script.get_script_method_list()`／`Callable.get_argument_count()`／直呼与 `call` 分派）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。本行相关共享格逐字相同：版本见证、三条重载按 arity 各答各体 `DISPATCH over0=over/0 over1=over/1/1 over2=over/2/1/2`、公布窗口 `OVERLOAD widths=[0, 1, 2]`、**按名只答一条 `ARITY name_keyed=0`**（C# 与 Kotlin 同答 0＝重载集第一条 `kotlin_over()` 的 0 参，把 P5-305 的源码裁定换成真实引擎两侧实测）、`failures=0`。C# 负对照改错 `kotlin_plain()`（`x*2`→`x*3`）后 `dotnet build` exit 0／0 错误 0 警告、引擎照常启动打印 BEGIN、`METHOD_META_FAIL plain(3)=9 want=6`⇒`failures=1` exit 1 无崩溃，Kotlin 负对照同形、还原后两侧 `failures=0`，区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**86** 条 passed（含 `method-meta-probe: passed`），覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5315-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '2.6': 'P5-315 把 2.6 默认参数/vararg 的 C# 列由 [C#文档] 升为 **[C#实测]**：第八个共享驱动 `method_meta_probe`（`MethodMetaStore.kt`／`MethodMetaStore.cs`／同文件 GDScript 孪生 `twin_default(a, b=5)`），经引擎真实方法元数据通道在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0；此前「C# 侧对照需 .NET 编辑器」缺口就此关闭。**共享格逐字相同**：版本见证、满参调用 `DEFAULT_FULL call=7 twin=7`、定长方法 `PLAIN args=1 defaults=0 call=6`、`failures=0`。**4 行语言差异如实记录**：① 默认值元数据 C# `defaults_size=0 defaults=[]`／Kotlin `defaults_size=1 defaults=[5]`（孪生 `twin_defaults=[5]` 两侧同；C# 生成器恒发 `defaultArguments: null`，`ScriptMethodsGenerator.cs:355-356`）；② 省略尾参 C# `OMITTED call=<null>`／Kotlin `call=8`（孪生 `twin=8`；C# trampoline 要求精确参数数 `CreateInvalidArgumentCountError`，`ScriptMethodsGenerator.cs:469-476`，Kotlin 写回声明字面量）；③ vararg 元数据 C# `args=1 arg0_type=31 vararg_flag=false`／Kotlin `args=0 arg0_type=-1 vararg_flag=true`（C# `params long[]` 编组为单个 `PackedInt64Array`〔类型 31〕、flags 从不置 VARARG，`MarshalUtils.cs:64`/`173-174`＋`ScriptMethodsGenerator.cs:348-353`；Kotlin 公布 0 参＋`METHOD_FLAG_VARARG=16`）；④ vararg 位置调用 C# `positional=<null>`／Kotlin `positional=6`（C# 位置实参与单数组参形状不符而失败，引擎 2 条 ERROR 记为数据、exit 0）。C# 负对照改错 `kotlin_plain()` 后 `dotnet build` exit 0／0 错误、引擎照常启动打印 BEGIN、`METHOD_META_FAIL plain(3)=9 want=6`⇒`failures=1` exit 1 无崩溃；Kotlin 负对照同形（build hash `ece4a528c10200f4`、`DEVELOPMENT_EXIT_CODE=1`），两侧还原后均 `failures=0`（Kotlin hash `fca953580d94b4b2`），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**86** 条 passed，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5315-*`。',
    '8.1': 'P5-315 真实 C# 实测对照由七驱动扩到八驱动（新增 `method_meta_probe`，矩阵 2.5 重载＋2.6 默认参数/vararg 的 C# 列升 [C#实测]）：八驱动共 **55 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7，双路核对 8+7+10+6=31），method_meta 另有 4 行语言差异（默认值元数据 C# `[]`／Kotlin `[5]`、省略尾参 C# `<null>`／Kotlin `8`、vararg 元数据 C# 单 `PackedInt64Array` 参无 VARARG／Kotlin 0 参＋VARARG、vararg 位置调用 C# `<null>`／Kotlin `6`）如实记录；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-316 — matrix 1.13 (StringName / Callable / Signal) + 6.3 (closure / Callable / signal ownership) C# column
# upgraded from [C#文档] to [C#实测]: a ninth shared driver (signal_meta_probe) runs in BOTH the official 4.8-beta2
# .NET reference and the Kotlin product over the engine's real signal/Callable path (get_signal_list / connect /
# emit_signal / disconnect / Callable.is_valid / Callable.call / host free()). 1.13 and 6.3 stay 完整 (the Kotlin
# behavior is unchanged; only the C# column is now measured); 8.1 stays 完整 (the coverage doc is recomputed).
# 10 shared cells and ZERO language differences (C#-only 0 / Kotlin-only 0); the generated surface and
# handWrittenHashesChecked are untouched (only a new shared driver + C# script + probe registration).
for row, evidence in {
    '1.13': 'P5-316 把 1.13 StringName/Callable/Signal 的 C# 列由 [C#文档] 升为 **[C#实测]**：第九个共享驱动 `signal_meta_probe`（`SignalMetaStore.kt`／`SignalMetaStore.cs`／同文件 GDScript 孪生 `twin_ping`），经引擎真实信号通道（`Object.get_signal_list()`／`connect`／`emit_signal`／`disconnect`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。本行相关共享格逐字相同、**零语言差异**（C#-only 0／Kotlin-only 0）：版本见证、信号形状 `SHAPES ping=1 pair=2 bare=0`、参数类型 `TYPES ping0=2 pair0=2 pair1=4`（INT/INT/STRING）、`PING flags=1 arg0_name=amount arg0_usage=6`、`PAIR flags=1 arg0_name=amount arg1_name=tag`、连接发射断开 `CONNECT hits=2 after_disconnect=2`、`failures=0`。C# `[Signal]` 委托 `kotlin_pingEventHandler` 去掉必需 `EventHandler` 后缀公布 `kotlin_ping`（`ScriptSignalsGenerator.cs:128-139`），参数名取委托参数（`:465`）、`MethodFlags.Default`＝1（`:473`）、每参 `PropertyUsageFlags.Default`＝6（`:481`，仅 Nil 才加 `NilIsVariant` `:483-484`），与 Kotlin `@Signal` 实测全等；GDScript 孪生 `twin_ping` 参数 `usage=0` 而两侧脚本语言均 `usage=6`，`TWIN` 行两次运行逐字相同（GDScript 与脚本语言之别、非 Kotlin/C# 之别）。C# 负对照改错 `kotlin_plain()`（`x*2`→`x*3`）后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告、引擎照常启动打印 BEGIN、`SIGNAL_META_FAIL callable(3)=9 want=6`⇒`failures=1` `[exit 1]` 无崩溃，Kotlin 负对照同形（build hash `f757cc3c129f9368`、`DEVELOPMENT_EXIT_CODE=1`），两侧还原后均 `failures=0`（Kotlin hash `72cfca624fcc7376`、C# `[exit 0]`），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**87** 条 passed（含 `signal-meta-probe: passed`），覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5316-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '6.3': 'P5-316 把 6.3 闭包/Callable/信号所有权的 C# 列由 [C#文档] 升为 **[C#实测]**：第九个共享驱动 `signal_meta_probe` 经引擎真实 Callable 通道（`Callable(host,"kotlin_plain")`／`is_valid()`／`call()`／宿主 `free()`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。所有权格逐字相同、**零语言差异**：`CALLABLE valid=true call=6`（跨帧有效、直呼答 6）、`FREED before=true after=false`（宿主 `free()` 后 `is_valid()==false`、调用被引擎拒），印证属性通道产出的 Callable 只持 ObjectID、本层不留 keep 的契约两侧一致；连接/断开 `CONNECT hits=2 after_disconnect=2`（断开后再发射计数不增）。C# 与 Kotlin 负对照改错 `kotlin_plain()`（`x*2`→`x*3`）后 `SIGNAL_META_FAIL callable(3)=9 want=6`⇒`failures=1` exit 1 无崩溃、还原复绿，区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**87** 条 passed，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动。证据 `logs/qoder-parity/p5316-*`。',
    '8.1': 'P5-316 真实 C# 实测对照由八驱动扩到九驱动（新增 `signal_meta_probe`，矩阵 1.13 StringName/Callable/Signal＋6.3 闭包/Callable/信号所有权的 C# 列升 [C#实测]）：九驱动共 **65 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10，双路核对 8+7+10+6=31），signal_meta **零语言差异**（C#-only 0／Kotlin-only 0，迄今最干净的一格；GDScript 孪生 `twin_ping` 参数 usage=0 而两侧脚本语言均 usage=6，`TWIN` 行两次运行逐字相同，属 GDScript 与脚本语言之别）；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-317 — matrix 2.14 (`obj.method_name` property-form handle) C# column upgraded from [C#文档] to [C#实测]:
# a tenth shared driver (member_meta_probe) runs in BOTH the official 4.8-beta2 .NET reference and the Kotlin
# product over the engine's real handle path (obj.kotlin_hello/kotlin_add -> Callable, obj.kotlin_pinged -> Signal,
# obj.label -> property; Variant.get_type / Callable.is_valid / get_argument_count / call / Signal.get_name).
# 2.14 stays 完整 (Kotlin behavior unchanged; only the C# column is now measured); 8.1 stays 完整 (coverage doc recomputed).
# 7 shared cells and ZERO language differences (C#-only 0 / Kotlin-only 0, the second such driver after signal_meta);
# the generated surface and handWrittenHashesChecked are untouched (only a new shared driver + C# script + probe registration).
for row, evidence in {
    '2.14': 'P5-317 把 2.14 `obj.method_name` 属性形态取句柄的 C# 列由 [C#文档] 升为 **[C#实测]**：第十个共享驱动 `member_meta_probe`（`MemberMetaStore.kt`／`MemberMetaStore.cs`／同文件 GDScript 孪生 `twin_hello`/`twin_add`/`twin_pinged`/`twin_label`），经引擎真实取句柄通道（`obj.kotlin_hello`/`kotlin_add`→Callable、`obj.kotlin_pinged`→Signal、`obj.label`→属性）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。本行相关共享格逐字相同、**零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta 后第二格零差异）：版本见证、方法句柄 `HELLO type=25 valid=true args=0 call=hello`＋`ADD type=25 args=2 call=7`（TYPE_CALLABLE=25、`is_valid()`、`get_argument_count()`、`call()`）、信号句柄 `SIGNAL type=26 name=kotlin_pinged`（TYPE_SIGNAL=26、`get_name()`）、属性 `PROP type=4 label=membermeta`（TYPE_STRING=4）、孪生 `TWIN hello_type=25 hello_args=0 add_args=2 signal_type=26 prop_type=4`、`failures=0`。C# `CSharpInstance::get` 依次给属性 trampoline→`Signal(id,name)`→`Callable(id,name)`→`_get`（`modules/mono/csharp_script.cpp:1522-1582`），与 Kotlin `siGet` 在属性之后按信号先于方法造真实 SIGNAL/CALLABLE Variant 实测全等。C# 负对照改错 `kotlin_add()`（`left+right`→`left+right+1`）后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告、引擎照常启动打印 BEGIN、`MEMBER_META_FAIL kotlin_add handle call(3,4)=8 want=7`⇒`failures=1` `[exit 1]` 无崩溃，Kotlin 负对照同形（build hash `ed92593ca9f74005`、`DEVELOPMENT_EXIT_CODE=1`、账本 `instances_alive=0`），两侧还原后均 `failures=0`（Kotlin hash 回到 `ed2bf8e2c56de054`、C# `[exit 0]`），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**88** 条 passed（含 `member-meta-probe: passed`）、`verify-scene-uids` 88 场景，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动（`dev.py verify-coverage` `COVERAGE_RC=0`、21107 成员逐条列出于 1058 类）。证据 `logs/qoder-parity/p5317-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-317 真实 C# 实测对照由九驱动扩到十驱动（新增 `member_meta_probe`，矩阵 2.14 `obj.method_name` 属性形态取句柄的 C# 列升 [C#实测]）：十驱动共 **72 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10＋member_meta 7，双路核对 8+7+10+6=31、31+4+7+6+7+10+7=72），member_meta **零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta 后第二格零差异）；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-318 — matrix 1.10 (container API: Array<T>/Dictionary<K,V> as method boundary types) C# column upgraded
# from [C#文档] to [C#实测]: an eleventh shared driver (container_meta_probe) runs in BOTH the official 4.8-beta2
# .NET reference and the Kotlin product over the engine's real method-metadata path (Script.get_script_method_list
# arg/return type+hint, Callable.get_argument_count, direct call). 1.10 stays 完整 (Kotlin behavior unchanged; only
# the C# column is now measured, and the old "List<T> 直用" claim is corrected to Kotlin-only); 8.1 stays 完整.
# 11 shared cells and ZERO printed-language differences (C#-only 0 / Kotlin-only 0, the third such driver after
# signal_meta and member_meta); the only language difference is source-level (C# silently drops a List<T> method,
# MarshalUtils.cs:88-249 + ExtensionMethods.cs:338-344, and must use Godot.Collections.Array<T>/Dictionary<K,V>).
# The generated surface and handWrittenHashesChecked are untouched (only a new shared driver + C# script + probe).
for row, evidence in {
    '1.10': 'P5-318 把 1.10 容器 API（`Array<T>`/`Dictionary<K,V>` 作方法边界类型）的 C# 列由 [C#文档] 升为 **[C#实测]**：第十一个共享驱动 `container_meta_probe`（`ContainerMetaStore.kt`／`ContainerMetaStore.cs`／同文件 GDScript 孪生 `twin_sum`/`twin_scale`/`twin_total`/`twin_tally`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 的参数/返回 type+hint、`Callable.get_argument_count()`、直呼）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0。本行相关共享格逐字相同、**零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta 后第三格零差异）：版本见证、`STATE call=script=ContainerMetaStore label=containermeta`、`SUM arg_type=28 arg_hint=0 ret_type=2 ret_hint=0 flags=1 call=6 empty=0 twin=6`、`SCALE arg0_type=28 arg0_hint=0 arg1_type=2 ret_type=28 ret_hint=0 flags=1 call=[2, 4, 6] empty=[] twin=[2, 4, 6]`、`TOTAL arg_type=27 arg_hint=0 ret_type=2 ret_hint=0 flags=1 call=42 empty=0 twin=42`、`TALLY arg_type=28 arg_hint=0 ret_type=27 ret_hint=0 flags=1 call_size=3 a=3 b=2 c=1 empty_size=0 twin_size=3`、`ARITY scale=2`、`HINTS hint_none=true hint_string_empty=true`、`USAGE sum_arg=6 scale_arg0=6 scale_arg1=6 total_arg=6 tally_arg=6 sum_ret=6 scale_ret=6 total_ret=6 tally_ret=6`、`TWIN_TYPES sum_arg=28/0 scale_arg0=28/0 total_arg=27/0 tally_arg=28/0`、`failures=0`。C# 方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375）、容器 Variant 码 Array=28/Dictionary=27（`MarshalUtils.cs:81-84`），与 Kotlin 公布逐字相同。**唯一语言差异是源码级而非打印格**：Kotlin 直用 `List<T>`/`Map<K,V>`，C# `ConvertManagedTypeToMarshalType` 无 List 分支答 null（`MarshalUtils.cs:88-249`，末行 :248）、`HasGodotCompatibleSignature` 因参数数不符静默丢弃整个方法（`ExtensionMethods.cs:338-344`），须改用 `Godot.Collections.Array<T>`/`Dictionary<K,V>`——驱动两侧都用被接纳的拼写，故打印格零差异；本行旧记「`List<T>` 直用」据此更正为 Kotlin-only。C# 负对照改错 `kotlin_sum()`（`total += item`→`total += item + 1`）后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告、引擎照常启动打印 BEGIN、`CONTAINER_META_FAIL kotlin_sum([1,2,3])=9 want=6`⇒`failures=1` `[exit 1]` 无崩溃，Kotlin 负对照同形（build hash `e1d1060c8aab68be`、`DEVELOPMENT_EXIT_CODE=1`、账本 `instances_alive=0`／`boundary=0`），两侧还原后均 `failures=0`（Kotlin hash 回到 `a35af026ec952a4c`、C# `[exit 0]`），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**89** 条 passed（含 `container-meta-probe: passed`，较 P5-317 的 88 净增 1、0 丢失）、`verify-scene-uids` 89 场景，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动（`dev.py verify-coverage` `COVERAGE_RC=0`、21107 成员逐条列出于 1058 类）。证据 `logs/qoder-parity/p5318-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-318 真实 C# 实测对照由十驱动扩到十一驱动（新增 `container_meta_probe`，矩阵 1.10 容器 API `Array<T>`/`Dictionary<K,V>` 作方法边界类型的 C# 列升 [C#实测]）：十一驱动共 **83 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10＋member_meta 7＋container_meta 11，双路核对 8+7+10+6=31、31+4+7+6+7+10+7+11=83），container_meta **零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta 后第三格零差异；唯一语言差异是源码级——C# 静默丢弃 `List<T>` 方法须用 `Godot.Collections.Array<T>`，矩阵 1.10 旧记「`List<T>` 直用」更正为 Kotlin-only）；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-319 — matrix 1.12 (enums as method boundary types) C# column upgraded from [C#文档] to [C#实测]: a twelfth
# shared driver (enum_meta_probe) runs in BOTH the official 4.8-beta2 .NET reference and the Kotlin product over the
# engine's real method-metadata path (Script.get_script_method_list arg/return type+hint+hint_string+flags,
# Callable.get_argument_count, Object.call). 1.12 stays 完整 (Kotlin behavior unchanged; only the C# column is now
# measured); 8.1 stays 完整 (the coverage doc is recomputed). 9 shared cells + 2 recorded language differences
# (usage bits, class_name); the out-of-range ordinal is a SOURCE-level difference, not a printed cell, so the driver
# only calls in-range and neither side prints an engine ERROR. The generated surface and handWrittenHashesChecked
# are untouched (api-coverage.json is byte-identical to the P5-318 archive).
for row, evidence in {
    '1.12': 'P5-319 把 1.12 枚举（脚本 `enum class` 作方法边界类型）的 C# 列由 [C#文档] 升为 **[C#实测]**：第十二个共享驱动 `enum_meta_probe`（`EnumMetaStore.kt`／`EnumMetaStore.cs`／同文件 GDScript 孪生 `twin_rank`/`twin_next`；`enum class Posture { IDLE, GUARD, CHARGE }`、`@Export label`、`kotlin_state()`、`kotlin_rank(stance): Long`、`kotlin_next(stance): Posture`、定长 `kotlin_plain(x)`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 的参数/返回 type+hint+hint_string+flags、`Callable.get_argument_count()`、`Object.call`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0、**两侧零引擎 ERROR**。本行相关共享格逐字相同（**9 行**）：版本见证 `godot=4.8-beta2 (official)`、`STATE call=script=EnumMetaStore label=enummeta`、`RANK arg_type=2 arg_hint=0 ret_type=2 ret_hint=0 flags=1 idle=0 guard=1 charge=2 twin=2`、`NEXT arg_type=2 arg_hint=0 ret_type=2 ret_hint=0 flags=1 n0=1 n1=2 n2=0 twin=0`、`PLAIN args=1 call=6`、`ARITY rank=1 next=1`、`HINTS hint_none=true hint_string_empty=true`、`TWIN_TYPES rank_arg=2/0 next_arg=2/0`、`failures=0`。C# `MarshalType.Enum → VariantType.Int`（`MarshalUtils.cs:61`，`TypeKind.Enum` 识别于 `:124-125`）、方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375），Kotlin 枚举按序号 INT 跨界（`KotlinScriptMethods.kt` `enumArg`:660-663／`returnEnum`:1733），两侧公布与往返逐字相同。**2 行语言差异如实记录而非当作共享断言**：① `USAGE` Kotlin `rank_arg=65542 rank_ret=6 next_arg=65542 next_ret=65542 plain_arg=6 plain_ret=6`／C# 六槽全 `6`——Kotlin `methodValueUsage` 给枚举槽加 `CLASS_IS_ENUM`（`KotlinScriptMethods.kt:56-61`，6｜65536＝65542），C# 恒 `PropertyUsageFlags.Default`（`ScriptMethodsGenerator.cs:363`）；② `CLASS` Kotlin `rank_arg=EnumMetaStore.Posture rank_ret= next_arg=EnumMetaStore.Posture next_ret=EnumMetaStore.Posture`／C# 四槽全空——Kotlin 填 `class_name`（`KotlinScriptMethods.kt:216`/`:264`），C# className 仅 Object 类型才填（`:368-372`）。**越界序数是源码级差异而非打印格**：Kotlin `enumArg` 拒绝 `0 until entries.size` 外的 INT（`:660-663`，`base_probe` H 已运行期证明）／C# `ConvertTo<T>` 无范围校验直接重解释（`VariantUtils.generic.cs:402-415`，`CreateFrom<T>` 同样不校验 `:201-232`）；驱动只调范围内序号，故两侧都不报错、无需 method_meta 那样的 `func()` 隔离。C# 负对照改错 `kotlin_plain()`（`x*2`→`x*3`）后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告、引擎照常启动打印 BEGIN/STATE/RANK/NEXT、`ENUM_META_FAIL kotlin_plain(3)=9 want=6`⇒`failures=1` `[exit 1]` 无崩溃，Kotlin 负对照同形（build hash `2d792ed57fd21cc9`、`DEVELOPMENT_EXIT_CODE=1`、账本 `instances_alive=0`／`boundary=0`、零引擎 ERROR），两侧还原后均 `failures=0`（Kotlin hash 回到 `edc023f021397ce0`；C# 还原经 `cp`＋`touch` 强制重编译，程序集 SHA-256 与绿跑逐字相同 `88c3d18f477a57a2…`、12 格比对全等），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**90** 条 passed（含 `enum-meta-probe: passed`，较 P5-318 的 89 净增 1、0 丢失；逐项名单对账 added=`[enum-meta-probe]`／lost=`[]`）、`verify-scene-uids` 90 场景，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动（`dev.py verify-coverage` `COVERAGE_RC=0`、21107 成员逐条列出于 1058 类、input `0cbfa0d2cffa47b0`，五条变异负例（`edited-source`／`inflated-total`／`dropped-member`／`malformed`／`unlisted-member`）全部 caught 后 recovered；`api-coverage.json` 与 P5-318 归档逐字节相同）。证据 `logs/qoder-parity/p5319-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-319 真实 C# 实测对照由十一驱动扩到十二驱动（新增 `enum_meta_probe`，矩阵 1.12 枚举作方法边界类型的 C# 列升 [C#实测]）：十二驱动共 **92 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10＋member_meta 7＋container_meta 11＋enum_meta 9，双路核对 8+7+10+6=31、31+4+7+6+7+10+7+11=83、83+9=92），enum_meta 另有 **2 行语言差异**如实记录（usage 位 Kotlin 枚举槽 65542／C# 恒 6；`class_name` Kotlin `EnumMetaStore.Posture`／C# 空），越界序数为源码级差异（Kotlin `enumArg` 拒绝／C# `ConvertTo<T>` 无校验重解释）故不占打印格；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

# P5-320 — matrix 1.4 (数学/内置结构体: builtin math structs as method boundary types) C# column upgraded from
# [C#文档] to [C#实测]: a thirteenth shared driver (math_meta_probe) runs in BOTH the official 4.8-beta2 .NET
# reference and the Kotlin product over the engine's real method-metadata path (Script.get_script_method_list
# arg/return type+hint, Callable.get_argument_count, Object.call). 1.4 stays 完整 (Kotlin behavior unchanged; only
# the C# column is now measured); 8.1 stays 完整 (the coverage doc is recomputed). 15 shared cells and ZERO printed
# language differences (C#-only 0 / Kotlin-only 0, the fourth such driver after signal_meta, member_meta and
# container_meta, and the one with the most shared cells); the only language difference is source-level (C# real_t
# is float, so Color.Lerp/Rect2 need explicit narrowing; Kotlin takes Double and narrows in MathMarshalling.kt).
# Scope is honest: 7 of the 16 math structs are measured on the method boundary this round; the other 9 are proven
# Kotlin-side by math_probe (math_store.kt, 27 funs, all 16 structs in signatures) and were NOT run per-struct in C#.
# The generated surface and handWrittenHashesChecked are untouched.
for row, evidence in {
    '1.4': 'P5-320 把 1.4 数学/内置结构体（builtin math structs 作方法边界类型）的 C# 列由 [C#文档] 升为 **[C#实测]**：第十三个共享驱动 `math_meta_probe`（`MathMetaStore.kt`／`MathMetaStore.cs`／同文件 GDScript 孪生 `twin_add`/`twin_step`/`twin_grow`/`twin_lerp`/`twin_xform2`/`twin_xform3`；`@Export label`、`kotlin_state()`、`kotlin_add(a,b): Vector2`、`kotlin_step(c,n): Vector2i`、`kotlin_grow(r,by): Rect2`、`kotlin_lerp(a,b,w): Color`、`kotlin_xform2(t,p): Vector2`、`kotlin_xform3(t,p): Vector3`、定长 `kotlin_plain(x)`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 的参数/返回 type+hint、`Callable.get_argument_count()`、`Object.call`）在官方 4.8-beta2 .NET 与 Kotlin 下都 `failures=0`、退出码 0、**两侧零引擎 ERROR**。本行相关共享格逐字相同（**15 行**，迄今共享格最多的一格）：版本见证 `godot=4.8-beta2 (official)`、`STATE call=script=MathMetaStore label=mathmeta`、`ADD arg0_type=5 arg0_hint=0 arg1_type=5 arg1_hint=0 ret_type=5 ret_hint=0 flags=1 call=(1.0, 6.25) twin=(1.0, 6.25)`、`STEP arg0_type=6 arg0_hint=0 arg1_type=2 arg1_hint=0 ret_type=6 ret_hint=0 flags=1 call=(5, -2) twin=(5, -2)`、`GROW arg0_type=7 arg0_hint=0 arg1_type=3 arg1_hint=0 ret_type=7 ret_hint=0 flags=1 call=[P: (-1.0, -1.0), S: (10.0, 6.0)] twin=[P: (-1.0, -1.0), S: (10.0, 6.0)]`、`LERP arg0_type=20 arg0_hint=0 arg1_type=20 arg1_hint=0 arg2_type=3 arg2_hint=0 ret_type=20 ret_hint=0 flags=1 call=(0.5, 0.0, 0.5, 1.0) twin=(0.5, 0.0, 0.5, 1.0)`、`XFORM2 arg0_type=11 arg0_hint=0 arg1_type=5 arg1_hint=0 ret_type=5 ret_hint=0 flags=1 call=(1.0, -1.0) twin=(1.0, -1.0)`、`XFORM3 arg0_type=18 arg0_hint=0 arg1_type=9 arg1_hint=0 ret_type=9 ret_hint=0 flags=1 call=(10.0, 9.0, 11.0) twin=(10.0, 9.0, 11.0)`、`PLAIN args=1 call=6`、`ARITY add=2 step=2 grow=2 lerp=3 xform2=2 xform3=2`、`HINTS hint_none=true hint_string_empty=true`、`USAGE add_arg0=6 add_ret=6 grow_arg0=6 grow_arg1=6 grow_ret=6 xform3_arg0=6 xform3_ret=6`、`CLASS add_arg0= add_ret= xform3_arg0= xform3_ret=`、`TWIN_TYPES add_arg0=5/0 step_arg0=6/0 grow_arg0=7/0 lerp_arg0=20/0 xform2_arg0=11/0 xform3_arg0=18/0`、`failures=0`。**零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta、container_meta 后第四格零差异）：C# 按名识别 GodotSharp 结构体（`MarshalUtils.cs:127`，`ContainingAssembly=="GodotSharp"`＋`ContainingNamespace=="Godot"` `:129-131`，名字分支 `:134-148`）映射到对应 `VariantType`（`:43-57`，C# `double`→Float `:41`），方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375）、usage 恒 `PropertyUsageFlags.Default`＝6（`:363`）、className 仅 Object 类型才填（`:368-372`）；Kotlin 数学槽既非 Variant 也非枚举，`methodValueUsage` 同样答 `PROPERTY_USAGE_DEFAULT`＝6（`KotlinScriptMethods.kt:56-61`）、非 Object 类型不填 class_name，故 `USAGE`/`CLASS` 两格也逐字相同（与 1.12 枚举的 65542／`EnumMetaStore.Posture` 分歧相反）。**行/列陷阱已被断言而非侥幸通过**：`t * p` 是引擎自己的基列＋原点应用（C# `Transform2D.cs:483`／`Transform3D.cs:422`，Kotlin `xform`），驱动的两个基故意非对称（2D `Vector2(0,1)`/`Vector2(-1,0)`＋原点 `(5,-3)`；3D 三列 `(1,2,0)`/`(0,1,3)`/`(4,0,1)`＋原点 `(5,6,7)`），转置基会答出另一个向量而失败；分量全部 float32 精确，单精度构建下等值比较有意义，且每格都由同文件 GDScript 孪生用引擎原生算术锚定。**唯一语言差异是源码级而非打印格**：C# `real_t`＝float，`Color.Lerp(Color, real_t)`（`Color.cs:401`）须 `(float)w` 窄化、`Rect2` 分量须 `(float)` 显式转换；Kotlin `lerp(b, w: Double)` 与 `Rect2(...)` 直收 Double，由 `MathMarshalling.kt` 一份编解码在边界窄化（该编解码已由 `math_probe` 在每条边界通道证明）。**覆盖面如实限定**：生成面仍是全 ~40 个 builtin（`bindings_generator.cpp` `_populate_builtin_type_interfaces`:4726），本轮实测只覆盖 16 种数学结构体中 7 种（Vector2/Vector2i/Rect2/Color/Transform2D/Transform3D/Vector3）的方法边界通道；其余 9 种（Vector3i/Vector4/Vector4i/Rect2i/Quaternion/Plane/AABB/Basis/Projection）的跨界由 `math_probe` 在 Kotlin 侧全验（`math_store.kt` 27 个 fun 的签名逐个枚举含全部 16 种），C# 侧未逐个实跑，故本行不声称 16 种都 [C#实测]。C# 负对照改错 `kotlin_plain()`（`x*2`→`x*3`）后 `dotnet build -c Debug` 退出码 0（`p5320-negative-reference.json` 的 build step `exit=0`）／0 错误 0 警告、引擎照常启动打印 BEGIN/STATE/ADD/STEP/GROW/LERP/XFORM2/XFORM3（七个结构体格仍全对）、`MATH_META_FAIL kotlin_plain(3)=9 want=6`⇒`failures=1` `[exit 1]` 无崩溃、零引擎 ERROR，Kotlin 负对照同形（build hash `4db17537c4eed9d7`、`DEVELOPMENT_EXIT_CODE=1`、账本 `instances_alive=0`／`boundary=0`／`err_invalid_argument=0`、恰 1 条断言失败、零引擎 ERROR），两侧还原后均 `failures=0`（Kotlin hash 回到 `cad086ce7a49b8e9`、场景日志与绿跑 `cmp` 逐字节相同 5712 B；C# 还原经 `cp`＋`touch` 强制重编译，程序集 SHA-256 与绿跑逐字相同 `f843b135588b313b…`、负对照程序集 `cf430fc07eb7a8fb…` 不同，十三驱动的 same_lines／csharp_only／kotlin_only／引擎 ERROR／result／passed 七项逐格比对全等），区分断言/编译/环境失败。整份 `dev.py check --headless` `CHECK_RC=0`、**91** 条 passed（含 `math-meta-probe: passed`，较 P5-319 的 90 净增 1、0 丢失；逐项名单对账 added=`[math-meta-probe]`／lost=`[]`）、`verify-scene-uids` `UIDS_RC=0`／91 场景，覆盖面 `API_STATS classes=1058 methods=15700 properties=4264 skipped=1143 manifest=98f06305ff96ca3e`／`handWrittenHashesChecked` 43 逐字未动（`dev.py verify-coverage` `COVERAGE_RC=0`、21107 成员逐条列出于 1058 类、input `0cbfa0d2cffa47b0`，五条变异负例（`edited-source`／`inflated-total`／`dropped-member`／`malformed`／`unlisted-member`）全部 caught 后 recovered；`api-coverage.json` 与 P5-319 归档 `cmp` 逐字节相同）。证据 `logs/qoder-parity/p5320-*`（七步干净副本 CI 与双配置导出留 Codex 独立复验）。',
    '8.1': 'P5-320 真实 C# 实测对照由十二驱动扩到十三驱动（新增 `math_meta_probe`，矩阵 1.4 数学/内置结构体作方法边界类型的 C# 列升 [C#实测]）：十三驱动共 **107 行**共享格逐字相同（前四 31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10＋member_meta 7＋container_meta 11＋enum_meta 9＋math_meta 15，双路核对 8+7+10+6=31、31+4+7+6+7+10+7+11=83、83+9=92、92+15=107），math_meta **零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta、container_meta 后第四格零差异，也是共享格最多的一格；唯一语言差异是源码级——C# `real_t`＝float 须显式窄化，Kotlin 直收 Double 由 `MathMarshalling.kt` 在边界窄化）；覆盖面如实限定：本轮只实测 16 种数学结构体中 7 种的方法边界通道，其余 9 种 Kotlin 侧由 `math_probe` 全验、C# 侧未逐个实跑；C# 与 Kotlin 负对照各区分断言/编译/环境失败。本核销表“C# 对照环境”节与 `CSHARP_PARITY_MATRIX.md` 头节同步重算，其余矩阵行 C# 列仍 [C#文档]。',
}.items():
    status, previous, gap = rows[row]
    rows[row] = status, f'{previous}。{evidence}', gap

titles={}
for line in open('docs/CSHARP_PARITY_MATRIX.md',encoding='utf-8'):
    m=re.match(r'\| (\d+\.\d+) ([^|]*)\|', line)
    if m and m.group(2).strip(): titles[m.group(1)]=m.group(2).strip()
assert set(titles)==set(rows),(set(titles)^set(rows))
order=list(titles)
cnt={k:0 for k in (F,P,B,O)}
for r in order: cnt[rows[r][0]]+=1
out=['# macOS 矩阵逐格核销（2026-11-09）','',
f'矩阵 `docs/CSHARP_PARITY_MATRIX.md` 实有 **{len(order)} 行**（1.x–7.x 82 行＋8.x 6 行；P5-21 版漏了 8.x 且把部分覆盖计作核销，本版取代之）。分类：',
'',f'- **完整行为验收**：{cnt[F]} 行——要求的行为在 macOS 上由自动验收实测，证据列可复跑；',
f'- **部分**：{cnt[P]} 行——已测部分与缺口逐行写明；',
f'- **真实阻塞**：{cnt[B]} 行——本机缺前提，缺项写明；',
f'- **范围外**：{cnt[O]} 行——用户决定仅 macOS（2026-11-05 13:56Z），历史记录保留。','',
'| 行 | 能力 | 分类 | 证据（可复跑） | 缺口 / 更正 |','|---|---|---|---|---|']
for r in order:
    k,e,g=rows[r]
    out.append(f'| {r} | {titles[r]} | {k} | {e} | {g} |')
out+=['','## C# 对照环境（P5-142 起，P5-307/P5-313/P5-314/P5-315/P5-316/P5-317/P5-318/P5-319/P5-320 扩面，实跑）','',
'- 编辑器：`tools/godot-mono/Godot_v4.8-beta2_mono_macos.arm64.zip`，91,615,605 B，SHA-256 `f8f1cae2543e8dc6…`，与官方 godotengine/godot-builds 4.8-beta2 发布（GodotBuilder 上传）对该资产公布的 digest 与大小一致；解包后 `codesign --verify --deep --strict` 通过，签名 Developer ID Application: Prehensile Tales B.V. (6K46PWY5DM)；`--version` 答 `4.8.beta2.mono.official.cafc17a19`。',
'- 工程：`parity/csharp-reference/`（23 个 C# 脚本类＋`KFormat.cs` 格式助手，共 24 个 `.cs`，与 Kotlin 脚本同名同方法、同状态串格式），由 `parity/csharp_reference.py` 复制到仓库外 `godot-kotlin-csharp-work/` 构建运行；.NET SDK 10.0.403 `dotnet build -c Debug` 0 警告 0 错误，NuGet 只从编辑器自带 `GodotSharp/Tools/nupkgs` 还原（godot.net.sdk、godot.sourcegenerators、godotsharp、godotsharpeditor），不联网。',
'- 共享探针：lifecycle、physics_virtuals、query、game、null_slot、export_scalar、export_object、method_meta、signal_meta、member_meta、container_meta、enum_meta、math_meta 十三个 GDScript 驱动原样复用（仅脚本路径 `.kt`→`.cs`，及 probe_result.gd 一行永不执行的 `KotlinScript.new()`），判据同为驱动自身的 `*_RESULT failures=0` 与退出码 0。C# 十三场全部通过，Kotlin 同次重跑十三场全部通过；此前四驱动打印的 **31 行**逐字相同（含物理帧数、浮点位置、拖放坐标；P5-142 旧记 27 行，lifecycle 在 P5-146/P5-151 加 OBJECT/VALIDATE/BUTTON/RANGE 四行后增至 31，P5-307/P5-313/P5-314/P5-315/P5-316/P5-317/P5-318/P5-319/P5-320 重跑核实 C#-only 0／Kotlin-only 0）；十三驱动共 **107 行**共享格逐字相同（31＋null_slot 4＋export_scalar 7＋export_object 6＋method_meta 7＋signal_meta 10＋member_meta 7＋container_meta 11＋enum_meta 9＋math_meta 15；双路核对 8+7+10+6=31、31+4+7+6+7+10+7+11=83、83+9=92、92+15=107）。',
'- 第五驱动 null_slot（P5-307，矩阵 3.4 空槽）：`NullSlotStore.kt`／`NullSlotStore.cs`／同文件 GDScript 孪生，经引擎真实属性通道逐格实测。**4 行共享格逐字相同**（版本见证、声明元数据 `24/17:LabelSettings`＋`24/34:Node2D`、替换读回 `looks=9`、`failures=0`）；**5 行语言差异如实记录**（非空拒绝 Kotlin 整次拒 `size=1`／C# 保留 `size=2`；运行期原生读回类型化 Kotlin `true`／C# `false`——`Array<T>(Array)` 构造器不重设类型，`GodotSharp Core/Array.cs:1188-1197`＋`VariantUtils.cs:576-577`；所有权 `refs` Kotlin 1／C# 2，都 `held=true`；清空后 Kotlin 确定性释放 `id_alive=false`／C# GC 延迟 `true`）。',
'- 第六驱动 export_scalar（P5-313，矩阵 3.2 Inspector 标量属性＋3.5 提示与默认值）：`ExportScalarStore.kt`／`ExportScalarStore.cs`／同文件 GDScript 孪生（9 个 `@export` 标量：String/Long/Double/Boolean/Int/Float/StringName/range Int/enum），经引擎真实属性通道（`Object.set`/`get`/`get_property_list`/`property_can_revert`/`property_get_revert`）逐格实测。**7 行共享格逐字相同**（版本见证、声明元数据类型码 `label=4 count=2 ratio=3 armed=1 lives=2 pace=3 tag=21`、默认值读回、set/get＋reader 往返、range 提示 `hint=1`/`hint_string=0,100,1`、Float 窄化 `pace_after=0.10000000149012 exact=false approx=true`、`failures=0`）；**4 行语言差异如实记录**（① revert 虚方法 Kotlin `property_can_revert`/`property_get_revert` 答 `true`/声明默认值／C# `[Export]` 字段不实现答 `false`/`<null>`；② enum 提示拼写 Kotlin `IDLE:0,GUARD:1,CHARGE:2`＋`class_name=ExportScalarStore.ScalarStance`＋`usage=69638`〔＝4102＋65536 `CLASS_IS_ENUM`〕／C# 仅名 `IDLE,GUARD,CHARGE`＋空 class_name＋`usage=4102`，`ScriptPropertiesGenerator.cs:778-784`/`632-636`/`697`；③ enum 越界序数 Kotlin 静默拒保持 CHARGE `at3=2 atneg1=2`／C# 存原始 int `at3=3 atneg1=-1`；④ Int 越界 `1<<40` Kotlin 拒保持 `7`／C# 截断 32 位为 `0`）。',
'- 第七驱动 export_object（P5-314，矩阵 3.3 Inspector 对象/资源属性）：`ExportObjectStore.kt`／`ExportObjectStore.cs`／同文件 GDScript 孪生（3 个 `@export` 对象/资源：`icon: Texture2D?`/`body: Node2D?`/`settings: LabelSettings?`），经引擎真实属性通道（`Object.set`/`get`/`get_property_list`）逐格实测。**6 行共享格逐字相同**（版本见证、声明元数据 `icon=24:17:Texture2D:Texture2D:4102 body=24:34:Node2D:Node2D:4102 settings=24:17:LabelSettings:LabelSettings:4102` 三语言与孪生全等〔资源 hint=17 RESOURCE_TYPE、节点 hint=34 NODE_TYPE、usage=4102，无 `CLASS_IS_ENUM` 分歧〕、set/get 往返 `icon=8x4 body=Body settings=24` 三 `same=true`、错类写入两侧都保留旧值 `icon_after=8x4 same=true`、置 null `icon=none body=none settings=none`、`failures=0`）；**1 行所有权差异＋错类引擎 ERROR 差异如实记录**（① `refs_after_set=2` 两侧同、`refs_after_null` Kotlin 1〔确定性释放属性引用〕／C# 2〔GC 延迟〕；② 错类写入 C# 抛 `InvalidCastException` 引擎打印 1 条 ERROR／Kotlin 静默 `prop_set_fail=1`、0 条 ERROR，拒绝行为本身共享、都保留旧值）。',
'- 第八驱动 method_meta（P5-315，矩阵 2.5 重载＋2.6 默认参数/vararg）：`MethodMetaStore.kt`／`MethodMetaStore.cs`／同文件 GDScript 孪生（`twin_default(a, b=5)`；三条重载 `kotlin_over()`/`(a)`/`(a,b)`、默认参 `kotlin_default(a, b=5)`、`kotlin_vararg(vararg xs)`、定长 `kotlin_plain(x)`），经引擎真实方法元数据通道（`Script.get_script_method_list()`／`Callable.get_argument_count()`／直呼与 `call`）逐格实测。**7 行共享格逐字相同**（版本见证、重载分派 `DISPATCH over0=over/0 over1=over/1/1 over2=over/2/1/2`、公布窗口 `OVERLOAD widths=[0, 1, 2]`、按名只答一条 `ARITY name_keyed=0`〔C# 与 Kotlin 同答重载集第一条的 0 参，实测印证 P5-305 引擎接口形状裁定〕、定长方法 `PLAIN args=1 defaults=0 call=6`、满参默认调用 `DEFAULT_FULL call=7 twin=7`、`failures=0`）；**4 行语言差异如实记录**（① 默认值元数据 C# `defaults_size=0 defaults=[]`／Kotlin `defaults_size=1 defaults=[5]`，孪生 `twin_defaults=[5]` 两侧同——C# 生成器恒发 `defaultArguments: null`，`ScriptMethodsGenerator.cs:355-356`；② 省略尾参 C# `OMITTED call=<null>`／Kotlin `call=8`，孪生 `twin=8`——C# trampoline 要求精确参数数 `CreateInvalidArgumentCountError`，`ScriptMethodsGenerator.cs:469-476`，Kotlin 写回声明字面量；③ vararg 元数据 C# `args=1 arg0_type=31 vararg_flag=false`／Kotlin `args=0 arg0_type=-1 vararg_flag=true`——C# `params long[]` 编组为单个 `PackedInt64Array`〔Variant 类型 31〕、flags 从不置 VARARG，`MarshalUtils.cs:64`/`173-174`＋`ScriptMethodsGenerator.cs:348-353`，Kotlin 公布 0 参＋`METHOD_FLAG_VARARG=16`；④ vararg 位置调用 C# `positional=<null>`／Kotlin `positional=6`——C# 位置实参与单数组参形状不符而失败，引擎 2 条 `Nonexistent function ... (via call)` ERROR 记为数据、进程 exit 0）。',
'- 第九驱动 signal_meta（P5-316，矩阵 1.13 StringName/Callable/Signal＋6.3 闭包/Callable/信号所有权）：`SignalMetaStore.kt`／`SignalMetaStore.cs`／同文件 GDScript 孪生（`twin_ping(amount)`；三个 `@Signal`／`[Signal]` `kotlin_ping(amount: Long)`/`kotlin_pair(amount: Long, tag: String)`/`kotlin_bare()`、定长方法 `kotlin_plain(x)`），经引擎真实信号/Callable 通道（`Object.get_signal_list()`／`connect`／`emit_signal`／`disconnect`／`Callable.is_valid()`／`Callable.call()`／宿主 `free()`）逐格实测。**10 行共享格逐字相同、零语言差异**（C#-only 0／Kotlin-only 0，迄今最干净的一格）：版本见证 `godot=4.8-beta2 (official)`、信号形状 `SHAPES ping=1 pair=2 bare=0`、参数类型 `TYPES ping0=2 pair0=2 pair1=4`（INT/INT/STRING）、`PING flags=1 arg0_name=amount arg0_usage=6`、`PAIR flags=1 arg0_name=amount arg1_name=tag`、GDScript 孪生 `TWIN flags=1 arg0_name=amount arg0_usage=0`、连接发射断开 `CONNECT hits=2 after_disconnect=2`、Callable 有效性 `CALLABLE valid=true call=6`、宿主先死 `FREED before=true after=false`、`failures=0`。C# `[Signal]` 委托 `kotlin_pingEventHandler` 去掉必需 `EventHandler` 后缀公布 `kotlin_ping`（`ScriptSignalsGenerator.cs:128-139`），参数名取委托参数（`:465`）、`MethodFlags.Default`＝1（`:473`）、每参 `PropertyUsageFlags.Default`＝6（`:481`，仅 Nil 才加 `NilIsVariant` `:483-484`），与 Kotlin `@Signal` 实测全等。**唯一观察（非 Kotlin/C# 之别）**：GDScript 孪生 `twin_ping` 参数 `usage=0` 而两侧脚本语言均 `usage=6`（flags=1 两侧同），该 `TWIN` 行在 C# 与 Kotlin 两次运行逐字相同——属 GDScript 与脚本语言的元数据之别，不是 Kotlin 与 C# 之别。6.3 所有权：`Callable(host,"kotlin_plain")` 跨帧 `is_valid()==true`、`call(3)==6`，宿主 `free()` 后 `is_valid()==false`（调用被引擎拒），两侧逐字相同，印证 Callable 只持 ObjectID、本层不留 keep。',
'- 第十驱动 member_meta（P5-317，矩阵 2.14 `obj.method_name` 属性形态取句柄）：`MemberMetaStore.kt`／`MemberMetaStore.cs`／同文件 GDScript 孪生（`twin_hello()`/`twin_add(left,right)`/`twin_pinged(amount)`/`twin_label`；`@Export label`、`kotlin_state()`、`kotlin_hello()`、`kotlin_add(left,right)`、`@Signal kotlin_pinged(amount)`），经引擎真实取句柄通道（`obj.kotlin_hello`/`kotlin_add`→`Callable`、`obj.kotlin_pinged`→`Signal`、`obj.label`→属性，`Variant.get_type()`/`Callable.is_valid()`/`get_argument_count()`/`call()`/`Signal.get_name()`）逐格实测。**7 行共享格逐字相同、零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta 后第二格零差异）：版本见证 `godot=4.8-beta2 (official)`、方法句柄 `HELLO type=25 valid=true args=0 call=hello`＋`ADD type=25 args=2 call=7`（TYPE_CALLABLE=25）、信号句柄 `SIGNAL type=26 name=kotlin_pinged`（TYPE_SIGNAL=26）、属性 `PROP type=4 label=membermeta`（TYPE_STRING=4）、GDScript 孪生 `TWIN hello_type=25 hello_args=0 add_args=2 signal_type=26 prop_type=4`、`failures=0`。C# `CSharpInstance::get` 依次给属性 trampoline→`Signal(id,name)`→`Callable(id,name)`→`_get`（`modules/mono/csharp_script.cpp:1522-1582`），与 Kotlin `siGet` 在属性之后按信号先于方法造真实 SIGNAL/CALLABLE Variant 实测全等；孪生 `twin_*` 句柄类型码两侧逐字相同（GDScript 与脚本语言取句柄同形）。',
'- 第十一驱动 container_meta（P5-318，矩阵 1.10 容器 API `Array<T>`/`Dictionary<K,V>` 作方法边界类型）：`ContainerMetaStore.kt`／`ContainerMetaStore.cs`／同文件 GDScript 孪生（`twin_sum`/`twin_scale`/`twin_total`/`twin_tally`；`@Export label`、`kotlin_state()`、`kotlin_sum(items)`、`kotlin_scale(items,factor)`、`kotlin_total(values)`、`kotlin_tally(items)`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 参数/返回 type+hint、`Callable.get_argument_count()`、直呼）逐格实测。**11 行共享格逐字相同、零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta 后第三格零差异）：版本见证 `godot=4.8-beta2 (official)`、`STATE call=script=ContainerMetaStore label=containermeta`、`SUM arg_type=28 arg_hint=0 ret_type=2 ret_hint=0 flags=1 call=6 empty=0 twin=6`、`SCALE arg0_type=28 arg0_hint=0 arg1_type=2 ret_type=28 ret_hint=0 flags=1 call=[2, 4, 6] empty=[] twin=[2, 4, 6]`、`TOTAL arg_type=27 arg_hint=0 ret_type=2 ret_hint=0 flags=1 call=42 empty=0 twin=42`、`TALLY arg_type=28 arg_hint=0 ret_type=27 ret_hint=0 flags=1 call_size=3 a=3 b=2 c=1 empty_size=0 twin_size=3`、`ARITY scale=2`、`HINTS hint_none=true hint_string_empty=true`、`USAGE sum_arg=6 scale_arg0=6 scale_arg1=6 total_arg=6 tally_arg=6 sum_ret=6 scale_ret=6 total_ret=6 tally_ret=6`、`TWIN_TYPES sum_arg=28/0 scale_arg0=28/0 total_arg=27/0 tally_arg=28/0`、`failures=0`。C# 方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375）、容器 Variant 码 Array=28/Dictionary=27（`MarshalUtils.cs:81-84`），与 Kotlin 公布逐字相同。**唯一语言差异是源码级而非打印格**：Kotlin 直用 `List<T>`/`Map<K,V>`，C# `ConvertManagedTypeToMarshalType` 无 List 分支答 null（`MarshalUtils.cs:88-249`，末行 :248）、`HasGodotCompatibleSignature` 因参数数不符静默丢弃整个方法（`ExtensionMethods.cs:338-344`），须改用 `Godot.Collections.Array<T>`/`Dictionary<K,V>`——驱动两侧都用被接纳的拼写，故打印格零差异；矩阵 1.10 旧记「`List<T>` 直用」据此更正为 Kotlin-only。',
'- 第十二驱动 enum_meta（P5-319，矩阵 1.12 枚举作方法边界类型）：`EnumMetaStore.kt`／`EnumMetaStore.cs`／同文件 GDScript 孪生（`twin_rank`/`twin_next`；`enum class Posture { IDLE, GUARD, CHARGE }`、`@Export label`、`kotlin_state()`、`kotlin_rank(stance): Long`、`kotlin_next(stance): Posture`、定长 `kotlin_plain(x)`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 参数/返回 type+hint+hint_string+flags、`Callable.get_argument_count()`、`Object.call`）逐格实测。**9 行共享格逐字相同**（C# 与 Kotlin 都 `failures=0`、退出码 0、**两侧零引擎 ERROR**）：版本见证 `godot=4.8-beta2 (official)`、`STATE call=script=EnumMetaStore label=enummeta`、`RANK arg_type=2 arg_hint=0 ret_type=2 ret_hint=0 flags=1 idle=0 guard=1 charge=2 twin=2`、`NEXT arg_type=2 arg_hint=0 ret_type=2 ret_hint=0 flags=1 n0=1 n1=2 n2=0 twin=0`、`PLAIN args=1 call=6`、`ARITY rank=1 next=1`、`HINTS hint_none=true hint_string_empty=true`、`TWIN_TYPES rank_arg=2/0 next_arg=2/0`、`failures=0`。C# `MarshalType.Enum → VariantType.Int`（`MarshalUtils.cs:61`，`TypeKind.Enum` 识别于 `:124-125`）、方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375），与 Kotlin 公布逐字相同；Kotlin 侧枚举按序号 INT 跨界（`KotlinScriptMethods.kt` `enumArg`:660-663／`returnEnum`:1733）。**2 行语言差异如实记录而非当作共享断言**：① `USAGE` Kotlin `rank_arg=65542 rank_ret=6 next_arg=65542 next_ret=65542 plain_arg=6 plain_ret=6`／C# 六槽全 `6`——Kotlin `methodValueUsage` 给枚举槽加 `CLASS_IS_ENUM`（`KotlinScriptMethods.kt:56-61`，6｜65536＝65542），C# 恒 `PropertyUsageFlags.Default`（`ScriptMethodsGenerator.cs:363`）；② `CLASS` Kotlin `rank_arg=EnumMetaStore.Posture rank_ret= next_arg=EnumMetaStore.Posture next_ret=EnumMetaStore.Posture`／C# 四槽全空——Kotlin 填 `class_name`（`KotlinScriptMethods.kt:216`/`:264`），C# className 仅 Object 类型才填（`:368-372`）。**越界序数是源码级差异而非打印格**：Kotlin `enumArg` 拒绝 `0 until entries.size` 外的 INT（`:660-663`，`base_probe` H 已运行期证明）／C# `ConvertTo<T>` 无范围校验直接重解释（`VariantUtils.generic.cs:402-415`，`CreateFrom<T>` 同样不校验 `:201-232`）；驱动只调范围内序号，故两侧都不报错、无需 method_meta 那样的 `func()` 隔离。',
'- 第十三驱动 math_meta（P5-320，矩阵 1.4 数学/内置结构体作方法边界类型）：`MathMetaStore.kt`／`MathMetaStore.cs`／同文件 GDScript 孪生（`twin_add`/`twin_step`/`twin_grow`/`twin_lerp`/`twin_xform2`/`twin_xform3`；`@Export label`、`kotlin_state()`、`kotlin_add(Vector2,Vector2)`、`kotlin_step(Vector2i,Long)`、`kotlin_grow(Rect2,Double)`、`kotlin_lerp(Color,Color,Double)`、`kotlin_xform2(Transform2D,Vector2)`、`kotlin_xform3(Transform3D,Vector3)`、定长 `kotlin_plain(x)`），经引擎真实方法元数据通道（`Script.get_script_method_list()` 参数/返回 type+hint+hint_string+flags、`Callable.get_argument_count()`、`Object.call`）逐格实测。**15 行共享格逐字相同、零语言差异**（C#-only 0／Kotlin-only 0，继 signal_meta、member_meta、container_meta 后第四格零差异，也是共享格最多的一格；C# 与 Kotlin 都 `failures=0`、退出码 0、**两侧零引擎 ERROR**）：版本见证 `godot=4.8-beta2 (official)`、`STATE call=script=MathMetaStore label=mathmeta`、`ADD arg0_type=5 arg0_hint=0 arg1_type=5 arg1_hint=0 ret_type=5 ret_hint=0 flags=1 call=(1.0, 6.25) twin=(1.0, 6.25)`、`STEP arg0_type=6 arg0_hint=0 arg1_type=2 arg1_hint=0 ret_type=6 ret_hint=0 flags=1 call=(5, -2) twin=(5, -2)`、`GROW arg0_type=7 arg0_hint=0 arg1_type=3 arg1_hint=0 ret_type=7 ret_hint=0 flags=1 call=[P: (-1.0, -1.0), S: (10.0, 6.0)] twin=[P: (-1.0, -1.0), S: (10.0, 6.0)]`、`LERP arg0_type=20 arg0_hint=0 arg1_type=20 arg1_hint=0 arg2_type=3 arg2_hint=0 ret_type=20 ret_hint=0 flags=1 call=(0.5, 0.0, 0.5, 1.0) twin=(0.5, 0.0, 0.5, 1.0)`、`XFORM2 arg0_type=11 arg0_hint=0 arg1_type=5 arg1_hint=0 ret_type=5 ret_hint=0 flags=1 call=(1.0, -1.0) twin=(1.0, -1.0)`、`XFORM3 arg0_type=18 arg0_hint=0 arg1_type=9 arg1_hint=0 ret_type=9 ret_hint=0 flags=1 call=(10.0, 9.0, 11.0) twin=(10.0, 9.0, 11.0)`、`PLAIN args=1 call=6`、`ARITY add=2 step=2 grow=2 lerp=3 xform2=2 xform3=2`、`HINTS hint_none=true hint_string_empty=true`、`USAGE add_arg0=6 add_ret=6 grow_arg0=6 grow_arg1=6 grow_ret=6 xform3_arg0=6 xform3_ret=6`、`CLASS add_arg0= add_ret= xform3_arg0= xform3_ret=`、`TWIN_TYPES add_arg0=5/0 step_arg0=6/0 grow_arg0=7/0 lerp_arg0=20/0 xform2_arg0=11/0 xform3_arg0=18/0`、`failures=0`。C# 按名识别 GodotSharp 结构体（`TypeKind.Struct`＋程序集/命名空间判定 `MarshalUtils.cs:127-131`，名字 switch `:134-148`）映射到对应 `VariantType`（`:43-57`，C# `double`→Float `:41`），方法表对每个类型恒发 `PropertyHint.None`/`string.Empty`（`ScriptMethodsGenerator.cs:359-376`，:374-375）、usage 恒 `PropertyUsageFlags.Default`＝6（`:363`）、className 仅 Object 才填（`:368-372`）——数学槽无枚举类且非 Object，故 `USAGE`/`CLASS` 两格两侧也逐字相同（与 1.12 枚举的 65542/类名分歧相反）；Kotlin 侧由 `MathMarshalling.kt` 一份编解码跨界（`math_probe` 已在全部边界通道验证 16 种结构体）。**变换格是行列陷阱**：`t * p` 应用基的列＋原点（C# `Transform2D.cs:483`／`Transform3D.cs:422`，Kotlin `xform`），驱动的基故意非对称（2D `Vector2(0,1),Vector2(-1,0)`；3D 三轴 `(1,2,0)/(0,1,3)/(4,0,1)`），转置会答出另一个向量而失败；分量全选 float32 精确值，单精度构建下相等有意义。**唯一语言差异是源码级而非打印格**：C# `real_t`＝float，`Color.Lerp(Color, real_t)`（`Color.cs:401`）须 `(float)w` 窄化、`Rect2` 分量须 `(float)` 显式转换；Kotlin `lerp(b, w: Double)` 与 `Rect2(...)` 直收 Double，在边界由编解码窄化。错类型拒绝（Kotlin 拒 `Vector3` 进 `Vector2` 槽）是 `math_probe` E 的运行期格，本驱动不调用，故两侧零 ERROR。',
'- 负对照：① P5-142 在 C# 副本里去掉 `_IntegrateForces`/`_DrawRect`/`_SetupLocalToScene` 覆盖后同一驱动 4 项失败、进程 exit 1（`csharp-reference-negative.log`）。② P5-307 把 `NullSlotStore.cs` 的 `kotlin_looks()` 改成错值后 `dotnet build` exit 0／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN/META（非环境失败）、驱动 3 条 `NULL_SLOT_FAIL` 断言失败 `failures=3`、进程 exit 1 无崩溃签名（`logs/qoder-parity/p5307-negative-{build,run}.log`），区分断言失败与编译/环境失败。③ P5-313 把 `ExportScalarStore.cs` 的 `kotlin_count()` 改成错值后 `dotnet build` exit 0／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN/META（非环境失败）、驱动 1 条 `EXPORT_SCALAR_FAIL r count=0` 断言失败 `failures=1`、进程 exit 1 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`，两侧还原后均 `failures=0`（`logs/qoder-parity/p5313-negative-{build,run}.log`、`p5313-kt-{negative,restore}.log`），区分断言失败与编译/环境失败。④ P5-314 把 `ExportObjectStore.cs` 的 `kotlin_icon()` 改成错值后 `dotnet build` exit 0／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN/META（非环境失败）、驱动 1 条 `EXPORT_OBJECT_FAIL r icon=0x0` 断言失败 `failures=1`、进程 exit 1 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`，两侧还原后均 `failures=0`（`logs/qoder-parity/p5314-negative-{build,run}.log`、`p5314-kt-{negative,restore}.log`），区分断言失败与编译/环境失败。⑤ P5-315 把 `MethodMetaStore.cs` 的 `kotlin_plain()` 由 `x*2` 改成 `x*3` 后 `dotnet build` exit 0／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN（非环境失败）、驱动 1 条 `METHOD_META_FAIL plain(3)=9 want=6` 断言失败 `failures=1`、进程 exit 1 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `ece4a528c10200f4`），两侧还原后均 `failures=0`（Kotlin hash `fca953580d94b4b2`；C# 还原经 `touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集），区分断言失败与编译/环境失败（`logs/qoder-parity/p5315-negative-{build,run}.log`、`p5315-negative-restore-{build,run}.log`、`p5315-kt-{negative,restore}.log`）。⑥ P5-316 把 `SignalMetaStore.cs` 的 `kotlin_plain()` 由 `x*2` 改成 `x*3` 后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN（非环境失败）、驱动 1 条 `SIGNAL_META_FAIL callable(3)=9 want=6` 断言失败 `failures=1`、进程 `[exit 1]` 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `f757cc3c129f9368`），两侧还原后均 `failures=0`（Kotlin hash `72cfca624fcc7376`；C# 还原经 `cp`＋`touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集，`[exit 0]`），区分断言失败与编译/环境失败（`logs/qoder-parity/p5316-negative-{build,run}.log`、`p5316-negative-restore-{build,run}.log`、`p5316-kt-{negative,restore}.log`）。⑦ P5-317 把 `MemberMetaStore.cs` 的 `kotlin_add()` 由 `left + right` 改成 `left + right + 1` 后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN（非环境失败）、驱动 1 条 `MEMBER_META_FAIL kotlin_add handle call(3,4)=8 want=7` 断言失败 `failures=1`、进程 `[exit 1]` 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `ed92593ca9f74005`、账本 `instances_alive=0`），两侧还原后均 `failures=0`（Kotlin hash 回到 `ed2bf8e2c56de054`；C# 还原经 `cp`＋`touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集，`[exit 0]`），区分断言/编译/环境失败（`logs/qoder-parity/p5317-negative-{build,run}.log`、`p5317-negative-restore-{build,run}.log`、`p5317-kt-{negative,restore}.log`）。⑧ P5-318 把 `ContainerMetaStore.cs` 的 `kotlin_sum()` 由 `total += item` 改成 `total += item + 1` 后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN（非环境失败）、驱动 1 条 `CONTAINER_META_FAIL kotlin_sum([1,2,3])=9 want=6` 断言失败 `failures=1`、进程 `[exit 1]` 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `e1d1060c8aab68be`、账本 `instances_alive=0`／`boundary=0`），两侧还原后均 `failures=0`（Kotlin hash 回到 `a35af026ec952a4c`；C# 还原经 `cp`＋`touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集，`[exit 0]`），区分断言/编译/环境失败（`logs/qoder-parity/p5318-negative-{build,run}.log`、`p5318-negative-restore-{build,run}.log`、`p5318-kt-{negative,restore}.log`）。⑨ P5-319 把 `EnumMetaStore.cs` 的 `kotlin_plain()` 由 `x*2` 改成 `x*3` 后 `dotnet build` `BUILD_RC=0`／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN/STATE/RANK/NEXT（非环境失败）、驱动 1 条 `ENUM_META_FAIL kotlin_plain(3)=9 want=6` 断言失败 `failures=1`、进程 `[exit 1]` 无崩溃签名；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `2d792ed57fd21cc9`、账本 `instances_alive=0`／`boundary=0`、零引擎 ERROR），两侧还原后均 `failures=0`（Kotlin hash 回到 `edc023f021397ce0`；C# 还原经 `cp`＋`touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集，程序集 SHA-256 与绿跑逐字相同 `88c3d18f477a57a2…`、12 格比对全等，`[exit 0]`），区分断言/编译/环境失败（`logs/qoder-parity/p5319-negative-{build,run}.log`、`p5319-negative-restore-{build,run}.log`、`p5319-kt-{negative,restore}.log`）。⑩ P5-320 把 `MathMetaStore.cs` 的 `kotlin_plain()` 由 `x*2` 改成 `x*3` 后 `dotnet build -c Debug` 退出码 0（`p5320-negative-reference.json` 的 build step `exit=0`）／0 错误 0 警告（非编译失败）、引擎照常启动打印 BEGIN/STATE/ADD/STEP/GROW/LERP/XFORM2/XFORM3（非环境失败，七个结构体格仍全对）、驱动 1 条 `MATH_META_FAIL kotlin_plain(3)=9 want=6` 断言失败 `failures=1`、进程 `[exit 1]` 无崩溃签名、零引擎 ERROR；Kotlin 侧同一变异同样 `failures=1`／`DEVELOPMENT_EXIT_CODE=1`（build hash `4db17537c4eed9d7`、账本 `instances_alive=0`／`boundary=0`／`err_invalid_argument=0`、零引擎 ERROR、无崩溃签名），两侧还原后均 `failures=0`（Kotlin hash 回到 `cad086ce7a49b8e9`、还原场景日志与绿跑逐字节相同〔`cmp` rc=0〕；C# 还原经 `cp`＋`touch` 强制重编译，避免增量构建跳过 CoreCompile 跑旧程序集，程序集 SHA-256 与绿跑逐字相同 `f843b135588b313b…`、十三驱动各 7 项（same／C#-only／Kotlin-only／引擎 ERROR 四类清单＋`csharp_result`＋两侧 `passed`）逐格比对全等，`[exit 0]`），区分断言/编译/环境失败（`logs/qoder-parity/p5320-negative-{build,run}.log`、`p5320-negative-restore-{build,run}.log`、`p5320-kt-{negative,restore}.log`）。',
'- 语言差异（记录，不影响判据）：C# 脚本不能把 `this` 下转为另一原生类，`Runner`/`Runner3D` 声明 CharacterBody2D/3D 基类（Kotlin 声明 Node2D/GodotScript 再读回）；`connect` 在 C# 答 `Error`，`kotlin_watch` 以“已连接数”回答驱动的“已连接”判据；状态串中布尔、浮点、列表、Color 按 Kotlin 的 toString 书写（`KFormat.cs`）。',
'- 引擎问题：首次 `--import` 时 .NET 编辑器偶发在退出阶段于 ANGLE `ScopedGlobalMutexLock` SIGSEGV（exit −6），与 GDScript 版 `demo-import-exit-crash.log` 同一签名；运行器记录后再导入一次。',
'- 范围：覆盖这十三个驱动（含 P5-307 的 3.4 空槽、P5-313 的 3.2 Inspector 标量属性＋3.5 提示/默认值、P5-314 的 3.3 Inspector 对象/资源属性、P5-315 的 2.5 重载＋2.6 默认参数/vararg、P5-316 的 1.13 StringName/Callable/Signal＋6.3 闭包/Callable/信号所有权、P5-317 的 2.14 `obj.method_name` 属性形态取句柄、P5-318 的 1.10 容器 API `Array<T>`/`Dictionary<K,V>` 作方法边界类型、P5-319 的 1.12 枚举作方法边界类型、P5-320 的 1.4 数学/内置结构体〔7 种〕作方法边界类型）；其余矩阵行的 C# 列仍是 [C#文档]。1.4 的生成面全量陈述（全 ~40 个 builtin）未变，本轮实测只覆盖其中 7 种的方法边界通道，其余结构体 C# 侧未逐个实跑。',
'','## 6.10 双精度 ABI 拒绝（P5-143，实跑，2026-11-07）','',
'- 源码：本机 Godot 仓库的固定提交 `cafc17a192acf67903910a68aeb3c076c0907a4b` 经 `git archive` 导出到仓库外 `godot-kotlin-abi-work/src`（原工作副本与工具锁未动；导出无 `.git`，写入一行 `.git/HEAD` 使引擎记下该提交）。',
'- 构建：SCons 4.11.1，`BUILD_NAME=kotlin_abi_test scons platform=macos arch=arm64 target=editor precision=double vulkan=no -j14` exit 0（188 s），同命令 `precision=single` exit 0（186 s）；产物 `godot.macos.editor.double.arm64`（104,210,944 B，SHA-256 `16145ca3eaee005d…`，`4.8.beta.double.kotlin_abi_test.cafc17a19`）与 `godot.macos.editor.arm64`（103,896,776 B，`146e460831e8291c…`）。',
'- 双精度：标准精度库（Debug `cd7726762a357f94…`）真实加载，见证行 `CaretInfo=72 variant=40 slot=32 real_t=double`，随后 `ERROR: engine Variant is 40 bytes but this binding\'s slots hold 32 — Kotlin not registered`；ClassDB 无 KotlinScript、脚本语言只有 GDScript；进程 exit 0、无 handle_crash。同引擎跑 Kotlin 场景：两个 `.kt` 均 `No loader found`、驱动不编译，无任何 Kotlin 代码运行，exit 0、不崩。',
'- 正对照：同源单精度与官方引擎都见证 `CaretInfo=40 variant=24 slot=32 real_t=float`、注册 KotlinScriptLanguage、`kotlin_names` 答 123、Kotlin 场景 `PHYSICS_VIRTUALS_RESULT failures=0`。',
'- 记录：`logs/development/abi-precision.json`、`abi-precision-{double,single,official}{,-scene}.log`、`abi-precision-build/`。',
'## 交付与待办','',
'- [已验收能力](COMPLETED_CAPABILITIES.md) 汇总功能范围、历史批次和运行证据。窗口与远端 CI 单独记录。',
'- [TODO](../TODO.md) 跟踪剩余事项。项目架构和验收规则见 [SPEC](SPEC.md)。']
open('docs/MACOS_SIGNOFF.md','w',encoding='utf-8').write('\n'.join(out)+'\n')
print(len(order),cnt)
