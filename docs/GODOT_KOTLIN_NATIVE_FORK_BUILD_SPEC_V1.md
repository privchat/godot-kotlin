# Godot + Kotlin/Native 引擎集成、Fork 与跨平台构建实施规范

> **⚠️ 已废弃（SUPERSEDED，2026-10-31）**：本文以"自维护 kogot Fork"为前提，该前提已被两次决策推翻——
> (1) kogot 无 LICENSE 文件，不可作为代码基础；(2) 核对 4.8-beta2 源码后确认 C# 级语言能力所需的
> `ScriptLanguageExtension` / `ScriptExtension` / `GDExtensionScriptInstanceInfo3` 已由官方 GDExtension
> 暴露，无需 fork 引擎。现行方案见 **`GODOT_KOTLIN_INTEGRATED_LANGUAGE_SPEC_V2.md`**。
> 本文仅保留作历史对照，其中的接口数量与平台结论不得再作为依据。

**版本**：1.0（技术实施草案）  
**日期**：2026-10-31  
**项目场景**：2D/2.5D 回合制 MMORPG 客户端（类《梦幻西游手游》体验规格）  
**主平台**：Android ARM64、iOS ARM64（P0）；macOS/Windows（P1）；Linux（P2）  
**技术路线**：Godot C++ Engine + Kotlin/Native GDExtension（自维护 kogot Fork）+ PrivChat 原生 SDK + 数据驱动资源与剧情

> **状态声明**：这是可供工程团队执行的设计与验收规范，不是已执行的构建报告。`kogot` 上游目前明确标注实验性、未达到生产可用；下文所有待实现项均需要实际源码、编译与真机证明。所有代码/任务名属于建议或示例，实际须以 Fork 中 `./gradlew tasks --all`、当前 API 与平台工具链为准。

---

## 0. 结论与实施边界

1. **不默认 Fork Godot Engine。**第一阶段直接使用固定版本的官方 Godot 编辑器和 Export Templates；优先 Fork `kingg22/kogot` 这个 **Kotlin/Native 绑定**项目。只有当 GDExtension 无法满足引擎级需求（例如底层渲染/资源导入能力）且有明确复现证据时，才另建 Godot Engine Fork。
2. **Android/iOS 游戏业务必须 Kotlin/Native。**Android 产物为 ARM64 原生机器码；不得将游戏业务退化为 Kotlin/JVM、DEX、Godot-JVM 或 C# IL。Godot Android 宿主自身使用的 JVM/Java 平台适配层不在禁令范围内。
3. **安全目标是提升逆向成本，不是“绝对不可反编译”。**客户端原生机器码仍可被反汇编和动态分析；经济、装备、交易和战斗权威逻辑必须在服务端。
4. **移动平台首先验收。**Android 真机和 iPhone 真机都能加载 Kotlin/Native 绑定、调用 Godot API、完成场景生命周期，才进入大规模客户端开发。
5. **内容尽量数据化。**剧情、字幕、配音、任务、地图坐标、技能表现配置可以不触发 Kotlin/Native 编译；Android 自有渠道的原生模块更新是可选后期能力，不能替代基本发行流程。

### 0.1 版本锁定

| 组件 | 初始锁定建议 | 使用前必须核查 |
|---|---|---|
| Godot | **4.7.2** | 上游正式发行包、导出模板版本/校验值是否匹配；如升级，重跑兼容矩阵 |
| Kotlin/Native | **2.4.21** | 稳定版，当前所用 Gradle/KSP/KotlinPoet/NDK/Xcode 兼容性 |
| kogot | `df3355da06dfc47be25b53d1c8ae032f025eae04` 作为考察基线 | 提交主要加入 Godot 4.7.2 API 描述；并非运行时绑定完成证明 |
| JDK/Gradle | 采用上游项目 `gradle-wrapper.properties` 和版本约束 | 不应凭空指定 Gradle 或 Java 版本；先执行 `./gradlew --version` |
| Android SDK/NDK | CI 锁定具体版本 | 实测 Godot 导出、Kotlin/Native 编译、16KB page size、设备驱动 |
| Xcode/macOS | CI 锁定具体版本 | iOS 设备、签名、Godot 导出模板、静态/动态链接链路 |
| PrivChat SDK | 固定可重现的提交/版本 | C ABI 或 Kotlin/Native cinterop、线程模型、回调、重连 |

推荐配置集中放到 `versions.toml` / Gradle Version Catalog + `toolchain.lock`，记录 Godot 版本、上游提交、Kotlin、构建工具、Android NDK、Xcode、导出模板 SHA256。

---

