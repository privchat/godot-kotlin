# Godot Kotlin 开发预览

Kotlin/Native + GDExtension，固定 Godot 4.8-beta2。当前是可执行的集成预览，不是已经与 C# 全面对等的发布版。整体任务和验收门槛见 [TODO.md](TODO.md)。

## 当前可执行流程

在本目录执行（macOS Apple Silicon，完整 Xcode、Python 3、JDK 17+）：

```sh
python3 dev.py build
python3 dev.py run
python3 dev.py preview
python3 dev.py check
python3 dev.py verify-failure
python3 dev.py verify-rebuild
python3 dev.py verify-editor
```

- `build`：源码生成、编译链接、成功后部署；校验库 SHA-256、脚本字节与集合、dSYM UUID。
- `run`：构建后在 headless Godot 运行普通双脚本 smoke 场景，无手写 loader 初始化。
- `preview`：打开可视双脚本示例；Start/Pause/Reset 按钮通过场景连接直接调用 Kotlin。
- `check`：类型化 API、所有权与示例场景，六次普通启动退出、十二个历史场景、三次编辑器起停，以及占位实例/Inspector/UndoRedo/存盘的编辑器内探针。
- `verify-failure`：临时制造未解析符号和 Vector2→String 类型错误，检查源码行号和已部署版本不变；finally 恢复源码并重建。请勿在另一个代理同时编辑 Player 时执行。
- `verify-rebuild`：临时把 pong 改为 pong-after-rebuild，验证新进程执行新代码，再恢复源码和部署版本。同样请避免并行编辑 Player。
- `verify-editor`：打开示例到 headless 编辑器，检查普通脚本不运行游戏逻辑、Inspector 创建导出行、UndoRedo、默认值与场景保存重开。它不代替 GUI 外观与鼠标交互验收。

命令执行时应关闭正在使用部署库的 Godot。检测到库被进程占用会拒绝部署。当前没有原生库热替换：每次运行是新 Godot 进程；编辑器保持打开的重编译流程尚未验收。

没有 JAVA_HOME 时命令会尝试本机 Homebrew 的 openjdk@17；其他安装位置请设置 JAVA_HOME。构建使用本机 Gradle/Kotlin 缓存，首次可能下载官方工具链。Godot 应放在 `tools/Godot.app`（引擎二进制不入库）。

## 脚本源码

编辑 `binding/src/scripts/kotlin` 中的 Kotlin 文件，部署后的 `test-project/scripts` 是副本，不要在副本修改业务代码。路径注册表由生成器产生，文件名不必等于类名；未编译路径加载失败，不回退到其他脚本。当前只支持该目录顶层文件。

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

把生成并部署的脚本挂在实际 Node2D 上。`Node`/`Node2D` 包装器是借用句柄，不延长节点寿命；每次 API 访问按实例 ID 检查存活及原生类型。通过 `getChild` / `getChild2D` 访问已有子节点；生成的 `godot.binding.asPlayer()` / `asEnemy()` 可借用对应的真实 Kotlin 实例，错误脚本类型返回 null。调用必须在引擎主线程。创建新引擎节点、命名路径访问和完整类型化 API 尚未实现。

导出属性支持 Long、Double、String、Boolean，默认值须为字面量。数值 range 是 Inspector 提示，不是业务校验器。INT→Double 仅接受 ±2^53 范围内的整数；拒绝 NaN、Infinity、FLOAT→INT、字符串数值解析及其他跨类型写入。Godot Node2D 的向量是固定快照的 float32 精度。

生成器目前是受限语法解析：单类、单行签名，支持声明的生命周期 override；不支持完整 Kotlin 声明语法、脚本继承、默认参数或泛型边界。不要把这些限制误认为 Kotlin 语言本身的限制。

源码信号可写为 `@Signal fun damaged(amount: Long)`，注解与函数放在同一声明行，函数体调用 `emitSignal(::damaged, amount)`。名称与参数从该函数签名生成，不再手写信号表。当前类型化发射支持一个 Long 参数；其他 arity/类型及 Kotlin 闭包连接仍待实现。

## 测试与诊断

日志与部署清单在 `logs/development`。测试要求退出码和结果标记同时成功，缺结果、超时、崩溃和非预期引擎错误都失败。h/j 等负例的预期错误逐条列在 dev.py 中，不能忽略全部 ERROR。

默认扩展自动拥有并注册一个资源 loader，在语言 finish 时移除和释放，deinitialize 幂等兜底。`GODOT_KOTLIN_MANUAL_LOADER=1` 仅供旧 ABI 探针自行注册/移除 loader；正常项目不设置它。

普通脚本在编辑器由 Godot 原生占位实例承载属性，不创建 Kotlin 游戏对象；按运行后才实例化 Kotlin。当前尚不支持 @Tool 工具脚本。测试专用的假继承 Script 资源也只在手动探针模式使用。

源码调试的现有支持：Godot 加载库内的断点、调用栈、部分基元值。需匹配 dSYM，并满足引擎允许调试 attach 的条件；对象字段展开尚有限制。详见 SPEC_V2 的 M2-F 记录。

Android/iOS 构建与真机验收分开记录。生成 ARM64 库不代表 APK/IPA 已能运行；设备、签名、导出和崩溃符号化都仍需验收。
