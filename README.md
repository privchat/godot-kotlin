# Godot Kotlin 开发预览

Kotlin/Native + GDExtension，固定 Godot 4.8-beta2。当前是可执行的集成预览，不是已经与 C# 全面对等的发布版。整体任务和验收门槛见 [TODO.md](TODO.md)。

## 当前可执行流程

在本目录执行（macOS Apple Silicon，完整 Xcode、Python 3、JDK 17+）：

```sh
python3 dev.py build
python3 dev.py build-release
python3 dev.py run
python3 dev.py preview
python3 dev.py check
python3 dev.py verify-failure
python3 dev.py verify-rebuild
python3 dev.py verify-editor
python3 dev.py verify-generator
python3 dev.py export-macos
python3 dev.py export-macos-release
python3 dev.py symbolicate
python3 dev.py build-android
python3 dev.py export-android
python3 dev.py export-android-release
python3 android_emulator.py check
python3 android_emulator.py probes
```

- `build`：源码生成、编译链接、成功后部署；校验库 SHA-256、脚本字节与集合、dSYM UUID。检测到部署库正被某个 Godot 进程映射时**拒绝部署并点名 pid**——不是怕写失败，而是怕写完的状态（见 `verify-editor-rebuild`）。
- `build-staged`：编辑器开着时的重编译。跑 `deployDebugMacos` 已经依赖的那两个任务（`linkDebugSharedMacosArm64` + `deployScriptSources`，都不碰部署目的地），然后把新库写进同目录的临时文件、`fsync`、`os.replace`：路径换到新 inode，正在跑的 Godot 继续用它已经映射好的那份映像，下一个进程拿到新代码。校验行与 `build` 完全同一条（部署摘要 == 构建产物、dSYM UUID 跟上）。只有 debug 变体走这条路，因为常驻编辑器只映射 debug 库。
- `build-release`：同一条流水线走 release 变体（`linkReleaseSharedMacosArm64` + `deployReleaseMacos`），把 release dylib 和它的 `.dSYM` 部署到 `addons/godot-kotlin/bin/release/`，SHA-256、`release_uuid`、脚本字节写进 `logs/development/deployment-release.json`。它**不跑 `ensure_editor_import()`**：Godot 编辑器只认 `.gdextension` 的 debug 行，让编辑器去 import 一个 release 目录只会把正在用的 debug 库挤掉。
- `run`：构建后在 headless Godot 运行普通双脚本 smoke 场景，无手写 loader 初始化。
- `preview`：打开可视双脚本示例；Start/Pause/Reset 按钮通过场景连接直接调用 Kotlin。
- `check`：56 个会话（包含真实引用凭证负例）——类型化 API、节点创建/释放、数组与 Dictionary 双向跨界、容器里装引擎对象（八种对象拼法双向 + 死对象在两个方向的拒绝）、**`StringName` 与 `GodotObject` 作声明类型**（参数/返回/容器元素/信号参数/元数据，见 `boundary_probe`）、`Callable` 双向跨界与三种生命期、0..4 元信号发射与任意 arity 的闭包接收、**闭包读容器/`Callable`/引擎声明的信号参数**（`SignalArgs` 二十八种取法与 `ContainerRules` 统一实现）、**`obj.method_name` 交出真实 `Callable`、`obj.signal_name` 交出真实 `Signal`，arity 由脚本表回答**（`member_probe`）、**对象/资源/容器作 `@Export`**（`export_probe`：与十三个 GDScript 孪生导出四格对齐、租约的持有与归还、非法写入无损、存盘→销毁原场景→重开后节点引用指向新场景、`CONNECT_PERSIST` 重开后仍发射命中）、**源码侧的形状**（`syntax_probe`：跨行签名与尾随逗号、内联 lambda、字符字面量、三引号串、插值里的引号、表达式体答 `{`、顶层与 `private` 辅助**不挂载**的负例）、**默认参数与按 arity 的重载**（`arity_probe`：默认值的**两半分开验收**——表里公布的元数据经 `get_script_method_list()` 与 `Object.get_method_list()` 内联 `Variant` 数组各读回一次，调用点少给参数时补回声明的字面量由账本 `defaults_applied` 与驱动手数的 `omitted_calls` 逐场相等证明；同名多条只在窗口 `requiredCount..argumentCount` 互不相交时合法；四条通道（`store.call`／直接调用／`obj.method` 的 `Callable`／`callv`）把同一次越界各报成不同样子，所以 11 次 arity 与 3 次值拒绝都按**账本差值**断言、每条各占一个 GDScript 函数帧；`override` 不许重抄祖先的默认值，字面量由 `carryInheritedDefaults` 搬到叶子的表项上）、**发布包里没有源码时的加载通路**（`sourceless_probe`：`_exists` 由编译进二进制的路径注册表回答——注册表有的路径报存在、照常加载并派发到正确的类，注册表没有的路径既不报存在也被 `load()` 计入 `load_unbound`；三条路径必须恰好产生 `exists +3 / exists_registered +2 / exists_missing +1`，否则"碰巧打印了对的布尔"也算过关；A2 再用 `OS.has_feature("template")` 与 `FileAccess.file_exists` 对撞，当场说清自己在哪一行——桌面 `PACKED/FILE_PRESENT/REGISTRY=0/1/1`，导出的 macOS 产物与 iOS 模拟器都是 `1/0/1`）、**内置调试器协议的机器侧**（`debugger_probe`：11 个 `_debug_*` + 5 个 `_profiling_*` 虚方法全部注册，按线程的帧栈 + 零拷贝局部变量；判据读的是**引擎自己造的** `ScriptBacktrace`——帧数/函数/文件/行、嵌套两帧内层在外、工作线程看不见主线程的帧，行号由驱动回读 `.kt` 得出而不是写死；并且 `Logger::log_error` 真把 `Kotlin backtrace (most recent call first):` 打进错误输出，所以"引擎消费了我们的答案"是被观测到的。**断点与单步不在此列**：一次中断只能由语言自己调 `ScriptDebugger::debug()` 发起，而 `ScriptDebugger`/`EngineDebugger` 不是 Object、`gdextension_interface.json` 里没有断点入口 ⇒ 从 GDExtension 不可达，见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5octoviginties）、`RefCounted` 所有权与引用环、信号闭包的连接/断开/宿主销毁次序、600 轮造拆后的账本与内存上界、引用跨工作线程的四种取还组合、六种故意残留的退出实测、后台加载线程、异常边界三种武装模式（构造/状态通道/方法调用）加一个内存故障武装模式（模式 4 只给产物符号化用，见 `symbolicate`）、所有权与示例场景，六次普通启动退出、十二个历史场景、三次编辑器起停，以及占位实例/Inspector/UndoRedo/存盘的编辑器内探针。GUI 外观与鼠标交互（槽位拖放、数组行编辑、Connections 面板点击）不在其中。
- `verify-failure`：临时制造未解析符号和 Vector2→String 类型错误，检查源码行号和已部署版本不变；finally 恢复源码并重建。请勿在另一个代理同时编辑 Player 时执行。
- `verify-rebuild`：临时把 pong 改为 pong-after-rebuild，验证新进程执行新代码，再恢复源码和部署版本。同样请避免并行编辑 Player。
- `verify-editor-rebuild`：**编辑器不关时的重编译**（矩阵 4.5/4.6），六个阶段全在真实进程上量，汇总在 `logs/development/editor-rebuild-evidence.json`：① 基线进程答 `pong`；② 起一个常驻 headless 编辑器并等它把部署库 inode 映射上，此时 `dev.py build` 必须**拒绝**（并断拒绝没改动磁盘上的任何字节）；③ 改码后 `linkDebugSharedMacosArm64` + `deployScriptSources` 照跑，断 `build/bin` 里的库变了而 `addons/.../debug/` 里的库**哈希与 inode 都没变**、新 `.kt` 已在 `res://scripts/`；④ 用 `scene/editor_rebuild_probe.gd` 起一个 600 帧的活进程，它写下 ready 旗后本脚本执行 `os.replace` 换库，驱动每 30 帧读回 `ping / late_method / late_disk / late_registered / bumps` 并**跟自己的第一格比**：21 格只允许一种答案（`ping=pong late_method=false late_disk=true late_registered=false`），新 `.kt` 在盘上但旧映像的注册表不认它、`load()` 计入 `load_unbound`、新方法 `has_method()` 为假，实例自己的计数照常 +1，退出 0 且七项清理账本归零；同时断编辑器进程还活着、`lsof -F i` 里它仍映射着**旧 inode**；⑤ 新进程在换过 inode 的库上把每一条答案反过来说一遍（`pong-staged-deploy`、`late_method=true`、`late_registered=true` 并真挂载调用），部署哈希逐字节等于构建哈希；⑥ 把危险搬回来：另一个编辑器映射当前 inode，直接跑工程自己的 `deployDebugMacos`（就地 `Copy`）——Gradle 退出 0、inode 不变、哈希变了、编辑器 0 条诊断——然后**下一个进程被 SIGKILL**，按 pid 对上的 `.ips` 写着 `EXC_BAD_ACCESS / SIGKILL (Code Signature Invalid)` 与 `termination {namespace: CODESIGNING, indicator: Invalid Page}`；恢复也是量的：杀掉映射者后同一条就地写（恢复源码使 Copy 不被 up-to-date 跳过）把同一个 inode 带回基线字节，探针重新答 `pong`。负例：跳过 Copy 修不好——第一次跑到这里时 `build()` 因为源未变被判 up-to-date、没重写文件，下一个进程照样 `-9`。它验的是"进程不换映像 + 路径换映像"，不验运行中的场景把新代码接管过来（那条从来就不发生，见矩阵 4.6）。
- `verify-editor`：打开示例到 headless 编辑器，检查普通脚本不运行游戏逻辑、Inspector 创建导出行、UndoRedo、默认值与场景保存重开。它不代替 GUI 外观与鼠标交互验收。
- `verify-generator`：把三十七条"挂载契约表达不出来"的声明逐条写成临时 `.kt` 放进脚本源目录，跑 `:generateScriptTables`，断退出码非 0、输出里有 `<文件>.kt:<行>: <规则>`、已部署的 dylib 与 `test-project/scripts/*.kt` **逐字节不变**；同批**五条正向控制**（合法单文件脚本、合法继承链、合法的默认值＋三窗口重载、`override` 继承默认值、链上窗口不相交——每条都用 `N methods, M properties, inherits …` 的计数把关）与一条经 `dev.py build` 的全流水线拒绝。每条日志留在 `logs/development/generator-*.log`，汇总在 `logs/development/generator-refusals.json`。请勿与并行编辑脚本源的操作同时执行。
- `export-macos`：用官方导出模板导出 `binding/build/macos/KotlinPreview.app`，**并在产物里跑验收**：先做一次负例（临时把 `.gdextension` 指向不存在的库——导出照样退出 0，只有日志说得出真相，finally 还原并断逐字节相同），再断导出日志零诊断、`Contents/Frameworks` 里有 dylib、其 `LC_UUID` 等于 `deployment.json` 里那条、`codesign --verify --deep --strict` 通过且带 `disable-library-validation`、PCK **不收任何 `.kt` 源**（`include_filter` 已清空，导出断言随之反转：`Storing File:` 里见到一份 `scripts/*.kt` 就失败，同时要求工程里确实部署着 26 份 `.kt`，否则"扫出 0 份"什么也没证明；包里只剩 `.gdc`/`.gd.remap`，路径字符串仍在、源码文本不在）与 `project.binary`；然后以产物自己的二进制跑游戏预览（与源码工程同一场景**逐行比对引擎诊断**，不手写白名单）和 iOS 同一份十一场探针清单，每场要 `failures=0`、`PROBE_CLEANUP … failures=0` 与 `probe-result.json` 七项清理账本归零。汇总在 `logs/development/macos-export.json`（含模板 zip 与官方 TPZ 的 SHA-256、包体与 PCK 字节、预览秒数、`packed_script_sources`/`deployed_script_sources`、逐场 `engine_error_lines`）。它验的是打包进程，不验双击打开的窗口外观。
- `export-macos-release`：同一套断言搬到 `--export-release` 与 `macOS Release` 预设上，产物是 `binding/build/macos-release/KotlinPreview.app`。两个变体由两条不同的选择链决定，命令把它们都钉住：**打包侧**读 `EditorExportPlatform::get_features`（`--export-release` 给出 `template`+`release`+`template_release`，`gdextension_export_plugin.h:130-143` 消费），**运行侧**读 `OS::has_feature` + `find_extension_library` 的最长标签匹配（`gdextension_library_loader.cpp:83-115`），所以 `.gdextension` 里 `[libraries]` 的 debug 与 release 两行必须同时在磁盘上，各由 `build`/`build-release` 部署。除 `export-macos` 的全部内容外，还断：产物 dylib 的 `LC_UUID` 等于 `deployment-release.json.release_uuid`、**且不等于** debug 那条（release 打包拿错库就是这条在报错）、PCK 与 debug 产物**逐字节相同**（`--export-release` 只换原生库，不该改动打包器）、`export_presets.cfg` 里两个 macOS 预设除 `name`/`export_path` 外逐键一致（差异只允许是预设名与输出路径，按 `name` 值配对，不按节号）。负例的形状随变体不同：release 的断言键在**拷贝步**的 `Can't open file:`／`Failed to open …`，并断 `Contents/Frameworks` 是空的——debug 那边是编辑器自己 `dlopen` 的 `Can't open dynamic library`，两边都退出 0。探针清单与 debug 完全同一份，但**引擎诊断行数口径变了**：`GDScriptFunction::_get_call_error`（`gdscript_vm.cpp:121-176`）整段在 `#ifdef DEBUG_ENABLED` 里，release 模板不生成 arity/类型/空实例的 `SCRIPT ERROR:` 文本，而 `error_macros.h` 的 `ERR_FAIL_*` 不看调试开关，所以 loader 的行照旧——全场合计 debug 42 行、release 9 行，`RELEASE_ERROR_LINES` 逐场写死，新场景没有测量值就 KeyError。拒绝本身仍由每场自己的账本证明，不靠引擎文本。汇总在 `logs/development/macos-release-export.json`（另含 `other_variant_uuid`/`other_variant_pck_sha256` 两条交叉值、逐场 `engine_error_lines`）。实测：release 二进制 70,231,072 B（debug 72,615,104 B）、app 73,240 KB（debug 78,417 KB）、PCK 两边同为 397,348 B 且 SHA-256 相同、产物预览 0.82 s、十一场 `failures=0` 与清理账本全零。它同样不验双击打开的窗口外观，也不验 Gatekeeper 公证。
- `symbolicate`：把两个已导出的 `.app` 各自崩一次，再用**按 UUID 对上的** `.dSYM` 把帧偏移解回 Kotlin 源码行。崩溃输入是 `fault_probe.kt` 的模式 4——读地址 `0x1000`（`0x1000L.toCPointer<ByteVar>()` 再取第 0 字节），**故意不用异常**：M2-C 证过的 `userBoundary` 会把抛出到 C 边界的 Kotlin 异常变成拒绝，拒绝不产生崩溃报告。debug 产物退出 `-6`（Godot `handle_crash` 打印后 abort）、release 产物退出 `-11`（直接 SIGSEGV）。归因链要求三段 UUID 相等：`~/Library/Logs/DiagnosticReports/*.ips` 里 `usedImages[].uuid` ＝ `deployment{,-release}.json` 记的库 UUID ＝ `dwarfdump --uuid` 读部署目录里那份 DWARF；ReportCrash 异步落盘，所以跑前先快照目录、跑后只认新出现且带该 UUID 的那一份，出现两份就拒绝归因。然后 `atos -o <DWARF> -arch arm64 -l <base>` 解 `base + imageOffset`。**判据长在行号而不是函数名**：随包镜像自己就把每一帧点了名（实测 debug 10/10、release 3/3，Kotlin/Native 不带 `-g` 也保留符号表），报告里缺的是源码行（两变体各 0 条 `sourceLine`）；行号也不写死——运行时从部署出去的 `.kt` 里按文本找 `return kotlin_crash()` 与 `return page[0L].toString()` 当前落在第几行，再要求 DWARF 答同一个数（名字能穿过一次改动不变，行会变）。两个变体的必现帧清单不同是优化器决定的：release 把 `kotlin_crash` 内联进了 `kotlin_ping`、把 `siCall` 折进 C thunk，所以 debug 要求三条（含 `godot.binding.siCall`）、release 要求两条（含生成的 `faultprobeScriptClass$$FUNCTION_REFERENCE_FOR$…`）。**负例**：`atos` 不校验递进去的 UUID，拿错变体的 DWARF 解同一批地址照样给答案，但给的是 `MainGCThread::PerformFullGC`／`ScriptCallFrame#returnObjectList` 一类的错误故事，不含 `FaultProbe` 一个字；两条库 UUID 相同则整场失败。汇总在 `logs/development/product-symbolication.json`，逐变体另留 `-product-crash.log` 与 `-symbolicate-{dsym-uuid,other-dsym-uuid,atos,wrong-dsym}.log`。`[未验证]` 别人机器上崩的报告（需要发布流程留存并配对 `.dSYM`）、iOS 真机与 Android 的符号化（模拟器崩溃不走 macOS `.ips`）、公证/正式签名后的产物。
- `build-android`：把 `androidNativeArm64` 的 debug 与 release 两个变体各链接一次、各部署一次到 `addons/godot-kotlin/bin/{debug,release}/libgodot_kotlin_binding.so`，并读 ELF 自己的话（架构、`.debug_info` 有无、`game_library_init` 符号、`kfun:` 条数）写进 `logs/development/deployment-android.json`。Android 的两个 `.so` **都没有 `.note.gnu.build-id`**（`objdump -h` 实测），所以 macOS 那条 `LC_UUID` 归因链在这里只能换成文件 SHA-256。
- `export-android` / `export-android-release`：`build-android` 之后用官方 `android_debug.apk` / `android_release.apk` 模板导出 `binding/build/{android,android-release}/KotlinPreview.apk`，断"打进包里的 `.so` 就是刚才 `build-android` 记录的那一份"（哈希不等当场拒绝——Android 侧没有 build-id 可事后找回），再断命令行通道、双变体交叉一致、签名者身份与**导出负例**。工具链缺件、签名与"命令行只能走 `assets/_cl_`"的三条原因见下面的 Android 章节。

