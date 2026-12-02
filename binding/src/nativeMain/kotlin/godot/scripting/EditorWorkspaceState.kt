package godot.scripting

/** Values that can be copied into an editor plugin's per-scene state and saved as Godot Variants. */
sealed interface EditorWorkspaceValue {
    data object Nil : EditorWorkspaceValue
    data class Flag(val value: Boolean) : EditorWorkspaceValue
    data class Integer(val value: Long) : EditorWorkspaceValue
    data class Decimal(val value: Double) : EditorWorkspaceValue
    data class Text(val value: String) : EditorWorkspaceValue
    data class Name(val value: StringName) : EditorWorkspaceValue
    data class Path(val value: NodePath) : EditorWorkspaceValue
    data class Point(val value: Vector2) : EditorWorkspaceValue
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
        is EditorWorkspaceValue.Point -> {
            val x = value.value.x.toFloat()
            val y = value.value.y.toFloat()
            if (!x.isFinite() || !y.isFinite()) return null
            EditorWorkspaceValue.Point(Vector2(x.toDouble(), y.toDouble()))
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
