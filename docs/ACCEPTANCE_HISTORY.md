# Godot Kotlin 专项验收索引

2026-12-14 从 [TODO](../TODO.md) 迁入 170 条专项记录。每条只覆盖所述版本、入口和设备。所属工作流的剩余范围见主清单。按模块查阅[已具备能力](COMPLETED_CAPABILITIES.md)。

## 最近已验收

- [x] **P0-04／07／11／12 · FileSystem 起拖**。从文件行拖到 Inspector 原生资源选择器，错型拒绝、外部纹理引用、撤销重做及文件改色后重载均通过。[窗口、Metal 和重载](../logs/development/stable-4.8-inspector-file-drop/README.md)

- [x] **P0-04／07／11／12 · Inspector 纹理拖放**。双语原生窗口接收有效纹理，拒绝错型、自身和多文件。重做恢复原画面，改动父场景后本地副本仍独立。[交互、像素和存盘](../logs/development/stable-4.8-inspector-drop/README.md)

- [x] **P0-12 · Metal XR 抗锯齿切换**。双语与双档应用在两种线程模式下切换 2×、4× 和关闭，120 张新增画面通过逐像素核对。[复算与阻碍](../logs/development/stable-4.8-xr-msaa/README.md)

- [x] **P0-04／07／11／12 · 选择性复制外部资源**。取消勾选 Gradient 后只复制纹理，外部渐变可继续共享。已核对取消、确认、撤销重做及两种缓存模式。[窗口、Metal 与独立重载](../logs/development/stable-4.8-inspector-selective/README.md)
- [x] **P0-04／07／11／12 · Inspector 清空与递归复制**。修复原生 Clear 保留旧资源。浅复制、递归复制、取消、撤销、父场景更新和 Metal 像素均通过。[原生菜单与双语证据](../logs/development/stable-4.8-inspector-unique/README.md)
- [x] **P0-07／11 · 原生节点选择器**。取消保留原绑定，确认可选中同名子节点及可编辑实例内部节点。只读实例内部节点不会混入可选项。[双语六次弹窗与重载](../logs/development/stable-4.8-inspector-picker/README.md)
- [x] **P0-07 · Inspector 跨层同名节点**。改绑、还原、撤销和重做后精确指向目标实例。父场景更新只影响继承项。[24 个编辑状态与 24 次路径读回](../logs/development/stable-4.8-inspector-paths/README.md)
- [x] **P0-04／07／11 · Inspector 枚举别名与复合掩码**。LayoutDirection 同值选项合并、SizeFlags 组合与 PropertyUsageFlags 别名联动已通过双语点击、撤销和父场景重载。[72 个状态和 20 张图](../logs/development/stable-4.8-inspector-composite/README.md)
- [x] **P0-04／07／11 · 原生枚举与 64 位标志**。GodotError 和 LoaderFlags 的点击还原、撤销、重做、保存及父场景重载已验。精确编辑保留未知高位与符号位。修复 JVM 反例干扰并行构建和 XR 探针退出过早，双档导出与官方双语复跑通过。[对照、差异与复现](../logs/development/stable-4.8-inspector-flags/README.md)
- [x] **P0-07／11 · Inspector 继承节点引用**。Node2D 直接子节点的还原、撤销、重做与父场景改绑经过双语核对。显式路径保留，清空重开后恢复继承。[三实例对照](../logs/development/stable-4.8-inspector-nodes/README.md)
- [x] **P0-07／11 · Inspector 可空纹理与标签样式**。官方无头与后台 Metal 原生按钮双语对照通过。撤销恢复同一对象，清空保存后不随父资源变化，未编辑实例跟随更新。[40 个状态和 8 张图](../logs/development/stable-4.8-inspector-refs/README.md)
- [x] **P0-12 · Metal 双队列绘制阶段计时**。M3 Max 上两种线程模式、双语和双档应用共 64 轮测到顶点与片元阶段区间重叠，16 轮串行对照无重叠。[原生时间戳与复算](../logs/development/stable-4.8-xr-stages/README.md)

- [x] **P0-11／12 · XR 密度图跨队列同步交接**。同一 Metal 设备上，源 RID 释放后第二条队列仍可使用两张密度图。双语和双档应用共 408 张图，释放后原生对象存活数归零。[像素与生命周期证据](../logs/development/stable-4.8-xr-dual/README.md)

- [x] **P0-11／12 · Metal 双队列纹理交接**。生产端同步并释放后，接收端可读回原图和重新绘制。双语窗口与双档应用共 32 次交接，160 次像素读回一致。[交接顺序及证据](../logs/development/stable-4.8-dual-device/README.md)

- [x] **P0-04／07／11 · Inspector 数学属性还原**。仅提供判断钩子的工具脚本，16 种无提示数学属性还原到与 C# 一致的原生默认值。已核对后台点击、撤销重做、保存和更换父场景后的重载。直接查询和还原图标仍有差异。[回归与图像证据](../logs/development/stable-4.8-inspector-math/README.md)

- [x] **P0-09／P0-11 · CodeEdit 原位词语提示**。可选 4.8-stable 补丁已验改词、纵向滚动、回调改绑、全文替换、清空与释放。双语和双档应用合计 120 帧。横向滚动另有 TextEdit 和 CodeEdit 无头对照。[实跑证据](../logs/development/stable-4.8-word-hover/README.md)

- [x] **P0-12 · Metal XR 连续换图与原生释放**。同一队列连续发布 12 张图，两路异步读回不插入逐帧强制同步。双语与双档窗口共 392 张图，清理后原生对象计数归零。故意持有一张图的反例仅触发存活检查。[实跑与限制](../logs/development/stable-4.8-xr-queue/README.md)

- [x] **P0-11／P0-12 · 双视口共享 XR 纹理**。同帧换图、单独关闭副视口 VRS、移除副视口后主视口恢复，双语及两档应用两种线程模式共 200 帧通过。修复 Release 验收输出交错。[窗口与反例](../logs/development/stable-4.8-xr-viewports/README.md)

- [x] **P0-12 · XR 读者退出前撤销未交付请求**。示例按查询线程撤销，重复与跨线程撤销均拒绝。两种渲染线程模式下双语和双档共 128 帧一致，漏撤销反例检出解绑后残留。官方双档各 65 项通过。[验收与限制](../logs/development/stable-4.8-xr-cancel/README.md)

- [x] **P0-09／P0-11／P0-12 · 提示所有者和标题移位**。可选 4.8-stable 引擎已修复原位继承更新、同文案交接、隐藏与标题移位清理。双语无头复跑、六组后台窗口和 Debug／Release 应用通过，组内 120 帧逐一核对。[修复前后与发布预检](../logs/development/stable-4.8-control-hover/README.md)

- [x] **P0-12 · XR 双读者快照隔离**。修复第二个读者取走渲染线程待交付快照的问题。两种线程模式、双语和双档应用 128 帧一致，共享槽负对照检出一次错误交付。官方双档各 65 项通过。[反例和实测](../logs/development/stable-4.8-xr-readers/README.md)

- [x] **P0-12 · XR 渲染中更换纹理**。单视口连续更换八次 Metal rate map，交付并同步后释放旧 RID。两种线程模式下双语与双档应用共 128 帧一致，延迟释放反例被拒绝。[运行及退役证据](../logs/development/stable-4.8-xr-retirement/README.md)

- [x] **P0-09／11／12 · 导出应用的悬停提示**。固定悬停点复核译文、原文和恢复。三种后端、两种线程模式下 Kotlin、C# 和双档应用共 120 帧一致。[窗口、导出及清理证据](../logs/development/stable-4.8-tooltip-apps/README.md)

- [x] **P0-03／12 · Worker.execute 多行任务**。调试插桩已排除调用者帧及额外外层引用。三种合法任务均编译通过，显式非法捕获仍被拒绝。已将编译和 IR 复验加入常规检查。[编译、调试与窗口记录](../logs/development/stable-4.8-worker-debug/README.md)

- [x] **P0-12 · XR 并发发布**。同一个渲染线程查询格式后只交付对应快照中的纹理。独立发布线程切换到不匹配格式后，下一次查询拒绝交付，重新提供有效配置后恢复。Kotlin、C# 与双档应用两种线程模式均通过。[反例和 64 帧证据](../logs/development/stable-4.8-xr-publication/README.md)

- [x] **P0-05／07／11／12 · 合成器导出包**。Metal Mobile 与 Forward+ 在两种渲染线程模式下，Debug 和 Release 均通过回调、2× MSAA、停用、重启用和移除。官方无头明确要求 GPU 时按预期拒绝。 [96 帧与双档交互证据](../logs/development/stable-4.8-compositor-products/README.md)

- [x] **P0-12 · 独立渲染线程的 XR 变速着色**。帧间切换时，格式查询、纹理交付与 RID 分配及释放在同一渲染线程。双语窗口及双档应用 48 帧一致，官方双档另跑 130 个包内探针。[双线程回调和画面证据](../logs/development/stable-4.8-xr-thread/README.md)

- [x] **P0-11／12 · 导出包渲染与退出清理**。修复贴花与多表面驱动退出残留。可选模板双档通过变速着色、材质贴花、网格重建及动画空帧，17 组对照共 480 张 GPU 画面。[导出包 GPU 证据](../logs/development/stable-4.8-render-apps/README.md)

- [x] **P0-11／12 · 多面板共用快捷键**。可选引擎修复面板销毁和事件内重新限定焦点时的误触发。三个渲染后端、两种线程模式均通过 Kotlin、C# 和双档应用复验，含改键弹窗回归。[快捷键作用域证据](../logs/development/stable-4.8-shortcut-context/README.md)

- [x] **P0-07／09／11／12 · 原生快捷键弹窗**。修复可选 macOS 引擎在独立渲染线程关闭弹窗时的 Metal 崩溃。双语和双档包核对改键、按键重复、禁用、隐藏、解绑与销毁，三后端各两种线程配置通过。[复现及 96 张对照图](../logs/development/stable-4.8-shortcut-routing/README.md)

- [x] **P0-07／11／12 · 视频、纹理与控件绘制**。三种渲染器各两种线程模式，七组 Kotlin／C# 工作流和两档后台应用通过，逐帧核对 720 张图。官方无头双档各 65 个包内场景通过。[同步前后、图像及导出记录](../logs/development/stable-4.8-media-gl/README.md)

