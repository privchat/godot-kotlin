package test.project

import godot.api.EditorProperty
import godot.api.SpinBox
import godot.api.asSpinBox
import godot.api.getIndexed
import godot.scripting.Godot
import godot.scripting.NodePath
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinAuthoredInspectorRow : EditorProperty() {
    private var widget: SpinBox? = null

    fun kotlin_state(): String = "script=KotlinAuthoredInspectorRow"

    override fun _ready() {
        val spin = Godot.instantiate("SpinBox").asSpinBox()
        widget = spin
        spin.name = "AuthoredValue"
        spin.minValue = 0.0
        spin.maxValue = 100.0
        spin.step = 1.0
        spin.editable = !isReadOnly()
        addChild(spin)
        addFocusable(spin)
        Godot.connectArgs(spin, "value_changed", this) { args ->
            if (isReadOnly()) _update_property() else emitChanged(getEditedProperty(), args.double(0).toLong())
        }
        _update_property()
    }

    fun _update_property() {
        val spin = widget ?: return
        val target = getEditedObject(this) ?: return
        try {
            val value = target.getIndexed(NodePath(getEditedProperty().text)) as? Long ?: return
            spin.setValueNoSignal(value.toDouble())
        } finally {
            if (target is RefCounted) target.release()
        }
    }

    fun _set_read_only(readOnly: Boolean) {
        widget?.editable = !readOnly
    }
}
