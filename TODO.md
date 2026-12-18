# Godot Kotlin 待办

更新于 2026-12-19。目标为 macOS Apple Silicon 上的官方 Godot 4.8-stable（`6b1d9928d`）C# 工作流。**可用于游戏原型和项目试用，尚未达到完整对等。**

**还剩 12 项，其中 6 项有本地开发缺口，4 项待独立桌面验收，2 项待发布权限。** 按工作流统计，子项通过后只缩小对应缺口。

**12 月 19 日最新进度**

| 工作流 | 已通过 | 仍需验证或实现 |
|---|---|---|
| P0-11 编辑器 | [普通标签模板补全](logs/development/stable-4.8-script-template/README.md)及[方向键、确认、取消与焦点恢复](logs/development/stable-4.8-template-keys/README.md)、[等待期间切换焦点或按 Esc 取消](logs/development/stable-4.8-template-focus/README.md)及[随滚动与缩放调整列表](logs/development/stable-4.8-template-placement/README.md)已通过无头验证 | 独立桌面菜单与实体键鼠 |
| P0-03 调试 | [reified 下标](logs/development/stable-4.8-reified-index/README.md)两种编译失败样例修复后通过 480 个停点 | 嵌套内联单步、工作线程求值和跨语言帧排序 |
| P0-12 GPU | [GraphEdit 拖线离屏对照](logs/development/stable-4.8-graph-canvas/README.md)本地补丁版 8 次通过，原生窗口待验。[双档离屏包](logs/development/stable-4.8-touch-metal-products/README.md)32 次共 192 帧通过。[双语离屏 Metal 触控](logs/development/stable-4.8-touch-metal/README.md)24 次共 136 帧通过，三种漏接经脚本适配修正。[Metal 与 MoltenVK 离屏对照](logs/development/stable-4.8-gpu-control/README.md)24 次退出正常，96 次错误日志均拒绝 | 原生窗口呈现和交互仍需独立桌面 |

**P0 工作流分组**（按开发影响排序）

| 数量 | 范围 | 下一步 |
|---|---|---|
| 6 | P0-02 至 07 · 本地功能 | 先补调试断点、复杂容器和虚方法，再核对导航、跨语言行为和 Git |
| 4 | P0-09 至 12 · 交互和图形 | 独立桌面验证原生窗口、外部调试器及 GPU 实际显示 |
| 2 | P0-13 至 14 · 发布 | 补齐签名、公证凭据和远端 CI 认证 |

## 第一组 · 本地开发缺口

按游戏开发影响排序。每项先复现差异，修复后用同一输入核对 Kotlin 与 C#。关闭子项时将证据移入能力文档，保留仍有差异的条件。

