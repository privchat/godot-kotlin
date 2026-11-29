package godot.scripting

/** Appends strings to an engine _import output Array when the callback succeeds. The editor owns the final list. */
class EditorImportOutput internal constructor(internal val initial: List<String>) {
    private val pending = ArrayList<String>()
    private var open = true
    private var valid = true

    fun add(value: String): Boolean {
        check(open) { "EditorImportOutput is only writable during its import callback" }
        if (value.isEmpty() || '\u0000' in value) {
            valid = false
            return false
        }
        pending.add(value)
        return true
    }

    internal fun finish(): List<String>? {
        open = false
        return if (valid) initial + pending else null
    }
}
