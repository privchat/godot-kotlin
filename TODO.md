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

- [ ] **统一回归**。本地功能缺口收尾后，在同一个干净候选 SHA 上完成锁定的官方 beta3 十步无头回归。归档 Kotlin/Native 门禁、官方 .NET 对照、Debug／Release 导出和同一候选的产物摘要。冻结提交 `dc8bb92e0` 的十步已全部退出 0，最近 main 仍待整轮复验。 [十步证据](logs/development/beta3-formal-dc8-all-ten-steps/manifest.json) · [导出证据](logs/development/beta3-formal-dc8-exports-demo/manifest.json) · [验收规则](docs/SPEC.md#验收与发布) · [历史结果](docs/COMPLETED_CAPABILITIES.md#官方-beta3-无头回归历史)
  - 冻结提交 `0cdb6f5a3` 的归档预检、部署构建和 Kotlin/Native 门禁通过。第 4 步因授权后的未跟踪文本差异为空而退出 1。已定位并修复，修复候选待跑十步。 [原始失败和专项复验](logs/development/beta3-p0-main-empty-git-diff/manifest.json)
  - 冻结提交 `222a9d6e4` 的前三步通过，第 4 步在导航源探针复现异步地图尚未发布时查询返回空路径。共享探针已按地图迭代同步，19 次专项通过。 [失败与复验证据](logs/development/beta3-p0-main-nav-map-synchronization/manifest.json)
  - 冻结提交 `5d9725c08` 的第 4 步已通过导航与 Git 预览，随后在大批量 Pull 测试夹具的本地克隆触发 5 秒超时。夹具的本地克隆时限调整为 30 秒，10 个大批量 Pull 实例及可控慢克隆的回滚复验通过。 [失败与复验](logs/development/beta3-p0-main-linked-pull-fixture-clone/manifest.json)
  - 冻结提交 `fd1853e27` 的第 4 步已通过大批量 Pull，随后复现二进制别名补全缺失。已修复并通过原编译器图及拒绝专项，修复提交待整轮复验。 [失败和复验](logs/development/beta3-p0-main-binary-alias-scope/manifest.json)
  - 冻结提交 `166d3c708` 已通过编译器图。第 4 步在三组旧拒绝断言和接收者链外层超时停止。已校准断言和时限，四组原生导航与接收者链专项全部通过。 [失败和复验](logs/development/beta3-p0-main-receiver-contracts/manifest.json)
  - 冻结提交 `4b9290880` 的前三步通过。第 4 步完成接收者链和 Git 工作流后，七项缓冲区专项超过原 240 秒总时限。补跑基线复现四项误拒绝，已修复宿主漏传的 Native opt-in 并调整专项总时限。七项复验全通过，本提交待十步复验。 [失败和复验](logs/development/beta3-p0-main-overlay-native-opt-ins/manifest.json)
  - 冻结提交 `cd03d1d53` 的第 4 步通过七项缓冲区专项、144 项关联工作树文件用例和编辑器热重载，随后被旧调试断言拦截。已对齐整数键 Map 的结构化预期，完整断点专项与远程 Watch 的读取、拒绝用例均通过。 [失败和复验](logs/development/beta3-p0-main-reified-int-map-watch/manifest.json)
  - 冻结提交 `052394f24` 的第 4 步通过完整断点验证，在场景导入器遇到有限 Vector2 的旧拒绝预期。校准后，场景导入器和该步骤后续九个无头检查均通过专项复验。新冻结提交待十步回归。 [失败和复验](logs/development/beta3-p0-main-scene-import-vector-contract/manifest.json)
  - 正式无头回归入口已纳入菜单类型化元数据、18 项整数区间 Watch 和 Git 缓冲区差异面板。三个入口已分别复跑，通过了官方 .NET 元数据对照。 [门禁证据](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json)
  - 提交 0e099884 的干净构建、Native 门禁、资源字典和串行导出专项通过。首次并行实跑中 Godot 在写完 PCK 后退出 -6。同一库和原参数串行复验通过。崩溃地址与锁定源码对照后指向 Godot `EditorHelp` 文档再生成线程。触发条件和 Kotlin 扩展影响待核实；macOS 拒绝调试附加，无扩展对照没有取得有效退出码。[地址核对与对照限制](logs/development/beta3-p0-export-shutdown-symbolication/manifest.json)[复验与原始故障](logs/development/beta3-p0-round221-resource-export-integrated/manifest.json)
- [ ] **发布整体验收产物并确认远端 SHA**。统一验收通过后更新 SPEC、能力矩阵、已具备能力及剩余待办，发布验收产物并核对对应远端提交。
- [ ] **P0-14 · Apple Silicon 远端 CI 与产物追溯**。在私有 Actions 实跑候选提交，下载该次运行的产物，核对清单、工具锁、十步结果和 Debug／Release 包摘要。 已核对 SSH 推送。GitHub CLI 在本机缺少私有 Actions 读取授权，远端运行及产物待核实。

## 最近已验收

- [x] **P0-04／05／07 · 场景导入选项的有限向量**。真实 Kotlin 场景导入器接收有限 Vector2，保持来源字典，释放返回节点。非有限 Vector2、原生 Array、非文本键与非 Dictionary 仍拒绝。两轮导入、重导入和注销均通过。 [实跑证据](logs/development/beta3-p0-main-scene-import-vector-contract/manifest.json)

- [x] **P0-03 · reified 续行与整数键 Map 局部值**。真实 Godot 终端调试器核对 21 个停点、停点顺序和局部值。三处整数键 Map 精确报告 `{ 1: ["text"] }`。远程 Watch 的 4 个读取和 4 个边界停点通过。 [实跑证据](logs/development/beta3-p0-main-reified-int-map-watch/manifest.json)

- [x] **P0-01／02 · 大型源码域的未保存标签导航**。编辑器 Native 编译使用与 Gradle 相同的三个 opt-in。真实 CodeEdit 在 8 个未保存标签、256,000 字符及普通文本标签的两种顺序下准确定位未保存声明。9 标签、256,001 字符、保留标记和错型实参仍拒绝。 [实跑证据](logs/development/beta3-p0-main-overlay-native-opt-ins/manifest.json)

- [x] **P0-01／02 · 构造别名、函数值和推断工厂的精确导航核销**。真实 CodeEdit 核对直接和别名构造中函数值遮蔽、字符串模板与显式工厂的实际声明。可核验推断工厂定位到精确扩展。候选遗漏、无效实参和不支持的包限定形态仍拒绝。接收者专项的外层时限由实测引擎限额和夹具准备时间推导。 [实跑证据](logs/development/beta3-p0-main-receiver-contracts/manifest.json)

- [x] **P0-01／02 · 超预算项目中的 Kotlin 二进制扩展别名补全**。真实 CodeEdit 在按前缀补全时把未在源码声明的别名交给 K2 解析，先排除可能冲突的源码前缀。标准库扩展别名返回精确候选，缺失导入和错误接收者保持拒绝，1,116 文件编译器图通过。 [实跑证据](logs/development/beta3-p0-main-binary-alias-scope/manifest.json)

- [x] **P0-06 · 未跟踪文本差异在空补丁时仍可预览**。macOS 的 base64 对空 Git 输出写出单个换行。修复后可区分成功的空补丁和命令失败。官方标准版和 .NET 版均验证授权后的原生并排与统一视图、无授权隐藏、CRLF、尾部空白与无末尾换行。空索引文本、长行 UTF-8、冲突与历史专项通过。 [实跑证据](logs/development/beta3-p0-main-empty-git-diff/manifest.json)

- [x] **P0-01／02 · try 提前退出后由 catch 产生结果的补全和跳转**。真实 CodeEdit 在 9 和 809 文件工程验证 try 主体返回或抛出、catch 继续抛出或提供结果。较大工程四项精确补全、四处定义跳转与 60 项前缀回归通过。拒绝错误实参、越域局部值和缺失候选，保留草稿。 [实跑证据](logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-03 · 标准 Kotlin 整数区间和等差数列的作者 Watch**。官方 beta3 在真实作者断点验证 18 项 Watch，包含 Long 极值、空区间、递减步长和嵌套区间。超出 64 项时拒绝快照，源程序正常返回结果。官方 GDScript 对照通过 16 项。 [实跑证据](logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-04／05／07 · OptionButton 和 PopupMenu 元数据快照写入**。Kotlin 与签名官方 C# 经真实弹出菜单快捷键触发选项，保存 StringName 字典键、嵌套打包值、精确 Int64 和资源引用。越界或引用失效的写入被拒绝，清空后资源回收。已接入正式 C# 对照门禁。 [实跑证据](logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-06 · 未保存缓冲区与 Git 索引比较保留长行 UTF-8**。官方标准版和 .NET 版通过真实编辑器中的公有差异查询核对跨读取块的 UTF-8，拒绝无效 UTF-8 和 NUL，接受空索引文本。原生历史面板及编辑缓冲区面板回归通过，文件、索引与引用保持原字节。 [实跑证据](logs/development/beta3-p0-main-terminal-try-signed-ranges-option-metadata-index-utf8/manifest.json)

- [x] **P0-01／02 · 先清理再提前退出的分支补全**。真实 CodeEdit 在 9 和 809 文件工程验证 if、when 和 catch 分支先清理再返回或抛出。大工程四项菜单、四处定义跳转与 57 项前缀回归通过。拒绝越域局部值、错误实参和缺失候选，保留草稿。 [实跑证据](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-03 · StringBuilder 的作者 Watch**。官方 beta3 在真实缓冲池及边界断点通过 27 项 Watch。预览保留清空前后的实际文本、Unicode 和嵌套文本。超预算或无效内容显示拒绝，自定义 CharSequence 的访问器没有调用。 [实跑证据](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-04／05／07 · Animation VALUE 键的复合值写入**。Kotlin 与官方 C# 通过类型化关键帧插入、替换、保存、重载和 AnimationPlayer 离散播放。保留字典类型、打包数组、资源引用和关键帧过渡，拒绝错误轨道或已释放资源。已接入正式 C# 对照门禁。 [实跑证据](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

- [x] **P0-06 · 原生 Git 差异保留跨缓冲区的 UTF-8**。超过 65,534 字节的真实文本行将汉字分在 Godot 的两个读取块。官方标准版和 .NET 版实际 Git 历史面板和公有差异查询均保留完整原文。工作文件、索引和引用保留原字节。 [实跑证据](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json)

较早批次和原始验收链接见[已具备能力](docs/COMPLETED_CAPABILITIES.md#逐项历史验收)。
