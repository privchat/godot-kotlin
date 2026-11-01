// M2-A/#17 载荷：磁盘上的 `Player`。**同一份文件有两个消费者**（构建接线见 binding/build.gradle.kts）：
//   1. **Kotlin/Native 编译器**——本批把 `binding/src/scripts/kotlin` 加进 `nativeMain` 的 srcDir（改之前 binding 的
//      srcDirs 只有默认的 src/* 与 cinterop 头目录，已用 `kotlin.sourceSets` 的 dump 核实：这个目录**过去不参与
//      编译**，dylib 里的 `Player` 行为来自 `KotlinScriptMethods.kt` 手写的 `PlayerObject` 替身）。加编译是
//      §8 6.8 判据③"生成代码实际调用用户类"的前提：没被编译过的类调不到。
//   2. **生成器** `binding/script-tables.gradle.kts`——把同一份文本读成引擎可见的方法/属性表。
//
// `:deployScriptSources` 把这份文件拷贝到 `test-project/scripts/`，即 `res://scripts/`——`KotlinFormatLoader`
// 从磁盘读到的就是这同一份字节（供引擎显示/断点）。拷贝是构建产物，不是第二源集；同一个任务还会删掉源目录
// 里已不存在的 `.kt`（只删 `.kt`，`scripts/` 里的 `.gd`/`.uid` 不动），所以 rename/delete 不会留下陈旧拷贝
// （spec §8 6.8 clause ①）。三视图一致性由 `test-project/verify-script-registry.sh` 逐步核对：生成的路径
// 注册表、引擎实际解析到的类、`res://scripts/` 磁盘文件表必须完全相同。
//
// 语法子集（越界写法一律构建失败，不静默漏掉）：@Export 只允许 Long/Double；方法参数与返回值限
// Long/Double/Boolean/String；不用 `override`（引擎按名字进表找，见 spike 3）；一行一条声明；签名不跨行。
// 信号**不在生成器里**（"signal 不是类，不要这样定义"）：`kotlin_damaged` 暂时还由
// `KotlinScriptMethods.kt` 的 `handDeclaredSignals` 声明，等 M2-C 的 Signal/Callable 通道定型。
//
// 对应关系（已验证于 logs/m2b-phase1i.log、logs/m2b-editor-probe.log、logs/m2bj-phase1j.log）：
//   * 方法：8 条 → `ScriptMethod` 表。`_ready`/`_enter_tree`/`_exit_tree` 是引擎按 `GDVIRTUAL0` 的名字自己
//     进表找的三个（node.h:435-437）；`_get_property_warning`/`_is_read_only` 是 Inspector 调的两个
//     （editor_inspector.cpp:315/:1003/:4470），arity 抄引擎那一侧的声明，所以 0 参那次调用回 TOO_FEW。
//     `_get_property_warning` 的入参声明成 `String`：引擎侧来的是 STRING_NAME、驱动侧来的是 STRING，
//     脚本没有 StringName 可写，所以生成表用 `stringArg`（两种都收）读它。
//   * 属性：`speed`/`lives` → `ScriptProperty` 表，引擎侧读到的元数据是
//     `type=3(FLOAT) hint=1(RANGE) hint_string="0.0,20.0,0.1" usage=6` 与 `type=2(INT)`；`usage` 与 hint
//     由生成器给，`range` 文本来自下面这一行。
//   * `kotlin_state()` 是**验收驱动读的那张字符串**：`node.call("kotlin_state")` 走派发通道、
//     `script.instance_state(id)` 走注册表通道，phase1e 的 S3-c 要求两者逐字节相同（两条通道都调到
//     `ScriptObject.snapshot()`，生成表把它接到这里），所以键名与格式是契约，不是风格。
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

class Player : GodotScript() {
    @Export(range = "0.0,20.0,0.1") var speed: Double = 1.0

    @Export var lives: Long = 3

    var readyTag = "none"
    var bumps = 0L
    var readyCount = 0
    var enterCount = 0
    var exitCount = 0
    var warningAsks = 0
    var lastWarning = "none"

    fun _ready() {
        readyCount++
        readyTag = "player-ready"
    }

    fun _enter_tree() {
        enterCount++
    }

    fun _exit_tree() {
        exitCount++
    }

    fun kotlin_ping(): String = "pong"

    fun kotlin_bump(amount: Long): String {
        bumps += amount
        return "bumps=$bumps"
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName ready=$readyCount bumps=$bumps tag=$readyTag " +
            "enter=$enterCount exit=$exitCount warns=$warningAsks last_warn=$lastWarning " +
            "speed=$speed lives=$lives"
    }

    fun _get_property_warning(property: String): String {
        warningAsks++
        lastWarning = property
        return if (property == "lives") "kotlin: lives is managed by the script" else ""
    }

    fun _is_read_only(): Boolean = false
}
