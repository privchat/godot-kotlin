# Godot Kotlin 待办

目标基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（c51ff06e8）。本清单记录仍需实现的行为、待验证的边界及发布事项。已实现能力及专项证据见[已具备能力](docs/COMPLETED_CAPABILITIES.md)，整体验收状态见[能力矩阵](docs/CSHARP_PARITY_MATRIX.md)和 [macOS 核销表](docs/MACOS_SIGNOFF.md)。

本轮完成的功能和原始日志见[最近已验收](#最近已验收)。各 P0 待办保留尚待实现或验证的边界。

## 第一组 · 本地开发缺口

P0-01／02、P0-03、P0-04／05、P0-06 可并行，P0-07 随对应工作流补齐。

- [ ] **P0-01 · 源码索引与编辑缓冲区**。为仍缺失的补全和跳转符号形态建立真实 CodeEdit 反例并修复。未闭合字符串内保留无关后缀的替换等待 CodeEdit 按候选提供编辑范围。普通词尾可用原生显式替换，语言候选跨确认模式的替换仍等待明确编辑范围或按候选指定替换。[官方引擎实测](logs/development/beta3-p0-authored-trailing-lambda-completion/codeedit-range/README.md)核对授权源码根、尚未验证的未保存缓冲区依赖、作用域及超限拒绝。未知 ScriptEditorBase 子类的拒绝用例等待可构造的标签入口，实际悬停归 P0-09。
- [ ] **P0-02 · 调用语义与源码坐标**。最终源码采样后的非协作写入等待引擎提供原子校验与打开入口。取得入口后复验项目内和授权工作区的拒绝与缓冲区保全。对仍未覆盖的调用（包括超限或不完整限定链、未闭合或超限的模板外层调用、模板内尚未核验的复杂接收者、超出已验泛型祖先闭包的继承作用域和局部数据流、超出已验构造默认值或委托实参、属性初始化与 init 块及有界泛型作者类的表达式，含超出已验推断委托类型及标准 lazy 初始化器的 lambda 与赋值导航、超出已验直线函数体、if／when 分支及其不可变局部结果、只读循环、已验异常参数与清理块、有界泛型、函数类型注解、命名或匿名上下文参数、受控上下文函数类型与挂起调用的局部语句及声明、超出已验边界的上下文依赖、尚未核验的嵌套声明和复杂解构绑定、超出已验有界索引读取、显式／安全转换、五种二元算术及非空断言接收者的访问、修改运算或其他未核验表达式、捕获或超出已验单个限定 lambda 局部初始化和 Elvis 无标签提前退出的形态）、未核验的接收者（包括无法证明具体返回类型或候选闭包的工厂、含未核验属性的链、超出已验上界组合的泛型作者类、超出已验接口委托的继承或尚未核验的有参父构造成员接收者、无法核验包前缀或构造声明的限定入口、无法证明唯一绑定或其他用途的重命名构造入口以及未核验的构造实参）、仍无法核验重命名绑定、复杂限定类型或超出已验局部绑定函数值的引用数据流、超出跨行初始化证明跨度或初始化后还有表达式的引用以及显式导入、全限定顶层声明和已核验同包链之外的隐式引用、超出八段证明边界、携带未核验类型表达式的自定义集合包装、无法证明导入、同包可见性或遮蔽关系的未限定包装（包括重命名限定符与无法核验的项目外别名）、未核验类型实参或遗漏形参的泛型别名链，以及实参不明确、含未核验或超限重命名导入，或经其他未核验方式转发的函数类型别名先复现误跳或漏跳，再补齐可证明的候选闭包。保留不完整、不可见与歧义拒绝。其他平台的附件复查随相应平台环境验证。[竞态证据](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-03 · 调试器与性能分析**。按可复现的错误行、单步和局部值缺陷补齐自定义运算、区间、复合表达式及自定义或库内联的作者位置。对仍无法证明的动态除数保留安全快照，补齐其他可证明的作者位置。对新增反例复验真实远程断点、单步及副作用顺序。补超出已验显式具名和转义形参、零参数、隐式 it、有界元组解构及对象／数学值扩展接收者的存储回调、超出已验同步回调与借用 ID 规则的引擎对象、超出已验不可变数学值、对象包装、含已验数学值的有界标准 List／Map／打包数组及有界且可安全读取的标量、数学值和标准集合混合 Pair／Triple 和固定数组的非标量形参、工作线程、无同实例活动引擎帧、未能确认返回目标、仅有 IR 钩子和异步形态，以及已验不可变数学类型、Node／RefCounted 包装及有界标准集合与打包数组之外的非标量成员扩展接收者、委托、尚未核验的可见性组合与继承入口、超出已验标量、不可变数学值、Node 包装和经实测的有界 List／Map，或缺少可核验作者位置的 inline getter／setter 独立栈帧，以及尚未验收的具体引擎实例、其他动态对象和超出已验标准存储、标量和有界层级的混合容器形参快照、已核验的直接后备字段赋值、五种原生数值复合赋值及自定义原地加法之外的访问器内部表达式和续行单步。跨语言全局排序等待 Godot 提供共同栈或排序标记。补齐其他可证明的运算符独立帧及超出已验标量的局部快照。
- [ ] **P0-04 · 容器、Inspector 与方法边界**。以实际 Godot API 签名核对更深层或混合容器，逐项记录可表达的键、值域与引擎入口。可信模式读回复合键中的非 RefCounted 对象需要引擎在失败时回滚已创建对象，或提供可核验的安全解码入口。两版官方引擎均复现了返回 NIL 后节点仍存活且无对象句柄。取得入口后验证成功时的释放责任及拒绝时的清理。[失败清理证据](logs/development/beta3-p0-trusted-compound-failure/result.json) · 对未覆盖的容器验证错型整次拒绝、替换及置空、保存重载、销毁和所有权回收。Callable 方法目标的引擎序列化边界已有复现。[API 清单](docs/API_SURFACE.md) · [非引用计数对象的引擎释放证据](logs/development/beta3-p0-borrowed-compound-boundary/result.json)
- [ ] **P0-05 · 玩法 API 与编辑器虚方法**。按 API 清单补仍缺失的虚方法入口和生命周期，核对尚未验证的手写绑定、虚方法和枚举或结构参数的原生位宽。TextServerExtension 的结构化文本解析回调（`parse_structured_text`）等待引擎公开解析方法派发，已在官方普通版和 .NET 版复现。[引擎入口证据](logs/development/beta3-p0-text-server-structured-dispatch/result.json) 在 Windows 等目标系统验证 ResourceLoader 实际选中对应平台的导入资源。原版资源预览的图像交付与 GPU 等待归 P0-12。Logger 注册变更与派发并发等待引擎同步保证。 MovieWriter 的 C# 公开注册和生命周期需在 GDExtension 场景初始化阶段注册后由独立进程验收。[C# 公开入口](logs/development/beta3-csharp-movie-writer-pointer-surface.json) · [启动时点](logs/development/beta3-p0-movie-writer-startup/result.json)[MovieWriter 边界](logs/development/beta3-p0-movie-writer-boundary/result.json)[资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md)
- [ ] **P0-06 · Git 工作树、冲突和远端**。补关联工作树 Pull 可证明安全的物理删目录，以及目录本身仅大小写或 Unicode 等价改名。APFS 实测表明，路径操作会移动或删除替代目录，按 inode 操作又可能删除已移到别处的原目录。目录变更须由原子入口同时核对父目录、源名和源 inode，改名还须确保目标独占。现有入口继续拒绝该目录改名与删除。[原生竞态及编辑器拒绝证据](logs/development/beta3-p0-apfs-directory-identity/manifest.json)补 Kotlin 产物自动、无重复类告警的替换与回滚、C# 的自动构建与只重载受影响脚本（显式增量构建后官方编辑器会重载同程序集内未修改的脚本，[实跑边界](logs/development/beta3-p0-linked-managed-rebuild/manifest.json)），以及已有撤销／重做历史的受影响标签、混合或无法预检的受影响标签（含有待更新的配置文件标签）、剩余无法核验身份的活动文档和非普通文本标签（例如解析失败会丢弃已保存数据或无法核验错误诊断的 JSON 草稿），以及其他使用外部编辑器的场景的定向刷新（含受影响 JSON 的混合标签仍缺原生脚本过滤入口），保全各标签的编辑历史。官方 beta3 的公开入口仍无法原位更新已打开 Kotlin 标签的原生时间戳。关闭自动重载且无法采用已验定向刷新时，仍需为只能走全局重载的标签提供独立入口，并核验非标准或歧义场景子资源，以及缓存既不等于可证明的已保存源码也不等于当前缓冲的内嵌脚本。全局刷新清除无关标签重做历史的行为已复现。[定向刷新复现](logs/development/beta3-p0-submodule-split-index/targeted-reload.log)处理剩余重叠结构冲突，以及整组子模块对公共地址或非回环 IPv6 的 Git daemon、私有 IPv4 实际跨主机以及多个 HTTPS 端点经尚未覆盖的认证方式或非回环代理，以及其他未验网络配置的对象预检、跨子仓的原子更新、支持整组原子提交和回滚的持久化日志、不符合已验三或四处普通缺失子树布局时合计超过 64 个、符合该布局时超过 96 个、混有缺失结构文件或散文件时超过原计划上限、普通缺失路径与缺少见证、超出已核验布局的整体或部分结构槽混合，或待恢复子树与散文件超出已验四处独立普通父目录、嵌套父路径的发布范围存在重叠或缺可信见证，或混合布局超出已验四处独立父目录、正向或反向超过四处独立父目录或超过 96 份两侧均跟踪的异侧普通文件，或不满足此布局却超过 64 份异侧文件、同目录超过 32 份且缺失的结构祖先或结构内部目录缺少可信父证或完整路径记录、异侧结构超过三个槽、三槽恢复所需的普通父目录不能与所有异侧槽证明独立、槽之间无法证明相互独立或布局与剩余内容无法核验、目录缺失或不满足普通文件的共同跟踪条件，以及缺少任一目录可信见证的恢复、或文件内容无法核验时的恢复和续跑，并保全无法核验的文件和索引条目。嵌套结构的应用与回滚、混合暂存下无法核验父路径、无法核验结构前置项、缺少现存父目录见证或差异路径尚未匹配所选侧或位于缺失子树内的普通目录恢复、缺少同目录可信见证、超过文件上限或无法核验异侧内容时的恢复，以及缺失祖先同时包含无法核验路径时的恢复、缺少经核验原始备份且无法按原哈希重建的共享索引分片、需要不同哈希的新分片与其他暂存重建，以及跨子仓原子回滚、部分存在或无法核验的结构祖先以及其他未核验布局仍待完成。继续处理成员身份或布局无法核验的保全目录，并在对应条件具备时复验导出。逐项验证执行、拒绝或中断后用户文件、子仓、索引和引用保全。用受控对端复验跨主机 IPv6 和唯一本地地址，复验其他地址配置、未覆盖的 SOCKS 代理路由、TLS 代理的其他认证方式、非回环 TLS 代理和授权远端路径边界。[恢复条件](docs/LINKED_PULL_RECOVERY.md) · [APFS 目录竞态复现](logs/development/beta3-p0-linked-folded-leaf-batches/result.json) · [中断证据](logs/development/beta3-p0-unsigned-key-rows/README.md) · [远端边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] **P0-07 · 官方 C# 对照**。补尚未覆盖的编辑器回调和 API 工作流，复用同输入及同引擎入口，记录结果、拒绝和生命周期。复合键可信读回复验依赖 P0-04。补需要图形环境的编辑器回调、视频像素和图像生命周期对照。[C# 基线](logs/development/beta3-constructors-debug-postimport/csharp-reference.json)

## 第二组 · 环境与引擎入口

- [ ] **P0-08 · GridMap 自定义替换**。等待官方或可选引擎入口后验证自定义替换注册和生命周期。[入口边界](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-09 · 实际窗口悬停**。在独立图形环境验证指针触发、提示框绘制及失效隐藏。
- [ ] **P0-10 · VS Code CodeLLDB 附着与恢复**。在装有 VS Code 和 CodeLLDB 的独立图形环境，用开发签名进程验证选进程、作者源码映射、断点、继续与恢复。[本机条件](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-11 · 原生界面与应用窗口**。验证断点槽点击与绘制（P5-341）、原生菜单、Gizmo 拖拽、原生对话框、Connections 子窗口指针与 LaunchServices 游戏窗口。
- [ ] **P0-12 · GPU 与视频输出**。用 RenderingDevice 验原版资源预览实际图像交付、像素读回、等待和取消，在真实设备检查 XR VRS 纹理格式派发、视频双帧像素和 MultiMesh 逐实例变换、颜色、自定义分量读回。[beta3 复验入口和无设备对照](logs/development/beta3-p0-editor-containers-ci/README.md)
- [ ] **P0-13 · 签名、公证与最终产物**。本机未检出有效代码签名身份。取得 Developer ID Application 和发布凭据后给同一候选的独立应用签名及公证。核对与 Debug／Release 产物的来源关系、校验值和实际运行。

## 第三组 · 待执行的验收与发布

- [ ] **统一回归**。从干净副本固定同一 SHA，完成官方 beta3 十步无头回归并归档退出码。冻结 bc505487 的安装、构建、Kotlin/Native 门禁与第 4 步整组 check 已退出 0。后续对照仍按正式整轮核验。[前四步退出码及日志](logs/development/beta3-formal-stage4-completed/manifest.json)
  - 新冻结 `e866d8d63` 的第 4 步因全局类预期遗漏 VisualShader 测试类退出 1。补齐精确类名、基类与路径后，干净导入验证四个 Kotlin 全局类，VisualShader 默认值专项复验也退出 0。[首次失败与专项复验](logs/development/beta3-formal-stage4-visual-shader-global-class/manifest.json)
  - 冻结 `d31c05758` 已在正式第 4 步通过四个全局类的精确缓存检查。CodeEdit 第二标签首次补全和未保存修订均通过，磁盘文件未改。该轮第 4 步仍在继续。[原始证据](logs/development/beta3-formal-global-class-and-second-tab/manifest.json)
  - 冻结 `d31c05758` 第 4 步退出 1。上下文派发、作用域、实参三组通过，预算组的 800 前缀干扰项场景中首个 p5260Pick 补全为空，后续带未保存草稿的同接收者补全与准确跳转通过。保留原断言并重放该预算组。[失败原始证据](logs/development/beta3-formal-stage4-prefix-budget-failure/manifest.json)
  - 第 4 步预算专项修复后用原断言无头复验通过。短缓冲此前在候选闭包阶段提前拒绝，未进入 Kotlin 编译；修复后真实成员、扩展和属性均保留。整轮仍需在新冻结提交验证。[追踪](logs/development/beta3-p0-bound-prefix-menu-budget/diagnosis.json) · [专项复验](logs/development/beta3-p0-bound-prefix-menu-budget/manifest.json)
  - 新冻结 `87a9d1236` 的前三步均退出 0。第 4 步的全局类缓存、编译器大型项目及第二标签初次补全和未保存修订通过，磁盘不变。大型项目套件单独退出 0，[官方原始记录](logs/development/beta3-formal-87a9-codeedit-graph/manifest.json)
  - 冻结 `87a9d1236` 的整轮在第 4 步结束，最终退出 1，第 5 至 10 步未启动。两处失败导航已专项复验通过。已从推送过的 `dbe69d0ef` 干净副本启动新一轮十步验收。 [正式退出码与后续启动证据](logs/development/beta3-formal-87a9-final/manifest.json)
  - 新冻结 `dbe69d0ef` 的第 4 步已通过初期十组 Git 工作树核销，覆盖 138 个恢复、目录、路径和文件测试。整步继续运行。 [原始退出记录](logs/development/beta3-formal-dbe-linked-files/manifest.json)。同一冻结提交随后通过另外 28 组，合计 38 组。第 4 步仍待整组退出。[后 28 组原始结果](logs/development/beta3-formal-dbe-linked-pull-complete/manifest.json)
  - 同一冻结提交的编译器大图和 CodeEdit 补全两组均退出 0。大图含 1116 个文件，草稿重编译及磁盘保全通过。补全组 46 个模式通过。[原始退出码与产物摘要](logs/development/beta3-formal-dbe-codeedit-completion/manifest.json)
  - 冻结 `dbe69d0ef` 的编译器上下文四组均退出 0。后续光标导航已记录 39 个完成模式，其中第二标签隔离通过。第 4 步仍在运行。[原始退出码与引擎日志](logs/development/beta3-formal-dbe-context-caret/manifest.json)
  - 冻结 `dbe69d0ef` 的光标导航整组 96 个模式均退出 0，补归档余下 57 个的原始日志。第 4 步随后进入 Git 子模块验收。[整组退出码和证据](logs/development/beta3-formal-dbe-caret-complete/manifest.json)
  - 冻结 `dbe69d0ef` 的子模块专项已归档 107 个通过的包装器、112 项用例，覆盖分片索引、暂存导出和目录恢复。第 4 步仍在运行。[原始退出码和日志](logs/development/beta3-formal-dbe-submodule-checkpoint/manifest.json)
  - 同一冻结提交的子模块专项继续通过 79 个包装器、97 项用例，另六组编辑器 VCS、文件传输和关联工作树也退出 0。[补充原始记录](logs/development/beta3-formal-dbe-vcs-submodule-tail/manifest.json)
  - 冻结 `dbe69d0ef` 正式第 4 步退出 1。异步导航 27 项中的前 26 项通过，360 秒包装时限耗尽，末项未写入本轮证据。第 5 至 10 步未启动。[原始失败与退出码](logs/development/beta3-formal-dbe-async-timeout/manifest.json)
  - 同一冻结产物保持全部原断言，27 项异步导航专项运行 358.9 秒并退出 0。主线仅把这组外层时限从 360 秒调至 600 秒，末项与单场景时限保留。整轮待新冻结验收。[同产物复验](logs/development/beta3-formal-dbe-async-replay/manifest.json)
  - 新冻结 `dc8bb92e0` 的工具安装、构建及 Kotlin/Native 门禁均退出 0，已归档日志和产物摘要。正式第 4 步继续运行。[新冻结证据](logs/development/beta3-formal-dc8-initial-stage/manifest.json)
  - 冻结 `dc8bb92e0` 的关联工作树 Pull 38 组包装器全部退出 0。第 4 步随后进入编译器大图用例。[当轮原始证据](logs/development/beta3-formal-dc8-linked-pull/manifest.json)
  - 同一冻结的 1116 文件依赖图验收退出 0，补全、准确定位、未保存草稿和磁盘保全均通过。正式第 4 步继续执行余下用例。[大图原始日志](logs/development/beta3-formal-dc8-compiler-graph/manifest.json)
  - 冻结 `dc8bb92e0` 的 CodeEdit 普通补全与导航包装器退出 0，46 个模式全部通过，覆盖源码附件、补全上下文、参数标签和限定名导航。第 4 步已进入编译器上下文组。[原始退出码与日志](logs/development/beta3-formal-dc8-codeedit-completion/manifest.json)
  - 冻结 `dc8bb92e0` 的编译器上下文组退出 0，核对了 Gradle 离线直接、传递和项目依赖，以及 main／test 编译关联和源码根授权。随后预算导航已通过 23 组包装器，第 4 步仍在执行。[原始退出码与日志](logs/development/beta3-formal-dc8-compiler-context-budget/manifest.json)
  - 冻结 `dc8bb92e0` 的第 4 步又通过 49 组预算导航，累计 72 组。真实 CodeEdit 的调用 lambda 补全也单独退出 0。其余正式用例仍在运行。[原始退出码与日志](logs/development/beta3-formal-dc8-budget-navigation-tail/manifest.json)
  - 冻结 `dc8bb92e0` 的 98 组预算导航全部退出 0，补齐最后 26 组的原始日志。正式第 4 步随后进入 Git 子模块用例。[整组原始退出码](logs/development/beta3-formal-dc8-budget-navigation-complete/manifest.json)
  - 冻结 `dc8bb92e0` 的第 4 步已通过 Git 子模块 88 组包装器、93 项用例，覆盖分片续跑、暂存导出和目录恢复。子模块验收仍在继续。[原始退出码与日志](logs/development/beta3-formal-dc8-submodule-checkpoint/manifest.json)
  - 冻结 `dc8bb92e0` 又通过 Git 子模块 98 组、116 项，已归档累计 186 组、209 项。关联工作树预览、应用、首个文件分片和编辑器 VCS 包装器也退出 0。正式第 4 步继续运行。[新增原始退出码与日志](logs/development/beta3-formal-dc8-submodule-tail/manifest.json)
  - 冻结 `dc8bb92e0` 的关联工作树其余三个文件分片、恢复流程、传输协议、高级操作和索引等八组均退出 0。正式第 4 步继续执行其余门禁。[原始退出码与日志](logs/development/beta3-formal-dc8-linked-vcs-protocols/manifest.json)
  - 冻结 `dc8bb92e0` 的关联工作树接收流程再通过 HTTPS 21 项、SSH 24 项和 Git daemon 32 项。待应用状态及脚本路径新增两组也退出 0，正式第 4 步继续运行。[本轮原始证据](logs/development/beta3-formal-dc8-linked-transport-receive/manifest.json)
  - 冻结 `dc8bb92e0` 的脚本改名与删除均退出 0，真实无头编辑器的热重载也通过。工具实例和占位实例的修改均保留，焦点事件在源码无变化时不触发重载。正式第 4 步随后进入调试器验收。[原始退出码与日志](logs/development/beta3-formal-dc8-lifecycle-hot-reload/manifest.json)
  - 冻结 `dc8bb92e0` 的正式第 4 步整组无头检查耗时 17,235 秒，退出 0。归档 312 个调试包装器的原始日志，Debug／Release 原生库门禁和 140 个场景 UID 检查均通过。[整步退出与原始日志](logs/development/beta3-formal-dc8-stage4-complete/manifest.json)
  - 同一冻结提交的第 5 至 7 步均退出 0。Debug 与 Release 产物各通过 64 个 PCK 探针，示例游戏无头实跑零失败。其余正式步骤仍待汇总。[导出产物摘要与原始日志](logs/development/beta3-formal-dc8-exports-demo/manifest.json)
  - 冻结 `dc8bb92e0` 的第 8 步官方 .NET 对照整组退出 0，耗时 1,072 秒。记录 273 条通过标记及 676 份原始日志；官方 .NET 归档 SHA-256 和编辑器签名均通过核验。第 9 步源码分析已启动。[对照结果与日志](logs/development/beta3-formal-dc8-csharp-reference/manifest.json)
  - 冻结 `dc8bb92e0` 的第 9 步已通过 40 项编辑器检查，覆盖上下文补全、作者标签、精确参数名、包索引和预算内外接收者。整步仍在运行。[原始日志与产物摘要](logs/development/beta3-formal-dc8-analysis-checkpoint/manifest.json)
  - 同一冻结提交的第 9 步又通过 40 项，累计 80 项，覆盖精确别名、绑定接收者、运算符、协程和构造器。二进制与前一检查点一致，整步仍在运行。 [本批原始日志](logs/development/beta3-formal-dc8-analysis-tail/manifest.json)
  - 冻结 `dc8bb92e0` 的同一次官方 beta3 十步无头回归全部退出 0。第 9 步通过 115 项编辑器检查及 8 项异步导航，第 10 步通过 0、16、17 实参与回退边界。最近 main 的统一验收仍待固定新提交复验。 [十步退出码与原始日志](logs/development/beta3-formal-dc8-all-ten-steps/manifest.json)
  - 后续正式回归的 Analysis API 独立编辑器检查采用两路并行，单项时限、断言及同一探针内部会话顺序保持原样。用相同 beta3 产物对照四项实跑，串行 307 秒，两路 165 秒；选中和拒绝标记一致。 [串行与两路实跑](logs/development/beta3-formal-analysis-two-workers/manifest.json)
  - 后续正式回归的 Analysis API 工作器在一轮内只编译一次。每个请求验证并复制实际载入的工作器及锁定依赖，三类失配均被拒绝。相同 beta3 的四项 CodeEdit 对照中，24 次请求的中位耗时从 2.42 秒降至 1.70 秒，整组从 144 秒降至 138 秒。选中、拒绝和时限一致。 [原始对照和拒绝日志](logs/development/beta3-formal-analysis-prepared-helper/manifest.json)
  - 冻结 `87a9d1236` 的编译器上下文四组均退出 0，覆盖派发、作用域、实参与超预算精确拒绝。已核对与第二标签复验使用相同的原生库及编译器宿主。 [原始证据](logs/development/beta3-formal-87a9-compiler-context/manifest.json)
  - 冻结 `87a9d1236` 第 4 步的限定函数值与匿名上下文扩展两组导航退出 1，原因是 PSI 给 invoke 输出了仅用于普通 call 的接收者标记，Python 宿主因而拒绝证明。同一组原断言在本轮主线无头复验全部通过，十步整轮待继续核销。 [失败原文与修复证据](logs/development/beta3-formal-function-invoke-proof/manifest.json)
  - 第 4 步的算术导航包装器原时限为 180 秒，专项复验实际 247.3 秒退出 0。修复后正式冻结版中的整组 89 项编辑器用例均退出 0。[整组原始证据](logs/development/beta3-formal-stage4-caret-group/manifest.json) · [正式第 4 步原始记录](logs/development/beta3-formal-step4-arithmetic-regression/manifest.json) 第二标签四次未保存修订的结果见「最近已验收」。[算术与实参边界证据](logs/development/beta3-p0-round210-arithmetic-deadline-arity-preflight/manifest.json)
  - 同一冻结候选第 4 步的 Git 子模块恢复整组 178 项均退出 0。其余门禁仍按正式整轮核验。[Git 恢复整组证据](logs/development/beta3-formal-stage4-vcs-recovery-group/manifest.json)
  - 正式第 4 步的 Git 高级操作、传输协议和四个关联工作树文件分片已通过。四分片共 138 项。[退出码与原始日志](logs/development/beta3-formal-stage4-linked-file-shards/manifest.json)
  - 正式关联工作树补过 6 项重型文件操作、21 项 HTTPS、24 项 SSH 和 32 项 Git daemon。异步导航 27 项、模块可见性 9 项及次级构造器 7 项也均通过。[原始退出记录](logs/development/beta3-formal-stage4-linked-transport-and-navigation/manifest.json)
  - 正式第 4 步的 240 个作者位置远程调试用例中，游戏进程与接收器均退出 0。无头原生断点表、插件生命周期和 Debug／Release 编辑器导出专项也已通过。第 4 步最终退出 0。[原始证据](logs/development/beta3-formal-stage4-debugger-and-editor-pipeline/manifest.json)
  - 正式第 5 至 7 步的 Debug、Release 导出与无头示例项目均退出 0。两个产物各通过 64 个打包场景，所有权计数归零，已直接核对 PCK、引擎和应用内动态库摘要。[产物清单及原始日志](logs/development/beta3-formal-dual-export-and-demo/manifest.json)
  - 正式第 8 步官方 .NET 对照整组退出 0，记录 210 条通过标记及 Kotlin／C# 原始对照日志。Analysis API 与 Arity 门禁继续验收。[整组证据](logs/development/beta3-formal-csharp-reference-completed/manifest.json)
  - 正式第 9 步在 115 个 CodeEdit 用例通过后，属性导航外层 100 秒时限耗尽，整轮退出 1，当次未进入第 10 步。保留原冻结提交和原始日志。[首次整轮原始记录](logs/development/beta3-formal-analysis-stage9-timeout/manifest.json)
  - 同一冻结提交按主线已修正的 400 秒外层时限补验。四项成员属性串行组 113.8 秒退出 0，其余四组异步导航及 Arity 0、16、17 均退出 0。冻结提交十步的功能用例已验齐，最近主线的单次整轮核销仍待完成。[续跑退出码及原始证据](logs/development/beta3-formal-analysis-tail-and-arity/manifest.json)
  - Analysis API 的四个属性导航串行用例已按原断言实跑。整组复验 117.4 秒退出 0，原 100 秒上限已修正。[超时与复验](logs/development/beta3-p0-round215-analysis-property-deadline/manifest.json)
  - 提交 0e099884 的干净构建、Native 门禁、资源字典和串行导出专项通过。首次并行实跑中 Godot 在写完 PCK 后退出 -6。同一库和原参数串行复验通过。崩溃地址与锁定源码对照后指向 Godot `EditorHelp` 文档再生成线程。触发条件和 Kotlin 扩展影响待核实；macOS 拒绝调试附加，无扩展对照没有取得有效退出码。[地址核对与对照限制](logs/development/beta3-p0-export-shutdown-symbolication/manifest.json)[复验与原始故障](logs/development/beta3-p0-round221-resource-export-integrated/manifest.json)
  - 继续核对同一 SHA 的官方 C# 对照、Debug／Release 导出、Kotlin/Native 门禁及产物摘要。[验收规则](docs/SPEC.md#验收与发布) · [历史结果](docs/COMPLETED_CAPABILITIES.md#官方-beta3-无头回归历史)
- [ ] **发布整体验收产物并确认远端 SHA**。统一验收通过后更新 SPEC、能力矩阵、已具备能力及剩余待办，发布验收产物并核对对应远端提交。
- [ ] **P0-14 · Apple Silicon 远端 CI 与产物追溯**。在私有 Actions 实跑候选提交，下载该次运行的产物，核对清单、工具锁、十步结果和 Debug／Release 包摘要。 已核对 SSH 推送。GitHub CLI 在本机缺少私有 Actions 读取授权，远端运行及产物待核实。

## 最近已验收

- [x] **P0-01／02 · 推断返回值的作者成员补全**。真实 CodeEdit 在小型和 807 文件工程补全表达式体成员的推断返回值，含跨文件父接口选择。缺少父接口、扩展函数或扩展属性时拒绝补全，保留草稿和磁盘源码。 [实跑证据](logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

- [x] **P0-03 · 调试器保留复合 Array 与 Dictionary 键**。官方 beta3 无头调试在两个 Kotlin 停点通过 32 项 Watch。保留 FileAccess 独立快照和作者键的原生类型、嵌套内容、顺序和类型标签，拒绝键别名、超预算以及含对象、脚本或信号引用的复合值。 [实跑证据](logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

- [x] **P0-04／05／07 · 场景后处理的数学选项进入正式对照**。普通场景后导入与高级场景节点设置都实测六种数学值的默认值、编辑后重导入、溢出原子拒绝和注销。两条真实 glTF 工作流与伴随导入已加入正式 C# 对照，记录退出码和场景产物 SHA-256。 [实跑证据](logs/development/beta3-p0-main-inferred-members-compound-watch-post-import-math/manifest.json)

- [x] **P0-01／02 · 显式 this 和 super 接收者补全**。真实 CodeEdit 在小型和 807 文件工程补全带标签的类与扩展接收者，以及显式父接口调用的返回值。缺少精确父接口、扩展函数或属性时拒绝补全，保留草稿和磁盘源码。 [实跑证据](logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

- [x] **P0-03 · 调试器保留打包数组字典键**。官方 beta3 无头调试在两个 Kotlin 停点通过 29 项 Watch。保留空的及内容相同的不同原生 Packed 类型、文件快照型别和类型化字典值，拒绝超预算、含无效文本或缺少键型别的原始列表。 [实跑证据](logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

- [x] **P0-04／05／07 · 伴随资源导入保留数学覆盖项**。EditorImportPlugin.importCompanion 同步重导入时保留六种原生数学值。Kotlin、官方标准版与签名 C# 的九项行为一致，子资源逐字节相同。无效数学覆盖在子导入器派发前拒绝，既有产物、来源信息及回调清理已核对。正式 C# 回归新增场景格式导入和五份场景产物摘要。 [实跑证据](logs/development/beta3-p0-main-explicit-receivers-packed-watch-companion/manifest.json)

- [x] **P0-01／02 · 提前退出分支中的接收者补全**。真实 CodeEdit 在小型及 807 文件工程补全 if／when 表达式仍可返回的接收者，即使其他分支抛异常或直接返回。遗漏参与推断的精确重载、扩展函数或属性时拒绝补全，保留草稿和磁盘源文件。 [实跑证据](logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

- [x] **P0-03 · 调试器保留浮点几何字典键**。官方 beta3 无头调试在两个 Kotlin 停点通过 30 项 Watch，覆盖 FileAccess 快照和作者字典、几何键与内置类型标签，以及 Float32 舍入和正负零导致的键冲突拒绝。 [实跑证据](logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

- [x] **P0-04／05／07 · 场景格式导入保留数学选项**。EditorSceneFormatImporter 在原生场景导入设置发布和读取 Vector2、Vector2i、Vector3、Vector3i、Rect2i 与 Color。Kotlin、官方标准版和签名 C# 的共享场景行为一致，五份场景产物及 Float32 溢出、选项更新和注销清理已核对。文件导入数学选项也已纳入正式 C# 对照。 [实跑证据](logs/development/beta3-p0-main-terminating-arms-float-watch-scene-math/manifest.json)

- [x] **P0-01／02 · 函数值与 invoke 返回值补全**。真实 CodeEdit 在小型与 807 文件工程分别通过三项补全。扩展函数、扩展属性或参与解析的精确 invoke 重载超出索引预算时拒绝补全，保留未保存草稿和磁盘源文件。 [实跑证据](logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

- [x] **P0-03 · 调试器保留整数几何字典键**。官方 beta3 无头调试在 FileAccess 字节往返的真实 Kotlin 停点通过九项 Watch。Vector2i、Vector3i、Vector4i 和 Rect2i 保留类型及 32 位坐标，包括整数边界和错误键拒绝。 [实跑证据](logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

- [x] **P0-04／05／07 · 类型化导入选项保留数学值**。EditorImportPlugin 可在原生导入面板读取和修改 Vector2、Vector2i、Vector3、Vector3i、Rect2i 与 Color。Kotlin、官方标准版和签名 C# 对照生成的三个 PNG 逐字节一致。无效类型或非有限分量保留上次成功产物，超出 Float32 的声明拒绝发布，验证注销清理及高级场景导入边界。 [实跑证据](logs/development/beta3-p0-main-lexical-invoke-integral-watch-import-math/manifest.json)

- [x] **P0-01／02 · 尾随和命名 lambda 调用结果补全**。真实 CodeEdit 在 807 文件工程中补全限定调用的尾随和具名 lambda 结果。精确变换重载、扩展函数或扩展属性超出预算时返回空菜单，草稿和磁盘内容保留。 [实跑证据](logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

- [x] **P0-03 · 调试器保留 Translation 文本数组键**。真实 Translation.messages 工作流在两个作者断点通过 15 项 Watch 检查。键和单元内容纳入共享预算，重复、嵌套、不可安全读取的数组或无效文本使整份预览拒绝展开。项目翻译数据保持正常。 [实跑证据](logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

- [x] **P0-04／05／07 · 清除指定骨骼分组的纹理**。`SkeletonProfile.setTexture(groupIdx, null)` 清除一个分组的纹理并释放旧引用，保留相邻分组，向 BoneMap 转发变更。原生 Inspector 属性、只读配置保护和两种资源格式保存重载通过。Kotlin 与官方 C# 的 13 项结果一致。 [实跑证据](logs/development/beta3-p0-main-callback-results-array-watch-profile-texture/manifest.json)

- [x] **P0-01／02 · 显式泛型和 vararg 展开结果补全**。真实 CodeEdit 在 807 文件工程中补全显式类型实参的调用与展开调用结果。类型别名、精确重载或扩展候选超出预算时返回空菜单，未保存草稿和磁盘文件均保留。 [实跑证据](logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

- [x] **P0-03 · 调试器保留原生 Color 字典键**。真实 DPITexture 调色映射断点保留 Color 键类型与 Alpha 区分。两个作者断点和 13 项 Watch 通过，Float32 舍入或正负零导致键重合时拒绝整份预览，原有资源及图像状态保持正常。 [实跑证据](logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

- [x] **P0-04／05／07 · 恢复指定子树的默认多人游戏接口**。`SceneTree.setMultiplayer(null, rootPath)` 清除指定子树的覆盖并恢复继承。同级子树的接口、重新绑定和旧引用释放通过；空路径的默认接口清除仍由引擎拒绝。Kotlin 与官方 C# 的 11 项结果一致，覆盖率门禁通过。 [实跑证据](logs/development/beta3-p0-main-generic-spread-color-watch-multiplayer-reset/manifest.json)

- [x] **P0-01／02 · 带解构和提前退出的接收者补全**。真实 CodeEdit 在 806 文件工程验证分支解构结果、Elvis 提前 return 或 throw，以及 catch 直接重抛后的补全。候选闭包不足时返回空菜单，未保存草稿与磁盘内容均保留。 [实跑证据](logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

- [x] **P0-03 · 调试器保留混合标量字典键**。真实 Mesh LOD 断点验证有限浮点键与整数、布尔和空键各自保留类型。探针覆盖两个作者断点与 23 项 Watch，浮点别名与非有限键使整份快照拒绝展开，运行时网格不变。 [实跑证据](logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

- [x] **P0-05／07 · AStar 代价回调遵守原生 Float32 位宽**。官方 beta3 无头实测 AStar2D、AStar3D 与 AStarGrid2D。有限 Double 若窄化为无穷，回调退回引擎的原有距离或预设启发函数。可表示值和显式非有限值沿用官方 C# 行为，三类脚本卸载后原生路径恢复。 [实跑证据](logs/development/beta3-p0-main-receiver-exits-scalar-watch-astar-cost/manifest.json)

- [x] **P0-04／05 · API 覆盖率门禁核对可空签名**。按历史声明逐一核对 56 个已有验收依据的可空参数，维持 166 个类型化数组成员的原有检查。56 个回退、同一方法的其他参数变化和未批准成员变化均被捕获。完整覆盖率门禁退出 0，引擎实跑产物的 API 摘要与生成清单一致。 [实跑证据](logs/development/beta3-p0-api-nullable-coverage-gate/manifest.json)

  同一候选的脚本生成器整组复验退出 0。288 个拒绝用例、28 个正向或重写用例通过；错误声明未覆盖上次正常部署，恢复构建后的原生库摘要一致。 [原始证据](logs/development/beta3-p0-main-generator-regression-complete/manifest.json)

- [x] **P0-01／02 · 带局部 val 的分支结果补全**。真实 CodeEdit 在 806 文件的工程中验证 if、when 主体绑定与 try/catch 的块结果接收者。成员、继承成员、扩展函数与扩展属性均按候选闭包补全，遗漏候选时返回空菜单，草稿和磁盘文件保全。 [实跑证据](logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

- [x] **P0-03 · 调试器保留 StringName 与 NodePath 字典键**。真实作者断点的 Watch 保留命名资源组和路径资源组字典键的原生类型。键归一化碰撞、String 与 StringName 同名及超过预览预算时拒绝整份快照。正常资源读写及原有打包数组局部值仍通过。 [实跑证据](logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

- [x] **P0-04／05／07 · 选择性清除 2D 与 3D CPU 粒子曲线**。`CPUParticles2D` 与 `CPUParticles3D` 的 `setParamCurve(parameter, null)` 只清除指定参数的曲线，释放旧引用并保留其他曲线。保存重载、重新绑定及释放通过，Kotlin 与官方 C# 的 16 项检查一致。 [实跑证据](logs/development/beta3-p0-main-scoped-results-watch-keys-cpu-curves/manifest.json)

- [x] **P0-01／02 · 带非空断言、下标和类型转换的接收者补全**。真实 CodeEdit 在大型项目中按推断类型补全 `!!`、下标、`as` 和 `as?` 的接收者，保留未保存文本，并在候选超出索引预算时拒绝给出未证实的扩展成员。 [实跑证据](logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

- [x] **P0-03 · 调试器保留嵌套打包数组的类型**。真实 Ogg 导入断点的 Watch 可以读取预算内的原生打包字节数组，超过共享预算时拒绝展开，导入状态和原有打包数组 setter 快照保持正常。 [实跑证据](logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

- [x] **P0-04／05／07 · 清除 Shader 的指定默认纹理槽**。`Shader.setDefaultTextureParameter(name, null, index)` 清除指定槽并释放旧引用，保留相邻槽。重新绑定和 Shader 保存重载边界均通过，Kotlin 与官方 C# 的九项结果一致。 [实跑证据](logs/development/beta3-p0-main-operator-menus-packed-watch-shader-defaults/manifest.json)

- [x] **P0-01／02 · 带花括号的 if 和 when 结果补全**。在大型项目的真实 CodeEdit 中，单值分支块按 Kotlin 类型推断提供匹配成员。保留原有无花括号对照、候选遗漏拒绝和未保存内容。 [实跑证据](logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

- [x] **P0-03 · 无效位置索引的 Watch 避免提前读取 getter**。真实终端 Watch 验证应失败的越界位置表达式不执行无关 getter。有效索引、布尔表达式、字符串以及正常成员读取仍按官方表达式规则处理。 [实跑证据](logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

- [x] **P0-04／05／07 · 清除粒子材质参数的曲线**。`ParticleProcessMaterial.setParamTexture(parameter, null)` 清除指定参数曲线并更新原生属性状态，释放旧资源。安装、参数隔离、回退、重绑及保存重载等无头编辑器行为与官方 C# 一致。 [实跑证据](logs/development/beta3-p0-main-block-menu-watch-position-particle-curve/manifest.json)

- [x] **P0-01／02 · try/catch 结果的成员补全**。真实 CodeEdit 在预算外项目中按 Kotlin 编译器证明 try/catch 结果类型，再发布匹配成员。保留超限和不完整候选的拒绝，以及未保存缓冲区和磁盘内容。 [实跑证据](logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

- [x] **P0-03 · 调试器预览 ULong 键行字典**。终端 Watch 读取类型明确的 ULong 键行字典。Godot INT 范围内的键保留整数类型，宽键用精确十进制文本显示，可按相应类型索引。保持真实调用的无符号位和通用 Map 的拒绝契约。 [实跑证据](logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

- [x] **P0-04／05／07 · Theme 资源条目的空占位**。Theme 的字体、图标、样式和音频条目可清除资源而保留槽位。验证实际主题回退、旧引用释放和保存重载，Kotlin 与官方 C# 的真实无头行为一致。 [实跑证据](logs/development/beta3-p0-main-try-menu-ulong-keys-theme-slots/manifest.json)

- [x] **P0-02 · 跨行及注释分隔的全限定工厂导航**。CodeEdit 从 Kotlin 语法结构提取普通全限定工厂路径，空白、折行和块注释不会改变跳转。保留精确候选闭包、拒绝控制以及第二标签隔离。 [实跑证据](logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

- [x] **P0-03 · 调试器预览 Float32 容器实参**。终端 Watch 与 Kotlin 实际调用使用一致的 Float32 舍入。嵌套数组和字符串键行字典在方法入口按同一有界规则预览，超预算继续拒绝；原 ULong 行和成员 Watch 回归通过。 [实跑证据](logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

- [x] **P0-04／05／07 · 清除 TreeItem 列的字体和样式**。TreeItem 每列可单独清除自定义字体和样式，其他列继续保持原有引用。同列重绑和 Tree 销毁时释放资源，真实无头编辑器的七项结果与官方 C# 一致。 [实跑证据](logs/development/beta3-p0-main-factory-layout-float32-tree-theme/manifest.json)

- [x] **P0-02 · 全限定工厂接收者导航**。超预算源码中的包全限定普通工厂按显式返回类型和完整候选闭包跳转。20 个真实 CodeEdit 目标及第二标签隔离通过，遗漏重载、推断返回类型和根遮蔽仍拒绝。 [实跑证据](logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

- [x] **P0-03 · 复合 Watch 的 Unicode 标识符边界**。复用 Godot 的 Unicode 标识符规则。汉字前后缀、组合附标和辅助平面码点都能正确区分。3 个实际停点和 41 次 Watch 通过，原本 3 次无关 getter 读取降为 0。 [实跑证据](logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

- [x] **P0-05／07 · 清空当前检查的场景节点**。EditorInterface.editNode(null) 清空实际 Inspector 并解除旧节点的属性列表通知，原节点继续存活且可检查另一节点。清空相关六项、原有十四项及回调序列在官方 C# 与 Kotlin 一致。 [实跑证据](logs/development/beta3-p0-main-qualified-factory-unicode-watch-edit-node/manifest.json)

- [x] **P0-02 · 同包跨文件工厂导航**。源码超预算时，真实 CodeEdit 通过完整同包候选和显式返回类型匹配 Int／Any 重载。18 个目标与第二标签隔离通过，候选缺失及推断返回类型继续拒绝。 [实跑证据](logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

- [x] **P0-03 · 调试器预览 ULong 容器实参**。方法入口的嵌套列表和字符串键字典按 ULong 解释值，超出 Godot 有符号整型范围的值以精确十进制文本显示。通过实际终端 Watch 核对空值、预览预算和底层传输。复合 Watch 的临时 Expression 构造引用随求值释放，同一回归的泄漏从 17 个降为 0。 [实跑证据](logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

- [x] **P0-05／07 · 旧 Dock 标签图标可清除**。Kotlin 的 EditorPlugin 可为已注册的旧 Dock 标签清除图标。实际标签的安装、清除、纹理释放、重绑、解绑和移除共六项与官方 C# 一致。 [实跑证据](logs/development/beta3-p0-main-package-factory-unsigned-rows-dock/manifest.json)

- [x] **P0-02 · 同一编辑缓冲区的顶层工厂导航**。源码超预算时，真实 CodeEdit 对当前草稿中具有显式返回类型的工厂按具名实参选择 Int 或 Any 重载。16 个正式目标、错误实参拒绝、缺精确返回类型拒绝和第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

- [x] **P0-03 · 暂停中的 Kotlin getter 避免重复执行**。从 Kotlin 内部进入 getter 断点时，裸 Watch、self 限定 Watch、Members 及调用者帧均不再重新执行该 getter。5 个停点通过，验证外部入口、不同实例和同名扩展负控。 [实跑证据](logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

- [x] **P0-04／05／07 · 自定义 Inspector 属性行解绑和重绑**。Kotlin 公开绑定允许清除 EditorProperty 的对象、底部编辑控件和标签引用。真实属性行的解绑、旧对象和控件释放、布局展开与回退及重新绑定，共六项与官方 C# 一致。 [实跑证据](logs/development/beta3-p0-main-local-factory-getter-inspector/manifest.json)

- [x] **P0-02 · Gradle 源集的别名工厂导航**。Gradle 源集间经 `as` 导入的工厂调用在带括号和具名实参时保留精确候选。281 文件真实 CodeEdit 从 4/5 恢复到 5/5，缺少窄工厂或精确成员仍拒绝。正式 14 个目标和第二标签隔离均通过。 [实跑证据](logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

- [x] **P0-03 · 调试器读取整数键 Map**。远程调试 Locals 和 Watch 保留标准 Kotlin Map 的有符号整数键和字符串键，区分 `9` 与 `"9"`。四个读取停点和四个边界停点通过，超界、无符号键和转换后冲突的键继续拒绝，原有属性容器 Watch 回归通过。 [实跑证据](logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

- [x] **P0-04／07 · Inspector 属性剪贴板的资源引用**。官方 Kotlin 与 C# 无头流程的 11 项结果一致。脚本取得独立资源引用，覆盖剪贴板后仍可读取，支持显式释放和退出清理。旧无参读取仍拒绝资源。通过公开接口设置剪贴板并提交实际 Inspector 属性，验证应用后仍由引擎持有的引用。 [实跑证据](logs/development/beta3-p0-main-factory-map-clipboard/manifest.json)

- [x] **P0-02 · Gradle 源集中的展开实参链式导航**。280 文件项目的 CodeEdit 从 1/5 提升到 5/5。四种展开实参都定位到 Gradle 源集中的精确声明。私有、歧义、错误实参与遗漏窄重载仍拒绝，第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

- [x] **P0-05 · 高级导入子资源选项使用结构化声明**。实际 glTF 高级导入验证显示、保存、重导入与同级保全。重复键及超宽用法整表拒绝，恢复和注销通过。Kotlin 与官方 C# 十项结果一致。 [实跑证据](logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

- [x] **P0-03 · 引擎访问 Kotlin 属性时进入作者断点**。官方终端四个停点通过，其中三个由外部引擎读写触发。不同实例分别定位，错误值拒绝，调试器查看暂停中的 getter 不再递归读取。原有访问器和 Watch 回归通过。 [实跑证据](logs/development/beta3-p0-main-gradle-spread-accessors-scene-options/manifest.json)

- [x] **P0-02 · 大型项目普通扩展函数的源码导航**。279 文件的真实 CodeEdit 跳转从 2/5 提升到 5/5，覆盖显式 this 和继承属性链。隐式与上下文接收者仍通过，私有、歧义和精确声明遗漏仍拒绝，第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

- [x] **P0-05 · 场景后导入插件注册结构化选项**。真实 glTF 导入回调发布经过验证的默认值。重导入使用导入配置的覆盖值，重复键和超宽用法整批拒绝，注销释放通过。Kotlin 与官方 C# 七项结果一致，各生成三个场景产物。 [实跑证据](logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

- [x] **P0-03 · 固定无符号集合的真实调试值**。六个远程停点与六次 Watch 均通过。引擎 PackedInt64Array 显示为 Kotlin UByte 列表，过 64 项仅拒绝预览，错型和无符号越界拒绝，ULong 在 Variant 可表达范围内保持精确。 [实跑证据](logs/development/beta3-p0-main-extension-unsigned-scene-options/manifest.json)

- [x] **P0-04 · 动画方法轨关键帧可拆离并重放**。快照保留方法 StringName、时间、过渡、打包实参和资源引用。删除源关键帧后，实际 AnimationPlayer 在目标动画及两种重载格式中回调。Kotlin 与官方 C# 六项结果一致。 [实跑证据](logs/development/beta3-p0-main-direct-profiler-method-keys/manifest.json)

- [x] **P0-03 · 性能分析计入已核验的 Kotlin 直接调用**。远程分析显示七个声明，包含具名参数三次、已捕获异常一次、同一声明经引擎和 Kotlin 直接调用各一次。外层自耗时排除子调用。保留直接调用断点、旧逐帧和启停行为。 [实跑证据](logs/development/beta3-p0-main-direct-profiler-method-keys/manifest.json)

- [x] **P0-02 · 回调前缀表达式的源码导航**。282 文件项目的真实 CodeEdit 从 1/5 提升到 5/5，前缀逻辑取反和一元正负都可跳到正确成员和重载。增减更新、无法证明的目标仍拒绝，第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

- [x] **P0-04 · 物理形状数据保留打包类型**。二维凸多边形点保持 PackedVector2Array，三维高度图保持 PackedFloat32Array。数据可直接用于复制形状，释放源 RID 后克隆射线仍命中，释放克隆后不再命中。Kotlin 与官方 C# 五项行为一致。 [实跑证据](logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

- [x] **P0-03 · 性能分析按继承方法的声明归并**。官方远程逐帧与累计统计合并同一声明。普通容量下继承调用为 3 次，受限时为 99 次，两个独立覆写仍分别可见。保留工作线程、嵌套自耗时和启停的既有验收。 [实跑证据](logs/development/beta3-p0-main-callback-prefix-profiler-physics/manifest.json)

- [x] **P0-02 · 回调内迭代变量的源码导航**。281 文件项目的真实 CodeEdit 跳转从 1/5 提升到 5/5，覆盖作者回调中的 for、同循环 break 和 continue，以及实际迭代元素的重载。while、标签跳转、缺失精确迭代器等仍拒绝。第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

- [x] **P0-04 · 完整保留网格变形目标的打包槽**。Mesh、ImporterMesh 和 RenderingServer 三个真实读取入口保持打包类型。移植两个命名目标，在源网格清空后验证快照、拓扑、双格式重载和释放。Kotlin 与官方 C# 六项结果一致。 [实跑证据](logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

- [x] **P0-03 · 作者局部集合共享调试预算**。远程调试的八个停点和八次 Watch 通过。普通 Locals 在嵌套集合超过共享项数预算时返回提示，保留预算内值、packed 类型以及对自定义集合的拒绝。访问器、已转换入参和数学行回调通过对照。 [实跑证据](logs/development/beta3-p0-main-callback-loop-budget-morph/manifest.json)

- [x] **P0-02 · 带局部早退的回调导航**。Kotlin 作者回调允许按当前消费调用的标签局部早退。超预算 CodeEdit 用例从 1/5 提升到 5/5，覆盖早退后的调用、返回表达式内调用和 Unit 裸早退。外层、缺失标签及精确候选缺失仍拒绝，第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

- [x] **P0-04 · MeshDataTool 顶点、边与面元数据快照**。编辑并提交网格后保留实际拓扑。工具清空后仍可使用含打包值及 RefCounted 的快照，双格式保存重载核对几何，三类引用均释放。Kotlin 与官方 C# 六项结果一致。 [实跑证据](logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

- [x] **P0-03 · 终端 Watch 区分成员输入和选择器**。官方终端三个停点和 33 次 Watch 通过。嵌套字典、带空格选择器和同名方法标签不会额外读取当前帧属性。裸成员、位置参数、异常和此前短路预读保留。 [实跑证据](logs/development/beta3-p0-main-local-return-watch-meshdata/manifest.json)

- [x] **P0-02 · 显式导入的顶层回调导航**。281 文件的真实 CodeEdit 跳转从 1/5 提升到 5/5，跨包显式导入与重命名导入均按回调参数跳到确切重载。歧义、私有、遮蔽及缺少精确候选时拒绝，第二标签隔离及草稿、光标和磁盘保全通过。 [实跑证据](logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

- [x] **P0-05 · 清空五个骨架衰减曲线入口**。SpringBone 四个有效关节值恢复标量，BoneTwist 断开 Curve 后保留手工权重。官方 C# 与 Kotlin 七项一致，含相邻骨链、双格式重载和释放。 [实跑证据](logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

- [x] **P0-03 · 终端 Watch 只读取相关 Kotlin 成员**。官方终端三个停点与 22 次 Watch 通过。单个 getter 每次求值只读取一次，常量、字符串、无关局部值和解析失败不会读取无关成员。保留位置输入、异常和遮蔽行为。有效复合表达式仍可能预读所引用成员。 [实跑证据](logs/development/beta3-p0-main-imported-watch-skeleton/manifest.json)

- [x] **P0-02 · 操作符表达式中的处理器导航**。保留加号和区间操作符右侧绑定成员引用的准确消费签名。281 文件真实 CodeEdit 跳转由 1/5 提升到 5/5，超预算时仍跳到确切重载，私有、歧义和精确候选遗漏继续拒绝。第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

- [x] **P0-04 · OptionButton 清图标并保留选项资源**。插入空图标和清除当前选项图标会同步原生菜单与按钮。有主读回保留 packed 格式和资源引用。Kotlin 与官方 C# 七项结果一致，覆盖真实快捷键选中、双格式重载和引用释放。 [实跑证据](logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

- [x] **P0-03 · 调试器显示固定集合形参的实际 Kotlin 值**。Godot PackedInt64Array 转为 Kotlin List 后，Watch 与局部变量显示 List。正文中的 List 和 Map 更新可见，调用者的 Variant 保持原样。远程核对 14 个停点、10 次 Watch，覆盖 StringName、64 项上限、错型和动态 Variant。 [实跑证据](logs/development/beta3-p0-main-operator-fixed-option/manifest.json)

- [x] **P0-02 · 解构回调参数上的源码导航**。282 文件真 CodeEdit 跳转从 1/5 到 5/5，小工程既有五项结果相同。缺少分量、目标私有或歧义、候选闭包不完整仍拒绝。草稿、光标、磁盘和第二标签隔离通过。 [实跑证据](logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

- [x] **P0-04 · CodeEdit 诊断栏清图标与有主元数据**。增删行后图标、诊断和选区跟随。允许显式清除图标，打包 Int32 与重复 Resource 引用保持类型和所有权。官方 C# 与 Kotlin 七项结果一致，含双格式重读和释放。 [实跑证据](logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

- [x] **P0-03 · 调试器查看不透明 Kotlin 值时保留作者副作用顺序**。官方远程调试核对四个停点和两次 Watch。普通对象及抛异常的自定义格式化均显示稳定类型，作者显式格式化只执行一次。终端 lazy 三个断点、异常作用域和已有集合回归通过。 [实跑证据](logs/development/beta3-p0-main-destructure-opaque-gutter/manifest.json)

- [x] **主线联合复验 · 显式泛型回调、集合变参、GraphNode 端口与 Git 分支**。干净提交 `8dfd799d5` 的官方 beta3 无头复验通过。四项改动、关联 tracker、两项原有调试边界及第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。GraphNode 的 C# 和 Kotlin 六项行为一致。 [实跑证据](logs/development/beta3-p0-main-generic-collections-graph-branch/manifest.json)

- [x] **P0-03 · 调试器显示标准 List 和 Map 的变参**。公开 Kotlin 方法接收标准集合变参时，官方无头核对 16 个停点和 9 次 Watch，可查看原生类型及方法体里的实参更新。共享预算下 64 项通过、65 项及超长文本整组拒绝。错型、借用 Callable 与自定义集合保持原有边界。 [实跑证据](logs/development/beta3-p0-main-generic-collections-graph-branch/manifest.json)

- [x] **P0-06 · 超限本地分支比较保留已核验的提交**。官方 beta3 实际工具菜单保留两侧提交 SHA，并明确说明补丁超限省略。临时输出触及上限时同样省略，不显示半截补丁。无效 UTF-8 仍拒绝，重命名与关联 tracker 回归通过。 [实跑证据](logs/development/beta3-p0-local-branch-budget-headings/manifest.json)

- [x] **P0-02 · 显式泛型回调里的源码导航**。真实 Kotlin 限定回调带显式类型实参时，保留泛型及回调消费签名，支持具名回调与嵌套项目类型。283 文件 CodeEdit 从 1/5 提升到 5/5。私有、歧义、缺失类型或遗漏精确方法和消费声明时继续拒绝，保全草稿和磁盘。 [实跑证据](logs/development/beta3-p0-generic-callback-navigation/manifest.json)

- [x] **P0-04 · GraphNode 端口图标与有主元数据**。左右端口可清空自定义图标，有主读取保留打包 Float32 和重复 RefCounted 的唯一所有权。官方普通版、C# 和 Kotlin 六项结果一致，覆盖真实连线、端口样式、两种场景格式、运行时元数据和释放。越界与旧无主读取仍拒绝。 [实跑证据](logs/development/beta3-p0-graph-port-resources/manifest.json)

- [x] **主线联合复验 · 中缀回调、值类型变参、标签图标与 Git 分叉**。干净提交 `5b9d923d7` 的官方 beta3 无头复验通过。四项改动、Git 发布拒绝对照及第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。标签图标的 C# 与 Kotlin 八项行为一致。 [实跑证据](logs/development/beta3-p0-main-infix-rest-tab-tracker/manifest.json)

- [x] **P0-06 · 超预算 Git 分叉保留关系预览**。官方 beta3 实际菜单确认，已核验的非快进分叉在补丁超限时仍显示分叉与补丁省略。两种应用入口保持拒绝。真实索引、引用和工作区保持原状，八项原有应用回归通过。 [实跑证据](logs/development/beta3-p0-divergent-tracker-budget/manifest.json)

- [x] **P0-03 · 调试器保留 Godot 值类型的变参数组**。从引擎调用 Kotlin 时，NodePath、StringName 和 16 种已验数学值变参在声明及方法体中显示为对应的 Godot 类型。官方无头四组核对 26 个停点和 21 次 Watch，Vector2 数组写入后立即显示新值。超限、错型、Callable 和借用对象保持受控拒绝，旧标量变参及固定实参回归通过。 [实跑证据](logs/development/beta3-p0-main-infix-rest-tab-tracker/manifest.json)

- [x] **P0-04 · TabBar 与 TabContainer 图标槽清空**。四个图标写入入口支持原生空值。官方普通版、C# 和 Kotlin 的八项行为一致，覆盖重排、选择、兄弟标签、布局、两种场景格式和引用释放。超宽索引在调用前拒绝。 [实跑证据](logs/development/beta3-p0-tab-null-icons/manifest.json)

- [x] **P0-02 · Kotlin 中缀 DSL 的绑定回调导航**。直接传给真实 Kotlin 中缀函数的绑定方法引用使用消费签名确定重载。281 文件项目从 1/5 恢复为 5/5。普通函数误用、双接口歧义、不可见或遗漏精确声明时继续拒绝，草稿、磁盘和光标保持完好。 [实跑证据](logs/development/beta3-p0-infix-callback-reference/manifest.json)

- [x] **主线联合复验 · 函数类型导航、索引回调、实参调试与随机音频**。干净提交 `e4b21ac5d` 的官方 beta3 无头复验通过。三组源码导航、四组固定参数探针、随机音频和第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。随机音频的 C# 与 Kotlin 八项行为一致。 [实跑证据](logs/development/beta3-p0-main-indexed-fixed-randomizer/manifest.json)

- [x] **P0-02 · 索引读写里的回调重载导航**。大型项目中，Kotlin 直接把绑定方法引用传给索引 get，或作为简单 set 的右侧值时，跳转按各自的调用类型选择目标。279 文件 CodeEdit 从 1/5 提升至 5/5。缺少精确方法或索引操作符时拒绝，保留缓冲区、光标和磁盘。正式回归退出 0。 [实跑证据](logs/development/beta3-p0-indexed-callback-reference/manifest.json)

- [x] **P0-03 · 调试器显示 Kotlin 固定参数的实际执行值**。Godot 传入的数值和字符串按 Kotlin 方法实际使用的精度与类型显示。官方无头验证 23 个停点、18 次 Watch 和七项相邻回归。超宽数值仍被引擎拒绝，动态 Variant 类型保全。 [实跑证据](logs/development/beta3-p0-engine-call-fixed-formals/manifest.json)

- [x] **P0-04 · 随机音频带权空槽和顺序试听**。AudioStreamRandomizer 支持插入和清空带权空槽，保留其他音轨和既有权重。官方普通版、C# 和 Kotlin 的八项结果一致，覆盖顺序播放跳空、全空不播放、两种资源存读和旧引用释放。超宽索引在调用引擎前拒绝，三项正式门禁均通过。 [实跑证据](logs/development/beta3-p0-randomizer-null-streams/manifest.json)

- [x] **主线联合复验 · 信号回调跳转、引擎调用参数调试与网格表面往返**。干净提交 `c47c238fb` 的官方 beta3 无头复验通过。信号回调跳转、五组调试参数、网格表面与第二标签隔离均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。网格复验覆盖超宽骨号及有限浮点溢出，错值在替换前拒绝。C# 与 Kotlin 的六项网格工作流结果一致。 [实跑证据](logs/development/beta3-p0-main-direct-callback-bindings-mesh/manifest.json)

- [x] **P0-03 · Godot 调用 Kotlin 时的默认值和标量变参调试**。正式无头调试器验证省略标量和 Vector2 默认值、显式零值与 NIL，以及受支持的标量变参。变参在方法体中修改后，远程局部变量和 Watch 显示新值。错型及超限保持拒绝，五组正式探针核对 34 个停点和 8 次 Watch 求值，覆盖声明、主体单步及调用者恢复。 [实跑证据](logs/development/beta3-p0-main-direct-callback-bindings-mesh/manifest.json)

- [x] **P0-04 · 网格表面精确打包数组往返**。SurfaceTool、ImporterMesh 和 ArrayMesh 保留原生 packed 槽类型，同时保留原 List 接口。官方普通版、C# 与 Kotlin 的六项行为一致，覆盖 Float32 自定义槽、网格拓扑、文本与二进制资源重载及引用释放。Kotlin 在清理现有网格前拒绝错型、长度错误及越界索引，三项专项均退出 0。 [实跑证据](logs/development/beta3-p0-packed-mesh-surfaces/manifest.json)

- [x] **P0-02 · 信号 connect 的直接绑定方法引用导航**。官方 beta3 的 276 文件 CodeEdit 由 1/5 提升至 5/5。真实信号的普通参数、具名参数和属性链接收者均跳到 SignalArgs 重载，独立消费者仍跳到 String 重载。私有处理器、错误 owner 及只剩 Any 回退时继续拒绝。小项目、未保存缓冲区、磁盘及既有 typed-val 正式回归均通过。 [实跑证据](logs/development/beta3-p0-direct-signal-reference/manifest.json)

- [x] **主线联合复验 · 捕获重抛导航、成员判断调试、精灵空帧与 Git 重命名**。干净提交 `e97738829` 的官方 beta3 无头复验通过。四项改动、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](logs/development/beta3-p0-main-rethrow-contains-sprite-renames/manifest.json)

- [x] **P0-04 · SpriteFrames 可定时播放的空白帧**。SpriteFrames 支持插入和替换空纹理帧。官方普通版、C# 与 Kotlin 对照的九项结果与三个播放序列一致。空白帧保持时长，活动播放位置、相邻帧及索引保全，文本和二进制资源往返后仍可播放。超宽索引在派发前拒绝。三项正式门禁均退出 0。 [实跑证据](logs/development/beta3-p0-sprite-blank-frames/manifest.json)

- [x] **P0-03 · 私有值 contains 的跨行断点与单步**。同文件私有最终值的 Long→Boolean contains 在有精确作者行的 in、!in 与显式调用中支持独立帧。官方 beta3 三项专项验收了 16、24 和 7 个停点。保留接收者与实参求值顺序、短路、副作用、异常和调用者恢复，9 项相邻回归退出 0。 [实跑证据](logs/development/beta3-p0-script-value-contains-frames/manifest.json)

- [x] **P0-06 · 分支和跟踪分支的大文件重命名预览**。在官方 beta3 的实际工具菜单中，15,000 行不变文件的重命名在差异预算内展示，并保留相似重命名的实际改行。普通超限差异仍按既有规则拒绝或省略。索引、引用和工作区保持原状，工作树六组回归全部通过。 [实跑证据](logs/development/beta3-p0-vcs-bounded-rename-previews/manifest.json)

- [x] **P0-02 · catch 直接重抛时的 try 结果导航**。catch 只重抛其异常绑定时，导航保留异常类型和所有恢复臂的候选闭包，由 Kotlin 编译器确定结果类型及重载。277 文件 CodeEdit 从 1/5 恢复为 5/5。缺少异常类型或确切恢复方法、以及无法证明的抛出继续拒绝。正式 try 专项通过，未保存内容及磁盘保全。 [实跑证据](logs/development/beta3-p0-catch-rethrow-navigation/manifest.json)

- [x] **主线联合复验 · 复合结果补全、一元运算调试、图标清空与冲突预览**。干净提交 `577ddc261` 的官方 beta3 无头复验通过。四项改动、原生 Git 普通差异、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](logs/development/beta3-p0-main-branch-sign-icons-conflict/manifest.json)

- [x] **P0-04 · 列表、菜单和树条目的图标清空**。ItemList、PopupMenu 及 TreeItem 的图标写入支持传空，含 TreeItem 覆盖图标。官方普通版、.NET 和 Kotlin 七项行为一致，保留选择、勾选和兄弟图标，旧贴图引用正确释放。超宽索引在调用前拒绝，三项正式门禁通过。 [实跑证据](logs/development/beta3-p0-ui-item-icon-clear/manifest.json)

- [x] **P0-03 · 私有自定义值的一元加减调试帧**。同文件私有最终值的一元加减在返回原类型时支持独立调试帧。官方 beta3 实测括号多行前缀、显式调用、22 个普通停点和 33 个单步停点，确认异常步出和调用方恢复。值对象仍由 Kotlin 持有。13 项专项及相邻复验退出 0。 [实跑证据](logs/development/beta3-p0-script-value-sign-frames/manifest.json)

- [x] **P0-06 · 已编辑未暂存的 Git 冲突预览**。工作区已手工解冲突且内容等于共同祖先或己方时，原生面板改用仍有真实差异的另一索引阶段。官方 beta3 实跑六个文件、12 个 Split 与 Unified 视图，四个曾为空的预览准确显示手工编辑结果，不复写冲突标记。工作区、索引、合并状态和引用保全，空白与 19 项相邻编辑器检查通过。 [实跑证据](logs/development/beta3-p0-vcs-edited-conflict-preview/manifest.json)

- [x] **P0-01 · Elvis、if 和 when 结果的成员补全**。选项可从每个分支均具备词法值证明的复合接收者产生。806 文件 CodeEdit 用例从 1/5 恢复为 5/5，覆盖窄型和公共父类型，以及完整 if 与 when。遗漏精确属性或扩展时拒绝，未保存文本和磁盘保全。正式预算组与长缓冲跳转均通过。 [实跑证据](logs/development/beta3-p0-conditional-result-menu/manifest.json)

- [x] **主线联合复验 · 方法结果补全、自定义值调试、建模材质与 Git 冲突**。干净提交 `40815d330` 的官方 beta3 无头复验通过。四项改动、原生 Git 普通差异、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](logs/development/beta3-p0-main-method-not-material-conflict/manifest.json)

- [x] **P0-04 · 程序化建模工具的空材质**。SurfaceTool 与 MeshDataTool 的 setMaterial 支持传空清除待提交表面的材质。官方普通版、.NET 和 Kotlin 验证重复提交、几何保全、旧网格持有与释放、双格式回读及工具复用。Material 错型继续在编译期拒绝。三项正式门禁通过。 [实跑证据](logs/development/beta3-p0-builder-material-clear/manifest.json)

- [x] **P0-03 · 私有自定义值的 Boolean not 调试帧**。同源私有最终值的 Boolean not 支持多行作者前缀与显式调用的独立栈帧。官方 beta3 实测 10 个普通和 15 个单步停点，确认短路、求值一次和异常步出。值对象留在正常 Kotlin 调用中，调试器只持有活跃脚本所有者。十项专项和邻接复验通过。 [实跑证据](logs/development/beta3-p0-script-value-not-frames/manifest.json)

- [x] **P0-06 · 原生 Git 冲突的工作区差异预览**。非空的未合并工作区差异按实际索引阶段比较，优先选共同祖先，无祖先时选择现有一侧。官方 beta3 原生面板实跑双方修改、双方新增和两种修改／删除的 Split 与 Unified，引擎从折叠为标题或空内容恢复到八个有效视图。工作区、索引、合并状态和引用保全，空白及相邻 19 项检查均退出 0。 [实跑证据](logs/development/beta3-p0-vcs-native-conflict-preview/manifest.json)

- [x] **P0-01 · 有界方法调用结果的成员补全**。值接收者经普通或安全方法调用后可按实参重载补全返回类型。809 文件 CodeEdit 从 1/5 恢复为 5/5，覆盖具名、Int 与 String 实参。遗漏精确方法或实际扩展时仍拒绝，未保存文本和磁盘保全。正式预算组和相邻长缓冲用例退出 0。 [实跑证据](logs/development/beta3-p0-method-result-menu/manifest.json)

- [x] **主线联合复验 · 属性链补全、默认值调试、三维导航与原生 Git 差异**。干净提交 `64607e775` 的官方 beta3 无头复验通过。四项改动、第二标签隔离和场景 UID 校验均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要一致。 [实跑证据](logs/development/beta3-p0-main-receiver-default-navigation-metadata/manifest.json)

- [x] **P0-04 · 三维导航源的类型化索引三角形**。Kotlin 可一次追加经核验的顶点与局部三角形索引。官方普通版、.NET 和 Kotlin 的工序结果一致，验证两批索引偏移、真实烘焙及跨接缝寻路、两格式重载和资源释放。Kotlin 八类无效输入整批拒绝，原几何保持，三项正式门禁均通过。 [实跑证据](logs/development/beta3-p0-nav-indexed-source/manifest.json)

- [x] **P0-03 · 表达式函数的标量字面默认实参调试**。同实例调用省略了编译器已证明的标量字面默认值时，独立栈帧显示实际默认值，原调用仍由 Kotlin 处理缺省参数。官方 beta3 实测声明断点、重排命名实参的求值顺序、混合值、步出和异常清理，八组检查全部退出 0。计算型缺省未获得新增帧。 [实跑证据](logs/development/beta3-p0-direct-literal-defaults/manifest.json)

- [x] **P0-06 · Git 二进制、权限、空文件和删除路径差异**。原生暂存和未暂存视图为二进制、权限和空文件变更显示正确路径标题，删除文本显示原路径及实际删行。官方 beta3 在 Split、Unified 实跑 14 个视图，覆盖 Unicode 路径；不为元数据伪造文本差异，工作区、索引和引用保全。相邻编辑器 19 项全部退出 0。 [实跑证据](logs/development/beta3-p0-vcs-native-metadata-only/manifest.json)

- [x] **P0-01 · 括号和属性链的实例成员补全**。非空补全前缀支持有值绑定的括号、属性与安全属性接收者。806 文件的真实 CodeEdit 从 1/4 恢复为 4/4，准确显示成员、扩展函数及扩展属性。遗漏实际扩展或绑定属性时拒绝，未保存文本和磁盘保全。正式预算组、长缓冲补全和精确跳转均通过。 [实跑证据](logs/development/beta3-p0-grouped-property-menu/manifest.json)

- [x] **P0-01 · 大项目实例成员补全的前缀闭包**。有确定局部值接收者时，补全闭包排除无法作为成员调用的无接收者顶层函数，保留成员、扩展、属性、实际依赖及无法证明的声明。官方 beta3 预算组从空菜单退出 1 修复为退出 0。804 文件复验准确列出成员、扩展函数及扩展属性，缺少真正扩展时拒绝，保全未保存文本和磁盘。 [实跑证据](logs/development/beta3-p0-bound-prefix-menu-budget/manifest.json)

- [x] **主线联合复验 · 上下文导航、成员判断调试、CSG 网格和 Git 差异**。干净提交 `13183d1aa` 的官方 beta3 无头联合复验通过。上下文扩展导航、when 调用方调试行、CSG 网格资源、暂存和未暂存末尾换行标记、第二标签隔离与场景 UID 六项均退出 0，原生库与编辑器工具摘要不变。 [实跑证据](logs/development/beta3-p0-main-context-membership-csg-eof/manifest.json)

- [x] **P0-04 · CSG 网格位置与独立资源引用**。CSGShape3D.getMeshes(owner) 在主线程返回带变换和独立 ArrayMesh 引用的结果。官方普通版、.NET 与 Kotlin 在真实布尔组合中验证根子节点、尺寸重建、两格式保存重载、源节点销毁后的几何保留和引用归零。新旧调用边界及四项正式门禁均通过。 [实跑证据](logs/development/beta3-p0-csg-mesh-ownership/manifest.json)

- [x] **P0-03 · when 成员判断的调用方位置**。同实例私有 contains 的 when 内 in、!in 标签和显式调用现在显示各自的作者行。官方 beta3 远程调试通过 11 个普通停点、19 个单步停点及独立复验。返回值、短路、副作用顺序和调用方局部恢复一致。七组相邻回归通过。 [实跑证据](logs/development/beta3-p0-member-when-contains-caller/manifest.json)

- [x] **P0-02 · 上下文扩展函数的接收者导航**。顶层上下文扩展中的显式 this 与未限定调用从已声明的接收者和上下文建立候选闭包，由 K2 选择精确重载。官方 beta3 CodeEdit 在 274 文件从 2/5 恢复到 5/5，区分 Int 与 Any，拒绝缺失、歧义上下文及遗漏候选，保全未保存文本和磁盘。正式专项退出 0。 [实跑证据](logs/development/beta3-p0-context-extension-navigation/manifest.json)

- [x] **P0-06 · 已跟踪文件差异的末尾换行标记**。官方 beta3 原生 Git 面板的暂存和未暂存视图在 Split 与 Unified 中显示缺末尾换行的标记，并在内容完全相同、只有末尾换行变化时标出正确一侧。历史、未跟踪视图和原始差异保持一致，工作区、索引和引用原字节保全。相邻编辑器整组 19 项均退出 0。 [实跑证据](logs/development/beta3-p0-vcs-tracked-eof/manifest.json)

- [x] **主线联合复验 · 布尔谓词导航、私有对象调试、动画方法键与 Git 预览**。干净提交 `399893e3f` 的官方 beta3 无头同构建复验通过。四项改动、第二标签未保存依赖隔离与场景 UID 门禁均退出 0。Kotlin/Native 门禁通过，原生库及两个编辑器工具摘要始终一致。 [实跑证据](logs/development/beta3-p0-main-predicate-compare-animation-git/manifest.json)

- [x] **P0-04 · 动画方法关键帧类型化写入**。Animation 支持在主线程插入或整次替换方法与参数，原有关键帧时间和过渡值保留。官方普通版、.NET 与 Kotlin 通过真实 AnimationPlayer 方法分派，验证大整数、嵌套参数、两类资源文件重载回放及资源释放。Kotlin 八类无效输入整次拒绝并保留旧值，三项正式门禁均通过。 [实跑证据](logs/development/beta3-p0-animation-method-keys/manifest.json)

- [x] **P0-06 · 未跟踪文件差异的末行与行尾空白**。原生 Git 面板只有收到当前项目根目录授权才显示未跟踪文件。Split 和 Unified 均区分行尾空格、Tab、CR 和字面反斜杠；末行没有换行时显示一条标记，有换行时不误报。索引、分支引用和工作区文件保持原字节，暂存、未暂存及提交历史六种显示和工作树整组六项均通过。 [实跑证据](logs/development/beta3-p0-vcs-untracked-whitespace/manifest.json)

- [x] **P0-03 · 私有对象比较的独立调试帧**。同实例、同源且同型的私有非内联成员扩展 compareTo 支持独立帧。官方 beta3 无头调试覆盖四种比较、显式调用、20 个单步停点、右值和正文异常、跨实例及内联拒绝。对象实参只显示占位，作者显式读取的标量保持可见。12 套专项和相邻复验退出 0。 [实跑证据](logs/development/beta3-p0-private-member-object-comparison-frames/manifest.json)

- [x] **P0-02 · 超预算布尔谓词接收者导航**。官方 beta3 CodeEdit 在 8 和 278 个文件中均准确定位 5 项，覆盖直接比较、局部成员判断、类型测试和实参重载。缺少精确 `compareTo` 或 `contains` 时拒绝跳转，保全未保存文本及磁盘内容。正式比较门禁退出 0。 [实跑证据](logs/development/beta3-p0-predicate-navigation/manifest.json)

- [x] **碰撞写入、中缀调试、常量默认值和 Git 主线联合复验**。干净提交 `4af80959e` 构建一次。两个真实 Git 菜单、私有中缀单步、GridMap 写入、CodeEdit 默认值导航和场景 UID 门禁全部退出 0，原生库及编辑器组件前后摘要一致。[原始证据](logs/development/beta3-p0-main-infix-gridmap-default-git/manifest.json)

- [x] **P0-02 · 整数比较默认参数的精确导航**。函数头的默认参数使用有符号十进制整数的常量大小比较时，已证明的接收者仍可做精确导航。官方 beta3 CodeEdit 在 272 文件中从一项准确跳转恢复到四项，保留缺方法、插值、调用及需要的候选不完整时的拒绝，未保存文本与磁盘保全。正式默认参数专项通过。 [实跑证据](logs/development/beta3-p0-constant-default-navigation/manifest.json)

- [x] **P0-04 · MeshLibrary 型化碰撞形状写入**。MeshLibrary.replaceItemShapePlacements 在主线程一次替换现有条目的碰撞形状，参数为最多 4,096 条带有限变换的 Shape3D 放置。空列表清空，无效行整批拒绝。官方 beta3 普通版、.NET 与 Kotlin 验证 GridMap 真实射线命中、替换、清空、兄弟格保全、资源重载及引用释放。旧型化读快照与相邻门禁均通过。 [实跑证据](logs/development/beta3-p0-gridmap-shape-write/manifest.json)

- [x] **P0-03 · 私有中缀运算的独立帧**。同实例私有非内联的单 Long 入参、Long 返回成员扩展中缀函数支持独立调试帧。官方 beta3 验证普通和反引号中缀、显式调用、右值和正文异常、调用方变量恢复及跨实例和内联拒绝。四组专项与七组相邻回归均退出 0。 [实跑证据](logs/development/beta3-p0-private-member-infix-frames/manifest.json)

- [x] **P0-06 · Git 引号路径与末行标记**。CRLF 内容显示只转义差异行，保留 Git 路径的原引号转义与缺末尾换行标记。官方 beta3 的本地分支和关联工作树预览真实菜单均从退出 1 转为 0，索引与工作区保全、编辑缓冲和原生 Git 空白回归通过。 [实跑证据](logs/development/beta3-p0-vcs-patch-metadata/manifest.json)

- [x] **P0-03 · 索引写回中间停点快照**。编译器已证明的单索引自定义值 `+=` 写回会在进入 setter 前刷新调用方已初始化的标量快照。官方 beta3 远程调试确认中间值由错误的 200 修正为 204，最终值保持 206，八个正式停点和三个独立复验停点、求值顺序与正负门禁均通过。 [实跑证据](logs/development/beta3-p0-indexed-writeback-snapshot/manifest.json)

- [x] **带标签继承、调试、贴图与 Git 主线联合复验**。干净提交 `d99817da7` 构建一次后，原生 Git 六种视图、加法三种写回、材质与 Decal 贴图、CodeEdit 继承与场景 UID 门禁均退出 0。验收前后原生库和编辑器组件摘要一致。[原始证据](logs/development/beta3-p0-main-super-vcs-operator-texture/manifest.json)

- [x] **P0-04 · 材质和 Decal 贴图槽清空**。BaseMaterial3D 与 Decal 的贴图槽支持传空清除。官方 beta3 普通版、.NET 与 Kotlin 无头核对替换、其他槽及 Decal 范围保全、属性通知、资源保存重载和引用释放。Kotlin 拒绝两个超出 Int32 的槽枚举并保全原值，网格材质和 CPU 纹理交接回归通过。 [实跑证据](logs/development/beta3-p0-render-texture-clear/manifest.json)

- [x] **P0-06 · 原生 Git 面板的行尾空白**。Godot 原生 Git 面板在暂存、未暂存和提交历史的 Split／Unified 视图可辨别行尾 CR、空格和 Tab。受影响的差异块用转义显示，字面反斜杠可区分。官方 beta3 六项显示验收、原始差异数据与索引／引用／工作区保全、编辑器整组 19 项及脚本缓冲区比较均通过。 [实跑证据](logs/development/beta3-p0-native-vcs-whitespace/manifest.json)

- [x] **P0-03 · 私有自定义值加法的独立帧**。同实例私有非内联的成员扩展 `plus(Long)` 可为返回同文件最终私有类型的运算建立独立调试帧。官方 beta3 远程调试验证 10 个普通停点、15 个单步停点、1 个负控和 8 个写回停点，覆盖左右求值、异常和局部／属性／索引写回，七组邻接回归通过。 [实跑证据](logs/development/beta3-p0-private-script-value-plus-frames/manifest.json)

- [x] **P0-02 · 带当前类标签的父类型导航**。已证明的当前类可在 `super@当前类` 与 `super<直接父接口>@当前类` 中用作导航标签。官方 beta3 CodeEdit 在 5 和 275 个文件验证父类泛型重载与指定接口 Int 重载，未知标签、菱形歧义与候选缺失时拒绝，未保存文本及磁盘内容保全。正式继承专项通过。 [实跑证据](logs/development/beta3-p0-labelled-super-navigation/manifest.json)

- [x] **P0-03 · 私有加法赋值独立帧**。同实例私有非内联成员扩展 `plusAssign(Long): Unit` 支持独立调试帧。官方 beta3 远程调试验证 `+=` 和显式调用的 10 个普通停点和 15 个单步停点。右值异常不进入运算符，正文异常步出恢复调用方局部，跨实例和内联仅停调用方。六组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-plusassign-frames/manifest.json)

- [x] **P0-02 · 当前类标签的成员重载导航**。超预算项目中的 `this@当前类` 可导航到已证明的实例成员和跨文件扩展重载。官方 beta3 CodeEdit 在 4 和 274 个源码文件中验证同文件及跨文件的精确 Int 重载，未知标签与漏掉精确候选时拒绝跳转，未保存文本和磁盘保全。正式函数作用域专项通过。 [实跑证据](logs/development/beta3-p0-direct-this-label-navigation/manifest.json)

- [x] **P0-04 · 播放列表和同步音频槽清空**。AudioStreamPlaylist 和 AudioStreamSynchronized 的音轨槽可传空清除。官方 beta3 三方对照验证播放停止、同一实例使用保留音轨恢复混音、时长、资源往返和引用释放。Kotlin 与 C# 四个 PCM 数值一致，越界拒绝及两个相邻音频门禁通过。 [实跑证据](logs/development/beta3-p0-stream-slot-clear/manifest.json)

- [x] **P0-06 · 分支和 tracker 的 CRLF 差异显示**。本地分支比较和关联工作树 tracker 预览可区分 CRLF、LF 和字面反斜杠。官方 beta3 两个真实 Tools 菜单均由退出 1 转为 0，比对提交期间保全索引、引用和工作区。未保存缓冲区、差异上限、过滤及适配器释放回归通过。 [实跑证据](logs/development/beta3-p0-vcs-branch-tracker-crlf/manifest.json)

- [x] **瓦片与导航主线组合复验**。干净提交 `0d071830c` 组合已经核验的原生库和编辑器组件。瓦片、Inspector 和两种索引规模的 when 导航均退出 0。首轮导航夹具缺少编译库，补齐后通过，夹具现在会提前报告缺件。[原始证据](logs/development/beta3-p0-main-tile-when-navigation/manifest.json)

- [x] **P0-02 · when 接收者的 Elvis 导航**。when 声明的局部接收者可从已完整索引的安全访问 Elvis 与直接回退调用推断。官方 beta3 CodeEdit 在 6 和 786 个源码文件中各验证四处精确跳转。更精确的回退超出单文件预算时，拒绝误跳到宽类型重载，保留未保存文本和磁盘。已登记无头常规门禁。 [实跑证据](logs/development/beta3-p0-when-elvis-subject-navigation/manifest.json)

- [x] **本批主线同构建复验**。干净提交 `512bf0007` 通过 15 条命令。私有索引写入和区间调试、网格材质与 Inspector 清空、Git CRLF 差异、第二标签隔离和顶层工厂补全均通过。原生库与编辑器组件的前后摘要一致。[原始记录](logs/development/beta3-p0-main-inspector-material-codeedit/manifest.json)

- [x] **P0-04 · 瓦片导航、遮挡和物理材质清空**。TileData 的导航和遮挡多边形与 TileSet 的物理层材质可传空清除。官方 beta3 普通版、.NET 与 Kotlin 验证实际导航区域移除、碰撞体摩擦和弹性回落、翻转缓存清理、相邻瓦片保全、资源往返及引用释放。运行中的空遮挡槽保留，官方序列化省略全空槽。Kotlin 五项索引越界负控及四组门禁通过。 [实跑证据](logs/development/beta3-p0-tile-resource-slots/manifest.json)

- [x] **P0-06 · Git 缓冲区 CRLF 差异显示**。Godot Script Editor 的 Git 缓冲区比较可区分 CRLF、LF 和字面反斜杠。真实 Tools 菜单复验确认未保存文本、光标及撤销重做保持原样，索引、引用和磁盘字节一致。纯 LF 显示、末尾缺换行、大缓冲区和分支比较回归通过。 [实跑证据](logs/development/beta3-p0-vcs-buffer-crlf/manifest.json)

- [x] **P0-03 · 私有区间运算独立帧**。同实例私有、非内联的成员扩展 `rangeTo` 和 `rangeUntil` 在接收 Long 上界并返回标准 LongRange 时支持独立调试帧。官方 beta3 无头验证普通断点 10 停、声明单步 15 停及负控 1 停，覆盖分组、显式调用、操作数异常、调用方局部恢复，跨实例及内联无伪停。六组邻接回归通过。 [实跑证据](logs/development/beta3-p0-private-long-range-frames/manifest.json)

- [x] **P0-01 · 顶层工厂属性补全**。当前缓冲区顶层不可变属性从括号内的工厂调用推断接收者。官方 beta3 CodeEdit 在超预算项目中保留正确前缀菜单，拒绝实参数量错误和更精确工厂超出索引预算时的错误回退。磁盘内容未改，委托、局部补全及限定局部导航复验通过。 [实跑证据](logs/development/beta3-p0-top-level-factory-menu/manifest.json)

- [x] **P0-04 · 表面材质清空与回落**。Mesh、MeshInstance3D 和 ImporterMesh 的表面材质写入支持传空。官方 beta3 普通版、.NET 与 Kotlin 无头核对实例材质回落、ImporterMesh 重建、相邻表面保全、资源往返和引用释放。Kotlin 另核验越界拒绝，MeshLibrary、混合形状及索引写入调试回归通过。 [实跑证据](logs/development/beta3-p0-surface-material-slots/manifest.json)

- [x] **P0-05 · 原地清空检查器目标**。EditorInterface.inspectObject(null) 和 EditorInspector.edit(null) 可清空各自的检查器。官方 beta3 普通版、.NET 与 Kotlin 无头实跑的 14 项状态一致。清除会解除旧目标的信号连接，两处检查器互不影响，保留场景节点并可重新选择，关闭场景后编辑器扩展释放。 [实跑证据](logs/development/beta3-p0-editor-inspector-clear/manifest.json)

- [x] **MeshLibrary、索引调试与编辑器联合复验**。从干净提交 06748e997 构建原生库和编辑器组件。资源槽清空、139 个场景 UID、contains/get 两组、第二标签、预算内外 if/try 导航及局部变量补全均通过，11 条命令退出 0。[同构建证据](logs/development/beta3-p0-meshlibrary-lookup-codeedit-integrated/manifest.json)

- [x] **P0-03 · 私有单索引写入独立帧**。同实例私有、非内联的单标量索引 `set` 支持独立调试帧。官方 beta3 无头验证 14 个预期停点，索引和右值各求值一次，帧内可读两个具名实参、旧值及真实写入结果，正常与异常步出均返回调用方。跨实例和内联负例无伪停，八组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-index-set-frames/manifest.json)

- [x] **第二标签补全与缓冲区隔离**。真实 CodeEdit 验证第二标签的首次补全与未保存修订均生效，磁盘内容保持一致。保持请求文本和前缀相同，仅修改未保存草稿，连续四次交替返回正确候选。[四次修订复验](logs/development/beta3-second-tab-overlay-repeat/manifest.json) · [补全](logs/development/beta3-p0-round174-elvis-animation-oversized/manifest.json) · [隔离](logs/development/beta3-p0-round175-overlay-cache-icons/manifest.json) 合入后复验了同一标签的四次未保存修改、大小项目 try 跳转和可变字体缓存，均退出 0。[联合复验证据](logs/development/beta3-p0-overlay-try-variation-integrated/manifest.json)
- [x] **非空接收者导航**。真实 CodeEdit 通过 `!!` 接收者的补全和跳转探针。[无头实跑](logs/development/beta3-p0-round178-null-vector-recovery/manifest.json)
- [x] **Vector2i 导入选项**。官方标准版与 .NET 版实跑后，三份对应的 Kotlin 与 C# PNG 产物逐字节一致。[实跑及产物校验](logs/development/beta3-p0-round178-null-vector-recovery/import.json)
- [x] **Git 恢复边界**。四组恢复专项均按预期退出，覆盖超限拒绝及工作区保全。[原命令与退出码](logs/development/beta3-p0-round178-null-vector-recovery/manifest.json)
- [x] **远程调试元组显示**。真实远程断点和单步捕获到原生 Array `origin: ["spawn", 7]`。第 4 步中的旧显示断言已修正，调试专项复验退出 0。[调试日志与退出码](logs/development/beta3-p0-round179-native-debugger-tuple/manifest.json)

- [x] **显式泛型调用导航**。官方 beta3 CodeEdit 在超预算项目中通过直接泛型调用和局部推断两个准确跳转，缺类型或候选文件超限仍拒绝。[专项实跑](logs/development/beta3-p0-round180-explicit-generic-navigation/manifest.json)

- [x] **音频小节转场的整数边界**。`NEXT_BAR` 在 `_get_bar_beats` 超出 Int32 时按引擎默认值转场。合法边界与官方 .NET 版一致。[双引擎实跑](logs/development/beta3-p0-round181-audio-interactive-bar-width/manifest.json)

- [x] **视频音频采样率的整数边界**。`VideoStreamPlayback._get_mix_rate` 超出 Int32 时使用音频输出采样率。真实 `VideoStreamPlayer` 验证帧接收、合法值对照和清理。[双引擎实跑](logs/development/beta3-p0-round182-video-mix-rate/manifest.json)

- [x] **Int64 索引的 Double 分组**。Inspector 通过精确键值、撤销重做和资源往返验证，方法探针覆盖有效参数、拒绝和返回副本。[双引擎实跑](logs/development/beta3-p0-round183-indexed-weight-profiles/manifest.json)

- [x] **远程调试无符号数组**。保存后调用的 `UIntArray` 接收者及 `UShortArray`、`UByteArray` 参数通过断点和快照验收，超限数组显示省略提示。[无头实跑](logs/development/beta3-p0-round184-debug-unsigned-arrays/manifest.json)

- [x] **顶层泛型工厂导航**。超预算 CodeEdit 验证直接使用及局部推断的准确重载，保留缺类型和遗漏更具体候选的拒绝。[无头实跑](logs/development/beta3-p0-round185-generic-factory-navigation/manifest.json)

- [x] **语法高亮器的原生语言列表**。`_get_supported_languages` 的 Kotlin 列表经原生 `PackedStringArray` 返回并报告准确类型，自动选择和实例清理通过。[双引擎实跑](logs/development/beta3-p0-round186-highlighter-language-list/manifest.json)

- [x] **Git 缓冲区末尾换行显示**。真实 Script Editor 区分新增和删除末尾换行，索引、磁盘和未保存缓冲区均保全。[无头实跑](logs/development/beta3-p0-round187-vcs-buffer-final-newline/manifest.json)

- [x] **导入器的原生扩展名列表**。资源与场景导入器均返回 `PackedStringArray` 并报告正确类型，三份 PNG 的 C# 对照与实例清理通过。[双引擎实跑](logs/development/beta3-p0-round188-importer-native-extension-lists/manifest.json)

- [x] **String 键的 Double 分组**。普通字符串外键及 Int64 内键通过精确编辑、撤销重做和资源往返。[双引擎实跑](logs/development/beta3-p0-round192-text-key-weight-profiles/manifest.json)
- [x] **一元运算接收者导航**。超预算 CodeEdit 准确定位 `+`、`-`、`!` 的结果成员，错误操作数和遗漏更具体重载时拒绝。[无头实跑](logs/development/beta3-p0-round193-unary-receiver-navigation/manifest.json)

- [x] **远程调试 ULongArray**。六个停点通过，完整无符号值以十进制文本显示。验证参数修改、回调入口快照和超限提示。[无头实跑](logs/development/beta3-p0-round194-debug-unsigned-long-arrays/manifest.json)

- [x] **场景树配置警告返回类型**。真实场景树回调返回 `PackedStringArray`，反射类型、警告显示清除和实例释放均通过。[双引擎实跑](logs/development/beta3-p0-round195-packed-configuration-warnings/manifest.json)

- [x] **Double 分组的正式 C# 对照**。Int64 与 String 键的分组通过精确值往返对照，记录二进制重载的内层字典类型差异。[双引擎实跑](logs/development/beta3-p0-round196-weight-group-csharp-reference/manifest.json)

- [x] **范围运算接收者导航**。真实 CodeEdit 验证 `..` 与 `..<` 的精确跳转，错误操作数和遗漏更具体重载时拒绝。[无头实跑](logs/development/beta3-p0-round197-range-receiver-navigation/manifest.json)

- [x] **远程调试 PackedArray 回调**。原生 PackedInt64 接收者与 PackedVector2 参数在六个停点正确显示，超限提示和四项回归均通过。[无头实跑](logs/development/beta3-p0-round198-debug-packed-array-receivers/manifest.json)

- [x] **TextServer 运行段方向**。合法方向与官方 .NET 版一致，越界返回使用引擎默认从左到右，64 位索引和释放均通过。[双引擎实跑](logs/development/beta3-p0-round199-text-run-direction/manifest.json)

- [x] **可变属性自增自减导航**。超预算 CodeEdit 验证前缀 `++` 与后缀 `--` 局部推断的准确跳转，不可变目标及遗漏更具体运算符时拒绝。[无头实跑](logs/development/beta3-p0-round200-update-receiver-navigation/manifest.json)

- [x] **材质着色器模式的整数边界**。`DrawableTexture2D` 对越界模式使用引擎默认行为，合法模式、保存和释放通过双引擎复验。[无头实跑](logs/development/beta3-p0-round201-material-shader-mode/manifest.json)

- [x] **提前复验的双配置无头导出**。材质候选 Debug 和 Release 均退出 0，各运行 64 个打包场景。双包解压签名和内容摘要通过。[验收与包摘要](logs/development/beta3-p0-round203-csharp-and-export-preflight/manifest.json)

- [x] **官方 C# 无头对照整组复验**。候选 d8d50044 的 174 项对照和 36 个共享场景均通过，纹理枚举已复验。[完整日志](logs/development/beta3-p0-round204-official-csharp-no-window/manifest.json)

- [x] **中缀调用接收者导航**。超预算 CodeEdit 对直接和局部推断的中缀结果精确跳转，错误操作数及遗漏更具体重载时拒绝。[无头实跑](logs/development/beta3-p0-round205-infix-receiver-navigation/manifest.json)

- [x] **Git 追加和截断的换行差异**。比较面板保留同文本行的换行变化，真实 CodeEdit 验证追加、截断和 3,000 行文件。[无头实跑](logs/development/beta3-p0-round206-git-moved-line-termination/manifest.json)

- [x] **资源保存器的原生扩展名列表**。注册发现、空列表、Kotlin 反射类型、注销和既有保存及 UID 用例均通过。[双引擎实跑](logs/development/beta3-p0-round207-resource-saver-packed-extensions/manifest.json)

- [x] **双层 Int64 键的 Int32 分组**。支持普通和可空单元，Inspector 精确编辑、越界拒绝、撤销重做和资源值往返通过。[双引擎实跑](logs/development/beta3-p0-round208-indexed-int32-groups/manifest.json)

- [x] **翻译解析器的原生扩展名列表**。Localization 的五项模板工作流通过，Kotlin 反射类型正确，四份 POT 正文与 .NET 对照一致。[双引擎实跑](logs/development/beta3-p0-round209-translation-packed-extensions/manifest.json)

- [x] **索引更新结果导航**。超预算 CodeEdit 验证前缀和局部推断的准确重载，缺少 `set` 或候选不完整时拒绝。[无头实跑](logs/development/beta3-p0-round211-indexed-update-navigation/manifest.json)

- [x] **TextServer 字体支持列表的原生返回**。语言和文字系统覆盖列表返回 `PackedStringArray`，反射、无效 RID 及注销释放通过。[双引擎实跑](logs/development/beta3-p0-round212-text-server-packed-overrides/manifest.json)

- [x] **String 键的 Resource 行**。导出属性、方法传递、Inspector 选择及保存重载通过，实测 `LabelSettings`、可空槽和整次拒绝。[双引擎实跑](logs/development/beta3-p0-round213-string-key-resource-rows/manifest.json)

- [x] **3D Gizmo 优先级边界**。官方 beta3 无头 3D 编辑器验收 Gizmo 插件优先级。Int32 上下限保持排序，越界值按引擎默认优先级 0 排序。注销并关闭场景后 12 个实例全部释放，原有工厂回归通过。[无头实跑](logs/development/beta3-p0-round214-gizmo-priority/manifest.json)

- [x] **Analysis API 属性导航尾组**。按原断言复验八项真实 CodeEdit 导航。四个成员属性串行用例共耗时 117.4 秒，通过调整后的整组时限。后续四组均按原时限退出 0。[无头实跑](logs/development/beta3-p0-round215-analysis-property-deadline/manifest.json)

- [x] **双层 Resource 字典的 String 键**。双层 Resource 字典的每层键可独立使用 String、NodePath 或 StringName。官方 beta3 标准版与 .NET 版验证主题字体、Button 与 Label 的继承、Inspector 撤销重做、资源重载及释放。两种写入入口均通过越界键和错型整次拒绝。[双引擎实跑](logs/development/beta3-p0-round216-theme-resource-groups/manifest.json) · [同一提交的 Gizmo 与主题联合复验](logs/development/beta3-p0-round217-gizmo-theme-integrated/manifest.json)

- [x] **setter 后备字段的跨行断点**。官方 beta3 远程调试验收 setter 中跨行前置 `++field` 与 `--field`。单步与显式断点均停在作者的操作数行。栈帧、局部值和前置后置结果正确，三项既有复合写入回归通过。[远程调试实跑](logs/development/beta3-p0-round217-debug-backing-field-updates/manifest.json)

- [x] **Git 子模块四父目录恢复与交换**。在四个独立且有未变更跟踪文件可核验的父目录中，Godot 项目工具支持恢复缺失子树和正反向交换普通文件。总量上限为 96，每父目录上限为 32。无头实测保留 Git 状态与交换文件的原 inode，迟到占位、父目录替换、缺少见证和超限均拒绝。[15 项无头实跑](logs/development/beta3-p0-submodule-four-parent-ordinary-96/manifest.json)

- [x] **Elvis 回退接收者导航**。超预算项目中的真实 CodeEdit 验证 `(preferredTarget ?: fallbackTarget).aimPoint()` 的成员导航。两侧都参与确定静态接收者类型，窄类型、宽类型与工厂回退分别跳到准确重载。错型或缺少回退候选时拒绝，编辑缓冲区和磁盘均保全。[无头实跑](logs/development/beta3-p0-round218-elvis-fallback-navigation/manifest.json)

- [x] **导出定制缓存的 UInt64 哈希**。导出自定义回调保留完整 UInt64 哈希。官方 beta3 Kotlin 与 .NET 导出均复用同一哈希的缓存，并为低 32 位相同而高位不同的哈希选择不同缓存。PCK 内的资源和场景与当前配置一致，原始资源保持不变，实例与持有引用均释放。[双引擎导出实跑](logs/development/beta3-p0-round219-export-hash-uint64/manifest.json)

- [x] **条件表达式接收者导航**。超预算项目中，直接用 `if` 或 `when` 表达式作为成员调用接收者时，CodeEdit 可按 Kotlin 的共同静态类型跳到正确声明。实测覆盖窄类型、公共基类和分支工厂。没有回退分支、类型不兼容或所需候选缺失时拒绝，保留缓冲区与磁盘内容。原分支作用域回归通过。[无头实跑](logs/development/beta3-p0-conditional-receiver-navigation/manifest.json)

- [x] **String 键的可空 Resource 方法字典**。Kotlin 方法参数与返回值支持 `Map<String, R?>`，保留原生字典的 String 键及 Resource 类标签。官方 beta3 双引擎实测 Sprite2D 纹理切换、空值、越界拒绝和释放，也通过旧版保存的 259 项场景重载。已有导出属性和非空方法保持原有字典契约。[双引擎实跑](logs/development/beta3-p0-round220-nullable-string-resource-map/manifest.json)

- [x] **异常回退表达式的接收者导航**。官方 beta3 CodeEdit 可在超预算项目中导航 `try`/`catch` 结果的成员。加载结果和回退结果按 Kotlin 共同类型定位。返回类型冲突、缺少 catch 重载或 finally 清理依赖时拒绝。原异常作用域、条件接收者和缓冲区保全回归通过。[无头实跑](logs/development/beta3-p0-try-receiver-navigation/manifest.json)

- [x] **可视化着色器节点的默认选项**。可视化着色器新增节点时，`VisualShaderNodeCustom._get_property_default_index` 按原生 Int32 校验。超宽整数使用默认选项 0。官方 beta3 无头编辑器验证合法选项、双向越界、保存回读、两项原有着色器回归及 22 个实例释放。[无头实跑](logs/development/beta3-p0-round222-visual-shader-default-index/manifest.json) 官方 .NET 对照中四次有效 Int32 选择及保存重载均通过。[C# 无头对照](logs/development/beta3-p0-round222-visual-shader-csharp-control/manifest.json)

- [x] **自定义相机格式的混合参数**。自定义 `CameraFeed._set_format` 可接收 `CameraFeedFormatParameters`，将文本、数值、布尔、空值及有界嵌套容器作为脱离引擎引用的参数快照。官方 beta3 标准版和 .NET 版通过合成相机的实际 `set_format` 验证参数应用与注册释放。Kotlin 在用户回调前整次拒绝七类无效参数。实体摄像头与 GPU 继续待验。[双引擎实跑](logs/development/beta3-p0-round223-camera-format-parameters/manifest.json)

- [x] **局部变量前置更新的跨行断点**。官方 beta3 远程调试可在局部变量前置 `++` 和 `--` 的跨行操作数停住。六个预期停点、写回前的局部值和自定义运算副作用顺序通过。原局部更新、普通一元运算、后备字段、属性和索引回归共五项通过。[远程调试实跑](logs/development/beta3-p0-split-local-prefix-debugger/manifest.json)

- [x] **同一候选的着色器、相机与调试联合专项**。干净提交 edc76e09 通过原生构建和 Kotlin/Native 门禁。官方 beta3 使用同一次部署的库完成三个无头专项，均退出 0。[联合验收](logs/development/beta3-p0-round224-shader-camera-debug-integrated/manifest.json)

- [x] **区间成员条件的分支导航**。官方 beta3 CodeEdit 在超预算项目中核对 `in`／`!in` 的 `contains` 和自定义区间构建候选。直接调用、带主语的 when 和推断局部变量跳转正确；操作数错型或关键候选遗漏时拒绝，保持缓冲区和磁盘内容。[无头实跑](logs/development/beta3-p0-membership-branch-navigation/manifest.json)

- [x] **glTF 蒙皮和骨骼的整数键字典**。`GLTFSkin` 与 `GLTFSkeleton` 提供三组整数键字典读写。写入在同一遍采集中校验与编码，越界或无效名称整次拒绝，保留既有文本接口。官方 beta3 标准版与 .NET 版实测改写骨骼映射后，GLB 动画轨道改绑到目标骨骼，重导入恢复两骨蒙皮。[双引擎实跑](logs/development/beta3-p0-round225-gltf-index-dictionaries/manifest.json)

- [x] **大小比较条件的分支导航**。官方 beta3 CodeEdit 在超预算项目核对 `<`、`<=`、`>`、`>=` 的 `compareTo` 闭包。直接条件、无主语 when 和推断局部变量定位到准确成员；错误操作数或缺少更具体候选时拒绝，原成员条件回归通过。[无头实跑](logs/development/beta3-p0-comparison-branch-navigation/manifest.json)

- [x] **翻译模板拒绝重复表头**。翻译定制回调先对返回行建立快照，再拒绝会产生第二个 POT 表头的无上下文空消息。官方 beta3 的 Generate POT 实测，畸形结果整次拒绝并保留原始条目；带上下文的空消息和主动清空仍按原意处理。六份生成文件通过 `msgfmt`，六个插件实例全部释放。[无头实跑](logs/development/beta3-p0-round226-translation-row-guard/manifest.json)

- [x] **同一候选的 glTF、翻译和源码导航联合专项**。干净提交 5bdcee31 通过原生构建、Kotlin/Native 门禁和官方引擎签名校验。同一部署库串行运行三个无头专项，均退出 0。[联合验收和 POT 产物](logs/development/beta3-p0-round227-gltf-pot-codeedit-integrated/manifest.json)

- [x] **立即执行的 onEach 回调调试快照**。官方 beta3 远程调试在立即执行的集合 `onEach`／`onEachIndexed` 回调内刷新局部值。实测 Iterable、对象数组、LongArray 和 Map 的 13 个回调停点，以及两个外层停点。接收者身份、执行顺序、提前返回和惰性 Sequence 行为均通过。[远程调试实跑](logs/development/beta3-p0-eager-on-each-debugger/manifest.json)

- [x] **TextServer 字形 span 的 OpenType 标签**。两个 TextServer 字形排版入口接受数值 OpenType 标签和文本名称，保留原有字典接口。官方 beta3 标准版和 .NET 版使用引擎内置回退字体，更新连字后均从 12 个字形变为 8 个。非法范围或含 NUL 的名称整次拒绝，原排版、元数据及 RID 释放通过。[双引擎实跑](logs/development/beta3-p0-round228-text-span-features/manifest.json)

- [x] **P0-04 · 可变字体坐标查找**。Font.findVariationWithCoordinates 支持数字 OpenType 轴标签和文本轴名。官方 beta3 标准版与 .NET 版实跑确认等价轴值及钳位值复用缓存、不同轴值及间距产生相应 RID，清空字体缓存后所有借用 RID 均失效。非法轴标签、名称或浮点值整次拒绝，原缓存保持不变。 [实跑证据](logs/development/beta3-p0-font-variation-lookup/manifest.json)

- [x] **P0-04 · TriangleMesh 命中快照**。TriangleMesh 的 intersectRaySnapshot 和 intersectSegmentSnapshot 返回包含交点、法线及面编号的独立快照，未命中或输入无效时返回 null。官方 beta3 Kotlin 与 C# 在真实 BVH 上命中两个不同的面，并验证重建、释放后快照保留及原字典入口。 [实跑证据](logs/development/beta3-p0-triangle-mesh-hits/manifest.json)

- [x] **P0-04 · 整数键资源列表与 Inspector**。资源列表支持 Int 和 Long 键。Int 键在真实 Inspector 中通过上下界、网格替换和撤销重做。Long 键保留完整 64 位精度，沿用仅存储策略。官方 beta3 Kotlin 与 C# 验证 MeshLibrary／GridMap 应用、文本和二进制资源重载、快照与释放，Kotlin 对错型整次拒绝。 [实跑证据](logs/development/beta3-p0-indexed-resource-rows/manifest.json)

- [x] **P0-04 · MeshLibrary 资源槽原位清空**。MeshLibrary 的网格、导航网格及预览资源可原位替换或清空。官方 beta3 Kotlin 与 C# 验证 GridMap 确实移除几何，既有格子及兄弟资源保留，文本和二进制重载保持空槽，被替换及清空资源的引用均释放。Kotlin 越界项目编号整次拒绝。 [实跑证据](logs/development/beta3-p0-meshlibrary-null-slots/manifest.json)

- [x] **P0-05 · 自定义导出平台运行状态**。自定义导出平台的本地设备运行回调校验 Error 返回值。真实 Remote Deploy 菜单中，正负 2³²、48 和 −1 均报告失败，可以恢复到正常成功。有效成功和失败与官方 C# 对照一致，注销后菜单、图标及脚本实例均释放。测试设备只返回状态。 [实跑证据](logs/development/beta3-p0-local-device-export-status/manifest.json) 已纳入常规无头回归，复跑确认旧产物把两种超宽值误报成功时门禁退出 1，修复产物退出 0。[门禁证据](logs/development/beta3-p0-local-device-status-gate/manifest.json)

- [x] **P0-05 · 导出平台图标交接**。自定义导出平台的 _get_logo 可交接回调内创建的 EditorIconResult。官方 beta3 Kotlin 与 C# 在项目导出添加菜单验证图标尺寸、替换、空图标恢复及注销释放。Kotlin 另验证未采用图标释放、过期交接和错误资源类型拒绝。 [实跑证据](logs/development/beta3-p0-export-platform-logo-handoff/manifest.json) 已纳入常规无头回归，独立入口及回归调用均退出 0。[门禁证据](logs/development/beta3-p0-export-platform-logo-gate/manifest.json)

- [x] **P0-05 · 自定义节点注册允许空图标**。EditorPlugin.addCustomType 支持省略图标的节点类型。官方 beta3 普通版、Kotlin 和 .NET 在真实创建节点流程中验证空图标、显式图标、注销、场景重开、重新注册与引用释放，13 项结果一致。 [实跑证据](logs/development/beta3-p0-editor-custom-type-optional-icon/manifest.json)

- [x] **P0-05 · 音频播放工厂引用交接**。AudioStream._instantiate_playback 支持用 AudioPlaybackHandoff 交出当前脚本实例持有的播放引用。官方 beta3 无头以 Dummy 音频驱动和内存 WAV 验证五个临时播放实例在工厂存活时释放，与 C# 对照一致。借用引用保留，重复交接、外部所有者及旧实例凭证均拒绝，原生计数归零。音频回归和场景 UID 门禁均通过。 [实跑证据](logs/development/beta3-p0-audio-playback-handoff/manifest.json)

- [x] **P0-05 · CPU 纹理回调图像交接**。Texture2D._get_image 和 TextureLayered._get_layer_data 支持通过 TextureImageHandoff 交出当前脚本实例持有的 CPU Image。官方 beta3 Kotlin 与 C# 验证七份 RGBA8 图像及 PNG 往返、无效图层和纹理存活时的图像释放。Kotlin 拒绝借用图像的交接，同构建音频交接与场景 UID 门禁通过。 [实跑证据](logs/development/beta3-p0-cpu-texture-image-handoff/manifest.json)

- [x] **P0-05 · 同步资源加载引用交接**。ResourceFormatLoader._load 在引擎主线程可通过 ResourceLoadHandoff 交接当前加载器持有的资源引用。官方 beta3 验证忽略及复用缓存、七个资源在加载器仍存活时释放，与显式释放托管引用及 Variant 的 C# 对照一致。备用加载器、非法资源回收、工作线程拒绝并保留原租约，以及既有线程状态回归均通过。 [实跑证据](logs/development/beta3-p0-resource-load-handoff/manifest.json)

- [x] **AnimationTree 内置计时属性保全**。`AnimationNode._get_parameter_list` 拒绝与 `current_length`、`current_position` 或 `current_delta` 冲突的回调结果。官方 beta3 的实际 AnimationTree 中，三个内置计时属性各保留一个只读 Float 描述。原 `gain`、`observer`、普通重复项拒绝和子节点清理均通过。[无头实跑](logs/development/beta3-p0-round229-animation-timing-parameters/manifest.json) 官方 .NET 验证三个计时属性的只读元数据、正常参数和树释放。[C# 无头对照](logs/development/beta3-p0-round229-animation-timing-csharp-control/manifest.json)

- [x] **回调结果的直接链式成员导航**。官方 beta3 CodeEdit 在超预算项目中定位直接链式调用的 Kotlin 回调结果成员。实测尾随和括号内 lambda、准确重载及可空 `let`。类型错误、真实编译歧义或缺少关键工厂与投影候选时拒绝，原推断回调和缓冲区保全通过。[无头实跑](logs/development/beta3-p0-direct-callback-receiver-navigation/manifest.json)

- [x] **同一候选的排版、动画属性和回调导航**。干净提交 2529fc0e 通过原生构建及 Kotlin/Native 门禁。同一库串行完成三个官方 beta3 无头专项，均退出 0。[联合验收](logs/development/beta3-p0-round230-span-animation-codeedit-integrated/manifest.json)

- [x] **P0-01 · 委托值成员补全**。官方 beta3 CodeEdit 验证局部显式、局部推断、标准 lazy 和当前缓冲区顶层委托的成员补全，确认保留行尾注释。拒绝不兼容类型、私有成员和缺失的超预算 getValue，既有深链接收者补全通过。[实跑证据](logs/development/beta3-p0-delegated-member-completion/manifest.json)

- [x] **P0-01 · 推断局部变量前缀补全**。超预算项目的前缀补全会核对工厂推断和复制局部变量的接收者类型。官方 beta3 CodeEdit 在保留正确菜单的同时，拒绝参数个数不匹配和精确工厂缺失时的回退候选。现有委托补全与局部重载导航复验通过。 [实跑证据](logs/development/beta3-p0-inferred-local-menu/manifest.json)

- [x] **P0-02 · 推断 try 局部变量的成员跳转**。大型项目的本地不可变变量可从 try/catch/finally 推断接收者并跳到准确重载。官方 beta3 CodeEdit 验证精确类型、宽类型与括号形态，拒绝错误类型或缺失 catch／finally 依赖，未保存缓冲区和磁盘内容保持原样。预算内和直接 try 接收者回归通过。 [实跑证据](logs/development/beta3-p0-inferred-try-local-navigation/manifest.json)

- [x] **P0-02 · 分组局部初始化器重载解析**。超出常规索引预算时，括号包裹的调用和构造器仍由 Kotlin 编译器确定局部变量类型与成员重载。官方 beta3 CodeEdit 保留正确跳转，并拒绝分组内错误实参及缺失精确重载依赖。嵌套遮蔽、缓冲区与磁盘保全通过。 [实跑证据](logs/development/beta3-p0-grouped-local-initializer-navigation/manifest.json)

- [x] **P0-02 · when 声明变量的工厂调用导航**。超出索引预算时，when 内声明的由工厂调用推断类型的局部变量可安全导航。官方 beta3 CodeEdit 保持正确重载跳转，并拒绝错误参数或缺失工厂候选。现有类型判断、分支遮蔽、歧义拒绝和磁盘保全复验通过。 [实跑证据](logs/development/beta3-p0-when-declared-factory-subject/manifest.json)

- [x] **P0-02 · 限定和可空 when 局部变量导航**。when 声明变量支持限定工厂、导入链和可空安全调用的重载跳转。官方 beta3 CodeEdit 在超预算项目保持三个正确目标，并拒绝错误实参和无法核验的精确工厂。常用局部变量和已通过的普通工厂调用复验保持绿色。 [实跑证据](logs/development/beta3-p0-qualified-when-subject-navigation/manifest.json)

- [x] **P0-02 · when 局部变量的条件和异常分支导航**。when 声明的局部接收者可从完整 if 和 try/catch/finally 分支推断类型。官方 beta3 CodeEdit 在超预算项目从无法跳转改为到达准确重载，仍拒绝错误条件与缺失 catch／finally 依赖。预算内及原有直接局部变量回归通过。 [实跑证据](logs/development/beta3-p0-when-branch-subject-navigation/manifest.json)

- [x] **P0-03 · 成员扩展前缀续行断点**。成员扩展运算符的跨行加号、减号和逻辑非保留作者操作数停点。官方 beta3 远程调试验证 11 个停点、从前缀行单步进入操作数、短路、副作用顺序及局部值。普通前缀、局部更新、扩展中缀和后备字段回归通过。 [实跑证据](logs/development/beta3-p0-member-extension-prefix-debugger/manifest.json)

- [x] **P0-03 · 私有前缀运算符独立帧**。同实例、私有、非内联的标量前缀运算符支持独立调试栈帧。官方 beta3 无头远程调试验证正常和异常单步进出、作者局部值、查询成员时的调用者行保全，以及跨实例和内联调用拒绝伪停点。五组相邻回归均通过。 [实跑证据](logs/development/beta3-p0-private-prefix-operator-frames/manifest.json)

- [x] **P0-03 · 私有二元 plus 独立帧**。同实例私有、最终、非内联的成员扩展 plus 支持独立调试帧和具名标量实参。官方 beta3 远程调试验证 Int／Long 重载、实参与局部值、右侧一次求值、正常与异常单步退出，并确认跨实例和内联调用无伪停。六组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-plus-operator-frames/manifest.json)

- [x] **P0-03 · 四种私有算术运算独立帧**。同实例、私有、非内联的成员扩展减、乘、除、取余支持独立调试帧。官方 beta3 无头远程调试确认 40 个预期停点、实参与局部值、右侧一次求值、单步退出和除零恢复。跨实例及内联调用无伪停，八组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-arithmetic-operator-frames/manifest.json)

- [x] **P0-03 · 私有标量比较独立帧**。同实例、私有、非内联的标量 compareTo 支持独立调试帧。官方 beta3 无头验证四种比较、跨行右操作数和 Long／Int 重载，共 44 个预期停点。局部值、求值顺序、正常及异常单步退出、跨实例和内联拒绝伪停均通过，六组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-scalar-comparison-frames/manifest.json)

- [x] **P0-03 · 私有包含及索引读取独立帧**。同实例私有、非内联的标量 contains 和单标量索引 get 支持独立调试帧。官方 beta3 无头验证 36 个预期停点，包括两种重载、跨行操作数、局部值、求值顺序和异常步出。跨实例与内联无伪停，七组相邻回归通过。 [实跑证据](logs/development/beta3-p0-private-membership-index-frames/manifest.json)

- [x] **合入后专项复验**。从干净提交 95f8d766 一次构建 Kotlin/Native 和编辑器组件。使用同一构建，官方 beta3 验证设备状态与清理、11 个成员扩展调试停点、第二标签四次未保存修改和字体缓存。八个命令均退出 0。[统一产物与日志](logs/development/beta3-p0-device-debugger-overlay-font-integrated/manifest.json)

- [x] **TriangleMesh、独立调试帧和导出编辑器联合复验**。从干净提交 37d478f11 构建同一原生库和编辑器组件，运行 TriangleMesh、私有前缀三组调试、本地设备状态、第二标签及图标交接。十条命令均退出 0，实跑前后产物摘要一致。[统一证据](logs/development/beta3-p0-mesh-private-prefix-export-overlay-integrated/manifest.json)

- [x] **音频、图像、资源、调试与编辑器联合复验**。从干净提交 36e34de30 构建同一原生库和编辑器组件，16 条命令全部退出 0。覆盖两个交接门禁、整数键资源与真实 Inspector、私有算术帧、138 个场景 UID、第二标签四次未保存修改和限定 when 导航。[同构建产物与日志](logs/development/beta3-p0-audio-texture-resource-arithmetic-codeedit-integrated/manifest.json)

- [x] **比较调试与资源加载联合复验**。从干净提交 48b35859e 构建同一原生库和编辑器组件。真实远程调试核对 44 个停点、24 个独立帧及负控。同步资源交接、线程加载、原有错误域和 139 个场景 UID 均通过，11 条命令全部退出 0。[同构建证据](logs/development/beta3-p0-resource-compare-integrated/manifest.json)

整轮第 4 步及后续发布门槛见第三组。完整验收记录见[已具备能力](docs/COMPLETED_CAPABILITIES.md)。
