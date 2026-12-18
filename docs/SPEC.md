# Godot Kotlin 集成规格

生效基线为 2026-11-09 的 macOS 开发预览。本文定义架构和验收规则。逐项状态、交付证据和计划分别维护在 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md)、[已验收能力](COMPLETED_CAPABILITIES.md) 与 [TODO](../TODO.md)。

## 范围与版本

- 支持 **macOS Apple Silicon**。引擎、导出模板及 C# 对照目标固定为官方 Godot **4.8-stable**（引擎提交 `6b1d9928d`），Kotlin/Native 固定为 **2.4.21**。官方归档由 [工具锁](../tools.lock.json) 记录并校验。
- 集成目标是让标准 Kotlin 脚本参与 Godot 的节点生命周期、属性、信号、编辑器开发流程及原生导出。C# 用于对照引擎行为与开发工作流，.NET 生态和其他平台属于范围外。其他平台的历史证据随对应记录保留。
- 版本向前推进。升级时同步官方引擎、导出模板、GDExtension 头文件与 API dump，重跑 Debug、Release 和目标平台验收后再更新基线。Godot 4.7.2 和旧 ABI 兼容分支属于范围外。

官方 beta3 CodeEdit 已验收普通函数和成员函数中的命名上下文参数及有界挂起签名。超出索引预算时要求候选闭包、缓冲区与源码快照完整，FIR 无错误解析才返回精确坐标。实测拒绝缺少或歧义的上下文、无效调用和遗漏的更具体候选。 [专项验收](../logs/development/beta3-p0-psi-context-suspend/result.json)

官方 beta3 CodeEdit 已验收上下文函数类型与匿名上下文参数。FIR 核对显式传参、空值守卫、扩展及挂起组合，拒绝缺少上下文、歧义或候选闭包不全的跳转。锁定版本接受 `context(_: T)` 和 `context(T) (A) -> B`。 [专项验收](../logs/development/beta3-p0-psi-context-types/result.json)

官方 beta3 在超预算工程中核对直系父类型闭包，可导航到两跳泛型父类、继承属性、覆盖成员和显式限定的接口 super。局部遮蔽仍按 FIR 解析，歧义、无效 super 和遗漏更具体候选均拒绝。 [验收记录](../logs/development/beta3-p0-psi-inherited-members/result.json)

调试插桩在构建时使用锁定 Kotlin PSI 查找 lambda 参数箭头。函数类型形参与多行解构保持原源码，断点落在实际逻辑上。验收核对 CRLF、UTF-16 偏移、既有回调和 Native 门禁。 [实测记录](../logs/development/beta3-p0-psi-lambda-headers/result.json)

官方 beta3 的 CodeEdit 超预算导航会采集不可变位置解构和 for 解构的 componentN 依赖。锁定的 Native K2 仍要求下划线槽对应的组件可解析。FIR 干净编译后才定位成员，并核验遮蔽、循环作用域及遗漏候选的拒绝。 [专项验收](../logs/development/beta3-p0-psi-destructured-scope/result.json)

官方 beta3 CodeEdit 已验收有参父构造声明中的继承成员导航。PSI 按主构造参数的可见顺序收集默认值、普通命名实参和工厂依赖。索引超预算时保留完整候选检查，FIR 干净编译后才定位 this、隐式接收和 super 调用。拒绝构造实参错型、私有工厂和源码盘点遗漏的更具体工厂。 [专项验收](../logs/development/beta3-p0-psi-parent-arguments/result.json)

官方 beta3 CodeEdit 已验收构造默认值、委托实参、属性初始化和 init 块的有界接收者。构造前只解析合法形参，实例初始化使用实际成员和局部作用域，歧义或遗漏候选均拒绝。 [专项验收](../logs/development/beta3-p0-psi-initialization/result.json)

CodeEdit 可导航到显式类型 Kotlin 回调正文中的实际成员、属性和上下文扩展。超预算编译同步核对外层调用、局部变量类型、捕获和遮蔽。不可见声明或缺少更具体候选时拒绝跳转。 [专项验收](../logs/development/beta3-p0-authored-callback-navigation/result.json)

超索引预算的 CodeEdit 导航可核对最多两层显式签名的具名局部函数。表达式体和块体中的类型化参数、外层捕获及名称遮蔽沿用 PSI 作用域，K2 核对跨文件重载和已声明同层函数的目标。私有声明、越界参数及遗漏的更具体候选保持拒绝。 [专项验收](../logs/development/beta3-p0-named-local-helper-scope/result.json)

官方 beta3 CodeEdit 对限定的普通泛型调用收集显式类型实参依赖。超预算时，直接调用和局部推断都能跳到准确的重载。缺少类型或无法纳入更具体候选时拒绝跳转，磁盘源码保持一致。 [无头专项](../logs/development/beta3-p0-round180-explicit-generic-navigation/manifest.json)

官方 beta3 CodeEdit 验收顶层显式泛型工厂的返回值导航。直接使用与局部推断均能定位准确的 Int 重载。缺失类型、遗漏更具体候选保持拒绝，已通过的限定调用和磁盘保全对照继续通过。 [无头专项](../logs/development/beta3-p0-round185-generic-factory-navigation/manifest.json)

超预算 CodeEdit 可核对直接、分组或局部推断中的非空断言。闭包包含原操作数的依赖，FIR 必须无错误并唯一定位成员。可空接收者、无法解析的实参和候选缺失时拒绝。 [专项验收](../logs/development/beta3-p0-psi-non-null-receivers/result.json)

官方 beta3 CodeEdit 验收具普通名称的 Kotlin 中缀函数结果导航。直接调用和局部推断均采集两个操作数以及中缀候选，FIR 确认后才返回准确重载。错误操作数或遗漏更具体候选时拒绝，范围、自增自减和算术用例继续通过。 [无头实跑](../logs/development/beta3-p0-round205-infix-receiver-navigation/manifest.json)

官方 beta3 CodeEdit 在超预算索引自增自减中同时核对 `get`、`set`、运算符和索引实参。前缀直接结果和后缀局部推断均可导航到准确重载。缺少 `set` 或遗漏更具体写入候选时拒绝，既有读取、多索引推断和磁盘保全对照通过。 [无头实跑](../logs/development/beta3-p0-round211-indexed-update-navigation/manifest.json)

超预算项目中的真实 CodeEdit 验证 `(preferredTarget ?: fallbackTarget).aimPoint()` 的成员导航。两侧都参与确定静态接收者类型，窄类型、宽类型与工厂回退分别跳到准确重载。错型或缺少回退候选时拒绝，编辑缓冲区和磁盘均保全。 [无头实跑](../logs/development/beta3-p0-round218-elvis-fallback-navigation/manifest.json)

超预算项目中，直接用 `if` 或 `when` 表达式作为成员调用接收者时，CodeEdit 可按 Kotlin 的共同静态类型跳到正确声明。实测覆盖窄类型、公共基类和分支工厂。没有回退分支、类型不兼容或所需候选缺失时拒绝，保留缓冲区与磁盘内容。原分支作用域回归通过。 [无头实跑](../logs/development/beta3-p0-conditional-receiver-navigation/manifest.json)

官方 beta3 CodeEdit 在超预算项目中核对 `in`／`!in` 的 `contains` 和自定义区间构建候选。直接调用、带主语的 when 和推断局部变量跳转正确；操作数错型或关键候选遗漏时拒绝，保持缓冲区和磁盘内容。 [无头实跑](../logs/development/beta3-p0-membership-branch-navigation/manifest.json)

官方 beta3 CodeEdit 在超预算项目核对 `<`、`<=`、`>`、`>=` 的 `compareTo` 闭包。直接条件、无主语 when 和推断局部变量定位到准确成员；错误操作数或缺少更具体候选时拒绝，原成员条件回归通过。 [无头实跑](../logs/development/beta3-p0-comparison-branch-navigation/manifest.json)

官方 beta3 CodeEdit 可在超预算项目中导航 `try`/`catch` 结果的成员。加载结果和回退结果按 Kotlin 共同类型定位。返回类型冲突、缺少 catch 重载或 finally 清理依赖时拒绝。原异常作用域、条件接收者和缓冲区保全回归通过。 [无头实跑](../logs/development/beta3-p0-try-receiver-navigation/manifest.json)

官方 beta3 CodeEdit 在超预算项目中定位直接链式调用的 Kotlin 回调结果成员。实测尾随和括号内 lambda、准确重载及可空 `let`。类型错误、真实编译歧义或缺少关键工厂与投影候选时拒绝，原推断回调和缓冲区保全通过。 [无头实跑](../logs/development/beta3-p0-direct-callback-receiver-navigation/manifest.json)

官方 beta3 无头 CodeEdit 已验对单个委托变量的成员补全。超预算项目中，显式类型、推断类型、标准 `lazy` 和当前脚本的顶层委托具有同一准确成员列表。真实确认只替换原生补全的单词范围，保留行尾注释。不可见成员不出现，类型错误或精确 `getValue` 候选缺失时拒绝。 [无头实跑](../logs/development/beta3-p0-delegated-member-completion/manifest.json)

超预算项目的前缀补全会核对工厂推断和复制局部变量的接收者类型。官方 beta3 CodeEdit 在保留正确菜单的同时，拒绝参数个数不匹配和精确工厂缺失时的回退候选。现有委托补全与局部重载导航复验通过。 [实跑证据](../logs/development/beta3-p0-inferred-local-menu/manifest.json)

当前缓冲区顶层不可变属性从括号内的工厂调用推断接收者。官方 beta3 CodeEdit 在超预算项目中保留正确前缀菜单，拒绝实参数量错误和更精确工厂超出索引预算时的错误回退。磁盘内容未改，委托、局部补全及限定局部导航复验通过。 [实跑证据](../logs/development/beta3-p0-top-level-factory-menu/manifest.json)

大型项目的本地不可变变量可从 try/catch/finally 推断接收者并跳到准确重载。官方 beta3 CodeEdit 验证精确类型、宽类型与括号形态，拒绝错误类型或缺失 catch／finally 依赖，未保存缓冲区和磁盘内容保持原样。预算内和直接 try 接收者回归通过。 [实跑证据](../logs/development/beta3-p0-inferred-try-local-navigation/manifest.json)

超出常规索引预算时，括号包裹的调用和构造器仍由 Kotlin 编译器确定局部变量类型与成员重载。官方 beta3 CodeEdit 保留正确跳转，并拒绝分组内错误实参及缺失精确重载依赖。嵌套遮蔽、缓冲区与磁盘保全通过。 [实跑证据](../logs/development/beta3-p0-grouped-local-initializer-navigation/manifest.json)

超出索引预算时，when 内声明的由工厂调用推断类型的局部变量可安全导航。官方 beta3 CodeEdit 保持正确重载跳转，并拒绝错误参数或缺失工厂候选。现有类型判断、分支遮蔽、歧义拒绝和磁盘保全复验通过。 [实跑证据](../logs/development/beta3-p0-when-declared-factory-subject/manifest.json)

when 声明变量支持限定工厂、导入链和可空安全调用的重载跳转。官方 beta3 CodeEdit 在超预算项目保持三个正确目标，并拒绝错误实参和无法核验的精确工厂。常用局部变量和已通过的普通工厂调用复验保持绿色。 [实跑证据](../logs/development/beta3-p0-qualified-when-subject-navigation/manifest.json)

when 声明的局部接收者可从完整 if 和 try/catch/finally 分支推断类型。官方 beta3 CodeEdit 在超预算项目从无法跳转改为到达准确重载，仍拒绝错误条件与缺失 catch／finally 依赖。预算内及原有直接局部变量回归通过。 [实跑证据](../logs/development/beta3-p0-when-branch-subject-navigation/manifest.json)

when 声明的局部接收者可从已完整索引的安全访问 Elvis 与直接回退调用推断。官方 beta3 CodeEdit 在 6 和 786 个源码文件中各验证四处精确跳转。更精确的回退超出单文件预算时，拒绝误跳到宽类型重载，保留未保存文本和磁盘。已登记无头常规门禁。 [实跑证据](../logs/development/beta3-p0-when-elvis-subject-navigation/manifest.json)

超预算项目中的 `this@当前类` 可导航到已证明的实例成员和跨文件扩展重载。官方 beta3 CodeEdit 在 4 和 274 个源码文件中验证同文件及跨文件的精确 Int 重载，未知标签与漏掉精确候选时拒绝跳转，未保存文本和磁盘保全。正式函数作用域专项通过。 [实跑证据](../logs/development/beta3-p0-direct-this-label-navigation/manifest.json)

已证明的当前类可在 `super@当前类` 与 `super<直接父接口>@当前类` 中用作导航标签。官方 beta3 CodeEdit 在 5 和 275 个文件验证父类泛型重载与指定接口 Int 重载，未知标签、菱形歧义与候选缺失时拒绝，未保存文本及磁盘内容保全。正式继承专项通过。 [实跑证据](../logs/development/beta3-p0-labelled-super-navigation/manifest.json)

函数头的默认参数使用有符号十进制整数的常量大小比较时，已证明的接收者仍可做精确导航。官方 beta3 CodeEdit 在 272 文件中从一项准确跳转恢复到四项，保留缺方法、插值、调用及需要的候选不完整时的拒绝，未保存文本与磁盘保全。正式默认参数专项通过。 [实跑证据](../logs/development/beta3-p0-constant-default-navigation/manifest.json)

超预算布尔谓词接收者导航。官方 beta3 CodeEdit 在 8 和 278 个文件中均准确定位 5 项，覆盖直接比较、局部成员判断、类型测试和实参重载。缺少精确 `compareTo` 或 `contains` 时拒绝跳转，保全未保存文本及磁盘内容。正式比较门禁退出 0。 [实跑证据](../logs/development/beta3-p0-predicate-navigation/manifest.json)

上下文扩展函数的接收者导航。顶层上下文扩展中的显式 this 与未限定调用从已声明的接收者和上下文建立候选闭包，由 K2 选择精确重载。官方 beta3 CodeEdit 在 274 文件从 2/5 恢复到 5/5，区分 Int 与 Any，拒绝缺失、歧义上下文及遗漏候选，保全未保存文本和磁盘。正式专项退出 0。 [实跑证据](../logs/development/beta3-p0-context-extension-navigation/manifest.json)

大项目实例成员补全的前缀闭包。有确定局部值接收者时，补全闭包排除无法作为成员调用的无接收者顶层函数，保留成员、扩展、属性、实际依赖及无法证明的声明。官方 beta3 预算组从空菜单退出 1 修复为退出 0。804 文件复验准确列出成员、扩展函数及扩展属性，缺少真正扩展时拒绝，保全未保存文本和磁盘。 [实跑证据](../logs/development/beta3-p0-bound-prefix-menu-budget/manifest.json)

括号和属性链的实例成员补全。非空补全前缀支持有值绑定的括号、属性与安全属性接收者。806 文件的真实 CodeEdit 从 1/4 恢复为 4/4，准确显示成员、扩展函数及扩展属性。遗漏实际扩展或绑定属性时拒绝，未保存文本和磁盘保全。正式预算组、长缓冲补全和精确跳转均通过。 [实跑证据](../logs/development/beta3-p0-grouped-property-menu/manifest.json)

有界方法调用结果的成员补全。值接收者经普通或安全方法调用后可按实参重载补全返回类型。809 文件 CodeEdit 从 1/5 恢复为 5/5，覆盖具名、Int 与 String 实参。遗漏精确方法或实际扩展时仍拒绝，未保存文本和磁盘保全。正式预算组和相邻长缓冲用例退出 0。 [实跑证据](../logs/development/beta3-p0-method-result-menu/manifest.json)

Elvis、if 和 when 结果的成员补全。选项可从每个分支均具备词法值证明的复合接收者产生。806 文件 CodeEdit 用例从 1/5 恢复为 5/5，覆盖窄型和公共父类型，以及完整 if 与 when。遗漏精确属性或扩展时拒绝，未保存文本和磁盘保全。正式预算组与长缓冲跳转均通过。 [实跑证据](../logs/development/beta3-p0-conditional-result-menu/manifest.json)

catch 直接重抛时的 try 结果导航。catch 只重抛其异常绑定时，导航保留异常类型和所有恢复臂的候选闭包，由 Kotlin 编译器确定结果类型及重载。277 文件 CodeEdit 从 1/5 恢复为 5/5。缺少异常类型或确切恢复方法、以及无法证明的抛出继续拒绝。正式 try 专项通过，未保存内容及磁盘保全。 [实跑证据](../logs/development/beta3-p0-catch-rethrow-navigation/manifest.json)

信号 connect 的直接绑定方法引用导航。官方 beta3 的 276 文件 CodeEdit 由 1/5 提升至 5/5。真实信号的普通参数、具名参数和属性链接收者均跳到 SignalArgs 重载，独立消费者仍跳到 String 重载。私有处理器、错误 owner 及只剩 Any 回退时继续拒绝。小项目、未保存缓冲区、磁盘及既有 typed-val 正式回归均通过。 [实跑证据](../logs/development/beta3-p0-direct-signal-reference/manifest.json)

索引读写里的回调重载导航。大型项目中，Kotlin 直接把绑定方法引用传给索引 get，或作为简单 set 的右侧值时，跳转按各自的调用类型选择目标。279 文件 CodeEdit 从 1/5 提升至 5/5。缺少精确方法或索引操作符时拒绝，保留缓冲区、光标和磁盘。正式回归退出 0。 [实跑证据](../logs/development/beta3-p0-indexed-callback-reference/manifest.json)

Kotlin 中缀 DSL 的绑定回调导航。直接传给真实 Kotlin 中缀函数的绑定方法引用使用消费签名确定重载。281 文件项目从 1/5 恢复为 5/5。普通函数误用、双接口歧义、不可见或遗漏精确声明时继续拒绝，草稿、磁盘和光标保持完好。 [实跑证据](../logs/development/beta3-p0-infix-callback-reference/manifest.json)

显式泛型回调里的源码导航。真实 Kotlin 限定回调带显式类型实参时，保留泛型及回调消费签名，支持具名回调与嵌套项目类型。283 文件 CodeEdit 从 1/5 提升到 5/5。私有、歧义、缺失类型或遗漏精确方法和消费声明时继续拒绝，保全草稿和磁盘。 [实跑证据](../logs/development/beta3-p0-generic-callback-navigation/manifest.json)

Gradle 源集中的展开实参链式导航。280 文件项目的 CodeEdit 从 1/5 提升到 5/5。四种展开实参都定位到 Gradle 源集中的精确声明。私有、歧义、错误实参与遗漏窄重载仍拒绝，第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