## 1. 已核实事实与尚不确定的事项

### 1.1 上游事实

- kogot 仓库：<https://github.com/kingg22/kogot>。README 明确写 **experimental / not ready for production**。
- 指定提交：<https://github.com/kingg22/kogot/commit/df3355da06dfc47be25b53d1c8ae032f025eae04>；该提交追踪 Godot v4.7.2 API 描述，改动 5 个 API 相关文件，**不能作为 Android/iOS 可运行的验收证据**。
- README 当前列出的欠缺：MethodBind `invoke()`、属性 `@Export`、虚方法派发、参数化信号；已生成 API 类型不等于可用。
- Kotlin 稳定发布记录：<https://kotlinlang.org/docs/releases.html>，2.4.21 为 2026-10-08 发布的 2.4 系列补丁版本。
- Kotlin/Native 动态库和静态库官方说明：<https://kotlinlang.org/docs/native-faq.html>。
- Godot iOS 导出需要 macOS/Xcode 和匹配的导出模板：<https://github.com/godotengine/godot-docs/blob/master/tutorials/export/exporting_for_ios.rst>。

### 1.2 需要代码或真机检验，不得提前宣称完成

- `kogot` Android ARM64 GDExtension 加载、节点注册与实际调用。
- iOS ARM64 静态链接/打包、插件初始化、应用商店与独立内测链路。
- Kotlin/Native 2.4.21 对 kogot 当前源码与 KSP 工具链的适配。
- GDExtension 的动态库依赖打包、初始化次序、Kotlin runtime 初始化与退出。
- 编辑器重载 KN 动态库是否安全；不能将其视为天然支持的热重载。
- 自动化 UI、地图、动画、资源管理 API 的完整可用性。

---

## 2. 仓库治理：Fork 哪一个，何时 Fork Godot

### 2.1 推荐三个仓库

```text
organization/
  kogot/                    # Fork：Kotlin/Native -> GDExtension binding
  game-client/              # Godot 项目 + KN 游戏业务 + 导出配置
  game-assets/              # 原创或经授权资源及转换/发布清单
```

可选第四仓库 `godot-engine-fork/`：仅当 GDExtension 有无法解决的引擎级缺口，且做出设计评审后启用。**不要将绑定 Fork 与 Godot Engine Fork 混同。**

### 2.2 Fork 操作（示例）

1. 在 GitHub 上 Fork `kingg22/kogot` 至自己的组织，确认项目开源许可证、上游文件和第三方依赖的使用条件。**仓库首页未展示许可证不等于自动获得任意再分发权；正式改造/发布前必须审计 SPDX/许可证文件。**
2. 在自己的开发机执行（把组织占位符替换为真实名称）：

```bash
# 以下命令仅在已获得相应使用授权、完成 Fork 后执行
git clone https://github.com/<ORG>/kogot.git
cd kogot
git remote add upstream https://github.com/kingg22/kogot.git
git fetch --tags upstream
git switch -c integration/godot-4.7.2-kn-2.4.21 df3355da06dfc47be25b53d1c8ae032f025eae04
./gradlew --version
./gradlew tasks --all > gradle-tasks.txt
```

3. **不要假定该提交就是最新 HEAD**；它是已讨论的固定基线。先比对上游主分支新提交，按功能审查后决定是否 cherry-pick。
4. 采用受保护 `main`、`integration/*`、`feature/*`、`fix/*` 分支。上游更新通过 PR 合入，并记录变更影响。
5. 在最初一周建立 `UPSTREAM.md`（上游 SHA、与 fork 差异、拉取日期、偏离原因）和 `COMPATIBILITY_MATRIX.md`。

### 2.3 维护规则

- 禁止强推覆盖团队已有工作；每次变更先检查 `git status`、远端变化、锁文件和构建配置。
- 一次 PR 尽量只解决一个 Godot API/绑定子系统，并附测试和跨平台影响。
- 生成代码不得手工编辑；应修改生成器，然后可重复生成并做差异检查。
- 稳定 ABI 变更必须先升级 ABI 版本并做向后兼容评审。
- 重大升级先跑 Android/iOS 矩阵，后进入主干；维护可回退到上一经过验证的二进制。

---

## 3. 推荐工程分层与目录