编辑器可以一直开着：改完码用 `build-staged`，它不写正在被映射的那个 inode，而是把新库放到同目录的临时文件再 `os.replace`，于是路径上是新映像、正在跑的进程还是它启动时那份。`build` 在检测到映射者时拒绝就地部署并点名 pid；这条拒绝保护的不是"写会不会失败"——实测**写入从不失败**（同一 inode、Gradle 退出 0、编辑器一条诊断也不打）——而是写完之后的状态：下一个映射该路径的进程会被页面校验器 SIGKILL（`.ips` 里 `CODESIGNING / Invalid Page`），`verify-editor-rebuild` 的第 ⑥ 阶段把这个形状在工程自己的 `deployDebugMacos` 上复现并量出恢复路径。两者都由 `verify-editor-rebuild` 验收，机制本身另由 `mapped_write_spike.py` 在最小 C 程序上单独量过（`logs/development/mapped-inplace-write.json`）。没有原生库热替换：每次运行都是新 Godot 进程，活进程不会接管新机器码，场景也不会把运行态搬到新一代映像上——`verify-rebuild` 验的是新进程执行新代码并把部署物恢复到原哈希，与上面两条分开。

没有 JAVA_HOME 时命令会尝试本机 Homebrew 的 openjdk@17；其他安装位置请设置 JAVA_HOME。构建使用本机 Gradle/Kotlin 缓存，首次可能下载官方工具链。Godot 应放在 `tools/Godot.app`（引擎二进制不入库）。