- [x] **P0-04／07／11 · 九项标量还原**。修复仅实现判断回调时七项属性错误地恢复脚本初值。普通整数、长整数、单双精度、布尔、范围整数、脚本枚举、字符串和 StringName 已核对实际点击、撤销、重做和双版本父场景重载。[双语对照](../logs/development/stable-4.8-inspector-scalars/README.md)
- [x] **P0-11／12 · 四项跨渲染器交互**。触控缩放、数组重载、方法回调与脚本换绑均通过官方双语无头检查、三种渲染模式双线程配置和两档后台应用验收。[480 张画面与行为记录](../logs/development/stable-4.8-interaction-matrix/README.md)
- [x] **P0-11／12 · OpenGL 导出应用**。Compatibility 两种渲染线程已在 Debug、Release 验证双视口切换、HUD、键盘、触控、菜单及拖放。Metal 两后端同轮复验。[应用和像素证据](../logs/development/stable-4.8-viewport-gl-apps/README.md)
- [x] **P0-11／12 · 视口切换与 HUD 隔离**。双语核对两个独立视口、切换来源、释放旧视口及只解绑精灵。Metal 双后端、两种线程模式和双档应用通过，另验 OpenGL 安全线程。共 252 帧。[像素与应用交互](../logs/development/stable-4.8-viewport-switch/README.md)
- [x] **P0-04／07／11 · 单钩子场景还原**。工具脚本只提供还原值时跟随父场景，只判断普通 Int 可还原时与 C# 一样写回 0。两种场景均已核对原生点击、撤销重做、保存与修改父文件后的重载。[修复前后和图标差异](../logs/development/stable-4.8-inspector-single/README.md)
- [x] **P0-04／07／11 · 工具脚本原生还原**。修复工具脚本的默认还原抢先采用脚本初值，继承根和场内实例现在恢复父场景值。双语对照自定义还原、越界直接写入、撤销重做和父文件变更。[失败与修复证据](../logs/development/stable-4.8-inspector-tool/README.md)
- [x] **P0-04／07／11 · 继承场景和场内实例还原**。Int 与脚本枚举经原生还原后跟随父文件更新，独立速度覆盖不变。双语核对 112 个编辑状态、16 张 Metal 截图与 48 条游戏读数。[验收记录](../logs/development/stable-4.8-inspector-inheritance/README.md)
- [x] **P0-04／07／11 · 标量还原与越界存档**。普通场景四个属性经双语原生还原后无残留覆盖。越界 Int 和脚本枚举已有提示，已对照独立进程读回差异。[操作、存档与重载](../logs/development/stable-4.8-inspector-revert/README.md)
- [x] **P0-04／07／11 · Inspector 非空对象列表警告**。编译表识别非空元素，提示首个空槽，支持修正、撤销、重做和切换目标。官方双语无头、后台原生按钮和独立进程重载已验。运行时继续拒绝向非空列表写入含空值的数组。[报告与截图](../logs/development/stable-4.8-inspector-slot-warning/README.md)

- [x] **P0-04／07／12 · 可空对象槽位存档与显示**。文本和二进制场景重载保留空槽、别名和顺序，节点重新指向新树。官方双语无头、双档应用、80 张 Metal 帧通过。[适用范围](../logs/development/stable-4.8-slot-roundtrip/README.md)

- [x] **P0-07／11／12 · 按住双指时改变子视口布局**。两指交叉、单指取消、复用索引及同控件独立释放通过官方双语无头和可选双档 Metal 应用验收。80 帧逐像素复核。实体触屏另验。[证据](../logs/development/stable-4.8-touch-resize/README.md)

- [x] **P0-07／P0-11／P0-12 · 方法回调身份**。无参、单 Long 方法可重复取回并断开，独立闭包分别执行。官方双语对照 342 行相同、30 行已知差异。可选双档应用的两种 Metal 后端及线程模式已验。[记录](../logs/development/stable-4.8-method-callback/README.md)

- [x] **P0-07／P0-11／P0-12 · 双档应用内跨脚本换绑**。两档各通过点击拖放、四组 Metal 换绑及清理。40 帧核对双语参考与背景区域。[包内证据](../logs/development/stable-4.8-script-rebind-apps/README.md)

- [x] **P0-07／P0-11／P0-12 · 按钮跨脚本换绑**。双语同一按钮连续点击、错型替换、重绑和释放已验。八个后台 Metal 窗口与两个官方无头对照通过。[记录](../logs/development/stable-4.8-script-rebind/README.md)

- [x] **P0-07 · 按基类借用派生脚本**。同实例、错型、负索引、换绑与释放通过官方 C# 对照和双档导出。原先仅检查标记名的差异行已改为逐项核对完整值和次数。[证据](../logs/development/stable-4.8-cross-script/README.md)

- [x] **4.8-stable 完整无头回归**。修复压力场景后从头连续通过 8 步，Debug 和 Release 各 65 项，官方 C# 共享探针 36 项、专项 209 组。[验收及限制](../logs/development/stable-4.8-main-ci/README.md)

- [x] **P0-07／11／12 · 小地图和 HUD 共用离屏纹理**。两种 Metal 后端和两种渲染线程模式下，Debug、Release、Kotlin 和 C# 的 128 帧逐像素核对通过。[导出应用及压力场景](../logs/development/stable-4.8-viewport-apps/README.md)

- [x] **P0-09／11／12 · 按钮动态快捷键**。可选引擎修复改键后悬停提示停留在旧值的问题。两种 Metal 后端核对 Kotlin、C# 和双档应用截图，官方双档各通过 65 项包内探针。[验收记录](../logs/development/stable-4.8-button-shortcut-tooltip/README.md)

- [x] **P0-07／P0-11／P0-12 · 本地 GPU 设备与导出**。可选 Metal 补丁修复空帧关闭时缺少完成信号。双语计算、异步纹理读回、两档应用与两种渲染线程模式已验收。[证据](../logs/development/stable-4.8-metal-empty-fence/README.md)

- [x] **P0-07／P0-11／P0-12 · 交互与 Metal 组合**。九组后台窗口对照通过。双档导出在两个 Metal 后端复验连线吸附、目标失效、纹理读回与释放。[窗口与导出证据](../logs/development/stable-4.8-interaction-profile/README.md)

- [x] **P0-07／P0-09／P0-12 · 文件资源预览**。可选编辑器修复脚本预览插件启停、重开后磁盘旧图与空结果残留，核对原生渐变、网格和 FileSystem 悬停。[对照与证据](../logs/development/stable-4.8-preview-path/README.md)

- [x] **P0-07／P0-12 · 资源预览插件重新启用**。修复可选编辑器中旧缩略图和空结果跨注册残留。双语在 Metal 两后端复验同一资源、撤销与热缓存。[修复前后证据](../logs/development/stable-4.8-preview-refresh/README.md)

- [x] **P0-07／P0-12 · 编辑器资源预览**。可选 stable 编辑器未启用测试调度，双语在两个 Metal 后端的直接、自动、拒绝和回退路径、缓存与注销均通过。官方无头仅验证注册边界。[28 张读回图和记录](../logs/development/stable-4.8-preview-pair/README.md)

- [x] **P0-11／12 · 同源 Metal 引擎与应用交付**。16 个补丁按依赖组合，70 次组合窗口、52 次旧行为窗口与 16 次官方无头对照通过。另验双档应用的点击、快捷键、部分与完整 mip 读回和释放，20 张帧与双语参考一致。[验收与复跑](../logs/development/stable-4.8-metal-profile/README.md)

- [x] **P0-09／11／12 · 导出应用菜单动作与 GPU 画面**。可选引擎修复重排后快捷键误触禁用项。Debug 和 Release 的四次后台应用运行通过，12 张完整画面与同后端 Kotlin 和 C# 一致，两档详细导出均未发现名称残留。[验收记录](../logs/development/stable-4.8-menu-actions/README.md)

- [x] **P0-09／11 · 游戏内同名菜单**。可选引擎按弹出节点身份保留提示、隐藏和禁用状态，原位刷新和重新悬停通过。双语双后端共 8 组菜单栏对照和 8 组标签页与弹出菜单回归。[失败复现与修复证据](../logs/development/stable-4.8-menu-bar-tooltip/README.md)

- [x] **P0-11／12 · 可选引擎快速退出**。修复编辑器销毁后延迟文档回调启动扫描的问题，三组共九次无头退出、四种延迟回调、后台 Metal 两种渲染模式及缓存重开通过。[复现和验收](../logs/development/stable-4.8-editor-quick-exit/README.md)

- [x] **P0-07／11／12 · 扩展卸载与元数据**。双档导出未回收名称各从 3735 降至 0。官方八组双语元数据、双档各 65 项包内探针、后台 Metal 两种渲染模式通过。[验收证据](../logs/development/stable-4.8-metadata-shutdown/README.md)

- [x] **P0-07／11／12 · 双档应用交互**。官方模板两档各 65 个探针通过。后台应用双档在 Metal Mobile 和 Forward+ 验证精确拖放、焦点回退与双指操作，并与双语窗口逐帧核对。[导出和交互证据](../logs/development/stable-4.8-integrated-input/README.md)

- [x] **P0-07／11／12 · 子视口双指输入**。可选引擎在 Metal 双后端验证 Kotlin 与 C# 的 GUI 回调、双指交叉拖动、取消、索引复用与释放。官方无头复现边缘按空。[专项证据](../logs/development/stable-4.8-subviewport-touch/README.md)

- [x] **P0-07／09／11／12 · 拉伸子视口边缘输入**。可选引擎修复不可整除尺寸下可见像素无法悬停或点击的问题。Kotlin 与 C# 在两种 Metal 后端核对焦点、越界拒绝及释放。[实测证据](../logs/development/stable-4.8-subviewport-stretch/README.md)

- [x] **P0-07／11 · 菜单键盘焦点回退**。可选 4.8-stable 引擎在显式焦点路径已失效时恢复自动导航。Kotlin 和 C# 对照 Tab、Shift+Tab、方向键，验证删除、错型、隐藏、同路径重建和焦点信号释放。 [真实窗口证据](../logs/development/stable-4.8-keyboard-focus-fallback/README.md)

- [x] **P0-05／07／12 · CompositorEffect 与 MSAA 颜色附件**。Kotlin 与 C# 在 Metal 两个后端和两种渲染线程模式验证真实后透明回调，覆盖原生场景颜色附件、2× MSAA 已解析层、停用、重新启用、移除与释放。 [双语窗口和官方无头对照](../logs/development/stable-4.8-compositor-callback/README.md)

- [x] **P0-05／07／12 · SubViewport 离屏画面**。双语 Metal 实测同一个 ViewportTexture 同时供 Sprite2D 和 HUD 使用，涵盖单帧刷新、保留旧帧、缩放、清屏、恢复和解绑。可选引擎修复独立渲染线程退出后的设备清理，官方版待上游更新后复验。本轮官方 Debug／Release 各通过 65 项包内探针，PCK 一致。 [窗口像素与退出证据](../logs/development/stable-4.8-viewport-render-target/README.md) · [导出证据](../logs/development/stable-4.8-viewport-render-target/exports.json)

- [x] **P0-05／07／11 · GraphEdit 悬停回调改动端口**。可选 4.8-stable 引擎在回调返回后重新核对节点、端口、连接规则和命中。后台 Metal 的 Kotlin 与 C# 对照验证拒绝误连，以及配置复原后正常拖线。官方版待上游复验。 [窗口与信号证据](../logs/development/stable-4.8-graph-drag-callback/README.md)