```text
game-client/
├── godot/                            # 直接用 Godot Editor 维护
│   ├── project.godot
│   ├── scenes/
│   │   ├── world/
│   │   ├── battle/
│   │   ├── story/
│   │   └── ui/
│   ├── addons/
│   ├── bin/                          # 本地构建产物，不提交二进制（发布产物除外）
│   └── native/game_runtime.gdextension
├── kotlin/
│   ├── game-core/                     # 无 Godot 依赖的领域状态与协议
│   ├── game-world/
│   ├── game-battle/
│   ├── game-story/
│   ├── game-ui-state/
│   ├── game-bridge/                   # Godot API 绑定调用与对象适配
│   └── game-runtime/                  # 最终产物的唯一聚合入口
├── tooling/
│   ├── asset-compiler/
│   ├── manifest-validator/
│   ├── build-scripts/
│   └── perf-benchmarks/
├── ci/
├── docs/
│   ├── decisions/
│   ├── api/
│   └── tests/
└── README.md
```

`kogot` 原仓库现有结构中包含 `analysis/`、`codegen/`、`processor/`、`kotlin-native/`、`jvm-ffm/`、`mi-juego-prueba/`。**应在保留上游结构的前提下渐进完善，避免一次性大重构破坏可比对性。**

### 3.1 职责分割

| 层 | 语言 | 职责 |
|---|---|---|
| Godot 引擎 | C++ | 2D 渲染、动画、音频、输入、UI、导航、编辑器 |
| kogot | Kotlin/Native + Godot C ABI | 方法/类型绑定、Godot 对象生命周期、信号、扩展注册 |
| 游戏运行时 | Kotlin/Native | 世界状态、剧情编排、客户端战斗表现、UI 状态、协议适配 |
| PrivChat 网络 | 已有 SDK 原生实现 | 会话、传输、认证、收发与重连 |
| 服务端 | PrivChat Server/application | 权威战斗、物品、货币、交易、任务奖励 |
| 内容 | JSON/Resource/图集/音频 | 地图、序列帧、剧情、字幕、配音、效果和热更新清单 |

让 Godot `Control`/`Container` 继续实现横竖屏自适应，不要在 Kotlin 手动重写 2D 排版引擎。

---

## 4. 绑定层优先级：必须补齐的能力

### P0-A：能启动与调用

- [ ] 正确实现 `GDExtensionInitialization`、entry point、各初始化级别、终止处理。
- [ ] 通过 Godot 所加载的入口拿到合法的 `GDExtensionInterfaceGetProcAddress`，并校验函数指针存在。
- [ ] 生成 API 的类型签名、方法 ID、参数/返回值 ABI 与目标 Godot 版本匹配。
- [ ] `MethodBind`：基础类型、对象参数、返回值、异常/错误码和 Variant 转换。
- [ ] `Node`、`Node2D`、`Control`、`Resource` 创建/取值/释放。
- [ ] Godot 调 KN、KN 调 Godot 双向调用；主线程约束正确。

### P0-B：可以做 2D MMORPG

- [ ] `_enter_tree`、`_ready`、`_process`、`_physics_process`、`_exit_tree` 虚方法派发。
- [ ] `@Godot` 原生类型注册、继承、实例 ID、自由释放。
- [ ] `@Export` 编辑器属性显示与序列化；异常类型不能让编辑器崩溃。
- [ ] 0 参数与 1–N 参数信号、连接/断开/释放与跨线程派发。
- [ ] SpriteFrames、AnimatedSprite2D、Camera2D、AnimationPlayer、Tween、RichTextLabel、AudioStreamPlayer。
- [ ] ResourceLoader、PackedScene、场景切换、对象释放。
- [ ] `Control`、`Container`、锚点和安全区域的 KN 驱动能力。

### P0-C：可靠性

- [ ] Kotlin/Native GC 与 Godot RefCounted/Node 所有权映射：不可双重释放、悬空引用或隐藏循环引用。
- [ ] 线程入口、GC 可访问对象、Godot 主线程调度、跨线程回调安全。
- [ ] 字符串 UTF-8、中文文本、空字符串、超长文本、错误字节序列。
- [ ] 原生 Crash 符号化、日志、诊断 ID 与统一错误处理。
- [ ] 插件退出/重新进入场景时无持久泄漏。

### P1：效率与功能

- [ ] 批量事件/命令发送，避免每帧每角色跨层上千次调用。
- [ ] API 生成变更检测、版本兼容报告、自动测试用例生成。
- [ ] 性能埋点、内存与 GC 测量。
- [ ] 编辑器工具类在 `@tool` 模式下可执行，且与 Release 分离。

---

## 5. GDExtension 加载结构与链接策略

### 5.1 优先选纯 KN 绑定，不强制 C++ 适配器

```text
Godot 4.7.2 (C++ Engine)
  ↕ GDExtension C ABI
kogot binding (Kotlin/Native)
  ↕ 同一 native target 的普通 KN 调用
Game Runtime (Kotlin/Native)
  ↕ 独立原生接口
PrivChat SDK
```