## 脚本源码

编辑 `binding/src/scripts/kotlin` 中的 Kotlin 文件，部署后的 `test-project/scripts` 是副本，不要在副本修改业务代码。路径注册表由生成器产生，文件名不必等于类名；未编译路径加载失败，不回退到其他脚本。当前只支持该目录顶层文件。

**编译用的不是这个目录**：`generateScriptTables` 另出一份**改写副本**到 `binding/build/generated/godotScriptSources/`，`nativeMain` 编译的是副本。改写只做一件事——给承载引用的 `@Export var`（声明类型是 `RefCounted` 或元素是 `RefCounted` 的容器）追加所有权访问器，于是 `style = other` 这条普通 Kotlin 字段写在**赋值那一瞬**先取新凭证→装字段→再还旧凭证，与引擎的 `Object::set` 共用同一份逻辑（机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5untriginties）。改写**只向声明所在的最后一行追加**，任务内 `check(副本行数 == 原文行数)` 把任何行号漂移变成构建失败——调试器声明表、编译错误报告与崩溃符号化读的都是这批行号。所以：**改业务代码仍然只改 `binding/src/scripts/kotlin`**，`build/generated/` 是构建产物（不入库、可随时删）；加载器拿到的是作者原字节，引擎那张表也从原文解析，三者在每一个行号上一致。当前 27 个脚本文件里有 2 个、共 4 个属性会被改写。

```kotlin
package game

import godot.scripting.Node2D
import godot.scripting.Vector2

class Mover : Node2D() {
    override fun _ready() {
        setProcess(true)
    }

    override fun _process(delta: Double) {
        position = position + Vector2(100.0 * delta, 0.0)
    }
}
```

把生成并部署的脚本挂在实际 Node2D 上。`Node`/`Node2D` 包装器是借用句柄，不延长节点寿命；每次 API 访问按实例 ID 检查存活及原生类型。通过 `getChild` / `getChild2D` 访问已有子节点，或使用 `getNode("../Enemy")` / `getNode2D("Shape")` 按路径访问；可空版本为 `getNodeOrNull` / `getNode2DOrNull`，后者在原生节点类型不符时也返回 null；生成的 `godot.binding.asPlayer()` / `asEnemy()` 可借用对应的真实 Kotlin 实例，错误脚本类型返回 null。Kotlin 方法与属性调用在引擎主线程执行；`.kt` 资源加载由 `ResourceLoader.load_threaded_request` 派发到 WorkerThreadPool 线程（实测 `load_off=10 load_main=0`，`scene/threaded_load.gd`），扩展的共享表、计数与引用释放路径都在一把进程级互斥锁下，因此两种线程都安全。不要在 Kotlin 侧起自己的线程调用引擎 API。

新节点用 `Godot.instantiate("Label")` / `Godot.instantiate2D("Sprite2D")` 创建（走 `ClassDB.instantiate`，因此执行 `_initialize()` 与 `_postinitialize()`），未挂父前由调用方拥有；`addChild` / `removeChild` / `free` / `queueFree` 与 `name`、`path`、`childCount`、`parent`、`globalPosition`、`scale`、`rotation`、`visible` 已实测。重复 `free` 抛出“Godot object N is no longer alive”，不触碰已释放内存。`RefCounted` 派生对象（`Resource`、`LabelSettings`、`Gradient` 等）用 `Godot.instantiateRef("LabelSettings", this)` 创建：4.8 的 `ClassDB.instantiate` 把答案包在 Variant 的 `Ref` 里，所以绑定在该 Variant 还活着时取一条引用，返回的包装器确实持有它（实测 `count=1 owns=true`）。数组与 Dictionary 现在在边界内（见下条），`Callable` 也在（见闭包那节），容器里装对象也在（`List<Node|Node2D|RefCounted>` 与 `Map<String, ·>`，见对象容器那条），`StringName` 与不承诺类的 `GodotObject` 也在（见边界补全那条）；仍不在的是嵌套容器与 `List<Callable>`/`List<StringName>`。**引擎 API 现在由 pinned dump 生成**（下一段），但它是**一份有清单的子集**，不是完整 Godot API。

按实例 ID 判存活要用 `Godot.isAlive(id)`，不要用 `is_instance_valid(id)`：4.8-beta2 的 `VariantUtilityFunctions::is_instance_valid` 对任何非 OBJECT 的 Variant 直接返回 false，传整数 ID 时**活对象也答死**（实测同一对象 `VALID_OBJ=true VALID_ID=false`）。`Godot.isAlive` 走引擎的活对象表 `ObjectDB::get_instance`。

引擎自身的 API 面由 `binding/godot-api.gradle.kts` 从 pinned 的 `godot-api/4.8-beta2/extension_api.json`（1069 类）生成，**没有任何手写镜像表**：`verifyEngineApi` 先把 `src/nativeMain` 里 22 条手写 `(class, name, hash)` 与 dump 逐条比对（不符就构建失败），`generateEngineApi` 再产出 `godot.api` 的 9 类 / 171 方法 / 90 属性（`Object`、`RefCounted`、`Node`、`Node2D` 四条扩展面挂在已有包装上；`Resource`、`CanvasItem`、`Control`、`Label`、`Timer` 五个类由生成器产出并附 `asResource()`/`asLabel()` 这类运行时下转）。所以脚本里直接写 `Godot.instantiate("Timer").asTimer()` 之后 `timer.waitTime = 2.5`、`timer.oneShot = true`、`timer.start(-1.0)`、`label.horizontalAlignment = 1`（引擎的枚举属性按它自己的 INT 跨界）、`branch.findChild("leaf", true, false)`、`Godot.instantiateRef("LabelSettings", this).asResource().resourceName = "hero"`（`asResource()` 是引擎自己的 `is_class` 测试，不是声明的 casts）。生成的调用走 Variant 路径而不是 `ptrcall`：`ptrcall` 只读固定个数的槽、不填引擎声明的默认值，把默认值抄进函数体是一次静默的语义改动。答案类型不符会**抛错而不是转换**（`Generated API call Timer.get_wait_time expected STRING but the engine answered FLOAT`），一个类打错也抛（`Godot object N is not a Label`）。**这份面是被双向量过的**：`scene/api_probe.gd` 对每个值先用生成的 Kotlin 成员读一次，再用 GDScript 自己的属性/方法对同一只对象读一次，两格必须相等；跑完打印的 `API_STATS` 由 `dev.py` 与 `logs/development/api-coverage.json` 逐格比对，所以"用一张表建产物、用另一张表验收"会直接失败。覆盖率报告按类记录 total/generated/coveredByProperty 与**每一条跳过的具名原因**；当前跳过的主体是 `Vector2`/`Color`/`Rect2`/`Transform2D`/`NodePath`/`Packed*`/`Variant` 这些类型族、`virtual` 方法、static 方法，以及 1069 类里还没建包装的那些。

导出属性支持 Long、Double、String、Boolean，默认值须为字面量。数值 range 是 Inspector 提示，不是业务校验器。INT→Double 仅接受 ±2^53 范围内的整数；拒绝 NaN、Infinity、FLOAT→INT、字符串数值解析及其他跨类型写入。Godot Node2D 的向量是固定快照的 float32 精度。

方法边界类型支持 Long、Double、Boolean、String、Node、Node2D、RefCounted、Callable，以及十四种容器拼写：`List<Long>`、`List<Double>`、`List<Boolean>`、`List<String>`、把这四种当值类型的 `Map<String, Long|Double|Boolean|String>`，再加上 `List<Node>`、`List<Node2D>`、`List<RefCounted>` 与把这三种当值类型的 `Map<String, Node|Node2D|RefCounted>`。`fun touch(target: Node2D): Node2D` 这类声明会生成按类型读取/写回的调用（对象在 Kotlin 侧同样是借用实例 ID，参数在调用期内有效）。传入非声明类的对象、`null` 或已释放的节点按 `INVALID_ARGUMENT` 拒绝，GDScript 侧报“Object-derived class of argument N … is not a subclass”，Kotlin 运行时继续正常工作；返回已释放对象的包装器到引擎侧读为 `null`。对象类型现在也能作 `@Export` 属性（`desktop:export_probe` 实测）。