Gradle 源集的别名工厂导航。Gradle 源集间经 `as` 导入的工厂调用在带括号和具名实参时保留精确候选。281 文件真实 CodeEdit 从 4/5 恢复到 5/5，缺少窄工厂或精确成员仍拒绝。正式 14 个目标和第二标签隔离均通过。 [实跑证据](../logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

同一编辑缓冲区的顶层工厂导航。源码超预算时，真实 CodeEdit 对当前草稿中具有显式返回类型的工厂按具名实参选择 Int 或 Any 重载。16 个正式目标、错误实参拒绝、缺精确返回类型拒绝和第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

同包跨文件工厂导航。源码超预算时，真实 CodeEdit 通过完整同包候选和显式返回类型匹配 Int／Any 重载。18 个目标与第二标签隔离通过，候选缺失及推断返回类型继续拒绝。 [实跑证据](../logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

全限定工厂接收者导航。超预算源码中的包全限定普通工厂按显式返回类型和完整候选闭包跳转。20 个真实 CodeEdit 目标及第二标签隔离通过，遗漏重载、推断返回类型和根遮蔽仍拒绝。 [实跑证据](../logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

跨行及注释分隔的全限定工厂导航。CodeEdit 从 Kotlin 语法结构提取普通全限定工厂路径，空白、折行和块注释不会改变跳转。保留精确候选闭包、拒绝控制以及第二标签隔离。 [实跑证据](../logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

try/catch 结果的成员补全。真实 CodeEdit 在预算外项目中按 Kotlin 编译器证明 try/catch 结果类型，再发布匹配成员。保留超限和不完整候选的拒绝，以及未保存缓冲区和磁盘内容。 [实跑证据](../logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

带花括号的 if 和 when 结果补全。在大型项目的真实 CodeEdit 中，单值分支块按 Kotlin 类型推断提供匹配成员。保留原有无花括号对照、候选遗漏拒绝和未保存内容。 [实跑证据](../logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

带非空断言、下标和类型转换的接收者补全。真实 CodeEdit 在大型项目中按推断类型补全 `!!`、下标、`as` 和 `as?` 的接收者，保留未保存文本，并在候选超出索引预算时拒绝给出未证实的扩展成员。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

带局部 val 的分支结果补全。真实 CodeEdit 在 806 文件的工程中验证 if、when 主体绑定与 try/catch 的块结果接收者。成员、继承成员、扩展函数与扩展属性均按候选闭包补全，遗漏候选时返回空菜单，草稿和磁盘文件保全。 [实跑证据](../logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

带解构和提前退出的接收者补全。真实 CodeEdit 在 806 文件工程验证分支解构结果、Elvis 提前 return 或 throw，以及 catch 直接重抛后的补全。候选闭包不足时返回空菜单，未保存草稿与磁盘内容均保留。 [实跑证据](../logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

显式泛型和 vararg 展开结果补全。真实 CodeEdit 在 807 文件工程中补全显式类型实参的调用与展开调用结果。类型别名、精确重载或扩展候选超出预算时返回空菜单，未保存草稿和磁盘文件均保留。 [实跑证据](../logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

尾随和命名 lambda 调用结果补全。真实 CodeEdit 在 807 文件工程中补全限定调用的尾随和具名 lambda 结果。精确变换重载、扩展函数或扩展属性超出预算时返回空菜单，草稿和磁盘内容保留。 [实跑证据](../logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

函数值与 invoke 返回值补全。真实 CodeEdit 在小型与 807 文件工程分别通过三项补全。扩展函数、扩展属性或参与解析的精确 invoke 重载超出索引预算时拒绝补全，保留未保存草稿和磁盘源文件。 [实跑证据](../logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

提前退出分支中的接收者补全。真实 CodeEdit 在小型及 807 文件工程补全 if／when 表达式仍可返回的接收者，即使其他分支抛异常或直接返回。遗漏参与推断的精确重载、扩展函数或属性时拒绝补全，保留草稿和磁盘源文件。 [实跑证据](../logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

显式 this 和 super 接收者补全。真实 CodeEdit 在小型和 807 文件工程补全带标签的类与扩展接收者，以及显式父接口调用的返回值。缺少精确父接口、扩展函数或属性时拒绝补全，保留草稿和磁盘源码。 [实跑证据](../logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

推断返回值的作者成员补全。真实 CodeEdit 在小型和 807 文件工程补全表达式体成员的推断返回值，含跨文件父接口选择。缺少父接口、扩展函数或扩展属性时拒绝补全，保留草稿和磁盘源码。 [实跑证据](../logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

推断属性接收者的跨文件导航。真实 CodeEdit 在 278 文件超预算工程定位四个精确目标，涵盖 this 初始化器、表达式体 getter、跨文件构造器及扩展重载源码行。类型错误或遗漏精确扩展、父类型时拒绝跳转，保留缓冲区及磁盘文件。 [实跑证据](../logs/development/beta3-p0-main-property-lookup-watch-diagnostics-import-math/manifest.json)

属性 getter 内的精确跨文件导航。真实 CodeEdit 在 278 文件工程识别显式返回类型 getter、推断表达式 getter 和块体 getter，精确定位源码与重载行。错误实参、非属性构造参数及遗漏必要声明时拒绝跳转，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-getter-lookup-inline-steps-workspace-math/manifest.json)

属性 setter 内的精确跨文件导航。真实 CodeEdit 在 278 文件工程识别显式或推断属性类型、setter 参数和后备字段赋值，四个目标定位到准确声明行。错误实参、不可见构造参数及遗漏精确候选时拒绝跳转，保留草稿和文件。 [实跑证据](../logs/development/beta3-p0-main-setter-navigation-inline-lookup-export-math/manifest.json)

运算结果的成员补全。真实 CodeEdit 在 807 文件工程补全有作用域证明的中缀、二元及一元运算结果。共四项精确菜单，缺少扩展函数、属性或竞争的精确重载时拒绝补全，保留草稿和磁盘源码。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-inline-ranges-export-all-math/manifest.json)

括号表达式调用结果的补全。真实 CodeEdit 在 7 和 807 文件工程验证括号内函数值、条件选择的函数值和属性函数值。四项精确补全、42 项前缀回归和四处精确跳转通过。缺少扩展函数、属性或更精确的 invoke 声明时拒绝相关结果，保留草稿和磁盘源码。 [实跑证据](../logs/development/beta3-p0-main-callable-menus-inline-mutations-vcs-history/manifest.json)

索引和嵌套调用所得函数值的补全与跳转。真实 CodeEdit 支持索引、非空断言和调用返回的函数值。807 文件工程四项精确菜单、45 项前缀回归和四处精确跳转通过。缺少更精确的 get、invoke 或目标扩展时拒绝错误结果，保留草稿和磁盘源码。 [实跑证据](../logs/development/beta3-p0-main-computed-callables-inline-values-vcs-budget/manifest.json)

限定调用返回函数值的补全与跳转。真实 CodeEdit 在 9 和 809 文件工程验证限定调用、安全调用和三段连续调用的结果。809 文件条件四项菜单全通过，48 项前缀回归和四处精确跳转通过。缺少关键候选时拒绝错误结果并保留草稿。 [实跑证据](../logs/development/beta3-p0-main-qualified-invoke-file-watch-composite-clipboard-exports/manifest.json)

具名局部工厂结果的补全。真实 CodeEdit 在 9 和 809 文件工程支持具名局部工厂的直接调用、局部别名及后续函数捕获结果。四项精确补全、51 项前缀回归和局部函数导航及拒绝回归通过。缺少关键候选时拒绝错误结果并保留草稿。 [实跑证据](../logs/development/beta3-p0-main-named-local-results-packed-watch-clipboard-replay-git-hunks/manifest.json)

分支内具名工厂结果的补全。真实 CodeEdit 在 9 和 809 文件工程验证 if、when 和 try 分支内具名局部工厂的结果。大工程四项精确菜单、四处定义跳转和 54 项前缀回归通过。拒绝跨分支使用局部函数及缺少关键候选的结果，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-branch-factories-set-watch-typed-metadata/manifest.json)

先清理再提前退出的分支补全。真实 CodeEdit 在 9 和 809 文件工程验证 if、when 和 catch 分支先清理再返回或抛出。大工程四项菜单、四处定义跳转与 57 项前缀回归通过。拒绝越域局部值、错误实参和缺失候选，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

try 提前退出后由 catch 产生结果的补全和跳转。真实 CodeEdit 在 9 和 809 文件工程验证 try 主体返回或抛出、catch 继续抛出或提供结果。较大工程四项精确补全、四处定义跳转与 60 项前缀回归通过。拒绝错误实参、越域局部值和缺失候选，保留草稿。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

超预算项目中的 Kotlin 二进制扩展别名补全。真实 CodeEdit 在按前缀补全时把未在源码声明的别名交给 K2 解析，先排除可能冲突的源码前缀。标准库扩展别名返回精确候选，缺失导入和错误接收者保持拒绝，1,116 文件编译器图通过。 [实跑证据](../logs/development/beta3-p0-main-binary-alias-scope/manifest.json)

构造别名、函数值和推断工厂的精确导航核销。真实 CodeEdit 核对直接和别名构造中函数值遮蔽、字符串模板与显式工厂的实际声明。可核验推断工厂定位到精确扩展。候选遗漏、无效实参和不支持的包限定形态仍拒绝。接收者专项的外层时限由实测引擎限额和夹具准备时间推导。 [实跑证据](../logs/development/beta3-p0-main-receiver-contracts/manifest.json)

大型项目普通扩展函数的源码导航。279 文件的真实 CodeEdit 跳转从 2/5 提升到 5/5，覆盖显式 this 和继承属性链。隐式与上下文接收者仍通过，私有、歧义和精确声明遗漏仍拒绝，第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

高级导入子资源选项使用结构化声明。实际 glTF 高级导入验证显示、保存、重导入与同级保全。重复键及超宽用法整表拒绝，恢复和注销通过。Kotlin 与官方 C# 十项结果一致。 [实跑证据](../logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

Inspector 属性剪贴板的资源引用。官方 Kotlin 与 C# 无头流程的 11 项结果一致。脚本取得独立资源引用，覆盖剪贴板后仍可读取，支持显式释放和退出清理。旧无参读取仍拒绝资源。通过公开接口设置剪贴板并提交实际 Inspector 属性，验证应用后仍由引擎持有的引用。 [实跑证据](../logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

自定义 Inspector 属性行解绑和重绑。Kotlin 公开绑定允许清除 EditorProperty 的对象、底部编辑控件和标签引用。真实属性行的解绑、旧对象和控件释放、布局展开与回退及重新绑定，共六项与官方 C# 一致。 [实跑证据](../logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

旧 Dock 标签图标可清除。Kotlin 的 EditorPlugin 可为已注册的旧 Dock 标签清除图标。实际标签的安装、清除、纹理释放、重绑、解绑和移除共六项与官方 C# 一致。 [实跑证据](../logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

清空当前检查的场景节点。EditorInterface.editNode(null) 清空实际 Inspector 并解除旧节点的属性列表通知，原节点继续存活且可检查另一节点。清空相关六项、原有十四项及回调序列在官方 C# 与 Kotlin 一致。 [实跑证据](../logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

清除 TreeItem 列的字体和样式。TreeItem 每列可单独清除自定义字体和样式，其他列继续保持原有引用。同列重绑和 Tree 销毁时释放资源，真实无头编辑器的七项结果与官方 C# 一致。 [实跑证据](../logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

Theme 资源条目的空占位。Theme 的字体、图标、样式和音频条目可清除资源而保留槽位。验证实际主题回退、旧引用释放和保存重载，Kotlin 与官方 C# 的真实无头行为一致。 [实跑证据](../logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

清除粒子材质参数的曲线。`ParticleProcessMaterial.setParamTexture(parameter, null)` 清除指定参数曲线并更新原生属性状态，释放旧资源。安装、参数隔离、回退、重绑及保存重载等无头编辑器行为与官方 C# 一致。 [实跑证据](../logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

清除 Shader 的指定默认纹理槽。`Shader.setDefaultTextureParameter(name, null, index)` 清除指定槽并释放旧引用，保留相邻槽。重新绑定和 Shader 保存重载边界均通过，Kotlin 与官方 C# 的九项结果一致。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

选择性清除 2D 与 3D CPU 粒子曲线。`CPUParticles2D` 与 `CPUParticles3D` 的 `setParamCurve(parameter, null)` 只清除指定参数的曲线，释放旧引用并保留其他曲线。保存重载、重新绑定及释放通过，Kotlin 与官方 C# 的 16 项检查一致。 [实跑证据](../logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

AStar 代价回调遵守原生 Float32 位宽。官方 beta3 无头实测 AStar2D、AStar3D 与 AStarGrid2D。有限 Double 若窄化为无穷，回调退回引擎的原有距离或预设启发函数。可表示值和显式非有限值沿用官方 C# 行为，三类脚本卸载后原生路径恢复。 [实跑证据](../logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

恢复指定子树的默认多人游戏接口。`SceneTree.setMultiplayer(null, rootPath)` 清除指定子树的覆盖并恢复继承。同级子树的接口、重新绑定和旧引用释放通过；空路径的默认接口清除仍由引擎拒绝。Kotlin 与官方 C# 的 11 项结果一致，覆盖率门禁通过。 [实跑证据](../logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

清除指定骨骼分组的纹理。`SkeletonProfile.setTexture(groupIdx, null)` 清除一个分组的纹理并释放旧引用，保留相邻分组，向 BoneMap 转发变更。原生 Inspector 属性、只读配置保护和两种资源格式保存重载通过。Kotlin 与官方 C# 的 13 项结果一致。 [实跑证据](../logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

类型化导入选项保留数学值。EditorImportPlugin 可在原生导入面板读取和修改 Vector2、Vector2i、Vector3、Vector3i、Rect2i 与 Color。Kotlin、官方标准版和签名 C# 对照生成的三个 PNG 逐字节一致。无效类型或非有限分量保留上次成功产物，超出 Float32 的声明拒绝发布，验证注销清理及高级场景导入边界。 [实跑证据](../logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

场景格式导入保留数学选项。EditorSceneFormatImporter 在原生场景导入设置发布和读取 Vector2、Vector2i、Vector3、Vector3i、Rect2i 与 Color。Kotlin、官方标准版和签名 C# 的共享场景行为一致，五份场景产物及 Float32 溢出、选项更新和注销清理已核对。文件导入数学选项也已纳入正式 C# 对照。 [实跑证据](../logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

伴随资源导入保留数学覆盖项。EditorImportPlugin.importCompanion 同步重导入时保留六种原生数学值。Kotlin、官方标准版与签名 C# 的九项行为一致，子资源逐字节相同。无效数学覆盖在子导入器派发前拒绝，既有产物、来源信息及回调清理已核对。正式 C# 回归新增场景格式导入和五份场景产物摘要。 [实跑证据](../logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

场景后处理的数学选项进入正式对照。普通场景后导入与高级场景节点设置都实测六种数学值的默认值、编辑后重导入、溢出原子拒绝和注销。两条真实 glTF 工作流与伴随导入已加入正式 C# 对照，记录退出码和场景产物 SHA-256。 [实跑证据](../logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

文件导入面板支持十种新增数学选项。EditorImportPlugin 由六种扩展到十六种原生数学值，真实导入面板核对类型、默认值和编辑后重导入。Kotlin、签名 C# 和官方标准版生成的三个 PNG 逐字节相同，错型及 Plane 窄化溢出被拒绝。其余四条正式导入对照也通过。 [实跑证据](../logs/development/beta3-p0-main-property-lookup-watch-diagnostics-import-math/manifest.json)

编辑器场景状态与 Dock 布局保留数学值。Kotlin、官方标准版和签名 C# 的真实场景保存和重开保留 16 种数学值，拒绝无效数学输入。Dock 四阶段保存、恢复、拒绝与恢复原配置核对 Color 和 Transform2D。归档场景状态和布局的原生配置。 [实跑证据](../logs/development/beta3-p0-main-getter-lookup-inline-steps-workspace-math/manifest.json)

导出选项保留颜色、矩形和三维变换。Kotlin 导出插件的原生预设与策略覆盖保留 Color、Rect2i 和 Transform3D。拒绝非有限或窄化溢出，原始预设值保持独立。Kotlin、官方标准版与签名 C# 都通过 Debug、Release 等六种 PCK 子进程，核对真实导出内容与校验值。 [实跑证据](../logs/development/beta3-p0-main-setter-navigation-inline-lookup-export-math/manifest.json)

导出选项覆盖十六种数学值。Kotlin、官方标准版与签名 C# 的实际插件导出核对十六种数学值的默认值、作者值及策略覆盖，Debug、Release 等六类 PCK 子进程均通过。真实自定义平台回调验证 Basis 和 Projection 的编辑、配置保留及导出拒绝。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-inline-ranges-export-all-math/manifest.json)

Inspector 复合剪贴板快照。Kotlin 与官方 C# 均经原生 Inspector 验证嵌套带类型字典、PackedByteArray、精确 Int64、共享资源引用、源容器变更后的快照、显式释放及宿主退出清理。原有资源粘贴回归通过。 [实跑证据](../logs/development/beta3-p0-main-qualified-invoke-file-watch-composite-clipboard-exports/manifest.json)

Inspector 复合剪贴板的写回。Kotlin 与签名官方 C# 在原生 Inspector 原样写回带类型的嵌套字典、打包值和资源引用，来源释放后由剪贴板保持引用，清空后释放。Kotlin 拒绝已释放的引用并保留现有内容。 [实跑证据](../logs/development/beta3-p0-main-named-local-results-packed-watch-clipboard-replay-git-hunks/manifest.json)

Object 类型化元数据快照和写回。Kotlin 与签名官方 C# 使用原生 Object 元数据核对嵌套字典类型、打包字节、精确 Int64 和共享资源。包含源容器修改后读取、写回、清空释放及所有者退出。Kotlin 写入前拒绝已释放的引用。 [实跑证据](../logs/development/beta3-p0-main-branch-factories-set-watch-typed-metadata/manifest.json)

官方 C# 对照记录实际运行产物。导出选项对照记录实跑的标准引擎、部署的 Kotlin 动态库、构建产物和工具锁的 SHA-256。验收首尾产物一致，Kotlin 与官方 C# 导出专项通过。 [实跑证据](../logs/development/beta3-p0-main-callable-menus-inline-mutations-vcs-history/manifest.json)

正式对照纳入属性快照。正式 C# 门禁涵盖 Object 元数据与 Inspector 剪贴板两种属性快照。本轮锁定引擎的专项入口跑通两类工作流，保留独立 Kotlin Inspector 回归，核对起止引擎和原生库摘要。 [实跑证据](../logs/development/beta3-p0-main-branch-factories-set-watch-typed-metadata/manifest.json)

Animation VALUE 键的复合值写入。Kotlin 与官方 C# 通过类型化关键帧插入、替换、保存、重载和 AnimationPlayer 离散播放。保留字典类型、打包数组、资源引用和关键帧过渡，拒绝错误轨道或已释放资源。已接入正式 C# 对照门禁。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

OptionButton 和 PopupMenu 元数据快照写入。Kotlin 与签名官方 C# 经真实弹出菜单快捷键触发选项，保存 StringName 字典键、嵌套打包值、精确 Int64 和资源引用。越界或引用失效的写入被拒绝，清空后资源回收。已接入正式 C# 对照门禁。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

API 覆盖率门禁核对可空签名。按历史声明逐一核对 56 个已有验收依据的可空参数，维持 166 个类型化数组成员的原有检查。56 个回退、同一方法的其他参数变化和未批准成员变化均被捕获。完整覆盖率门禁退出 0，引擎实跑产物的 API 摘要与生成清单一致。 [实跑证据](../logs/development/beta3-p0-api-nullable-coverage-gate/manifest.json)

回调前缀表达式的源码导航。282 文件项目的真实 CodeEdit 从 1/5 提升到 5/5，前缀逻辑取反和一元正负都可跳到正确成员和重载。增减更新、无法证明的目标仍拒绝，第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

性能分析计入已核验的 Kotlin 直接调用。远程分析显示七个声明，包含具名参数三次、已捕获异常一次、同一声明经引擎和 Kotlin 直接调用各一次。外层自耗时排除子调用。保留直接调用断点、旧逐帧和启停行为。 [实跑证据](../logs/development/beta3-p0-main-direct-profiler-method-keys/manifest.json)

回调内迭代变量的源码导航。281 文件项目的真实 CodeEdit 跳转从 1/5 提升到 5/5，覆盖作者回调中的 for、同循环 break 和 continue，以及实际迭代元素的重载。当时尚未覆盖 while。标签跳转和缺失精确迭代器仍拒绝。第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

带局部早退的回调导航。Kotlin 作者回调允许按当前消费调用的标签局部早退。超预算 CodeEdit 用例从 1/5 提升到 5/5，覆盖早退后的调用、返回表达式内调用和 Unit 裸早退。外层、缺失标签及精确候选缺失仍拒绝，第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

性能分析按继承方法的声明归并。官方远程逐帧与累计统计合并同一声明。普通容量下继承调用为 3 次，受限时为 99 次，两个独立覆写仍分别可见。保留工作线程、嵌套自耗时和启停的既有验收。 [实跑证据](../logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

作者局部集合共享调试预算。远程调试的八个停点和八次 Watch 通过。普通 Locals 在嵌套集合超过共享项数预算时返回提示，保留预算内值、packed 类型以及对自定义集合的拒绝。访问器、已转换入参和数学行回调通过对照。 [实跑证据](../logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

显式导入的顶层回调导航。281 文件的真实 CodeEdit 跳转从 1/5 提升到 5/5，跨包显式导入与重命名导入均按回调参数跳到确切重载。歧义、私有、遮蔽及缺少精确候选时拒绝，第二标签隔离及草稿、光标和磁盘保全通过。 [实跑证据](../logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

引擎访问 Kotlin 属性时进入作者断点。官方终端四个停点通过，其中三个由外部引擎读写触发。不同实例分别定位，错误值拒绝，调试器查看暂停中的 getter 不再递归读取。原有访问器和 Watch 回归通过。 [实跑证据](../logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

调试器读取整数键 Map。远程调试 Locals 和 Watch 保留标准 Kotlin Map 的有符号整数键和字符串键，区分 `9` 与 `"9"`。四个读取停点和四个边界停点通过，超界、无符号键和转换后冲突的键继续拒绝，原有属性容器 Watch 回归通过。 [实跑证据](../logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

暂停中的 Kotlin getter 避免重复执行。从 Kotlin 内部进入 getter 断点时，裸 Watch、self 限定 Watch、Members 及调用者帧均不再重新执行该 getter。5 个停点通过，验证外部入口、不同实例和同名扩展负控。 [实跑证据](../logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

调试器预览 ULong 容器实参。方法入口的嵌套列表和字符串键字典按 ULong 解释值，超出 Godot 有符号整型范围的值以精确十进制文本显示。通过实际终端 Watch 核对空值、预览预算和底层传输。复合 Watch 的临时 Expression 构造引用随求值释放，同一回归的泄漏从 17 个降为 0。 [实跑证据](../logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

调试器预览 Float32 容器实参。终端 Watch 与 Kotlin 实际调用使用一致的 Float32 舍入。嵌套数组和字符串键行字典在方法入口按同一有界规则预览，超预算继续拒绝；原 ULong 行和成员 Watch 回归通过。 [实跑证据](../logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

调试器预览 ULong 键行字典。终端 Watch 读取类型明确的 ULong 键行字典。Godot INT 范围内的键保留整数类型，宽键用精确十进制文本显示，可按相应类型索引。保持真实调用的无符号位和通用 Map 的拒绝契约。 [实跑证据](../logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

无效位置索引的 Watch 避免提前读取 getter。真实终端 Watch 验证应失败的越界位置表达式不执行无关 getter。有效索引、布尔表达式、字符串以及正常成员读取仍按官方表达式规则处理。 [实跑证据](../logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

调试器保留嵌套打包数组的类型。真实 Ogg 导入断点的 Watch 可以读取预算内的原生打包字节数组，超过共享预算时拒绝展开，导入状态和原有打包数组 setter 快照保持正常。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

调试器保留 StringName 与 NodePath 字典键。真实作者断点的 Watch 保留命名资源组和路径资源组字典键的原生类型。键归一化碰撞、String 与 StringName 同名及超过预览预算时拒绝整份快照。正常资源读写及原有打包数组局部值仍通过。 [实跑证据](../logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

调试器保留混合标量字典键。真实 Mesh LOD 断点验证有限浮点键与整数、布尔和空键各自保留类型。探针覆盖两个作者断点与 23 项 Watch，浮点别名与非有限键使整份快照拒绝展开，运行时网格不变。 [实跑证据](../logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

调试器保留原生 Color 字典键。真实 DPITexture 调色映射断点保留 Color 键类型与 Alpha 区分。两个作者断点和 13 项 Watch 通过，Float32 舍入或正负零导致键重合时拒绝整份预览，原有资源及图像状态保持正常。 [实跑证据](../logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

调试器保留 Translation 文本数组键。真实 Translation.messages 工作流在两个作者断点通过 15 项 Watch 检查。键和单元内容纳入共享预算，重复、嵌套、不可安全读取的数组或无效文本使整份预览拒绝展开。项目翻译数据保持正常。 [实跑证据](../logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

调试器保留整数几何字典键。官方 beta3 无头调试在 FileAccess 字节往返的真实 Kotlin 停点通过九项 Watch。Vector2i、Vector3i、Vector4i 和 Rect2i 保留类型及 32 位坐标，包括整数边界和错误键拒绝。 [实跑证据](../logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

调试器保留浮点几何字典键。官方 beta3 无头调试在两个 Kotlin 停点通过 30 项 Watch，覆盖 FileAccess 快照和作者字典、几何键与内置类型标签，以及 Float32 舍入和正负零导致的键冲突拒绝。 [实跑证据](../logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

调试器保留打包数组字典键。官方 beta3 无头调试在两个 Kotlin 停点通过 29 项 Watch。保留空的及内容相同的不同原生 Packed 类型、文件快照型别和类型化字典值，拒绝超预算、含无效文本或缺少键型别的原始列表。 [实跑证据](../logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

调试器保留复合 Array 与 Dictionary 键。官方 beta3 无头调试在两个 Kotlin 停点通过 32 项 Watch。保留 FileAccess 独立快照和作者键的原生类型、嵌套内容、顺序和类型标签，拒绝键别名、超预算以及含对象、脚本或信号引用的复合值。 [实跑证据](../logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

Watch 拒绝把诊断占位当成变量。官方 beta3 终端断点通过 16 项 Watch。不可读取的集合和含不可读取成员的快照在复合表达式中拒绝求值，直接查看仍显示原因。相同内容的真实字符串和完整集合可以继续求值。 [实跑证据](../logs/development/beta3-p0-main-property-lookup-watch-diagnostics-import-math/manifest.json)

内联标量运算符进入作者调试帧。官方 beta3 实测 unaryPlus、plus 与 rem 三组声明断点、单步进入运算体和跳出到未设断点的调用者。验证作者实参、栈帧、实际求值顺序和跨实例拒绝，原非内联对照共 50 个停点。 [实跑证据](../logs/development/beta3-p0-main-getter-lookup-inline-steps-workspace-math/manifest.json)

内联比较、包含与索引读取的作者调试帧。官方 beta3 验证私有标量 compareTo、contains 和 get 的八个预期远程停点，覆盖声明断点、单步与调用者局部状态。相邻非内联比较和索引回归通过 80 个停点，保持不透明对象比较的拒绝边界。 [实跑证据](../logs/development/beta3-p0-main-setter-navigation-inline-lookup-export-math/manifest.json)

内联区间和中缀调用的作者调试帧。官方 beta3 远程调试通过六个内联 Long 中缀和区间停点，覆盖声明断点、单步进出、准确调用者行、源参数与求值顺序，跨实例调用继续走原行为。33 个相邻回归停点通过。 [实跑证据](../logs/development/beta3-p0-main-operator-menus-inline-ranges-export-all-math/manifest.json)

内联索引写入和原地累加的作者调试帧。官方 beta3 验证 6 个私有内联索引写入和 Long 原地累加停点，覆盖声明断点、单步进入、跳回准确的调用者行、参数及副作用顺序。44 个相邻停点通过。 [实跑证据](../logs/development/beta3-p0-main-callable-menus-inline-mutations-vcs-history/manifest.json)

私有值类型内联加法与比较的作者调试帧。官方 beta3 验证六个停点，包括声明断点、单步进入和跳回准确调用者行。加法保留私有结果类型，比较只显示不可展开的参数标记。43 个相邻运算和写回停点通过。 [实跑证据](../logs/development/beta3-p0-main-computed-callables-inline-values-vcs-budget/manifest.json)

FileAccess 字典的原生 FLOAT 键 Watch。官方 beta3 真实文件往返、断点和 13 项 Watch 通过。保留负零位模式、NaN 载荷、正负无穷和双精度键的原生语义。相邻作者字典的 23 项 Watch 验证其拒绝规则。 [实跑证据](../logs/development/beta3-p0-main-qualified-invoke-file-watch-composite-clipboard-exports/manifest.json)

原生 PackedArrayKey 值的 Watch。官方 beta3 真实 FileAccess 断点通过 13 项 Watch，直接预览原生 Packed 类型、文本、Float32 精度、NaN 和正负零。相邻打包字典键 29 项 Watch 通过。 [实跑证据](../logs/development/beta3-p0-main-named-local-results-packed-watch-clipboard-replay-git-hunks/manifest.json)

标准 Kotlin Set 的有界 Watch。官方 beta3 在真实贴图应用的作者断点中验证九项 Watch。两个目标的实例 ID 与集合迭代顺序一致。65 个目标超出预算时显示拒绝信息，全部贴图仍正常应用。 [实跑证据](../logs/development/beta3-p0-main-branch-factories-set-watch-typed-metadata/manifest.json)

StringBuilder 的作者 Watch。官方 beta3 在真实缓冲池及边界断点通过 27 项 Watch。预览保留清空前后的实际文本、Unicode 和嵌套文本。超预算或无效内容显示拒绝，自定义 CharSequence 的访问器没有调用。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

标准 Kotlin 整数区间和等差数列的作者 Watch。官方 beta3 在真实作者断点验证 18 项 Watch，包含 Long 极值、空区间、递减步长和嵌套区间。超出 64 项时拒绝快照，源程序正常返回结果。官方 GDScript 对照通过 16 项。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

复合 Watch 的 Unicode 标识符边界。复用 Godot 的 Unicode 标识符规则。汉字前后缀、组合附标和辅助平面码点都能正确区分。3 个实际停点和 41 次 Watch 通过，原本 3 次无关 getter 读取降为 0。 [实跑证据](../logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

场景后导入插件注册结构化选项。真实 glTF 导入回调发布经过验证的默认值。重导入使用导入配置的覆盖值，重复键和超宽用法整批拒绝，注销释放通过。Kotlin 与官方 C# 七项结果一致，各生成三个场景产物。 [实跑证据](../logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

终端 Watch 区分成员输入和选择器。官方终端三个停点和 33 次 Watch 通过。嵌套字典、带空格选择器和同名方法标签不会额外读取当前帧属性。裸成员、位置参数、异常和此前短路预读保留。 [实跑证据](../logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

操作符表达式中的处理器导航。保留加号和区间操作符右侧绑定成员引用的准确消费签名。281 文件真实 CodeEdit 跳转由 1/5 提升到 5/5，超预算时仍跳到确切重载，私有、歧义和精确候选遗漏继续拒绝。第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

固定无符号集合的真实调试值。六个远程停点与六次 Watch 均通过。引擎 PackedInt64Array 显示为 Kotlin UByte 列表，过 64 项仅拒绝预览，错型和无符号越界拒绝，ULong 在 Variant 可表达范围内保持精确。 [实跑证据](../logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

终端 Watch 只读取相关 Kotlin 成员。官方终端三个停点与 22 次 Watch 通过。单个 getter 每次求值只读取一次，常量、字符串、无关局部值和解析失败不会读取无关成员。保留位置输入、异常和遮蔽行为。有效复合表达式仍可能预读所引用成员。 [实跑证据](../logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

解构回调参数上的源码导航。282 文件真 CodeEdit 跳转从 1/5 到 5/5，小工程既有五项结果相同。缺少分量、目标私有或歧义、候选闭包不完整仍拒绝。草稿、光标、磁盘和第二标签隔离通过。 [实跑证据](../logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

调试器显示固定集合形参的实际 Kotlin 值。Godot PackedInt64Array 转为 Kotlin List 后，Watch 与局部变量显示 List。正文中的 List 和 Map 更新可见，调用者的 Variant 保持原样。远程核对 14 个停点、10 次 Watch，覆盖 StringName、64 项上限、错型和动态 Variant。 [实跑证据](../logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

成员扩展运算符的跨行加号、减号和逻辑非保留作者操作数停点。官方 beta3 远程调试验证 11 个停点、从前缀行单步进入操作数、短路、副作用顺序及局部值。普通前缀、局部更新、扩展中缀和后备字段回归通过。 [实跑证据](../logs/development/beta3-p0-member-extension-prefix-debugger/manifest.json)

同实例、私有、非内联的标量前缀运算符支持独立调试栈帧。官方 beta3 无头远程调试验证正常和异常单步进出、作者局部值、查询成员时的调用者行保全，以及跨实例和内联调用拒绝伪停点。五组相邻回归均通过。 [实跑证据](../logs/development/beta3-p0-private-prefix-operator-frames/manifest.json)

同实例私有、最终、非内联的成员扩展 plus 支持独立调试帧和具名标量实参。官方 beta3 远程调试验证 Int／Long 重载、实参与局部值、右侧一次求值、正常与异常单步退出，并确认跨实例和内联调用无伪停。六组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-plus-operator-frames/manifest.json)

同实例、私有、非内联的成员扩展减、乘、除、取余支持独立调试帧。官方 beta3 无头远程调试确认 40 个预期停点、实参与局部值、右侧一次求值、单步退出和除零恢复。跨实例及内联调用无伪停，八组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-arithmetic-operator-frames/manifest.json)

同实例、私有、非内联的标量 compareTo 支持独立调试帧。官方 beta3 无头验证四种比较、跨行右操作数和 Long／Int 重载，共 44 个预期停点。局部值、求值顺序、正常及异常单步退出、跨实例和内联拒绝伪停均通过，六组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-scalar-comparison-frames/manifest.json)

同实例私有、非内联的标量 contains 和单标量索引 get 支持独立调试帧。官方 beta3 无头验证 36 个预期停点，包括两种重载、跨行操作数、局部值、求值顺序和异常步出。跨实例与内联无伪停，七组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-membership-index-frames/manifest.json)

同实例私有、非内联的单标量索引 `set` 支持独立调试帧。官方 beta3 无头验证 14 个预期停点，索引和右值各求值一次，帧内可读两个具名实参、旧值及真实写入结果，正常与异常步出均返回调用方。跨实例和内联负例无伪停，八组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-index-set-frames/manifest.json)

同实例私有、非内联的成员扩展 `rangeTo` 和 `rangeUntil` 在接收 Long 上界并返回标准 LongRange 时支持独立调试帧。官方 beta3 无头验证普通断点 10 停、声明单步 15 停及负控 1 停，覆盖分组、显式调用、操作数异常、调用方局部恢复，跨实例及内联无伪停。六组邻接回归通过。 [实跑证据](../logs/development/beta3-p0-private-long-range-frames/manifest.json)

同实例私有非内联成员扩展 `plusAssign(Long): Unit` 支持独立调试帧。官方 beta3 远程调试验证 `+=` 和显式调用的 10 个普通停点和 15 个单步停点。右值异常不进入运算符，正文异常步出恢复调用方局部，跨实例和内联仅停调用方。六组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-private-plusassign-frames/manifest.json)

同实例私有非内联的成员扩展 `plus(Long)` 可为返回同文件最终私有类型的运算建立独立调试帧。官方 beta3 远程调试验证 10 个普通停点、15 个单步停点、1 个负控和 8 个写回停点，覆盖左右求值、异常和局部／属性／索引写回，七组邻接回归通过。 [实跑证据](../logs/development/beta3-p0-private-script-value-plus-frames/manifest.json)

编译器已证明的单索引自定义值 `+=` 写回会在进入 setter 前刷新调用方已初始化的标量快照。官方 beta3 远程调试确认中间值由错误的 200 修正为 204，最终值保持 206，八个正式停点和三个独立复验停点、求值顺序与正负门禁均通过。 [实跑证据](../logs/development/beta3-p0-indexed-writeback-snapshot/manifest.json)

同实例私有非内联的单 Long 入参、Long 返回成员扩展中缀函数支持独立调试帧。官方 beta3 验证普通和反引号中缀、显式调用、右值和正文异常、调用方变量恢复及跨实例和内联拒绝。四组专项与七组相邻回归均退出 0。 [实跑证据](../logs/development/beta3-p0-private-member-infix-frames/manifest.json)

私有对象比较的独立调试帧。同实例、同源且同型的私有非内联成员扩展 compareTo 支持独立帧。官方 beta3 无头调试覆盖四种比较、显式调用、20 个单步停点、右值和正文异常、跨实例及内联拒绝。对象实参只显示占位，作者显式读取的标量保持可见。12 套专项和相邻复验退出 0。 [实跑证据](../logs/development/beta3-p0-private-member-object-comparison-frames/manifest.json)

when 成员判断的调用方位置。同实例私有 contains 的 when 内 in、!in 标签和显式调用现在显示各自的作者行。官方 beta3 远程调试通过 11 个普通停点、19 个单步停点及独立复验。返回值、短路、副作用顺序和调用方局部恢复一致。七组相邻回归通过。 [实跑证据](../logs/development/beta3-p0-member-when-contains-caller/manifest.json)

表达式函数的标量字面默认实参调试。同实例调用省略了编译器已证明的标量字面默认值时，独立栈帧显示实际默认值，原调用仍由 Kotlin 处理缺省参数。官方 beta3 实测声明断点、重排命名实参的求值顺序、混合值、步出和异常清理，八组检查全部退出 0。计算型缺省未获得新增帧。 [实跑证据](../logs/development/beta3-p0-direct-literal-defaults/manifest.json)

私有自定义值的 Boolean not 调试帧。同源私有最终值的 Boolean not 支持多行作者前缀与显式调用的独立栈帧。官方 beta3 实测 10 个普通和 15 个单步停点，确认短路、求值一次和异常步出。值对象留在正常 Kotlin 调用中，调试器只持有活跃脚本所有者。十项专项和邻接复验通过。 [实跑证据](../logs/development/beta3-p0-script-value-not-frames/manifest.json)

私有自定义值的一元加减调试帧。同文件私有最终值的一元加减在返回原类型时支持独立调试帧。官方 beta3 实测括号多行前缀、显式调用、22 个普通停点和 33 个单步停点，确认异常步出和调用方恢复。值对象仍由 Kotlin 持有。13 项专项及相邻复验退出 0。 [实跑证据](../logs/development/beta3-p0-script-value-sign-frames/manifest.json)

私有值 contains 的跨行断点与单步。同文件私有最终值的 Long→Boolean contains 在有精确作者行的 in、!in 与显式调用中支持独立帧。官方 beta3 三项专项验收了 16、24 和 7 个停点。保留接收者与实参求值顺序、短路、副作用、异常和调用者恢复，9 项相邻回归退出 0。 [实跑证据](../logs/development/beta3-p0-script-value-contains-frames/manifest.json)

Godot 调用 Kotlin 时的默认值和标量变参调试。正式无头调试器验证省略标量和 Vector2 默认值、显式零值与 NIL，以及受支持的标量变参。变参在方法体中修改后，远程局部变量和 Watch 显示新值。错型及超限保持拒绝，五组正式探针核对 34 个停点和 8 次 Watch 求值，覆盖声明、主体单步及调用者恢复。 [实跑证据](../logs/development/beta3-p0-main-direct-callback-bindings-mesh/manifest.json)

调试器显示 Kotlin 固定参数的实际执行值。Godot 传入的数值和字符串按 Kotlin 方法实际使用的精度与类型显示。官方无头验证 23 个停点、18 次 Watch 和七项相邻回归。超宽数值仍被引擎拒绝，动态 Variant 类型保全。 [实跑证据](../logs/development/beta3-p0-engine-call-fixed-formals/manifest.json)

调试器保留 Godot 值类型的变参数组。从引擎调用 Kotlin 时，NodePath、StringName 和 16 种已验数学值变参在声明及方法体中显示为对应的 Godot 类型。官方无头四组核对 26 个停点和 21 次 Watch，Vector2 数组写入后立即显示新值。超限、错型、Callable 和借用对象保持受控拒绝，旧标量变参及固定实参回归通过。 [实跑证据](../logs/development/beta3-p0-main-infix-rest-tab-tracker/manifest.json)

调试器显示标准 List 和 Map 的变参。公开 Kotlin 方法接收标准集合变参时，官方无头核对 16 个停点和 9 次 Watch，可查看原生类型及方法体里的实参更新。共享预算下 64 项通过、65 项及超长文本整组拒绝。错型、借用 Callable 与自定义集合保持原有边界。 [实跑证据](../logs/development/beta3-p0-main-generic-collections-graph-branch/manifest.json)

调试器查看不透明 Kotlin 值时保留作者副作用顺序。官方远程调试核对四个停点和两次 Watch。普通对象及抛异常的自定义格式化均显示稳定类型，作者显式格式化只执行一次。终端 lazy 三个断点、异常作用域和已有集合回归通过。 [实跑证据](../logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

官方 beta3 CodeEdit 验收超预算项目中可变属性 `++` 与 `--` 结果的成员导航。前缀直接访问和后缀局部推断采集属性、写回与运算符依赖，定位准确重载。不可变属性和缺少更具体候选时拒绝，既有一元、二元和范围运算对照继续通过。 [无头实跑](../logs/development/beta3-p0-round200-update-receiver-navigation/manifest.json)

官方 beta3 CodeEdit 验收超预算范围运算接收者导航。`..` 直接表达式与 `..<` 局部推断采集 `rangeTo` 和 `rangeUntil` 候选，精确定位结果类型上的重载。无效操作数或缺少更具体候选时拒绝，既有算术对照和磁盘保全通过。 [无头实跑](../logs/development/beta3-p0-round197-range-receiver-navigation/manifest.json)

官方 beta3 CodeEdit 通过超预算 `+`、`-`、`!` 一元运算接收者的精确跳转。直接表达式与局部推断均采集一元重载依赖，错误操作数和不完整重载闭包拒绝。五种既有二元运算和磁盘保全继续通过。 [无头实跑](../logs/development/beta3-p0-round193-unary-receiver-navigation/manifest.json)

超预算 CodeEdit 会为五种二元算术接收者及其局部推断收集两个操作数和隐式运算符候选。只在候选闭包完整且 FIR 无错误时定位成员。操作数错型或遗漏更具体运算符时拒绝。 [专项验收](../logs/development/beta3-p0-psi-arithmetic-receivers/result.json)

超预算 CodeEdit 对显式 as／as? 接收者收集原值和目标类型，并用干净 FIR 核对准确成员。覆盖限定属性的局部推断和成组安全转换的 Elvis 回退。目标类型实参数量无效或遗漏更窄扩展时拒绝。 [专项验收](../logs/development/beta3-p0-psi-cast-receivers/result.json)

超预算 CodeEdit 对直接和限定链中的方括号读取收集隐式 get 与每个索引的依赖，覆盖不可变局部变量的多索引推断。成员导航仍要求完整闭包和干净 FIR。错型索引或遗漏更具体 get 时拒绝。 [专项验收](../logs/development/beta3-p0-psi-indexed-reads/result.json)

超预算 CodeEdit 在 try／catch／finally 中核对分支源码、异常参数作用域与成员重载。catch 的参数只在对应正文可见，清理块与后续语句恢复外层绑定。无效异常类型或遗漏更具体重载时拒绝。 [专项验收](../logs/development/beta3-p0-psi-catch-scope/result.json)

超预算 CodeEdit 已验收用 if／when 选择不可变局部接收者，包含有界分支块、已绑定的 when 主体和两分支共同类型。假如缺少影响共同类型的更窄工厂，拒绝跳向基类。条件错型时由严谨的 FIR 验证拒绝。 [专项验收](../logs/development/beta3-p0-psi-branch-locals/result.json)

超预算 CodeEdit 的不可变推断局部变量可以由受控的限定调用、属性读取及安全调用加 Elvis 回退初始化。PSI 收集显式导入、接收者链、成员和扩展候选，位置仍由完整闭包和干净的 Native FIR 给出。 [专项验收](../logs/development/beta3-p0-psi-qualified-locals/result.json)

在索引超预算的 CodeEdit 导航中，PSI 按作用域核对不可变推断局部变量的初始化顺序。已经验收受控构造和工厂调用、命名实参、复制已有绑定、内层遮蔽和退出后恢复。成员位置仍须由干净 FIR 给出，实参错型或遗漏可决定推断类型的工厂时拒绝。 [专项验收](../logs/development/beta3-p0-psi-inferred-locals/result.json)

超预算 CodeEdit 会核对 Elvis 提前退出形成的不可变非空局部接收者。验证可空工厂、已有局部值、无标签 return 和 throw 及其后续绑定。原值候选不完整或提前返回错型时拒绝。 [专项验收](../logs/development/beta3-p0-psi-elvis-exits/result.json)

超预算的推断局部成员导航先盘点全部未保存标签页并核对依赖闭包。编译可略过证明不相交且无引用的包根，同根、显式引用、未声明包名和 Kotlin/Native 默认命名空间参与编译。较窄的草稿重载和依赖中的诊断仍按完整 FIR 处理。 [专项验收](../logs/development/beta3-p0-disjoint-overlay-isolation/result.json)

超预算 CodeEdit 会核对保存到局部函数值的绑定引用和下游调用。已验词法接收者、属性链、显式函数类型及复制绑定。成员位置要求完整引用候选和干净 FIR。错型调用或遗漏更具体绑定扩展时拒绝。 [专项验收](../logs/development/beta3-p0-psi-bound-reference-results/result.json)

超预算 CodeEdit 会核对用单个限定调用及其 lambda 初始化的不可变局部变量。光标位于后续成员时，外层调用、lambda 形参与正文及其产物类型仍参与完整候选和 FIR 校验。实测尾随和具名回调、类型化正文、局部复制及错型或遗漏候选的拒绝。 [专项验收](../logs/development/beta3-p0-psi-callback-results/result.json)

CodeEdit 在索引超预算时可导航到推断参数的回调正文，覆盖具名形参与混合注解、单个尾随或具名实参 lambda，以及无外层同名绑定的隐式 it 接收者。K2 使用外层调用与候选闭包推断类型，核对同名遮蔽和跨文件重载。私有声明、未建模的隐式接收者和遗漏的更具体候选保持拒绝。 [专项验收](../logs/development/beta3-p0-inferred-callback-navigation/result.json)

CodeEdit 在索引超预算时可补全回调正文中已输入前缀的成员菜单，覆盖具名推断参数、显式类型链、具名 lambda 实参及隐式 it。K2 核对真实外层调用及 lambda 实参映射，并依据推断类型、作用域遮蔽及上下文可见性生成候选。外层候选或菜单成员遗漏时拒绝给出不完整菜单。 [专项验收](../logs/development/beta3-p0-callback-body-completion/result.json)

CodeEdit 可在超预算源码中按已写命名实参和多形参显式类型 lambda 的实际类型筛选候选。覆盖只读局部绑定、捕获遮蔽、可空安全调用及缺少上下文。真实确认保留实参和回调正文。类型不合或缺失候选闭包时拒绝。 [专项验收](../logs/development/beta3-p0-authored-callback-completion/result.json)

官方 beta3 CodeEdit 在接收者的普通点和安全调用点后立即请求空前缀补全。已验收默认预算及超预算的跨文件推断委托链、可见扩展、隐私拒绝、输入前缀后重新收窄和确认时保留右侧注释。模型缺失可见候选时拒绝给出不完整菜单。 [专项验收](../logs/development/beta3-p0-empty-dot-codeedit/result.json)

官方 beta3 CodeEdit 在大型 Gradle 工程中验证显式类型尾随 lambda 与上下文 vararg 的候选和重载。完整声明盘点正确识别嵌套注释，FIR 编译经证明的相关源码。已有实参、上下文和 lambda 原文参加每个候选检查，错误类型及不接受实参的候选被拒绝。 [专项验收](../logs/development/beta3-p0-compiler-context-closure/result.json)

官方 beta3 CodeEdit 已验收超预算跨文件接收者链的有前缀补全。依赖闭包包含接收者生产者、适用的运算符和可见的前缀扩展声明。FIR 只允许当前补全标记产生的未解析诊断，对不可见或遗漏的参与候选拒绝提议。原生确认保留未保存缓冲区的无关后缀。 [专项验收](../logs/development/beta3-p0-psi-receiver-completion/result.json)

官方 beta3 CodeEdit 已验收有界的跨文件推断委托及泛型接收者链，覆盖显式导入和别名、可空访问、重载、局部遮蔽与恢复。完整盘点保留候选证明，FIR 只编译已证明的相关源码。已盘点的空命名空间保留通配导入，其补充文件仅含 `package` 指令。不可见成员及遗漏的更具体扩展或隐式运算符均拒绝。 [专项验收](../logs/development/beta3-p0-psi-receiver-chains/result.json)

官方 beta3 CodeEdit 已验收超预算时的源码写入导航。FIR 确认委托属性实际调用的 `setValue`，以及普通属性的作者 `set(value)`，覆盖直接赋值、复合写回、自增自减、跨文件接收者与多层局部遮蔽恢复。只读、类型错误、不可见 setter、仅原地修改和遗漏更具体候选均安全拒绝。 [专项验收](../logs/development/beta3-p0-psi-source-writes/result.json)

官方 beta3 CodeEdit 已验收顶层、成员和局部委托属性的类型推断与源码导航。普通委托工厂及标准库 `lazy` 的尾随和命名零参 lambda 按 FIR 实际类型定位，覆盖捕获、作者属性链和局部遮蔽恢复。拒绝同名的自定义接收者 lambda 和遗漏的生产者重载或委托运算符。 [专项验收](../logs/development/beta3-p0-psi-inferred-delegates/result.json)

官方 beta3 CodeEdit 已验收使用主构造形参或有界工厂调用的接口委托。跳转核对委托工厂、形参、接口头、泛型转发方法及属性。显式重写、限定 super 和实际具体类型接收者分别落到对应声明。拒绝不兼容委托、歧义调用和缺失更具体工厂或扩展候选。 [专项验收](../logs/development/beta3-p0-psi-interface-delegation/result.json)

官方 beta3 CodeEdit 已验收显式类型委托属性的初始化与读取导航。顶层、成员和只读局部属性按实际接收者定位最具体的工厂和声明，保留同名遮蔽与跨文件读取。依赖校验包含隐式的 `provideDelegate`、`getValue` 和 `setValue`，即使略过任一候选后仍可编译也拒绝跳转。 [专项验收](../logs/development/beta3-p0-psi-delegates/result.json)

官方 beta3 CodeEdit 已核对显式上界和 where 上界、当前类类型参数、泛型构造及初始化作用域、继承重载替换。索引超限时保留遮蔽、缺候选和非泛型回归的证据。 [专项证据](../logs/development/beta3-p0-psi-generic-owners/result.json)

## 集成架构与契约

| 层 | 设计与可观察行为 |
| --- | --- |
| 引擎接口 | 以官方 GDExtension 为默认载体。运行时核对必需的 ABI，发现不兼容时明确拒绝注册。见 [GDExtension ABI](GDEXTENSION_ABI_4.8-BETA2.md)。 |
| 编译与部署 | 游戏脚本与绑定编译进 Kotlin/Native 原生库。构建期生成脚本声明表和规范化路径注册表，未知路径明确失败。库、源码镜像和适用的 dSYM 同批发布，构建或部署失败保留上一份可用产物。 |
| 脚本与所有权 | `ScriptLanguageExtension`、`ScriptExtension` 和 `GDExtensionScriptInstanceInfo3` 承载脚本派发。按作用域区分借用与持有，过期对象与脚本代际必须被拒绝。拥有的资源由对应工厂或持有者清理，重复清理幂等，Kotlin 异常在 C 回调边界内处理。跨运行时引用环按显式生命周期收口。见 [脚本 ABI 与所有权](M2_SCRIPT_LANGUAGE_ABI.md)。 |
| 类型与编辑器 | 引擎 API 由固定 dump 生成，支持范围按签名和通道核对。工具脚本与普通脚本的编辑器生命周期分开验证。K2 编辑器分析使用有界源码和依赖索引，补全与跳转依照实际作用域和声明位置。见 [API 清单](API_SURFACE.md) 和 [编辑器编译器工具](../binding/compiler-tools/editor-completion/README.md)。 |
| 调试与发布 | 源码停点以真实执行路径、源行和副作用顺序为准。Debug 与 Release 使用各自的模板与库，导出包不包含 Kotlin 源码或编译器工具，产物运行无 JVM 依赖。发布检查需在真实导出产物中执行。 |

可选引擎补丁按各自的版本、构建和证据单独记录。遇到缺口时先区分绑定实现、Kotlin/Native 工具链限制和 Godot 扩展接口不可达。引擎改动需要最小复现、具体不可达接口与已尝试的绕过。优先采用窄范围补丁，正式引擎分叉另行评估维护成本与实测收益。

可写的生成引擎位标志也可以单独启用 64 位 Inspector。例如在导入 `godot.api.ImageFormatLoader` 的 Kotlin 脚本中声明

```kotlin
@Export(exactInt64Inspector = true)
var imageFlags: ImageFormatLoader.LoaderFlags = ImageFormatLoader.LoaderFlags.FORCE_LINEAR
```

插件按生成的非零掩码创建复选框，每次从当前 Int64 值读取并仅修改所选位。未知位与符号位保留。禁用插件或未开启此选项时仍按存储属性处理。工具脚本只提供还原判断且允许还原时，编辑器把引擎枚举与启用该选项的标志还原到整数 0。该行为不改变普通赋值的类型检查。官方 C# 的 LoaderFlags 控件切换时丢失高 32 位，Kotlin 保留这些位。[双语实测](../logs/development/stable-4.8-inspector-flags/README.md)

可写的直接 `List<Long?>`、`List<List<Long?>>`、`Map<String, Long?>` 和 `Map<Long, Long?>` 属性可用 `@Export(exactInt64Inspector = true)` 启用无损十进制编辑。直接可写的生成枚举或位标志可空列表、二维列表及字符串键、Int64 键可空值字典也支持该选项。枚举值接受有符号 Int64 十进制值和 `null`，保留未知枚举值和位掩码。Godot 元数据仍仅用于存储。启用 Kotlin 编辑器插件时，列表输入逗号分隔的整数或 `null`，字典逐行输入键和值，例如 `"score": 9007199254740993` 或 `9007199254740993: null`。字符串键使用 JSON 引号，整数键和值使用十进制文本，可空值也可写作 `null`。二维列表逐行输入一个方括号包围的列表，例如 `[0, null]` 或 `[]`。每次最多编辑 256 项或 256 行，每行最多 256 个单元。二维列表输入最多 8192 字符。可空生成枚举二维列表的方法及属性使用有界的分离行快照，空默认列表保持正确类型。String 或 Int64 键的可空生成枚举行字典支持有界方法及存储属性，方法和属性读出的行与来源分离。支持撤销、重做和保存。插件关闭时属性仅存储。

`Map<Enum, Long>` 与 `Map<Enum, Long?>` 支持方法、导出属性和无损 Inspector。键是生成枚举包装类的原始 INT，保留未知值。默认字典用同类枚举常量作键。值还可以是生成的枚举或位标志类型，含可空值。生成枚举和位标志键也支持 Int64、生成枚举或位标志的行容器，沿用整数键及行单元的精确验证。

`Map<Long, Long>` 可在脚本方法参数、返回值及导出属性中使用，运行时保持类型化 `Dictionary[int, int]`。非空整数与引擎枚举值的整数键属性可用 `@Export(exactInt64Inspector = true)` 精确编辑。每行写入十进制整数键与值，错误类型、空元素或越界输入使整次修改被拒绝。空字典保留键和值的 INT 类型。

非空 `List<Long>`、`Map<String, Long>` 和对应引擎枚举、位标志的列表及字典也支持精确编辑。列表使用逗号分隔的十进制，字典每行使用 JSON 引号包围的键和十进制值。NIL、错型、重复键或越界输入使整个编辑被拒绝。

可写的 `Map<String, List<Long?>>` 和 `Map<Long, List<Long?>>` 也可用 `@Export(exactInt64Inspector = true)`。每行使用带 JSON 引号的字符串键或十进制 Int64 键，冒号后跟方括号包围的一行，例如 `"score": [9007199254740993, null]`。最多 256 项、每行 256 单元、8192 字符。重复键、越界整数和错型输入保留原值。清空后保留键与数组值的字典类型。撤销、重做和保存回读维持 Int64 精度。

可写的 `List<List<Long>>`、`Map<String, List<Long>>` 和 `Map<Long, List<Long>>` 也支持无损十进制编辑。非空行只接收有符号 Int64 单元，输入 `null` 时保留原值。空行、清空、保存回读均保留内部 `Array[int]` 和外层容器类型。

同一无损字典编辑器也支持 `Map<String, List<Enum?>>` 与 `Map<Long, List<Enum?>>` 中已生成的枚举或位标志类型。行内使用十进制 Int64 或 `null`，完整保留未知枚举值及位掩码。限制、类型化清空和保存语义沿用 Int64 行字典。

非空的生成枚举或位标志二维列表和 String、Int64 键行字典支持方法、存储及 `@Export(exactInt64Inspector = true)`。每行保留类型化 `Array[int]`，单元只接收真实 Int64。未知枚举值与位掩码按完整原值往返，NIL 或错型使整次调用或赋值失败。每个容器和行沿用 256 项上限。

可写的 `List<List<Boolean?>>`、`List<List<String?>>`、`List<List<Boolean>>` 和 `List<List<String>>` 可用 `@Export(valueRowsInspector = true)` 启用逐行 JSON 编辑。每行输入一个数组，单元只接受声明的类型，可空单元另外接受 `null`。最多 256 行、每行 256 单元、8192 字符。非空 Boolean 行保留 `Array[bool]`，非空 String 行保留 `PackedStringArray`。空输入清空列表。超限现有值显示只读，错误输入保留原值。字符串 NUL 转义在解析前拒绝，合法 Unicode 转义和字面反斜杠文本按实际 JSON 字符串处理。支持撤销、重做、保存和默认值读取。

同一开关也接受 `Map<String, List<Boolean>>`、`Map<String, List<Boolean?>>`、`Map<Long, List<Boolean>>` 和 `Map<Long, List<Boolean?>>`，由既有无损字典编辑器接管：每行一个键加一个 JSON 布尔行，String 键写成带引号的 JSON 字符串，Int64 键写成十进制整数并按位比较，不经过浮点。重复键、越界键、未加引号的键、控制字符与 `\u0000` 转义在解析前拒绝；单元只接受 BOOL，可空行另外接受 `null`，非空行仍写出 `Array[bool]`。最多 256 个键、每行 256 单元、8192 字符，任一行不合格即整次拒绝并保留原值。空输入清空为对应的类型化字典。超限现有值显示只读，支持撤销、重做、保存和默认值读取。布尔行的 JSON 解析沿用列表编辑器同一个解析器，因此尾随逗号等该解析器接受的写法同样被接受。

非空 `List<List<Boolean>>` 的方法和存储属性使用有界的 `Array[Array[bool]]`，空单元或错型单元使整次操作失败。非空 `List<List<String>>` 的存储属性使用既有的 `Array[PackedStringArray]` ABI，方法继续遵循原有约定。两种新增存储形状最多 256 行、每行最多 256 单元，读写快照与来源分离，拒绝时属性保持原值。生成的存储元数据和默认值保留相应容器类型。

`Map<String, List<Boolean>>`、`Map<Long, List<Boolean>>` 及其可空单元形状支持方法参数、返回值和导出属性。未启用 Inspector 开关时属性只用于存储，保留 `PROPERTY_HINT_DICTIONARY_TYPE` 与 `int;Array`／`String;Array` 提示；显式启用 `@Export(valueRowsInspector = true)` 后改由上述无损字典编辑器接管，存储与方法 ABI 不变。键必须是 STRING 或原值 Int64。非空行写出类型化 `Array[bool]`，可空行允许 BOOL 和显式 NIL。最多 256 个键、每行最多 256 个单元。读写使用分离快照，错型或超限使整次操作失败。

生成 API 的属性访问器以引擎自己的属性通道为准。dump 会丢弃名字以 `_` 开头的非虚方法（`core/extension/extension_api_dump.cpp:1096-1098`），但属性条目仍指名它们（`:1245-1256`）；这类属性缺哪侧就路由哪侧到 `Object.get`／`Object.set`，由 `Object::get_native`／`set_native`（`core/object/object.cpp:395-427`、`:349-378`）转发到 dump 点名的同一个 MethodBind 并自动补上属性自己的 index，与 C# 发出的直接访问器调用同一条通道（`modules/mono/editor/bindings_generator.cpp:2792-2824`）。调用三元组保留属性自己的类而不是 `Object`，bind 经继承链找到（`core/object/class_db.cpp:1073-1103`），因此接收者类测试与编辑器类护栏不变。通道侧不认领已绑定那侧的访问器，方法拼写全部保留——C# 同样两种拼写都在，不抑制任何访问器。属性语法的前置问题仍是「读出的引用归谁」：RefCounted 类型属性没有 owner 形参时不得静默借用也不得提前释放，须先给出可证明的所有权入口，否则按名拒绝并保留访问器。属性的 Kotlin 类型取**访问器**而不是声明，与 C# 一致（`modules/mono/editor/bindings_generator.cpp:2732`），并要求 getter 返回类型与 setter 末参类型一致、index 类型一致（`:2723-2730`）。四类声明保留自己的类型：typed dictionary 形状、graph connections hint、`PROPERTY_HINT_RESOURCE_TYPE`，以及声明为对象类而访问器为容器的那 6 条——放开最后一类会让 `List<Any?>` 吞掉引擎的对象答案。行属性用写方的行类型，逐行逐元素带检查地读回。访问器方法一律与属性同时发出，属性不吞掉任何访问器：C# 对同类访问器只置 `is_hidden`（`modules/mono/editor/bindings_generator.cpp:4170-4176`），而 `is_hidden` 在方法体生成处只追加 `[EditorBrowsable(EditorBrowsableState.Never)]` 并仍发出 `public`（`:3077-3082`），是 IntelliSense 提示而不是删除；Kotlin 无等价属性，故两种拼写都公开。覆盖率报告的 `coveredByProperty` 因此恒为 **0**，`reconcile` 在任何成员回到该桶时使构建失败。

`List<ULong?>`、`Map<String, ULong?>` 与 `Map<Long, ULong?>` 的方法和导出属性以 Variant INT 表示 `0..Long.MAX_VALUE` 的值，以 NIL 表示空槽。超范围返回、负数和错型输入整次拒绝。导出属性保留空默认值、NIL 槽及整数精度。 三种可写形状均可通过 `@Export(exactInt64Inspector = true)` 启用十进制编辑。元素接受 `0..Long.MAX_VALUE` 或 `null`，整数键接受有符号 Int64。非法输入保留整份容器与撤销历史。

`List<List<ULong>>` 和 `Map<String, List<ULong>>` 的非空行单元采用与 Godot .NET 一致的有符号 INT 位表示，覆盖 `0..ULong.MAX_VALUE`。例如 Kotlin 的 `9223372036854775808uL` 对应 GDScript 的 `-9223372036854775808`，`ULong.MAX_VALUE` 对应 `-1`。方法、导出和回退默认值保留原位。外层与每行沿用 256 项上限，错型、NIL 和超限整次拒绝。这两种形状的可写导出属性可用 `@Export(exactInt64Inspector = true)` 启用完整无符号十进制编辑。行文本拒绝负号、NIL 和超过 `ULong.MAX_VALUE` 的值，沿用已有限制、撤销重做及保存语义。已有平面 ULong 容器继续使用原来的值域。

脚本方法和可写导出的 `List<PackedByteArray>` 在引擎侧是类型化的 `Array[PackedByteArray]`，可交给 `GLTFState.set_buffers`。每项是独立的无符号字节快照，最多 256 块且总计最多 64 KiB。错型及越界整次拒绝，Inspector 编辑、撤销和重做保留类型化元数据。 [验收](../logs/development/beta3-p0-annotation-filters-workflows/README.md)

GridMap 的 `getMeshes(owner)`、`getBakeMeshes(owner)` 与 MeshLibrary 的 `getItemShapes(owner, id)` 返回带 Transform3D 的类型化资源快照。每行独立取一个引用，可主动释放，未释放的引用随当前 Kotlin 脚本实例销毁。 [所有权验收](../logs/development/beta3-p0-collection-prefix-workflows/README.md)

## Godot 内置 Kotlin 编辑器

4.8-stable 普通脚本标签的 Complete Kotlin Template 不消费选区。需要替换跨行属性链时，明确选中模板成员前缀之后的待删尾部，执行 Replace Selected Kotlin Template Tail。K2 按去除选区后的临时源码求候选，确认时才一次写入，取消不得覆盖后续修改。只接受最多 64 行、4096 字符的简单属性尾部，拒绝跨模板边界和截断末端名称。 [操作示例](../logs/development/stable-4.8-template-tail/README.md)


官方 beta3 无头 CodeEdit 在超预算项目中可对作者回调内的 `!!` 接收者或不可变局部初始化器跳转，两处均定位实际 Int 重载。无效断言、缺失重载及越界跳转仍拒绝。完整专项通过 16 个精确跳转和五个预期拒绝，草稿和磁盘内容保全。 [无头证据](../logs/development/beta3-p0-main-callback-notnull-navigation/manifest.json)

官方 beta3 的无头 CodeEdit 在超预算项目中识别作者回调内的 while 和 do…while，可准确定位成员接收者上的 Int 扩展重载。do…while 条件可解析循环体内声明的局部变量。跨回调跳转、无效条件和缺失精确候选保持拒绝，检查保留原有草稿和磁盘内容。 [真实 CodeEdit 证据](../logs/development/beta3-p0-main-callback-while-navigation/manifest.json)

超预算 CodeEdit 支持省略返回类型的表达式体局部函数导航。三个用例精确定位成员、上下文扩展和捕获的重载。更窄候选遗漏时仍拒绝，并保留草稿与磁盘。 [专项复验](../logs/development/beta3-p0-main-inferred-local-range-render-scene/manifest.json)

编辑器的 Native 编译请求与 Gradle 脚本构建共用相同的三项 Kotlin opt-in 口径，覆盖 ExperimentalForeignApi、UnsafeNumber 和 ExperimentalNativeApi。普通跳转、补全候选核验和二进制重试使用同一组参数。精确导航仍要求对应的编译结果、候选范围及未保存缓冲区通过核对。 [缓冲区实测](../logs/development/beta3-p0-main-overlay-native-opt-ins/manifest.json)

`python3 dev.py editor` 从可信开发检出启动，离线发布 Gradle 项目模型并配置编辑器进程的 Kotlin 编译宿主。显式外部编辑器设置优先。macOS 编译可通过 `-Pgodot.editorCompilation` 选择并包含关联编译的源码集。项目依赖以独立 KLIB 进入编译器，保留跨模块可见性。索引截断时完成项可附带不完整提示。[真实工作流证据](../logs/development/beta3-kotlin-source-workflow/README.md)

枚举限定名的补全同时考虑枚举项和伴生对象成员。枚举实例的补全保持实例作用域。项目源码中的枚举项可通过 FIR 解析定位声明。

内置编辑器采用 **Kotlin Compiler PSI + Kotlin Analysis API（K2）** 作为目标架构。分析工具在独立进程运行，通过 Godot 的 `ScriptLanguageExtension` 补全和符号跳转入口提供结果。游戏运行与导出不加载编辑器工具，导出包保持原生运行且无 JVM 依赖。

| 层 | 职责 |
| --- | --- |
| Godot 编辑器 | 保留已有快速补全。为精确补全、悬停和跳转传递光标、当前源码和可识别的未保存标签页。应用结果前重新核对请求及缓冲区。关闭编辑器或重载语言时取消请求。 |
| 项目模型 | 从 Gradle 发布的可信清单读取当前 Native 目标的源码集、生成绑定、KLIB 与源码附件。未保存缓冲区优先于磁盘。保留授权根、规范路径、文件与字节预算、截止时间和附件摘要检查。 |
| Kotlin PSI | 提供官方语法树，定位光标处表达式、声明、注释、字符串及精确源码范围。保留实际使用位置及 UTF-16 坐标。 |
| Kotlin Analysis API / K2 | 在目标模块与依赖中解析作用域、类型、实际重载和声明。跳转时保持 KLIB 与源码附件的唯一配对，并核对声明范围。缺少证据、有歧义或过期时拒绝跳转。 |

目前交付的独立分析器使用固定版本的 Native K2 编译器和现有查询协议。先在同一版本的 Analysis API Standalone 中核对 `macosArm64` 模块、实际 KLIB 和未保存缓冲区。迁移按功能逐项进行。某项只有在真实无头 CodeEdit 对照中通过类型、补全、准确跳转、拒绝分支、取消和时间预算后，才切到新后端。旧后端继续处理其已验收的功能。单独验证 Analysis API 无法提供的 Native 二进制源码坐标能力。项目的作用域和类型判断以 Kotlin 工具链结果为准。 独立路径已经覆盖另一未保存标签页中的隐式扩展接收者、受控普通成员、无接收者绑定的成员引用和当前缓冲区顶层重载。在类型不可见、接收者或参数不符、源码索引不完整时，独立路径拒绝给出坐标。编辑器应用前仍核对缓冲区和源码身份。[未绑定引用专项](../logs/development/beta3-p0-unbound-member-overlay-navigation/result.json) · [未保存标签专项](../logs/development/beta3-p0-implicit-extension-overlay-navigation/result.json)可选 Analysis API 已在有界 CodeEdit 会话验证局部无参调用，以及显式导入、最多两个 Int、Long、Byte、Short、Boolean、有限 Float 或 Double、无插值 String 字面量或由这类字面量直接初始化的同缓冲区局部 val 的顶层调用。显式导入可用唯一别名访问跨文件顶层声明。使用点保留别名，目标坐标指向原声明。可见导入名称发生碰撞时由 FIR 处理。跨文件顶层调用也可用紧凑的包限定名。预筛检查授权快照包含该包，K2 必须解析到同一包的唯一顶层声明并核对实际接收者语法。按完整索引、接收者身份和严格参数类型验证，独立 Analysis API 也处理部分成员、安全调用及扩展接收者。超出独立路径可证明范围时仍由既有 FIR 路径判定。限定名中的空白形状继续使用 FIR。数值实参可以包含单一的一元正号或负号，局部不可变值可直接由这类表达式初始化。解析核对编译器求出的常量、实参和形参类型。可解析的无后缀 Long、Byte 和 Short 支持该跳转，Long 最小值及未证明的形状继续交由 FIR。Char 字面量和由它直接初始化的不可变局部值也可跳转，核对合法的单字符、已覆盖的反斜杠转义或四位 Unicode 转义以及编译器解析出的非空 Char 类型。其余字符文本继续使用 FIR 恢复。带实参的跳转须由 K2 解析唯一调用、确认位置或命名实参与形参的映射并核对具体类型。位置变参元素可映射到同一形参，但每个元素须与 K2 给出的非空内置元素类型一致。实参和形参各最多 16 个，超出独立 Analysis API 入口上限时使用 FIR。非尾部变参后的形参可按名提供。同一缓冲区的已初始化局部 `val` 若由 K2 确认声明、引用和初始化器与形参都具有同一个精确的 Kotlin 基本类型数组（`BooleanArray`、`CharArray`、`ByteArray`、`ShortArray`、`IntArray`、`LongArray`、`FloatArray` 或 `DoubleArray`）类型，可作为一次展开或命名变参数组。该形状可带普通实参，总数仍受 16 个实参上限约束。可变变量、错型初始化器、混合展开与元素、未核实数组及无实参变参使用 FIR。可省略 K2 证明具有声明默认值的普通形参，包含位置实参省略尾部、命名实参省略前部和全部省略。提供的实参仍按上述类型与映射规则核对。局部零实参调用可省略已核对默认值的全部形参，仍受签名上限约束。缺少必填参数或映射无法证明时交由 FIR。接收者、泛型、上下文参数及 suspend 声明继续由现有后端处理。大型项目可显式启用扩展索引，依赖遍历最多 128 层，文件数、字节数和查询时限继续独立限制。跳转请求另按光标声明及其依赖闭包优先于普通档位选择索引，超预算闭包不再因目录顺序丢弃跳转目标，字节预算也先读该目标。声明读取允许类型参数列表跨换行，因此 `fun <T>` 单独成行后接函数名的候选同样被识别并种子化。每个 `fun` 的名称逐个结构化确认：类型参数列表（含带实参的注解）、接收者类型与可空标记按括号配对走完，取紧邻 `(` 的那个名字，因此 `fun <@Ann("x") T>` 不会把注解名当成函数名，跨行与单行两种写法一样。该优先仍在同一文件数、字节数和层级预算内，且只做词法选择：歧义、不可见与不存在的名字继续由 K2 拒绝。无法用单个标识符命名的查询范围（含反引号转义名）不做种子，保持原有顺序。扫描或预算丢弃任何内容后，跳转还须先证明语料本身能决定该调用：光标调用的名字本身、其实参、外围声明的形参与父类型名、缓冲区局部绑定的类型，以及每个候选文件的引用，按调用点可见的包逐一核对，凡走到被排除的声明即拒绝。被编译器预算排除的文件在独立的 16 MiB 证明读取额度内整文件读取，因此 16 KiB 头部之后的声明同样计入；额度耗尽、文件在扫描后变化或形状无法建模都拒绝。任一 `fun` 的名称无法这样确认时（例如匿名函数），该文件的声明不可枚举，证明直接拒绝：漏识别不得当作候选不存在，匹配数量相等也不能代替逐个确认。`fun interface` 声明的是分类器，不计入函数关键字。导入别名、解构声明、反引号转义名、引入自身接收者的表达式体或块实参，以及不是普通顶层 `fun` 的候选，各自拒绝。限定调用只有当限定部分是缓冲区中可读的单个局部 `val`/`var` 标识符、且其初始化器引用的名字一并纳入同一闭包时才可证明；包路径、安全调用、表达式接收者与无可读声明的接收者仍拒绝。索引超过 256 个文件时另有相关性过滤，只保留优先文件与调用点可见的包；它不会丢掉调用点可见的包，因此不算预算丢弃，也不触发该证明。扫描本身丢失文件时直接拒绝，因为存在无人枚举的声明。该证明仍是词法的：歧义、不可见与不存在的名字继续由 K2 拒绝。补全可使用被截断的语料，并显示索引不完整。源码声明悬停与跳转使用同一坐标校验及候选闭包证明。编译器的文件、字节、层级预算、扫描时限与取消路径不变。

官方 beta3 的 CodeEdit 实跑确认 Analysis API 在 0 项和 16 项实参时可定位声明。到 17 项时由现有 FIR 路径完成跳转。Analysis API 路径的声明形参与调用实参各限 16 项，允许普通多参数及单个变参槽。K2 必须证明每个实参的类型与参数映射，普通参数不可重复，省略项必须有声明默认值或为变参。CodeEdit 用例已验证三参数重载、命名重排、默认值与错误类型拒绝。可空基本类型与 String 参数另支持 null 字面量及显式声明类型的同缓冲区不可变 null 局部值，仍需 K2 唯一解析及严格子类型校验，并拒绝非空参数和有歧义的重载。同缓冲区局部函数复用相同的实参证明，其声明及词法作用域均在当前缓冲区，可在项目索引不完整时尝试独立 K2 路径；跨文件结果仍依赖完整候选快照。 [CodeEdit 用例](../logs/development/beta3-constructors-debug-postimport/ci-editor-tooling.log) · [实参数量边界](../logs/development/beta3-constructors-debug-postimport/editor-arity-bounds.json)

扩展索引对超过 16 KiB 的文件，以相同大小和头部摘要筛选疑似镜像。完整内容摘要及读取前后的文件身份与时间信息一致时，才在依赖排序前去重。验证最多读取 16 MiB，计入已有四秒扫描时限。不同尾部和未核实的候选继续参与索引，编译器的文件数、字节数和依赖层级上限沿用原值。

Kotlin/Native 附件跳转校验唯一的 KLIB 与源码归档配对、内容摘要和 UTF-16 声明范围。普通别名可定位含已支持标点的反引号声明。新增验收覆盖尾部感叹号函数、词段间插入脱字符的可写扩展属性，以及含等号的类主构造器。属性读取落到声明，直接赋值和复合写回落到显式 setter。声明名称、构造器所有者及 setter 坐标均须匹配。构造器参数类型可由内建类型、限定名或唯一显式导入核对时，要求源码类型、有界的嵌套泛型参数与 FIR 一致。可核对的函数类型包括命名参数、括号分组、整体可空、扩展接收者、挂起和上下文参数。默认表达式中的显式泛型调用保留原参数划分。可以确认的同文件非泛型别名链与目标声明一起核对。同宽错名、错位 setter 和重复归档条目拒绝预览。 [验收证据](../logs/development/beta3-escaped-klib/README.md)

固定的 Kotlin Compiler PSI 可从不可变缓冲区确认模板内用点、唯一显式重命名导入和真实 UTF-16 范围。PSI 只提供语法事实和现有闭包的种子。Native K2 仍解析实际符号。授权源码盘点、限定候选、镜像校验、源摘要和取消沿用同一套入口，编辑器进程的现有截止时间包含该选路。游戏和导出不会加载该工具。 PSI 也验证有界函数体的显式类型形参、返回前按序声明的局部 val、当前命名类的显式 this 及接收者类型依赖。K2 的本地结果必须与 PSI 声明行一致。 [实跑](../logs/development/beta3-p0-psi-template-lookup/manifest.json)

普通函数体请求仅在源码盘点超过文件或字节预算时启动 PSI 作用域验证。语法证据可确认参数、有限前置局部声明和显式接收者，K2 仍确认实际声明。取得语法证据后无法证明候选闭包时直接拒绝。 [官方 CodeEdit 实测](../logs/development/beta3-p0-psi-ordinary-scope/result.json)

官方 beta3 CodeEdit 验证超预算下普通函数与成员函数的 if 分支、嵌套块、局部遮蔽、is／非空收窄和安全访问。PSI 先限定作者绑定范围，K2 确认选中声明。未覆盖的赋值、循环、lambda 和继承保留拒绝。 [专项验收](../logs/development/beta3-p0-psi-branch-scope/result.json)

官方 beta3 CodeEdit 验证超预算时带主题或无主题的 when 跳转。覆盖分支可见性、已绑定或显式类型的主题、is／空值分支和 guard、分支遮蔽与别名；K2 歧义和遗漏更具体重载均拒绝。 [专项验收](../logs/development/beta3-p0-psi-when-scope/result.json)

官方 beta3 CodeEdit 验证超预算时 for／while／do while 的作者作用域，覆盖循环变量、局部遮蔽、do 循环条件和离开后恢复。K2 核验 operator iterator，候选有歧义或遗漏更具体的迭代器时拒绝。 [专项验收](../logs/development/beta3-p0-psi-loop-scope/result.json)

官方 beta3 CodeEdit 验证超预算函数体中的有界泛型注解、in／out／星号投影、嵌套可空类型和限定内类。实际点击类型实参、重命名导入及各限定分类器，并拒绝冲突分类器、错误形参和遗漏最具体候选。 [专项验收](../logs/development/beta3-p0-psi-generic-scope/result.json)

官方 beta3 CodeEdit 可跳转已证实的函数类型注解和函数值调用。覆盖接收者、命名参数、可空返回、别名、带空值守卫和点式调用。真实 K2 高阶重载唯一时跳转，歧义、错误实参或遗漏窄候选时拒绝。 [专项验收](../logs/development/beta3-p0-psi-function-types/result.json)

Detekt `2.0.0-alpha.6` 用于可选代码质量检查。ktlint 用于可选格式化。两者独立于编辑器语义协议。参考 [Kotlin Analysis API](https://analysis-api.kotlinlang.org/) 和 [现有编辑器工具](../binding/compiler-tools/editor-completion/README.md)。

显式跳转将裸导入属性交给 FIR 按当前 Kotlin 模块的可见性解析。源码附件只展示实际解析到的外部声明，局部遮蔽和不可见重载不能以附件内容替代解析结果。

继承列表中的 KLIB 主构造器或次构造器由 FIR 选择。核对显式名称坐标和所属构造器范围，再以 Native IR 签名和附件摘要确定目标。已覆盖公开重载和有类体的派生类。internal 构造器和歧义保留拒绝。

异步分析只接受在单调时钟期限内观察到的进程完成。发布跳转前重新核对活动缓冲区、未保存标签页及索引目标的磁盘快照。超期、取消或快照变化使旧结果失效。KLIB 附件中的加号反引号名字需要精确源码坐标和匹配的摘要，错配或重复条目拒绝跳转。 切换活动标签页或关闭最后一个脚本标签页时移除旧请求的源快照并清除该标签缓存。重新打开脚本后，导航使用新标签页的快照。正常关闭编辑器会取消活动编译请求并清除临时目录，保留已保存脚本。新活动标签已排队的请求仍可执行。未保存的 Kotlin 标签无法和脚本资源一一配对时，拒绝跳转。

索引预算截断时，跳转证明会核查从未保存标签页中实际引用的声明及其磁盘依赖。真实 CodeEdit 验证了缺失依赖时拒绝跳转，以及依赖齐全或标签页无关时的正确落点。 [无头验收](../logs/development/beta3-dirty-dependency-index/README.md)

beta3 ScriptEditor 中跳过已知的普通文本编辑器后再按同一顺序配对脚本资源。发现未知类、重复路径、列表长度不一致或当前编辑器无法匹配时拒绝采集未保存缓冲区。[无头验收](../logs/development/beta3-overlay-pairing/README.md)

Kotlin 编译答案属于发起请求时的 CodeEdit、脚本资源实例和资源路径。资源改路径后，即使仍使用同一 CodeEdit 且文本未改，旧答案也不用于导航。[真实 CodeEdit 验收](../logs/development/beta3-relocated-editor-navigation/README.md)

异步跳转使用编译器读取的本地输入内容指纹验证当前磁盘视图。验证覆盖有预算的已选项目文件，出现不一致或验证超时即拒绝。[真实编辑器证据](../logs/development/beta3-navigation-dependency-fingerprints/README.md)

### 远程调试的实例与栈帧

Godot 4.8 的 Evaluator 用当前选中栈帧的脚本实例定位 `self`。主线程的 Node、普通 Object、RefCounted 仅在对象仍有效、实例状态与登记表是同一对象，且 Godot 的 `object_get_script_instance` 返回值与登记的 Kotlin 用户数据指针相同时返回 `script_instance_create3` 的原始返回值。引擎拥有实例，绑定只借用。释放时在锁内清空借用记录，旧回调不得删除替代实例。查询引擎时不持有绑定锁。工作线程仍不返回此指针。

成员列表自动刷新只展示计算属性的占位符。显式求值遵循 Godot Expression 规则，可读取公开属性并触发用户代码。验收必须在两个不同的同类实例之间切换调用帧，核对实例 ID、局部变量、成员值、计算属性访问次数和重启后的清理。[面板实测](../logs/development/stable-4.8-evaluator-owners/README.md)

## 依赖与许可证

引擎接入以官方 Godot 的 MIT 头文件和 API 描述为基础。引入外部代码或依赖时记录来源、版本和许可证，发布时保留适用的许可与归属声明。引擎补丁同样纳入该检查。

## 已确认的行为边界

官方 beta3 验收场景树 `_get_configuration_warnings` 的原生 `PackedStringArray` 返回值。适用于 Node 脚本和可挂载于场景节点的 Object 基类 `@Tool` 脚本。Kotlin 反射报告同一返回类型，警告显示和清除两轮行为与官方 .NET 版一致，Kotlin 实例已释放。 [双引擎实跑](../logs/development/beta3-p0-round195-packed-configuration-warnings/manifest.json)

官方 beta3 验收 `ResourceFormatSaver._get_recognized_extensions(Resource)` 的列表返回。Kotlin 反射与原生 PackedStringArray 一致，空列表保持原生类型。公开注册和注销入口核对资源相关的扩展名顺序，保存、UID、十种错误拒绝及释放通过，合法工作流与官方 .NET 对照一致。 [双引擎实跑](../logs/development/beta3-p0-round207-resource-saver-packed-extensions/manifest.json)

官方 beta3 验收 `EditorTranslationParserPlugin._get_recognized_extensions` 的原生 PackedStringArray。Kotlin 脚本反射报告同一类型。真实 Localization 模板生成覆盖五项用例，四份 POT 正文与官方 .NET 对照一致，四个 Kotlin 解析器实例均释放。 [双引擎实跑](../logs/development/beta3-p0-round209-translation-packed-extensions/manifest.json)

官方 beta3 的资源和场景导入器现在用 `PackedStringArray` 返回 Kotlin 扩展名列表，脚本反射与原生返回一致。实际资源导入的三份 PNG 与官方 .NET 版逐字节一致，拒绝错型选项及两个 Kotlin 实例的释放通过。 [双引擎实跑](../logs/development/beta3-p0-round188-importer-native-extension-lists/manifest.json)

官方 beta3 的 `EditorSyntaxHighlighter._get_supported_languages` 用原生 `PackedStringArray` 承载 Kotlin 字符串或 StringName 列表，Kotlin 脚本反射报告同一返回类型。真实 ScriptEditor 验证语言列表、注册后的自动选择及注销清理，标准版与官方 .NET 版共享结果一致。 [双引擎实跑](../logs/development/beta3-p0-round186-highlighter-language-list/manifest.json)

官方 beta3 远程调试在已保存回调中验证 PackedInt64Array 接收者和实时 PackedVector2Array 参数。六个停点与八个类型化快照通过，含精确 Int64 值、65 项超限及未受影响的参数。运行结果与资源清理保持一致，四项调试回归通过。 [无头实跑](../logs/development/beta3-p0-round198-debug-packed-array-receivers/manifest.json)

官方 beta3 远程调试通过 `ULongArray` 回调的六个停点和八个类型化快照。快照内每个无符号值以十进制文本表示，覆盖 `2^63` 和 `ULong.MAX_VALUE`，并核对入口快照、修改后的参数和 65 项数组的预算提示。原有较窄无符号及有符号数组专项通过。 [无头实跑](../logs/development/beta3-p0-round194-debug-unsigned-long-arrays/manifest.json)

官方 beta3 远程调试验收 setter 中跨行前置 `++field` 与 `--field`。单步与显式断点均停在作者的操作数行。栈帧、局部值和前置后置结果正确，三项既有复合写入回归通过。 [远程调试实跑](../logs/development/beta3-p0-round217-debug-backing-field-updates/manifest.json)

官方 beta3 远程调试可在局部变量前置 `++` 和 `--` 的跨行操作数停住。六个预期停点、写回前的局部值和自定义运算副作用顺序通过。原局部更新、普通一元运算、后备字段、属性和索引回归共五项通过。 [远程调试实跑](../logs/development/beta3-p0-split-local-prefix-debugger/manifest.json)

官方 beta3 远程调试在立即执行的集合 `onEach`／`onEachIndexed` 回调内刷新局部值。实测 Iterable、对象数组、LongArray 和 Map 的 13 个回调停点，以及两个外层停点。接收者身份、执行顺序、提前返回和惰性 Sequence 行为均通过。 [远程调试实跑](../logs/development/beta3-p0-eager-on-each-debugger/manifest.json)

官方 beta3 在已保存的 Kotlin 回调中验证 `UIntArray` 接收者及 `UShortArray`、`UByteArray` 参数。远程调试命中 6 个停点，12 个快照准确，包括 `4294967295`、参数修改后的值、调用入口接收者和 65 项数组的预算提示。原有有符号数组探针通过。 [无头实跑](../logs/development/beta3-p0-round184-debug-unsigned-arrays/manifest.json)

官方 beta3 Script Editor 验证 Git 比较在脚本追加或截断时仍显示行尾换行变化。普通追加、截断及 3,000 行追加的换行标记数量与 Git 对照一致，工作树、索引及未保存缓冲区保全，原有分支和大文件预算用例继续通过。 [无头实跑](../logs/development/beta3-p0-round206-git-moved-line-termination/manifest.json)

官方 beta3 Script Editor 的 Git 缓冲区比较会在缺少末尾换行的差异行之后显示标记。公开比较响应提供两侧末行坐标，现有差异行结构兼容。新增和删除末尾换行、3,000 行缓冲区、索引和磁盘保全均通过。 [无头实跑](../logs/development/beta3-p0-round187-vcs-buffer-final-newline/manifest.json)

Godot Script Editor 的 Git 缓冲区比较可区分 CRLF、LF 和字面反斜杠。真实 Tools 菜单复验确认未保存文本、光标及撤销重做保持原样，索引、引用和磁盘字节一致。纯 LF 显示、末尾缺换行、大缓冲区和分支比较回归通过。 [实跑证据](../logs/development/beta3-p0-vcs-buffer-crlf/manifest.json)

本地分支比较和关联工作树 tracker 预览可区分 CRLF、LF 和字面反斜杠。官方 beta3 两个真实 Tools 菜单均由退出 1 转为 0，比对提交期间保全索引、引用和工作区。未保存缓冲区、差异上限、过滤及适配器释放回归通过。 [实跑证据](../logs/development/beta3-p0-vcs-branch-tracker-crlf/manifest.json)

CRLF 内容显示只转义差异行，保留 Git 路径的原引号转义与缺末尾换行标记。官方 beta3 的本地分支和关联工作树预览真实菜单均从退出 1 转为 0，索引与工作区保全、编辑缓冲和原生 Git 空白回归通过。 [实跑证据](../logs/development/beta3-p0-vcs-patch-metadata/manifest.json)

Godot 原生 Git 面板在暂存、未暂存和提交历史的 Split／Unified 视图可辨别行尾 CR、空格和 Tab。受影响的差异块用转义显示，字面反斜杠可区分。官方 beta3 六项显示验收、原始差异数据与索引／引用／工作区保全、编辑器整组 19 项及脚本缓冲区比较均通过。 [实跑证据](../logs/development/beta3-p0-native-vcs-whitespace/manifest.json)

未跟踪文件差异的末行与行尾空白。原生 Git 面板只有收到当前项目根目录授权才显示未跟踪文件。Split 和 Unified 均区分行尾空格、Tab、CR 和字面反斜杠；末行没有换行时显示一条标记，有换行时不误报。索引、分支引用和工作区文件保持原字节，暂存、未暂存及提交历史六种显示和工作树整组六项均通过。 [实跑证据](../logs/development/beta3-p0-vcs-untracked-whitespace/manifest.json)

已跟踪文件差异的末尾换行标记。官方 beta3 原生 Git 面板的暂存和未暂存视图在 Split 与 Unified 中显示缺末尾换行的标记，并在内容完全相同、只有末尾换行变化时标出正确一侧。历史、未跟踪视图和原始差异保持一致，工作区、索引和引用原字节保全。相邻编辑器整组 19 项均退出 0。 [实跑证据](../logs/development/beta3-p0-vcs-tracked-eof/manifest.json)

原生 Git 历史保留控制字符。原生 Godot Git 面板保留含控制字符的有效提交标题、正文和作者，以及单行和空消息的相邻记录。标准版与签名 .NET 版均正确显示四条记录和选中提交的差异，索引、引用及工作区均保留原字节。 [实跑证据](../logs/development/beta3-p0-main-callable-menus-inline-mutations-vcs-history/manifest.json)

原生 Git 历史跳过超预算项。有单条提交超过读取预算时，官方标准版和签名 .NET 版的原生 Git 面板均保留前后四条可读取提交的原文和选中差异。索引、引用与工作区保留原字节，并清理临时文件。 [实跑证据](../logs/development/beta3-p0-main-computed-callables-inline-values-vcs-budget/manifest.json)

Git 历史差异支持含 Unicode 分隔符的标题。同一真实提交含行分隔符、段落分隔符和下一行字符的差异标题。官方标准版和 .NET 版均原样读取四个文件的变更行并在原生 Git 面板显示。工作文件、索引和引用保持原字节。 [实跑证据](../logs/development/beta3-p0-main-named-local-results-packed-watch-clipboard-replay-git-hunks/manifest.json)

原生 Git 差异保留跨缓冲区的 UTF-8。超过 65,534 字节的真实文本行将汉字分在 Godot 的两个读取块。官方标准版和 .NET 版实际 Git 历史面板和公有差异查询均保留完整原文。工作文件、索引和引用保留原字节。 [实跑证据](../logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

未保存缓冲区与 Git 索引比较保留长行 UTF-8。官方标准版和 .NET 版通过真实编辑器中的公有差异查询核对跨读取块的 UTF-8，拒绝无效 UTF-8 和 NUL，接受空索引文本。原生历史面板及编辑缓冲区面板回归通过，文件、索引与引用保持原字节。 [实跑证据](../logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

未跟踪文本差异在空补丁时仍可预览。macOS 的 base64 对空 Git 输出写出单个换行。修复后可区分成功的空补丁和命令失败。官方标准版和 .NET 版均验证授权后的原生并排与统一视图、无授权隐藏、CRLF、尾部空白与无末尾换行。空索引文本、长行 UTF-8、冲突与历史专项通过。 [实跑证据](../logs/development/beta3-p0-main-empty-git-diff/manifest.json)

Git 二进制、权限、空文件和删除路径差异。原生暂存和未暂存视图为二进制、权限和空文件变更显示正确路径标题，删除文本显示原路径及实际删行。官方 beta3 在 Split、Unified 实跑 14 个视图，覆盖 Unicode 路径；不为元数据伪造文本差异，工作区、索引和引用保全。相邻编辑器 19 项全部退出 0。 [实跑证据](../logs/development/beta3-p0-vcs-native-metadata-only/manifest.json)

原生 Git 冲突的工作区差异预览。非空的未合并工作区差异按实际索引阶段比较，优先选共同祖先，无祖先时选择现有一侧。官方 beta3 原生面板实跑双方修改、双方新增和两种修改／删除的 Split 与 Unified，引擎从折叠为标题或空内容恢复到八个有效视图。工作区、索引、合并状态和引用保全，空白及相邻 19 项检查均退出 0。 [实跑证据](../logs/development/beta3-p0-vcs-native-conflict-preview/manifest.json)

已编辑未暂存的 Git 冲突预览。工作区已手工解冲突且内容等于共同祖先或己方时，原生面板改用仍有真实差异的另一索引阶段。官方 beta3 实跑六个文件、12 个 Split 与 Unified 视图，四个曾为空的预览准确显示手工编辑结果，不复写冲突标记。工作区、索引、合并状态和引用保全，空白与 19 项相邻编辑器检查通过。 [实跑证据](../logs/development/beta3-p0-vcs-edited-conflict-preview/manifest.json)

分支和跟踪分支的大文件重命名预览。在官方 beta3 的实际工具菜单中，15,000 行不变文件的重命名在差异预算内展示，并保留相似重命名的实际改行。普通超限差异仍按既有规则拒绝或省略。索引、引用和工作区保持原状，工作树六组回归全部通过。 [实跑证据](../logs/development/beta3-p0-vcs-bounded-rename-previews/manifest.json)

超预算 Git 分叉保留关系预览。官方 beta3 实际菜单确认，已核验的非快进分叉在补丁超限时仍显示分叉与补丁省略。两种应用入口保持拒绝。真实索引、引用和工作区保持原状，八项原有应用回归通过。 [实跑证据](../logs/development/beta3-p0-divergent-tracker-budget/manifest.json)

超限本地分支比较保留已核验的提交。官方 beta3 实际工具菜单保留两侧提交 SHA，并明确说明补丁超限省略。临时输出触及上限时同样省略，不显示半截补丁。无效 UTF-8 仍拒绝，重命名与关联 tracker 回归通过。 [实跑证据](../logs/development/beta3-p0-local-branch-budget-headings/manifest.json)

官方 beta3 验收普通 String 键的有序 Resource 行。`LabelSettings` 可经 Kotlin 方法和 Inspector 选择后用于真实 Label。空槽、顺序和重复项在撤销重做、文本及二进制重载后保留。错型和超过 256 个 Unicode 码点的键拒绝写入，公开行为与官方 .NET 版对照一致。 [双引擎实跑](../logs/development/beta3-p0-round213-string-key-resource-rows/manifest.json)

双层 Resource 字典的每层键可独立使用 String、NodePath 或 StringName。官方 beta3 标准版与 .NET 版验证主题字体、Button 与 Label 的继承、Inspector 撤销重做、资源重载及释放。两种写入入口均通过越界键和错型整次拒绝。 [双引擎实跑](../logs/development/beta3-p0-round216-theme-resource-groups/manifest.json)

Kotlin 方法参数与返回值支持 `Map<String, R?>`，保留原生字典的 String 键及 Resource 类标签。官方 beta3 双引擎实测 Sprite2D 纹理切换、空值、越界拒绝和释放，也通过旧版保存的 259 项场景重载。已有导出属性和非空方法保持原有字典契约。 [双引擎实跑](../logs/development/beta3-p0-round220-nullable-string-resource-map/manifest.json)

官方 beta3 无头 3D 编辑器验收 Gizmo 插件优先级。Int32 上下限保持排序，越界值按引擎默认优先级 0 排序。注销并关闭场景后 12 个实例全部释放，原有工厂回归通过。 [无头实跑](../logs/development/beta3-p0-round214-gizmo-priority/manifest.json)

官方 beta3 验收两层 Int64 键的 Int32 分组，支持必填和可空单元。Kotlin 方法及属性在解码时整组检查 Int32 范围，Inspector 在创建撤销记录前拒绝越界。八项 Inspector、资源持久化与旧 Int64 分组对照通过。`.tres` 重载后两边保留内层类型，`.res` 重载后 Kotlin 保留类型，本次官方 .NET 对照为无类型内层字典，两种格式的数据值均一致。 [双引擎实跑](../logs/development/beta3-p0-round208-indexed-int32-groups/manifest.json)

官方 beta3 的 Double 分组对照覆盖 Int64 和 String 外键、相邻大整数内键及空值，两边的 `.tres` 和 `.res` 均精确保留数据值。`.tres` 重载后两边都保留内层字典类型，`.res` 重载后 Kotlin 保留类型，本次官方 .NET 对照返回无类型内层字典。 [双引擎实跑](../logs/development/beta3-p0-round196-weight-group-csharp-reference/manifest.json)

官方 beta3 通过普通 String 键的 Double 分组验收，外层保存为 STRING、内层保存为 INT 字典键，可空单元保留 NIL。Inspector 核对撤销重做，调用核对精确键和值及错误参数拒绝，标准版与官方 .NET 版资源值往返一致。 [双引擎实跑](../logs/development/beta3-p0-round192-text-key-weight-profiles/manifest.json)

官方 beta3 验收外层与内层均以 Int64 为键的 Double 分组。可空单元保留 NIL，非有限值和错型值拒绝写入。Inspector 核对精确键值、撤销重做、保存及释放，方法探针核对独立返回值。相邻大整数键、实时字典类型及两种资源格式的数据值与官方 .NET 版一致。 [双引擎实跑](../logs/development/beta3-p0-round183-indexed-weight-profiles/manifest.json)

锁定 beta3 在真实 `DrawableTexture2D.blit_rect` 路径核对 `Material._get_shader_mode`。Kotlin 超出合法枚举范围时返回引擎默认 MODE_MAX，宽值无法截断为有效的 TEXTURE_BLIT。合法模式、属性持久化及释放与官方 .NET 对照一致。标准版归档和可执行文件摘要匹配工具锁，标准版包签名本机检查退出 1 并保留原始日志。 [双引擎实跑](../logs/development/beta3-p0-round201-material-shader-mode/manifest.json)

官方 beta3 通过 TextServerManager 注册的字体工作流验收语言和文字系统覆盖列表。Kotlin List 返回原生 PackedStringArray，反射报告相同类型。无效 RID、注册注销与引用释放通过，公开字体行为与官方 .NET 对照一致。 [双引擎实跑](../logs/development/beta3-p0-round212-text-server-packed-overrides/manifest.json)

官方 beta3 通过公共 `TextServer.shaped_get_run_direction` 验证四种合法方向、完整 RID 和 64 位运行段索引。Kotlin 越界值使用引擎默认从左到右，恢复与资源释放通过。合法输入的结果与官方 .NET 版一致。 [双引擎实跑](../logs/development/beta3-p0-round199-text-run-direction/manifest.json)

官方 beta3 的 `VideoStreamPlayer` 实测视频音轨采样率。Kotlin `_get_mix_rate` 超出 Int32 时使用音频输出采样率。两种超宽返回值均接收全部 10,000 帧，8 kHz 与输出采样率对照、回调和资源清理与官方 .NET 版一致。 [双引擎实跑](../logs/development/beta3-p0-round182-video-mix-rate/manifest.json)

官方 beta3 实测 `AudioStreamInteractive` 的 `NEXT_BAR` 转场。Kotlin `_get_bar_beats` 超出 Int32 时使用引擎默认值。正负溢出后都立即转场，合法边界与 C# 一致，旧有播放列表行为和资源释放专项通过。 [双引擎实跑](../logs/development/beta3-p0-round181-audio-interactive-bar-width/manifest.json)

- 重载分派和引擎按名查询的元数据分别验收。按名查询当前只返回一个签名，这是**引擎接口形状，与 C# 平级**而非本绑定的缺口：`Script::get_script_method_argument_count` 先取 `get_method_info(p_method)` 再答 `mi.arguments.size()`，整个入口只有名字一个键（`core/object/script_language.cpp:122-136`）；C# 的同名覆写遍历 `methods` 并在**第一条名字命中处直接返回** `E.method_info.arguments.size()`（`modules/mono/csharp_script.cpp:2741-2762`），本绑定的 `lookup(name)` 同样返回表里第一条名字命中（`binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt:380-386`）。三者都只能答其中一条，`Callable.get_argument_count` 因此在重载集上不准，任何语言同样。本绑定比 C# 多做一件事：`nameMatches` 数出同名条数（`KotlinScriptMethods.kt:389-396`），由 `KotlinScript.kt:1772` 在 `> 1` 时记进 `arity_ambiguous` 格（`arity_probe` F 实测 1），把不准显式记账而不是静默。分派本身不受影响，仍按 arity 窗口选体。
- 非空对象容器拒绝空槽，是**Kotlin 非空类型契约，与 C# 平级**而非本绑定的缺口（P5-305）。`@Export …: List<W>`／`Map<String, W>`（W 为 Node 或 Resource 类）元素不可空：写入含 null 的容器整次拒绝，旧值与旧租约分毫不动；要允许空槽须声明可空元素 `List<W?>`／`Map<String, W?>`。三种语言发布**完全相同**的元数据，空性不进类型形状：Kotlin 生成器算元数据前剥掉元素 `?`（`binding/script-tables.gradle.kts:6113` `rawType.replace("?>", ">")`），把空性另存为 `elementNullable` 布尔（`:8159-8160`）；C# 数组 hintString 是 `元素VariantType/元素Hint:hint_string`、hint 恒 `TypeString`，同样不编码空性（`modules/mono/editor/Godot.NET.Sdk/Godot.SourceGenerators/ScriptPropertiesGenerator.cs:907-918`）。引擎层 OBJECT 类型化容器本就接纳 NIL（`core/variant/container_type_validate.h:59-62`），故 GDScript `Array[W]` 与 C# `Array<T>` 都保留 null 元素：GDScript 孪生在本驱动逐格实测（`test-project/scene/export_probe.gd` 的 `_null_slot_twin` n1/n2，`twin_allies: Array[Node2D]`／`twin_pack: Array[Resource]` 写 `[x, null]` 后 size==2、`[1]==null`、`is_typed` 且类型类不变；改前红把 n1 翻成「丢空槽」实证断言非空，见 `logs/qoder-parity/p5305-34-nullslot-negative-control.log` 与 `p5305-34-nullslot-after.log`）；C# 侧按源码裁定——`Array<T>` 索引器 setter（`modules/mono/glue/GodotSharp/GodotSharp/Core/Array.cs:1466-1486`）与 `Add`（`:1651-1658`）都无 null 检查，`VariantUtils.CreateFromGodotObject(null)` 折成 default NIL（`Core/NativeInterop/VariantUtils.cs:345-346`、`:336-339`），读回 `ConvertToGodotObjectPtr` 把 NIL 折成 `IntPtr.Zero`（`:493-497`），活 C# `Array<T>` 空槽驱动留待 P5-307 逐行实测。Kotlin 非空拒绝在绑定边界：`KotlinScriptProperties.kt:801-803` 按 `elementNullable` 选 `memberIds`／`nullableMemberIds`，`GodotContainers.kt:886 memberIds → :806 ids → scalars` 把不是 Instance 的 Nil 拒成 null，`readPropertyValue` 答 null 后 `siSet` 记 `prop_set_fail` 并在赋值前返回（`KotlinScript.kt:1990-1993`，拒绝不取租约）；可空拼写 `nullableMemberIds` 把 Nil 映成 `0L` 接纳（`GodotContainers.kt:896`）。n3/n4 在同一驱动逐格实测非空 `allies`／`pack` 拒 `[x, null]`（`prop_set_fail` 窗口 +1、存表不动），可空接纳另见 `container_export_probe.gd:202/210`、`base_probe.gd:239-249`。编辑器 Inspector 的「Add Element」对**两种**拼写都存 `[null]` 占位（`logs/qoder-parity/p5305-34-editor-gui.log:59/62`，`EDITOR_GUI_RESULT failures=0`），Kotlin 非空契约只在 Kotlin 运行处兑现：运行期 `looks=16 strict=0`（可空接纳并填充、非空拒空槽，`p5305-34-editor-gui-run.log:21`，`EDITOR_GUI_RUN_RESULT failures=0`）。GDScript `Array[W]` 与 C# `Array<T>` 运行期都允许 null，Kotlin 非空 `List<W>` 运行期拒绝，是比引擎默认更严的**非空类型契约**——要引擎默认的允许空槽行为，声明可空 `List<W?>` 即得，C# 以可空引用类型（`T?`）表达同一意图。这是语言契约差异，不是能力缺口；所有权回滚和清理仍按整个调用或写入验证。
- 引擎答案的 Dictionary 通用读路径只承载 String 键（`GodotContainers.kt` 的 `readDictionary`，`CValue.Entries` 键类型就是 `String`）。`Translation.messages` 的 Array 键读经 **P5-303 命名 opt-in** 解锁：生成器只对这一条属性发 `EngineCall.arrayKeyDictionary`，`readArrayKeyDictionary` 用引擎 `keys()` 的原始键 Variant 查值（重建会把 STRING_NAME 折成 String，`Array[String]` 与引擎 `Array[StringName]` 键不相等），Kotlin 面 Map 键仍是 `List<String>`；其余 String 键 Dictionary（`Image.data` 等）逐字未动，非 String 键写仍整次拒绝。C# 的 `Godot.Collections.Dictionary` 键是 `Variant`，不受此限。
- MultiMesh 的逐实例分量值在无头不可观测：dummy 渲染存储的 setter 是空实现、getter 返回默认值（`servers/rendering/dummy/storage/mesh_storage.h:196-199`、`:207-210`）。packed 数组是否越过以与渲染器无关的证据判定——`set_instance_transform_2d` 的 `changed` 发射计数（`scene/resources/multimesh.cpp:268`），并以 GDScript 自己写同样被丢弃作为对照。分量读回留待提供 RenderingDevice 的环境。
- 编辑器重载与运行中游戏状态迁移分别验收。运行中的游戏进程内换码是**引擎限制，本绑定不可修**：`GDExtensionManager::reload_extension` 在非 `TOOLS_ENABLED` 编译下直接 `ERR_FAIL_V_MSG(LOAD_STATUS_FAILED, "GDExtensions can only be reloaded in an editor build.")`，在 tools 编译下再要求 `Engine::is_extension_reloading_enabled()`，否则 `LOAD_STATUS_FAILED` 与 "GDExtension reloading is disabled."，恢复模式提示同样拒绝（`core/extension/gdextension_manager.cpp:161-169`）。该开关只在 `#ifdef TOOLS_ENABLED` 且 `if (editor)` 分支里被打开（`main/main.cpp:2210-2213`）；非 tools 编译的 setter 是空实现、getter 恒 `false`（`core/config/engine.h:189-190`，对照 tools 侧 `:177-178`）。`reload_limit_probe` 在运行中的游戏里直接调 `GDExtensionManager.reload_extension` 实证了这两条报文：源工程的游戏进程（tools 构建、非编辑器）得 "GDExtension reloading is disabled."，Debug/Release 导出产物得 "GDExtensions can only be reloaded in an editor build."，之后 Kotlin 库照常应答。GDScript 的运行中重载走解释器重新编译，GDExtension 语言没有对应入口；C# 有**自己的**同形门禁——`CSharpLanguage::reload_assemblies()` 在 `!Engine::is_editor_hint()` 时直接 return，注释写明「we can only reload assemblies in the editor」（`modules/mono/csharp_script.cpp:625`、`:631-635`），`reload_tool_script` 以 `CRASH_COND(!is_editor_hint())` 拒绝非编辑器调用（`:580`），所以运行中游戏不换码是两侧一致的边界。编辑器内的热重载不受此限，按上一条验收。
- 单例派生的物理服务器扩展（`PhysicsServer2DExtension`／`PhysicsServer3DExtension`）**按名拒绝**，不做可继承表示（P5-304，TODO 明许的「证明当前范围不可触发并点名拒绝」一支）。自定义服务器的注册→回调→注销链在**无头单进程不可触发，C# 同样**：活动服务器只在启动时由 `PhysicsServer2DManager::initialize_server`（`main/main.cpp:3893`，先于 `ScriptServer::init_languages` `:3902` 与任何游戏脚本）按 `physics/2d/physics_engine` 设置创建，创建回调只经 `new_server`／`new_default_server`（`servers/physics_2d/physics_server_2d_manager.cpp:142/154`）调用，而这两个入口都不向脚本绑定（`_bind_methods` 只绑 `register_server`／`set_default_server`，`:94-95`）；该设置 restart-if-changed（`:89`，默认 "DEFAULT"，`servers/register_server_types.cpp:322`），引擎也没有任何 `unregister_server`／`remove_server` API。运行期 `register_server` 只把 Callable 存进列表（重复名触发 `ERR_FAIL_COND(find_server_id != -1)` 证明已存），回调在本进程内永不触发，活动服务器仍是启动默认。X24（`api_probe` 的 `_physics_server_registration`）实测 `fired_on_register=false fired_on_default=false active_ok=true`、`boundary=0`、引擎错误行仍恰 4；改前红模拟回调触发证明断言非空（`API_FAIL X24`、`failures=1`、`PROBE_RC=1`，非崩溃），存储证明见 `logs/qoder-parity/p5304-registration-probe.log`。生成器拒绝点是 `binding/godot-api.gradle.kts` 的 `bulkCoreClasses.add`（父类在 `apiSingletons` 即拒），精确理由逐字记入 `docs/API_SURFACE.md`。可继承表示本身（C# 的 `<Name>Instance` 拆分，`modules/mono/editor/bindings_generator.cpp:4443-4454`）连同 334 条含原生指针出参（`RayResult*` 等）的虚方法 marshalling 留待可触发环境，不在当前范围；这是引擎范围限制下的诚实裁定，不是静默丢弃。
- 明确授权的本地文件远端支持大写百分号编码的非 NUL ASCII 控制字符及 UTF-8 编码的 C1 控制字符（U+0080–U+009F）。规范转义必须大写，拒绝原始控制字符、重复编码、非法 UTF-8、编码 NUL 和分隔符。
- 合并预览与应用使用精确路径，支持除 NUL、LF、CR 之外的 ASCII 控制字符及 C1。审查面板将制表符显示为 `\t`，其余控制字符显示为大写 Unicode 转义，提交使用原始路径键。官方编辑器的文件扫描缓存以换行为记录边界，LF 与 CR 路径继续拒绝。
- 续行断点对布尔形参、常量、可证明纯的内置比较及其纯 `&&`、`||` 或内置布尔 `!`、`and`、`or`、`xor` 组合选择且两臂可证明纯的内置 `if` 值刷新局部变量，已实测 Int 区间端点和 Char 的 `when` 主体、标签。含不透明选择器或分支回调时保留已有快照路径。无主体 `when` 值至少包含一个布尔守卫和 `else`，各守卫须由直接布尔形参、常量、已覆盖内置比较或其纯短路、内置布尔组合构成，各臂须可证明纯，按首个匹配分支执行。已实测 Int 与 Long 混合顺序比较、Char 顺序比较和 IEEE Double 相等。自定义比较保留回退。
- 未保存缓冲区差异对超过百万矩阵单元的输入先裁去相同开头。末尾换行状态一致时再裁去相同结尾，按原始行号返回变动。变动窗口仍超过矩阵预算时，用最多 128 次插入或删除、百万次行比较的 Myers 搜索处理稀疏差异。两个预算都无法处理时，若未配对窗口的旧行与新行合计不超过 8192 行，将整个窗口显示为一块替换，保留原始行号，超过上限时返回拒绝。所有算法共用 8192 条变更行上限。仅变更末尾换行时保留最后一行的替换表示。官方 beta3 已实跑验证 3000 行缓冲区的整块替换、8192 行边界、超限拒绝和磁盘内容不变。 [实跑标记](../logs/development/beta3-editor-shutdown/vcs-dense-buffer.json)
- 原生 Git 暂存面板从 HEAD 与索引读取子模块指针的新增、更新和删除，逐行显示提交对象 ID。工作区扫描仍跳过子模块，读取过程不初始化或改写子仓库。 [无头验收](../logs/development/beta3-staged-gitlinks/README.md)
- 原生 Git 历史面板以首父差异为基准。Git 在 50% 相似度和 `-l256` 的检测设置下识别的重命名及复制保留源路径和目标路径，面板显示目标路径及改动行。二进制修改、可执行位变化和空文件新增也可显示路径，保持零文本区块。历史中的文件删除以原路径显示标题，文本删除仍保留真实行区块。Git 子模块指针的新增、更新和删除以短格式显示提交对象 ID，文件末尾换行的新增或删除将 Git 缺少末尾换行标记附于对应行。历史查询保持只读。
- GridMap 的「自定义替换」在锁定的 4.8-beta3 里没有任何语言可用的注册入口：`modules/gridmap` 全模块不含 `replac` 字样，`GridMapEditorPlugin::_bind_methods`（`modules/gridmap/editor/grid_map_editor_plugin.cpp:2241-2250`）的脚本面恰为 dump 的 **8** 条方法，`EditorInterface` 不绑 `get_plugins_list`，dock 类 `GridMapEditor` 不在 dump 内（P5-343 源码裁定）。故该格**不是 Kotlin↔C# 的平级差距**，新增注册点属可选引擎改动、另行评估。替换效果由已绑入口组合达成：`get_selected_cells`＋`GridMap.set_cell_item`／`get_cell_item(_orientation)`＋`EditorUndoRedoManager`（实参按 `add_do_methodp` `editor/editor_undo_redo_manager.cpp:158-161` 路由到该对象的历史，无需自定义 context），回退走 `get_history_undo_redo(get_object_history_id(node))` 上的 `UndoRedo.undo()/redo()`。全部守卫在 `create_action` 与首次写入**之前**跑完，拒绝逐条点名、不留半套写入也不留未提交的 action；负 item 与库外 item 由本绑定拒绝是因为引擎侧把负值当擦除（`grid_map.cpp:531-541`）、其余值不校验直存（`:596-597`），越 2^20 立方的坐标会让引擎打印失败并跳过写入（`:520-522`）；目标 item 必须是 MeshLibrary 中存在且可存入 16 位格子的 ID，朝向使用引擎的 24 个正交索引。游戏进程调用在第一行按 `not-editor-main-thread` 自拒。引证、夹具与判据见 [P5-343 记录](logs/development/grid-map-replace-and-native-plugin-coexistence-p5-343.txt)。
- Godot 4.8-stable 的可选 GridMap 菜单补丁绑定 `add_cell_replacement` 和 `remove_cell_replacement`。Kotlin 在编辑器主线程经 `registerGridMapCellReplacement` 注册具名的无参回调，回调可调用已有的 `replaceSelectedGridMapCells`。动作仅在有选区时启用，失效回调在菜单打开时清除。插件卸载时显式注销再释放回调。官方版保留原有组合入口，注册包装返回 false。 [验收与补丁](../logs/development/stable-4.8-gridmap-replacements/README.md)
- 与额外原生插件的共存由引擎记账，不由本绑定自证：`GDExtensionManager` 以 manifest 路径为键，重复请求在开库之前答 `ALREADY_LOADED`（`core/extension/gdextension_manager.cpp:132-137`、插入 `:157`、读回 `:239-249`）；扩展类重名逐条按名拒绝（`Class already registered: 'X'.`，`core/object/class_db.cpp:1953-1957`）；脚本语言按 extension／name／type 三键拒重并受 `MAX_LANGUAGES` 限（`core/object/script_language.cpp:239-248`），本绑定占一个槽位；macOS 用 `dlopen(path, RTLD_NOW)` 且不带 `RTLD_GLOBAL`（`platform/macos/os_macos.mm:408`），两个扩展的同名 C 符号不会互相插入。Kotlin 与 GDScript 两侧同读该清单、同作重复请求并互相核对计数与拒绝码（`api_extension_coexistence`）。真实第三方扩展二进制的夹具仍未做，见 `TODO.md`。
- `Mesh` 的 14 条虚方法里 **`_set_blend_shape_name` 按名拒绝**（P5-344 源码裁定，2026-11-17，本轮只写代码未实跑）：锁定的 4.8-beta3 dump 在 Mesh 上绑定该虚方法，却**不绑定任何 `set_blend_shape_name` 公开入口**，故脚本侧无人可达；ArrayMesh／ImmediateMesh／PrimitiveMesh／ImporterMesh 各自覆盖 C++ setter。该拒绝由 `mesh_texture_virtuals_probe` 用引擎自己的账本断言（`ClassDB.class_has_method("Mesh","set_blend_shape_name",false)==false` 且同名虚方法查询为真），将来引擎若绑定公开 setter，这一格会红并把虚方法变成待驱动项，而不是静默失效。其余 13 条 Mesh 虚方法与 Texture2D 全部 11 条（Texture2D 的 5 条来自 P5-139）都由**引擎自己的公开调用方**驱动：`Mesh.get_aabb`（`scene/resources/mesh.cpp:284-288`）与 `MeshInstance3D.get_aabb`（`scene/3d/mesh_instance_3d.cpp:239-241`）、`get_faces`/`generate_triangle_mesh`/`create_trimesh_shape`（`mesh.cpp:524-530`、`:290-408`、`:580-600`）、`surface_set_material`/`surface_get_material`（`:258-266`，引擎转发索引时**不做范围检查**，越界拒绝是夹具自己的策略，须核对被拒的写不动已接受的写）、`MeshInstance3D.find_blend_shape_by_name`（`:159-169`）、`ImporterMesh.from_mesh`（`scene/resources/3d/importer_mesh.cpp:911-947`）、`Texture2D` 四 getter（`scene/resources/texture.cpp:37-59`）、`CanvasItem.draw_texture`/`draw_texture_rect_region`（`scene/main/canvas_item.cpp:977-999`）与 `TextureRect` 的 `STRETCH_KEEP_ASPECT_COVERED` 分支（`scene/gui/texture_rect.cpp:84-101`，源矩形由引擎推导）。
- 两条与脚本纹理有关的可观测边界（P5-344 源码裁定，本轮未实跑）：① `VisualInstance3D._get_aabb` 从脚本不可达——该类以 `GDREGISTER_VIRTUAL_CLASS` 注册（`scene/register_scene_types.cpp:648`）不能实例化，且每个具体子类在 C++ 里覆盖 `get_aabb`，故 AABB 虚方法只有 `Mesh._get_aabb` 一条真实路径（本批把它同时交给两个调用方）；② 纹理虚方法**无人应答时的回退值就是引擎的静默答案**——`get_format()` 答 `Image::FORMAT_MAX`（49）、`get_image()` 答空 Ref、`get_mipmap_count()` 答 0、`has_mipmaps()` 答 false、`get_width/height()` 答 0（`texture.cpp:37-70`），改名负例正是核对这五个值；而 `_draw_rect_region`/`_draw` 无人应答时回退到 `canvas_item_add_texture_rect_region`/`_add_texture_rect` 配 `get_rid()`，脚本纹理没有 RID，会把引擎 ERROR 打进一场以 0 条错误行门禁的场景，故改名纹理**故意不进任何绘制路径**，两条绘制入口只在已应答夹具上驱动。另记 `TextureRect` 的最小尺寸来自它自己覆盖的 `get_minimum_size()`（`texture_rect.cpp:128-140`，默认 `EXPAND_KEEP_SIZE` 直接答 `texture->get_size()`），不是 Control 的通用规则。
- `TextEdit` 的六条与 `SyntaxHighlighter` 的三条 GUI 回调虚方法（P5-345 源码裁定，2026-11-17，本轮只写代码未实跑）由 `gui_callback_virtuals_probe` 交给引擎自己的调用方。这两族与 Mesh/Texture2D 那批有一处结构差别，决定了每个断言都有两半：**应答本身就是让引擎不动手**——六个 action 公开入口与三条 highlighter 入口的形状都是 `if (GDVIRTUAL_CALL(...)) return; <内部实现>;`（`scene/gui/text_edit.cpp:5195`/`:5202`/`:5209`/`:5216`/`:5223`/`:5230`，`scene/resources/syntax_highlighter.cpp:47`/`:71`/`:83`），故每格同时核对夹具看到的计数**和**文本／高亮确实没被引擎改过。
- `_handle_unicode_input` 没有可脚本调用的公开拼写（`scene/gui/text_edit.cpp:7948-7953` 的 bind 块只列另五条，`handle_unicode_input` 自身在 :5194 但不绑定），只能经两条按键路由到达：A `gui_input`（`:2471`，unicode 分支 `:3322-3327`，其条件里的 `allow_unicode_handling` 是 `:3063` 的局部量而非属性，要求无 ctrl/alt/meta）、B `unhandled_key_input`（`:2277`，守卫 `:2286`、调用 `:2287`、`accept_event()` `:2288`）。不带修饰键的键在 A 就被 `handle_unicode_input`＋`return` 吸收；按住 ctrl 时两条分支都不成立，而 `InputEventKey::action_match`（`core/input/input_event.cpp:569-588`）要求事件带 keycode、physical keycode 或 key label 至少其一，驱动的 `KEY_NONE` 事件三皆无 ⇒ 恒 `match = false`（`:587`），无论工程输入映射里有什么都到不了动作分支，故必然落到 B。B 的前置是 `has_focus()` 与 `_vp_unhandled_key_input<viewport id>` 组（`scene/main/node.cpp:180-182`；构造已 `set_process_unhandled_key_input(true)`，`text_edit.cpp:10115`，再调一次在 `node.cpp:1321` 早返回），两者都先断言再推事件；4.8-beta3 的 `Viewport::push_input`（`scene/main/viewport.cpp:3520-3580`）是同步派发，故计数器与推事件在同一语句序列里可信。
- `SyntaxHighlighter` 的三条各带引擎自己的门禁，门禁本身就是被测语义：`get_line_syntax_highlighting`（`:37-53`）先查缓存，且 `text_edit == nullptr` 时在虚拟**之前**答空 Dictionary 且**不写缓存**（`:43-45`）——未 attach 时驱动它只能证明门禁，证明不了分派；`clear_highlighting_cache`（`:68-75`）先清引擎缓存再问（`:69`/`:71`）；`update_cache`（`:77-87`）清缓存 → 未 attach 早返回 → 才问。attach 走 `TextEdit.set_syntax_highlighter`，它连 `lines_edited_from` 并以 `update_cache()` 收尾（`:89-101`），所以"挂载"本身就是 clear=1＋update=1 的来源；失效格由 `set_line`（`text_edit.cpp:4678`）经 `_remove_text`/`_insert_text` 发两次 `lines_edited_from`（`:10085`/`:10044`）驱动，`_lines_edited_from`（`syntax_highlighter.cpp:55-66`）把编辑行减一到最高缓存键全部抹掉。
- GUI 回调这一族的四条拒绝按名记录、不静默跳过（P5-345，本轮未实跑）：① `TextEdit.handle_unicode_input` 与 ② `SyntaxHighlighter.set_text_edit` 都没有脚本绑定，两者都由 `ClassDB.class_has_method(..., false) == false` 自查断言，将来引擎补上绑定该格即红；③ 无头剪贴板：`DisplayServerHeadless::has_feature` 恒 false（`servers/display/display_server_headless.h:59`）、`clipboard_set`/`clipboard_set_primary` 是空实现（`:168-169`），而基类 `clipboard_get` 是 `ERR_FAIL_V_MSG(String(), ...)`（`servers/display/display_server.cpp:547-549`）**会打印一行引擎错误**，故 `copy`/`paste_primary_clipboard` 只在改名孪生上驱动（回退安静，计数器才是断言物）、`paste` 整条不进序列，同时运行期断言两个 feature 位为 false；④ `Container._get_allowed_size_flags_horizontal`/`_vertical` 不是本批缺口而是**普查桶的一处误判**：`parity/api_virtual_census.py` 的 `GUARD_RE`（`:54`）只收 `#if*` 行，分桶看 `GDVIRTUAL_CALL` 站点（`scene/gui/container.cpp:210`/`:225`）而不看调用方所在的运行时分支（唯一调用点在 `scene/gui/control.cpp:647`/`:649`，处于 `Engine::is_editor_hint()` 之内），于是两条被计进"任何产物可触发"；本批点名并把修正与这两条一起留到下一批，不硬造入口——**下一批即 P5-346 已落地，见下条**。
- 普查的产品声明按**调用方**而非按 `GDVIRTUAL_CALL` 站点判定（P5-346，2026-11-17，本轮只写代码未实跑）：`#if` 是编译期的，`Engine::get_singleton()->is_editor_hint()` 是运行期的——后者编进每份产物却在产品里永不执行。故 `parity/api_virtual_census.py` 新增第四桶 `engine-calls-it-editor-hint-only`，`scan_lines` 记录每行所处的 `is_editor_hint()` 分支开启行（`}` 先归还它所结束的兄弟分支，`} else if (…is_editor_hint()…) {` 因此引用自己而非上一条判断），`product_reachable` 再做一次**按名字**的调用方闭包（接收者的静态类型在此不可知，按类型判会误杀真链）。三条规矩都来自被逐行审计出来的假降级：调用方行上的 `#if` 只有编辑器定义（`TOOLS_ENABLED`／`EDITOR_MODULES`／`MACOS_EDITOR_BUILD`）才撤回支撑（否则 `CollisionObject2D/3D` 的 `_input_event`／`_mouse_*` 与 `XRInterfaceExtension` 的三条会因 `PHYSICS_2D_DISABLED`／`XR_DISABLED` 掉出产品桶：实测 557 → 546）；持有者的不限定自调用（`write_end();`、`has_filter();`）计入支撑；扫描看不见的调用者（dump 已绑定给脚本的拼写、类内自调用链）一律保持可达。直接的 `GDVIRTUAL_CALL` 行上有任意 `#if` 仍算"不是每份产物"——站点决定虚拟本身是否编进产物，调用方行只决定一条路径。分析器只会撤回证明不了的产品声明，从不授予新声明：**560 → 557**（Container 两条 + `AnimationNode._get_caption`，后者在树里只有一个调用方，`editor/animation/animation_blend_tree_editor_plugin.cpp:182`；该轮随附的行号写成了 `modules/visual_shader/editor/` 的三处，P5-347b 已就地更正——普查按名字归属调用方，同名方法会把别的类的行记进本类，见下条）、编辑器桶 **300 → 301**、新桶 **2**、无调用方桶 **254** 不变；**764** 个可触发名字里产品可达 **489**。探针侧的"点名"与"应答"拆成两数（**173** vs **162**）：注释、点名拒绝与 `hasMethod()` 清单会虚报覆盖，`namedButNotOverriddenInAProbe` 逐个列出这 11 个名字。`dev.py verify-virtual-census` 随之把每条降级的 `holder`／`callers`／`hintAt` 从 `../godot` 读回逐行核对，变异负例 3 → 6 条。
- `CodeEdit` 的补全三件（P5-346b 源码裁定，2026-11-17，本轮只写代码未实跑）由 `code_completion_virtuals_probe` 交给引擎自己的三个调用方，三者各自的"只有一条路"就是判据的来源：`_request_code_completion`（`scene/gui/code_edit.h:376`，绑定 `:3222`）在 `code_edit.cpp:2482` 被应答后立即 `return`，因此覆盖后内部查询整段跳过、`code_completion_requested` 信号（`:2509-2511`）只在**未覆盖**时发——两通道必须分别对照；`_filter_code_completion_candidates`（`code_edit.h:377`，绑定 `:3223`）只在 `GDVIRTUAL_IS_OVERRIDDEN`（`code_edit.cpp:3874`）成立时于 `:3897` 被调用，否则走内部分支的子序列匹配（`:4026-4137`）与 `sort_custom`（`:4151`），所以**脚本回答的顺序就是弹窗的顺序**（内部排序被这个虚拟整个替换掉）；`_confirm_code_completion`（`code_edit.h:375`，绑定 `:3221`）在 `:2604` 之前要先过 `:2599-2602` 的选中项门禁，而 `code_completion_current_selected` 的初值是 `code_edit.h:247` 的 **0**（不是 −1），未激活时 `get_code_completion_selected_index()` 才答 −1（`:2583-2585`）。过滤虚拟的 `TypedArray<Dictionary>` 双向都是**快照**：引擎按 `:3882-3892` 写七个键（`kind`／`display_text`／`insert_text`／`font_color`／`icon`／`location`／`default_value`）、按 `:3909-3915` 逐键读回，本绑定按**键名＋Variant 种类**匹配，于是缺键或错型是整条记录拒答而不是静默补个空字段；答案必须是**带类型**的 `Array[Dictionary]`（`elementBuiltin = DICTIONARY`），因为 `GDVIRTUAL1RC` 把返回 Variant 赋进 `TypedArray<Dictionary>`，无类型数组是引擎拒掉的转换，落到"空列表 ⇒ `cancel_code_completion()`（`:3900-3902）"这种把弹窗悄悄关掉的错形。`icon`（引擎侧是 `Ref<Resource>`，`code_edit.h:215`，`add_code_completion_option` 的默认值 `DEFVAL(Ref<Resource>())()` 在 `:3203`）以**实例 id** 过界，不建 wrapper：到场的 RefCounted 没有可取的持有者；对象型 `default_value`（`DEFVAL(Variant())`，常为 NIL）则是点名拒绝（`container_fail`），且拒绝路径**不**回吐空列表。
- 分析器门的返回形状之二（P5-346b）：`CodeCompletionOptions` 与 `SyntaxHighlighting` 一样是**本绑定自己的类型名**——锁定的 4.8-beta3 dump 里该串出现 0 次，引擎拼的是 `TypedArray<Dictionary>`。规则在 `binding/script-tables.gradle.kts:6886-6900`，按三个触发词生效：**方法名**等于 `_filter_code_completion_candidates`、**任一参数**是该类型、或**返回**是该类型；任一成立就要求完整形状（`CodeEdit` 链、恰好一个同类型非 vararg 无默认值的参数、返回同类型、不是 signal 也不是 RPC），因此"改名但保留形状"仍被接受——这是必须的，否则 `kotlin_custom_code_edit_unbound.kt` 那对孪生负例无法存在；而"同名但把参数换成 `Boolean`"被拒。配三条 `CASE_REFUSALS`（换型／非 `CodeEdit` 链上带该类型／当作普通方法参数，各自 `own_refusal_lines=1`，因为 `failAt`（`:5035-5038`）按声明逐条计报）与一条 `CASE_ACCEPTED_CODE_COMPLETION`（三件挂载＋改名保留形状的第四条，登记 `TmpAcceptedCodeCompletion(4 methods, 0 properties)`）。
- `AnimationNode._get_child_nodes` 的形状是**遍历**而不是读取（P5-347b 源码裁定，2026-11-17，本轮只写代码未实跑）：`GDVIRTUAL0RC(Dictionary, _get_child_nodes)`（`scene/animation/animation_tree.h:192`，绑定 `animation_tree.cpp:578`）由 `AnimationNode::get_child_nodes`（`:96-105`）应答，`:99-103` 按 Dictionary 插入序把每对 `kv.key`/`kv.value` 变成 `ChildNode`，hub 的 `_update_properties_for_node` 在 `:857` 取走它、`:865-867` 顺 `base_path_str + E.name + "/"`（`:866`）递归——所以脚本命名一个子节点，就是把 `parameters/custom/<child>/<name>` 变成 hub 的属性，这条路径没有任何别的引擎代码能为脚本节点建出来。由此三条后果各自成格，且**都必须按引擎的次序读**：①一次重建对**被到达**的节点问子表**一次**（`:857`）却问参数表**两次**（`:840` 的扫描与 `:903` 的实例循环），故 `list` 一般等于 `reach + owned` 而非 `2 × reach`；②`:903` 问的是 `instance_map[path].resource`，即**最后**写该 path 的节点（`:824`），于是重名（`:866-867` 对同一 path 递归两次）与空名（`:861` 的 `ERR_CONTINUE` 只让第一遍跳过、第二遍照递归）都会把那次额外的问从父节点移交给子节点，并把父节点的 8 条记录在 `properties` 里复制成 16 条——这是 `list` 不再翻倍的确切位置，也是它不崩的原因：`property_map` 仍答得出每个 `instance_path + pname`（`:908` 的 `CRASH_COND` 只在键缺失时触发）；③默认值与只读对每个键**一生只问一次**，因为 `property_map` 不随重建清空、第二遍发现键已在（`:845`、`:907`）。改名另是一格：`AnimationNodeBlendTree::rename_node`（`:1629`，绑定 `:1954`）先 emit `animation_node_renamed`（`:1653`）再 emit `tree_changed`（`:1654`），前者在信号内就地改键并**即刻重建**（`:779-794`、`:797-798`），后者让 `_tree_changed`（`:760-767`）发现表干净便**再记一次脏**，故一次同步读取改名的驱动看到**三次**扫描；`set_root_animation_node`（`:654`）只记脏不重建，`NOTIFICATION_ENTER_TREE`／`_setup_animation_player` 根本不记脏。
- 遮蔽是**按虚方法**而不是按类（P5-347b）：四个 C++ 类替换 `get_child_nodes` 且不接基类链——`animation_blend_tree.cpp:1584`、`animation_node_state_machine.cpp:1390`、`animation_blend_space_1d.cpp:153`、`animation_blend_space_2d.cpp:59`——挂在这四类上的脚本即便定义了虚拟也永不被问；但**同一个** `AnimationNodeBlendTree` 实例对参数四件套照问（它一个都不定义，且 blend tree 自己的 `get_child_nodes` 把隐式 `output` 也算进 `nodes`、其 `HashMap` 顺序不确定，故 shadow 格只断言 `inner` **缺席**于任何路径而不断言目录列表），而 `AnimationNodeStateMachine` 在 `:1261`／`:1278`／`:1293` 接基类链。结论只能这样写：一条虚拟是否可达是这一条虚拟的事实，不能从「脚本挂在哪一类」推出。三个**值**拒绝（id `0`、已死 id、活的非 `AnimationNode`）因此只写 Kotlin 半：`GDVIRTUAL0RC` 零实参，答案写不出只发生在出口，故判据是「`container_fail` +1 且 `err_invalid_argument`／`err_invalid_method`／`dispatch_error`／`obj_gone` 增量全 0」，而 GDScript 侧没有写者可拦、null 子节点直接撞 `ERR_FAIL_COND(p_node.is_null())`（`:818`）把引擎 ERROR 打进一条要求 `error_lines=0` 的运行；`CValue.Instance` 对死 id 会计 `obj_gone`，所以类型测试必须在构造容器之前（`NodeAccess.kt:41-52` 对 id 0／死 id／错类一律答 false 而不抛不计数）。分析器门 `binding/script-tables.gradle.kts:6973-6983` 与参数族同构但两半理由相反：按参数触发是因为**引擎**从不把子表交给脚本（`get_child_nodes` 未被 `bind_method`，`_bind_methods` 里只有 `GDVIRTUAL_BIND`），按返回触发并要求恰是 `AnimationNode._get_child_nodes()` 无参，是因为四类不接链的覆盖会让挂在它们上面的脚本答出一个 hub 永远到不了的调用点。三条负例（`animation-node-children-as-argument`／`-on-blend-tree`／`-renamed`）＋一条 `CASE_ACCEPTED_ANIMATION_NODE_CHILDREN`（`TmpAcceptedAnimationNodeChildren(2 methods, 0 properties)`，与 P5-347a 的 `_get_parameter_list` 同写在同一类里同时成立）。
- 本轮同时更正 P5-347a **已提交但从未实跑**的两处断言：`_get_parameter_list` 每次重建被问两次（`:840`＋`:903`），故 `refused_*_ran` 的 `list` 应为 **2**、`container_fail` 增量应为 **2**（原写 1／1）；默认值与只读仍各是一生一次，所以那个 `asked_counts` 格的不对称（`def=4 ro=8 list=2`）本来就是这一事实的形状。所有 code-only 轮次的数字仍是**首次真跑要测的量**，不是测过的结果；已部署 dylib 早于本轮，此刻实跑 `animation_node_children_probe` 必然假红。
- `AnimationNode` 的参数四件（P5-347a 源码裁定，2026-11-17，本轮只写代码未实跑）由 `animation_node_virtuals_probe` 交给引擎自己的 hub 观测，而不是直接读脚本：脚本记录**恒为前缀**，因为 `AnimationNode::get_parameter_list`（`scene/animation/animation_tree.cpp:43-57`）在虚拟之后无条件追加 `current_length`／`current_position`／`current_delta`（`:54-56`）；默认值虚拟**看不见**四个名字，因为 `get_parameter_default_value` 在问脚本之前就把计时三件答成 `0.0`（`:61-63`）、把 `observer` 截成空 `Ref<AnimationNodeObserver>()`（`:64-66`），而只读虚拟对每个参数都问（`:73`）——`ros=` 长于 `defs=` 是这个先后次序的直接后果，不是脚本行为差异；只读接管**单向**（`:73` 的 `&& ret` 在引擎自己的 `:77-79` 之前，脚本报 `false` 不能把计时参数变可写）；写入门禁是 `is_inside_tree() && pair->second`（`AnimationTree::_set` `:1072-1074`，返回朴素 `false`，`Object::set` `core/object/object.cpp:198-269` 只经 `r_valid` 作答、不打印），所以只读语义只能以"树内拒／树外接受"的**成对**断言出现；`_has_filter()`（`:406-410`）无条件赋值，故"答 false"与"不答"在引擎状态上同一，false 孪生只是被观测类的模式而非第四个孪生，改名诱饵才承担"按名字路由"的证明；`AnimationNode::_validate_property`（`:449-453`）隐藏 `filter_enabled`／`filters` 的方式是把 `usage` 归零，而 `convert_property_list`（`property_info.cpp:77` 起）不过滤，因此可见性必须读 `usage != 0` 而不是读是否存在；hub 的键是 `base_path + name`（`:843`）且**每键只评估一次**默认与只读（`:845-850`）却逐条 push 路径（`:853`），这就是重名记录被拒的原因，也是脚本节点只能作为 `AnimationRootNode` 的子节点、路径前缀为 `parameters/custom/`（`scene/resources/animation.h:47`＋子节点名＋`/`，`:866`）的原因。
- 答案侧拒答与实参侧拒答是两个事实，账本必须分开（P5-347a）：`err_invalid_argument`／`dispatch_error` 只由 `invalidArgument()`（`binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt:2278-2287`，读**到场实参**失败）计，`err_invalid_method`／`dispatch_error` 只由 `invalidMethod()`（`KotlinScript.kt:1953-1956`，脚本没有这个方法）计；`GDVIRTUAL0RC(Array, _get_parameter_list)` 以零实参被调用（`animation_tree.cpp:46`），任何"答案写不出"的拒绝都发生在参数转换之后，故它只计 `container_fail` 并以 `GDEXTENSION_CALL_ERROR_INVALID_METHOD` 作答，判据相应写成"`container_fail` +1 且那三个桶增量为 0"。反过来说，若某格声称一次答案侧拒答动了 `err_invalid_argument`，那必是别处的一次实参失败被算到了这格头上。空列表**不是**这一族的拒答方式：`get_parameter_default_value`／`get_parameter_list` 把失败调用读成"脚本没命名任何参数"（`:46` 的分支不进、`:54-56` 照旧追加），把空列表当作答案会替脚本编造一次它没给过的回复；`AudioStream` 一族（`returnAudioStreamParameters`，`:1995-1999`）之所以能回吐空表，是因为它的读者把记录直接转成属性、没有"追加三项"这类二次动作。
- `_get_child_by_name` 的旧裁定（P5-342 写的"`AnimationNode::find_node_by_path` 在锁定的树里没有调用方，故无头不可驱动"）**不成立**，本轮按调用方逐处更正（P5-347a）：`AnimationNodeStateMachine` 未覆盖 `find_node_by_path`，`AnimationNodeStateMachinePlayback` 内部九处调用（`animation_node_state_machine.cpp:208`／`:412`／`:444`／`:467`／`:535`／`:543`／`:676`／`:1024`／`:1204`，其中 `:1204` 在 `_get_parent_state_machine`）都走基类实现（`animation_tree.cpp:461-471`，逐跳虚调用在 `:465`），其逐跳 `ret->get_child_by_name()` 一旦落在普通脚本节点上就命中虚拟（包装 `:455-459`，GDVIRTUAL `:457`）。同样有四个类**不接链**地覆盖 `get_child_by_name`（state_machine `:1666`、blend_tree `:1780`、bs1d `:57`、bs2d `:838`），故中段那个非遮蔽节点才是可驱动的格；另一处消费者 `AnimationTree::get_animation_node_by_path`（`animation_tree.h:542-556`）在 `#if TOOLS_ENABLED` 内，属编辑器专用。所以该行留在 `engine-calls-it` 桶、但调用方要写真实的 playback 链而非只写包装行，并且它**需要 `ProcessState`**：驱动路线是状态机根＋把脚本节点注册成一个 state＋`travel("stateA/stateB")`＋实帧，故**延后到 P5-347c**（P5-347b 交付的是更便宜的 `_get_child_nodes`）——**[已交付@P5-347c/d]**，路线与下面三条同。同一族的 `_get_caption` 由 `AnimationNode::get_caption`（`:272-276`，GDVIRTUAL `:274`）应答，其包装在树里只有一个调用方，`editor/animation/animation_blend_tree_editor_plugin.cpp:182`（编辑器标题），同样不在本轮范围。
- `AnimationNode._get_child_by_name` 的形状是**答案被当作下一个接收者**，不是答案被当作非空检查（P5-347c 源码裁定，2026-11-17 落码、2026-12-09 补格，本轮只写代码未实跑）：`GDVIRTUAL1RC(Ref<AnimationNode>, _get_child_by_name, StringName)`（`scene/animation/animation_tree.h:194`，绑定 `animation_tree.cpp:580`）只有 `AnimationNode::get_child_by_name`（`:455-459`）一个引擎体，而真正的判据来自 `AnimationNode::find_node_by_path`（`:461-471`）——`ret = this`（`:463`）、对**每一个**分量从 0 起 `ret = ret->get_child_by_name(split[i])`（`:465`）、`ret.is_null()` 便 `break`（`:466-468`）。于是三条事实决定所有格子的期望：一个节点只被问**跟在它后面**的那个分量（永不被问自己的名字）；答错对象会把后续整条链带走（`misroute` 格专证此点：请求 `Walk/other/leaf`，root 被问 `'other';'other'`，被误答到的对象被问 `'leaf'`——名字是请求在该层携带的，不是表键）；宿主若不接链，问序就不再等于路径序。`_positive` 期望 root 答**两次** `'branch'`（`:535` 全路径的 hop 2 ＋ `_start_children` `"Walk/branch"` 前缀的 `:412`）、被答到的子节点答**一次** `'leaf'`，因为 `:407` 的循环止于 `i < temp_path.size()`，不存在第三个前缀。
- 遮蔽**按虚方法**发生，四个类替换 `get_child_by_name` 且不接基类链（P5-347c）：`animation_blend_tree.cpp:1780-1782`→`get_node`、`animation_blend_space_1d.cpp:57-63`→`find_blend_point_by_name`（未知名回空 `Ref`）、`animation_blend_space_2d.cpp:838-843`、`animation_node_state_machine.cpp:1666-1668`→`get_node`；挂在这四类之下的脚本节点只被问**跟在它后面**的分量，所以 blend tree／blend space 三格各问**一次**而 `_positive` 问两次。两个宿主的 miss 会自己打引擎行（blend tree `get_node` 的 `ERR_FAIL_NULL_V` `:1570`、state machine `get_node` 的 `ERR_FAIL_COND_V_EDMSG` `:1375`），故每格命名的分量都必须真实存在，这也是 `error_lines=0` 的依据之一。blend space 必须是树里的**真状态**而非裸答案：它的 `blend_position`／`observer`／`closest`（`bs1d.cpp:37-42`、`bs2d.cpp:39-44`）才绑定 `_process` 用 `*parameter_ptrs_by_slot[SLOT_CLOSEST]` 读的实例槽（`animation_tree.h:383-388`，用在 `bs1d.cpp:456`／`bs2d.cpp:629`），槽没绑定是空指针而不是拒绝。1D 一个点走 `blend_points_used == 1` 快路（`bs1d.cpp:448-452`）⇒ `proc > 0`；2D 先 `_update_triangles`（`bs2d.cpp:490`，`< 3` 点即 `:497` 返回）再 `triangles.is_empty()` 返回（`:649-651`）⇒ 走到但**不被 blend**，`proc == 0` 是这一族唯一的不对称期望。
- 唯一让引擎**拒绝**而非仅落空的答案形状是"答案本身是状态机"（P5-347d 源码裁定，本轮只写代码未实跑）：`_start_children`（`animation_node_state_machine.cpp:412-417`）与 `_travel_children`（`:444-449`）都对请求的**逐段前缀**再走一次 `find_node_by_path`，前缀解出的机器若合法且非 GROUPED 便打一行弃掉整个请求——而**哪一条**先打由前缀决定、不由答案决定：`concatenated` 从 i = 1 起（`:409-411`），第一段前缀解出的是那个**脚本节点**本身，`Object::cast_to`（`core/object/ref_counted.h:147-150`）给出无效 `Ref`，`:414` 被跳过，于是打印来自下一行的播放查表（`:417` `ERR_FAIL_COND(playback.is_null())`／`:449` `ERR_FAIL_COND_V(…, false)`）；只有第二段前缀 `Walk/branch` 穿过答案才轮到 `:414` 的 `Root/Nested AnimationNodeStateMachine can't have path…`，而走到它需要第一段先活过自己的查表——即只有喂桩的那一格能打出 `:414`，且它的问序比 `:417` 那一格长一次。travel 臂另有两条早退要同时成立才会落到打印的分支：`_make_travel_path` 的 `current == travel` 在 `:559-560` 返回 `!p_is_allow_transition_to_self`，而 3 段路径在 `:790` 把该实参**强制为 false**使返回值为真，于是打印的是 `:793` 的 `_travel_children`；失败后 `:806` 的守卫两半都为假（`current` 已是 `temp_travel_request`，`reset_request_on_teleport` 在 `h:286`/`:717`/`:289` 都是 false），既不重设也不再多打一行。新场景 `animation_node_walk_host_probe` 三臂各一行、`error_lines=3`，四条宏文本按 `core/error/error_macros.h:429-434`／`:469-474`／`:623-628`／`:660-665` 逐字白名单，且都不是 `_ED` 变体（`RELEASE_ERROR_LINES` 与调试构建同数）。
- 本轮点名**不做**的三件事（P5-347d）：① 带桩的 travel——它活到 `:454-455`，把无效的 `anodesm.ptr()` 交给 `_start`，而 `_set_current` 第一件事就是 `p_state_machine->find_node_by_path(current)`（`:208`），空指针不是拒绝，故 travel 臂只在无桩下驱动；② `_set_current` 的 GROUPED 一致性块（`:232-255`）从这里不可达（`:208` 的 `Ref` 无效，`:209-213` 在 `_signal_state_change` 后返回），且六条全是 `_ED` 变体；③ `AnimationTree::get_animation_node_by_path`（`animation_tree.h:542-557`）在 `#if TOOLS_ENABLED` 内、只被 `editor/animation/animation_tree_editor_plugin.cpp` 调用，属编辑器专用。另有两条同轮的更正：`_get_parent_state_machine`（`:1204`）与 `_can_transition_to_next`（`:1024`）不进本轮（前者要 `:465-470` 的 `child_path` 环、即带桩 travel，后者要活的 `next_request`）；夹具一律 `AnimationRootNode.new()`＋`set_script`，因为 `State::node` 是 `Ref<AnimationRootNode>`（`animation_node_state_machine.h:125`）而 `add_node` 收 `Ref<AnimationNode>`（`:173`），裸 `AnimationNode` 会被存成空状态、让链条少一层。逐条行号复核、两套场景的问序/行数表与七项"须实测不可声称"见 `logs/development/animation-node-walk-hosts-p5-347d.txt`。
- 虚方法普查按名称保守推导可达性。报告列出同名所有者数和候选调用点。已复核的接收者调用点列入 API 清单，门禁对照锁定源码核对接收者声明、调用原文与清单引用。任意 C++ 接收者的类型仍需独立复核。详见 [API 清单](API_SURFACE.md)。
- 普查读 `#if` 必须带方向（P5-348b，2026-11-17，本轮只写代码；普查本身已实跑）：`#ifndef M` 说的是"M 不在就编进来"，`#ifdef M` 才是"要一份开了 M 的产物"。`parity/api_virtual_census.py` 过去取到指令种类却丢掉，只记条件文本，于是 `#ifndef DISABLE_DEPRECATED` 被写成 `#if DISABLE_DEPRECATED` 并把**活的**调用点降出产品桶。现在 `guard_clause()` 把种类折进文本（`!defined(M)`／`defined(M)`／`(else)`／`C (elif)`），guard 行号随证据记成 `guardAt`，`dev.py` 用**独立实现**的 `directive_clause()` 逐行重读并比对，指错行、算错方向、或整串都属默认开，都判红。判"每份产物都编进"只认**每一段都是默认关掉的宏的负测试**：名单上仅 `DISABLE_DEPRECATED`（`SConstruct:190` 的 `deprecated` 默认 `True`，`SConstruct:608-609` 仅在它关掉时定义该宏，故官方编辑器与两份导出模板都编进；`.github/workflows/linux_builds.yml:105-118` 的最小模板才传 `deprecated=no`），`DEBUG_ENABLED` 有意不入名单（`target=template_release` 是出货产物却没有它）。复算结果：产品桶 **563**、运行期编辑器标志 **2**、编辑器／模块／守卫内 **295**、绑定无调用方 **254**；764 个可触发名字里产品可达 **495**。取用判据不变——被误降的 6 条（`SkeletonModifier3D._process_modification`、`TextServerExtension._format_number`／`_parse_number`／`_percent_sign`、`XRInterfaceExtension._get_projection_for_view`／`_get_transform_for_view`）在锁定的官方 4.8-beta3 二进制里确实是活的，脚本覆写有人应答；但"编进每份产物"不等于"任何构建都存在"：`deprecated=no` 的自定义构建连绑定都没有（`scene/3d/skeleton_modifier_3d.cpp:172-174` 把 `GDVIRTUAL_BIND(_process_modification)` 整条包在 `#ifndef` 里），这种覆写在官方产物里能跑、在裁剪构建里静默失效，本仓库跟的是前者。
- `SkeletonModifier3D` 的四件交给 `Skeleton3D` 自己的通道，而不是交给测试（P5-349 源码裁定，2026-11-17，本轮只写代码未实跑）：`skeleton_3d.cpp:1239-1277` → :1257/:1271 → `skeleton_modifier_3d.cpp:126-132` → :134-143 是锁定树里这一族的**唯一**产品调用方，所以 `skeleton_modifier_probe` 全程不直接叫任何虚方法，只观察一次修改器通道。四个可分的事实：**delta 是累计的且每次通道都吞掉它**——`advance` 只加（:475），唯一的清零点在 `_process_modifiers` 末尾（:1275-1276）且在 `!active` 早退（cpp:127-129）之内，故两次 `advance(0.25)` 是一问带 `0.5`、下一问只带 `0.125`、失活期花掉的 delta 永不复现；**每帧至多一次通知**（:1020-1022）使"advance ＋ 驱动侧写骨架"仍只问一次；**父节点解析四态**（cpp:67-72）`(0,id)＋validate`／`(id1,id2)＋validate`／同骨架往返 `chg+0,val+1`／`(id,0)` **不** validate；**`_find_modifiers` 只走直接子节点**（:1229-1233），挂在骨架下 `Node3D` 里的修改器连 `_skeleton_changed` 都收不到（old 与 new 同时为 null），而 child 顺序就是问的顺序。
- 修改器写下的骨头在**自己那一帧内就被还原**（P5-349）：`BonePoseBackup`（`skeleton_3d.h:147-167`，连 `global_pose` 一起存）在通知把皮肤变换推给 RenderingServer 之后整份放回（`skeleton_3d.cpp:455-458`），所以 `get_bone_pose_position()` 不是"修改器改过骨头"的可观察量，`influence` 混合出来的值（:1267）只进 :440-452 的那条推送、任何通道都读不回来——这一条记为**边界**。脚本可见的签名是那对信号：`modification_processed`（cpp:131，答复与否都发）与只有骨头的写把 `UPDATE_FLAG_POSE` 立起来（:903-914 → `_make_dirty()` :1004-1008）才让通知越过 :381-385 的早退发出来的 `skeleton_updated`。三种引擎状态因此各有各自的配对：问了并写（1,1）、问了没写（1,0）、没人被问（1,0 且零问），最后两种只能靠夹具自己的计数器与账本分开。
- 降级名在出货构建里是**活路径**（P5-349）：`skeleton_modifier_3d.cpp:135` 的现代名被拒后落到 :138 的 `#ifndef DISABLE_DEPRECATED` 之内叫 `_process_modification`，而 `DISABLE_DEPRECATED` 只在 SCons 的 `deprecated` 关掉时才写（`SConstruct:190` 默认 True、定义在 :608-609）——即 P5-348b 修正的方向；答这个旧名拿不到 delta（`GDVIRTUAL0`），所以 :475 累计出来的东西对它是不可见的。
- 按名拒与按形拒是两个事实，引擎两边都不打印（P5-349）：`GDVIRTUAL_CALL` 在脚本语言实例上走 `make_virtuals.py` 的 `$SCRIPTCALL` 半段，即 `get_script_instance()->callp(name, …)`——**按 StringName 找**，故扩展函数指针半段（`if (_get_extension())`）在 `SkeletonModifier3D.new()` 这种引擎类对象上根本不参与。本绑定对缺失名字记 `table_miss` ＋ `miss_names[name]` ＋ `err_invalid_method` ＋ `dispatch_error`（`KotlinScript.kt:1914-1918` → :1953-1961），对**名字在、元数错**只记 `err_too_few`/`err_too_many` ＋ `dispatch_error`，且在任何实参读取器之前答复（:1907-1912 → `KotlinScriptMethods.kt:2320-2329`），`arg_reads` 因此不动。`_set_active`（`skeleton_modifier_3d.h:107`）是纯 C++ 虚函数、cpp:171-177 没给它 `GDVIRTUAL_BIND`，所以夹具为它声明的拼写在每次 `active` 切换下都不进——这是"谁叫这个名字"的负半。
- 本轮**不改生成器、不改绑定**（P5-349）：dump 里这四条都带 `is_virtual`，形参只有 `float` 与 `Skeleton3D`，object 形参由 `binding/script-tables.gradle.kts:823` 的 `classArg(%i, "Skeleton3D") { godot.api.Skeleton3D() }` 自动挂上；P5-347a/b 那两条表规则是**类型触发**的（返回值是本绑定自己的记录类型），这一族的返回全是 `Unit`，因此不触发，也就不需要新拼写。
- 字体元数据四十七件的形状是**先播种再问脚本**（P5-350 源码裁定，2026-12-09，本轮只写代码未实跑）：`servers/text/text_server_extension.cpp` 里每个 getter 都是四行——`int64_t ret = 400;`（`:567`，函数起 `:566`）、`GDVIRTUAL_CALL(_font_get_weight, p_font_rid, ret);`（`:568`）、`return ret;`（`:569`），返回槽先被硬编码默认值占住，脚本是被要求**覆盖**它。所以一次调用有三种可分结局：脚本写入值、拥有但从未写入时空答的值、以及名字根本不在脚本虚表时引擎留下的种子。七行的**种子不等于本夹具的空答**，正是这七行把「答了个空」与「没答」分开：`weight` 400（`:567`）、`stretch` 100（`:577`）、`face_count` 1（`:537`）、`keep_rounding_remainders` true（`:774`）、`oversampling` -1.0（`:834`）、`transform` 是单位阵而非零矩阵（`Transform2D ret;` `:814`）、`palette_count` 0（`:713`）对上本夹具恒答的 2；其余种子都与零重合（`antialiasing` `FONT_ANTIALIASING_NONE` `:603`、`hinting` `HINTING_NONE` `:754`、`subpixel_positioning` `SUBPIXEL_POSITIONING_DISABLED` `:764`、`fixed_size_scale_mode` `FIXED_SIZE_SCALE_DISABLE` `:673`、`style` 0 `:547`、`style_name` 空 `:557`、`spacing` 0 `:794`、`palette_custom_colors` 空 `:734`、`used_palette` 0 `:740`、`face_index` 0 `:531`），因此 25 个可写行**全部**写一遍才谈得上判定，抽样不行。`KotlinFontStateQuietTextServer` 是专门制造第三种结局的孪生：同样的生命周期、四个虚方法名字都不写，于是 29 行的种子列逐条变成观测值而非源码读数。
- 三种结局之外还有三条对照，都写在同一趟驱动里（P5-350）：句柄归主接口所有——RIDs 来自 `primary.create_font()`、只是**递给**脚本（`kotlin_offer_font`），故同一 RID 经 `primary` 读回就是原生对照，`TextServerAdvanced::_font_get_weight`在两条早退上都答 400、否则回 `fd->weight`（`modules/text_server_adv/text_server_adv.cpp:2454-2462`），`_font_get_stretch`同理 100（`:2476-2485`），`struct FontAdvanced` 的字段默认就是 `weight = 400; stretch = 100;`（`text_server_adv.h:314-315`）且 `keep_rounding_remainders = true`——脚本答 700/125/false 而原生仍 400/100/true 才叫「写入没漏进原生字体」；两只字体各自的表证明隔离而不是全局变量（`b` 在 `a` 写完 25 项后仍答空列）；未拥有的句柄走第三列。 setter 无返回值，所以「写进去了」只能由脚本自己的账本与计数器证明：账本是**有序**名字串（写条目带 `=` 后缀），期望等于驱动自己的调用序（读表→写表→读 `a`→读 `b`→读未拥有句柄），计数器读 `sets=25 gets=116`（29 行 × 4 趟全表读）。顺带核清一件此前无人审计过的事：`is_required` 在这份 dump 里标了 250 条虚方法中的 86 条（本批 47 个名字里含 4 条，静默孪生漏掉 47 条），而 `core/` 没有任何运行期读者——`core/extension/extension_api_dump.cpp:1035` 写标志、`core/doc_data.cpp:133` 渲染帮助、`core/core_constants.cpp:594` 只绑常量给脚本读，唯一的产生方是 GDScript 自己的 `abstract`（`modules/gdscript/gdscript_analyzer.cpp:6046`），唯一的读取方只拒绝对它发起 super 调用（`:3699-3701`）；**脚本 provider 漏写虚方法既不会被拒也不会打印**，这正是静默结局能成立的原因。（此句后半在 P5-352 被证否：漏写**不会**被拒、种子照旧返回，但若漏的是 `is_required` 名字，生成的调用在两次查找都落空后会走 `$REQCHECK` 打印一次 `ERR_PRINT`——`core/object/make_virtuals.py:101-104`、`:214-220`；本批 29 行里 `_font_set_fixed_size`／`_font_get_fixed_size`（`servers/text/text_server_extension.h:163-164`）与 `fixed_size_scale_mode` 一对（`:168-169`）正是这种，静默趟已改为跳过这四条，见 `parity/font-state-text-server/probe.gd` 的 quiet 块。）
- 本轮点名**不做**的与不动的东西（P5-350）：`_font_set_data_ptr` 的第二个形参在 dump 里就写着 `const uint8_t*`，`core/variant/native_ptr.h:68-74` 的 `struct GDExtensionPtr` 以 `operator Variant() const { return uint64_t(data); }` 把它变成一个地址，`:78-82` 映射为 `Variant::INT` + `PROPERTY_HINT_INT_IS_POINTER`（`PtrToArg<GDExtensionPtr<T>>::EncodeT` 是 `T *`，`:104-108`），而 `servers/text/text_server.cpp:227` 只 ClassDB 绑了 `font_set_data`、dump 的 `TextServer` 方法表里没有 `font_set_data_ptr`，脚本侧连调用方都不存在；同族另外四个指针成员是 `_shaped_text_get_carets`（形参 `CaretInfo*`）与`_shaped_text_get_glyphs`／`_shaped_text_sort_logical`／`_shaped_text_get_ellipsis_glyphs`（`GDExtensionPtr<const Glyph>` 在返回槽，`text_server_extension.h:545`／`:546`／`:565`／`:598`）——要写**穿过**引擎递来的指针是另一批能力问题，本绑定唯一一次遇到这个形状是刻意答 null（`binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt:642-655` 的 `_debug_get_stack_level_instance`）。全局 oversampling 一对也不做：`:1176-1178` 是 `return 1.0;`、`:1180-1182` 是 `// NOP`，虚方法只在 `:1175` 的 `#ifndef DISABLE_DEPRECATED` 里于 `:253-254` 绑定，census 早已把这两条记为该类的**仅有**的 `bound-not-called`（250 条里 248 条 `engine-calls-it`）；`_font_set_data` 有写无读，保持每行双向就不收。本轮不改生成器、不改绑定、不重写 census JSON：**但** census 的记账本身已陈旧——用脚本自己的 `probe_spellings()`（`parity/api_virtual_census.py:397-426`，扫 `PROBE_SOURCES` `:75`）就地重扫工作树，该类 JSON 记为未覆写的 195 条里有 **55** 条其实已被盘上夹具回答（本批 47 条，加 `_shaped_get_run_direction`／`_shaped_get_run_font_size` 与 `kotlin_text_layout_policy.kt` 的六条方向／朝向名，都写在最后一次 `--write`（`b355256e6`）之后），故该类**真实**未覆写是 **140**（47 条 `_font_*`＋93 条非 `_font_*`，其中 70 条 `_shaped*`）；整份 census 同法为 563 条 `engine-calls-it`、JSON 记 261 未覆写、73 条陈旧、**188** 条真实未覆写。29 行只经既有的 `TextServerManager.add_interface` 路线与已生成的 `value class` 枚举拼写。**只写代码、未构建未实跑**，验收列不变；两个夹具与其镜像逐字节相同。`--check-only` 两轮共抓出四处缺陷（4.8 已移除六个 `float` 的 `Transform2D` 构造器、`var dropped :=` 与 `var discriminating :=` 结尾是 `Variant ==` 推不出类型），另三处不在语法层、是按夹具的 `asked.add` 站点重算账本时发现的：palette 两行带 `host_set` 而没有 `set` 键，`_writable`／`_tokens`／静默孪生的写循环却按下标取它（字典缺键是运行期错误，解析器看不见）；七次判别读本可以直接复用第一趟的答案，多出来的调用会把 7 个 token 与 7 个 `gets` 挤进要被比对的窗口；`restored` 拿剥掉前缀的账本去比字面 `"asked="` 永远不可能相等。四处与三处都已修，行表／判定行／十项须实测见 `logs/development/text-server-font-state-p5-350.txt`。
- 形状化文本缓冲十九件的形状是**问参数，不问种子**（P5-351 源码裁定，2026-12-09，本轮只写代码未实跑）：`servers/text/text_server_extension.cpp:1211-1329` 与 `:1425-1437` 这一段的种子**全是该类型自己的零**——`RID ret;`（`:1426` substr、`:1432` get_parent）、`bool ret = false;`（`:1308` add_string、`:1314` add_object、`:1320` resize_object）、`String ret;`（`:1262`）、`int64_t ret = 0`（`:1272` ellipsis、`:1302` spacing）、`bool ret = false`（`:1282`／`:1292`），于是 P5-350 靠种子拿到的那一列在这里不存在：名字没写进虚表的答复，与写了却没答的答复，一模一样。可分的证据换成三样：**创建参数**——`GDVIRTUAL_CALL(_create_shaped_text, p_direction, p_orientation, ret)`（`:1213`）是全类唯一带实参的构造式调用，夹具只存不答，故 `kotlin_created` 读出 `dir=2 ori=1` 而 `shaped_text_get_direction` 仍回 `:1232` 的 `DIRECTION_AUTO`、`_get_inferred_direction` 仍回 `:1238` 的 `DIRECTION_LTR`，同一句柄同一种枚举给出两个不同种子值，就把"脚本收到了参数"与"脚本回显收到的东西"分开；**三个 bool 推送**——`kotlin_expect` 先武装，夹具只对**逐字段相等**的元组答 true，add_string 六个实参与 add_object 五个各扰动一次，两条半都断（该真的真、该假的假），第三列是把**正确**元组推给一个未拥有的句柄，它必须因行缺失而假；默认值轮再把武装改成 `servers/text/text_server.cpp:450-452` 拼的那套（`INLINE_ALIGNMENT_CENTER`、长度 1、baseline 0.0；`DEFVAL(Dictionary())`／`DEFVAL("")`／`DEFVAL(Variant())`），短参调用只有在默认值以**其本身**抵达时才真；**账本与计数器**——十九条里七条是 void（`:1218`、`:1254`、`:1258`、`:1268`、`:1278`、`:1288`、`:1298`），写过的唯一见证是脚本自己记的有序 token 串，且期望串由 `_ask`／`_tell` **随调用生成**而非手抄，计数器 `sets=10 gets=43` 同样由驱动自己累加后与 `kotlin_state()` 对账。
- P5-351 点名**不做**的与本轮实测到的账（同上）：六条方向／朝向虚方法归 `binding/src/scripts/kotlin/kotlin_text_layout_policy.kt`（`b82faa5ac`，晚于最后一次 census `--write` `b355256e6`），`_shaped_text_has_object`（`:1327`）归 `kotlin_locale_text_server.kt:40`，本批不重复认领；四条穿过地址的成员留待指针裁定——`shaped_text_get_glyphs` `:1473`、`shaped_text_sort_logical` `:1479`、`shaped_text_get_ellipsis_glyphs` `:1533` 的返回槽都是 `GDExtensionPtr<const Glyph>`（`:1474`／`:1480`／`:1534`），而 `shaped_text_get_carets` 是另一种形状：`CaretInfo ret;` 后把 `&ret` 递进 `GDVIRTUAL_CALL`（`:1618-1619`）。census 用脚本自己的拼写扫描（`parity/api_virtual_census.py:75` 的 `PROBE_SOURCES`）就地重算：该类 250 条虚方法里 248 条 `engine-calls-it`，JSON 记 195 条未覆写，盘上夹具已回答 **74** 条（上一批量得 55，差额正是本批 19 条），**真实**未覆写由 140 降到 **121**（47 条 `_font_*`＋51 条 `_shaped*`／`_create_shaped*`＋23 条其他）；整份 census 同法为 563 条 `engine-calls-it`、JSON 记 261、真实未覆写由 188 降到 **169**（去重 165 个名字）。本轮仍不改生成器、不改绑定、不重写 census JSON。**只写代码、未构建未实跑**，验收列不变；夹具与镜像逐字节相同，406 对 `.kt` 全表 `cmp` 零不一致。`--check-only` 两轮 rc=0，另按账本重算抓出五处非语法缺陷并已全部改掉：驱动把 `shaped_text_substr` 当"未声明的种子"取样，可本夹具恰恰声明了它，那一调用会吞掉一只预备句柄并计成一次切片；默认值轮只重武装了 object 尾巴，四参 add_string 会拿 `"zh_CN"`／`7`／非空 features 去比 ClassDB 默认而永远不为真；object 行断言写成 `"Vector2(24, 12),12,2,2.5"`，既不是夹具实际存的元组也不是存活的长度，改为夹具存两个分量、期望 `24.0,12.0,2,1,2.5`；`buffers` 预测 `handles.size()-1+2`＝6，可被拒的第四次创建根本不建行，改为由它要校验的同一组计数器导出（3+1+1＝5）；另有一处遗留的空 `_expect_text()` 和一条仍在描述已删种子检查的 `_check` 文案。判定行、行表与十一项须实测见 `logs/development/shaped-text-buffer-text-server-p5-351.txt`。
- 形状化 run／span 十五件的形状是**种子在这里才是证据**（P5-352 源码裁定，2026-12-09，本轮只写代码未实跑）：`servers/text/text_server_extension.cpp:1337-1423` 是十四条 `(RID, int64)` 读加一条 `void` 写。与 P5-351 相反，这里四条返回裸 `Variant` 的成员**播种并不一致**——`Variant ret = false;`（`:1362` `_shaped_get_span_object`）对上 `Variant ret;`（`:1344`、`:1350`、`:1420`）——而只有什么都不声明的 provider 才看得见这一列，因为应答夹具无论答什么都会替换种子。另有两条种子出现在**应答**夹具上：本批刻意不声明 `_shaped_get_run_font_size`（`:1401`，`int ret = 0`）与 `_shaped_get_run_direction`（`:1413`，`DIRECTION_LTR`），它们归 `kotlin_text_run_width.kt`，而本句柄武装的是 size 42，于是 `0` 与 `1` 只可能是引擎自己的槽；账本里没有这两条 token，才是"脚本从没被问"而非"脚本答了零"的见证。两条 `Vector2i` 返回（`:1383`、`:1389`）带着同一问题的静默版：`Variant::operator Vector2i()` 遇到类型不是 VECTOR2I 的 Variant 直接 `return Vector2i();`（`core/variant/variant.cpp:1795-1810`），**不打印任何东西**，所以错类型的返回看起来与引擎种子完全相同——武装行因此必须两个分量都非零、且六个位置互不相同（(3,7)/(8,5)/(12,1) 与 (1,4)/(5,6)/(7,9)）。
- 这批的名字按**签名哈希**是塌缩的：十五条成员在 dump 里只有八个不同哈希——四条 `Variant` 读共用 `4069510997`，`Vector2i` 一对共用 `4069534484`，两条 count 共用 `2198884583`，三条 `String` 读共用 `1464764419`——而生成的调用方是按 `StringName` 分派的（`core/object/make_virtuals.py:20` 构造、`:5` 使用），参数也是逐个包成 `Variant vargs[N]`（`:127`、`:150`、`:159`）、返回走 `VariantCaster<m_ret>::cast(ret)`（`:174`）。所以同名族的行**跨名字也要取值不同**：`span_text` 答 `"span-一 Kotlin 形状"` 而 `run_text` 在同一句柄同一索引答 `"Kotlin 形状"`，两条 count 答 2 与 3；初稿曾让这两族共用同一串字面量，那正是一个按哈希建表的实现能蒙过去的地方（P5-352 自评缺陷之二）。写侧 `_shaped_set_span_update_font`（`:1367`，`typedarray::RID`＋`Dictionary`＋`void`）用真值表：一次接受写下 `update:1`＝`"2|43|dlig+liga"`，字体表／尺寸／特性字典各扰动一次都得假且**不能覆盖**那一行，被拒的 index 0 自己的行必须缺席（这是索引参数从写侧的同一断言），未拥有句柄走 refused；再重武装一次、只用四个实参调用，于是 `servers/text/text_server.cpp:461` 的 `DEFVAL(Dictionary())` 必须以**空字典**抵达才可能被接受。
- `is_required` 不是装载规则，但它是**调用期错误**（P5-352 的新发现，同时更正 P5-350 记下的说法）：`text_server_extension.h:496-501` 给五条 span 读与 `_shaped_set_span_update_font` 带 `_REQUIRED` 后缀，`:512-520` 的九条 run 读都不带；生成的 `_gdvirtual_X_call` 在脚本查找（`make_virtuals.py:1-10`，只有 `CALL_OK` 才提前返回）与扩展查找（`:22-37`）都落空之后执行 `$REQCHECK`（`:101-104`），后者经 `_gdvirtual_print_required_error`（`:214-220`）打一条 `ERR_PRINT`，**每个虚方法一次、每进程一次**（守卫是函数内 `static bool`）。返回值契约不变（种子照旧），但"静默孪生是免费的"不成立。两处后果：P5-350 的静默趟会打四条（`_font_set_fixed_size`／`_font_get_fixed_size` `:163-164` 与 `fixed_size_scale_mode` 一对 `:168-169`），该批的门禁把任何诊断都判失败，故那两行现在标 `"required": true` 并在两个静默循环里跳过——它们的 `seed` 与夹具空答同为 0，本来就不是种子对答案例；本批只留**一条** required 名字（`_shaped_get_span_object`，因为 `:1362` 的 `false` 是全块唯一与夹具空答不同的种子），`:1344`／`:1350` 两条与 `:1420` 重复故不静默读。门禁因此要求"恰好一条含 `_shaped_get_span_object must be overridden before calling` 的诊断、其余为零"——多一条说明 `static bool` 不是每虚方法一份，零条而 `quiet_seeds` 仍真说明绑定对未声明名字回了 `CALL_OK`，两种都是失败。这条规则对整条路线图有效：dump 里 40 个类带 `is_required`（`PhysicsServer3DExtension` 196、`PhysicsServer2DExtension` 138、本类 86、`ScriptLanguageExtension` 55、`PhysicsDirectBodyState3DExtension` 50），任何名字负向夹具都得要么不碰它们，要么把行数算进契约。
- census 用脚本自己的拼写扫描就地重算（`parity/api_virtual_census.py:75`，JSON 的 `members` 按 `class`／`method`／`bucket == "engine-calls-it"`／`overriddenInAProbe` 取）：该类 248 条 `engine-calls-it`、JSON 记 195 未覆写、盘上已答 **87** 条（上一批量 74，差额正是本批 13 条），真实未覆写 **121 → 108**（47 条 `_font_*`＋38 条 `_shaped*`／`_create_shaped*`＋23 条其他）；整份 census 同法 563 条、261 未覆写、105 条陈旧，真实未覆写 **169 → 156** 行、去重 **165 → 152** 个名字（这 13 个名字不改属于别的类，故行数与名字数同降）。本轮仍不改生成器、不改绑定、不重写 census JSON，也仍不实跑：**只写代码**，验收列不变；两个夹具与镜像逐字节相同，408 对 `.kt` 全表 `cmp` 零不一致。`--check-only` 四轮（前两轮抓出 GDScript 不支持的相邻字符串续行与 `var sized :=` 推不出类型两处解析错），另按账本重算抓出五处非语法缺陷：四条 `Variant` 里两条本可跳过却会白付诊断、`span_text`／`run_text` 值塌缩、`buffers` 预测 4 实为 3、`%s` 打 RID 与夹具 `.id` 拼写不符、以及参数名 `object`／私有助手名 `listOf` 两处 Kotlin 侧硬伤。判定行、行表与八项须实测见 `logs/development/shaped-run-span-text-server-p5-352.txt`。
- 分析器门的返回形状之三（P5-347a）：`AnimationNodeParameters` 与 `CodeCompletionOptions`／`SyntaxHighlighting` 一样是**本绑定自己的类型名**（锁定的 4.8-beta3 dump 里出现 0 次，引擎拼的是 `Array` 里六个键的 `Dictionary`，`property_info.cpp:50-72`），所以 gate 不能按名字触发——`_get_parameter_list` 这个名字被两个引擎类共用且两个读者的键集合不同（`AnimationNode` 六键；`AudioStream` 另要 `default_value`，`scene/resources/audio/audio_stream.cpp:319-326`），名字钉不住任何东西。规则因此按**类型**触发并分成两半：把它当参数即拒（`binding/script-tables.gradle.kts:6929-6930`，因为该类型只挂返回写入器、没有任何实参读取器）；把它当返回值则必须恰是 `AnimationNode._get_parameter_list()`、无参、非 `@Signal`／`@Rpc`（`:6933-6937`）。这与 P5-346b 的"改名但保留形状可以接受"是**相反**的取舍，理由是这一个类型没有可携带形状的参数可改名：改名保留形状等于让一个不存在的调用点声称自己存在。三条负例（`animation-node-parameters-as-argument`／`-on-audio-stream`／`-renamed`，各 `refusal_lines=1`）与一条 `CASE_ACCEPTED_ANIMATION_NODE_PARAMETERS`（登记 `TmpAcceptedAnimationNode(4 methods, 0 properties)`，并与 P5-346a 的 `AudioStream` 拼写在同一次生成里同时成立）。
- 分析器门的返回形状（P5-345）：`SyntaxHighlighting` 是**本绑定自己的类型名**——锁定的 4.8-beta3 dump 里该串出现 0 次，引擎拼的是 `Dictionary`（`scene/resources/syntax_highlighter.h:52` 的 `GDVIRTUAL1RC(Dictionary, _get_line_syntax_highlighting, int)`）。此前只有 `@Tool EditorSyntaxHighlighter` 的返回值被接受；本批按引擎事实把接受面扩到运行期 `SyntaxHighlighter._get_line_syntax_highlighting(line: Long)`（`binding/script-tables.gradle.kts:6821-6833`），并配成对的负例与正例：`syntax-highlighting-runtime-name` 证明**换名即拒**（`@Tool` 是编辑器类自己的要求，不是这个值的属性），`CASE_ACCEPTED_HIGHLIGHTER` 证明按名接受。参数位仍由 `:5833-5841` 拒绝，`@Export` 由该类型的 `exportable = false`（`:375`）在更早一步拒绝。本批不动 API 生成器，覆盖面 `manifest` 逐字不变。
- 无头编辑器验收覆盖真实编辑器对象与调用路径。系统窗口、输入权限、GPU 和远端 CI 按各自环境留证。验收期间保持无头，除非另有授权与独立测试环境。

有本地写入授权时，原生 Git 面板可撤销单个子模块指针的暂存。更新只作用于顶层仓库的精确索引项。[实际面板验收](../logs/development/beta3-gitlink-unstage/README.md)

启动器的 `--editor-compilation` 可显式选择 Gradle macOS 编译目标。模型在 Gradle 配置完成后读取该目标，并纳入关联源码集。

Gradle 源码根清单在根数量或清单字节超限时标记不完整。补全保留可解析候选并附带降级提示，悬停和跳转拒绝使用不完整模型。已授权外部源码根超过接纳上限时采用相同规则。

Gradle KLIB 依赖模型记录二进制附件覆盖是否完整。超过附件数或无法纳入所需二进制时，宿主保留可用补全并附上覆盖标记，精确跳转和悬停须使用完整模型。

参与跳转或悬停的已发布 Gradle KLIB 模型随分析结果附上摘要。编辑器应用结果前重新核对同一模型，拒绝刷新后过期的坐标。显式 super(...) 委托须由 FIR 解析唯一构造器，再核对 Native IR 的完整调用范围或所属构造器范围。

Gradle 离线发布的 KLIB 依赖清单记录选中的编译和源码根清单的 SHA-256。清单不一致时，编辑器会拒绝精确定位，补全可以保留独立可用的候选并提示索引不完整。源码根和依赖状态均随分析结果附上摘要。索引和授权外部根使用同一份根列表，编辑器应用跳转或悬停前复核，防止新增源码根后使用旧重载。

### beta3 网格与构建配置回调

`PrimitiveMeshArrays` 用于 `PrimitiveMesh._create_mesh_array()`，包含三角形顶点及可选打包法线、UV 和索引。拒绝失配通道、非三角形数量及越界索引。项目 Build Profile 实际扫描可使用资源加载器返回的类名和导入器返回的构建依赖。体纹理和分层纹理公开数据入口保留图像引用、图层范围及具体类型。枚举和位标志键可配只含布尔或可空布尔的行，复用精确整数键、分离副本及类型拒绝。

### beta3 的编辑器文件操作

资源改名通过 FileSystem dock 的原生路径调用加载器的依赖重写。统一 LF 或 CRLF 的手工合并须按核对过的换行风格写回。混合或裸 CR 使用显式精确文本写入，面板可逆表示反斜杠和回车。

### GLB 节点额外数据与嵌套整数边界

GLB 节点 extras 在 Kotlin 回调中暂存并仅在成功时整次提交。嵌套 Int64 字典方法按两级确定类型复制。

### 编辑器条件断点与子模块工作树

调试器只在 Kotlin IR 原有条件求值点插入命中，按作者源码位置报告。父 Git 工作树切换以非递归方式采纳已精确对齐的干净子模块，保留子仓命名分支、引用和索引。

本地 Git 裸仓支持精确授权的规范绝对路径。分支传输及子模块检出与更新使用等价的规范文件 URI。

受控 Git 子模块操作允许名称按目录分级。各级管理目录必须位于父仓规范路径，拒绝符号链接、已有其他仓库和相互重叠的名称。 使用编辑器原生适配器的 `update_attached_local_submodule(path)` 可将干净子仓分离检出到父索引指定的后继提交。若对象尚未在本地，同一操作可从显式授权的本机裸仓获取该精确提交。获取后复核父索引、子仓管理目录、原分支和工作区。原命名分支、配置和 FETCH_HEAD 保持。子仓已对齐时保留当前检出形态。适用于父仓管理及经核对的旧式内嵌管理目录。 显式嵌套路径沿每一级已声明 Gitlink 解析，要求祖先实际 HEAD、父索引和父 HEAD 指向同一提交。操作验证叶子管理目录并只更新选定叶子，其他子仓和索引保留。

命名 Git 分支远端也接受从父仓工作路径推导的规范相对地址。显式授权仍绑定到唯一真实裸仓。

编辑器可用附带库源码验证闭合泛型与函数类型别名。自定义中缀续行的断点位于左操作数后、右操作数求值前。UInt32 行字典在 Godot 有符号 INT 载体上验证 0 到 4294967295。

大型项目的普通函数导航可验证带反引号的类型实参。属性和索引赋值的续行调试保留接收者、索引、值与写入顺序。2D 形状悬停通过 SubViewport 的物理拾取验证。

经证明的不可变可空局部接收者支持安全调用导航。解构续行调试保留注释和实际分量顺序。Short 与 UShort 行字典在 Variant INT 中按声明范围验证。Git 子模块的规范相对授权地址固定解析至父项目授权的裸仓。

经证明的 Kotlin 函数参数支持普通及安全调用导航。多行复合条件的调试保留短路和循环尾局部值。Byte 与 UByte 行字典按各自范围验证。GraphEdit 核对两端口热区及悬停接受和拒绝。

直接类型判断分支支持可证明的精确导航。循环尾部调试仅报告确定已初始化的局部值。声明 Int 行字典键按有符号 32 位范围验证。GraphEdit 热区及悬停对照共用同一个驱动。

经证明的否定类型判断早退支持精确跳转。内联 lambda 入口锚点观察已经求值的前置实参。UInt32 行键使用精确正整数范围。GraphNode 端口绘制的验证区分回调命中、隐藏和重绘。

可信接收者支持否定类型分支和明确终止的守卫导航。可空内联调试仅通过可证明的编译器短路结构保留调用方局部值。Short 和 UShort 行键按声明宽度精确转换。

导航交付前重新核对授权源码文件，避免新增重载后打开过期结果。命名实参重排仅对可证明的编译器临时变量保留实时局部值。

精确补全发布前核对源码范围，接收端也核对同一摘要。when 主语局部值限于已初始化的分支作用域。关联工作树分支切换使用已核验的管理目录与实路径，并保留普通工作树写入门禁。 macOS 原生不同树检出、快进和合并在写入前核对目标树的文件及目录拼写，拒绝归一化和大小写折叠后相互等价的路径。单一目标的改名保留 Git 自己的非强制检出保护。

完整枚举的普通补全范围在显示和热缓存使用前异步校验。编辑器文件系统与脚本身份变化会使旧悬停失效。Byte／UByte 行字典以有界整数转换。关联工作树可按精确授权暂存、取消暂存和恢复指定普通文件。

导航和补全的回执覆盖核验时的已选源码附件，已读坏附件也消耗总预算。源码和库声明的异步导航在第二次回执复查附件身份，附件可为原先落到项目源码的调用提供更精确的重载。最终采样与编辑器消费之间仍可能发生外部写入。有限 Double 数组行按 Array 存储，可空单元保留 NIL。需要保留原始浮点位型时使用引擎二进制 .res，文本 .tres 会归一化部分值。TileMapLayer 同步回调中的 TileData 仅在引擎提供的生命周期内借用。

macOS 附加库源码预览在原工作截止前再异步校验读取身份。标准库同步 repeat、Result 分支和 Iterable.forEach 调试记录每次真实调用时的局部值。Float32 行在有限范围按 Float32 舍入，溢出或非零变零整次拒绝。Int32 行精确保留有符号 32 位值和可空单元，越界和错误类型整次拒绝。Git 编辑器的 `restore_local_submodule` 在有明确写入、切换和丢弃授权时，将干净的分离检出恢复到已在本地的祖先。原提交须仍由本地分支或标签保留。

Kotlin 导航和悬停交付前复查项目与授权工作区的源码闭包。关联工作树原生面板可在授权下向独占本地分支提交普通暂存文件。[统一验收](../logs/development/beta3-p0-source-delivery-linked-commit-small-preview/README.md)

编译时同文件和跨文件坐标只在当前源码与作者源码摘要匹配时可直接使用。完整授权源码根支持参数、可调用引用及已填写实参的显式导入函数补全。脚本方法和导出属性支持有界 List<List<Vector2>>，跨边界使用 Array[PackedVector2Array]。关联工作树的真实 Git 面板可用现有精确授权暂存跟踪文件删除和精确授权的新增，撤回仅更新索引。[统一验收](../logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)

`EditorExportPlatformExtension._get_export_options` 可使用 `ExportPresetOptions` 声明布尔和文本选项。预设的显隐与警告由实际引擎调用。关联工作树在现有精确授权下可从原生面板与规范本地裸仓 Push、Fetch 及同树快进 Pull。[统一验收](../logs/development/beta3-p0-linked-push-export-options/README.md)

`Map<ULong, List<ULong>>` 以 Variant INT 的有符号 64 位承载键和值的位模式。无符号十进制 Inspector 精确往返、拒绝错型与重复键。官方 C# 数据对照覆盖相同类型化外层字典的动态方法和持久化。[统一验收](../logs/development/beta3-p0-unsigned-key-rows/README.md)

源码导航可在已解析 Kotlin 类型、构造器和伴生对象访问中定位限定类名及明确的导入别名。同步标准库 `Iterable.map` 和 `Map.map` 有作者结果表达式断点。glTF 支持实际引擎调用的类型化 NodePath 部分路径和自定义动画映射。[统一验收](../logs/development/beta3-p0-qualified-map-gltf/README.md)

命名实参形参导航、Iterable.mapIndexed 作者断点、glTF CPU 图像导出与关联工作树 HTTPS 接收均经官方 beta3 无头验收。[统一验收](../logs/development/beta3-p0-labels-indexed-gltf-linked/README.md)

官方 beta3 追加验收 CodeEdit 注解跳转、Iterable 筛选谓词断点、glTF 类型化二进制缓冲区、游戏 Control 提示框及非回环 IPv6 SOCKS。 [统一验收](../logs/development/beta3-p0-annotation-filters-workflows/README.md)

官方 beta3 补验注解名补全、集合谓词作者断点、glTF 场景节点和关联工作树 SSH。 [统一验收](../logs/development/beta3-p0-collection-prefix-workflows/README.md)

在四个独立且有未变更跟踪文件可核验的父目录中，Godot 项目工具支持恢复缺失子树和正反向交换普通文件。总量上限为 96，每父目录上限为 32。无头实测保留 Git 状态与交换文件的原 inode，迟到占位、父目录替换、缺少见证和超限均拒绝。 [无头实跑](../logs/development/beta3-p0-submodule-four-parent-ordinary-96/manifest.json)

关联工作树的 Git daemon 接收要求同时配置现有的精确授权 URL `GODOT_KOTLIN_VCS_GIT_REMOTE_URL` 和经可信渠道独立核对的完整 commit OID `GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT`。端点必须带显式端口，地址可为规定的数值回环、规范非回环 IPv4、规范的 IPv6 全局单播或唯一本地地址，或带明确接口标识的链路本地 IPv6。此协议的提交信任来自独立核对的 OID。适配器校验下载对象，Fetch 只更新跟踪引用，Pull 只允许同树快进，Push 保持关闭。

官方 beta3 补验 Kotlin 导入定位、集合 any／all／none 作者断点、glTF 节点注入和关联工作树的固定提交 Git daemon 接收。 [统一验收](../logs/development/beta3-p0-quantifiers-import-workflows/README.md)

官方 beta3 补验 Kotlin 类型导入导航、标准库集合查找作者断点、自定义 Inspector 属性行，以及关联工作树 Add Remote。 [统一验收](../logs/development/beta3-p0-classifier-search-inspector-git/README.md)

官方 beta3 补验对象与枚举导入定位、集合可空转换断点和场景内部导入选项。关联工作树恢复工具支持经验证的读取与保留文件副本导出。 [统一验收](../logs/development/beta3-p0-member-import-nullable-scene-recovery/README.md)

官方 beta3 补验可证明源码坐标的 Kotlin/Native 附件补全、标号 return 局部值与单步、全宽可空 ULong 行。关联工作树支持显式单文件异树快进和原 inode 恢复。 [统一验收](../logs/development/beta3-p0-attachment-return-ulong-pull/README.md)

官方 beta3 补验 Analysis API 实例导航、集合折叠调试、播放器和动画导入选项。关联工作树命令支持已授权的未发布单文件事务回滚及续跑。 [统一验收](../logs/development/beta3-p0-receiver-fold-animation-rollback/README.md)

官方 beta3 补验 Analysis API 源码构造器、集合归约和原生插件导出选项。已结算的关联工作树日志可保留原 inode 进入历史并让出写入槽。 [统一验收](../logs/development/beta3-p0-constructors-reduce-export-history/README.md)

官方 beta3 补验 Analysis API 显式扩展函数导航、集合关联和分组远程调试、EditorExportPlugin 的有限预设覆盖及引用已发布的单文件 Pull 显式收尾。 [统一验收](../logs/development/beta3-p0-extensions-association-export-finalize/README.md)

导出自定义回调保留完整 UInt64 哈希。官方 beta3 Kotlin 与 .NET 导出均复用同一哈希的缓存，并为低 32 位相同而高位不同的哈希选择不同缓存。PCK 内的资源和场景与当前配置一致，原始资源保持不变，实例与持有引用均释放。 [双引擎导出实跑](../logs/development/beta3-p0-round219-export-hash-uint64/manifest.json)

可视化着色器新增节点时，`VisualShaderNodeCustom._get_property_default_index` 按原生 Int32 校验。超宽整数使用默认选项 0。官方 beta3 无头编辑器验证合法选项、双向越界、保存回读、两项原有着色器回归及 22 个实例释放。 [无头实跑](../logs/development/beta3-p0-round222-visual-shader-default-index/manifest.json)

`AnimationNode._get_parameter_list` 拒绝与 `current_length`、`current_position` 或 `current_delta` 冲突的回调结果。官方 beta3 的实际 AnimationTree 中，三个内置计时属性各保留一个只读 Float 描述。原 `gain`、`observer`、普通重复项拒绝和子节点清理均通过。 [无头实跑](../logs/development/beta3-p0-round229-animation-timing-parameters/manifest.json)

翻译定制回调先对返回行建立快照，再拒绝会产生第二个 POT 表头的无上下文空消息。官方 beta3 的 Generate POT 实测，畸形结果整次拒绝并保留原始条目；带上下文的空消息和主动清空仍按原意处理。六份生成文件通过 `msgfmt`，六个插件实例全部释放。 [无头实跑](../logs/development/beta3-p0-round226-translation-row-guard/manifest.json)

自定义 `CameraFeed._set_format` 可接收 `CameraFeedFormatParameters`，将文本、数值、布尔、空值及有界嵌套容器作为脱离引擎引用的参数快照。官方 beta3 标准版和 .NET 版通过合成相机的实际 `set_format` 验证参数应用与注册释放。Kotlin 在用户回调前整次拒绝七类无效参数。实体摄像头与 GPU 继续待验。 [双引擎实跑](../logs/development/beta3-p0-round223-camera-format-parameters/manifest.json)

两个 TextServer 字形排版入口接受数值 OpenType 标签和文本名称，保留原有字典接口。官方 beta3 标准版和 .NET 版使用引擎内置回退字体，更新连字后均从 12 个字形变为 8 个。非法范围或含 NUL 的名称整次拒绝，原排版、元数据及 RID 释放通过。 [双引擎实跑](../logs/development/beta3-p0-round228-text-span-features/manifest.json)

Font.findVariationWithCoordinates 支持数字 OpenType 轴标签和文本轴名。官方 beta3 标准版与 .NET 版实跑确认等价轴值及钳位值复用缓存、不同轴值及间距产生相应 RID，清空字体缓存后所有借用 RID 均失效。非法轴标签、名称或浮点值整次拒绝，原缓存保持不变。 [实跑证据](../logs/development/beta3-p0-font-variation-lookup/manifest.json)

TriangleMesh 的 intersectRaySnapshot 和 intersectSegmentSnapshot 返回包含交点、法线及面编号的独立快照，未命中或输入无效时返回 null。官方 beta3 Kotlin 与 C# 在真实 BVH 上命中两个不同的面，并验证重建、释放后快照保留及原字典入口。 [实跑证据](../logs/development/beta3-p0-triangle-mesh-hits/manifest.json)

资源列表支持 Int 和 Long 键。Int 键在真实 Inspector 中通过上下界、网格替换和撤销重做。Long 键保留完整 64 位精度，沿用仅存储策略。官方 beta3 Kotlin 与 C# 验证 MeshLibrary／GridMap 应用、文本和二进制资源重载、快照与释放，Kotlin 对错型整次拒绝。 [实跑证据](../logs/development/beta3-p0-indexed-resource-rows/manifest.json)

MeshLibrary 的网格、导航网格及预览资源可原位替换或清空。官方 beta3 Kotlin 与 C# 验证 GridMap 确实移除几何，既有格子及兄弟资源保留，文本和二进制重载保持空槽，被替换及清空资源的引用均释放。Kotlin 越界项目编号整次拒绝。 [实跑证据](../logs/development/beta3-p0-meshlibrary-null-slots/manifest.json)

MeshLibrary.replaceItemShapePlacements 在主线程一次替换现有条目的碰撞形状，参数为最多 4,096 条带有限变换的 Shape3D 放置。空列表清空，无效行整批拒绝。官方 beta3 普通版、.NET 与 Kotlin 验证 GridMap 真实射线命中、替换、清空、兄弟格保全、资源重载及引用释放。旧型化读快照与相邻门禁均通过。 [实跑证据](../logs/development/beta3-p0-gridmap-shape-write/manifest.json)

动画方法关键帧类型化写入。Animation 支持在主线程插入或整次替换方法与参数，原有关键帧时间和过渡值保留。官方普通版、.NET 与 Kotlin 通过真实 AnimationPlayer 方法分派，验证大整数、嵌套参数、两类资源文件重载回放及资源释放。Kotlin 八类无效输入整次拒绝并保留旧值，三项正式门禁均通过。 [实跑证据](../logs/development/beta3-p0-animation-method-keys/manifest.json)

CSG 网格位置与独立资源引用。CSGShape3D.getMeshes(owner) 在主线程返回带变换和独立 ArrayMesh 引用的结果。官方普通版、.NET 与 Kotlin 在真实布尔组合中验证根子节点、尺寸重建、两格式保存重载、源节点销毁后的几何保留和引用归零。新旧调用边界及四项正式门禁均通过。 [实跑证据](../logs/development/beta3-p0-csg-mesh-ownership/manifest.json)

三维导航源的类型化索引三角形。Kotlin 可一次追加经核验的顶点与局部三角形索引。官方普通版、.NET 和 Kotlin 的工序结果一致，验证两批索引偏移、真实烘焙及跨接缝寻路、两格式重载和资源释放。Kotlin 八类无效输入整批拒绝，原几何保持，三项正式门禁均通过。 [实跑证据](../logs/development/beta3-p0-nav-indexed-source/manifest.json)

三维导航的共享探针先等待异步地图迭代发布并核对区域身份，再检查接缝两侧的真实路径。旧探针固定等四帧，Kotlin 与原生 GDScript 均复现过空路径。修复后 Kotlin、原生 GDScript 与签名官方 C# 共 19 次路径检查通过，无几何区域按超时规则失败。 [实跑证据](../logs/development/beta3-p0-main-nav-map-synchronization/manifest.json)

干净提交 `64607e775` 的官方 beta3 无头复验通过。四项改动、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](../logs/development/beta3-p0-main-receiver-default-navigation-metadata/manifest.json)

干净提交 `13183d1aa` 的官方 beta3 无头联合复验通过。上下文扩展导航、when 调用方调试行、CSG 网格资源、暂存和未暂存末尾换行标记、第二标签隔离与场景 UID 六项均退出 0，原生库与编辑器工具摘要不变。 [实跑证据](../logs/development/beta3-p0-main-context-membership-csg-eof/manifest.json)

主线联合复验 · 布尔谓词导航、私有对象调试、动画方法键与 Git 预览。干净提交 `399893e3f` 的官方 beta3 无头同构建复验通过。四项改动、第二标签未保存依赖隔离与场景 UID 门禁均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要始终一致。 [实跑证据](../logs/development/beta3-p0-main-predicate-compare-animation-git/manifest.json)

Mesh、MeshInstance3D 和 ImporterMesh 的表面材质写入支持传空。官方 beta3 普通版、.NET 与 Kotlin 无头核对实例材质回落、ImporterMesh 重建、相邻表面保全、资源往返和引用释放。Kotlin 另核验越界拒绝，MeshLibrary、混合形状及索引写入调试回归通过。 [实跑证据](../logs/development/beta3-p0-surface-material-slots/manifest.json)

BaseMaterial3D 与 Decal 的贴图槽支持传空清除。官方 beta3 普通版、.NET 与 Kotlin 无头核对替换、其他槽及 Decal 范围保全、属性通知、资源保存重载和引用释放。Kotlin 拒绝两个超出 Int32 的槽枚举并保全原值，网格材质和 CPU 纹理交接回归通过。 [实跑证据](../logs/development/beta3-p0-render-texture-clear/manifest.json)

程序化建模工具的空材质。SurfaceTool 与 MeshDataTool 的 setMaterial 支持传空清除待提交表面的材质。官方普通版、.NET 和 Kotlin 验证重复提交、几何保全、旧网格持有与释放、双格式回读及工具复用。Material 错型继续在编译期拒绝。三项正式门禁通过。 [实跑证据](../logs/development/beta3-p0-builder-material-clear/manifest.json)

列表、菜单和树条目的图标清空。ItemList、PopupMenu 及 TreeItem 的图标写入支持传空，含 TreeItem 覆盖图标。官方普通版、.NET 和 Kotlin 七项行为一致，保留选择、勾选和兄弟图标，旧贴图引用正确释放。超宽索引在调用前拒绝，三项正式门禁通过。 [实跑证据](../logs/development/beta3-p0-ui-item-icon-clear/manifest.json)

TabBar 与 TabContainer 图标槽清空。四个图标写入入口支持原生空值。官方普通版、C# 和 Kotlin 的八项行为一致，覆盖重排、选择、兄弟标签、布局、两种场景格式和引用释放。超宽索引在调用前拒绝。 [实跑证据](../logs/development/beta3-p0-tab-null-icons/manifest.json)

GraphNode 端口图标与有主元数据。左右端口可清空自定义图标，有主读取保留打包 Float32 和重复 RefCounted 的唯一所有权。官方普通版、C# 和 Kotlin 六项结果一致，覆盖真实连线、端口样式、两种场景格式、运行时元数据和释放。越界与旧无主读取仍拒绝。 [实跑证据](../logs/development/beta3-p0-graph-port-resources/manifest.json)

动画方法轨关键帧可拆离并重放。快照保留方法 StringName、时间、过渡、打包实参和资源引用。删除源关键帧后，实际 AnimationPlayer 在目标动画及两种重载格式中回调。Kotlin 与官方 C# 六项结果一致。 [实跑证据](../logs/development/beta3-p0-main-direct-profiler-method-keys/manifest.json)

物理形状数据保留打包类型。二维凸多边形点保持 PackedVector2Array，三维高度图保持 PackedFloat32Array。数据可直接用于复制形状，释放源 RID 后克隆射线仍命中，释放克隆后不再命中。Kotlin 与官方 C# 五项行为一致。 [实跑证据](../logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

完整保留网格变形目标的打包槽。Mesh、ImporterMesh 和 RenderingServer 三个真实读取入口保持打包类型。移植两个命名目标，在源网格清空后验证快照、拓扑、双格式重载和释放。Kotlin 与官方 C# 六项结果一致。 [实跑证据](../logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

MeshDataTool 顶点、边与面元数据快照。编辑并提交网格后保留实际拓扑。工具清空后仍可使用含打包值及 RefCounted 的快照，双格式保存重载核对几何，三类引用均释放。Kotlin 与官方 C# 六项结果一致。 [实跑证据](../logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

清空五个骨架衰减曲线入口。SpringBone 四个有效关节值恢复标量，BoneTwist 断开 Curve 后保留手工权重。官方 C# 与 Kotlin 七项一致，含相邻骨链、双格式重载和释放。 [实跑证据](../logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

OptionButton 清图标并保留选项资源。插入空图标和清除当前选项图标会同步原生菜单与按钮。有主读回保留 packed 格式和资源引用。Kotlin 与官方 C# 七项结果一致，覆盖真实快捷键选中、双格式重载和引用释放。 [实跑证据](../logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

CodeEdit 诊断栏清图标与有主元数据。增删行后图标、诊断和选区跟随。允许显式清除图标，打包 Int32 与重复 Resource 引用保持类型和所有权。官方 C# 与 Kotlin 七项结果一致，含双格式重读和释放。 [实跑证据](../logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

干净提交 `8dfd799d5` 的官方 beta3 无头复验通过。四项改动、关联 tracker、两项原有调试边界及第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。GraphNode 的 C# 和 Kotlin 六项行为一致。 [实跑证据](../logs/development/beta3-p0-main-generic-collections-graph-branch/manifest.json)

干净提交 `5b9d923d7` 的官方 beta3 无头复验通过。四项改动、Git 发布拒绝对照及第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。标签图标的 C# 与 Kotlin 八项行为一致。 [实跑证据](../logs/development/beta3-p0-main-infix-rest-tab-tracker/manifest.json)

SpriteFrames 可定时播放的空白帧。SpriteFrames 支持插入和替换空纹理帧。官方普通版、C# 与 Kotlin 对照的九项结果与三个播放序列一致。空白帧保持时长，活动播放位置、相邻帧及索引保全，文本和二进制资源往返后仍可播放。超宽索引在派发前拒绝。三项正式门禁均退出 0。 [实跑证据](../logs/development/beta3-p0-sprite-blank-frames/manifest.json)

网格表面精确打包数组往返。SurfaceTool、ImporterMesh 和 ArrayMesh 保留原生 packed 槽类型，同时保留原 List 接口。官方普通版、C# 与 Kotlin 的六项行为一致，覆盖 Float32 自定义槽、网格拓扑、文本与二进制资源重载及引用释放。Kotlin 在清理现有网格前拒绝错型、长度错误及越界索引，三项专项均退出 0。 [实跑证据](../logs/development/beta3-p0-packed-mesh-surfaces/manifest.json)

干净提交 `c47c238fb` 的官方 beta3 无头复验通过。信号回调跳转、五组调试参数、网格表面与第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。网格复验覆盖超宽骨号及有限浮点溢出，错值在替换前拒绝。C# 与 Kotlin 的六项网格工作流结果一致。 [实跑证据](../logs/development/beta3-p0-main-direct-callback-bindings-mesh/manifest.json)

干净提交 `e97738829` 的官方 beta3 无头复验通过。四项改动、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](../logs/development/beta3-p0-main-rethrow-contains-sprite-renames/manifest.json)

干净提交 `577ddc261` 的官方 beta3 无头复验通过。四项改动、原生 Git 普通差异、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](../logs/development/beta3-p0-main-branch-sign-icons-conflict/manifest.json)

干净提交 `40815d330` 的官方 beta3 无头复验通过。四项改动、原生 Git 普通差异、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](../logs/development/beta3-p0-main-method-not-material-conflict/manifest.json)

TileData 的导航和遮挡多边形与 TileSet 的物理层材质可传空清除。官方 beta3 普通版、.NET 与 Kotlin 验证实际导航区域移除、碰撞体摩擦和弹性回落、翻转缓存清理、相邻瓦片保全、资源往返及引用释放。运行中的空遮挡槽保留，官方序列化省略全空槽。Kotlin 五项索引越界负控及四组门禁通过。 [实跑证据](../logs/development/beta3-p0-tile-resource-slots/manifest.json)

AudioStreamPlaylist 和 AudioStreamSynchronized 的音轨槽可传空清除。官方 beta3 三方对照验证播放停止、同一实例使用保留音轨恢复混音、时长、资源往返和引用释放。Kotlin 与 C# 四个 PCM 数值一致，越界拒绝及两个相邻音频门禁通过。 [实跑证据](../logs/development/beta3-p0-stream-slot-clear/manifest.json)

随机音频带权空槽和顺序试听。AudioStreamRandomizer 支持插入和清空带权空槽，保留其他音轨和既有权重。官方普通版、C# 和 Kotlin 的八项结果一致，覆盖顺序播放跳空、全空不播放、两种资源存读和旧引用释放。超宽索引在调用引擎前拒绝，三项正式门禁均通过。 [实跑证据](../logs/development/beta3-p0-randomizer-null-streams/manifest.json)

干净提交 `e4b21ac5d` 的官方 beta3 无头复验通过。三组源码导航、四组固定参数探针、随机音频和第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。随机音频的 C# 与 Kotlin 八项行为一致。 [实跑证据](../logs/development/beta3-p0-main-indexed-fixed-randomizer/manifest.json)

自定义导出平台的本地设备运行回调校验 Error 返回值。真实 Remote Deploy 菜单中，正负 2³²、48 和 −1 均报告失败，可以恢复到正常成功。有效成功和失败与官方 C# 对照一致，注销后菜单、图标及脚本实例均释放。测试设备只返回状态。 [实跑证据](../logs/development/beta3-p0-local-device-export-status/manifest.json)

自定义导出平台的 _get_logo 可交接回调内创建的 EditorIconResult。官方 beta3 Kotlin 与 C# 在项目导出添加菜单验证图标尺寸、替换、空图标恢复及注销释放。Kotlin 另验证未采用图标释放、过期交接和错误资源类型拒绝。 [实跑证据](../logs/development/beta3-p0-export-platform-logo-handoff/manifest.json)

EditorPlugin.addCustomType 支持省略图标的节点类型。官方 beta3 普通版、Kotlin 和 .NET 在真实创建节点流程中验证空图标、显式图标、注销、场景重开、重新注册与引用释放，13 项结果一致。 [实跑证据](../logs/development/beta3-p0-editor-custom-type-optional-icon/manifest.json)

EditorInterface.inspectObject(null) 和 EditorInspector.edit(null) 可清空各自的检查器。官方 beta3 普通版、.NET 与 Kotlin 无头实跑的 14 项状态一致。清除会解除旧目标的信号连接，两处检查器互不影响，保留场景节点并可重新选择，关闭场景后编辑器扩展释放。 [实跑证据](../logs/development/beta3-p0-editor-inspector-clear/manifest.json)

AudioStream._instantiate_playback 支持用 AudioPlaybackHandoff 交出当前脚本实例持有的播放引用。官方 beta3 无头以 Dummy 音频驱动和内存 WAV 验证五个临时播放实例在工厂存活时释放，与 C# 对照一致。借用引用保留，重复交接、外部所有者及旧实例凭证均拒绝，原生计数归零。音频回归和场景 UID 门禁均通过。 [实跑证据](../logs/development/beta3-p0-audio-playback-handoff/manifest.json)

Texture2D._get_image 和 TextureLayered._get_layer_data 支持通过 TextureImageHandoff 交出当前脚本实例持有的 CPU Image。官方 beta3 Kotlin 与 C# 验证七份 RGBA8 图像及 PNG 往返、无效图层和纹理存活时的图像释放。Kotlin 拒绝借用图像的交接，同构建音频交接与场景 UID 门禁通过。 [实跑证据](../logs/development/beta3-p0-cpu-texture-image-handoff/manifest.json)

ResourceFormatLoader._load 在引擎主线程可通过 ResourceLoadHandoff 交接当前加载器持有的资源引用。官方 beta3 验证忽略及复用缓存、七个资源在加载器仍存活时释放，与显式释放托管引用及 Variant 的 C# 对照一致。备用加载器、非法资源回收、工作线程拒绝并保留原租约，以及既有线程状态回归均通过。 [实跑证据](../logs/development/beta3-p0-resource-load-handoff/manifest.json)

`GLTFSkin` 与 `GLTFSkeleton` 提供三组整数键字典读写。写入在同一遍采集中校验与编码，越界或无效名称整次拒绝，保留既有文本接口。官方 beta3 标准版与 .NET 版实测改写骨骼映射后，GLB 动画轨道改绑到目标骨骼，重导入恢复两骨蒙皮。 [双引擎实跑](../logs/development/beta3-p0-round225-gltf-index-dictionaries/manifest.json)

官方 beta3 补验 Analysis API 扩展属性读取导航、Iterable 双选择器断点、类型化发布预设及关联工作树的 2 至 4 个根目录普通文件异树 Pull。 [统一验收](../logs/development/beta3-p0-properties-paired-publishing-multifile/README.md)

官方 beta3 补验类型明确的尾随 lambda 上下文补全、同步数组远程断点、原生断点面板回调和多文件异树 Pull 发布前原地续跑。 [统一验收](../logs/development/beta3-p0-context-array-breakpoints-resume/README.md)

官方 beta3 补验显式类型的可调用引用导航、同步迭代局部值、编辑插件场景状态保存与恢复，以及异树 Pull 准备中断后的无损重试。 [统一验收](../logs/development/beta3-p0-reference-iteration-scene-state-preparation/README.md)

官方 beta3 补验 Kotlin 上下文参数导航、数组折叠调试、编辑器 Play 与断点及异树 Pull 的归档恢复。 [统一验收](../logs/development/beta3-p0-context-call-array-fold-editor-play-history/README.md)

官方 beta3 补验上下文成员补全与导航、集合分区调试、有符号键无符号行、编辑器外部数据及布局和显式授权的五至八文件 Pull。 [统一验收](../logs/development/beta3-p0-context-partition-external-wide-rows/README.md)

官方 beta3 补验泛型上下文补全和显式类型实参导航、zip 回调断点、主屏幕和现代停靠栏、ULong 键 Float32 行及保留文件 ZIP 导出。 [统一验收](../logs/development/beta3-p0-generic-zip-main-dock-rows-bundle/README.md)

官方 beta3 补验已打开和缓存目标的导航互证、动态整数除数的调试局部值、EditorPlugin 检查对象、ULong 键 Double 行与 Git 续跑及历史发现。 [统一验收](../logs/development/beta3-p0-source-integrity-divisors-inspection-double-recovery/README.md)

官方 beta3 补验扩展可调用引用、写入既有集合的回调调试、ULong 键 Int32 行、图像文件解码及关联工作树 Pull 的文件保全。 [统一验收](../logs/development/beta3-p0-extension-references-collection-destination-int32-git-safety/README.md)

官方 beta3 验证连续 CodeEdit 导航、已初始化的 do/while 局部变量、ULong 键布尔行及 Git 已结算文件恢复。 [统一验收](../logs/development/beta3-p0-latest-navigation-loop-tail-boolean-sealed-pull/README.md)

官方 beta3 验证 Kotlin 字符串模板导航、多行 when 主体调试、ULong 键字符串行、原生 Control 提示翻译及 Git 已结算文件打包。 [统一验收](../logs/development/beta3-p0-template-when-string-rows-tooltip-pull-bundle/README.md)

官方 beta3 验证 Kotlin 简写模板导航、分组 when 调试、ULong 键 Int64 与 UInt32 行及待结算 Git 文件保全。 [统一验收](../logs/development/beta3-p0-shorthand-grouped-when-integral-pending-pull/README.md)

官方 beta3 验证 Kotlin 模板内反引号导航、带绑定的分组 when 调试、ULong 键窄整数行和已回收 Git 对象的文件保全。 [统一验收](../logs/development/beta3-p0-escaped-bound-when-narrow-rows-journal-proof/README.md)

官方 beta3 验证 K2 导入属性导航、显式类型 when 绑定调试、ULong 键枚举行及 Git 树拼写保全。 [统一验收](../logs/development/beta3-p0-imported-property-typed-when-enum-tree-spelling/README.md)

官方 beta3 验证 K2 同包重载导航、可空泛型 when 绑定调试、其他键的 ULong 行及 9 至 32 文件关联工作树 Pull。 [统一验收](../logs/development/beta3-p0-same-package-parameterized-when-keyed-ulong-extended-pull/README.md)

## 验收与发布

主分支提交 `f0c6096e5` 在锁定的官方 Godot 4.8-beta3 与 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Debug 和 Release 分别通过 64 和 64 个导出场景，PCK 摘要一致且均无 Kotlin 源码。官方 .NET 对照通过 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵通过 115 项，异步导航通过 8 项。回调内非空断言、62 项区间 Watch、模拟 XR 触觉回调均已在整轮复验。 [原始日志与产物摘要](../logs/development/beta3-formal-f0c6096-all-ten-steps/manifest.json)

冻结提交 `dabc11636` 在官方 Godot 4.8-beta3 和 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Kotlin/Native 门禁、Debug 和 Release 各 64 个产物内场景、Kotlin Dodge 示例均通过。官方 .NET 对照覆盖 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵 115 项、异步导航 8 项、未保存标签 7 项及 0／16／17 实参边界通过。Debug 和 Release 的 PCK 摘要一致，均无 Kotlin 源码。回调循环导航、53 项区间 Watch 和 RenderData 四个公开回调在整轮中复验通过。 [原始日志与产物摘要](../logs/development/beta3-formal-dabc116-all-ten-steps/manifest.json)

冻结提交 `6126f26be` 在官方 Godot 4.8-beta3 和 macOS Apple Silicon 下通过十步无头验收，各步退出 0。Kotlin/Native 门禁、Debug 和 Release 各 64 个产物内场景、Kotlin Dodge 示例均通过。官方 .NET 对照覆盖 36 个共享探针，报告另有 209 项专项通过。编辑器矩阵 115 项、异步导航 8 项、未保存标签 7 项及 0／16／17 实参边界通过。Debug 和 Release 的 PCK 摘要一致，均无 Kotlin 源码。 [原始日志与产物摘要](../logs/development/beta3-formal-6126f26-all-ten-steps/manifest.json)

冻结提交 `fd46249e4` 使用锁定的官方 Godot 4.8-beta3 完成十步无头验收，全部退出 0。包含 Kotlin/Native 门禁，Debug 和 Release 各 64 个产物内场景，Kotlin Dodge 实跑，官方 .NET 对照的 36 个共享探针与报告中 209 项标为通过的专项，以及 115 项编辑器检查、8 项异步导航和 0／16／17 实参边界。两个游戏产物的 PCK 摘要一致，均无 Kotlin 源码。 [十步证据和产物摘要](../logs/development/beta3-formal-fd46249-all-ten-steps/manifest.json)

独立目录启动验收与报告追溯。从项目外提供相对工具路径，官方 beta3 安装、签名核对和工具预检通过。CI 报告记录实际参数、工具锁及逐步日志摘要。独立本地验收包验证拒绝摘要或命令不一致。 [实跑证据](../logs/development/beta3-p0-main-computed-callables-inline-values-vcs-budget/manifest.json)

纹理输入指纹与双配置应用实跑。实际 SVG 更新改变 PCK 和运行时纹理。导出指纹覆盖资源文件，验收复核输入和部署库。当前候选的 Debug 与 Release 应用各通过 64 个 PCK 场景，PCK 摘要一致，原生库 UUID 不同，包内 Kotlin 源码为零。 [实跑证据](../logs/development/beta3-p0-main-qualified-invoke-file-watch-composite-clipboard-exports/manifest.json)

冻结 `dc8bb92e0` 的同一次官方 beta3 十步无头回归全部退出 0。第 9 步通过 115 项编辑器检查及 8 项异步导航，第 10 步通过 0、16、17 实参与回退边界。[十步退出码与原始日志](../logs/development/beta3-formal-dc8-all-ten-steps/manifest.json)

后续正式回归的 Analysis API 独立编辑器检查采用两路并行，单项时限、断言及同一探针内部会话顺序保持原样。用相同 beta3 产物对照四项实跑，串行 307 秒，两路 165 秒；选中和拒绝标记一致。 [串行与两路实跑](../logs/development/beta3-formal-analysis-two-workers/manifest.json)

后续正式回归的 Analysis API 工作器在一轮内只编译一次。每个请求验证并复制实际载入的工作器及锁定依赖，三类失配均被拒绝。相同 beta3 的四项 CodeEdit 对照中，24 次请求的中位耗时从 2.42 秒降至 1.70 秒，整组从 144 秒降至 138 秒。选中、拒绝和时限一致。 [原始对照和拒绝日志](../logs/development/beta3-formal-analysis-prepared-helper/manifest.json)

候选 d8d50044 通过官方 beta3 C# 无头对照整组复验。174 项已纳入的对照与 36 个共享场景全部通过，包含纹理枚举校正。官方 .NET 归档摘要、签名与 SDK 10.0.403 经本机核验。 [完整证据](../logs/development/beta3-p0-round204-official-csharp-no-window/manifest.json)

Git 编辑器基础回归分六组运行。各组分别记录退出状态、场景结果和同一引擎及库摘要。某组缺失、失败、重复或使用不同构建时，整组门禁失败。每场引擎时限保持。

游戏模式的脚本注册专项按引擎 API 类型分流。运行时报告挂载结果与 editor-only 路径，验收脚本用生成基类元数据和锁定的引擎 API 清单分别核对两组，拒绝漏报、错分和重复。 [实跑](../logs/development/beta3-p0-frozen-registry-partition/manifest.json)

脚本表生成器识别文件级注解目标（例如 `@file:OptIn(...)`），Kotlin/Native 门禁继续拒绝 `@file:JvmName` 等 JVM 专用注解。 [实跑](../logs/development/beta3-p0-round126-combined/manifest.json)

关联工作树恢复脚本独立创建测试仓库。大规模文件、深路径和展开树的场景依次运行，其他场景最多两路并行。同一组 38 个场景保持命令与时限，逐项对照行为输出与退出码。 [无头实跑](../logs/development/beta3-p0-linked-recovery-paired/manifest.json)

远端 Apple Silicon 验收产物须关联完整提交 SHA、GitHub 运行 ID 及尝试号。接收方以 GitHub 提供的归档摘要校验下载内容，以对应提交的 Git 对象核对工具锁，并验证逐步退出码、日志、Debug 与 Release 归档。显式 GPU 门禁需要 RenderingDevice，视频验证读取两帧实际绘制的像素。[本地预检与复验入口](../logs/development/beta3-p0-editor-containers-ci/README.md)


1. 从干净副本运行 `python3 ci.py --headless --tools <归档目录>`。核对工具安装、Native 构建、JVM 门禁、无头回归、Debug 导出、Release 导出和示例运行。 超预算导航使用三个并发进程，各自写入验收日志，保留每项 180 秒门禁，整组结束后才继续后续验收。[21 项实跑](../logs/development/beta3-p0-budget-navigation-parallel/result.json)
2. 对新增能力使用真实引擎入口和对应验收场景。记录退出码、成功标记、预期错误、拒绝后的状态和必要的清理计数。API 生成变更补跑 `python3 dev.py verify-generator` 与 `python3 dev.py verify-coverage`。
3. 核对两种导出产物各自的模板和库、PCK 内容与产物内用例。发布归档另外运行 `python3 release.py verify --headless --tools <归档目录>`。窗口、设备和远端工作流分别记录运行环境与结果。
4. 证据绑定功能提交、工具基线、运行方式和原始日志。逐条按 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md) 的行为判据核销，并在 [macOS 核销表](MACOS_SIGNOFF.md) 中查对应证明。部分能力通过时记录已测范围，把剩余工作留在 TODO。

使用命令和当前示例见 [README](../README.md)。早期设计决策见 [语言集成 V2 历史稿](GODOT_KOTLIN_INTEGRATED_LANGUAGE_SPEC_V2.md) 和 [Fork 构建 V1 历史稿](GODOT_KOTLIN_NATIVE_FORK_BUILD_SPEC_V1.md)。

## 通过名称读取计算属性

脚本可用 `import godot.scripting.GodotRead` 和 `@GodotRead val derived: Long get() = hp * 2` 开放读取。调用方用 `actor.get("derived")` 读取当次结果。只允许公开、显式声明非空标量类型且定义 getter 的 val。支持 Boolean、String、Byte、Short、Int、Long、UByte、UShort、UInt、Float、Double。避免与原生属性、方法和信号重名。

该标记不提供写入、Inspector 条目、场景存储或还原默认值。需要这些能力时使用 @Export。未标记的普通字段仍按原规则处理。调试器自动枚举保留计算属性占位符。显式读取会执行用户 getter，同一实例的同名递归读取不会再次进入该读取器。共享场景实测见[访问器与子场景验收](../logs/development/stable-4.8-named-read/README.md)。

## 跨语言调用的可变参数

固定形参按位置绑定，含默认值的形参也占用位置。剩余实参既可逐个传入，也可仅传一个元素类型匹配的 Godot 打包数组。空数组对应零个元素。绑定层复制元素后再调用 Kotlin，保持调用方数组不变。方法元数据和原有标量路径保持不变。

Kotlin 的 Long、Int、Double、Float 分别对应 PackedInt64Array、PackedInt32Array、PackedFloat64Array、PackedFloat32Array。String、Vector2、Vector3、Vector4 和 Color 对应同名 Packed 数组。禁止混传标量与打包数组、跨宽度转换或将 PackedByteArray 当作有符号 Byte 数组。校验失败时返回参数错误，不执行目标方法。