若 kogot 的入口或某些平台的符号加载不稳定，可引入 **极薄 C/C++ shim**，但应记录其不可替代的理由；不要将整套游戏逻辑移回 C++。

### 5.2 `.gdextension` 示例（占位，须与真实产物匹配）

```ini
[configuration]
entry_symbol = "game_library_init"
compatibility_minimum = "4.7"

[libraries]
macos.debug.arm64 = "res://bin/macos/arm64/libgame_runtime.dylib"
macos.release.arm64 = "res://bin/macos/arm64/libgame_runtime.dylib"
android.debug.arm64 = "res://bin/android/arm64/libgame_runtime.so"
android.release.arm64 = "res://bin/android/arm64/libgame_runtime.so"
```

**重要：**本示例仅表示生成方向，`entry_symbol` 必须由最终链接产物实际导出，Godot 平台 feature tag 和 iOS 静态扩展的声明必须按照目标 Godot 4.7.2 的导出文档与示例工程验证后确定。不要直接复制为生产配置。

### 5.3 单一运行时原则

优先构建一个 `game_runtime` 聚合动态库，而不是把 `quest`、`story`、`battle` 分成多个自带 Kotlin/Native runtime 的 `.so`。业务模块通过 Gradle/KLIB 在最终链接时聚合，避免多运行时、跨 K/N 对象所有权与二进制兼容问题。

---

## 6. Kotlin/Native 工程与构建

### 6.1 目标平台声明（示意）

```kotlin
plugins {
    kotlin("multiplatform") version "2.4.21"
}

kotlin {
    androidNativeArm64()
    iosArm64()
    macosArm64()
    mingwX64()
    linuxX64()

    // 具体采用 sharedLib / staticLib / framework，
    // 应分别按 Godot 扩展打包与目标平台链接规则决定。
    androidNativeArm64().binaries.sharedLib {
        baseName = "game_runtime"
    }
    iosArm64().binaries.staticLib {
        baseName = "game_runtime"
    }
    macosArm64().binaries.sharedLib {
        baseName = "game_runtime"
    }
}
```

此片段为**设计示例**，不是已执行成功的上游脚本；实际可能需要将 target 引用保存为局部变量，合并到现有 `kotlin {}` 配置、应用 cinterop `.def`、设置 linkerOpts 及 XCFramework/Xcode 集成。不要由此推断 iOS 静态库自动可被 Godot 识别。

### 6.2 推荐构建命令

```bash
# 先了解已有任务，不假设项目结构
./gradlew --version
./gradlew tasks --all

# 基于上游 README 的初始基线
./gradlew assemble

# 后续由我们创建的 game-runtime 模块（名称按实际项目调整）
./gradlew :game-runtime:linkDebugSharedAndroidNativeArm64
./gradlew :game-runtime:linkReleaseSharedAndroidNativeArm64
./gradlew :game-runtime:linkDebugStaticIosArm64
```

上面的 `link*` 任务仅在相应 target 与 binary 已创建后才存在。对于 iOS，通常还要进行 Xcode 工程链接、复制资源、签名与设备部署。

### 6.3 开发编译速度优化

- 本地仅编译当前宿主平台 Debug 版本；不在每次保存代码时交叉编译 Android + iOS + Windows。
- 尽可能固定 Godot API 生成产物与绑定依赖，业务 Kotlin 源码独立成可缓存模块。
- 打开 Gradle Build Cache，并在实测稳定后评估 Kotlin/Native 增量编译；是否启用需依据 2.4.21 实际支持的开关与构建日志。
- Release 优化、LTO、符号剥离只在发布管线执行；单独保存符号文件。
- 记录冷构建、第二次无改动构建、修改 1 文件增量构建耗时和内存峰值。
- **禁止宣称“只编一份 Kotlin 文件就能马上替换 `.so`”。**K/N 的最终链接/LLVM 代码生成仍然可能是耗时阶段。

---

## 7. Android P0 构建与真机验收

### 7.1 环境

- 固定 Android SDK、NDK、Build Tools、Godot Android Export Templates。
- 首先只支持 `arm64-v8a`，在首版通过后再决定是否覆盖更多 ABI。
- Godot Android 宿主可以保留必要的 Java/JNI 平台胶水；**禁止把游戏领域逻辑放进 JVM**。
- Android 15+ 设备和 16 KB page size 兼容必须列入构建/设备检查。

### 7.2 流程