容器的规则都是实测的（`scene/array_probe.gd` A-b..A-q，200 轮共 800 次跨界加 DOUBLE/BOOL 两组）：**读是快照**——传进 `[10,20,30]` 拿到 60 后把 GDScript 那个数组 `clear()`，脚本字段里记着的仍是 `last_total=60 last_size=3`，绑定没有留下任何引擎数组；**全有或全无**——`[1, "two"]` 交给 `List<Long>` 是拒绝而不是截断，`{1: 2}` 交给 `Map<String, Long>` 也一样；**元素规则是封闭的一句**——容器带的东西只有"四个标量"或"一个声明的对象类"两种形状：嵌套容器（`List<List<Long>>`、`Map<String, List<Long>>`）、`List<Callable>`、非文本键在生成器处就拒；对象元素现在能进来，但一个坏元素（`List<Node2D>` 里一个普通 `Node`、`List<Node>` 里一个 INT 或 `Resource`）拒的是**整个容器**，方法体一次不跑。元素规则是同名标量参数规则逐元素套用：`List<Double>` 接受 INT 并按 `doubleArg` 加宽（`2^53+1` 实测落成 `9007199254740992.0`，方法参数没有 range 提示可校验，这条代价是写下来测过的而不是回避掉的），`List<Boolean>` 只接受 BOOL——`[1]` 不算 true，GDScript 的真值判断不是这条边界的转换规则；**返回值不是调用方的**——`kotlin_scale(input, 2)` 回 `[2,4,6]`，之后 `input.append(99)` 动不了它，反过来改答案也动不了 `input`。4.8 不导出任何容器专用 proc：读用 `variant_get_indexed`（自带 `r_oob`，所以不需要 `array_size`；越界那次引擎照样 placement-construct 一只 NIL，故每次读都要先 destroy 复用的槽）和 `variant_get_keyed`（键来自 `variant_call(dict, "keys")`，`p_argcount==0` 时引擎不碰 `p_args`，NULL 合法）；写仍是 §5bis 的 `variant_construct` + `append` + `variant_set_keyed`，交回引擎用 `variant_duplicate(slot, r_ret, 0)`。三个计数把拒绝的地点分开：A-h 那九个参数是 `err_invalid_argument` 九次、`container_fail` 三次（`List<Node2D>` 里那个活节点元素现在**能被携带**，拒它的是声明的元素规则，所以只抬前者；只有"引擎交回的元素根本不在携带集合里"才抬 `container_fail`），A-m..A-p 新增的十次拒绝里只有 `{1: 2.0}` 那只整数键抬 `container_fail`；整场跑完 `err_invalid_argument=19`、`container_fail=4`、`obj_gone=0`，A-z 额外断言这两个总数，少跑一个用例就会露出来。两条注意：`Map<String, Long>` 的声明文本里就带着切参数用的逗号，所以生成器按尖括号深度切分、查表前归一空白；而 ARRAY-vs-ARRAY 的拒绝被 GDScript 描述成"expected typed array"（`gdscript_vm.cpp:138-143` 只有这一句措辞），**报错文本不可当判据**。容器现在也能作 `@Export` 属性（`desktop:export_probe` 实测：六种拼法、元素级拒绝保留旧值与旧租约、重开后类型化容器解析回新场景节点）。信号发射不再限一个 Long（见下条）：容器与 `Callable` 作为**发射侧**的信号参数仍由生成器在声明处拒绝——方法参数能带的类型比信号参数能发的多；接收侧读得出来（`SignalArgs` 的容器与 `callable(i)` 取法见 `desktop:signal_args_probe`）。

对象容器这条把**对象到底怎么读**改了根。4.8-beta2 在对象死亡时**不**清 `Variant::ObjData::obj`，也没有任何登记表能把死亡通知到指向它的那些 Variant，所以一个还活着的数组里可以装着**悬垂指针**，而"从 Variant 拿指针再问 id"本身就是一次 use-after-free 读；唯一不解引用的访问器是 `variant_get_object_instance_id`（只读 `_get_obj().id`，对已释放对象仍有效，非 OBJECT 答 `0` 而 `0` 从来不是合法 ID）。三条通道（方法对象参数、信号对象参数、容器对象元素）现在都只读 ID，再走 `ObjectDB::get_instance` 判活。对象死了就是**拒绝**：数组里一个已 `free()` 的节点 → 整个参数被拒（`obj_gone=1 container_fail=1 err_invalid_argument=1`，方法体一次不跑，dispatcher 之后照常应答）；返回一个死元素 → 容器回滚、写 NIL，GDScript 读到 `null`（`obj_gone=1 container_fail=1`，且**不打印任何 ERROR**，因为写路径不经过声明处校验——这条判据只能长在账本上）。`RefCounted` 元素的移交语义是实测出来的：`Variant(Object*)` 对引用计数主人跑 `init_ref()` ⇒ **每个元素恰好一条引擎引用**，那条引用归引擎的容器，Kotlin 侧的包装器仍是借用；实测 `base=1` 的资源在 walk 里读到 `:2`，容器被丢弃后回到 `:1`，`owned_open=2 == owned_released=2`。**不要从驱动侧数引用**：GDScript 读一个元素（`arr[0]`、`dict["k"]`）返回的是 Variant 拷贝，它自己就带一条引用（实测 `base+2`），所以引用判据只能从**参数通道**取。实测驱动 `scene/object_list_probe.gd` A–L：`OBJLIST_RESULT failures=0`、退出码 0、尾态 `created=10 freed=9 instances_alive=0 container_fail=3 obj_gone=2 err_invalid_argument=6 arg_reads=22 boundary=0`。

对象边界还能再往前一步：**"不承诺类"本身成了一种可声明的类型**。`GodotObject` 只带实例 id 加一次 `ObjectDB` 重验证（`Godot.objectOf(id)` 就是 C# 的 `GodotObject.InstanceFromId`），`isAlive`/`className` 是引擎的答案，`asNodeOrNull`/`asNode2DOrNull`/`asRefCountedOrNull` 才是脚本问类的地方；`List<GodotObject>`/`Map<String, GodotObject>` 的元素规则因此只剩"id 有没有主人"，所以 `Node2D`、`LabelSettings`、普通 `Node` 能进同一个数组并按发射顺序原样读回。返回通道有它自己的规矩：活的 id 交回**那只对象本身**（GDScript 断言 `looked == alpha`，不是断言打印文本），死的 id 交回 NIL ⇒ `dead == null`，一次调用同时测两半。`StringName` 是另一条边界：写入必须走 `variant_construct(TYPE_STRING_NAME, …, String)` 而不是元数据通路那个 Latin-1 intern 缓存——被 mangle 的名字不报错，只是和谁都不相等，所以驱动**比对文本**（`&"待机"` 必须原样到 GDScript）而不只比 kind；读侧 STRING 与 STRING_NAME 都接受，拒绝另计一格 `name_fail`。`Godot.connect/connectArgs` 的 target 也因此从 `Node` 放宽到 `GodotObject`（引擎的 `Object::connect` 本来就不要求节点）：装在 `Resource` 上的 Kotlin 脚本现在能连自己声明的信号，实测 `conn=1 connected=true`。驱动 `scene/boundary_probe.gd` A–O：`BOUNDARY_RESULT failures=0`、退出码 0、尾态 `name_fail=0 obj_gone=0 container_fail=1 err_invalid_argument=7 sig_emits=3 sig_reads=7 boundary=1 conn_open=3 conn_disconnected=3 conn_live=0`。
`RefCounted` 包装器有两种状态，`ownsReference` 说明是哪一种：**借用**（方法参数与返回值给你的，不延长对象寿命，对象死后读它报"no longer alive"）和**持有**（`Godot.instantiateRef` 或 `retainFor(owner)` 给你的，一条引用，登记在提出请求的那个脚本实例名下）。登记使用逐条唯一凭证，宿主以当前 Kotlin 脚本对象的身份校验；卸载或换装脚本会使旧凭证失效，即使新脚本仍挂在同一个节点、持有同一个资源，旧包装器也不能释放新引用。`ownsReference` 查询凭证当前状态，`release()` 只能认领自己的凭证一次。未挂载、已卸载或已被替换的脚本不能拥有引用或 Callable。

每条持有的引用都属主明确，因此忘记 `release()` 是可查的账目不平而不是永久泄漏：脚本实例随主人释放时，`siFree` 把它名下还没归还的引用统一还掉（计入 `owned_dropped_on_free`）。**闭合的环无法自动解开**：两个实例各持对方一条引用、外部无人持有时，GDScript 与本层都不自动回收 RefCounted 引用环，必须从还能到达的那一端显式 `release()`，或者让环的一侧保持借用。账本在退出快照里可读（`owned_open / owned_released / owned_dropped_on_free / owned_gone / owned_live`），`owned_live` 与 `owned_open == owned_released + owned_dropped_on_free` 是验收断言（`scene/refcount_probe.gd` R-a..R-h 实测 `owned[owned_open=4 owned_released=3 owned_dropped_on_free=1 owned_gone=0 owned_live=0]`）。

脚本的基类现在会被强制：生成器从 `class X : Node2D()` / `: GodotScript()` 解析出基类，`_get_instance_base_type` 按类作答，`_instance_create` 校验主人类型；`: Node2D()` 的脚本挂到 `Resource` 上会被拒绝（`base_refused=1`、`last_create_error=-5`），引擎侧只表现为"没有实例"，因为 4.8 的 `Object::set_script` 对 null 答案静默处理，拒绝只能由语言自己做。挂 `: GodotScript()` 脚本的 `Resource` 也是本绑定第一次让脚本实例跑在引用计数主人上，从而让我们自己的类触发 `refcount_incremented/decremented`（实测 `ref_inc=4 ref_dec=7`）。

**脚本类现在可以继承脚本类**（`class ChainChild : ChainMiddle()`），合并发生在**声明层**而不是类型层：Kotlin 作者本来就写 `open`/`override`，生成器不需要解析类型就知道哪一层的声明作数。三趟流水线（`parseScriptFile` 只读头 → `resolveChain` 沿 `parent` 走到根 → `buildScript` + `mergeInherited` 就近优先合并）把祖先的方法、`@Export`、`@Signal` 并进叶子的表里，**运行时一行没改**：叶子拿到的是同一张扁平表，仍然发 `state.user.<name>(args)`，虚分派交给 Kotlin 自己的 vtable。引擎基类从**链根**取（根是 `GodotScript` → `Object`，根是 `Node2D` → `Node2D`），所以"Node 系才能导出 Node 属性"这条规则跟着根走，中间层写 `: ChainBase()` 不会绕过它。祖先的 `private` 辅助方法不进任何表，因此"子类里同名私有方法遮蔽父类调用"这种形状在构造上就是安全的（`chain_probe` G 组实测三处方法列表都搜不到 `chain_secret`）。链的十条边界（缺基类、基类非 `open`、环、改名重声明、`override` final、同名不同 arity、继承的导出形状冲突、导出重声明漏 `override`、`override` final 导出、`abstract`/`sealed` 脚本类）全部是生成期点名拒绝并有负例，见下条。