- [x] **4.8-stable 本轮全量无头回归**。按失败点续跑完成各阶段，Debug／Release 各 65 项包内探针通过。官方 .NET 同工作流通过 36 项共享探针和 209 组对照，其中两组在最终候选上单独复跑。 [分段回归与产物证据](../logs/development/stable-4.8-graph-drag-targets/full-ci.json)

- [x] **P0-01／02 · 4.8-stable 构造器引用**。官方无头 CodeEdit 复验主构造器与重载次构造器的导航、补全、悬停和歧义拒绝。源码引用使用锁定编译器的 FIR 检查。 [专项证据](../logs/development/stable-4.8-graph-drag-targets/README.md#构造器引用回归)

- [x] **P0-05／07／11 · 4.8-stable GraphEdit 拖线**。可选引擎在松手时重新命中端口。Kotlin 与 C# 在后台 Metal 窗口验证双向拖线、目标移除或禁用、滚动、有效松手位置和同名起点替换。官方版随上游更新复验误连。 [窗口与信号证据](../logs/development/stable-4.8-graph-drag-targets/README.md)

- [x] **P0-05／07／11／12 · 4.8-stable GraphEdit 持久连线**。可选引擎在端点或端口缺失时保留连线数据，挂起画布、缩略图和命中，恢复后按当前布局重建。普通连线清理也通过。 [窗口与数据证据](../logs/development/stable-4.8-graph-wire-lifecycle/README.md)

- [x] **P0-07／09／11／12 · 4.8-stable GraphEdit 连线高亮**。可选引擎在滚动、缩放及移动节点后重算鼠标原位命中。双语 Metal 窗口核对实际高亮与删除后的清理。 [原生窗口证据](../logs/development/stable-4.8-graph-connection-hover/README.md)

- [x] **P0-07／09／11 · 4.8-stable 富文本链接悬停**。双语后台窗口验证滚动后结束旧链接、进入新链接，清空后结束悬停。回调内清空时被移除项无进入事件。 [原生窗口证据](../logs/development/stable-4.8-rich-link-hover/README.md)

- [x] **P0-07／09／11 · 4.8-stable 富文本图标提示**。可选引擎在后台真实窗口刷新鼠标原位的图标文案，双语验证其他键保护、清空回退、滚动重命中和释放。 [原生窗口证据](../logs/development/stable-4.8-rich-image-tooltip/README.md)

- [x] **P0-04／05／07／12 · 4.8-stable 部分 mip 链读回**。可选引擎对合法的部分 RD mip 链交付原始基础图，完整链保留各级，GPU 仍可采样已有层级。普通和独立渲染线程的双语 Metal 验收通过。 [窗口与读回证据](../logs/development/stable-4.8-rd-partial-mips/README.md)

- [x] **P0-04／05／07／12 · 4.8-stable RD 图像通道与实时读回**。可选引擎修复二维及数组的 BGRA8 通道，并从真实编辑器验证 RD 原地更新能读到新像素。普通 ImageTexture 更新仍通过。 [双语窗口与编辑器证据](../logs/development/stable-4.8-rd-image-readback/README.md)

- [x] **P0-04／05／07／12 · 4.8-stable RD 体积纹理读回**。可选引擎按 mip 和深度顺序返回 RGBA8/BGRA8 的图像切片。双语核对逐字节结果、仅采样源拒绝读回、换源与清理。 [窗口与 GPU 对照](../logs/development/stable-4.8-rd-volume-readback/README.md)

- [x] **P0-05／07／12 · 4.8-stable RD 纹理替换拒绝**。可选引擎在 Metal 双后端及两种渲染线程下拒绝四种不兼容输入，保留句柄和画面并释放失败候选。 [双语对照](../logs/development/stable-4.8-rd-texture-validation/README.md)

- [x] **P0-05／07／12 · 4.8-stable 持续绑定的 RD 材质纹理**。五类采样器在空源及重新绑定时正确绘制。双语在两个 Metal 后端、两种渲染线程模式对照通过。 [材质实跑](../logs/development/stable-4.8-rd-texture-material/README.md)

- [x] **P0-05／07／12 · 4.8-stable 全局 RenderingDevice 纹理**。双语验证实际采样、原地计算写入、源替换、清理和独立线程顺序。 [Metal 双后端证据](../logs/development/stable-4.8-rd-texture-bridge/README.md)

- [x] **P0-09／11 · 4.8-stable 标签页和游戏弹出菜单提示**。Metal Mobile 和 Forward+ 双语验证当前项更新、布局变化、关闭及清理，截图一致。 [窗口对照](../logs/development/stable-4.8-tab-menu-tooltip/README.md)

- [x] **P0-09／11／12 · 4.8-stable 多列 Tree 提示**。在后台 Metal 双后端，Kotlin 和 C# 核对单元格、列标题及行内按钮提示，布局变化后跟随当前行，清空时关闭。 [窗口对照](../logs/development/stable-4.8-tree-tooltip/README.md) · [官方全量回归与门禁复跑](../logs/development/stable-4.8-tree-tooltip/full-ci.json)

- [x] **P0-09／11／12 · 4.8-stable 运行时 ItemList 提示**。可选引擎在保持鼠标原位时刷新命中项。Metal Mobile 与 Forward+ 验证更新、改名、重排、滚动和删除，Kotlin 与 C# 对应截图一致。 [游戏窗口证据](../logs/development/stable-4.8-item-list-tooltip/README.md)

- [x] **P0-09／11 · 4.8-stable 场景树节点提示**。真实原生提示在节点描述变更后刷新，批量编辑保留每行最后的描述，删除与切换场景清理旧提示。 [窗口证据](../logs/development/stable-4.8-scene-tree-tooltip/README.md)

- [x] **P0-05／07／12 · 4.8-stable 异步纹理 mip 读回**。可选引擎修复最小 mip 块尺寸。Metal Mobile 与 Forward+ 各通过 Kotlin 和 C# 的层、体积纹理、分块和 BC3 逐字节读回、更新及释放。 [GPU 对照](../logs/development/stable-4.8-texture-async-mip-readback/README.md)

- [x] **P0-05／07／12 · 4.8-stable 本地 RenderingDevice 所有权**。Kotlin 与 C# 各自在 Metal 双后端关闭计算设备。Kotlin 已验创建线程、跨线程拒绝、异常清理、外部释放与借用设备保护。官方双引擎无头核对不可用路径。 [生命周期证据](../logs/development/stable-4.8-local-rendering-device/README.md)

- [x] **P0-04／05／07／12 · 4.8-stable GPU 计算缓冲区读回**。真实 Metal Mobile 和 Forward+ 的 Kotlin 与 C# 结果逐字节一致。覆盖 128 字节和 8 KiB 工作负载、完整及分段读回、错型拒绝和 GPU 句柄释放。 [双语 GPU 证据](../logs/development/stable-4.8-metal-compute-readback/README.md)

- [x] **P0-05／11 · 4.8-stable MovieWriter 文件过滤项**。可选引擎的真实项目设置窗口验证注册后出现单一自定义扩展名，释放并重开后恢复内建格式。 [窗口证据](../logs/development/stable-4.8-movie-writer-editor-filters/README.md)

- [x] **P0-05／12 · 4.8-stable 脚本 MovieWriter 录制**。Kotlin 与 C# 从项目启动进入真实 Metal 录制，四帧图像、音频样本和结束摘要通过，提前及录制中释放安全，原生 AVI 通过。 [补丁和录像证据](../logs/development/stable-4.8-script-movie-writer/README.md)

- [x] **P0-09／11 · 4.8-stable Inspector 资源悬停**。真实后台窗口验证 Kotlin 资源路径和类型，指针静止时替换能更新原生提示，清空会关闭提示。 [补丁前后对照](../logs/development/stable-4.8-inspector-resource-hover/README.md)

- [x] **P0-12 · 4.8-stable XR Metal rate map**。真实 Forward Mobile 核对错格式拒绝、实际绘制变化、空 RID 回退和注销。可选引擎修复释放告警，Kotlin 与 C# 六帧一致。 [首次复现与修复证据](../logs/development/stable-4.8-xr-vrs-metal/README.md)

- [x] **P0-04／12 · 4.8-stable 多表面材质 GPU**。Metal 双后端及 Compatibility 通过基础材质、实例覆盖及 ImporterMesh 重建前后的画面核对，Kotlin 与 C# 在每个后端六帧一致。 [窗口与像素证据](../logs/development/stable-4.8-surface-material-gpu/README.md)

- [x] **4.8-stable 同批全量无头回归**。8 个阶段均通过。Debug／Release 分别通过 65/65 项包内探针，官方 .NET 对照通过 36 项共用运行时探针。 [本批全量证据](../logs/development/stable-4.8-structured-text-dispatch/README.md#同批全量无头回归)

- [x] **P0-05／07 · 4.8-stable 结构化文本公开派发**。可选引擎下 Kotlin 和 C# 从公开入口验证 Unicode 文本范围、类型化空数组、原生回退及对象释放。Kotlin 拒绝不覆盖全文的范围。 [派发与官方边界](../logs/development/stable-4.8-structured-text-dispatch/README.md)

- [x] **P0-08 · GridMap 自定义替换**。4.8-stable 可选引擎提供原生菜单注册。Kotlin 动作替换选中格、保留未匹配与未选中格，可撤销和重做。清空选择、注销及失效回调的菜单清理通过，Metal 回读与格子状态一致。官方版安全拒绝注册。 [窗口与 GPU 证据](../logs/development/stable-4.8-gridmap-replacements/README.md)

- [x] **P0-01／11 · CodeEdit 模板内成员调用与运算**。真实窗口验证命名实参重载、安全调用及算式属性读取，提交只改成员名。错型参数、歧义重载和引号内字面文本均拒绝。 [窗口与编译器证据](../logs/development/stable-4.8-codeedit-template-call/README.md)

- [x] **P0-01／11 · CodeEdit 多美元模板与成员读取**。真实窗口验证仅在满足美元计数时补全，额外美元保持为原文。花括号内直接和安全访问的属性须经编译器核验，错型接收者拒绝，确认可撤销。 [窗口与无头证据](../logs/development/stable-4.8-codeedit-rich-template/README.md)

- [x] **P0-01／11 · CodeEdit 原始字符串与花括号模板**。可选引擎从闭合原始字符串以及花括号里的单独标识符提供补全，真实窗口验证括号、其他行及引号保留，整次编辑可撤销。 [窗口与拒绝证据](../logs/development/stable-4.8-codeedit-raw-template/README.md)

- [x] **P0-01／11 · CodeEdit 简单字符串模板**。可选引擎按显式范围匹配候选，闭合与未闭合普通字符串均只替换美元模板的标识符。保留引号和字面文本，普通文本与转义美元安全拒绝。 [窗口与无头证据](../logs/development/stable-4.8-codeedit-string-template/README.md)

- [x] **P0-01／11 · CodeEdit 带反引号的具名参数**。可选引擎按词替换函数与注解参数名，保留前后词、反引号和其他参数，整次编辑可撤销。错型实参及旧版引擎不能安全替换的词尾保持拒绝。 [窗口和无头证据](../logs/development/stable-4.8-codeedit-quoted-label/README.md)

- [x] **P0-01／11 · CodeEdit 普通标识符范围替换**。可选引擎逐项携带显式单行范围。真实窗口回车和 Shift+Tab 都只替换完整标识符，保留后续表达式，整次操作可撤销。拒绝越界、多光标、光标变化和过期文本。 [范围验收](../logs/development/stable-4.8-codeedit-completion-range/README.md)

- [x] **P0-01／11 · 4.8-stable CodeEdit 窗口键盘补全**。后台原生窗口通过请求、候选选择、确认、撤销、取消和词尾替换，保留后续表达式。词中保持安全拒绝，磁盘源码未改。 [窗口和无头证据](../logs/development/stable-4.8-codeedit-completion/README.md)

- [x] **P0-04／07／12 · 4.8-stable 三维纹理切片交付**。官方无头验证切片类型、PNG 保存重载、拒绝和引用释放。Metal Mobile 和 Forward+ 将 Kotlin／C# 的切片上传到 ImageTexture3D 并逐像素对照，拒绝时保留旧纹理，恢复后两层交换，最后清空并释放。 [纹理交付证据](../logs/development/stable-4.8-volume-texture-metal/README.md)

- [x] **P0-05／07／12 · 4.8-stable 材质与贴花纹理清空**。官方双引擎无头通过替换、空值、相邻槽保护、序列化和释放。可选引擎修复 Metal 贴花清空后的旧纹理，Mobile 和 Forward+ 与 C# 画面一致，发光贴花保留。 [复现和修复证据](../logs/development/stable-4.8-render-texture-clear/README.md)

- [x] **P0-05／07／12 · 4.8-stable VisualShader 自定义代码**。官方双引擎无头核对端口、生成、移除和释放。后台 Metal 验证材质使用自定义代码、实时修改常量、移除节点后恢复，Kotlin 和 C# 三帧逐像素一致。 [Metal 与官方无头证据](../logs/development/stable-4.8-visual-shader-metal/README.md)

- [x] **P0-05／07／12 · 4.8-stable StyleBox 页签绘制**。官方双引擎无头验证竖直翻转回调和释放。后台 Metal 验证顶部原样、底部采用返回矩形翻转、自定义样式替换与恢复、销毁后清屏。Kotlin 和 C# 四帧逐像素一致。 [Metal 与官方无头证据](../logs/development/stable-4.8-stylebox-metal/README.md)

- [x] **P0-05／07 · 4.8-stable 字体导入验证回调**。官方 Kotlin 与 .NET 编辑器均从真实 WOFF2 导入派发 `_font_validate`，通过接受、拒绝、恢复和句柄释放。后台 Metal 字形像素一致。 [字体导入与渲染证据](../logs/development/stable-4.8-font-validation/README.md)

- [x] **P0-07／09 · 运行时 Control 提示框跨语言对照**。后台真实窗口通过自定义、原文与翻译渲染、拒绝、移出和回收，三种图像的 SHA-256 在 Kotlin 与 C# 一致。官方普通版和 .NET 无头对照通过。 [窗口及官方证据](../logs/development/stable-4.8-metal-control-tooltip/README.md)

- [x] **P0-07／12 · Metal 视频像素跨语言对照**。Kotlin 与 C# 在同一 Apple M3 Max 上读回一致的两帧 RGBA，清空流后均渲染透明。C# 的视频调度与已签名官方 .NET 引擎无头输出一致。 [GPU 与无头证据](../logs/development/stable-4.8-metal-video-csharp/README.md)

- [x] **Kotlin 预览工作线程与 Metal 像素**。正式版可选引擎通过正常预览线程调度、缓存纹理渲染、缩略图和元数据、注销及重载和停机取消。正式版无头工作线程、idle 和官方版拒绝对照同时通过。 [GPU 与无头证据](../logs/development/stable-4.8-kotlin-preview-metal/README.md)

- [x] **Inspector 原生窗口与场景重开**。资源与节点选择、复杂属性编辑、撤销／重做通过后台真实窗口。官方引擎无头读回所保存的场景，核对 Kotlin 值和资源释放。 [窗口与回放证据](../logs/development/stable-4.8-native-inspector/README.md)

- [x] **CodeEdit 后台悬停**。真实窗口内悬停 Kotlin 调用，显示作者源码行。移出隐藏，依赖别名变化后清除过期提示并显示新声明，当前未保存编辑与磁盘源码保全。 [窗口与官方无头证据](../logs/development/stable-4.8-codeedit-hover/README.md)

- [x] **后台 FileSystem 提示框与原生 Connections**。两轮 Kotlin 提示框成功显示和回收，原生连接和方法选择窗口保持后台。保存后的场景在官方引擎无头回放，Kotlin 接收器收到一次信号。 [窗口与回放证据](../logs/development/stable-4.8-native-pointer/README.md)

- [x] **P0-15 · 4.8-stable 全量无头复验**。Kotlin/Native 门禁、完整无头覆盖、Debug／Release 标准导出、示例及官方 C# 同工作流对照通过。双档导出各运行 65 个包内探针。 [正式版验收证据](../logs/development/stable-4.8-baseline/README.md#全量无头回归)

- [x] **P0-02 · 条件分支先调用再返回可调用值**。超预算项目的 if／when 分支先执行一条已证明的调用再返回函数值时，CodeEdit 可准确定位 Int 重载。前置调用实参错型或候选缺失时拒绝，草稿与磁盘内容保全。 [无头证据](../logs/development/beta3-p0-main-branch-call-numeric-watch-dictionary/manifest.json)

- [x] **P0-03 · 打包数值 Watch 拒绝有损窄化**。终端调试器保留字节和 Int32 的合法端点，以及 Float32 的已表示值和原有无穷大。字节与 Int32 越界、浮点或向量分量转换溢出时拒绝显示错误快照。五个停点的 68 项 Watch 通过。 [无头证据](../logs/development/beta3-p0-main-branch-call-numeric-watch-dictionary/manifest.json)

- [x] **P0-04／07 · Inspector 剪贴板字典脚本约束**。两端验证保留 GDScript 约束的键和值及释放行为。Kotlin 在键或值解绑、或约束引用已释放时拒绝回写并保留原剪贴板。其他脚本语言仍由已有的原生检查处理。 [无头证据](../logs/development/beta3-p0-main-branch-call-numeric-watch-dictionary/manifest.json)

- [x] **P0-05／07 · 生成 API 的 Float32 参数**。依据官方 API 元数据在生成的 Float32 方法及属性写入前拒绝有限值转换为无穷大的溢出。官方双引擎对照验证正常舍入、负零、显式无穷大、NaN、最大有限值及真正 Float64 的精度。 [无头证据](../logs/development/beta3-p0-main-branch-call-numeric-watch-dictionary/manifest.json)

- [x] **P0-02 · 模板内 when 结果的重载跳转**。超预算 CodeEdit 在普通和嵌套插值中可沿 when 分支的结果定位准确的 Int 扩展重载。分支类型不兼容或候选遗漏时仍拒绝，源文件保持原样。 [无头证据](../logs/development/beta3-p0-main-template-branches-watch-text-schema/manifest.json)

- [x] **P0-03 · 名称、路径与打包文本 Watch**。保留合法 StringName 和 NodePath 的原生类型，对名称、路径、打包字符串与映射键拒绝会被原生转换截断或超预算的文本。五个停点共通过 58 项检查，原脚本结果保全。 [无头证据](../logs/development/beta3-p0-main-template-branches-watch-text-schema/manifest.json)

- [x] **P0-04／07 · Inspector 剪贴板 GDScript 数组约束**。两端在复制回写时保留实际基类 Script、派生对象、空槽和别名。Kotlin 另验元素脚本解绑或约束引用释放时拒绝回写并保全剪贴板，解析失败时相邻资源可释放。 [无头证据](../logs/development/beta3-p0-main-template-branches-watch-text-schema/manifest.json)

- [x] **P0-05／07 · 打包整数参数位宽**。生成绑定在派发前校验 PackedByteArray、PackedInt32Array 和相应行，拒绝截断。真实 StreamPeerBuffer、NavigationMesh 和 GLTFState 验证合法端点、原生类型与非法输入下的状态保全。生成 API 清单通过。 [无头证据](../logs/development/beta3-p0-main-template-branches-watch-text-schema/manifest.json)

- [x] **P0-02 · 字符串模板内带转换的调用跳转**。官方 beta3 的超预算 CodeEdit 在普通模板和原始模板内均可沿经过显式或安全类型转换的接收者，跳到准确的 Int 扩展重载。错型实参和遗漏候选保持拒绝，源文件未变。 [无头证据](../logs/development/beta3-p0-main-template-calls-watch-clipboard-objects/manifest.json)

- [x] **P0-03 · 普通文本 Watch**。普通字符串和 Char 的 Watch 与嵌套容器共用有界转换规则。官方 beta3 拒绝含 NUL、前导 BOM、孤立代理项或过长文本，保留合法 Unicode 和内部 U+FEFF；五个停点共通过 47 项检查。 [无头证据](../logs/development/beta3-p0-main-template-calls-watch-clipboard-objects/manifest.json)

- [x] **P0-04／07 · Inspector 剪贴板原生资源数组**。官方 Godot 的 Array[Resource] 原生类约束、空槽和重复资源身份在剪贴板快照及回写中保留。两端通过源数组清空后的独立快照，Kotlin 验证释放后回写拒绝，并验证拒绝脚本约束数组后相邻资源可释放。 [无头证据](../logs/development/beta3-p0-main-template-calls-watch-clipboard-objects/manifest.json)

- [x] **P0-05／07 · RichTextLabel 内嵌图尺寸更新**。Kotlin 的 updateImage 可传入 null 纹理以修改命中键的尺寸。与官方 .NET 对照验证真实布局变化、原图保留、未知键隔离、随后的纹理替换和释放。生成 API 清单核对通过。 [无头证据](../logs/development/beta3-p0-main-template-calls-watch-clipboard-objects/manifest.json)

- [x] **P0-02 · 字符串模板内属性跳转**。超预算 CodeEdit 在普通字符串及原始字符串内可准确导航到模板表达式中的属性声明，覆盖安全类型转换和空安全接收者。接收者错型、候选缺失时按预期拒绝，源文件保持原样。 [无头证据](../logs/development/beta3-p0-main-template-text-watch-typed-clipboard/manifest.json)

- [x] **P0-03 · 嵌套 StringBuilder Watch**。官方 beta3 终端调试器可在数组、元组及有界映射快照中查看 StringBuilder。文本共用预算，拒绝畸形文本、前导 BOM 和自定义 CharSequence，访问器调用为零。五个停点的 38 项 Watch 通过。 [无头证据](../logs/development/beta3-p0-main-template-text-watch-typed-clipboard/manifest.json)

- [x] **P0-04／07 · Inspector 剪贴板 Array 元素类型**。已支持内建元素类型的顶层和嵌套 Array 在复制与回写时保留类型，包括空数组、精确 Int64、资源所有权与源数组清空后的独立副本。对象类或脚本约束的 Array 保留明确拒绝。 [无头证据](../logs/development/beta3-p0-main-template-text-watch-typed-clipboard/manifest.json)

- [x] **P0-05／07 · AnimatedTexture 帧清空**。Kotlin 可经公开 setFrameTexture 传入 null 清空帧槽。官方普通版和 .NET 对照核对相邻帧、帧时长、已清空纹理的释放、文本和二进制重载及重新写入。生成 API 清单核对通过。 [无头证据](../logs/development/beta3-p0-main-template-text-watch-typed-clipboard/manifest.json)

- [x] **P0-02 · 局部函数结果直接作为回调接收者**。超预算 CodeEdit 可沿回调内表达式体和块体局部函数的返回值，直接跳到准确的 Int 扩展重载。实参错型时拒绝。22 个精确跳转、8 个预期拒绝通过，保全缓冲区和磁盘。 [无头证据](../logs/development/beta3-p0-main-direct-helpers-nested-sets-xr-tracking/manifest.json)

- [x] **P0-03 · 嵌套标准集合 Watch**。官方 beta3 终端调试器可在元组和数组快照中读取受支持的标准 Set，保留迭代顺序、有界区间和空集合。超限和自定义 Set 按预期拒绝，作者访问器调用为零。四个停点共通过 82 项 Watch 检查，脚本结果不变。 [无头证据](../logs/development/beta3-p0-main-direct-helpers-nested-sets-xr-tracking/manifest.json)

- [x] **P0-04／07 · Inspector 文本转换**。批量属性编辑在原生转换前整批拒绝含 NUL 或以 BOM 开头的 String、StringName、NodePath 和打包字符串。两端八项新增拒绝通过，合法 Unicode 文本、内部 U+FEFF、撤销重做及场景保存重载通过。 [无头证据](../logs/development/beta3-p0-main-direct-helpers-nested-sets-xr-tracking/manifest.json)

- [x] **P0-05／07 · 模拟 XR 跟踪丢失和恢复**。Kotlin 和 C# 通过 XRPositionalTracker 与 XRServer 的公开入口对照 XRController3D。核对姿态失效后的变换及速度保留、跟踪状态信号、同名设备替换与注销后隔离。 [无头证据](../logs/development/beta3-p0-main-direct-helpers-nested-sets-xr-tracking/manifest.json)

- [x] **P0-02 · 回调内块体局部函数导航**。官方 beta3 无头 CodeEdit 可在带显式返回类型的块体局部函数内定位 Int 重载，并可沿该函数的返回类型定位后续成员。20 个精确跳转和 7 个拒绝通过，含跨局部函数的标签返回，草稿和磁盘保全。 [无头证据](../logs/development/beta3-p0-main-block-helpers-packed-watch-inspector-xr/manifest.json)

- [x] **P0-03 · 嵌套打包数组 Watch**。官方 beta3 终端调试器可在 Kotlin 元组、数组和有界映射内查看打包数组，保留 Variant 类型、Int64 精度、字符串和向量。元素和文本超限时拒绝整个快照。四个停点的 73 项 Watch 检查通过，原脚本结果不变。 [无头证据](../logs/development/beta3-p0-main-block-helpers-packed-watch-inspector-xr/manifest.json)

- [x] **P0-04／07 · Inspector 打包数组值域**。真实 Inspector 批量编辑在创建撤销动作前整组拒绝超出 byte 或 Int32 值域、NaN、无穷大及转换溢出。Kotlin 和官方 .NET 通过八项新增拒绝、合法边界、分组撤销重做及保存重载。两端的场景文本写入会舍入大 Float64，内存值另做精确核对。 [无头证据](../logs/development/beta3-p0-main-block-helpers-packed-watch-inspector-xr/manifest.json)

- [x] **P0-05／07 · 模拟 XR 帧跟踪**。官方 Godot 每帧派发 XRInterfaceExtension 回调。在 Kotlin 和官方 .NET 核对注册、初始化和重启后的位置、线速度、角速度及置信度，并验证停用和移除会停止更新，跟踪器可注销。 [无头证据](../logs/development/beta3-p0-main-block-helpers-packed-watch-inspector-xr/manifest.json)

- [x] **P0-02 · 回调内表达式体局部函数导航**。官方 beta3 CodeEdit 在超预算工程中可跳转回调内局部函数正文里的 Int 重载，也可沿局部函数的推断返回值定位接收者。18 个精确跳转、6 个预期拒绝通过，含函数参数越域拒绝、草稿和磁盘保全。 [无头证据](../logs/development/beta3-p0-main-local-helpers-packed-xr/manifest.json)

- [x] **P0-04／07 · Inspector 打包数组批量编辑**。接受动态和具体类型的打包数组。Kotlin 和官方 .NET 通过真实 Inspector 核对 PackedStringArray、PackedInt64Array 的精确边界值、错型与普通列表整组拒绝、分组撤销重做、保存重载和行释放。 [双引擎证据](../logs/development/beta3-p0-main-local-helpers-packed-xr/manifest.json)

- [x] **P0-05／07 · 模拟 XR 头部姿态与重定位**。官方普通版和 .NET 版从 XRServer 公开入口读取模拟姿态，核对完整旋转重置、保留高度的位置重置、信号、无主接口和生命周期清理。 [双引擎证据](../logs/development/beta3-p0-main-local-helpers-packed-xr/manifest.json)

- [x] **官方 beta3 正式验收**。主分支提交 `f0c6096e5` 在锁定的官方 Godot 4.8-beta3 与 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Debug 和 Release 分别通过 64 和 64 个导出场景，PCK 摘要一致且均无 Kotlin 源码。官方 .NET 对照通过 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵通过 115 项，异步导航通过 8 项。回调内非空断言、62 项区间 Watch、模拟 XR 触觉回调均已在整轮复验。 [原始日志与产物摘要](../logs/development/beta3-formal-f0c6096-all-ten-steps/manifest.json)

- [x] **P0-03 · 数组和元组内的区间 Watch**。官方 beta3 终端调试器可在 Kotlin 数组及 Pair／Triple 中查看有界整数步进序列和 Float／Double 区间。浮点值保留起止端点与端点开闭，嵌套区间和外层容器共用大小预算。超限数组与自定义区间按预期拒绝展开，作者访问器调用次数为 0。四个停点的 62 项 Watch 检查通过。 [无头证据](../logs/development/beta3-p0-main-nested-ranges-xr-haptics/manifest.json)

- [x] **P0-05／07 · 模拟 XR 触觉回调**。官方 beta3 两端通过模拟 XRInterface 从公开接口与 XRController3D 调用触觉回调。验证动作文本、跟踪器名称及四个 Float64 参数精确交接，无主接口时控制器不派发，恢复原主接口并在注销时清空记录。本项验收覆盖无头回调路由。 [双引擎证据](../logs/development/beta3-p0-main-nested-ranges-xr-haptics/manifest.json)

- [x] **P0-02 · 回调内非空断言导航**。官方 beta3 无头 CodeEdit 在超预算项目中可对作者回调内的 `!!` 接收者或不可变局部初始化器跳转，两处均定位实际 Int 重载。无效断言、缺失重载及越界跳转仍拒绝。完整专项通过 16 个精确跳转和五个预期拒绝，草稿和磁盘内容保全。 [无头证据](../logs/development/beta3-p0-main-callback-notnull-navigation/manifest.json)

- [x] **官方 beta3 正式验收**。冻结提交 `dabc11636` 在官方 Godot 4.8-beta3 和 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Kotlin/Native 门禁、Debug 和 Release 各 64 个产物内场景、Kotlin Dodge 示例均通过。官方 .NET 对照覆盖 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵 115 项、异步导航 8 项、未保存标签 7 项及 0／16／17 实参边界通过。Debug 和 Release 的 PCK 摘要一致，均无 Kotlin 源码。回调循环导航、53 项区间 Watch 和 RenderData 四个公开回调在整轮中复验通过。 [原始日志与产物摘要](../logs/development/beta3-formal-dabc116-all-ten-steps/manifest.json)

- [x] **P0-02 · 作者回调的 while 与 do…while 导航**。官方 beta3 的无头 CodeEdit 在超预算项目中识别作者回调内的 while 和 do…while，可准确定位成员接收者上的 Int 扩展重载。do…while 条件可解析循环体内声明的局部变量。跨回调跳转、无效条件和缺失精确候选保持拒绝，检查保留原有草稿和磁盘内容。 [真实 CodeEdit 证据](../logs/development/beta3-p0-main-callback-while-navigation/manifest.json)

- [x] **P0-03 · 浮点区间 Watch**。官方 beta3 终端调试器可查看标准 Float／Double 浮点区间的起点、包含或排除的终点和空区间状态。覆盖闭区间、半开区间和嵌套值。非有限端点与自定义区间拒绝展开，作者访问器调用次数为 0。四个停点的 53 个 Watch 检查通过，游戏脚本结果与基线一致。 [无头证据](../logs/development/beta3-p0-main-floating-ranges-render-data/manifest.json)

- [x] **P0-05／07 · RenderData 公开回调**。从 RenderData 的四个公开 getter 对照 Kotlin 和官方 .NET 的 RenderDataExtension。覆盖缓冲资源、借用的场景数据、两个不透明 RID、默认值、清空、过期对象拒绝和释放。探针使用 CPU 对象和 RID 验证回调交接。 [双引擎证据](../logs/development/beta3-p0-main-floating-ranges-render-data/manifest.json)

- [x] **官方 beta3 正式验收**。冻结提交 `6126f26be` 在官方 Godot 4.8-beta3 和 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Kotlin/Native 门禁、Debug 和 Release 各 64 个产物内场景、Kotlin Dodge 示例均通过。官方 .NET 对照覆盖 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵 115 项、异步导航 8 项、未保存标签 7 项及 0／16／17 实参边界通过。Debug 和 Release 的 PCK 摘要一致，均无 Kotlin 源码。 [原始日志与产物摘要](../logs/development/beta3-formal-6126f26-all-ten-steps/manifest.json)

- [x] **P0-01／02 · 二进制库源码重载观察窗口**。冻结 `6868f71cf` 的第 4 步在标准库和第三方库源码重载探针失败，大型依赖图通过。两个探针的观察窗口原为 19.5 秒，已对齐编辑器的 30 秒请求时限并留出分帧交付时间。无头对照将宿主真实结果延至旧观察窗之后，四个重载仍打开正确的只读声明，声明坐标和源码保全检查通过。生产请求时限未改，整轮回归待复验。 [原始失败与无头对照](../logs/development/beta3-p0-main-binary-overload-observation/manifest.json)

- [x] **P0-01／02 · 未保存标签跳转专项**。冻结 `4266741f7` 的十步执行在第 4 步停止。四路并行期间，普通文本标签位于未保存 Kotlin 标签之后时，CodeEdit 等完请求窗口仍未跳转。反向排列通过。隔离复跑两种排列均命中正确声明。七项标签专项现独立运行，编辑器限制为 60 帧，保留完整项目、请求时限、准确声明断言及超限拒绝。四个跳转正例、三个拒绝和草稿及磁盘保全全部通过。本次调整仅涉及验收调度，更新候选的十步结果待复验。 [原始失败和专项复验](../logs/development/beta3-p0-main-isolated-overlay-gate/manifest.json)

- [x] **P0-01／02 · 默认源码工作流的函数引用交付**。冻结 `0d0c56017` 的默认源码工作流在 18 秒观察窗内有函数引用未送达。锁定引擎的延迟对照让同一真实重载在 21440 毫秒跳到准确声明。探针现按现有编辑器请求时限观察补全、跳转和悬停，歧义拒绝、坐标与草稿检查保留。 [实跑证据](../logs/development/beta3-p0-main-reference-observation/manifest.json)

- [x] **P0-01／02 · 推断表达式体局部函数导航**。超预算 CodeEdit 支持省略返回类型的表达式体局部函数导航。三个用例精确定位成员、上下文扩展和捕获的重载。更窄候选遗漏时仍拒绝，并保留草稿与磁盘。 [实跑证据](../logs/development/beta3-p0-main-inferred-local-range-render-scene/manifest.json)

- [x] **P0-03 · 字符和无符号区间 Watch**。在 Godot 终端调试器读取有界 Char、UInt 和可精确表示的 ULong 区间及步进序列。覆盖倒序、空区间、边界值和嵌套容器。超预算、非法字符及超出 Godot INT 范围的 ULong 整项显示拒绝。三个停点、36 个 Watch 检查且程序结果不变。 [实跑证据](../logs/development/beta3-p0-main-inferred-local-range-render-scene/manifest.json)

- [x] **P0-05／07 · RenderSceneData 公开回调**。Kotlin 与官方 .NET 从公开 RenderSceneData getter 对照相机变换、相机投影、逐视图偏移和投影、均匀缓冲区 RID。覆盖 UINT32 最大视图索引、无覆盖时的默认值与 RID 所有权。该探针使用 CPU 所有的 RID 检查句柄往返。 [实跑证据](../logs/development/beta3-p0-main-inferred-local-range-render-scene/manifest.json)

- [x] **官方 beta3 十步无头回归和产物核对**。冻结提交 `fd46249e4` 使用锁定的官方 Godot 4.8-beta3 完成十步无头验收，全部退出 0。包含 Kotlin/Native 门禁，Debug 和 Release 各 64 个产物内场景，Kotlin Dodge 实跑，官方 .NET 对照的 36 个共享探针与报告中 209 项标为通过的专项，以及 115 项编辑器检查、8 项异步导航和 0／16／17 实参边界。两个游戏产物的 PCK 摘要一致，均无 Kotlin 源码。 [逐步退出码、日志与产物摘要](../logs/development/beta3-formal-fd46249-all-ten-steps/manifest.json)

- [x] **P0-04／05／07 · 场景导入选项的有限向量**。真实 Kotlin 场景导入器接收有限 Vector2，保持来源字典，释放返回节点。非有限 Vector2、原生 Array、非文本键与非 Dictionary 仍拒绝。两轮导入、重导入和注销均通过。 [实跑证据](../logs/development/beta3-p0-main-scene-import-vector-contract/manifest.json)

- [x] **P0-03 · reified 续行与整数键 Map 局部值**。真实 Godot 终端调试器核对 21 个停点、停点顺序和局部值。三处整数键 Map 精确报告 `{ 1: ["text"] }`。远程 Watch 的 4 个读取和 4 个边界停点通过。 [实跑证据](../logs/development/beta3-p0-main-reified-int-map-watch/manifest.json)

- [x] **P0-01／02 · 大型源码域的未保存标签导航**。编辑器 Native 编译使用与 Gradle 相同的三个 opt-in。真实 CodeEdit 在 8 个未保存标签、256,000 字符及普通文本标签的两种顺序下准确定位未保存声明。9 标签、256,001 字符、保留标记和错型实参仍拒绝。 [实跑证据](../logs/development/beta3-p0-main-overlay-native-opt-ins/manifest.json)

- [x] **P0-01／02 · 构造别名、函数值和推断工厂的精确导航核销**。真实 CodeEdit 核对直接和别名构造中函数值遮蔽、字符串模板与显式工厂的实际声明。可核验推断工厂定位到精确扩展。候选遗漏、无效实参和不支持的包限定形态仍拒绝。接收者专项的外层时限由实测引擎限额和夹具准备时间推导。 [实跑证据](../logs/development/beta3-p0-main-receiver-contracts/manifest.json)

- [x] **P0-01／02 · 超预算项目中的 Kotlin 二进制扩展别名补全**。真实 CodeEdit 在按前缀补全时把未在源码声明的别名交给 K2 解析，先排除可能冲突的源码前缀。标准库扩展别名返回精确候选，缺失导入和错误接收者保持拒绝，1,116 文件编译器图通过。 [实跑证据](../logs/development/beta3-p0-main-binary-alias-scope/manifest.json)

- [x] **P0-06 · 未跟踪文本差异在空补丁时仍可预览**。macOS 的 base64 对空 Git 输出写出单个换行。修复后可区分成功的空补丁和命令失败。官方标准版和 .NET 版均验证授权后的原生并排与统一视图、无授权隐藏、CRLF、尾部空白与无末尾换行。空索引文本、长行 UTF-8、冲突与历史专项通过。 [实跑证据](../logs/development/beta3-p0-main-empty-git-diff/manifest.json)

- [x] **P0-01／02 · try 提前退出后由 catch 产生结果的补全和跳转**。真实 CodeEdit 在 9 和 809 文件工程验证 try 主体返回或抛出、catch 继续抛出或提供结果。较大工程四项精确补全、四处定义跳转与 60 项前缀回归通过。拒绝错误实参、越域局部值和缺失候选，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-03 · 标准 Kotlin 整数区间和等差数列的作者 Watch**。官方 beta3 在真实作者断点验证 18 项 Watch，包含 Long 极值、空区间、递减步长和嵌套区间。超出 64 项时拒绝快照，源程序正常返回结果。官方 GDScript 对照通过 16 项。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-04／05／07 · OptionButton 和 PopupMenu 元数据快照写入**。Kotlin 与签名官方 C# 经真实弹出菜单快捷键触发选项，保存 StringName 字典键、嵌套打包值、精确 Int64 和资源引用。越界或引用失效的写入被拒绝，清空后资源回收。已接入正式 C# 对照门禁。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-06 · 未保存缓冲区与 Git 索引比较保留长行 UTF-8**。官方标准版和 .NET 版通过真实编辑器中的公有差异查询核对跨读取块的 UTF-8，拒绝无效 UTF-8 和 NUL，接受空索引文本。原生历史面板及编辑缓冲区面板回归通过，文件、索引与引用保持原字节。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-01／02 · 先清理再提前退出的分支补全**。真实 CodeEdit 在 9 和 809 文件工程验证 if、when 和 catch 分支先清理再返回或抛出。大工程四项菜单、四处定义跳转与 57 项前缀回归通过。拒绝越域局部值、错误实参和缺失候选，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-03 · StringBuilder 的作者 Watch**。官方 beta3 在真实缓冲池及边界断点通过 27 项 Watch。预览保留清空前后的实际文本、Unicode 和嵌套文本。超预算或无效内容显示拒绝，自定义 CharSequence 的访问器没有调用。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-04／05／07 · Animation VALUE 键的复合值写入**。Kotlin 与官方 C# 通过类型化关键帧插入、替换、保存、重载和 AnimationPlayer 离散播放。保留字典类型、打包数组、资源引用和关键帧过渡，拒绝错误轨道或已释放资源。已接入正式 C# 对照门禁。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-06 · 原生 Git 差异保留跨缓冲区的 UTF-8**。超过 65,534 字节的真实文本行将汉字分在 Godot 的两个读取块。官方标准版和 .NET 版实际 Git 历史面板和公有差异查询均保留完整原文。工作文件、索引和引用保留原字节。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

较早批次和原始验收链接见[已具备能力](COMPLETED_CAPABILITIES.md#逐项历史验收)。

## 迁移时的范围说明

以下保留 c62fb0880 的完整边界和复现链接，供开发、复验时追溯。最新优先级和关闭状态以 [TODO](../TODO.md) 为准。

### P0-03

**P0-03 · 调试器与性能分析**。按可复现的错误行、单步和局部值缺陷补齐自定义运算、区间、复合表达式及自定义或库内联的作者位置。对仍无法证明的动态除数保留安全快照，补齐其他可证明的作者位置。对新增反例复验真实远程断点、单步及副作用顺序。补超出已验显式具名和转义形参、零参数、隐式 it、有界元组解构及对象／数学值扩展接收者的存储回调、超出已验同步回调与借用 ID 规则的引擎对象、超出已验不可变数学值、对象包装、含已验数学值的有界标准 List／Map／打包数组及有界且可安全读取的标量、数学值和标准集合混合 Pair／Triple 和固定数组的非标量形参、工作线程、无同实例活动引擎帧、未能确认返回目标、仅有 IR 钩子和异步形态，以及已验不可变数学类型、Node／RefCounted 包装及有界标准集合与打包数组之外的非标量成员扩展接收者、委托、尚未核验的可见性组合与继承入口、超出已验标量、不可变数学值、Node 包装和经实测的有界 List／Map，或缺少可核验作者位置的 inline getter／setter 独立栈帧，以及尚未验收的具体引擎实例、其他动态对象和超出已验标准存储、标量和有界层级的混合容器形参快照、已核验的直接后备字段赋值、五种原生数值复合赋值及自定义原地加法之外的访问器内部表达式和续行单步。跨语言全局排序等待 Godot 提供共同栈或排序标记。补齐其他可证明的运算符独立帧及超出已验标量的局部快照。

### P0-04

**P0-04 · 容器、Inspector 与方法边界**。以实际 Godot API 签名核对更深层或混合容器，逐项记录可表达的键、值域与引擎入口。可信模式读回复合键中的非 RefCounted 对象需要引擎在失败时回滚已创建对象，或提供可核验的安全解码入口。两版官方引擎均复现了返回 NIL 后节点仍存活且无对象句柄。取得入口后验证成功时的释放责任及拒绝时的清理。[失败清理证据](../logs/development/beta3-p0-trusted-compound-failure/result.json) · 对未覆盖的容器验证错型整次拒绝、替换及置空、保存重载、销毁和所有权回收。Callable 方法目标的引擎序列化边界已有复现。[API 清单](API_SURFACE.md) · [非引用计数对象的引擎释放证据](../logs/development/beta3-p0-borrowed-compound-boundary/result.json)

### P0-05

**P0-05 · 玩法 API 与编辑器虚方法**。按 API 清单补仍缺失的虚方法入口和生命周期，核对尚未验证的手写绑定、虚方法和枚举或结构参数的原生位宽。可选 4.8-stable 引擎已修复 TextServerExtension 的公开结构化文本解析派发。官方普通版和 .NET 版仍绕过回调，待上游更新后复验。 [双引擎证据](../logs/development/stable-4.8-structured-text-dispatch/README.md) 在 Windows 等目标系统验证 ResourceLoader 实际选中对应平台的导入资源。原版资源预览的图像交付与 GPU 等待归 P0-12。Logger 注册变更与派发并发等待引擎同步保证。 MovieWriter 的可选引擎已完成 Kotlin／C# 的项目启动注册、实际 Metal 录制和释放对照。官方原版的注册时序和项目设置过滤项仍需上游复验。可选引擎的项目设置已验收重开文件选择器时刷新自定义扩展名。 [窗口证据](../logs/development/stable-4.8-movie-writer-editor-filters/README.md) [脚本录制证据](../logs/development/stable-4.8-script-movie-writer/README.md)[资源预览](KOTLIN_RESOURCE_PREVIEW.md)

### P0-01

**P0-01 · 源码索引与编辑缓冲区**。为仍缺失的补全和跳转符号形态建立真实 CodeEdit 反例并修复。可选 4.8-stable 引擎已支持普通标识符的单行候选范围，官方版继续安全拒绝词中候选。带反引号的具名参数已补齐单词范围。普通字符串中简单美元模板可安全替换，包括缺少结束引号的草稿。闭合原始字符串（含多行）和花括号内单独标识符已通过。多美元和花括号内可由源码及编译器证明的属性读取已通过。花括号内已有实参的成员调用与算式中的属性读取已通过。花括号内标准库与无源码 KLIB 的成员、标准库扩展、别名导入的 KLIB 扩展函数及通配导入的 KLIB 扩展属性已通过。原始字符串与普通模板内的换行标识符及多行成员访问已通过，行注释和嵌套块注释可与模板代码共存，替换沿用光标所在行的范围。 [注释边界验收](../logs/development/stable-4.8-codeedit-template-comments/README.md)超预算前缀保持拒绝，其他扩展形态、未核验表达式及单次替换跨越多行仍待完成。 [多行模板验收](../logs/development/stable-4.8-codeedit-template-continuation/README.md) [二进制成员验收](../logs/development/stable-4.8-codeedit-template-binary/README.md) · [扩展补全验收](../logs/development/stable-4.8-codeedit-template-extension/README.md) [范围验收](../logs/development/stable-4.8-codeedit-completion-range/README.md)[官方引擎与 4.8-stable 窗口实测](../logs/development/stable-4.8-codeedit-completion/README.md) · 核对授权源码根、尚未验证的未保存缓冲区依赖、作用域及超限拒绝。未知 ScriptEditorBase 子类拒绝已由[专用宿主与两组正对照](../logs/development/stable-4.8-tab-proof/README.md)验证，实际悬停归 P0-09。

### P0-02

**P0-02 · 调用语义与源码坐标**。最终源码采样后的非协作写入等待引擎提供原子校验与打开入口。取得入口后复验项目内和授权工作区的拒绝与缓冲区保全。对仍未覆盖的调用（包括超限或不完整限定链、未闭合或超限的模板外层调用、模板内尚未核验的复杂接收者、超出已验泛型祖先闭包的继承作用域和局部数据流、超出已验构造默认值或委托实参、属性初始化与 init 块及有界泛型作者类的表达式，含超出已验推断委托类型及标准 lazy 初始化器的 lambda 与赋值导航、超出已验直线函数体、if／when 分支及其不可变局部结果、只读循环、已验异常参数与清理块、有界泛型、函数类型注解、命名或匿名上下文参数、受控上下文函数类型与挂起调用的局部语句及声明、超出已验边界的上下文依赖、超出已验显式返回类型及返回边界的回调内块体局部函数、其他嵌套声明和复杂解构绑定、超出已验有界索引读取、显式／安全转换、五种二元算术及非空断言接收者的访问、修改运算或其他未核验表达式、捕获或超出已验单个限定 lambda 局部初始化和 Elvis 无标签提前退出的形态）、未核验的接收者（包括无法证明具体返回类型或候选闭包的工厂、含未核验属性的链、超出已验上界组合的泛型作者类、超出已验接口委托的继承或尚未核验的有参父构造成员接收者、无法核验包前缀或构造声明的限定入口、无法证明唯一绑定或其他用途的重命名构造入口以及未核验的构造实参）、仍无法核验重命名绑定、复杂限定类型或超出已验局部绑定函数值的引用数据流、超出跨行初始化证明跨度或初始化后还有表达式的引用以及显式导入、全限定顶层声明和已核验同包链之外的隐式引用、超出八段证明边界、携带未核验类型表达式的自定义集合包装、无法证明导入、同包可见性或遮蔽关系的未限定包装（包括重命名限定符与无法核验的项目外别名）、未核验类型实参或遗漏形参的泛型别名链，以及实参不明确、含未核验或超限重命名导入，或经其他未核验方式转发的函数类型别名先复现误跳或漏跳，再补齐可证明的候选闭包。保留不完整、不可见与歧义拒绝。其他平台的附件复查随相应平台环境验证。[竞态证据](../logs/development/beta3-p0-collection-prefix-workflows/README.md)

### P0-07

**P0-07 · 官方 C# 对照**。跟进[13 个探针的 30 行已核对差异](../logs/development/stable-4.8-inspector-flags/README.md)，跟进游戏运行时的默认还原查询。仅提供判断钩子时，仍需解决直接查询 NIL 与还原按钮保留的差异，避免普通赋值接受非法空值。补其他尚未验证的引用类型对照。工具脚本的越界写入维持严格拒绝，未对齐 C# 的截断与未定义枚举值。复核事件桥初始连接数及无参、单 Long 以外的方法签名。区分可修复的行为缺口与语言元数据、GC 时机。补尚未覆盖的编辑器回调和 API 工作流，复用同输入及同引擎入口，记录结果、拒绝和生命周期。复合键可信读回复验依赖 P0-04。后台 Metal 已对照 VideoStreamPlayer 的逐帧像素与流清空，以及 StyleBox 的原生页签绘制、替换和释放、VisualShader 自定义节点生成与修改，并对照 Shader 采样器数组的逐槽清空与释放、按 NodePath 配置 Sprite2D 和 HUD 纹理时的原子拒绝、替换与清空，以及 3D 网格材质覆盖与恢复。 [路径材质对照](../logs/development/stable-4.8-path-material-overrides-metal/README.md) [路径纹理对照](../logs/development/stable-4.8-path-sprite-texture-metal/README.md) [采样器数组对照](../logs/development/stable-4.8-shader-default-texture-metal/README.md) 其余图形编辑器回调和图像生命周期仍待对照。 [视频对照](../logs/development/stable-4.8-metal-video-csharp/README.md) · [C# 基线](../logs/development/stable-4.8-baseline/README.md)

### P0-06

**P0-06 · Git 工作树、冲突和远端**。补关联工作树 Pull 可证明安全的物理删目录，以及目录本身仅大小写或 Unicode 等价改名。APFS 实测表明，路径操作会移动或删除替代目录，按 inode 操作又可能删除已移到别处的原目录。目录变更须由原子入口同时核对父目录、源名和源 inode，改名还须确保目标独占。现有入口继续拒绝该目录改名与删除。[原生竞态及编辑器拒绝证据](../logs/development/beta3-p0-apfs-directory-identity/manifest.json)补 Kotlin 产物自动、无重复类告警的替换与回滚、C# 的自动构建与只重载受影响脚本（显式增量构建后官方编辑器会重载同程序集内未修改的脚本，[实跑边界](../logs/development/beta3-p0-linked-managed-rebuild/manifest.json)），以及已有撤销／重做历史的受影响标签、混合或无法预检的受影响标签（含有待更新的配置文件标签）、剩余无法核验身份的活动文档和非普通文本标签（例如解析失败会丢弃已保存数据或无法核验错误诊断的 JSON 草稿），以及其他使用外部编辑器的场景的定向刷新（含受影响 JSON 的混合标签仍缺原生脚本过滤入口），保全各标签的编辑历史。官方 beta3 的公开入口仍无法原位更新已打开 Kotlin 标签的原生时间戳。关闭自动重载且无法采用已验定向刷新时，仍需为只能走全局重载的标签提供独立入口，并核验非标准或歧义场景子资源，以及缓存既不等于可证明的已保存源码也不等于当前缓冲的内嵌脚本。全局刷新清除无关标签重做历史的行为已复现。[定向刷新复现](../logs/development/beta3-p0-submodule-split-index/targeted-reload.log)处理剩余重叠结构冲突，以及整组子模块对公共地址或非回环 IPv6 的 Git daemon、私有 IPv4 实际跨主机以及多个 HTTPS 端点经尚未覆盖的认证方式或非回环代理，以及其他未验网络配置的对象预检、跨子仓的原子更新、支持整组原子提交和回滚的持久化日志、不符合已验三或四处普通缺失子树布局时合计超过 64 个、符合该布局时超过 96 个、混有缺失结构文件或散文件时超过原计划上限、普通缺失路径与缺少见证、超出已核验布局的整体或部分结构槽混合，或待恢复子树与散文件超出已验四处独立普通父目录、嵌套父路径的发布范围存在重叠或缺可信见证，或混合布局超出已验四处独立父目录、正向或反向超过四处独立父目录或超过 96 份两侧均跟踪的异侧普通文件，或不满足此布局却超过 64 份异侧文件、同目录超过 32 份且缺失的结构祖先或结构内部目录缺少可信父证或完整路径记录、异侧结构超过三个槽、三槽恢复所需的普通父目录不能与所有异侧槽证明独立、槽之间无法证明相互独立或布局与剩余内容无法核验、目录缺失或不满足普通文件的共同跟踪条件，以及缺少任一目录可信见证的恢复、或文件内容无法核验时的恢复和续跑，并保全无法核验的文件和索引条目。嵌套结构的应用与回滚、混合暂存下无法核验父路径、无法核验结构前置项、缺少现存父目录见证或差异路径尚未匹配所选侧或位于缺失子树内的普通目录恢复、缺少同目录可信见证、超过文件上限或无法核验异侧内容时的恢复，以及缺失祖先同时包含无法核验路径时的恢复、缺少经核验原始备份且无法按原哈希重建的共享索引分片、需要不同哈希的新分片与其他暂存重建，以及跨子仓原子回滚、部分存在或无法核验的结构祖先以及其他未核验布局仍待完成。继续处理成员身份或布局无法核验的保全目录，并在对应条件具备时复验导出。逐项验证执行、拒绝或中断后用户文件、子仓、索引和引用保全。用受控对端复验跨主机 IPv6 和唯一本地地址，复验其他地址配置、未覆盖的 SOCKS 代理路由、TLS 代理的其他认证方式、非回环 TLS 代理和授权远端路径边界。[恢复条件](LINKED_PULL_RECOVERY.md) · [APFS 目录竞态复现](../logs/development/beta3-p0-linked-folded-leaf-batches/result.json) · [中断证据](../logs/development/beta3-p0-unsigned-key-rows/README.md) · [远端边界](../logs/development/beta3-qualified-navigation/vcs-refusal.json)

### P0-09

**P0-09 · 实际窗口悬停**。后台真实窗口已通过 FileSystem、CodeEdit 和运行时 Control 提示框。 可选引擎也已验富文本图标提示在更新、滚动及清空后按原位命中刷新。 [富文本证据](../logs/development/stable-4.8-rich-image-tooltip/README.md) 富文本链接的进入与结束信号已验滚动重命中及回调清空。 [链接事件证据](../logs/development/stable-4.8-rich-link-hover/README.md) GraphEdit 连线高亮已验滚动、缩放与节点移动重命中。 [连线证据](../logs/development/stable-4.8-graph-connection-hover/README.md) 可选引擎下，TabContainer 和 Godot PopupMenu 已验指针停留时的提示刷新、隐藏和清理。 [标签与菜单证据](../logs/development/stable-4.8-tab-menu-tooltip/README.md) 可选引擎下，多列 Tree 已验单元格、行内按钮和列标题刷新，以及折叠、展开、删除和清空。 [多列树证据](../logs/development/stable-4.8-tree-tooltip/README.md) 可选引擎下，运行时 ItemList 已验原生提示随说明、改名、重排、滚动和删除刷新。 [物品列表证据](../logs/development/stable-4.8-item-list-tooltip/README.md) 可选引擎的场景树节点提示可在指针静止时刷新，已核对连续修改、节点删除与切换场景。 [场景树证据](../logs/development/stable-4.8-scene-tree-tooltip/README.md) 可选引擎下，Inspector 的 Kotlin 资源提示会在指针静止时随替换刷新、随清空关闭。原版行为仍待上游复验。 [Inspector 悬停证据](../logs/development/stable-4.8-inspector-resource-hover/README.md) 运行时 Control 的自定义、原文和翻译图像与 C# 逐像素一致。现有结果采用进程内指针事件，官方版子视口边缘坐标需随上游更新复验。官方 MenuBar 同名菜单重排仍可能错配状态，修复仅在[可选引擎](../logs/development/stable-4.8-menu-bar-tooltip/README.md)验收。官方发行版仍需修复改词后的旧提示、父子提示归属及折叠标题移位后的残留，并复验按钮改键原位刷新和 Metal 独立线程下的弹窗关闭。[关闭时序证据](../logs/development/stable-4.8-shortcut-routing/README.md)实体指针和其余悬停入口仍需独立图形会话。 [FileSystem 证据](../logs/development/stable-4.8-native-pointer/README.md) · [CodeEdit 证据](../logs/development/stable-4.8-codeedit-hover/README.md) · [运行时 Control 证据](../logs/development/stable-4.8-metal-control-tooltip/README.md)

### P0-10

**P0-10 · VS Code CodeLLDB 附着与恢复**。在装有 VS Code 和 CodeLLDB 的独立图形环境，用开发签名进程验证选进程、作者源码映射、断点、继续与恢复。[本机条件](../logs/development/beta3-p0-collection-prefix-workflows/README.md)

### P0-11

**P0-11 · 原生界面与应用窗口**。后台真实窗口已通过断点槽、Kotlin 单击与拖放、原生菜单、3D Gizmo 提交及取消、Connections 原生子窗口，以及 Inspector 原生资源菜单和节点对话框。后台模板的 Debug／Release 导出包均已通过 LaunchServices 游戏窗口、单击、拖放和清理。 [应用包窗口证据](../logs/development/stable-4.8-launchservices-passive-app/README.md) 官方普通版和 .NET 版都存在面板释放后快捷键误触发、派发中修改作用域仍响应的问题，待上游修复后复验。[快捷键作用域证据](../logs/development/stable-4.8-shortcut-context/README.md) 待官方包含文档回调退出保护后，复验快速关闭。可选引擎结果见[退出证据](../logs/development/stable-4.8-editor-quick-exit/README.md)。 同名菜单 F6、隐藏拒绝、鼠标选择和销毁后的回调已在[可选双档应用](../logs/development/stable-4.8-menu-actions/README.md)复验。正式发行包的 LaunchServices 窗口仍需 Developer ID 签名与公证后复验，实体指针和系统级对话框仍需独立图形会话。实体多点输入需要触屏设备复验。 [Gizmo 证据](../logs/development/stable-4.8-gizmo-drag/README.md) · [窗口证据](../logs/development/stable-4.8-passive-desktop/README.md) · [Inspector 证据](../logs/development/stable-4.8-native-inspector/README.md)

### P0-12

**P0-12 · GPU 与视频输出**。Apple M3 Max 的真实 Metal 已通过原版网格和纹理预览、可选引擎的 Kotlin 预览工作线程与像素读回、停机等待解除、视频双帧、MultiMesh 变换、颜色与自定义分量，以及 Metal 双后端及 OpenGL Compatibility 的 Shader 采样器数组逐槽更新和 NodePath 纹理与材质交付。[双档后台应用](../logs/development/stable-4.8-media-gl/README.md) 多表面材质清空及导入网格重建已在 Metal 双后端和 Compatibility 验收。Metal 的 MovieWriter 脚本录制和原生 AVI 已实跑。 持续绑定的 ShaderMaterial 已验证五种 RD 纹理在未就绪、清空及重新绑定时的实际采样。 [材质证据](../logs/development/stable-4.8-rd-texture-material/README.md) 全局 RenderingDevice 的二维、数组和三维纹理已验 Metal 实际采样和原地计算更新。可选引擎修复旧 RID、独立线程请求顺序、主线程通知和关闭，官方原版待上游复验。 [GPU 交付证据](../logs/development/stable-4.8-rd-texture-bridge/README.md) Metal Mobile 与 Forward+ 已对照 Kotlin 和 C# 的计算着色器、同步与异步缓冲区读回及清理。 可选引擎已修复非方形和压缩纹理的异步 mip 重组，双语在 Metal 两后端复验，官方原版待上游更新后复验。 [纹理读回证据](../logs/development/stable-4.8-texture-async-mip-readback/README.md) [GPU 计算读回证据](../logs/development/stable-4.8-metal-compute-readback/README.md) [录像证据](../logs/development/stable-4.8-script-movie-writer/README.md)  [表面材质证据](../logs/development/stable-4.8-surface-material-gpu/README.md) 锁定引擎的 Metal Mobile 存在贴花清空后的旧纹理，Forward+ 会漏绘相邻发光贴花，可选渲染器补丁已双语复验，官方版需随上游更新复验。 官方引擎的 AnimatedTexture 在清空当前帧后仍显示旧纹理，独立透明代理补丁已在两个 Metal 后端与 macOS Compatibility／OpenGL 双语复验，官方版仍待上游复验。 [Compatibility 对照](../logs/development/stable-4.8-animation-blank-opengl/README.md) [动画空帧证据](../logs/development/stable-4.8-animation-blank-metal/README.md)XR VRS 的 Metal rasterization rate map 已完成真实 GPU 双语验收。清理告警已由可选补丁消除，官方版待上游复验。已通过[可选窗口与 Metal 补丁组合](../logs/development/stable-4.8-metal-profile/README.md)的双语和双档应用复验。Metal Mobile 的 safe 和 separate 模式已验证帧间同步更新时的双档原生 rate map。[双线程回调和画面证据](../logs/development/stable-4.8-xr-thread/README.md) 单渲染读者在查询期间切换配置已验。单读者切换到新图并同步后，旧 RID 已在活跃视口中安全退役。已按读者隔离待交付快照，验证真实渲染读者和工作线程读者交错访问。同一设备、同一渲染线程已验证两个视口共享纹理及独立停用。同一队列的连续换图已验证无需逐帧强制同步。同一 Metal 设备的两个队列已验证独立提交、同步后交接 RGBA8 纹理及生产端释放。同设备 XR rate map 已验跨队列同步交付与回收。同 GPU 双队列已实测顶点与片元阶段区间重叠。本机 Vulkan 加载器未找到驱动，实例创建返回 -9。[设备预检](../logs/development/stable-4.8-xr-msaa/vulkan-host.log) 跨物理设备、Vulkan attachment 格式和真机 XR 运行时仍待验证。[导出包 GPU 证据](../logs/development/stable-4.8-render-apps/README.md) 官方 4.8-stable 的独立渲染线程退出及局部设备空帧关闭告警需随上游版本复验。可选补丁已核对 Metal 双后端的设备释放。 [退出与读回证据](../logs/development/stable-4.8-viewport-render-target/README.md) [Metal XR VRS 证据](../logs/development/stable-4.8-xr-vrs-metal/README.md) [贴花证据](../logs/development/stable-4.8-render-texture-clear/README.md) [原版 Metal 证据](../logs/development/stable-4.8-passive-desktop/README.md) · [Kotlin 预览证据](../logs/development/stable-4.8-kotlin-preview-metal/README.md)

### P0-13

**P0-13 · 签名、公证与最终产物**。本机预检得到零个有效签名身份和缺失的 `godot-kotlin` 公证配置。取得 Developer ID Application 签名身份和有效公证凭据后，对同一候选双档应用签名公证，核对来源、校验值和运行结果。 [本轮发布预检](../logs/development/stable-4.8-inspector-unique/README.md#发布条件)

### P0-14

**P0-14 · Apple Silicon 远端 CI 与产物追溯**。SSH 推送已核对，GitHub CLI 尚未获得私有仓库 Actions 读取认证。已在本机双档实测[包内摘要、场景及对调拒绝](../logs/development/stable-4.8-ci-exports/README.md)。授权后核对候选提交对应的 Apple Silicon 运行、清单、工具锁、各步骤退出码及双档包摘要。 [本轮远端认证预检](../logs/development/stable-4.8-inspector-unique/README.md#发布条件)
