// M2-B 载荷：磁盘上的 `Player`，与 `KotlinScriptMethods.kt` 里手写的 `playerScriptClass` 一一对应。
//
// 这个文件仍然是**被加载、被读取的对象**，不是被编译的对象：`KotlinFormatLoader` 把它读成一个
// `KotlinScript` 资源，方法与属性表还是 binding 里手写的那一张（真正的 Kotlin 编译器接入在 M3）。
// 所以"磁盘上的类"和"表里的类"必须靠人对着看，下面这份镜像就是为了省掉这一步的对不齐。
//
// 对应关系（已验证于 logs/m2b-phase1i.log 与 logs/m2b-editor-probe.log）：
//   * 方法：`_ready`/`kotlin_ping`/`kotlin_bump`/`kotlin_state` → `ScriptMethod` 表
//   * 属性：`speed`/`lives` → `ScriptProperty` 表，`get_property_list()` 回给引擎的元数据是
//     `type=3(FLOAT) hint=1(RANGE) hint_string="0.0,20.0,0.1" usage=6` 与 `type=2(INT)`
//   * 初值必须跟 `ScriptObject.speed`/`.lives` 的字段初始化器一致，因为 `property_get_revert` 报的就是
//     这个默认值（`1.0`/`3`），而 `speed` 的 RANGE 边界也写进了 hint_string。
//
// `@Export` 是 spec 目标语法；binding 内部存的是 `Double`，因为 GDExtension 的 FLOAT 就是 64 位。
class Player {
    @Export var speed: Float = 1.0

    @Export var lives: int = 3

    var readyTag = "none"
    var bumps: int = 0

    fun _ready() {
        readyTag = "player-ready"
    }

    fun kotlin_ping(): String = "pong"

    fun kotlin_bump(amount: int): String {
        bumps += amount
        return "bumps=$bumps"
    }

    fun kotlin_state(): String = "speed=$speed lives=$lives tag=$readyTag bumps=$bumps"
}
