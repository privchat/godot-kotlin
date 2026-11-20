# Godot Kotlin 待办

基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（`c51ff06e8`）。范围内 **83 项，74 项完整验收、9 项部分验收**，另有 5 项范围外。数字来自逐项核销表。下列差距块按工作流组织，一个块可能对应多个矩阵行。见 [macOS 核销表](docs/MACOS_SIGNOFF.md)、[C# 对等矩阵](docs/CSHARP_PARITY_MATRIX.md) 和 [已具备能力](docs/COMPLETED_CAPABILITIES.md)。

各块先验收现有实现，再从仍有缺口的条目实施。代码进入验收前保持“待验”，通过后把行为范围、基线、退出码和原始证据移入已具备能力并更新矩阵。实跑见 [beta3 基线](logs/development/beta3-p0-p4/README.md)、[跨模块导航与 Window](logs/development/beta3-window-and-navigation/README.md) 和 [构造器、调试与场景后处理](logs/development/beta3-constructors-debug-postimport/README.md)。

## 1. Kotlin 源码分析和导航

官方 macOS beta3 的无头主流程已验收，包含 Gradle 源码根刷新、大型索引、K2 调用导航及属性悬停。以下是完整工作流核销前的剩余项。[已验收范围与证据](docs/COMPLETED_CAPABILITIES.md#kotlin-源码分析和导航的-p1p4-验收)

- [ ] **P2 · 索引与编辑缓冲区**。覆盖其余符号形态的补全和悬停。普通及可空接收者的属性、单例成员、枚举项及其类型别名补全已验收，枚举项可定位项目源码声明。扩展属性已通过完整索引定位和截断时的拒绝验收。未知 `ScriptEditorBase` 子类拒绝需在能注册该类并创建标签页的环境复验，官方 beta3 的基类不可实例化。
- [ ] **P3 · 调用语义与源码坐标**。覆盖其余调用组合。上下文接收者 lambda、in 投影别名与默认表达式组合已验收。已验收内建和限定类名参数的构造器锚点拒绝，包含可核对的默认表达式。嵌套泛型参数类型错配已验收。已验收普通、命名及整体可空函数类型。已验收带接收者、挂起和上下文的函数类型，以及显式泛型默认值的签名核对。同文件可证明的非泛型别名链已验收。仍待验证跨文件或无法唯一确认的别名及其他调用组合。
- [ ] **P4 · 最终工作流验收**。用独立图形环境验收系统窗口的鼠标悬停触发和实际渲染。无头 CodeEdit 已验证长提示框的宽度、截断、声明行和清理。P2–P3 剩余项完成后，再对最终提交复跑官方 beta3 十步无头回归。

[编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器) · [独立分析器用例](binding/compiler-tools/analysis-probe/README.md)

## 2. 调试器和性能分析（5.1、5.2、5.4、5.7）

- [ ] 扩展合成表达式、无花括号语法、自定义或库内联、逃逸闭包与局部值。为自定义运算及区间、尚无非零证明的动态除数及仍未覆盖的复合条件（同宽奇数乘法与按位推导的纯动态奇数因子已验收）、尚未验收的 reified 类型测试、其余复合 `if`／`when`、有副作用的布尔操作数和无法证明到达路径均已赋值的续行逐类确认可用源码锚点。用真实调试器核对断点、单步、未执行分支与副作用顺序。
- [ ] 实机验证 VS Code CodeLLDB 等 GUI IDE 的附着操作，覆盖选择开发签名进程、映射作者源码和停止后继续。Xcode LLDB DAP 已无头验收。官方 beta3 对 C# 与 Kotlin 同样只提供各语言独立栈，跨语言全局排序取决于引擎提供共同栈或排序标记。

[调试验收与现有覆盖](docs/MACOS_SIGNOFF.md)

## 3. API、Inspector 与虚方法（1.2、1.3、1.15）

- [ ] 按普查和可复核的引擎调用方优先补齐 macOS 可达的虚方法及类型化签名。先覆盖对玩法与资源制作有影响的路径。实时音频混音、原生 AudioFrame 指针、视频 GPU 输出和 Logger 注册变更与派发并发的用法需要相应线程与生命周期证据。
- [ ] 补剩余导出容器形状与 Inspector 精确编辑。已验收枚举键配整数行、位标志键配可空枚举行及可空 Int64 平面字典。优先处理其余枚举键、其他整数键容器、嵌套字典与行容器、嵌套方法签名，以及超出双精度整数精确范围的受影响容器。超出 Godot 有符号 INT 的元素需要可无损的新表示。验收覆盖错型整次拒绝、替换及置空、保存重载、宿主销毁和所有权回收。

[API 清单与调用点](docs/API_SURFACE.md) · [Inspector 精度证据](logs/development/p5-260-inspector-precision.log)

## 4. Git 和原生编辑器扩展

- [ ] 已验收未初始化子模块的拒绝与状态保留。子模块本地配置初始化已验收。已验收在受控本地对端检出未填充子模块。已验收受管子模块的本地干净分离 HEAD 快进。补需要取回新提交或其他子模块工作树形态的更新、其他检出环境及工作树切换、改写工作区及提交形状，非回环 TCP／SOCKS、其余 TLS 代理认证及文件远端路径边界。补充祖先、目录和路径同时变化的组合测试。混合换行和裸 CR 维持整侧选择，扩面须证明结果可安全恢复。[已核对的 Git 边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] 按实际插件验证第三方原生扩展兼容性。GridMap 自定义替换注册当前依赖可选的引擎接口改动，按独立范围评估。

## 5. C# 对照和 beta3 整批验收（8.1、8.5）

- [ ] 继续比较真实 IDE 附着工作流，并补齐其余编辑器回调的官方对照。官方 ScriptBacktrace 按语言返回调用栈，C# 的引擎局部变量回调为空，已具备能力记录了两侧这一差异。
- [ ] 验收通过后核对远端提交的 GitHub Actions 在 Apple Silicon 实际运行，并查验上传的日志及产物可追溯到同一提交和工具锁。

[P5-336 C# 基线](logs/development/csharp-reference-p5336.log) · [统一验收规则](docs/SPEC.md#验收与发布)

## 6. 窗口、GPU 和签名（7.1 等）

- [ ] 在具备对应条件的环境复验原生断点槽的点击与绘制（P5-341）、原生菜单点击、Gizmo 拖拽、原生对话框与 Connections 子窗口指针、LaunchServices 游戏窗口。记录对应权限及环境。
- [ ] 在有 RenderingDevice 的环境验证 GPU 预览像素读回、等待及取消，并验证 MultiMesh 逐实例变换、颜色和自定义分量数组的写入与读回。
- [ ] 使用对应发布凭据验证独立应用签名、公证及最终产物。

[GPU 无头边界证据](logs/development/p5-228-gpu-headless.log)
