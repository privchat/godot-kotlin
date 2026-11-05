// P3-2a — a custom Resource written in Kotlin: C#'s `[GlobalClass] partial class Item : Resource`. It appears in the
// editor's type picker under its global name, is saved to and loaded from `.tres` like any resource, and can sit in a
// resource export of another script. `scene/base_probe.gd` creates, saves, reloads and assigns one.
package test.project

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.GlobalClass

@GlobalClass
class KotlinItem : Resource() {
    @Export var title: String = "item"
    @Export var power: Long = 1
    @Export var weight: Double = 0.5

    var describeCalls = 0L

    fun kotlin_describe(): String {
        describeCalls += 1L
        return "$title:$power"
    }

    fun kotlin_state(): String = "script=KotlinItem title=$title power=$power weight=$weight describes=$describeCalls"
}
