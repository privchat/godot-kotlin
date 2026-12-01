# Godot Kotlin 待办

目标基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（c51ff06e8）。本清单记录仍需实现的行为、待验证的边界及发布事项。已实现能力及专项证据见[已具备能力](docs/COMPLETED_CAPABILITIES.md)，整体验收状态见[能力矩阵](docs/CSHARP_PARITY_MATRIX.md)和 [macOS 核销表](docs/MACOS_SIGNOFF.md)。

## 第一组 · 本地开发缺口

P0-01／02、P0-03、P0-04／05、P0-06 可并行，P0-07 随对应工作流补齐。

- [ ] **P0-01 · 源码索引与编辑缓冲区**。为仍缺失的补全和跳转符号形态建立真实 CodeEdit 反例并修复。未闭合引号内的替换等待 CodeEdit 提供明确编辑范围。改写不匹配词尾等待 CodeEdit 提供明确编辑范围或仅替换候选。核对授权源码根、未保存缓冲区、作用域及超限拒绝。未知 ScriptEditorBase 子类的拒绝用例等待可构造的标签入口，实际悬停归 P0-09。
- [ ] **P0-02 · 调用语义与源码坐标**。最终源码采样后的非协作写入等待引擎提供原子校验与打开入口。取得入口后复验项目内和授权工作区的拒绝与缓冲区保全。对剩余调用、复杂接收者或数据流下的函数引用以及显式导入和有包声明的同包链之外的隐式引用、超出八段证明边界、改变类型参数位置或形状的泛型别名链，以及实参不明确或导入方式未覆盖的函数类型别名先复现误跳或漏跳，再补齐可证明的候选闭包。保留不完整、不可见与歧义拒绝。其他平台的附件复查随相应平台环境验证。[竞态证据](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-03 · 调试器与性能分析**。按可复现的错误行、单步和局部值缺陷补齐自定义运算、区间、复合表达式及自定义或库内联的作者位置。对仍无法证明的动态除数保留安全快照，补齐其他可证明的作者位置。对新增反例复验真实远程断点、单步及副作用顺序。补存储回调中尚未覆盖的未能确认源码形参声明、除明确声明为 Node 或 RefCounted 外的引擎对象与非标量形参、工作线程、无同实例活动引擎帧、未能确认返回目标、仅有 IR 钩子和异步形态，以及非标量和顶层扩展接收者、委托、非私有、非标量或缺少可核验作者位置的 inline getter／setter 独立栈帧，以及尚未覆盖的具体引擎类、非 Node2D 动态对象与普通或混合容器的访问器形参快照、未覆盖的访问器内部 IR 表达式和续行单步。跨语言全局排序等待 Godot 提供共同栈或排序标记。
- [ ] **P0-04 · 容器、Inspector 与方法边界**。以实际 Godot API 签名核对更深层或混合容器，逐项记录可表达的键、值域与引擎入口。可信模式读回复合键中的非 RefCounted 对象需要引擎在失败时回滚已创建对象，或提供可核验的安全解码入口。两版官方引擎均复现了返回 NIL 后节点仍存活且无对象句柄。取得入口后验证成功时的释放责任及拒绝时的清理。[失败清理证据](logs/development/beta3-p0-trusted-compound-failure/result.json) · 对未覆盖的容器验证错型整次拒绝、替换及置空、保存重载、销毁和所有权回收。Callable 方法目标的引擎序列化边界已有复现。[API 清单](docs/API_SURFACE.md) · [非引用计数对象的引擎释放证据](logs/development/beta3-p0-borrowed-compound-boundary/result.json)
- [ ] **P0-05 · 玩法 API 与编辑器虚方法**。按 API 清单补仍缺失的虚方法入口和生命周期，核对手写绑定、虚方法和枚举或结构参数的原生位宽。TextServerExtension 的结构化文本解析回调（`parse_structured_text`）等待引擎公开解析方法派发，已在官方普通版和 .NET 版复现。[引擎入口证据](logs/development/beta3-p0-text-server-structured-dispatch/result.json) 在 Windows 等目标系统验证 ResourceLoader 实际选中对应平台的导入资源。原版资源预览的图像交付与 GPU 等待归 P0-12。Logger 注册变更与派发并发等待引擎同步保证。 MovieWriter 帧输出需在 GDExtension 场景初始化阶段注册，在独立进程验证生命周期和帧音频入口。[启动时点](logs/development/beta3-p0-movie-writer-startup/result.json)[MovieWriter 边界](logs/development/beta3-p0-movie-writer-boundary/result.json)[资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md)
- [ ] **P0-06 · Git 工作树、冲突和远端**。补关联工作树 Pull 可证明安全的物理删目录，以及目录本身仅大小写或 Unicode 等价改名。目录改名需先解决 APFS 路径被替换时无法按 inode 提交的问题。补已打开 Kotlin 脚本需重新编译时的刷新、C# 程序集重载，以及已有撤销／重做历史的受影响标签、混合或无法预检的受影响标签、非普通文本的外部标签，以及使用外部编辑器的场景时的定向刷新，保全各标签的编辑历史。官方 beta3 的公开入口仍无法原位更新已打开 Kotlin 标签的原生时间戳。全局刷新清除无关标签重做历史的行为已复现。[定向刷新复现](logs/development/beta3-p0-submodule-split-index/targeted-reload.log)处理剩余重叠结构冲突，以及整组子模块对非回环 Git daemon、多个 HTTPS 端点、代理和其他网络协议的对象预检、跨子仓的原子更新、支持整组原子提交和回滚的持久化日志、缺失普通文件合计超过 32 个，或待恢复子树与散文件的父目录无法核验、正向或反向仍有超过 32 份异侧文件、或文件内容无法核验时的恢复和续跑，并保全无法核验的文件和索引条目。嵌套结构的应用与回滚、混合暂存下无法核验父路径、无法核验结构前置项、缺少现存父目录见证或正反树路径集合不一致的普通目录恢复、缺少同目录可信见证、超过文件上限或无法核验异侧内容时的恢复，以及缺失祖先同时包含无法核验路径时的恢复、需要创建新共享分片的分离索引修复与其他暂存重建，以及跨子仓原子回滚、多个不相干结构槽整体缺失和其他未核验布局仍待完成。继续处理成员身份或布局无法核验的保全目录，并在对应条件具备时复验导出。逐项验证执行、拒绝或中断后用户文件、子仓、索引和引用保全。用受控对端复验跨主机 IPv6 和唯一本地地址，复验其他 SOCKS 路由、TLS 代理认证和授权远端路径边界。[恢复条件](docs/LINKED_PULL_RECOVERY.md) · [APFS 目录竞态复现](logs/development/beta3-p0-linked-folded-leaf-batches/result.json) · [中断证据](logs/development/beta3-p0-unsigned-key-rows/README.md) · [远端边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] **P0-07 · 官方 C# 对照**。补尚未覆盖的编辑器回调和 API 工作流，复用同输入及同引擎入口，记录结果、拒绝和生命周期。复合键可信读回复验依赖 P0-04。补需要图形环境的编辑器回调及视频、图像生命周期对照。[C# 基线](logs/development/beta3-constructors-debug-postimport/csharp-reference.json)

## 第二组 · 环境与引擎入口

- [ ] **P0-08 · 第三方原生扩展与 GridMap**。取得 Privchat SDK 或可加载的可信构建后复验 Kotlin 共存、加载与退出。GridMap 自定义替换注册须有官方或可选引擎入口。[环境证据](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md) · [入口边界](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-09 · 实际窗口悬停**。在独立图形环境验证指针触发、提示框绘制及失效隐藏。
- [ ] **P0-10 · VS Code CodeLLDB 附着与恢复**。在装有 VS Code 和 CodeLLDB 的独立图形环境，用开发签名进程验证选进程、作者源码映射、断点、继续与恢复。[本机条件](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-11 · 原生界面与应用窗口**。验证断点槽点击与绘制（P5-341）、原生菜单、Gizmo 拖拽、原生对话框、Connections 子窗口指针与 LaunchServices 游戏窗口。
- [ ] **P0-12 · GPU 与视频输出**。用 RenderingDevice 验原版资源预览实际图像交付、像素读回、等待和取消，在真实设备检查 XR VRS 纹理格式派发、视频双帧像素和 MultiMesh 逐实例变换、颜色、自定义分量读回。[beta3 复验入口和无设备对照](logs/development/beta3-p0-editor-containers-ci/README.md)
- [ ] **P0-13 · 签名、公证与最终产物**。本机未检出有效代码签名身份。取得 Developer ID Application 和发布凭据后给同一候选的独立应用签名及公证。核对与 Debug／Release 产物的来源关系、校验值和实际运行。

## 第三组 · 待执行的验收与发布

- [ ] **统一回归**。以四组上下文专项为前置证据，冻结一个 SHA，从干净副本运行锁定 beta3 十步无头回归、Kotlin/Native 门禁、CodeEdit、C# 对照和 Debug／Release 导出。记录退出码、原始日志和产物校验值。[验收规则](docs/SPEC.md#验收与发布) · [最新冻结版未保存缓冲区失败](logs/development/beta3-p0-r96-frozen-overlay/README.md) · [补全队列竞争专项](logs/development/beta3-p0-stale-completion-queue/README.md) · [最新冻结版编辑器总时限证据](logs/development/beta3-p0-round93-editor-budget/README.md) · [本轮合入专项](logs/development/beta3-p0-round93-integrated/result.json) · [冻结版 TextEdit 退出诊断与无头探针复验](logs/development/beta3-p0-headless-minimap-layout/result.json) · [展开 Pull 超时复现](logs/development/beta3-p0-expanded-pull-unified-timeout/README.md) · [专项复验](logs/development/beta3-p0-expanded-pull-batched-proof/result.json) · [正式套件子项复验](logs/development/beta3-p0-expanded-pull-frozen-recheck/result.json) · [冻结版编辑器失败证据](logs/development/beta3-p0-frozen-compiler-graph-context/README.md) · [本轮原生和双配置导出](logs/development/beta3-p0-round77-clean-export/result.json) · [四组上下文专项](logs/development/beta3-p0-context-partition-recheck/result.json) · [较早冻结回归结果](logs/development/beta3-p0-r77-frozen-unified-result/ci-results.json) · [CodeEdit 断言修复和冻结版实跑](logs/development/beta3-p0-r84-frozen-annotation-gate/README.md) · [默认 CodeEdit 回归与修复](logs/development/beta3-p0-reference-budget-provenance/README.md) · [最新候选的两个无头导出](logs/development/beta3-p0-round83-exports/result.json)
- [ ] **发布整体验收产物并确认远端 SHA**。统一验收通过后更新 SPEC、能力矩阵、已具备能力及剩余待办，发布验收产物并核对对应远端提交。
- [ ] **P0-14 · Apple Silicon 远端 CI 与产物追溯**。在私有 Actions 实跑候选提交，下载该次运行的产物，核对清单、工具锁、十步结果和 Debug／Release 包摘要。