- [ ] **P0-03 · 调试器与性能分析**。在[双重上界与双档回归](logs/development/stable-4.8-bounded-index/README.md)及[跨文件可空字符串与数值下标](logs/development/stable-4.8-external-null-index/README.md)基础上补内联辅助函数内部设断、其他交叉类型约束的复合表达式单步和局部变量。在[字符串索引显式浮点转换](logs/development/stable-4.8-mixed-watch/README.md)和[三类主线程实例的选帧与显式调用](logs/development/stable-4.8-evaluator-owners/README.md)基础上补工作线程的远程成员求值与生命周期验证、调用中途卸载脚本的拒绝路径、字符串查询以外的非整数复合实参、混合类型运算与泛型对象显式求值，自动枚举不得触发用户 getter。逐例核对源代码行、停点顺序和副作用次数。跨语言帧排序还需共同栈标记。[范围](docs/ACCEPTANCE_HISTORY.md#p0-03)
- [ ] **P0-04 · 容器、Inspector 与方法边界**。在[共享子资源六种打包数组互载](logs/development/stable-4.8-packed-graph/README.md)基础上，继续补 Kotlin 直接声明的更深层混合容器写入、拒绝、置空、存盘重载和释放。复合键含非引用计数对象时，需先解决引擎解码失败后无法回收的问题。[范围](docs/ACCEPTANCE_HISTORY.md#p0-04)
- [ ] **P0-05 · 玩法 API 与编辑器虚方法**。按[签名清单](docs/API_SURFACE.md)核对未覆盖入口、位宽和生命周期。区分手写实现与真正缺失，复验平台导入资源、Logger 并发、TextServer 和 MovieWriter 在官方引擎上的行为。[范围](docs/ACCEPTANCE_HISTORY.md#p0-05)
- [ ] **P0-02 · 调用语义与源码坐标**。[可选宿主已拒绝派发前替换](logs/development/stable-4.8-late-race/README.md)。继续验证接收端校验后至实际设置光标间的写入，官方引擎仍需版本绑定或快照打开。[范围](docs/ACCEPTANCE_HISTORY.md#p0-02)
- [ ] **P0-07 · 官方 C# 对照**。按[30 对差异及原始行号](logs/development/stable-4.8-depth/README.md)验证跨语言存档与调用兼容性。[6 对边界差异已实测](logs/development/stable-4.8-scene-transfer/README.md)。[源端 Int32 显式保护及嵌套、继承文本场景已复验](logs/development/stable-4.8-scene-branches/README.md)。[Inspector 菜单还原与重载已复验](logs/development/stable-4.8-accessor-menu/README.md)。保留 title 编辑器默认值及运行时还原查询差异，[场景释放和信号重连已复验](logs/development/stable-4.8-lifetime-transfer/README.md)，[300 帧自然观察](logs/development/stable-4.8-natural-lifetime/README.md)已完成，在[二进制信号互载](logs/development/stable-4.8-binary-signals/README.md)和[显式参数双向回放](logs/development/stable-4.8-call-transfer/README.md)及[不同参数数量重载与显式枚举映射](logs/development/stable-4.8-call-dispatch/README.md)之外，继续核对同参数数量的类型重载边界、缺少反射默认值时的迁移策略及长时自然回收。在官方图形环境复验[双语异步纹理回调](logs/development/stable-4.8-language-snapshots/README.md)，复验关闭实际窗口时仍有读回请求的清理行为。[无窗口节点销毁与退出对照](logs/development/stable-4.8-device-exit/README.md)已通过。[范围](docs/ACCEPTANCE_HISTORY.md#p0-07)
- [ ] **P0-06 · Git 工作树、冲突和远端**。补重叠结构冲突、子模块恢复、脚本增量重载和受影响标签的编辑历史保全。无法原子校验目录身份时仍拒绝删除和改名。跨主机和代理路径需受控对端。[范围](docs/ACCEPTANCE_HISTORY.md#p0-06)

## 第二组 · 环境与引擎入口

- [ ] **P0-09 · 实际窗口悬停**。用[GraphEdit 窗口验收入口](logs/development/stable-4.8-graph-window-route/README.md)按[拖线卸载与残线复验](logs/development/stable-4.8-graph-guard-frames/README.md)及[官方 GraphEdit 拖线保护对照](logs/development/stable-4.8-graph-stock/README.md)在原生窗口核对失效拖线取消与下一次连接恢复。在独立桌面复验[静止指针与连线高亮](logs/development/stable-4.8-graph-hover-canvas/README.md)，覆盖滚动、缩放恢复、节点移回和断线。独立桌面复核[覆盖与改投](logs/development/stable-4.8-overlap-drop/README.md)两张新增帧的黄色重叠区与原生释放路由，合计 21 种投递、22 张截图。在独立桌面复验[跨窗口镜像投递](logs/development/stable-4.8-mirror-window/README.md)与[此前 20 张落盘截图的像素边界](logs/development/stable-4.8-receiver-pixels/README.md)，确认拒绝 (-70,40)、恢复中心后只投递一次 (30,40)。在独立桌面补验[解除裁剪及恢复接收后的两张释放前画面](logs/development/stable-4.8-restore-hit/README.md)。按[备用接收方及坐标校验](logs/development/stable-4.8-route-guard/README.md)、[18 种原生投递及独立失焦对照](logs/development/stable-4.8-window-control/README.md)、[最新双档复验](logs/development/stable-4.8-evaluator-owners/README.md)和[双档包内 14 种接收区图像](logs/development/stable-4.8-packed-pixels/README.md)在原生窗口复验接收区像素、目标变化及捕获释放。用[静止指针裁剪反例](logs/development/stable-4.8-clip-repick/README.md)核对原生弹窗释放、解除裁剪后的命中。按[嵌入窗口与双档包内证据](logs/development/stable-4.8-embedded-drop/README.md)使用[双窗口像素与投递驱动](logs/development/stable-4.8-window-drop/README.md)在 macOS 原生窗口之间复验[布局移动、忽略与恢复命中](logs/development/stable-4.8-drag-layout/README.md)、裁剪、拒收、替代目标以及释放前隐藏或移走窗口。在独立图形会话用[第二版启动保护构建](logs/development/stable-4.8-passive-v2/README.md)重跑[裁剪提示 12 组](logs/development/stable-4.8-clip-hover/README.md)，确认注册及弹窗期间均不激活，再复验实体指针和其余悬停入口。官方引擎需复验同名菜单重排、动态提示刷新和独立渲染线程关闭。[范围](docs/ACCEPTANCE_HISTORY.md#p0-09)
- [ ] **P0-10 · VS Code 与 CodeLLDB**。在独立图形环境附着开发签名进程，核对选进程、源码映射、断点、继续和恢复。[条件](docs/ACCEPTANCE_HISTORY.md#p0-10)
- [ ] **P0-11 · 原生界面与应用窗口**。在普通脚本标签实测 [Complete Kotlin Template](logs/development/stable-4.8-script-template/README.md) 的菜单点击、列表位置、焦点、确认及 Esc 取消。独立桌面复验[监控记录冲突或异常退出时不再启动后续窗口](logs/development/stable-4.8-shared-desktop/README.md)，实测[前台或指针变化即停止](logs/development/stable-4.8-desktop-stop/README.md)，核对[双档进程回执](logs/development/stable-4.8-launch-receipt/README.md)与系统注册 PID，验证延迟注册、回执缺失时保留未确认实例及已确认实例退出。按[窗口观察与清理预检](logs/development/stable-4.8-watch-guard/README.md)在独立登录会话复验激活、超时、已有实例和竞争注册，确认不干扰其他窗口。在独立桌面用实体键盘复验[分发中关闭按钮和父面板](logs/development/stable-4.8-shortcut-rapid/README.md)及[独立作用域关闭](logs/development/stable-4.8-shortcut-scoped/README.md)，区分官方版与可选补丁。在独立桌面复验[第三窗口接收、返回及尺寸恢复的 14 帧画面与落点](logs/development/stable-4.8-route-pixels/README.md)，核对失焦及[关闭拖动源](logs/development/stable-4.8-source-exit/README.md)后能否重新拖动。继续验证系统窗口快速关闭、鼠标、多点触控和系统对话框。签名公证后从 LaunchServices 打开最终双档包。[范围](docs/ACCEPTANCE_HISTORY.md#p0-11)
- [ ] **P0-12 · GPU 与视频输出**。在独立桌面核对[暂停期间连续合成画面](logs/development/stable-4.8-video-holds/README.md)的根视口正常绘制、前景遮挡及系统最终呈现。按[官方双语七事件基线](logs/development/stable-4.8-video-cross/README.md)核对原生显示与暂停期间的纹理更新。按[独立桌面步骤](logs/development/stable-4.8-video-theora/README.md#独立桌面复验)运行四组受监控窗口，再在官方原生窗口复核[Theora 文件三段画面](logs/development/stable-4.8-video-theora/README.md)与暂停保持。按[视频播放逐帧验收](logs/development/stable-4.8-video-timeline/README.md)在独立桌面复核原生窗口暂停、恢复、末帧保持及清空。按[192 帧双档包内离屏对照](logs/development/stable-4.8-touch-metal-products/README.md)与[窗口步骤](logs/development/stable-4.8-touch-window-route/README.md)复验原生窗口和 LaunchServices 实际呈现，区分默认触控、脚本适配及引擎补丁。按[官方双语与双档鼠标对照](logs/development/stable-4.8-mouse-stock/README.md)、[双档包内点击和拖放](logs/development/stable-4.8-mouse-products/README.md)及[点击与拖放离屏复验](logs/development/stable-4.8-mouse-canvas/README.md)在独立桌面用官方 stable 双语与导出包复核[拖放后三个控件的画面与间隔](logs/development/stable-4.8-mouse-pixels/README.md)。按[最新双档离屏基线](logs/development/stable-4.8-drop-refresh/README.md)复查原生窗口的拖放投递、回调线程及纹理释放。独立桌面实跑时按[四份引擎摘要及双语对照](logs/development/stable-4.8-window-engines/README.md)复核两种渲染线程的修复前后结果。按[立方体贴图逐面读回](logs/development/stable-4.8-cube-faces/README.md)在官方窗口核对第 0、6 面的更新与邻面隔离。在官方原生窗口复核[16 种 BC 格式](logs/development/stable-4.8-cube-bc/README.md)的末级压缩块与单面更新。在官方窗口按[纹理回调归属](logs/development/stable-4.8-mip-owner/README.md)逐轮核对调用线程、初始及更新回调，再按[离屏双档渲染线程对照](logs/development/stable-4.8-render-threads/README.md)使用[共用线程探针](logs/development/stable-4.8-window-dispatch/README.md)在官方双档原生窗口核对 safe 同线程、separate 独立线程及归一化纹理结果。在原生窗口缩放及关闭时复验[截图边界](logs/development/stable-4.8-capture-bounds/README.md)，核对[双触控拉伸后的实际像素](logs/development/stable-4.8-touch-scale/README.md)、触控释放和图连线边缘命中。在官方原生窗口复验[18 种整数纹理](logs/development/stable-4.8-integer-mips/README.md)的数组层、体纹理、异步末级及逐级快照。按[106 项纹理与子进程监控](logs/development/stable-4.8-window-106/README.md)及[8 对传输和 12 份快照](logs/development/stable-4.8-window-pairs/README.md)补齐原生窗口及 LaunchServices 双档实跑，用[新版报告复核](logs/development/stable-4.8-export-audit/README.md)核对 106 行、[离屏实测的 19 个实例与拖放落点](logs/development/stable-4.8-bundle-control/README.md)和七张图像，分别保留官方版与保护构建结果。在官方窗口核对 [BC1–BC7 分级读回](logs/development/stable-4.8-bc/README.md)的数组层、更新和末级块。在官方窗口复验[十种新增格式](logs/development/stable-4.8-metal-formats/README.md)的逐级读回，并复验[六种浮点三维纹理](logs/development/stable-4.8-volume/README.md)的窗口输出。按[深度轴读回](logs/development/stable-4.8-depth/README.md)在官方窗口复核宽高提前缩至 1 的体纹理和立方体对照。按[同设备六轮交替读回](logs/development/stable-4.8-metal-reuse/README.md)在官方窗口核对两语言释放后 12 份快照。按[双语离屏对照](logs/development/stable-4.8-metal-pair/README.md)在官方窗口复核原始异步读回的 8 组反例，并用 Kotlin 与 C# 复验 [257×129 末级及三次同步检查](logs/development/stable-4.8-metal-sync-tail/README.md)。跨物理 GPU、Vulkan 附件和真机 XR 待验。[临时 MoltenVK](logs/development/stable-4.8-vulkan-local/README.md)可用，但未提供 FSR 或 FDM 附件，需换支持设备。在具备独立图形会话的官方版本复验纹理清空、异步读回和设备释放，按[无窗口反例](logs/development/stable-4.8-headless-metal/README.md)逐项检查非方形 mip 和退出日志。按[双档离屏基准](logs/development/stable-4.8-metal-packed-pairs/README.md)核对官方窗口下生产者退出后的跨队列纹理和再次绘制，并对比[设备关闭后的两份快照](logs/development/stable-4.8-queue-snapshots/README.md)。[范围](docs/ACCEPTANCE_HISTORY.md#p0-12)

## 第三组 · 待执行的验收与发布

- [ ] **P0-13 · 签名、公证与最终产物**。[当前有效签名身份为零](logs/development/stable-4.8-video-presentation/README.md)。取得 Developer ID Application 证书、私钥和有效公证配置，再核对双档签名、公证、校验值和安装运行。[预检](logs/development/stable-4.8-normalized-packed/preflight.txt)
- [ ] **P0-14 · Apple Silicon 远端 CI**。[本机 gh 未通过认证](logs/development/stable-4.8-video-presentation/README.md)，取得私有仓库 Actions 读取授权后核对候选提交、运行编号、十步退出码、服务端摘要和包内产物。SSH 推送与[本机双档检查](logs/development/stable-4.8-ci-exports/README.md)不能证明远端通过。

## 验收基线与历史记录

[Release 空图崩溃已定位并复验](logs/development/stable-4.8-capture-fault/README.md)。双档四跑均实际读取空图后完成清理，仍拒绝无显示器下的画面验收。

2026-12-18 · [索引预算与 GPU 复验](logs/development/stable-4.8-index-budgets/README.md)。官方 CodeEdit 源码回归 9 组 66 项，导航 9 组 15 项。256000 个 UTF-16 单元或 8 个未保存依赖时命中 Int，超过限制拒绝，恢复后重新命中。文件和字节预算截断时未误跳 Any。Debug 修正构建 Metal 与 MoltenVK 离屏双语合计 848 条通过，原生窗口仍待验。

**12 月 18 日 · 编辑器进展**（官方 4.8-stable 无头编辑器）

- `3745c096d` [草稿窗口直接查询](logs/development/stable-4.8-helper-queries/README.md)通过 8 组 50 项，覆盖普通前缀补全、确认与撤销、文件内跳转和跨文件只读预览。后续[中段补全](logs/development/stable-4.8-helper-ranges/README.md)已覆盖函数名、字符串模板和反引号参数名的替换与撤销。
- `a5ce5e1b5` [混合草稿](logs/development/stable-4.8-helper-k2/README.md)允许脚本标签按未保存的项目源码补全和跳转，拒绝过期结果。
- `eabf7d89c` [未注册源码编辑](logs/development/stable-4.8-helper-edit/README.md)已验证打开、保存、冲突拒绝与草稿恢复数据。
- `53e220f64` [嵌套模板跨文件导航](logs/development/stable-4.8-template-dependencies/README.md)通过 6 个项目的重载选择与失效检查。

**此前验收与边界**

- [归一化纹理快照](logs/development/stable-4.8-normalized/README.md)新增 9 种格式。Debug 双语离屏修正构建 192 项通过，原始 Metal 算法 96 项直接异步错误复现，Kotlin 逐级快照 48 项正确。[归一化纹理双档复验](logs/development/stable-4.8-normalized-packed/README.md)官方导出各 65 场景通过。Metal 与 MoltenVK 本地离屏模板通过归一化 192 项、整数 288 项，与同后端 C# 对照一致。原生窗口仍待独立桌面。
- `89ea290c8` [编辑器双依赖补全](logs/development/stable-4.8-dirty-pair/README.md)在官方无头编辑器通过 6 组 25 项。两个未保存标签同时改签名后，过期结果被丢弃。后续未注册源码编辑与导航见上方记录。
- [原生窗口验收脚本](logs/development/stable-4.8-window-106/README.md)新增 24 项归一化纹理，合计 106 项，离屏双后端已复验，尚未在独立桌面实跑。
- `fb9f7100b` [整数纹理逐级读回](logs/development/stable-4.8-integer-mips/README.md)新增 18 种格式，离屏双档 288 项通过。

[持久信号跨语言场景互载](logs/development/stable-4.8-signal-transfer/README.md)四条路径均通过，含退出时延迟事件隔离。[调试器及双档复验](logs/development/stable-4.8-evaluator-owners/README.md)通过。主线程 Node、Object、RefCounted 的 72 项求值结果和类型与官方 .NET 一致，Debug、Release 各通过 65 个场景，双后端离屏核对 112 张图像。P0-03 仍缺工作线程和调用中卸载验证，P0-09、12 仍缺原生窗口实测。

**12 月 18 日验收进度**　以下为待办的验收基线，已通过的子项不再单列为任务。

| 范围 | 已核实 | 尚未关闭 |
|---|---|---|
| [双后端包内对照](logs/development/stable-4.8-source-exit/README.md) | 修正模板双档 8 组各 55 行与 C# 一致，64 项源窗口退出、152 项嵌入窗口及 240 条拖放路径通过 | 官方系统窗口及安装后交互待验 |
| [BC1–BC7 压缩纹理](logs/development/stable-4.8-bc/README.md) | 新增 14 种格式，Metal 与 MoltenVK 双档离屏共 368 项通过 | 官方窗口仍需复验 |
| [三维纹理与逐分量对照](logs/development/stable-4.8-depth/README.md) | Metal 和 MoltenVK 离屏 8 组共 256 个用例通过。向量、颜色 26 个分量在官方双语与 Kotlin 双档按位一致 | 官方窗口、跨物理 GPU 待验 |
| [可变参数与拒绝检查](logs/development/stable-4.8-packed-rest/README.md) | 九种打包数组、七种错误输入和恢复调用通过。Debug、Release 各通过 65 个包内场景 | 默认参数省略与反射差异见 P0-07 |
| [场景释放与信号重连](logs/development/stable-4.8-lifetime-transfer/README.md) | 每端 22 个跟踪对象最终释放，32 轮接收者替换通过 | C# 测试主动 GC，连接初值与回收时机仍不同 |
| [Inspector 右键还原](logs/development/stable-4.8-accessor-menu/README.md) | 官方编辑器双语、普通与继承场景合计 44 次还原、撤销及重做，另存重载一致 | 普通场景 title 编辑器默认值不同 |
| [布局变化与拖放](logs/development/stable-4.8-drag-layout/README.md) | 官方与修正构建对照 304 条，官方仍向移出范围的目标投递。本地修正模板通过 120 例拖放和 128 项纹理检查 | 原生跨窗口及官方窗口像素待验 |
| [12 月 18 日 · 终端 Watch 与导出](logs/development/stable-4.8-watch-paths/README.md) | 修复查看表达式意外执行 Kotlin 方法的问题。10 组终端专项通过，Debug、Release 各 65 个包内场景通过 | [远程协议已核对 44 项](logs/development/stable-4.8-remote-watch/README.md)，面板与混合表达式待验，见 P0-03 |
| [官方稳定版无头回归](logs/development/stable-4.8-packed-ci/README.md) · `3685a2018` | 被测代码 `623f624f5`，8 步通过，Debug 和 Release 各 65 个导出场景通过 | 编辑器偶发退出超时、补全空结果仍需跟踪 |
| [官方 C# 对照](logs/development/stable-4.8-depth/README.md) | 36 个共享场景，16 条预期诊断逐条匹配，375 对输出中 345 对一致，九种数组同场景及双档各 65 个包内场景通过 | 13 个场景仍有 30 对差异，见 P0-07 |
| [双档 Metal 离屏导出](logs/development/stable-4.8-metal-packed-pairs/README.md) · `5c1afe423` | 本地修正模板通过 32 轮末像素对照、52 个 mip 用例、4 次在途退出和 2 次禁用设备对照 | 官方未修改版本的窗口和设备复验，见 P0-12 |

现有 12 个未关闭工作流。前 6 项包含代码缺口或行为差异，另 4 项需要特定设备、图形会话或上游支持，最后 2 项是发行验收。编号用于追溯，数量不代表工作量或完成百分比。

- [按模块查能力](docs/COMPLETED_CAPABILITIES.md) · [逐项验收记录](docs/ACCEPTANCE_HISTORY.md) · [对标矩阵](docs/CSHARP_PARITY_MATRIX.md) · [规格](docs/SPEC.md)