生成器**先分词、再按声明语法分析**（`script-tables.gradle.kts` 的 `tokenize` 与 `Cursor`/`parseScriptFile`/`buildScript`；跨文件合并另有 `resolveChain` 与 `mergeInherited`），逐行文本规则已经退役：`stripComments`、`maskStrings`、`splitParameters`、`canonicalType` 和"每一行至多一个 `{` 或 `}`"都不存在了。因此内联 lambda（`listOf(1L, 2L).map { value -> value * seed }`）、单引号字符字面量、三引号串、插值里带引号、跨多行的参数列表（含 Kotlin 允许的尾随逗号）、跨多行的 `@Export(range = "…")` 与 `@Signal`、整个值是 `{` 的表达式体、以及顶层和 `private` 辅助声明，都是合法脚本。辅助声明编译进同一个二进制但**不挂载**：`scene/syntax_probe.gd` 因此同时断"`kotlin_hidden` 与 `syntaxTag` 三处列表里都没有"和"`kotlin_brace()` 答 `{`"。它仍然**不是**类型解析——分析器只回答"这里声明了什么"（类、基类、成员注解、签名、arity），方法体里的调用由同一个 Kotlin 编译器负责，因为同一份 `.kt` 就编进这个二进制，体内一个不解析的调用是编译失败而不是生成期猜测。**换读者的判据是对拍**：19 份既有脚本源在旧逐行解析器与新分词解析器下产出的表逐字节相同（`diff -rq` 到 IDENTICAL），第 20 份用来证明新形状真跑得起来；引入继承链时同一把尺子再量一次——加链文件之前的 20 份源在 HEAD 版生成器与新的三趟流水线下产出的表（含注册表）`diff -rq` 到 **IDENTICAL**，此后才加入第 21~23 份（`chain_base/middle/child.kt`）用来证明合并真跑得起来；引入默认参数与 arity 重载时量第三次——加 arity 源之前的 23 份表 `cmp` 逐字节相同、注册表只多三条 arity 映射，此后才加第 24~26 份（`arity_store/base/child.kt`）。脚本源里现在**可以**写内联 lambda，但表项本身仍一律生成**具名函数**（#17 的结论：M2-F 实测到内联 lambda 是断点死区，`file:line` 请求会落到 `$init_global` 并停在注释行）——这两件事不冲突，前者是用户能写什么，后者是我们替用户生成什么。

落在挂载契约上的拒绝项（不是扫描器的方便）由 `python3 dev.py verify-generator` 逐条实测，共**三十七条**：主构造函数参数、`@Exportt` 这类拼错的注解、`@Tool` 这类未知注解、一个文件里两个脚本类、`List<List<Long>>`、`Int`/`Float`、vararg、泛型类、泛型方法、`init` 块、`companion object`、未闭合块注释、插值文本作导出默认值；继承链的九条（没有基类、基类不是 `open`、链成环、重声明继承成员却不写 `override`、`override` 一个 final 成员、继承来的导出形状冲突、导出重声明漏 `override`、`override` 一个 final 的继承导出、`abstract`/`sealed` 脚本类）；**默认参数与重载**这一族的十四条（默认值不在末尾、默认值是对象/容器/`StringName`、默认值是表达式、默认值是插值串、字面量与声明类型不符（BOOL 位写非字面量、INT 位写小数）、`@Signal` 参数带默认值、同名两条的 arity 窗重叠、同名同 arity、同名同签名、链上窗口重叠、`override` 重抄祖先的默认值）；以及**两份文件声明同一个类名**（同时报两处 `文件:行`——引擎的脚本类注册表按类名键控、名字不带包，这是矩阵 2.3 的结论）。每条放一个临时文件进 `binding/src/scripts/kotlin/`，断三件事：退出码非 0、输出里有 `<文件>.kt:<行>: <规则措辞>`、已部署的 dylib 与 `test-project/scripts/*.kt` 逐字节不变。同批配套判据缺一不可：**五条正向控制**（合法单文件脚本；合法链 `TmpAcceptedChainChild(3 methods, 2 properties, inherits …)`；`TmpAcceptedDefaults(8 methods, 0 properties)`——四个标量族各一个尾随默认值、一个名字三条窗口、一个由默认参数造出的第二条窗口；`TmpAcceptedInheritedChild(4 methods, 0 properties, inherits …)`——`override` 不重抄默认值、叶子另开一条窗口；`TmpAcceptedChainWindowsChild(3 methods, 0 properties, inherits …)`——根 1..2 带默认、叶 3..3）和**一次全流水线拒绝**（`default-not-trailing` 那条再经 `dev.py build` 走一遍，证明 `deployDebugMacos` 也停）。没有正向控制，"把每个新文件都拒掉"也能骗过上面三十七条。仍不支持：泛型边界、`@Tool`/`@GlobalClass`/`@Rpc`、计算属性、`Callable`/`StringName` 作 `@Export`。不要把剩下的这些误认为 Kotlin 语言本身的限制——它们是引擎挂载契约的边界，逐条写在该文件头注里。

用户代码抛出的异常不会终止进程。引擎能进入用户代码的入口只有四个——方法分发（含生命周期覆写）、实例创建（构造器与属性初始化器）、`instance_state` 快照、信号闭包（自定义 `Callable` 的 `call_func`）——每个都在一把 `Throwable` 守卫后：方法回"无此方法"、实例创建回失败并记 `last_create_error=-4`、快照回 `state-error`、闭包回"无此方法"（引擎打印一条调用错误后继续投递其余连接，object.cpp:1380-1386），同时打印一行 `[godot-kotlin] Kotlin script <类>.<站点> failed: <消息>` 并把站点计入 `boundary_sites=` 直方图（`scene/fault_probe.gd` 四种武装模式实测，`GODOT_KOTLIN_FAULT=1/2/3`；`scene/closure_probe.gd` 的 G 用例实测抛异常闭包留下 `boundary=1 boundary_sites=Callable.kotlin_damaged:1`）。属性通道不需要守卫：`@Export` 只接受 plain field，读写落到生成的字段访问函数，那里没有用户代码。异常之后的同一个实例仍可正常应答。

源码信号可写为 `@Signal fun damaged(amount: Long)`，注解、声明与参数列表都可以跨行（`syntax_probe` 的 `kotlin_spanned_signal` 就是一行一个参数）；函数体调用 `emitSignal(::damaged, amount)`，名称与参数从该函数签名生成，不再手写信号表。发射支持 **0 到 4 个参数**，类型是四个标量加 `Node`/`Node2D`/`RefCounted`：`emitSignal` 是 `KFunction0..KFunction4` 上的泛型重载，收的是 `::信号名` 这个**声明本身的引用**，于是 arity 与每个参数类型在 Kotlin 编译期就定死——这条检查只能放在声明处，因为 4.8 的 `Object::emit_signalp`（core/object/object.cpp:1256-1340）把发射者的 `p_args/p_argcount` 原样交给连接列表，从不核对信号声明，引擎不会替脚本把关。参数是**快照**：每个参数写进自己的 Variant，对象参数带的是实例 ID 而非指针，处理方读到的是引擎那份拷贝（实测 `scene/signal_probe.gd` E：监听方 `get_instance_id()` 与发射的一致；F：`LabelSettings` 参数量程 `before=1 inside=3 after=1`，`Variant(Object)` 对引用计数对象的 `init_ref`（core/variant/variant.cpp:2541-2549）既不吞也不留引用）。`emitSignal` 挂在 `GodotScript` 而不是 `Node` 上：`emit_signalp` 是 `Object` 的方法，挂在 `Resource` 上的脚本同样能声明和发射信号，绑定不另加引擎没有的限制。账本分三格，因为"没人听"在引擎看来和"没这个信号"是同一个返回码：`sig_emits` 是被至少一条连接收到的发射，`sig_emit_quiet` 是**声明了但尚无连接**的发射（4.8 只在第一次 `connect` 时才建 `SignalData`，object.cpp:1274-1281 与 1600-1616，所以 `emit_signal` 对这种情形回 `ERR_UNAVAILABLE`；只有按声明表判定 `declaresSignal` 才能把它和真错误分开——实测 `sig_emits=5 sig_emit_quiet=1`），`sig_emit_refused` 是写不出 Variant 的参数（实测：对一个已 `free()` 的 `Node2D` 参数**拒绝并计数**，不把生命周期 bug 伪装成"成功发了一个 null"，H 组 `sig_emit_refused=1`、监听方一次不跑、`boundary=0`）。超过四个参数或声明了容器/`Callable`，在生成器那一关就失败并说明规则，不会退化成一条看不懂的 overload 解析错误。