```text
Gradle Kotlin/Native androidNativeArm64
      ↓
libgame_runtime.so + 关联原生依赖
      ↓
复制到 Godot GDExtension 指定路径
      ↓
Godot Android 导出（APK/AAB，依渠道）
      ↓
用设备安装并验证实际加载
      ↓
功能/性能/崩溃/版本回滚测试
```

### 7.3 必须通过

- [ ] Android 真实 ARM64 手机启动，无 `dlopen` 或缺符号问题。
- [ ] 调用 KN 类创建 `Node2D` 并移动角色/播放序列帧。
- [ ] `Button` 信号可回调 KN，字幕和配音正常。
- [ ] 横竖屏切换后布局调整，不仅仅是画面旋转。
- [ ] 后台/前台恢复、切屏、退出、场景重复加载没有内存泄漏或崩溃。
- [ ] 进程实际加载的是 K/N ARM64 库，测试报告包含 `file`/`readelf`/运行日志证据，APK 游戏逻辑不存在不必要的 DEX/JAR 实现。
- [ ] 低端/中端/高端至少各一台真实 Android 设备，记录 FPS、P95 frame time、峰值 RSS、温度和电量趋势。

### 7.4 自有渠道 `.so` 更新（P2，不阻塞首版）

允许研究在自有分发的 Android 客户端中通过签名新版本库替换游戏逻辑，但应遵守 Android 动态加载安全约束、应用自身权限和具体渠道要求。

建议采用下载 → 验签 → 解压到私有版本目录 → 验 ABI/版本 → **重启进程切换** → 健康检查 → 回滚的模式。**不要覆盖已经被当前进程加载的同名库，也不要把强制卸载 Kotlin/Native runtime 当成可靠热更新方式。**

---

## 8. iOS P0 构建与真机验收

### 8.1 原则

- iOS 以 **随 IPA 一起编译和签名的 Kotlin/Native 代码**为核心方案。
- 首选静态链接或已嵌入并签名的 Framework/动态库；GDExtension 与 iOS 导出工具的兼容方式由真机 PoC 决定。
- 不将远程下载新的可执行原生代码当成 iOS 正式应用热更新路径。
- 苹果企业开发者分发仅用于符合计划条款的组织内部应用，不能作为向普通玩家公开分发的通用替代。

### 8.2 流程

```text
macOS + Xcode
  ↓
Kotlin/Native iosArm64
  ↓
静态库/Framework + 公开的 C ABI
  ↓
Godot iOS Export → Xcode Project
  ↓
链接、嵌入、签名、Provisioning
  ↓
iPhone 真机启动
  ↓
场景/信号/GC/输入/背景切换/崩溃测试
```

### 8.3 必须通过

- [ ] Release 与 Debug IPA 均可安装并运行在真实 iPhone。
- [ ] iOS 链接器无重复符号、缺失模块入口、架构不匹配问题。
- [ ] 从 Godot 触发 KN；KN 能安全访问指定 Godot API。
- [ ] 窗口旋转、刘海/灵动岛、安全区域、输入和音频中断能正常恢复。
- [ ] 回到前台时无已释放对象/线程残留问题。
- [ ] iOS 崩溃符号化与构建 UUID 对应成功。

---

## 9. 桌面 P1 支持

- **macOS ARM64**：作为开发主机，优先做本地编辑器和桌面启动验证，提供 Debug/Release 动态库，并处理代码签名与公证（独立分发时）。
- **Windows x64**：Kotlin/Native `mingwX64`，必须在实际 Windows 环境验证构建、DLL 链接、运行时库部署，不假设 macOS 交叉编译可直接覆盖。
- **Linux x64**：后续验证不同发行版及系统库兼容。
- 桌面版的响应式 UI 基于窗口可用尺寸，不通过平台名称硬编码布局。
- 桌面二进制更新也优先在进程退出后替换，并验证代码签名和回滚。

---

## 10. 游戏运行时：2D/2.5D、剧情与 UI

### 10.1 地图

- 支持 `ImageMap`（大 PNG/图片分块 + 前景遮挡 + 碰撞/导航数据）以及 `TileMapLayer` 地图。
- 地图视觉数据与地图语义（NPC、阻挡、传送、触发器、出生点）分离。
- `WorldState` 由 Kotlin/Native 管理，Godot 的 Sprite/TileMap/CanvasItem 负责绘制。
- 编辑器第一版基于 Godot 原生 2D 工具与 `EditorPlugin`；后续视产能考虑 Tiled 导入。

### 10.2 角色

- `CharacterVisual` 必须抽象化，兼容 `AnimatedSprite2D`、`Skeleton2D`，有必要再接 `Skeleton3D`。
- 业务层只调用 `play_action(actorId, action, direction)`；动画帧和材质由 Godot 管。
- 序列帧按地图/动作/朝向懒加载，控制图集和显存峰值。

