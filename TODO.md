# Godot Kotlin 待办

基线为 macOS Apple Silicon、官方 Godot 4.8-beta3（`c51ff06e8`）。范围内 **83 项，74 项完整验收、9 项部分验收**，另有 5 项范围外。数字来自逐项核销表。下列差距块按工作流组织，一个块可能对应多个矩阵行。见 [macOS 核销表](docs/MACOS_SIGNOFF.md)、[C# 对等矩阵](docs/CSHARP_PARITY_MATRIX.md) 和 [已具备能力](docs/COMPLETED_CAPABILITIES.md)。

各块先验收现有实现，再从仍有缺口的条目实施。代码进入验收前保持“待验”，通过后把行为范围、基线、退出码和原始证据移入已具备能力并更新矩阵。实跑见 [beta3 基线](logs/development/beta3-p0-p4/README.md)、[跨模块导航与 Window](logs/development/beta3-window-and-navigation/README.md) 和 [构造器、调试与场景后处理](logs/development/beta3-constructors-debug-postimport/README.md)。

## 近期已完成并验收

- [x] **源码分析和导航**。显式导入值与枚举补全、悬停失效清理、库附件中的泛型和回调构造器精确跳转及错配拒绝。[补全与悬停证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [构造器导航证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **调试器**。跨行布尔短路、局部赋值与自定义算术断点，以及可证明为奇数的 Int／Long 动态除数，均经真实远程停点验证。[短路和赋值证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [动态除数证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **API 与 Inspector**。字符串行字典支持 String、Int64、引擎枚举和位标志键，覆盖可空及非空单元、错型拒绝、保存重载和清理。[基础字典证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [枚举键证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **Git**。混合换行和裸 CR 精确合并、授权绝对路径的分支传输与子模块检出和更新。[合并证据](logs/development/beta3-editor-workflows-consolidated/README.md) · [绝对路径证据](logs/development/beta3-bounded-container-navigation-git/README.md)
- [x] **官方 beta3 本地回归与 C# 对照**。提交 `040f64fa` 十步无头回归、36 组 C# 共享对照和 Debug／Release 各 64 场 ARM64 验证通过。托管导出定制及固定注册集合下的 Logger 并发派发已有对照。[本地整批证据](logs/development/beta3-bounded-container-navigation-git/README.md) · [导出与 Logger 证据](logs/development/beta3-editor-workflows-consolidated/README.md)

以下各节保留未完成或待复验的范围，能力总表见 [已具备能力](docs/COMPLETED_CAPABILITIES.md)。

## 1. Kotlin 源码分析和导航

官方 macOS beta3 的无头主流程已验收，包含 Gradle 源码根刷新、大型索引、K2 调用导航及属性悬停。以下是完整工作流核销前的剩余项。[已验收范围与证据](docs/COMPLETED_CAPABILITIES.md#kotlin-源码分析和导航的-p1p4-验收)

- [ ] **P2 · 索引与编辑缓冲区**。补验其他符号形态的补全和悬停，并保留取消、过期、索引截断和未保存缓冲区保护。未知 ScriptEditorBase 子类的拒绝路径需能注册该类并创建标签页，官方 beta3 基类不可实例化。
- [ ] **P3 · 调用语义与源码坐标**。继续核对有界附件之外和无法验证唯一目标的别名，以及尚未覆盖的调用签名组合。用真实 CodeEdit 核对精确坐标、错配拒绝及缓冲区保护。
- [ ] **P4 · 最终工作流验收**。用独立图形环境验证系统窗口的鼠标悬停触发和提示框实际渲染。任何后续 P2 或 P3 代码改动都需要按官方 beta3 对新的精确提交复跑十步无头验收。

[编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器) · [独立分析器用例](binding/compiler-tools/analysis-probe/README.md)

## 2. 调试器和性能分析（5.1、5.2、5.4、5.7）

- [ ] 补仍无可靠源码锚点的自定义运算及区间、尚未验证的复合表达式形状与自定义或库内联。对其余动态除数，先证明可安全求值，再提供局部变量见证。用真实断点、单步及副作用顺序验证。
- [ ] 在图形环境验证 VS Code CodeLLDB 附着，覆盖选择开发签名进程、映射作者源码、断点和继续。跨语言全局排序待 Godot 提供共同栈或排序标记。

[调试验收与现有覆盖](docs/MACOS_SIGNOFF.md)

## 3. API、Inspector 与虚方法（1.2、1.3、1.15）

- [ ] 按普查补验仍未确认的玩法与编辑流程。实时音频混音、原生 AudioFrame 指针、Logger 注册变更与派发并发待补线程和生命周期证据。视频 GPU 输出待从渲染环境取证。
- [ ] 补其他整数键、非字符串元素的枚举行字典，以及尚未验收的嵌套字典、行容器导出和方法形状。验收覆盖精确整数、错型整次拒绝、替换及置空、保存重载、宿主销毁和所有权回收。超出 Godot 有符号 INT 的元素需要无损表示。

[API 清单与调用点](docs/API_SURFACE.md) · [Inspector 精度证据](logs/development/p5-260-inspector-precision.log)

## 4. Git 和原生编辑器扩展

- [ ] 补现有授权本地裸仓及已核验布局之外的子模块更新、尚未支持的工作树及结构冲突、非回环 TCP／SOCKS、其余 TLS 代理认证及超出规范文件 URI 和精确授权绝对路径的远端边界。只有在可证明保留子仓和工作文件时才扩展写入范围。[已核对的 Git 边界](logs/development/beta3-qualified-navigation/vcs-refusal.json)
- [ ] 在获准加载的本地构建上复验 Privchat 与 Kotlin 共存。已预装二进制在 dyld 映射阶段停住。GridMap 自定义替换注册当前依赖可选的引擎接口改动，按独立范围评估。

## 5. C# 对照和 beta3 整批验收（8.1、8.5）

- [ ] 为尚未覆盖的编辑器回调补官方 C# 对照。在对应环境验收真实 IDE 附着和恢复。
- [ ] 验收通过后核对远端提交的 GitHub Actions 在 Apple Silicon 实际运行，并查验上传的日志及产物可追溯到同一提交和工具锁。

[P5-336 C# 基线](logs/development/csharp-reference-p5336.log) · [统一验收规则](docs/SPEC.md#验收与发布)

## 6. 窗口、GPU 和签名（7.1 等）

- [ ] 在具备对应条件的环境复验原生断点槽的点击与绘制（P5-341）、原生菜单点击、Gizmo 拖拽、原生对话框与 Connections 子窗口指针、LaunchServices 游戏窗口。记录对应权限及环境。
- [ ] 在有 RenderingDevice 的环境验证 GPU 预览像素读回、等待及取消，并验证 MultiMesh 逐实例变换、颜色和自定义分量数组的写入与读回。
- [ ] 使用对应发布凭据验证独立应用签名、公证及最终产物。

[GPU 无头边界证据](logs/development/p5-228-gpu-headless.log)
