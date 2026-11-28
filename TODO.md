# Godot Kotlin 待办

基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（`c51ff06e8`）。范围内 **83 项，74 项完整验收、9 项部分验收**，另有 5 项范围外。数字来自逐项核销表。下列差距块按工作流组织，一个块可能对应多个矩阵行。见 [macOS 核销表](docs/MACOS_SIGNOFF.md)、[C# 对等矩阵](docs/CSHARP_PARITY_MATRIX.md) 和 [已具备能力](docs/COMPLETED_CAPABILITIES.md)。

各块先验收现有实现，再从仍有缺口的条目实施。代码进入验收前保持“待验”，通过后把行为范围、基线、退出码和原始证据移入已具备能力并更新矩阵。实跑见 [beta3 基线](logs/development/beta3-p0-p4/README.md)、[跨模块导航与 Window](logs/development/beta3-window-and-navigation/README.md) 和 [构造器、调试与场景后处理](logs/development/beta3-constructors-debug-postimport/README.md)。

## 近期已完成并验收

- [x] **源码分析和导航**。显式导入值与枚举补全、悬停失效清理、库附件中的泛型和回调构造器精确跳转及错配拒绝。[补全与悬停证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [构造器导航证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **调试器**。跨行布尔短路、局部赋值与自定义算术断点，以及可证明为奇数的 Int／Long 动态除数，均经真实远程停点验证。[短路和赋值证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [动态除数证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **API 与 Inspector**。字符串行字典支持 String、Int64、引擎枚举和位标志键，覆盖可空及非空单元、错型拒绝、保存重载和清理。[基础字典证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [枚举键证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **Git**。混合换行和裸 CR 精确合并、授权绝对路径的分支传输与子模块检出和更新。[合并证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [绝对路径证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **官方 beta3 本地回归与 C# 对照**。提交 `040f64fa` 十步无头回归、36 组 C# 共享对照和 Debug／Release 各 64 场 ARM64 验证通过。托管导出定制及固定注册集合下的 Logger 并发派发已有对照。[本地整批证据](logs/development/beta3-bounded-container-navigation-git/README.md) · [导出与 Logger 证据](logs/development/beta3-editor-workflows-consolidated/README.md)

- [x] **P0-01／02 源码证据**。索引成员变更后刷新补全，附件文件数、字节数超预算及目标不唯一时拒绝误跳。[验收](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md)
- [x] **P0-03 内联断点**。四种非末位或转发回调的局部值，以及七处实际远程停点。[验收](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md)
- [x] **P0-04／05／07 嵌套 Int64 字典**。原生方法、属性与 Inspector 覆盖四种键和单元可空性组合，同输入完成官方 C# 对照。[验收](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md)
- [x] **P0-06 分级子模块管理目录**。首次检出、更新、缓存恢复、非递归采纳及目录边界拒绝。[验收](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md)
- [x] **本轮精确候选 `00493b6a`**。十步无头回归、36 组 C# 对照和 Debug／Release 各 64 场 ARM64 实跑。[验收](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md)

- [x] **P0-01／02 补全上下文与可空附件别名**。空结果和新增跨文件候选可以刷新，可信的可空别名精确定位，等宽错配拒绝。显式点击优先于后台悬停和补全。[验收](logs/development/beta3-p0-editor-live-state-routing/README.md)
- [x] **P0-03 标准内联调试局部值**。takeIf、takeUnless 和 runCatching 经六处真实远程停点验证。[验收](logs/development/beta3-p0-editor-live-state-routing/README.md)
- [x] **P0-04 Int32 行字典**。八种键和可空性组合通过精确整数、溢出拒绝、存储及 Inspector 生命周期。[验收](logs/development/beta3-p0-editor-live-state-routing/README.md)
- [x] **P0-05／07 AStar3D 路径搜索**。实际原生回调、路由、脚本替换及清理通过官方 C# 对照。[验收](logs/development/beta3-p0-editor-live-state-routing/README.md)
- [x] **P0-06 授权 Git 相对地址**。分支传输及越界、钩子和改写拒绝。[验收](logs/development/beta3-p0-editor-live-state-routing/README.md)

- [x] **P0-02 闭合类型别名构造器导航**。泛型和回调类型精确定位，同宽附件错配拒绝。[验收](logs/development/beta3-p0-closed-types-infix-uint32/README.md)
- [x] **P0-03 自定义中缀续行断点**。真实远程断点、局部值及副作用顺序通过。[验收](logs/development/beta3-p0-closed-types-infix-uint32/README.md)
- [x] **P0-04／07 UInt32 行字典**。八种形状、精确高位、原生拒绝、Inspector 和官方 C# 对照通过。[验收](logs/development/beta3-p0-closed-types-infix-uint32/README.md)

- [x] **P0-01／02 反引号类型精确重载导航**。真实 CodeEdit 精确跳转和缺少必要类型的拒绝通过。[验收](logs/development/beta3-p0-shape-picking-assignment-quoted-navigation/README.md)
- [x] **P0-03 属性与索引赋值续行断点**。五处真实停点及局部值、顺序和空接收者控制通过。[验收](logs/development/beta3-p0-shape-picking-assignment-quoted-navigation/README.md)
- [x] **P0-05／07 2D 形状进入与退出回调**。官方 Kotlin 与 C# 拾取、拒绝、稳定性和清理一致。[验收](logs/development/beta3-p0-shape-picking-assignment-quoted-navigation/README.md)

- [x] **P0-01／02 可空局部安全调用导航**。真实 CodeEdit 的精确跳转和缺少必要类型的拒绝通过。[验收](logs/development/beta3-p0-safe-navigation-destructuring-int16-submodules/README.md)
- [x] **P0-03 带注释的解构断点**。三个真实停点和跳过分量控制通过。[验收](logs/development/beta3-p0-safe-navigation-destructuring-int16-submodules/README.md)
- [x] **P0-04／07 Short 与 UShort 行字典**。十六种形状、精确范围、Inspector 和官方 C# 对照通过。[验收](logs/development/beta3-p0-safe-navigation-destructuring-int16-submodules/README.md)
- [x] **P0-06 Git 子模块规范相对地址**。授权裸仓首检出和精确快进及拒绝控制通过。[验收](logs/development/beta3-p0-safe-navigation-destructuring-int16-submodules/README.md)

- [x] **P0-01／02 普通及可空参数接收者导航**。真实 CodeEdit 精确跳转、预算拒绝和缓冲区控制通过。[验收](logs/development/beta3-p0-parameter-composites-byte-graph/README.md)
- [x] **P0-03 多行复合条件断点**。14 处真实停点和短路、局部值及副作用顺序通过。[验收](logs/development/beta3-p0-parameter-composites-byte-graph/README.md)
- [x] **P0-04／07 Byte 与 UByte 行字典**。十六种形状、精确范围、Inspector 和官方 C# 对照通过。[验收](logs/development/beta3-p0-parameter-composites-byte-graph/README.md)
- [x] **P0-05 GraphEdit 热区与悬停回调**。真实无头合成输入验证接受、拒绝及清理。[验收](logs/development/beta3-p0-parameter-composites-byte-graph/README.md)

- [x] **P0-01／02 类型判断分支的精确导航**。真实 CodeEdit 验收参数和不可变局部变量，以及预算拒绝。[验收](logs/development/beta3-p0-smart-casts-loop-tail-int32-graph-reference/README.md)
- [x] **P0-03 循环尾局部值及作用域恢复**。真实远程三处停点和初始化控制通过。[验收](logs/development/beta3-p0-smart-casts-loop-tail-int32-graph-reference/README.md)
- [x] **P0-04／07 Int32 行字典键**。精确范围、存储、Inspector 和 C# 同输入通过。[验收](logs/development/beta3-p0-smart-casts-loop-tail-int32-graph-reference/README.md)
- [x] **P0-05／07 GraphEdit 官方 C# 同输入**。两端口、悬停接受和拒绝及清理一致。[验收](logs/development/beta3-p0-smart-casts-loop-tail-int32-graph-reference/README.md)

- [x] **P0-01／02 否定类型判断早退后的导航**。真实 CodeEdit 精确位置、缺必要类型拒绝以及缓冲区保留。[验收](logs/development/beta3-p0-early-return-inline-uint32-graph-draw/README.md)
- [x] **P0-03 带注释的内联 lambda 入口断点**。两个真实停点、前置实参求值及控制通过。[验收](logs/development/beta3-p0-early-return-inline-uint32-graph-draw/README.md)
- [x] **P0-04／07 UInt32 行字典键**。高位、存储、Inspector 和官方 C# 同输入通过。[验收](logs/development/beta3-p0-early-return-inline-uint32-graph-draw/README.md)
- [x] **P0-04／07 生成枚举键与位标志键的行字典**。枚举键 Int64 行及位标志键可空枚举行的原生方法、存储、拒绝及 Inspector 已验收。官方 C# 同输入覆盖枚举键 Int64 行方法。[验收](logs/development/beta3-enum-key-rows-submodule-forward/result.json)
- [x] **P0-05／07 GraphNode 端口绘制**。Kotlin 和官方 C# 的调用、隐藏、重绘和清理一致。[验收](logs/development/beta3-p0-early-return-inline-uint32-graph-draw/README.md)

- [x] **P0-01／02 否定类型判断后的分支和终止守卫导航**。真实 CodeEdit 精确跳转、缺类型与歧义拒绝。[验收](logs/development/beta3-p0-terminal-guards-nullable-debug-int16-peer/README.md)
- [x] **P0-03 可空接收者内联调试**。三个真实断点的调用方局部值、分支副作用及遮蔽控制。[验收](logs/development/beta3-p0-terminal-guards-nullable-debug-int16-peer/README.md)
- [x] **P0-04／07 Short 和 UShort 行字典键**。精确值、原子拒绝、持久化、Inspector 和 C# 对照。[验收](logs/development/beta3-p0-terminal-guards-nullable-debug-int16-peer/README.md)
- [x] **P0-05／07 自定义联机准入回调**。SceneMultiplayer 状态和脱离清理与官方 C# 一致。[验收](logs/development/beta3-p0-terminal-guards-nullable-debug-int16-peer/README.md)

- [x] **P0-01／02 Kotlin 导航交付前核对源码清单**。实际 CodeEdit 在新增更具体重载后拒绝旧答案并保留缓冲区。[验收](logs/development/beta3-p0-source-census-named-step-material/README.md)
- [x] **P0-03 重排命名实参的内联单步**。实际远程单步、局部值、遮蔽控制和副作用顺序通过。[验收](logs/development/beta3-p0-source-census-named-step-material/README.md)
- [x] **P0-05／07 Material 着色器查询**。两个实际引擎入口、预期警告和属性生命周期与官方 C# 一致。[验收](logs/development/beta3-p0-source-census-named-step-material/README.md)

- [x] **P0-01 精确补全交付时的过期拒绝**。实际 CodeEdit 两个时序均保留编辑缓冲区并刷新正确候选。[验收](logs/development/beta3-p0-sealed-completion-when-double-linked-checkout/README.md)
- [x] **P0-03 when 主语与内联局部值**。六处远程停点核对实时值、遮蔽及顺序。[验收](logs/development/beta3-p0-sealed-completion-when-double-linked-checkout/README.md)
- [x] **P0-04／07 有限 Double 行字典**。精确浮点值、持久化、Inspector 和 C# 代表性对照。[验收](logs/development/beta3-p0-sealed-completion-when-double-linked-checkout/README.md)
- [x] **P0-06 关联工作树显式分支切换**。实际编辑器验证两个方向、拒绝和数据保全。[验收](logs/development/beta3-p0-sealed-completion-when-double-linked-checkout/README.md)

- [x] **P0-01／02 普通补全验收与悬停身份校验**。真实 CodeEdit 核对普通补全发布、缓存、源码扫描和脚本路径变更。[验收](logs/development/beta3-p0-editor-debug-containers-vcs-rollup/README.md)
- [x] **P0-03 跨位宽整数、链式调用、内联退出及 finally 调试**。24 处远程停点核对实际局部值与执行顺序。[验收](logs/development/beta3-p0-editor-debug-containers-vcs-rollup/README.md)
- [x] **P0-04／07 Byte 和 UByte 行字典键**。精确边界、拒绝、持久化、Inspector 和代表性官方 C# 对照。[验收](logs/development/beta3-p0-editor-debug-containers-vcs-rollup/README.md)
- [x] **P0-05／07 CameraFeed、TextServer 与播放列表元数据**。四条真实引擎路径按相同输入与官方 C# 核对。[验收](logs/development/beta3-p0-editor-debug-containers-vcs-rollup/README.md)
- [x] **P0-06 关联工作树指定文件操作和目录拆分冲突**。验证授权、拒绝和主工作树、引用、索引、缓冲区保全。[验收](logs/development/beta3-p0-editor-debug-containers-vcs-rollup/README.md)

- [x] **P0-01／02 源码附件交付前重验**。真实 CodeEdit 验收宿主发布后、核验前换附件的拒绝和缓冲区保全，并核对坏附件预算。[验收](logs/development/beta3-p0-attachment-indexed-double-tile/README.md)
- [x] **P0-03 自定义索引复合赋值停点**。四处实际远程停点与原地赋值对照。[验收](logs/development/beta3-p0-attachment-indexed-double-tile/README.md)
- [x] **P0-04／07 Double 数组行**。精确边界、可空、持久化、Inspector 和代表性官方 C# 对照。[验收](logs/development/beta3-p0-attachment-indexed-double-tile/README.md)
- [x] **P0-05／07 TileMapLayer 运行时回调**。真实碰撞、拒绝、借用对象生命周期与官方 C# 同输入对照。[验收](logs/development/beta3-p0-attachment-indexed-double-tile/README.md)

- [x] **P0-06 双合并基目录拆分**。真实 Git 祖先一致接受、源分歧拒绝和用户数据保全。[验收](logs/development/beta3-p0-attachment-indexed-double-tile/README.md)

- [x] **P0-01／02 macOS 附加库源码消费前复查**。回执后的附件变更拒绝，正常保留稳定跳转和缓冲区。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)
- [x] **P0-03 标准库 repeat、Result 和 Iterable.forEach 局部值**。十三处真实远程停点核对每次调用、未执行分支与作用域。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)
- [x] **P0-04／07 Float32 数组行和字典行**。Kotlin 严格拒绝、持久化与 Inspector，以及官方 C# 共用正例。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)
- [x] **P0-04／07 Int32 数组行**。边界值、原子拒绝、持久化、Inspector 及官方 C# 同输入对照。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)
- [x] **P0-06 子模块本地祖先恢复**。实际编辑器验证三类成功、九类拒绝和引用、配置、对象保全。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)
- [x] **P0-05／07 beta3 可选 CPU 资源预览**。工作线程、idle、缓存、注销、重载和退出。[验收](logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md)

- [x] **P0-01／02 项目与授权工作区源码交付复查**。拒绝首个回执后的过期重载。 [验收](logs/development/beta3-p0-source-delivery-linked-commit-small-preview/README.md)
- [x] **P0-06 关联工作树原生面板提交**。十个真实入口用例覆盖提交与保全。 [验收](logs/development/beta3-p0-source-delivery-linked-commit-small-preview/README.md)
- [x] **P0-05 可选主线程代理小缩略图**。worker 与 idle 五类场景。 [验收](logs/development/beta3-p0-source-delivery-linked-commit-small-preview/README.md)

- [x] **P0-01／02 同文件和跨文件编译坐标校验**。十二个真实 CodeEdit 用例通过。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-01／02 授权源码根及已填实参的导入补全**。五种真实 CodeEdit 配置、15 项结果通过。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-03 Iterable.fold 续行和单步**。六处真实远程停点核对累加器、局部值与作用域。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-04／07 类型化导航轮廓**。真实 Inspector、编辑后保存、导航网格原生消费及 C# 同输入对照。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-05／07 原版二维寻路对照**。精确路径、代价回调、邻居过滤、恢复和释放。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-06 关联工作树新增和删除的原生暂存与撤回**。20 案覆盖新增删除，另有 13 案复验已跟踪修改写入前的边界。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)
- [x] **P0-05／07 预览自动小图的空图保护和官方注册对照**。可选 CPU 执行、官方 C# 与 GDScript 注册释放。 [验收](logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)

- [x] **P0-04／07 完整 ULong 非空行单元**。二维列表与字符串键行字典已验全部 64 位的方法、持久化和无符号十进制 Inspector。官方 C# 同输入覆盖字符串键行字典。 [验收](logs/development/beta3-p0-linked-push-export-options/README.md)
- [x] **P0-05／07 自定义导出预设选项**。原版编辑器验证选项、预设、警告、PCK 及注销，官方 C# 同输入。 [验收](logs/development/beta3-p0-linked-push-export-options/README.md)
- [x] **P0-06 关联工作树的授权本地裸仓传输**。Push、Fetch 和同树快进 Pull 共 29 个面板用例。 [验收](logs/development/beta3-p0-linked-push-export-options/README.md)

- [x] **P0-04／07 ULong 键与非空 ULong 行单元**。方法、原始无符号键查找、持久化、十进制 Inspector 和官方 C# 同输入。 [验收](logs/development/beta3-p0-unsigned-key-rows/README.md)

- [x] **P0-01／02 限定嵌套类型源码导航**。真实 CodeEdit 精确定位外层、中间、末端和已核对的 import as，拒绝包名与未解析限定符。 [验收](logs/development/beta3-p0-qualified-map-gltf/README.md)
- [x] **P0-03 标准库 Iterable.map／Map.map 作者断点**。直接同步回调的实际远程停点、解构局部值和顺序。 [验收](logs/development/beta3-p0-qualified-map-gltf/README.md)
- [x] **P0-05／07 glTF 自定义动画指针**。官方 Godot 和 C# 同输入实跑 GLB、取样、拒绝和注销。 [验收](logs/development/beta3-p0-qualified-map-gltf/README.md)
- [x] **P0-06 非回环 IPv4 匿名 SOCKS**。实际编辑器 Fetch、同树 Pull、源站 TLS 与拒绝保护。 [验收](logs/development/beta3-p0-qualified-map-gltf/README.md)

- [x] **P0-01／02 命名实参标签导航**。两个重载、构造器、原调用名和未保存缓冲区保全。 [验收](logs/development/beta3-p0-labels-indexed-gltf-linked/README.md)
- [x] **P0-03 标准库 Iterable.mapIndexed 作者断点**。真实远程停点、索引和解构值。 [验收](logs/development/beta3-p0-labels-indexed-gltf-linked/README.md)
- [x] **P0-04／05／07 glTF 自定义 CPU 图像导出**。官方 C# 与 Kotlin 同输入的内嵌、外部文件、回退和清理。 [验收](logs/development/beta3-p0-labels-indexed-gltf-linked/README.md)
- [x] **P0-06 关联工作树 HTTPS Fetch 和同树 Pull**。锁内引用类型复核，符号引用替换及锁超时拒绝。 [验收](logs/development/beta3-p0-labels-indexed-gltf-linked/README.md)

- [x] **P0-01／02 · CodeEdit 注解源码跳转**。无实参注解、导入别名、全限定名和使用位置目标精确定位，未改写缓冲区。不可见、歧义和标签拒绝，注解补全范围维持原合同。 [验收](logs/development/beta3-p0-annotation-filters-workflows/README.md)
- [x] **P0-03 · Iterable 筛选谓词断点**。filter 和 filterIndexed 通过真实远程调试，核对六处停点、索引、解构局部值、短路、副作用和作用域退出。空集合、自定义重名和惰性 Sequence 通过对照。 [验收](logs/development/beta3-p0-annotation-filters-workflows/README.md)
- [x] **P0-04／07 · glTF 类型化二进制缓冲区**。Kotlin 方法及可写导出支持 List<PackedByteArray>，实际 GLTFState 消费。C# 同输入验证精确字节、拷贝、二进制和文本存档，Kotlin 同时实测越界拒绝、Inspector 撤销重做及清理。 [验收](logs/development/beta3-p0-annotation-filters-workflows/README.md)
- [x] **P0-05／07 · 游戏 Control 提示框**。官方 Kotlin 与 C# 经真实 Viewport 调度验证自定义内容、回退、隐藏与空内容、定时取消、重复运行和对象释放。 [验收](logs/development/beta3-p0-annotation-filters-workflows/README.md)
- [x] **P0-06 · 非回环 IPv6 SOCKS**。同机拥有的非回环 IPv6 地址覆盖匿名 SOCKS5 和 SOCKS5h，20 项真实 VCS 面板试验通过。验证 HTTPS 来源身份、代理端和客户端解析、规范地址及拒绝。 [验收](logs/development/beta3-p0-annotation-filters-workflows/README.md)

- [x] **P0-01 注解名补全**。真实 CodeEdit 验证直接导入、使用位置别名和未保存本地注解。拒绝普通类、不可见和不适用目标。 [验收](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [x] **P0-03 标准集合谓词断点**。Iterable.filterNot、takeWhile、dropWhile 与 Map.filter、filterNot 覆盖十五个真实远程停点，核对局部值、提前终止和副作用顺序。 [验收](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [x] **P0-05／07 glTF 场景节点生成**。官方 Kotlin 与 C# 同输入验证自定义生成、原生回退、所有权、PackedScene 持久化与注销清理。 [验收](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [x] **P0-04／08 GridMap 网格与碰撞形状所有权**。原始网格、烘焙网格和 MeshLibrary 碰撞形状可绑定显式 Kotlin 脚本拥有者。实测同一资源独立凭证、主动释放、销毁清理及官方 C# 的输出形状。 [验收](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [x] **P0-06 关联工作树 SSH Fetch 和同树 Pull**。IPv4、IPv6 真实编辑器入口通过 24 项验证，错误主机密钥与身份、异树及不安全写入拒绝。 [验收](logs/development/beta3-p0-collection-prefix-workflows/README.md)

- [x] **P0-01／02 Kotlin 导入别名与源声明定位**。真实 CodeEdit 能从唯一可见的顶层函数、扩展属性导入名和别名声明跳到源码。既有别名用法保持精确，拒绝有歧义、不可见或无法证明的导入。 [验收](logs/development/beta3-p0-quantifiers-import-workflows/README.md)
- [x] **P0-03 标准集合 any、all、none 谓词断点**。Iterable 和 Map 的作者条件经十四个远程停点验证。核对解构、真假、提前结束、空集合和副作用顺序。 [验收](logs/development/beta3-p0-quantifiers-import-workflows/README.md)
- [x] **P0-04／05／07 glTF 导入子节点注入**。允许 appendGltfNode 的源场景节点为空。官方 Kotlin 与 C# 同输入验实际插入、映射、打包、拒绝、注销及引用释放。 [验收](logs/development/beta3-p0-quantifiers-import-workflows/README.md)
- [x] **P0-06 关联工作树固定提交 Git daemon 接收**。显式授予规范 URL 和独立获授权的完整提交 OID。32 项真实编辑器验证覆盖地址、同树 Pull、错误授权和不安全写入拒绝。 [验收](logs/development/beta3-p0-quantifiers-import-workflows/README.md)

- [x] **P0-01／02 Kotlin 类型导入导航**。真实 CodeEdit 定位普通类、类型别名、嵌套类型、注解及其外层声明。16 项核对同时覆盖旧的函数和属性导航、缓冲区及磁盘保留、歧义和不可见拒绝。 [验收](logs/development/beta3-p0-classifier-search-inspector-git/README.md)
- [x] **P0-03 Kotlin 集合查找谓词断点**。Iterable 的 firstOrNull、find、lastOrNull、singleOrNull，以及 List 的 lastOrNull 和 findLast 经 18 次真实远程停点验证。核对局部值、正反向遍历、空集合、重复命中提前结束和 Sequence 控制。 [验收](logs/development/beta3-p0-classifier-search-inspector-git/README.md)
- [x] **P0-04／05／07 自定义 Inspector 分组与属性行**。官方 Kotlin 与 C# 同输入验证真实 Inspector 分类和分组、只读切换、属性更新、撤销重做、注销恢复及脚本持有者清理。 [验收](logs/development/beta3-p0-classifier-search-inspector-git/README.md)
- [x] **P0-06 关联工作树 Add Remote**。真实 Git 面板仅在上游 Git 已启用 worktreeConfig 且存储库与本地裸仓均获精确授权时写入私有配置。16 项核对覆盖锁、同名、路径改写与配置行续接拒绝和相邻工作树保全。 [验收](logs/development/beta3-p0-classifier-search-inspector-git/README.md)

- [x] **P0-01／02 Kotlin 导入成员的原声明导航**。真实 CodeEdit 定位对象属性及函数、显式伴生对象的成员和所属类、枚举项导入别名。完整导入回归 21 项及成员专项 9 项通过，覆盖既有调用、不可见和重载拒绝及缓冲区保全。 [验收](logs/development/beta3-p0-member-import-nullable-scene-recovery/README.md)
- [x] **P0-03 Kotlin 集合可空转换断点**。Iterable 和 Map 的 mapNotNull、Iterable.mapIndexedNotNull，以及 firstNotNullOf／firstNotNullOfOrNull 经 21 次真实远程停点验证。核对下标、解构、异常、空集合、提前退出和惰性控制。 [验收](logs/development/beta3-p0-member-import-nullable-scene-recovery/README.md)
- [x] **P0-04／05／07 场景内部导入选项**。官方 Kotlin 与 C# 同输入重导入真实 glTF，验证普通节点的精确 Int64、网格节点显隐及材质粗糙度的默认值、局部覆盖、错误值拒绝、重置与注销清理。两端分别记录实际 PackedScene 产物。 [验收](logs/development/beta3-p0-member-import-nullable-scene-recovery/README.md)
- [x] **P0-06 关联工作树 Pull 归档恢复工具**。真实 Git/APFS 通过 22 项验证。检查单个已跟踪普通文件的中断日志、分支及 inode，允许从保留的原文件导出副本，保住通过旧描述符写入的内容。 [验收](logs/development/beta3-p0-member-import-nullable-scene-recovery/README.md)

- [x] **P0-01／02 附件源码校验后的 Kotlin 补全**。真实 CodeEdit 补全显式导入的 Native 依赖属性和已有实参的调用。K2 验证候选与附件坐标，未保存类型修改可刷新，超候选预算和源码内容错配拒绝。 [验收](logs/development/beta3-p0-attachment-return-ulong-pull/README.md)
- [x] **P0-03 集合回调的标号 return 调试**。真实远程调试验显式返回操作数、落入隐式结果、进入下一行的单步和局部作用域清理。两处旧版缺失的下标、解构值及遮蔽值现可读取。 [验收](logs/development/beta3-p0-attachment-return-ulong-pull/README.md)
- [x] **P0-04／07 全宽可空 ULong 行**。列表行、String 键和 ULong 键字典保留完整无符号位和值中的 NIL。原生调用、九项错形拒绝、Inspector 编辑与撤销、文本及二进制重载通过，官方 C# 使用显式 Variant 单元同输入对照。 [验收](logs/development/beta3-p0-attachment-return-ulong-pull/README.md)
- [x] **P0-06 关联工作树单文件异树 Pull 命令**。已导入本地跟踪引用可在明确授权下快进一份已跟踪普通根文件。保留原文件和索引 inode，37 项真实 Git/APFS 验证覆盖强制中断、并发替换、引用争用和归档容量。 [验收](logs/development/beta3-p0-attachment-return-ulong-pull/README.md)

- [x] **P0-01／02 Kotlin Analysis API 实例成员导航**。真实 CodeEdit 通过独立 Analysis API 解析嵌套类实例成员、未保存实参改变后的重载及可空安全调用。不安全、不可见和歧义拒绝。65 文件越过可选后端的范围时实测 FIR 正确回退。 [验收](logs/development/beta3-p0-receiver-fold-animation-rollback/README.md)
- [x] **P0-03 Kotlin 集合折叠断点**。同步 Iterable 折叠、逆向 List 折叠、带下标累计及 scan 系列通过 29 次远程停点，核对作者结果源行、累加器、原位置、正反向顺序、单步和空输入。 [验收](logs/development/beta3-p0-receiver-fold-animation-rollback/README.md)
- [x] **P0-04／05／07 动画播放器与片段导入选项**。官方 Kotlin、C# 同输入重复导入。核对播放器在固定时间内的实际推进、片段步长、未配置片段保持、错误选项拒绝、重置和注销清理。两端分别保存 PackedScene 产物摘要。 [验收](logs/development/beta3-p0-receiver-fold-animation-rollback/README.md)
- [x] **P0-06 关联工作树单文件中断回滚**。已授权且引用未发布时可显式回滚并续跑，恢复原文件与索引 inode，保留被换出的内容。24 项生产回滚测试和 37 项既有恢复及写入测试通过。 [验收](logs/development/beta3-p0-receiver-fold-animation-rollback/README.md)

- [x] **P0-01／02 Kotlin Analysis API 构造器导航**。真实 CodeEdit 解析主构造器、未保存实参触发的次构造器及全限定嵌套类带默认参数构造器。歧义、私有和错误实参拒绝，65 文件越过可选后端范围时 FIR 正确回退。 [验收](logs/development/beta3-p0-constructors-reduce-export-history/README.md)
- [x] **P0-03 Kotlin 集合归约断点**。十种同步 Iterable／List 归约及运行累计经 25 次真实停点验证。核对首次元素取种、正反向顺序、累加器和下标、单步、空或单元素与惰性控件边界。 [验收](logs/development/beta3-p0-constructors-reduce-export-history/README.md)
- [x] **P0-04／05／07 类型化导出插件选项**。原生 EditorExportPlugin 使用类型化布尔与文本预设。实测显隐、警告、错型拒绝、重复声明的整次拒绝及注销清理。官方 Kotlin、C# 各实际启动四个 PCK，核对模式特性、UTF-8 内容及哈希。 [验收](logs/development/beta3-p0-constructors-reduce-export-history/README.md)
- [x] **P0-06 关联工作树 Pull 归档退役**。已结算日志可无损移入可核对的历史槽并继续第二次 apply。26 项新测试和 61 项已有写入、恢复和回滚测试通过，覆盖工作树移动、迟到描述符写入、中断和拒绝。 [验收](logs/development/beta3-p0-constructors-reduce-export-history/README.md)

- [x] **P0-01／02 Kotlin Analysis API 扩展函数导航**。真实 CodeEdit 定位导入别名的泛型扩展、未保存实参引起的重载、安全调用和当前类成员扩展。四项由 Analysis API 选中，错型、歧义和私有声明拒绝，超 64 文件时 FIR 正确回退。 [验收](logs/development/beta3-p0-extensions-association-export-finalize/README.md)
- [x] **P0-03 集合关联、分组和映射断点**。六种同步 Iterable／Map 操作获得 18 个 IR 注入停点及 23 次实际远程停点和单步，验证局部值、重键覆盖、插入顺序、空输入、Sequence 限定及无额外求值。 [验收](logs/development/beta3-p0-extensions-association-export-finalize/README.md)
- [x] **P0-04／05／07 导出插件的预设覆盖**。原生 EditorExportPlugin 通过严格的布尔及文本覆盖调整实际导出。官方 Kotlin 与 C# 同输入核对锁定值、原配置保存、解除恢复、错形拒绝与注销清理，各启动并核对五个 PCK。 [验收](logs/development/beta3-p0-extensions-association-export-finalize/README.md)
- [x] **P0-06 引用已发布的单文件 Pull 断点收尾**。显式完成已有发布日志，保留原文件及索引 inode、旧描述符的迟到写入和活动状态。28 项新测试与 87 项既有 Git 生产回归通过。 [验收](logs/development/beta3-p0-extensions-association-export-finalize/README.md)

- [x] **P0-01／02 Kotlin Analysis API 扩展属性读取导航**。真实 CodeEdit 通过 Analysis API 定位泛型和可空接收者、导入别名、未保存接收者类型修改、可变属性读取和类内成员扩展。五次精确定位、三次拒绝及 65 文件 FIR 回退通过。 [验收](logs/development/beta3-p0-properties-paired-publishing-multifile/README.md)
- [x] **P0-03 集合双选择器断点**。Iterable 的双回调 associateBy 和 groupBy 各自停在键和值表达式。20 次真实远程停点含三次单步进入帮助方法，核对局部值、键值求值顺序、重复键、可空分组、提前退出及空输入。 [验收](logs/development/beta3-p0-properties-paired-publishing-multifile/README.md)
- [x] **P0-04／05／07 类型化发布预设**。支持精确 Int64、有限 Float64、Vector2i 和具有范围或枚举提示的选项。Kotlin 和官方 C# 同输入核对实际预设、用户值保存、策略覆盖与清理，各启动六个 PCK，覆盖错误配置、Debug、Release 和强制配置。 [验收](logs/development/beta3-p0-properties-paired-publishing-multifile/README.md)
- [x] **P0-06 有界多文件异树 Pull**。显式事务支持 2 至 4 个现有根目录普通文件。逐文件中断可回滚重试，引用已发布可收尾，保留历史 inode 和迟到写入并可按文件导出。27 项新增及 115 项单文件回归通过。 [验收](logs/development/beta3-p0-properties-paired-publishing-multifile/README.md)

- [x] **P0-01／02 类型明确的尾随 lambda 上下文补全**。真实 CodeEdit 复现两个合法候选漏报。用锁定编译器解析尾随 lambda 与真实上下文，补全竞争不变上下文和协变上下文，维持普通补全、歧义拒绝及有界回退。 [验收](logs/development/beta3-p0-context-array-breakpoints-resume/README.md)
- [x] **P0-03 同步数组回调断点**。对象数组及 IntArray、LongArray、BooleanArray、DoubleArray 的六种用例通过 20 次真实远程停点，验证映射、筛选、反向查找、提前停止、局部值、三次单步及空数组。 [验收](logs/development/beta3-p0-context-array-breakpoints-resume/README.md)
- [x] **P0-05／07 原生断点面板回调**。用真实 CodeEdit 和断点树，对比官方 Kotlin／C# 两轮跳转、逐条移除、全部清除、无关操作拒绝，以及已注销但仍持有引用与实例释放后的行为。 [验收](logs/development/beta3-p0-context-array-breakpoints-resume/README.md)
- [x] **P0-06 多文件异树 Pull 发布前原地续跑**。显式续跑核对有序交换位置、活动和归档 inode、Git 索引与引用后继续。26 项续跑和 142 项既有回归通过，覆盖再次中断、过期输入和并发改写保留。 [验收](logs/development/beta3-p0-context-array-breakpoints-resume/README.md)

- [x] **P0-01／02 显式类型的可调用引用导航**。Analysis API 在真实 CodeEdit 中精确解析导入别名重载、绑定成员方法和属性、主次构造器。六次定位和四次拒绝，未保存缓冲区正确重算，无绑定与超预算正确回退 FIR。 [验收](logs/development/beta3-p0-reference-iteration-scene-state-preparation/README.md)
- [x] **P0-03 同步迭代回调的最新局部值**。Iterable 和 LongArray 的 forEachIndexed、对象数组和 Map 的 forEach 在多行求值停点显示已经更新的局部值。真实远程验证顺序、解构、作用域恢复、Sequence 对照与空输入。 [验收](logs/development/beta3-p0-reference-iteration-scene-state-preparation/README.md)
- [x] **P0-05／07 编辑器插件每场景状态保存与恢复**。真实编辑器保存场景并写入原生编辑状态文件。Kotlin 与官方 C# 同输入对照两轮重新打开、隔离其他场景、注销释放与停用后保存，记录实际场景和状态文件校验值。 [验收](logs/development/beta3-p0-reference-iteration-scene-state-preparation/README.md)
- [x] **P0-06 日志发布前的异树 Pull 重试**。中断留下的准备目录保持原 inode 和内容，新尝试采用独立路径，曾经启动的 Git 子进程仍留在旧目录。14 项准备恢复及 168 项既有 Git/APFS 回归通过。 [验收](logs/development/beta3-p0-reference-iteration-scene-state-preparation/README.md)

- [x] **P0-01／02 Kotlin 上下文参数导航**。真实 CodeEdit 通过 K2 Analysis API 定位源码扩展函数和属性，覆盖带类型的上下文参数、重载、未保存覆盖，验证五次索引定位和四次拒绝或回退。 [验收](logs/development/beta3-p0-context-call-array-fold-editor-play-history/README.md)
- [x] **P0-03 数组折叠、归约和扫描调试**。官方 Godot 原生调试器在 23 个停点验证回调次序、索引、累加器、步入以及空和单元素输入，原有 25 个归约停点通过。 [验收](logs/development/beta3-p0-context-call-array-fold-editor-play-history/README.md)
- [x] **P0-05／07 编辑器插件 Play 工作流**。真实编辑器与官方 C# 同输入复验两轮启动拒绝、定制启动参数、远程断点、恢复、卸载及卸载后启动。两条实现的游戏产物校验值一致，Kotlin 实例计数清零。 [验收](logs/development/beta3-p0-context-call-array-fold-editor-play-history/README.md)
- [x] **P0-06 异树 Pull 历史回收后恢复**。对新退役归档核验有界 Git 对象证明。Git 回收原对象后仍能核验及复制保留的原 inode 数据，15 项专项及 182 项既有 Git/APFS 控制通过。 [验收](logs/development/beta3-p0-context-call-array-fold-editor-play-history/README.md)

- [x] **P0-01／02 上下文函数导航与成员补全**。真实 CodeEdit 可定位具名上下文函数的导入别名、完全限定名及显式接收者。在普通成员补全中按编译器作用域匹配当前上下文，验证无上下文、歧义、最近作用域、可空接收者及未保存改动。 [验收](logs/development/beta3-p0-context-partition-external-wide-rows/README.md)
- [x] **P0-03 集合和数组分区调试**。真实远程调试覆盖 Iterable、对象数组和 LongArray 的 partition，22 个停点验证可空入参、回调顺序、步入及作用域恢复。23 个数组归约停点及 21 个可空映射停点复验通过。 [验收](logs/development/beta3-p0-context-partition-external-wide-rows/README.md)
- [x] **P0-04／07 有符号键的全宽无符号整数行**。Long 键和 ULong 可空及非空行经真实方法、Inspector、撤销重做和存储验收。越界、错类型和重复键拒绝已核对，官方 C# 用相同值域比较。 [验收](logs/development/beta3-p0-context-partition-external-wide-rows/README.md)
- [x] **P0-05／07 编辑器插件的外部数据与布局**。C# 和 Kotlin 经实际场景保存验证两轮外部数据失败、未保存状态、重试和释放。实际编辑器配置在四个独立进程阶段验证布局保存、重启恢复、错误类型和缺字段拒绝。 [验收](logs/development/beta3-p0-context-partition-external-wide-rows/README.md)
- [x] **P0-06 显式授权的五至八文件 Pull**。已有根目录普通文件通过本地 Git/APFS 的异树快进、续跑、回滚、收尾和对象回收后的归档恢复。15 项专项及 197 项既有控制退出 0。 [验收](logs/development/beta3-p0-context-partition-external-wide-rows/README.md)

- [x] **P0-01／02 具类型参数的上下文补全与调用导航**。真实 CodeEdit 依靠唯一不变上下文提供符合编译器上界的泛型成员，并通过 Analysis API 处理明确类型实参的调用。原 FIR 回退和候选闭包防线继续验证。 [验收](logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)
- [x] **P0-03 zip 和 zipWithNext 调试**。真实远程调试核对 Iterable、对象与原始数组的 17 个停点，包含可空实参、长度不等、单元素与空输入。惰性 Sequence 保持原执行顺序。 [验收](logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)
- [x] **P0-04／07 无符号 64 位键的 Float32 行**。真实方法、Inspector、二进制和文本持久化验零、2^63 和最大无符号键。Kotlin 验可空单元和错误形状，官方 C# 在实际类型化非空行使用相同输入。 [验收](logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)
- [x] **P0-05／07 原生编辑器主屏幕和现代停靠栏**。官方 C# 与 Kotlin 均通过两轮真实主屏幕切换。现代停靠栏通过原生注册、关闭、重开、注销及释放实跑。旧式上游停靠栏经独立负对照复现残留，主屏幕夹具仅清理已注销的专用实例。 [验收](logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)
- [x] **P0-06 已退役多文件 Pull 归档导出**。显式命令保证原子、不覆盖地复制经过验证的历史文件到 Git 工作树外。通过 11 个实际 Git/APFS 用例，核对 Git 回收、晚写入数据和权限拒绝。 [验收](logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)

- [x] **P0-01／02 已打开与缓存目标的导航互证**。真实 CodeEdit 覆盖干净目标、未保存目标、内容过时的打开标签及关闭后仍缓存的脚本。过时目标拒绝定位，匹配目标保持精确坐标。 [验收](logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)
- [x] **P0-03 动态整数除数的调试局部值**。真实远程调试在 16 个停点核对有符号整型溢出语义下的加减乘、窄化、极值及实际副作用。只刷新已证明安全的回调局部值；20 个既有奇数和 12 个跨宽度停点通过。 [验收](logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)
- [x] **P0-04／07 无符号 64 位键的 Double 行**。真实方法、Inspector 和持久化验证零、2^63 和最大无符号键、有限 Float64 精度和可空单元。官方 C# 以相同值域对照类型化非空行与实际二进制重载。 [验收](logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)
- [x] **P0-05／07 EditorPlugin 检查对象的回调**。官方 C# 与 Kotlin 同输入验证两轮原生 inspect_object 调度、对象识别与替换、拒绝、空对象清理、可见性和注销。 [验收](logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)
- [x] **P0-06 单文件 Pull 续跑和历史归档 ID 发现**。真实 Git/APFS 验证单文件中断恢复及只读查找已退役归档 ID。新增 21 项续跑和 11 项历史查找全部通过，既有 26 项多文件续跑继续通过。 [验收](logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)

- [x] **P0-01／02 扩展可调用引用导航**。Analysis API 在真实 CodeEdit 核对四次精确位置，覆盖绑定、未保存重载改动、非绑定和扩展属性，并拒绝三个无效目标。原有 FIR 回退和引用导航仍通过。 [验收](logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)
- [x] **P0-03 写入既有集合的同步回调调试**。实际 Native 远程调试在 19 个停点核对 mapIndexedTo、mapNotNullTo、filterIndexedTo、filterNotTo 的局部值、可空单元、回调和添加顺序。结果对象仍为原目的地。 [验收](logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)
- [x] **P0-04／07 无符号 64 位键的 Int32 行**。原生方法、Inspector 和存储验证完整 ULong 键域、Int32 范围、可空值和错误拒绝，官方 C# 用同输入核对类型化非空形状。 [验收](logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)
- [x] **P0-05／07 自定义图像文件解码**。同一头部与像素输入通过实际 Image.Load 分派给 Kotlin 和官方 C#，验证像素精确输出、坏文件拒绝、移除及重新安装。分别核对回收语义，保留两种语言的 image 引用回收差异。 [验收](logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)
- [x] **P0-06 关联工作树 Pull 的文件保全**。实跑复现了大小写重命名被替换，以及中断状态不符合恢复条件却报待续。修复后拒绝已观察到的别名并保留 inode、内容和引用，无法续跑的状态标记 foreign，核验的原文件仍可导出。 [验收](logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)

- [x] **P0-01／02 连续 CodeEdit 导航**。真实编辑器中，新的不同跳转取代仍在等待的旧请求。同目标请求合并，验证选中的声明和未保存内容。 [验收](logs/development/beta3-p0-latest-navigation-loop-tail-boolean-sealed-pull/README.md)
- [x] **P0-03 do/while 尾条件的局部变量**。初始化完成后的 continue 可在尾条件停下并读取局部变量。真实远程调试得到三个停点，保留绕过初始化路径的拒绝。 [验收](logs/development/beta3-p0-latest-navigation-loop-tail-boolean-sealed-pull/README.md)
- [x] **P0-04／07 ULong 键布尔行**。覆盖原生方法、可空单元、类型拒绝、Inspector 撤销重做和资源存储。官方 C# 同输入核对六项非空形状行为。 [验收](logs/development/beta3-p0-latest-navigation-loop-tail-boolean-sealed-pull/README.md)
- [x] **P0-06 关联工作树 Pull 的已结算文件恢复**。已结算且保全原 inode 的文件可在 Git 引用继续推进后只读复制。保留编辑器迟到写入，十二个实际 Git 用例覆盖拒绝和忙状态。 [验收](logs/development/beta3-p0-latest-navigation-loop-tail-boolean-sealed-pull/README.md)

- [x] **P0-01／02 字符串模板导航**。CodeEdit 在普通、原始和嵌套字符串模板中定位真实表达式。同一输入经 Analysis API 和 FIR 回退核对，并拒绝普通文本、转义和嵌套字符串正文。 [验收](logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)
- [x] **P0-03 多行 when 主体调试**。远程调试在两个主体求值前停下，六个既有停点的局部快照保持一致，并保留短路和副作用顺序。 [验收](logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)
- [x] **P0-04／07 ULong 键字符串行**。完整 ULong 键域及 Unicode 和可空字符串行经过真实方法、Inspector 撤销重做和资源存储。官方 C# 对照非空形状的六条行为判据。 [验收](logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)
- [x] **P0-05／07 原生 Control 提示文字翻译**。真实 SubViewport 的默认 TooltipLabel 按控件本地坐标选择翻译模式。官方 C# 与 Kotlin 同时核对翻译文字、默认提示专用范围、取消和释放。 [验收](logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)
- [x] **P0-06 关联工作树 Pull 的已结算文件打包**。在 Git 引用继续推进以后，可直接将已验证的多文件终止记录打包，保留原文件的晚写入和模式。覆盖完成、回滚、8 文件及禁止覆盖。 [验收](logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)

- [x] **P0-01／02 简写字符串模板导航**。CodeEdit 对普通、原始和嵌套模板内的短变量引用跳转。Analysis API 在完整项目候选范围内复核顶层属性，FIR 回退及原有带括号表达式保持通过，拒绝字面、转义、引号正文和注释。 [验收](logs/development/beta3-p0-shorthand-grouped-when-integral-pending-pull/README.md)
- [x] **P0-03 括号分组的 when 主体调试**。远程调试在两个已分组主体求值前命中，保留五个既有停点、局部快照、返回值和副作用顺序。 [验收](logs/development/beta3-p0-shorthand-grouped-when-integral-pending-pull/README.md)
- [x] **P0-04／07 ULong 键的 Int64 与 UInt32 行**。覆盖方法、Inspector、值域、资源往返和可空单元。在官方 C# 对照中，两个非空类型的默认值、边界和持久化结果一致。 [验收](logs/development/beta3-p0-shorthand-grouped-when-integral-pending-pull/README.md)
- [x] **P0-06 保全关联工作树的待结算原文件**。中断且引用已变化时，可在仍能核对 Git 对象和原 inode 的条件下只读复制原文件，保留迟到写入。部分交换仅暴露已验证原文件，完整多文件才可一次打包。 [验收](logs/development/beta3-p0-shorthand-grouped-when-integral-pending-pull/README.md)

- [x] **P0-01／02 字符串模板内反引号导航**。真实 CodeEdit 在普通、原始和嵌套模板内定位反引号名对应的准确重载。完整范围的 Analysis API 与 FIR 均通过，并核对字面文本、转义、注释和未保存内容。 [验收](logs/development/beta3-p0-escaped-bound-when-narrow-rows-journal-proof/README.md)
- [x] **P0-03 带绑定的分组 when 主体调试**。两个主体在求值前命中源码断点，停点显示绑定前的同名局部，分支内绑定值及退出后的外层局部保持正确。 [验收](logs/development/beta3-p0-escaped-bound-when-narrow-rows-journal-proof/README.md)
- [x] **P0-04／07 ULong 键的窄整数行**。Byte、UByte、Short、UShort 的非空与可空 Kotlin 行覆盖方法、Inspector、范围拒绝及资源往返。官方 C# 用四个对应非空形状核对同输入结果。 [验收](logs/development/beta3-p0-escaped-bound-when-narrow-rows-journal-proof/README.md)
- [x] **P0-06 发布 Git 恢复日志前保存对象证明**。将受限且核验的 Git 对象与暂存日志一起发布。实际 SHA-1 和 SHA-256 仓库回收后，可只读取回挂起、完成或回滚保留的文件，覆盖坏证明和超限拒绝。 [验收](logs/development/beta3-p0-escaped-bound-when-narrow-rows-journal-proof/README.md)

- [x] **P0-01／02 导入属性的 K2 导航**。真实 CodeEdit 通过 Analysis API 精确跳到直接导入属性和别名可变属性。完整候选范围和两阶段回执通过，保持 FIR 路径，并独立拒绝遮蔽、写入和不完整范围。 [验收](logs/development/beta3-p0-imported-property-typed-when-enum-tree-spelling/README.md)
- [x] **P0-03 显式类型 when 绑定调试**。简单类型和跨行限定类型的初始化器求值前命中源码断点。核对外层同名局部、分支绑定、返回值及原有副作用顺序。 [验收](logs/development/beta3-p0-imported-property-typed-when-enum-tree-spelling/README.md)
- [x] **P0-04／07 ULong 键的枚举与标志行**。真实方法、Inspector 及资源往返覆盖生成枚举和位字段，保留标志位和全宽键。官方 C# 对照两个相同非空容器工作流。 [验收](logs/development/beta3-p0-imported-property-typed-when-enum-tree-spelling/README.md)
- [x] **P0-06 Git 树目标拼写保全**。旧版单文件快进可在 Git 树含同名折叠目标时完成发布。新版在工作树写入前复核两个提交的根树；实时或归档证明中的目标别名均拒绝。 [验收](logs/development/beta3-p0-imported-property-typed-when-enum-tree-spelling/README.md)

- [x] **P0-01／02 K2 同包跨文件重载导航**。真实 CodeEdit 在完整候选范围定位同包的 Int 和 String 重载，保持 FIR 对照与未保存内容，单测独立拒绝不完整范围、不同包、通配导入、私有及歧义的 K2 请求。 [验收](logs/development/beta3-p0-same-package-parameterized-when-keyed-ulong-extended-pull/README.md)
- [x] **P0-03 可空与泛型 when 绑定断点**。可空标量和嵌套泛型主体在求值前命中，保留绑定前局部、分支绑定、退出后的局部和副作用顺序。 [验收](logs/development/beta3-p0-same-package-parameterized-when-keyed-ulong-extended-pull/README.md)
- [x] **P0-04／07 全宽 ULong 行的整数及引擎键**。整数键、枚举键与标志键通过实际方法、Inspector、类型拒绝和资源往返。官方 C# 同输入核对已验的非空形状。 [验收](logs/development/beta3-p0-same-package-parameterized-when-keyed-ulong-extended-pull/README.md)
- [x] **P0-06 关联工作树 9 至 32 文件的异树快进**。只在显式授权下替换既有根目录普通文件，验证 32 个长文件名、强制中断后的续跑、回滚、收尾及 Git 对象回收后的归档。 [验收](logs/development/beta3-p0-same-package-parameterized-when-keyed-ulong-extended-pull/README.md)

以下各节保留未完成或待复验的范围，能力总表见 [已具备能力](docs/COMPLETED_CAPABILITIES.md)。

## P0 执行队列

所有未勾选项均为 P0。编号是本轮执行顺序。先确认每项的真实入口、可验收范围和前置条件，再按下面三组推进。

### 本地功能候选

以下代码已进入同一个本地候选。专项证据与该候选分别记录。同一候选已通过 macOS Kotlin/Native 编译与 Native-only 门禁复核。整批验收仍待进行，P0 项保留在执行队列。

| 对标范围 | 本地候选 | 统一验收需补 |
| --- | --- | --- |
| P0-01／02 源码分析与导航 | K2 支持具体接收者上的成员属性，也支持隐式、显式和带标签的外层 `this`，以及最多三层已证明的普通或可空安全中间属性，并支持具有唯一声明的 `super` 和 `super<接口>` 属性，并验证导入别名、包限定单例、伴生对象、命名实参和函数值绑定的准确定位，修正 FIR 导入别名的坐标拒绝。真实 CodeEdit 的 K2 与 FIR 专项已验证普通赋值、数值复合赋值、前后置自增减的作者坐标、只读写入拒绝和 FIR 的自定义原地运算回退。扩展属性已支持经普通和可空安全调用链跳转，涵盖导入别名、赋值、复合赋值和自减，修复 FIR 错误值类型仍跳转的问题。可调用引用新增显式函数返回位置和调用参数的精确重载及构造器导航，真实 CodeEdit 验证十一项准确坐标和六项拒绝，含外层参数类型错误。普通、安全和带标签接收者链上的方法调用、限定 super 与单例方法等九种定位现由 K2 直接证明，FIR 回退对照继续通过。真实 CodeEdit 复现首次校验后 KLIB 附件改变带来的误跳，现第二次校验拒绝旧结果并保留当前标签页及缓冲区。FIR 结合准确调用范围和编译诊断拒绝七类无效嵌套实参或接收者，保留有效调用和其他源码有错时的库源码跳转。裸表达式补全接入完整索引内的同包声明和已显式通配导入的包，真实 CodeEdit 验证四种菜单和超预算拒绝。注解补全也支持同包、通配导入和包限定名，隔离桥接的官方 CodeEdit 四种菜单及歧义拒绝通过。其他真实 CodeEdit 专项已验唯一作者坐标、私有和缺失拒绝、缓冲区与磁盘保全。 | 同一版本复验五种成员属性夹具及命名实参的重载与构造器坐标、函数值绑定和自定义 invoke 回退、成员与扩展属性写入、可调用引用的返回和实参位置、方法调用接收者链和 FIR 拒绝、同包与通配包裸表达式和包限定注解补全、KLIB 对照、首次校验后的附件换版及全部并发、过期及附件对照。 |
| P0-03 断点和单步 | 真实远程调试已专项验收比较续行和内联常量回调的局部值。跨行 `+`、`-` 与 `!` 已由固定 Kotlin/Native 独立样本核对实际停点和副作用，分组自定义中缀调用也已在独立样本核对作者停点、重载和副作用。带括号的跨行 `in` 和 `!in` 以 `contains` 的实际求值顺序定位，独立样本验证五个停点。跨行 `as`、`as?`、`is` 与 `!is` 已独立验证九个停点和求值语义。分组自定义区间上界已独立验证两个停点及求值顺序。多索引读取和复合写回独立验证了四个外层索引停点。简单多索引赋值独立验证了两个外层索引停点及 RHS 共三个停点，保留求值顺序和副作用。索引复合赋值右侧分组已独立验证五种算术写回和原地加法共六个停点。动态除数已扩展到可证明非零的掩码、移位和有符号转换，独立实跑命中九次局部值刷新、六次安全拒绝。同步 flatMap 系列新增十五个独立停点验证，惰性 Sequence 不添加调用帧停点。Grouping 的八种同步终结操作已独立验证三十二个回调停点，延迟分组回调保持原行为。带主体的 when 动态标签、逗号备选及 in／!in 条件已独立验证二十六个停点，保留条件短路和浮点比较语义。do／while 条件可刷新已证明完成后赋值的局部变量，独立样本通过四个新停点并保留可能跳过赋值的拒绝。Kotlin Result 六类回调已独立验证十四个实际停点，保留异常对象及求值次序。已修复同名内层变量尚未赋值时生成快照导致的编译失败，保留原停点和局部值对照。十四条 Godot 探针已接入。 | 复验真实 Godot 前缀运算的 13 个停点、实际单步及分组中缀调用的两个停点、成员测试的五个停点、类型运算的九个停点、两个自定义区间停点、四个多索引读取或复合写回停点、三个简单多索引赋值停点、六个索引复合赋值右侧停点、十五个动态除数停点、十八个同步扁平映射停点、三十五个 Grouping 停点、二十六个 when 动态标签停点、六个 do／while 条件与外层停点、十八个 Result 回调与外层停点和已有局部值和副作用对照。 |
| P0-04／05／07 程序化网格 | BoxMesh 四或八个骨骼槽、PointMesh 点拓扑已专项实跑并对照官方 C#。四个 RGBA8_UNORM 顶点通道已实现，官方 beta3 控制验证了回读、移除和复位。Control 结构化文本回调已校验 Unicode 码点完整性，官方控制复验混合 RTL 排版和默认回退。字符串、Long 和 ULong 分组的嵌套字典新增全宽 ULong 内层键及可空或非空单元，生成器、官方解析控制和 C# 对照已过。命名 PackedByteArray 字典支持以确定顺序送入 GLTFState。命名 PackedVector3Array 字典连接真实 Curve3D。命名 PackedColorArray 字典连接真实 Gradient，保留偏移、验证变更次数和 HDR 插值。三项官方 C# 的文本与二进制资源往返均通过。Kotlin 自定义 TextServer 字体尺寸缓存新增带类型的返回记录，官方 C# 公开调用验证分离副本及 RID 删除、清理与重新打开。新增带标记的字形轮廓返回，官方 C# 公开调用与 Geometry2D 三角化通过，原版字体 TextMesh 已验证。自定义 Mesh 支持强类型变形目标，官方 C# 的 ImporterMesh 与 SurfaceTool 已验证实际使用及释放。glTF 文档级 extras 新增有界暂存和一次性更新，官方 C# 导出真实 GLB 的十项对照通过。2D 导航投影障碍新增类型化读写和整批校验，官方 C# 的 CPU 烘焙、刻蚀差异及两种资源保存通过。自定义 MultiplayerAPI 现支持脱离引擎引用的类型化 RPC 参数，官方 C# 原生分发与注销的九项对照通过。新增 WAV 类型化导入、转换和自定义循环校验，官方 C# 解码、三种编码及清理十项通过。 | 编译 Kotlin 和官方 C# 的完整新夹具，核对真调用、原子拒绝、清理和两种导出。同步复验 Label 的 Kotlin／C# 排版及六种 Kotlin 错误范围回退。补新的 Kotlin 嵌套字典真实方法、Inspector 编辑和文本／二进制资源重载门禁。补命名缓冲区、Curve3D 和 Gradient 路线的 Kotlin 方法拒绝、边界和 Inspector 撤销重做。补 Kotlin 字体缓存及字形轮廓的原生回调、整批拒绝和容量上限，自定义字体后端驱动 TextMesh 另补实跑。复验 Kotlin 变形目标的类型化读回、真实导入、整批拒绝和复位，再复验 Kotlin 文档级 extras 的实际导出、取消及原字段保全。补 Kotlin 投影障碍的真实烘焙、拒绝、原数据保全及资源重载。补 Kotlin RPC 回调在真实原生分发中的参数复制、整批拒绝、目标释放及默认提供者恢复。补 Kotlin WAV 文件和缓冲区导入、无效循环拒绝及临时资源释放。GPU 有独立验收条件。 |
| P0-06 关联工作树恢复 | 已结算的挂起归档可在 refs 推进后保全，写入及正常收尾在释放索引锁前保存结算凭证。工作区、活跃索引及 refs 保全，含真实中断、重试和 Git 对象回收。已新增显式授权的可执行位切换，七项真实 Git／APFS 测试覆盖模式保全、续跑、回滚、归档与拒绝。另支持显式授权的 UTF-8 和带空格的根文件名。十项 Git／APFS 专项覆盖真实恢复、可疑别名拒绝和原名 ZIP。另支持显式授权的字面标点和符号名，八项 Git／APFS 用例覆盖与普通路径匹配表达式冲突的名称、恢复和 ZIP。显式授权的嵌套路径支持最多三个父目录。12 项 Git／APFS 用例覆盖父目录替换、续跑、回滚、收尾和对象回收后的路径恢复。交换前复核文件指纹和索引锁，已观测到的晚写保留在用户原路径。显式授权删除跟踪文件已通过十项 Git／APFS 专项，覆盖正常发布、保全原件、继续、回滚、结算以及拒绝覆盖新出现的用户文件。显式授权新增文件和由增删构成的非别名重命名已通过十四项 Git／APFS 专项，覆盖继续、回滚、结算与对象回收后的原件。仅 tracker 快进且工作树仍处于已发布版本时，支持按明确后继提交结算，十五项 Git／APFS 专项通过。已持久化凭证但仍持有原索引锁时，显式归档可验证并释放该事务自身的锁，十四项专项验证中断恢复、引用移动、用户编辑保全和外来锁拒绝。新增只读 Pull 预览，列出增删、替换及模式变更，并复用提交、索引、路径和授权检查，十七项 Git／APFS 专项通过。确认式应用可要求预览摘要锁定受影响文件及索引，十二项专项通过。显式模式支持替换三十三至六十四个已有根文件，十项 Git／APFS 专项涵盖继续、回滚、上限和归档。Git 提交确认已持久化后，即使工作分支后来移动也可以只归档原件，十三项专项通过。 | 复验所有恢复用例，包括无回执拒绝、外来锁和晚写入，九文件原件 ZIP，以及带权限变化、UTF-8、字面标点与符号或嵌套路径的原件 ZIP，以及增删路径、tracker 快进、凭证已持久化但索引锁仍存在时的归档，以及预览到确认写入的同提交、同文件与索引快照工作流，及三十三至六十四文件事务的归档、Git 确认后未结算的只读工作区归档恢复。 |

本地候选新增的四条工作流已通过各自专项，整批验收状态待更新。

- **P0-01／02 命名实参标签补全**。在已有等号和值时，CodeEdit 可按编译器确认的参数映射补全已有标签前缀。真实编辑器覆盖顶层函数、构造器、成员重载和未保存的重载变更，验证拒绝重复标签并复验既有导航。
- **P0-03 带括号的 Elvis 后备表达式断点**。官方 beta3 远程调试命中九个作者行，独立 Kotlin/Native 样本验证非空路径、括号内部和副作用顺序。
- **P0-04／05／07 物理形状查询快照**。可复用 Godot 的 2D 和 3D 查询缓冲区，并保留分离的命中标识。Kotlin/Native 与官方 C# 无头实跑均覆盖容量、拒绝、排除、复用、释放。
- **P0-06 关联工作树的 Pull 预览菜单**。官方 beta3 编辑器验证提交关系、提交树差异、拒绝、重复启停及文件、索引和引用保全。显式应用、未保存缓冲区和撤销历史仍在本项范围内。

本地候选继续补齐下列入口，统一验收保持待执行。

- **P0-01／02 项目构造器补全**。在已经写好实参的调用中，按 FIR 候选闭包补全同包构造器、跨文件类型别名、通配导入次构造器和显式泛型调用。真实 CodeEdit 验证补全应用后原参数保留，以及索引超限拒绝。
- **P0-03 分组控制转移断点**。显式 return、带标签的 return 和 throw 在分组条件表达式的作者行命中。官方 beta3 远程调试验证三个停点与局部值，独立 Kotlin/Native 对照验证原求值顺序。
- **P0-05／07 射线查询快照**。2D／3D 可复用原生结果缓冲区，复制命中几何与身份，保留旧结果并区分无命中与无效调用。Kotlin/Native 与官方 C# 的九项专项结果一致，三角网格面编号待补实跑。
- **P0-06 从编辑器确认已预览的同树 Pull**。只在双重路径授权下推进分支，保留已暂存和未暂存的内容与索引。真实编辑器覆盖确认、取消、异树、过期、同对象 ID 符号引用、权限拒绝、外部持锁和挂起日志。回收菜单与对话框通过。异树写入及其缓冲区恢复仍走原有待办。

以下专项已通过，等待和本地候选一并完成统一验收。

- **P0-01／02 顶层对象值补全**。真实 CodeEdit 验证同包单例、通配导入的 data object、补全落盘前的插入行为，以及私有、错型和索引超限拒绝。
- **P0-03 分组 try 控制转移断点**。带括号的 try／catch／finally 操作数在直接 return、带标签 return 和 throw 命中三个作者行，并通过另一个已有 try 停点作对照。
- **P0-05／07 物理运动查询快照**。2D／3D 可复用 Godot 原生缓冲区，区分畅通路径与无效输入并保留已复制结果。原生及官方 C# 共八项一致。
- **P0-06 从编辑器确认单文件异树 Pull**。已经发布的 tracker 可显式核验并更新一个关闭的根目录普通文件，原文件进入恢复归档。十项实跑覆盖未保存缓冲区和撤销保全、取消、受影响脚本先开或后开、磁盘晚写、路径授权及工具位置。多文件接入见下；受影响的打开缓冲区仍待完成。

本地候选新增下列实现及专项证据，统一验收待执行。

- **P0-01／02 隐式接收者扩展属性补全**。补同包与通配导入的泛型可空接收者，依据编译器验证私有、错型和不完整索引拒绝。
- **P0-03 条件初始化与赋值断点**。跨行 if、带主体的 when 初始化及分组 if 赋值命中三个新的作者行，真实远程断点复查局部值及两个已有停点。
- **P0-05／07 物理点、接触点对及静止接触快照**。2D／3D 六个原生缓冲区入口复制旧命中内容，匹配官方 C# 的十三项有效、拒绝、复用及释放结果。
- **P0-06 编辑器内批量异树 Pull**。可一次核验 64 个关闭的根文件，或 32 个包括现有父目录下的增加、删除和替换的变化。确认窗显示每项操作，原文件逐件保留在恢复归档。超限、新建父目录、受影响缓冲区和未知类型整批拒绝。目录结构变化、仍打开的受影响缓冲区和更大批次继续保留待办。

官方环境仍缺的入口或条件包括可注册的未知脚本标签类、非协作外部写入的原子同步、Logger 注册并发的引擎保护、GridMap 替换注册、原版预览图像与 GPU、独立窗口、签名及私有 Actions。可在当前环境继续实现的其他源码、调试、API 和 Git 缺口见下。

### 第一组 · 本地实现与专项验收

P0-01／02、P0-03、P0-04／05、P0-06 四条线可并行准备，分别负责源码、调试、API 和 Git。组内先验证入口和负例，再扩展行为。P0-07 的对照夹具同步准备，待对应 Kotlin 行为稳定后再核对。各路先交专项结果，再进入同一个集成候选。

- [ ] **P0-01 · 源码索引与编辑缓冲区（原 P2）**。完整授权源码根的精确补全、过期和索引超限拒绝已通过真实 CodeEdit。真实窗口的指针悬停和隐藏归 P0-09，其他符号形态按可复现反例处理。未知 `ScriptEditorBase` 子类的拒绝用例等待可注册类并创建标签页的测试入口，官方 beta3 基类不可实例化。
- [ ] **P0-02 · 调用语义与源码坐标（原 P3）**。复用 P0-01 的快照及过期判据。有界之外与不可唯一验证的目标继续拒绝，新的调用形态须能证明候选闭包。仅在候选闭包、附件和源码坐标均可证明时扩展跳转。已覆盖首个附件回执后的复查，以及项目和授权工作区的第二次源码校验。本地候选将两次附件校验扩展至项目源码目的地，防止库重载变更后交付旧结果。同文件和跨文件的编译坐标已验源码摘要复查。最终源码采样之后的外部写入竞态已在项目和授权工作区复现。当前结果对应最后一次采样的快照，交付时的同步方案与其他平台的附件复查仍待处理。 [两种外部写入复现](logs/development/beta3-p0-collection-prefix-workflows/README.md)用真实 CodeEdit 核对正确位置、错配拒绝及缓冲区保护。
- [ ] **P0-03 · 调试器与性能分析（5.1、5.2、5.4、5.7）**。优先处理会命中错误源码行、跳错单步或报告错误局部值的可复现用例。补自定义运算及区间、复合表达式和自定义或库内联的源码锚点。动态除数须先证明可安全求值，再提供局部值。通过真实远程断点、单步和副作用顺序验收。跨语言全局排序等待 Godot 提供共同栈或排序标记。
- [ ] **P0-04 · 容器、Inspector 与方法边界（1.2、1.3、1.15）**。为尚未验收的整数键、嵌套字典、行容器导出和方法形状指定真实调用入口及所需的值域，再验收错型整次拒绝、替换及置空、保存重载、宿主销毁和所有权回收。完整 ULong 非空行、全宽可空行和 ULong 键的已验形状见上。锁定官方 SDK 拒绝直接声明可空 ULong 数组，显式 Variant 形状和其他容器按实际合同与工作流验收。
- [ ] **P0-05 · 玩法 API 与编辑器虚方法（1.2、1.3、1.15）**。按普查先补有明确引擎调用方、可无头验证的工作流，记录调用、拒绝和清理。重点核对官方 .NET 已公开的资源预览生成器注册、注销与渲染等待。可选主线程代理已在 beta3 无头验证 CPU 缩略图及完整生命周期。官方原版 C# 和 GDScript 注册及释放已经无头对照。官方原版的实际图像交付和 GPU 工作流仍待验。官方 .NET 未公开三个 AudioFrame 指针虚方法。Logger 注册变更与派发并发等待引擎同步保证。GPU 验收归 P0-12。
- [ ] **P0-06 · Git 工作树、冲突和远端**。先验收授权本地裸仓及已核验分级管理目录之外的子模块更新、尚未覆盖的工作树操作和结构冲突，证明保留用户文件、子仓、引用和索引后才扩大写入范围。关联工作树的异树 Pull 需要先证明引用发布失败可恢复以及受影响路径的仓库所有权。隔离实跑已复现分支锁留下改写后的文件和索引，以及新增进入嵌套仓。隔离中断实跑也证实先锁引用仍会留下旧分支和新索引、文件。后续恢复须核对文件所有权及新旧指纹并保全用户的新改动。[中断证据](logs/development/beta3-p0-unsigned-key-rows/README.md) 已通过显式命令验证关联工作树单文件异树快进。本地候选的编辑器可应用最多 64 个关闭的根文件，或最多 32 个包含嵌套路径、增加和删除的变化。受影响的打开缓冲区及其他形状仍待完成。真实 Git/APFS 隔离实跑覆盖强制中断和身份复核，并复现外部编辑器通过旧文件描述符写入后，自动清理使新内容失去文件路径。保留原 inode 的持久归档通过对照，已提供单文件持久日志的只读检查和原 inode 副本导出，单文件写入和未发布中断的显式回滚、续跑已验收。已结算归档可保留 inode 退役至历史并执行下一次写入。已发布的单文件待归档日志可显式收尾。显式命令已验收 2 至 4 个现有根目录普通文件的异树事务。引用发布前中断可从核验过的交换位置原地续跑。事务日志发布前的准备中断可以保留原目录并独立重试。新退役归档可在 Git 对象回收后凭有界证明恢复。另经显式授权验收 5 至 8 个已有根目录普通文件。已退役的多文件归档可显式复制为不可覆盖的 ZIP。单文件已核验的未发布事务可显式续跑，已核验的退役归档 ID 可只读发现。原路径拼写及索引锁归属已加入恢复及写入保护。已结算且所有权可验证的文件在 Git 继续推进后可显式只读复制。已结算多文件可直接打包为不可覆盖的 ZIP，保留晚写入、文件名及模式。发布后没有持久化确认且工作分支已经变化的事务仍需人工检查。有独立 Git 确认凭证的归档已进入本地候选。仅 tracker 快进且工作分支停在发布提交的情况已进入本地候选。待结算原文件在 Git 对象和原 inode 可核验时已可只读复制，完整多文件组也可打包。恢复写入和结算仍需各自的活动状态证明。新日志发布前保存有界 Git 对象证明，已实测回收后仍可只读保全挂起与已结算文件。单文件写入和恢复也核对两份 Git 树的精确目标拼写，已实测折叠别名拒绝和状态保全。更深的嵌套路径、目录创建和删除、大小写或 Unicode 等价的路径重命名、超过六十四个文件及更大批次的嵌套路径事务及保全未保存编辑和撤销历史的原生面板入口仍待完成。 [恢复工具](docs/LINKED_PULL_RECOVERY.md) [恢复证据](logs/development/beta3-p0-annotation-filters-workflows/README.md) 再补非回环 TCP／SOCKS 的未验协议形态、其余 TLS 代理认证及超出规范 URI 和精确授权的规范绝对、相对路径的远端边界，先确认受控对端和协议条件。[已核对的 Git 边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] **P0-07 · 官方 C# 行为对照（8.1）**。为尚未覆盖的编辑器回调及本批相关改动补同输入、同引擎入口的官方 C# 对照。复用 P0-04／05 的工作流夹具，分别记录行为、拒绝和生命周期。真实 IDE 附着和恢复归 P0-10。[C# 基线](logs/development/csharp-reference-p5336.log)

[编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器) · [独立分析器用例](binding/compiler-tools/analysis-probe/README.md) · [调试核销](docs/MACOS_SIGNOFF.md) · [API 清单](docs/API_SURFACE.md) · [Inspector 精度证据](logs/development/p5-260-inspector-precision.log)

### 第二组 · 依赖专用环境或引擎入口的验收

开工时同步核对这些条件。条件齐备就接入对应候选验收。缺条件时记录复验入口，继续第一组和本地发布。各项取得对应证据后再勾选。

- [ ] **P0-08 · 第三方原生扩展与 GridMap**。用可信且获准加载的本地构建复验 Privchat 与 Kotlin 共存，记录加载与退出。现有二进制停在 dyld 映射阶段。重建所需 Privchat SDK 在构建脚本的两个默认位置均缺失。[环境证据](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md) 官方 beta3 普通 GridMap 单元格读写和编辑器选择接口已核对。自定义替换注册需要可选引擎接口，按独立范围评估。 [本机条件复核](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-09 · 悬停的实际窗口行为（原 P4）**。P0-01／02 专项通过后，在独立图形环境验证鼠标悬停触发、提示框绘制和失效清理。
- [ ] **P0-10 · 真实 VS Code CodeLLDB 附着与恢复**。P0-03 专项通过后，在对应图形环境用开发签名进程验证选择进程、映射作者源码、断点、继续和恢复。 [本机条件复核](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-11 · 原生界面与应用窗口**。在独立图形环境验原生断点槽点击与绘制（P5-341）、原生菜单点击、Gizmo 拖拽、原生对话框、Connections 子窗口指针和 LaunchServices 游戏窗口。使用同一候选并记录实际权限及环境。
- [ ] **P0-12 · GPU 与视频输出**。在有 RenderingDevice 的环境验 GPU 预览像素读回、等待和取消，验证视频 GPU 输出及 MultiMesh 逐实例变换、颜色和自定义分量数组的写入与读回。 [本机条件复核](logs/development/beta3-p0-collection-prefix-workflows/README.md)[GPU 无头边界证据](logs/development/p5-228-gpu-headless.log)
- [ ] **P0-13 · 签名、公证与最终产物**。本机签名库当前未检出 Developer ID Application。使用对应发布凭据，验证同一候选的独立应用签名、公证及最终产物。先取得 Debug／Release 导出的产物校验值，再核对签名版的来源与实际运行。

### 第三组 · 一次集成、统一发布与远端确认

1. 第一组可交付项都通过专项后，合并到同一个候选并冻结 SHA。用工具锁指定的官方 Godot beta3 从干净副本跑一套十步无头回归，包含 Kotlin/Native 门禁、真实 CodeEdit、官方 C# 对照及 Debug／Release 导出。
2. 十步均通过后，按实测范围更新 TODO、SPEC、能力矩阵和已验收能力。记录被测 SHA、原始日志、退出码和产物校验值，再正常推送并确认 `origin/main`。专用环境的结果单独核对。
3. 对已推送的同一 SHA 做远端确认。[统一验收规则](docs/SPEC.md#验收与发布)

- [ ] **P0-14 · Apple Silicon 远端 CI 与产物追溯（8.5）**。推送后，用能读取私有仓库 Actions 的认证核对对应 SHA 的 Apple Silicon 实跑结果。确认上传日志及产物与提交和工具锁一致。