### 10.3 剧情导演

`StoryDirector` 用 KN 维护时间轴状态，Godot 执行表现。剧情格式为声明式内容：`move`、`face`、`animation`、`camera`、`dialogue`、`voice`、`wait`、`choice`、`branch`、`event`。支持手动继续、自动播放、配音结束继续、跳过和存档恢复。故事配置不是任意动态脚本执行器。

### 10.4 横竖屏自适应

- 在 Godot `Control`/`Container` 布局基础上定义 `Portrait`、`Landscape`、`Tablet`、`Desktop` 配置。
- 根据 **实际视口空间** 切换，不只看方向传感器。
- 同一套背包、任务、聊天和战斗数据模型；展示组件可重排，但不得复制业务状态。
- 支持动态旋转、横竖屏切换、平板多窗口、刘海安全区及桌面自由窗口大小。

---

## 11. 网络与服务端权威

```text
Godot UI / Scene
     ↕ 事件与批量表现命令
Kotlin/Native Game Runtime
     ↕ 原生网络适配
PrivChat SDK
     ↕ Transfer / RPC
PrivChat Server
     ↕
privchat-application (authoritative gameplay)
```

所有攻击、移动许可、任务奖励、装备生成、宠物成长、金币、交易等权威操作由服务端执行验证。客户端保持表现与预测能力，但不得成为可信计算方。网络层与引擎层通过稳定领域事件接口解耦。

---

## 12. 代码保护与资源保护

### 12.1 可实现的安全目标

- 发布 Kotlin/Native Release 原生机器码，非 Kotlin/JVM DEX、非 C# IL、非完整 GDScript 逻辑工程。
- 将调试符号与生产二进制分离保管，审计可见导出符号、字符串和构建路径。
- 更新清单和原生模块用公钥验签；私钥只在 CI 发布系统中。
- 对必要资源按包签名、校验和加密，避免无校验资源导致客户端任意执行不可信配置。
- 资源按需加载、缓存隔离、完整性与回滚。
- 原生加固与反调试只能抬高攻击成本，不应作为服务器安全的基础。

### 12.2 明确不能保证的事情

- 没有任何 KN/C++/Rust 原生客户端能保证完全无法反编译。
- 加密资源运行时仍需解密；可显示的图片和可播放的音频不能保证永不被提取。
- iOS 企业证书不能解除系统签名保护，也不能作为公开游戏分发许可证。
- 未经授权的第三方商业游戏模型、地图、图片、Lua 代码即使仅用于非商业 Demo，也不能当然视作可合法再分发资产。

---

## 13. CI/CD 与可重复发布

### 13.1 推荐流水线

| 阶段 | 触发条件 | 产物 |
|---|---|---|
| Static Analysis | PR | 格式检查、许可证检查、API 生成差异 |
| Kotlin Unit Tests | PR | 领域逻辑测试报告 |
| Binding Smoke | PR/每日 | 方法调用、信号、生命周期测试 |
| macOS ARM64 | PR/每日 | 编辑器测试二进制 |
| Android ARM64 | PR/每日 | 设备可安装 APK + 符号与日志 |
| iOS ARM64 | 每日/发布 | 签名内测 IPA + 真机测试报告 |
| Security | 发布 | SBOM、签名、符号审计、密钥扫描 |
| Release | 发布 Tag | 版本清单、哈希、变更记录、回滚包 |

### 13.2 重要规则

- 发布版本锁定 Godot 引擎和导出模板的匹配版本、kogot SHA、KN 版本、NDK/Xcode 和 PrivChat SDK SHA。
- Build cache 可复用，但 Release 必须可从干净工作区重建。
- 版本构建记录每个模块 SHA256、目标架构、ABI 版本、工具链、签名 ID 和构建环境。
- 绝不把发行签名私钥、资源加密密钥或生产服务器密钥提交到仓库。
- 发布后保存崩溃符号、构建日志、SBOM 和签名清单。

---

## 14. 自动化测试与性能验收

### 14.1 最低功能验收场景

使用**原创或明确授权**的测试资产，在 Android/iOS 相同场景完成：