Kotlin 闭包可以直接连到引擎信号：`Godot.connect(target, "kotlin_damaged", owner) { v -> total += v }` 返回连接 id，配套 `Godot.disconnect(id)`、`Godot.isConnected(id)`、`Godot.callConnection(id, value)`；不连信号只要一个句柄时用 `Godot.makeCallable(owner, "label") { v -> ... }`，它直接回一个 `godot.scripting.Callable`。闭包变成一个真正的引擎 `Callable`（`callable_custom_create2`），GDScript 的连接面板与 `get_signal_connection_list` 看到的是普通连接，`emit_signal` 走同一条守卫后的入口。四条规则都是实测的（`scene/closure_probe.gd` A–Z）：
- **句柄是 id，不是引用**：`callable_userdata` 里放的是连接 id（一个穿着指针的整数，本层从不解引用），因此"回调在其宿主消失之后才落下"是注册表未命中，不是 use-after-free；过期 id 答 `called=false` 并计 `conn_miss`。
- **连接归宿主脚本实例所有**：`siFree` 先向引擎显式 `disconnect`，再交还我们自己的那条 `Callable` 引用，所以"连接方先死"是安全路径。发射体先死时绑定**从不**向已释放对象调方法，引擎自清的连接落成一次静默未命中。
- **`call_func` 必须自己写回 `GDExtensionCallError`，成功也要写**：`CallableCustomExtension::call` 把该结构声明为未初始化并无条件拷回（core/extension/gdextension_interface.cpp:166-174）。删掉这次写回实测到的症状是一条本该健康的 `emit_signal` 报 `Method expected 1 argument(s), but called with 1`。
- **参数在越界前检查（老那条一个 Long 的通道）**：`connect { v -> ... }` 的闭包只在**恰好带一个引擎 INT** 的发射里进入；0 个参数时在进入闭包前拒绝，计 `conn_bad_arg`，闭包一次不跑（`scene/closure_probe.gd` G1）。这条通道保留原样，两个参数以上的发射它只取第一个——它不是被新通道改写过的旧 API。
- **任意 arity 的接收是 `Godot.connectArgs(target, "body_entered", owner) { args -> ... }`**，闭包收一个 `godot.scripting.SignalArgs`：`size`/`kind(i)`/`isNil(i)` 加 `long`/`double`/`boolean`/`string`/`node`/`node2D`/`refCounted` 七个取值器。配套的 `Godot.callConnectionArgs(id, *values)` 从 Kotlin 侧延迟触发，`Godot.makeCallableArgs(owner, "label") { args -> ... }` 造一个 GDScript 可以拿任意参数调的句柄，`Callable.callWith(*values)`（含零个）则调 GDScript 交来的 callable。

接收侧没有编译期检查可用：连接是按**名字**建立的，而被连的信号多半是 GDScript 或引擎声明的（`Timer.timeout()` 零个参数、`Area2D.body_entered(Node)` 一个对象），`Object::emit_signalp` 又把发射者的参数数组原样交给连接列表，所以 arity 与类型只能落在取值器上——问错形状就抛异常、计 `sig_arg_refused` 并把站点计入 `boundary_sites`，而不是回一个静默的 0。参数与发射侧同一条快照规则：进入闭包前逐个读成 Kotlin 值，对象参数带实例 ID，因此闭包**不需要** `Callable` 那种 `endCall` 伙伴，字段里存的文本在发射帧结束后照样读得回（实测 `scene/signal_args_probe.gd` C：同一次 `kotlin_recall()` 两次调用结果相同）。`ARRAY`/`Dictionary`/`Callable` 这类参数读不出值也不报错，`kind(0)` 会说"ARRAY"，只有取值器被问错时才拒（实测 F：`sig_arg_refused=1 boundary=1 boundary_sites=Callable.gd_tricky:1`，实例之后照常应答）。`sig_reads` 只计**引擎交来的**参数，Kotlin 侧的 `callConnectionArgs` 与 `callWith` 不抬它（实测 J 增量为 0，I 那次两个监听者的二元发射增量 4）；但它也不区分"从信号来的"还是"从 `Callable.call()` 来的"——手发句柄被 GDScript 直接调用走的是同一个入口，实测整场 `sig_reads=15` = C 2 + D 4 + D2 1 + E 2 + I 发射 4 + I 直调 2（F 的 ARRAY 不计，legacy 连接一次也不计，它用的是另一条只读第 0 个 INT 的路）。`double(i)` 接受 INT 并按 `doubleArg` 的加宽规则读（实测 `widened=3.0`），`long(i)` 不接受 FLOAT——把 0.5 读成 0 是静默截断。对象参数实测 `object_ids` 与发射的两个 `get_instance_id()` 一致、`owned_open=0`，`LabelSettings` 的引擎引用计数在 GDScript 侧发射前后都是 1（闭包内读到 1：引擎那层的 `Variant` 归属由它自己管，本层不留也不吞）。

账本 `conn[…]` 也在退出快照里可读，三条断言是 `conn_created == conn_disconnected + conn_dropped_on_free + conn_handout_drops`、`conn_engine_freed == conn_created`（`free_func` 只在最后一条引用死亡时落下，被拒的连接也算，所以 `conn_refused_connect` 单独计）与退出时 `conn_live == conn_handout_live == 0`。闭包那场实测 `conn[conn_created=6 conn_open=5 conn_disconnected=3 conn_dropped_on_free=2 conn_refused_connect=1 conn_live=0 conn_calls=8 conn_miss=1 conn_dead_owner=0 conn_bad_arg=1 conn_engine_freed=6 conn_bind_fail=0]`（`scene/closure_probe.gd`），跨界那场实测 `conn[conn_created=4 conn_open=0 conn_disconnected=0 conn_dropped_on_free=0 conn_live=0 conn_calls=3 conn_miss=0 conn_bad_arg=0 conn_engine_freed=4 conn_bind_fail=0 conn_handouts=4 conn_handout_drops=4 conn_handout_live=0 conn_slot_bad=0 cb_held=2 cb_held_drops=2 cb_hold_fail=0 cb_held_live=0 cb_borrowed=8 cb_invoke=7 cb_invoke_fail=1 cb_stale=2]`（`scene/callable_probe.gd`）。

`Callable` 现在是一个真正的**边界类型**，双向都过得去：GDScript 能把扩展造出的那个 `Callable` 存进自己的变量、跨帧保存、`call()`、`is_valid()`、`==`；Kotlin 也能收 GDScript 的 `Callable` 当参数并调用它（公开包装是 `godot.scripting.Callable`）。三种生命期分别可证，规则也各不相同：
- **借**（方法参数给你的）：槽里就是调用方参数数组里那个 Variant，不延长任何东西的寿命，只活到**那一帧**结束——内层嵌套分发结束不能把它抹掉，所以帧账是 `ScriptCallFrame.borrowIds` 一份、`CallableBridge.endCall(frameIds)` 只摘本帧的 id（实测负例：清全部会让外层误判过期，`first=true valid=false second=false`）。
- **留存**（`retainFor(owner)`）：`VariantSlot.permanent()` 拷出一份自有存储，登记在请求它的那个脚本实例名下，`release()` 或 `siFree` 归还，计 `cb_held`/`cb_held_drops`。
- **手发**（`Godot.makeCallable` / 返回给引擎的那个）：我们的 `CallableCustom`，经 `variant_get_ptr_from_type_constructor(CALLABLE)` 让 Variant 自己拿走一条引用，注册在宿主实例名下，随 `release()`/`siFree` 结束。宿主先死时**引擎**会先问 `is_valid()` 再决定调不调（core/variant/callable.cpp:44-70，答 `CALL_ERROR_INSTANCE_IS_NULL`），所以那条句柄被硬调也只留下引擎的一次拒绝，闭包不跑。

三条 ABI 事实是这一层的形状来源，全部实测而不是从 `extension_api.json` 读的：`Callable` 是 16 字节（`alignas(8) StringName` + `union{uint64_t; CallableCustom*}`），所以跨界槽必须是 `CALLABLE_WORDS=2` 且高字要重读（`conn_slot_bad` 就是这条的哨兵）；`Variant` 的槽大小**随 `real_t` 变**（float 24 / double 40），所以绑定在 SCENE 初始化向引擎查 `get_native_struct_size("CaretInfo")` 当见证（实测 `CaretInfo=40 variant=24 slot=32 real_t=float`），双精度构建直接**拒绝注册** Kotlin；4.8-beta2 的 `Object::disconnect` 返回 **void**，GDScript 里 `disconnect(...) == OK` 现在会解析失败。缺口状态更新：`obj.method_name` 在 Kotlin 脚本对象上**现在**产出真实 `Callable`（`obj.signal_name` 产出真实 `Signal`）——属性通道在 `@Export` 之后按"信号先于方法"回退，`get_method_argument_count()` 由脚本表回答、未声明即让 ClassDB 回答（实测 `desktop:member_probe`，机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5octiesdecies）；曾经唯一的写法 `Callable(obj, "method")` 仍然可用。仍存的缺口是 **callable 不能作 `@Export` 属性或容器元素**（作方法参数、返回值、信号闭包/`callWith` 的参数与属性句柄已经通了）。

反复造拆不会攒下东西。`scene/stress_probe.gd` 把 600 轮（节点 `instantiate2D`+`free`、`LabelSettings` `instantiateRef`+`release`、闭包 `connect`+`callConnection`+`disconnect`）、100 次脚本实例换装、200 个孤儿节点和 8 条"宿主直接释放"的连接放在**同一场进程**里跑，断言的是每段循环前后的账本**增量**与尾态闭合等式，实测尾态 `conn[conn_created=608 conn_open=608 conn_disconnected=600 conn_dropped_on_free=8 conn_live=0 conn_engine_freed=608]`、`owned[owned_open=600 owned_released=600 owned_live=0]`、`pending_release=0`、`instances_alive=2`（= 基线的两个常驻实例）、`script_refs_held == instances_alive`、`boundary=0`，引擎对象数增量 2、节点数增量 0。内存的测法比数字更重要：把 `probe_state()`（每次 `new()` 一个 Script 资源）和 `/bin/ps` 采样留在窗口里时，200 轮和 1000 轮都"涨"约 2.8 MiB，与轮数无关——那是驱动自己的流量；干净窗口里 400 轮实测 `rss_kib=-272.0 static=0.0`，即循环本身没有可测的累积。待释放队列由语言 `_frame` 排空，一帧 `process_frame` 不够，驱动改用有界 8 帧轮询，排不空照样失败。（"干净释放后正常退出"仍不等于"任意残留扩展对象都能安全退出"，见 TODO #32。）

