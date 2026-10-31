// M2-B 前置实测（spec §8 6.4）的磁盘侧载荷。
//
// 这一版只是**被加载的对象**：`phase1f.gd` 用一个 GDScript 版 ResourceFormatLoader 把它读成一个
// Script 资源。真正的 Kotlin 编译器接入在下一批（spike 4）——届时这个文件的内容才需要被解析。
//
// 名字和 `KotlinScriptMethods.kt` 里手写的 `playerScriptClass` 表对应，便于对照"磁盘上的类"
// 与"表里的类"是不是同一个东西。
class Player {
    var readyTag = "none"
}
