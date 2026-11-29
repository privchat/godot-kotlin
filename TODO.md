# Godot Kotlin 待办

目标基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（c51ff06e8）。本清单记录仍需实现的行为、待验证的边界及发布事项。已实现能力及专项证据见[已具备能力](docs/COMPLETED_CAPABILITIES.md)，整体验收状态见[能力矩阵](docs/CSHARP_PARITY_MATRIX.md)和 [macOS 核销表](docs/MACOS_SIGNOFF.md)。

## 第一组 · 本地开发缺口

P0-01／02、P0-03、P0-04／05、P0-06 可并行，P0-07 随对应工作流补齐。

- [ ] **P0-01 · 源码索引与编辑缓冲区**。为仍缺失的补全和跳转符号形态建立真实 CodeEdit 反例并修复。补剩余非字词符号的安全确认。未闭合引号内的替换等待 CodeEdit 提供明确编辑范围。改写不匹配词尾等待 CodeEdit 提供明确编辑范围或仅替换候选。核对授权源码根、未保存缓冲区、作用域及超限拒绝。未知 ScriptEditorBase 子类的拒绝用例等待可构造的标签入口，实际悬停归 P0-09。
- [ ] **P0-02 · 调用语义与源码坐标**。最终源码采样后的非协作写入等待引擎提供原子校验与打开入口。取得入口后复验项目内和授权工作区的拒绝与缓冲区保全。对剩余调用形态先复现误跳或漏跳，再补齐可证明的候选闭包。保留不完整、不可见与歧义拒绝。其他平台的附件复查随相应平台环境验证。[竞态证据](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-03 · 调试器与性能分析**。按可复现的错误行、单步和局部值缺陷补齐自定义运算、区间、复合表达式及自定义或库内联的作者位置。动态除数先证明可安全求值，再读取局部值。用真实远程断点、单步及副作用顺序复验。跨语言全局排序等待 Godot 提供共同栈或排序标记。
- [ ] **P0-04 · 容器、Inspector 与方法边界**。补剩余整数键容器、嵌套和行容器及方法签名，逐项指定真实引擎入口与值域。补剩余 Array 键元素形态（含数组内的 Dictionary）、Dictionary 复合键的对象值及更广容器形态，继续验证 Godot 哈希与映射相等性。文件和传输仍须覆盖对象、类和脚本元数据。验证错型整次拒绝、替换及置空、保存重载、销毁和所有权回收。可空 ULong 数组按官方 SDK 能表达的 Variant 形状评估。[API 清单](docs/API_SURFACE.md)
- [ ] **P0-05 · 玩法 API 与编辑器虚方法**。按 API 清单补有真实入口的缺口及生命周期。通用导入重映射的其他目标平台随对应环境验证。原版资源预览的图像交付与 GPU 等待归 P0-12。Logger 注册变更与派发并发等待引擎同步保证。三个 AudioFrame 指针虚方法的范围以官方 .NET 公开入口为依据。[资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md)
- [ ] **P0-06 · Git 工作树、冲突和远端**。补关联工作树 Pull 在磁盘上的目录创建、删除与仅大小写改名。补 Unicode 等价改名的安全切换与恢复。实现编辑器内对受影响的已打开文件更新，逐缓冲区保全未保存内容、撤销和重做历史，避免重载其他标签页。处理剩余重叠结构冲突，以及整组递归更新的预检、中断恢复和其他子模块布局。逐项验证拒绝或中断后用户文件、子仓、索引和引用保全。用受控对端复验跨主机 IPv6 和唯一本地地址，补剩余 SOCKS、TLS 代理认证和授权远端路径边界。[恢复条件](docs/LINKED_PULL_RECOVERY.md) · [中断证据](logs/development/beta3-p0-unsigned-key-rows/README.md) · [远端边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] **P0-07 · 官方 C# 对照**。补尚未覆盖的编辑器回调和本批 API 工作流，复用同输入及同引擎入口，记录结果、拒绝和生命周期。[C# 基线](logs/development/beta3-constructors-debug-postimport/csharp-reference.json)

## 第二组 · 环境与引擎入口

- [ ] **P0-08 · 第三方原生扩展与 GridMap**。取得 Privchat SDK 或可加载的可信构建后复验 Kotlin 共存、加载与退出。GridMap 自定义替换注册须有官方或可选引擎入口。[环境证据](logs/development/beta3-p0-cache-debugger-exact-maps-submodules/README.md) · [入口边界](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-09 · 实际窗口悬停**。在独立图形环境验证指针触发、提示框绘制及失效隐藏。
- [ ] **P0-10 · VS Code CodeLLDB 附着与恢复**。在装有 VS Code 和 CodeLLDB 的独立图形环境，用开发签名进程验证选进程、作者源码映射、断点、继续与恢复。[本机条件](logs/development/beta3-p0-collection-prefix-workflows/README.md)
- [ ] **P0-11 · 原生界面与应用窗口**。验证断点槽点击与绘制（P5-341）、原生菜单、Gizmo 拖拽、原生对话框、Connections 子窗口指针与 LaunchServices 游戏窗口。
- [ ] **P0-12 · GPU 与视频输出**。用 RenderingDevice 验原版资源预览实际图像交付、像素读回、等待和取消，验证视频 GPU 输出及 MultiMesh 逐实例变换、颜色和自定义分量。[GPU 边界](logs/development/p5-228-gpu-headless.log)
- [ ] **P0-13 · 签名、公证与最终产物**。本机未检出有效代码签名身份。取得 Developer ID Application 和发布凭据后给同一候选的独立应用签名及公证。核对与 Debug／Release 产物的来源关系、校验值和实际运行。

## 第三组 · 待执行的验收与发布

- [ ] **统一回归**。功能范围核对完并收到统一验收指示后冻结一个 SHA，从干净副本运行锁定 beta3 十步无头回归、Kotlin/Native 门禁、CodeEdit、C# 对照和 Debug／Release 导出。记录退出码、原始日志和产物校验值。[验收规则](docs/SPEC.md#验收与发布)
- [ ] **发布并确认远端 SHA**。统一验收通过后更新 SPEC、能力矩阵、已具备能力及剩余待办，发布验收产物并核对对应远端提交。
- [ ] **P0-14 · Apple Silicon 远端 CI 与产物追溯**。用可读私有 Actions 的凭据核对同一 SHA 的运行、上传日志及产物和工具锁。