一条引用可以跨过线程，账本只认属主、不认线程。`scene/thread_ref.gd` 用 `WorkerThreadPool` 跑了四种组合，每种都同时读引擎自己的 `get_reference_count()`：worker 线程自己造、自己还（40 轮，`ref_take==ref_release`、对象数回基线）；主线程创建的对象由 worker 取引用、主线程还；worker 取完**不还**，等属主脚本实例在主线程死亡时由 `siFree` 收走（对象先靠这两条引用活过 GDScript 自己放引用，恰在属主死时死掉，`owned_dropped_on_free=2`）；以及反过来主线程取、worker 还。尾态 `owned_open=46 == owned_released=44 + owned_dropped_on_free=2`、`owned_live=0`、`pending_release=0`、`boundary=0`。踩到的坑记两条：`Callable.bind(对象)` 本身就持有一条引用、寿命跟着线程池里的任务走，所以驱动改成用可自控生死的成员变量传对象；`kotlin_*` 计数是**每脚本实例**一份，而 `probe_state()` 是进程级的，混在一条断言里会假失败。**并发**取还（主线程与 worker 同时动同一个属主）尚未测过——现在的四个用例都是"主线程 join、worker 干活"的串行交错。

忘了 `free()` 的游戏会怎样退出，是单独实测过的六种残留（`scene/leak_probe.gd`，`GODOT_KOTLIN_LEAK=none|plain|kotlin|instance|reference|closure`，每种一个独立进程）。**用户遗留的对象**与**扩展拥有的残留**分得开：`plain`（GDScript 自己 `Node2D.new()` 不释放）和 `kotlin`（`Godot.instantiate2D` 造出不释放）在本层账本里与干净的控制组**一字不差**——绑定根本看不见它们，只有引擎的退出报告看得见（`WARNING: 1 ObjectDB instance was leaked at exit` 加一条 `CanvasItem` 的 RID 泄漏）。`instance`/`reference`/`closure` 才是扩展拥有的：主人不入树又不释放，`siFree` 就永远不来，于是 `instances_alive=1`、`owned_live=1`、`conn_live=1`，而且残留的脚本实例还把自己的 `Script` 资源钉住，引擎额外报一条 `ERROR: 1 resources still in use at exit`。六种全部退出码 0、`boundary=0`、不崩。安全性来自关闭顺序而不是清账：引擎从不删除残留对象（`ObjectDB::cleanup` 只报），`ResourceCache::clear` 只清表，我们的退出快照在 `deinitialize` 时点已经不可能再被回调触碰；`instanceStates` 因此**不再**在关闭时清空（旧的"随场景一起消失"假设被这两行实测推翻，留着它会掩盖真实残留）。逐帧的 `Performance.OBJECT_COUNT` 不能当判据（第一个 process_frame 无条件 +2），判据是引擎退出报告的条数与账本尾态，两者都由 `dev.py` 逐数核对。仍**未证明**：存在一条用户可达路径让带脚本实例的对象在 `deinitialize` 之后才被销毁；编辑器与导出路径、数千次遗忘的累积、Release 与移动端都只做了 macOS debug 一轮。

## 测试与诊断
日志与部署清单在 `logs/development`。测试要求退出码和结果标记同时成功，缺结果、超时、崩溃和非预期引擎错误都失败。h/j 等负例的预期错误逐条列在 dev.py 中，不能忽略全部 ERROR。

默认扩展自动拥有并注册一个资源 loader，在语言 finish 时移除和释放，deinitialize 幂等兜底。`GODOT_KOTLIN_MANUAL_LOADER=1` 仅供旧 ABI 探针自行注册/移除 loader；正常项目不设置它。

普通脚本在编辑器由 Godot 原生占位实例承载属性，不创建 Kotlin 游戏对象；按运行后才实例化 Kotlin。当前尚不支持 @Tool 工具脚本。测试专用的假继承 Script 资源也只在手动探针模式使用。

源码调试的现有支持：Godot 加载库内的断点、调用栈、部分基元值。需匹配 dSYM，并满足引擎允许调试 attach 的条件；对象字段展开尚有限制。详见 SPEC_V2 的 M2-F 记录。

Android/iOS 构建与真机验收分开记录。生成 ARM64 库不代表 APK/IPA 已能运行；Android 的两个变体 APK 已在 arm64 模拟器上完成打包、安装与产品内验收（见下面的 Android 章节），iOS 真机的设备/签名仍未验收。**崩溃符号化**：macOS 两个变体已实测（`symbolicate`），Android 只有"按名字解"的输入（`.so` 无 build-id、release 无 DWARF），iOS 真机待验。

## iOS 模拟器

本机已验证 iOS 27.2 / iPhone 18 Pro / ARM64，无需开发者账号或签名：

```sh
python3 ios_simulator.py run
python3 ios_simulator.py check
python3 ios_simulator.py probes
```

验收覆盖两个独立脚本、类型化 Kotlin 互调、源码声明的信号发射、导出属性保存重读，以及按钮控制的逐帧移动和复位。

`run` 构建、导出、安装后保持示例打开并保存模拟器截图；`check` 从应用自己的数据容器读取新生成的结果 JSON，要求 iOS/ARM64/failures=0，再通过 Simulator 结束进程。UIKit 进程可能在 SceneTree.quit 后继续存在，因此不以控制台连接结束作为通过条件。可用 `--device UDID` 指定其他已有模拟器。

目前该命令依赖本机已准备好的 `tools/ios-template.zip` 与 `tools/godot-simulator-source`。官方 4.8-beta2 模板的模拟器 plist 声明 ARM64/x86_64，但实际归档为 x86_64，故从相同发布提交 `cafc17a192acf67903910a68aeb3c076c0907a4b` 构建 ARM64 切片。引擎源码未修改，仅使用以下构建配置：

```sh
PYTHONPATH="$PWD/tools/python-build" GODOT_VERSION_STATUS=beta2 \
  /opt/homebrew/bin/python3.13 -m SCons -C tools/godot-simulator-source \
  platform=ios target=template_debug arch=arm64 simulator=yes \
  optimize=none debug_symbols=no accesskit=no -j8
```

构建依赖为 Python 3.13、SCons 和 zstandard；后两者安装在 `tools/python-build`。原模板从 Godot 官方发布附件下载，完整 TPZ SHA-256 与官方 digest 一致，记录在 `logs/development/ios-template-source.json`。`ios_simulator.py` 只替换 debug 模拟器切片并修正其架构声明，设备切片不变；生成模板的输入哈希另有记录。

`iOS Simulator` 预设中的 `SIMULATOR` 只是导出器要求的非空 Team 字段占位，Xcode 构建显式关闭签名并清空 Team；不会访问开发者账号。此预设只用于开发验收，包含开发期 Kotlin 源文件，不是发布配置。

`probes` 以十一个独立 iOS 进程运行桌面同一份十一场探针的断言：`defect_probe`、`callable_probe`、`object_list_probe`、`signal_args_probe`、`boundary_probe`、`member_probe`、`api_probe`、`syntax_probe`、`chain_probe`、`arity_probe`、`sourceless_probe`（场景按 `GODOT_KOTLIN_PROBE` 的后缀分发，不再维护写死的白名单；`export_probe` 不调 `probe_result.finish`，因此仍在名单外，其移动端面记 `[未验证]`）。模拟器装的同样是**导出产物**（`KotlinPreview.app/KotlinPreview.pck`，`Storing File:` 里只有 `.gdc`/`.gd.remap`，包字节里没有 `package game` 这行源码），所以 `SOURCELESS_EXISTS player=true` 在 iOS 上也是注册表独自答出来的，不是磁盘上那份文件蒙对的。按本次启动的 PID 读取 Apple 统一日志，要求原始成功标记、无非预期错误，以及应用生成的新结果 JSON 同时成立。每场结束先让调用帧返回，再释放场景、排空待释放队列；实例、持有引用和 Callable 登记必须归零，Callable 创建与实际释放计数相等。最后由 Simulator 结束剩余 UIKit 进程；这验证场景级清理，不等于验证 iOS 系统终止时的完整引擎 shutdown。证据保存在 `logs/development/ios-probes.json` 和各场日志。

## Android 模拟器/设备

本机已验证 Android 16（API 36）/ `google_apis` arm64-v8a / 无窗口软件渲染，无需开发者账号或正式签名：

```sh
python3 android_emulator.py check    # 两个变体各一次：游戏预览跑在产品里 + 缺库的负例产品
python3 android_emulator.py probes   # check 的全部，再加十一场探针 × 两个变体
```

### 工具链放在哪里，为什么

`android_toolchain()` 只按名字检查外部件，缺哪个就点名哪个（清单来自引擎自己的 `AndroidSDKManager::ANDROID_SDK_PACKAGES`，`editor/export/android_sdk_manager.cpp:53-59`，即 `_is_android_sdk_setup` 在允许导出前逐条走的那四件：`platform-tools`、`build-tools/36.1.0`、`platforms/android-36`、`cmdline-tools/latest`）。它不修改用户编辑器设置。

