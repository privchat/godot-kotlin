// Matrix 1.15 (P5-146) — `Range._value_changed(new_value)`, called by the engine whenever the value really changes.
package test.project

import godot.api.HSlider

class RangeVirtuals : HSlider() {
    var changes = ""

    fun _value_changed(newValue: Double) {
        changes += "${newValue.toLong()};"
    }

    fun kotlin_state(): String = "script=RangeVirtuals changes=$changes"
}