1. 加载 2048×2048 图片/分块地图，具备碰撞与可行走区。
2. 30 个同时显示的 2D 序列帧角色，至少 4/8 方向及 Idle/Walk/Attack。
3. 地图点击移动、寻路与 NPC 对话。
4. 剧情：角色走位、转身、动画、字幕、配音、自动/手动/跳过。
5. 回合制战斗：接收服务端事件并播放技能/受击/数字/回位。
6. 横竖屏自动切换后地图视角、UI 和输入正确；平板安全区域可用。
7. PrivChat 断网重连、切后台再恢复、场景重载。
8. 资源更新、签名验证、错误补丁回滚。
9. Kotlin/Native 测试中明确证明游戏逻辑以原生方式运行。

### 14.2 指标（初始目标，需要设备实测）

| 指标 | 目标/要求 |
|---|---|
| 帧率 | 中端 Android 和近代 iPhone 目标 60FPS；按设备档位分级 |
| Frame Time | P95 CPU/GPU 帧时间分别记录，60FPS 档目标各不超过 16.7ms |
| 内存 | 记录峰值 RSS、纹理内存、重复切图后的稳定值；设设备档位预算 |
| GC | 记录暂停时长、分配率、卡帧关联；禁止把 KN 的 GC 当成“无成本” |
| 启动 | 冷启动与热启动分开统计 |
| 更新 | 下载失败可恢复、校验失败不激活、启动失败可回滚 |
| 稳定性 | 连续运行、反复地图切换、后台前台和方向切换不崩溃 |
| 逆向表面 | 生产包无业务 Kotlin 源码、普通 JVM 游戏业务 DEX 或未剥离调试信息 |
| 构建效率 | 记录 Debug 冷/热/增量编译耗时与 CI 完整发布耗时 |

### 14.3 禁止伪验收

- 仅 `./gradlew assemble` 成功 ≠ Android/iOS GDExtension 可用。
- 生成 2000+ Kotlin API 文件 ≠ MethodBind、Signal 可用。
- Android 模拟器成功 ≠ ARM64 真机可用。
- Xcode 编译成功 ≠ iPhone 真机可启动。
- 60 FPS 空场景 ≠ 30 角色 + 剧情 + 网络场景稳定。
- APK 不含 `.kt` ≠ 不能逆向。

---

## 15. 风险登记与止损条件

| 风险 | 级别 | 缓解与停止条件 |
|---|---|---|
| kogot 关键 MethodBind/Signal 未成熟 | 极高 | 先做最小 PoC；缺失必须实现且覆盖测试，不能靠业务绕过 |
| KN Android Native Tier 3 兼容性 | 高 | 真机矩阵 + 固定工具链；核心设备持续失败则暂停架构推广 |
| iOS 插件打包/静态链接 | 极高 | 第一个里程碑即验证 IPA 真机，不能拖到最后 |
| K/N runtime 与 Godot 对象所有权冲突 | 极高 | 明确所有权、主线程、释放模型；一旦重复释放停止开发业务层 |
| Kotlin/Native 迭代构建过慢 | 中 | 分层缓存、Debug/Profile、数据驱动；按实测决定优化 |
| 自有 Android 动态 `.so` 更新不可稳定切换 | 中 | 延迟到首版之后，采用整库重启替换，可退回 APK 更新 |
| 地图/角色资源类型不确定 | 高 | 资源格式 PoC，表现层抽象序列帧/骨骼/可选3D |
| 第三方资源版权/源码许可 | 极高 | 仅使用自有/授权资产发布，保留来源和许可审计 |
| 引擎 API 升级破坏绑定 | 高 | Godot 固定版本 + API 生成差异 + 自动回归测试 |

**明确止损门槛：**如果在限定的基础验证阶段，iOS 或 Android 无法完成真实设备的 Godot ↔ Kotlin/Native 双向调用、场景生命周期与打包，那么不进入业务系统开发。备选方案为 **Godot C++ GDExtension + Kotlin/Native 稳定 C ABI 核心**（降低绑定范围），而非立刻将整款游戏改为 Rust 引擎。

---

## 16. 里程碑与交付物

### M0 — 审计与锁定

- 固定 Godot 4.7.2、Kotlin/Native 2.4.21、kogot Fork SHA。
- 审计许可证、版本兼容、Gradle 任务、生成器与现有测试工程。
- 产物：`UPSTREAM.md`、`toolchain.lock`、初版 compatibility matrix。

### M1 — macOS 基础调用链

- GDExtension 入口、方法调用、Node/Control/Resource、基本信号与生命周期。
- 产物：最小 Godot Demo 与自动化 Smoke Test。

### M2 — Android P0

- `androidNativeArm64` 构建、APK 打包、真机启动、角色动画、UI信号、背景恢复。
- 产物：可安装 APK、设备日志、性能报告、崩溃证据。

### M3 — iOS P0