```sh
export ANDROID_HOME=$PWD/tools/android-sdk ANDROID_AVD_HOME=$PWD/tools/android-avd
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install "platform-tools" \
  "build-tools;36.1.0" "platforms;android-36" "cmdline-tools/latest" \
  "system-images;android-36;google_apis;arm64-v8a"
"$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager" create avd -n kotlin-arm64 \
  -k "system-images;android-36;google_apis;arm64-v8a" -d pixel_8
"$ANDROID_HOME/emulator/emulator" -avd kotlin-arm64 -no-window -no-audio -no-boot-anim \
  -no-snapshot -gpu swiftshader_indirect
```

SDK 实体必须住在**没有空格**的路径 `tools/android-sdk`，而 Godot 的导出器读的是编辑器设置里的 `export/android/android_sdk_path`，默认落在 `~/Library/Application Support/Godot/android-sdk`。两边靠一条符号链接指向同一目录，`android_toolchain()` 在两者漂移时拒绝运行。这不是洁癖：Android 命令行工具自己的 launcher 用 `dirname $0`（`pwd -P` 解析）拼 JVM classpath，路径里的空格会把 `…/Application Support/Godot/android-sdk` 拆成 `ClassNotFoundException: Support.Godot.android-sdk…`。同理需要两条链接与一个键：`~/Library/Application Support/Godot/java-sdk-17` → 本机 openjdk@17（本项目只用 17 LTS），`~/Library/Application Support/Godot/keystores/debug.keystore`（debug 导出签名用）。整个 `tools/` 不入库。

### 发布签名：本仓库测的是通路，不是身份

`sign_apk` 要么读预设里的 keystore 行，要么读 `GODOT_ANDROID_KEYSTORE_RELEASE_{PATH,USER,PASSWORD}` 三件套（`platform/android/export/export_plugin.h:50-52`），两边都没有就是 `Could not find release keystore, unable to export.` 加 `ERR_FILE_CANT_OPEN`（export_plugin.cpp:3101-3118）。预设行留空（不提交任何签名身份），导出命令用 `tools/keystores/release-test.keystore`（别名 `gdk-release-test`）这把一次性本地键走 env 三件套。它证明的是**发布模板这条通路**能打包、能装、能跑，正式签名与上架属于发布方，不在本项目的验收里。两变体的签名者因此必须不同并且各自被记录：debug 是模板自带的 `CN=Godot, OU=Godot Engine, O=Stichting Godot`，release 是本地测试键。装到不同签名键上会 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`，脚本先卸载再装并在记录里标 `reinstalled_for_new_key`——卸载连带清掉 `files/`，正好保证读到的 JSON 是这一次启动写的。

### 打进包里的库：只有哈希能对账

`save_apk_so`（export_plugin.cpp:798-830）要求文件名以 `lib` 开头，把 `.gdextension` 的 `arm64` 标签对预设启用的 ABI（`ABI("arm64-v8a", "arm64")`，ibid:703）匹配，用 `FileAccess::get_file_as_bytes` 读字节、**不压缩**存成 `lib/arm64-v8a/libgodot_kotlin_binding.so`。macOS 那条 `LC_UUID` 归因链在这里没有对应物：**两个变体的 `.so` 都没有 `.note.gnu.build-id`**（`objdump -h` 实测），所以产品↔构建只能靠文件 SHA-256，`export_android()` 因此在打包前拒绝"部署目录里那份不等于 `build-android` 记录的那份"。debug `.so` 10,859,592 B（带 `.debug_info`/`.debug_line`，`kfun:` 6005 条）、release 5,229,952 B（两者皆无，`kfun:` 1904 条）——这也是 B6d 的符号化链在 Android 上只能降级成"按名字解"的实测原因。

### 场景名的唯一通道，所以一场一个 APK

`GodotActivity.kt:120-146` 会为已导出（sanitized）的 Activity 剥掉 `command_line_params` intent extra，`am start --es …` 到不了安装好的产品。能进去的只有导出器写进包里的 `assets/_cl_`：`get_command_line_flags`（export_plugin.cpp:3001-3075）把预设的 `command_line/extra_args` 与引擎自己生成的旗标（`--xr_mode_regular --xr-mode off --fullscreen --background_color #000000`，来自 XR 模式/沉浸模式/背景色设置）一起写进去，`++` 是 `main.cpp:2044` 的 "adding_user_args"，它把后面的 token 留在 `OS.get_cmdline_user_args()` 一侧而不是当引擎选项解析。导出摘要逐字断 `command_line_params` 等于"我们写的 + 引擎生成的"，产品侧断 `PROBE_REQUEST channel=argv scene=<本场>`——证明它确实从包里的命令行读到了场景名。**因此十一场各导一个 APK**（`--probe=<scene>` 打进 `assets/_cl_`），而不是一个 APK 启动十一次。

### 运行验收的判据

与 macOS 同形：产品自己加载扩展并跑账，不在桌面工程里代跑。`am start` 对坏产品也返回成功，所以判据不看启动命令的退出码，而是三样同时成立——logcat（`-v threadtime -s godot:V Godot:V AndroidRuntime:E DEBUG:V tombstoned:V`，原始件另存 `-logcat.log`）里有 `PROBE_REQUEST channel=argv`、本场 `<MARKER> failures=0`、`PROBE_CLEANUP … failures=0` 三行**来自同一个 PID**；`/data/user/0/io.godotkotlin.preview/files/probe-result.json`（引擎的 `user://`，经 `adb root` 读）与期望 dict 逐格相等（`platform "Android"`、`arm64 true`、七格清理账本全 0、`callables_balanced true`）；无非预期引擎诊断。release 场用与 macOS release 同一张 `RELEASE_ERROR_LINES`（同为非 DEBUG 引擎）；实测不同就在 dev.py 里记一张 `ANDROID_RELEASE_ERROR_LINES` 并说明原因，不放宽计数、不扩白名单。

`check` 另跑一次游戏预览：GUI 那次用的是**不带 `--acceptance-exit`** 的 APK（`simulator_acceptance.gd` 只在该旗标或 `failures>0` 时退出，窗口要留着），判据是 `SIMULATOR_RESULT failures=0` + 新写的 `simulator-result.json` + 恰好两条 `is_editable_instance` 诊断 + **一张真实 framebuffer**（按 PNG 的 IHDR 宽高判定，不用字节数——2400×1080 的静止画面 PNG 只有 53 KB，用体积阈值会把真帧判成失败）+ 焦点窗口名指向 `io.godotkotlin.preview/com.godot.game.GodotAppLauncher`。首次进沉浸模式系统会弹"Viewing full screen / Got it"确认窗，脚本用 uiautomator dump 找到按钮坐标点掉后再拍干净帧，两张都留档（`-with-system-ui.png` 与 `-acceptance.png`）。焦点这条判据**在同一次验收里自带负例**：拍完判决帧、`am force-stop` 之后再抓一张，同一套 `screencap`/`dumpsys` 必须交回一张**被拒绝**的帧（实测 2026-11-04 焦点是 `com.google.android.apps.nexuslauncher/…NexusLauncherActivity`）。这一步不是装饰——"焦点指向产品"如果不会被反过来验一次，就无法证伪，一场拍到桌面的运行也能绿。判据因此是无条件的一条：判决帧的焦点必须含 `io.godotkotlin.preview`，停止后的帧必须不含。

### 实测数字（2026-11-04，`emulator-5554` / Android 16 API 36 / arm64-v8a / swiftshader_indirect）

- **22 场设备会话**（11 场探针 × 两个变体）全绿，加两个变体各一次游戏预览验收与各一次缺库负例：`logs/development/android-probes.json`（`android-check.json` 是只跑验收与负例的那一半）。
- 引擎诊断逐场行数与 macOS **同表**：debug `{defect 0, callable 2, object_list 6, signal_args 4, boundary 8, member 5, api 1, syntax 0, chain 0, arity 14, sourceless 2}` 合计 **42**，release `{defect 0, callable 0, object_list 0, signal_args 4, boundary 1, member 1, api 1, syntax 0, chain 0, arity 1, sourceless 2}` 合计 **10**；`logs/development/macos{-release,}-export.json` 的 `engine_error_lines` 逐格相同。这两列是本轮把扫描器从"锚在行首"改成"从标记截到换行"之后重量得到的（见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5septviginties 的纠错段）。
- APK：debug **38,682,970 B**（打包 `.so` 10,859,592 B，sha256 `f0b711b971ed4c3e…`）、release **31,465,339 B**（`.so` 5,229,952 B，`5332deb9f75fca0d…`），183 条工程资产在两变体折叠相同。
- 每场 `seconds`（`am start` → 设备写出 `probe-result.json`，不含安装）：debug 2.25–2.79 s，release 1.73–2.29 s；桌面产物同一方向（debug 1.2 s / release 1.04 s）。这是"含引擎启动与整场断言"的口径，不是感知启动时间。
- 帧：两变体各一张 2400×1080、约 53 KB 的真实 framebuffer，焦点各为 `Window{… io.godotkotlin.preview/com.godot.game.GodotAppLauncher}`。

负例两层都有：导出侧（manifest 指向不存在的库 → 退出 0、包里是一个 0 字节且名字被破坏过的文件、日志点名它）与设备侧（装上它，等 20 s，断引擎亲口说 `Can't open dynamic library: addons/godot-kotlin/<entry_dir>/libNOT_BUILT_kotlin_binding.so`、加载器解释这个占位文件 `dlopen failed`、扩展管理器报 `Error loading extension: 'res://addons/godot-kotlin/godot_kotlin.gdextension'`，并且**任何一条通过行都不许出现**、两个结果文件都不许存在）。注意"负例不是崩溃"：坏产品照样坐着打印，`am start` 成功；debug 的驱动到不了 `_ready`，release 的驱动会跑 `_ready` 并逐条失败（实测 8 条 `SIMULATOR_FAIL`），那是失败报告而不是判决，所以它不在禁止清单里，被禁止的是**通过**的行长与结果文件。

