package godot.scripting

import godot.binding.MathKind
import godot.binding.mathComponents
import godot.binding.mathValue

/** Values that can be copied into an editor plugin's per-scene state and saved as Godot Variants. */
sealed interface EditorWorkspaceValue {
    data object Nil : EditorWorkspaceValue
    data class Flag(val value: Boolean) : EditorWorkspaceValue
    data class Integer(val value: Long) : EditorWorkspaceValue
    data class Decimal(val value: Double) : EditorWorkspaceValue
    data class Text(val value: String) : EditorWorkspaceValue
    data class Name(val value: StringName) : EditorWorkspaceValue
    data class Path(val value: NodePath) : EditorWorkspaceValue
    sealed interface Math : EditorWorkspaceValue {
        val value: Any
    }

    data class Rect2(override val value: godot.scripting.Rect2) : Math
    data class Vector4(override val value: godot.scripting.Vector4) : Math
    data class Vector4i(override val value: godot.scripting.Vector4i) : Math
    data class Quaternion(override val value: godot.scripting.Quaternion) : Math
    data class Plane(override val value: godot.scripting.Plane) : Math
    data class AABB(override val value: godot.scripting.AABB) : Math
    data class Transform2D(override val value: godot.scripting.Transform2D) : Math
    data class Basis(override val value: godot.scripting.Basis) : Math
    data class Transform3D(override val value: godot.scripting.Transform3D) : Math
    data class Projection(override val value: godot.scripting.Projection) : Math
    data class Point(override val value: godot.scripting.Vector2) : Math
    data class Vector2i(override val value: godot.scripting.Vector2i) : Math
    data class Vector3(override val value: godot.scripting.Vector3) : Math
    data class Vector3i(override val value: godot.scripting.Vector3i) : Math
    data class Rect2i(override val value: godot.scripting.Rect2i) : Math
    data class Color(override val value: godot.scripting.Color) : Math
    data class Sequence(val values: List<EditorWorkspaceValue>) : EditorWorkspaceValue
    data class Table(val values: Map<StringName, EditorWorkspaceValue>) : EditorWorkspaceValue
}

/** Detached per-scene state for an editor plugin's `_get_state` and `_set_state` callbacks. */
class EditorWorkspaceState private constructor(val values: Map<StringName, EditorWorkspaceValue>) {
    operator fun get(key: StringName): EditorWorkspaceValue? = values[key]

    companion object {
        /**
         * Copy and check the complete tree before publishing a replacement state. A failed copy returns null.
         * Tables and sequences are bounded, with up to 1,024 values and at most six levels of nesting.
         */
        fun copyOf(values: Map<StringName, EditorWorkspaceValue>): EditorWorkspaceState? {
            val root = copyWorkspaceValue(EditorWorkspaceValue.Table(values), EditorWorkspaceBudget(), 0)
                as? EditorWorkspaceValue.Table ?: return null
            return EditorWorkspaceState(root.values)
        }

        fun empty(): EditorWorkspaceState = EditorWorkspaceState(emptyMap())
    }
}

internal const val MAX_WORKSPACE_STATE_WIDTH = 256

internal class EditorWorkspaceBudget {
    private var remaining = 1024

    fun take(depth: Int): Boolean = depth <= 6 && remaining-- > 0
}

internal fun validWorkspaceKey(name: StringName): Boolean =
    name.text.isNotEmpty() && name.text.length <= 256 && '\u0000' !in name.text

internal fun validWorkspaceText(value: String): Boolean =
    value.length <= 4096 && '\u0000' !in value

private fun copyWorkspaceValue(
    value: EditorWorkspaceValue, budget: EditorWorkspaceBudget, depth: Int,
): EditorWorkspaceValue? {
    if (!budget.take(depth)) return null
    return when (value) {
        EditorWorkspaceValue.Nil, is EditorWorkspaceValue.Flag, is EditorWorkspaceValue.Integer -> value
        is EditorWorkspaceValue.Decimal -> value.takeIf { it.value.isFinite() }
        is EditorWorkspaceValue.Text -> value.takeIf { validWorkspaceText(it.value) }
        is EditorWorkspaceValue.Name -> value.takeIf { validWorkspaceText(it.value.text) }
        is EditorWorkspaceValue.Path -> value.takeIf { validWorkspaceText(it.value.path) }
        is EditorWorkspaceValue.Math -> {
            val (kind, components) = mathComponents(value.value) ?: return null
            workspaceMathValue(kind, components)
        }
        is EditorWorkspaceValue.Sequence -> {
            if (value.values.size > MAX_WORKSPACE_STATE_WIDTH) return null
            EditorWorkspaceValue.Sequence(value.values.map { copyWorkspaceValue(it, budget, depth + 1) ?: return null })
        }
        is EditorWorkspaceValue.Table -> {
            if (value.values.size > MAX_WORKSPACE_STATE_WIDTH) return null
            val copied = LinkedHashMap<StringName, EditorWorkspaceValue>()
            for ((key, item) in value.values) {
                if (!validWorkspaceKey(key)) return null
                copied[key] = copyWorkspaceValue(item, budget, depth + 1) ?: return null
            }
            EditorWorkspaceValue.Table(copied)
        }
    }
}


/** Use the engine's Float32 widths while keeping integer math values exact. */
internal fun workspaceMathValue(kind: MathKind, components: DoubleArray): EditorWorkspaceValue.Math? {
    if (!kind.integer) {
        for (index in components.indices) {
            val narrowed = components[index].toFloat()
            if (!narrowed.isFinite()) return null
            components[index] = narrowed.toDouble()
        }
    }
    return when (val value = mathValue(kind, components)) {
        is Rect2 -> EditorWorkspaceValue.Rect2(value)
        is Vector4 -> EditorWorkspaceValue.Vector4(value)
        is Vector4i -> EditorWorkspaceValue.Vector4i(value)
        is Quaternion -> EditorWorkspaceValue.Quaternion(value)
        is Plane -> EditorWorkspaceValue.Plane(value)
        is AABB -> EditorWorkspaceValue.AABB(value)
        is Transform2D -> EditorWorkspaceValue.Transform2D(value)
        is Basis -> EditorWorkspaceValue.Basis(value)
        is Transform3D -> EditorWorkspaceValue.Transform3D(value)
        is Projection -> EditorWorkspaceValue.Projection(value)
        is Vector2 -> EditorWorkspaceValue.Point(value)
        is Vector2i -> EditorWorkspaceValue.Vector2i(value)
        is Vector3 -> EditorWorkspaceValue.Vector3(value)
        is Vector3i -> EditorWorkspaceValue.Vector3i(value)
        is Rect2i -> EditorWorkspaceValue.Rect2i(value)
        is Color -> EditorWorkspaceValue.Color(value)
        else -> null
    }
}