- 静态/Framework 路径定案、Xcode 链接、iPhone 真机启动、方向变化与内存稳定性。
- 产物：内测 IPA、真机运行报告、符号化报告。

### M4 — 内容垂直切片

- 一张地图、一个玩家、多个 NPC、序列帧、剧情字幕配音、单场回合战斗和 PrivChat 连接。
- 产物：Android/iOS 双端可运行 Demo 与资产/剧情规范。

### M5 — 发布质量

- CI、签名更新、资源包、回滚、资源审计、性能档位、桌面可选目标。
- 产物：Release Candidate、验收矩阵、发布说明和可回滚包。

---

## 17. 推荐的 ADR（架构决策记录）

- ADR-0001：Fork kogot 而非 Godot Engine 的原因及退出条件。
- ADR-0002：Godot 4.7.2 + Kotlin/Native 2.4.21 版本锁定与升级政策。
- ADR-0003：Android/iOS Native-only Game Logic（禁止 JVM 业务逻辑）。
- ADR-0004：Godot 对象所有权、引用生命周期与线程约束。
- ADR-0005：唯一 Kotlin/Native 聚合运行时与 GDExtension ABI。
- ADR-0006：剧情/地图/动画配置优先数据驱动。
- ADR-0007：安全模型、服务器权威与客户端逆向风险。
- ADR-0008：Android 自有渠道模块更新与 iOS 包内代码政策。
- ADR-0009：引擎选型回退到 C++ Thin Adapter 的触发条件。

---

## 18. 第一批可直接交给开发人员的任务单

**Task A｜建立 Fork 基线**：创建 Fork、记录上游 SHA、许可证与所有构建工具版本；运行 `./gradlew tasks --all` 和 `assemble`，保存所有失败和成功日志。

**Task B｜完成 GDExtension 入口**：最小 KN 扩展加载 Godot 编辑器，注册 `NativeHello` 节点，调用方法返回字符串；验证正常注销。

**Task C｜完善 MethodBind + Variant**：实现 `Node2D.position`、`AnimatedSprite2D.play()`、`Button.pressed` 回调，补 ABI/GC/线程测试。

**Task D｜Android 真机**：在至少一台 ARM64 真机加载 KN GDExtension，屏幕绘制一个会移动的角色、按钮触发文字变化，记录 APK 二进制证据。

**Task E｜iOS 真机**：同一个功能在 iPhone 完成，重点测试构建链接与安全区域。

**Task F｜专用垂直切片**：基于合法资源实现 2D 图片地图、地图碰撞、序列帧角色、剧情字幕/配音与切屏布局，连接测试 PrivChat Server。

**Task G｜安全与发布**：签名/哈希清单、Release strip 与符号保存、Crash 诊断，建立不含业务 JVM/IL 的检测脚本。

每个任务的完成标准：**源码已提交、PR 合并、CI 状态、真机日志、可重复构建步骤、已知风险和回滚点**；不接受仅口头声明“已完成”。

---

## 19. 参考资料（截至 2026-10-31）

1. kogot 官方仓库：<https://github.com/kingg22/kogot>
2. kogot 指定 4.7.2 API 跟踪提交：<https://github.com/kingg22/kogot/commit/df3355da06dfc47be25b53d1c8ae032f025eae04>
3. Kotlin 正式版本发布：<https://kotlinlang.org/docs/releases.html>
4. Kotlin/Native 概览：<https://kotlinlang.org/docs/native-overview.html>
5. Kotlin/Native 动态/静态库：<https://kotlinlang.org/docs/native-faq.html>
6. Kotlin 2.4.20 增量编译等改进：<https://kotlinlang.org/docs/whatsnew2420.html>
7. Godot iOS 导出文档：<https://github.com/godotengine/godot-docs/blob/master/tutorials/export/exporting_for_ios.rst>
8. Godot iOS 编译文档：<https://docs.godotengine.org/en/latest/engine_details/development/compiling/compiling_for_ios.html>
9. Godot GDExtension 官方文档入口：<https://docs.godotengine.org/en/stable/tutorials/scripting/gdextension/>

---

**最终技术决策（条件性）**：在 `kogot` Android ARM64 和 iOS ARM64 绑定、生命周期、真机发布均通过前，将 **Godot + Kotlin/Native** 定位为 *候选主架构*。完成上述 P0 验收后，正式冻结为 **Godot C++ Engine + Kotlin/Native Game Runtime + kogot GDExtension Fork + PrivChat Server**。Android 与 iOS 永远优先，桌面目标作为同源扩展；若绑定工程持续不稳定，优先退到薄 C++ GDExtension Adapter，而不是牺牲 Godot 内容制作工具链。
