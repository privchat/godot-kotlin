@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * P5-25 — breaks in Godot's own debugger (the terminal debugger under `-d`, the editor's debugger panel through the
 * remote debugger), initiated by this language through the bound `EngineDebugger` API.
 *
 * GDScript stops by calling `ScriptDebugger::debug(language)` from its VM; a GDExtension language reaches the same
 * call through `EngineDebugger.script_debug(language, can_continue, is_error_breakpoint)`, and reads the same state
 * through `is_breakpoint(line, source)`, `get/set_lines_left` and `get/set_depth`. What a Kotlin body does *not* have
 * is a per-line hook — it is native code — so the unit of execution this language can stop at is a **method entry**:
 *  * a breakpoint on a Kotlin method's declaration line (`fun …`) stops when the engine calls that method, with the
 *    frame, its arguments and the script's members readable through the `_debug_get_stack_level_*` answers;
 *  * "step"/"next"/"out" count method entries the way GDScript counts lines: [enter] raises the depth on entry and
 *    [exit] lowers it (GDScript's `enter_function`/`exit_function`), and each entry is one "line" for the
 *    `lines_left` countdown (`gdscript_vm.cpp`, OPCODE_LINE), so "step" stops at the next Kotlin method the engine
 *    calls, at any depth, and "next" at the next one at the same depth or shallower.
 * A breakpoint on any other line of a Kotlin body is never hit — the honest limit, named in the matrix.
 */
internal object ScriptBreaks {
    private var checked = false
    private var active = false

    /** The reason `_debug_get_error` answers while a break is in progress, as GDScript's `debug_break` sets it. */
    var reason: String? = null
        private set
    var breaks = 0L
        private set
    var stepStops = 0L
        private set

    private fun singleton(): GDExtensionObjectPtr? = Gd.globalGetSingleton?.invoke(cachedStringName("EngineDebugger").address)

    private fun MemScope.call(name: String, hash: Long, vararg args: CValue): VariantSlot? {
        val receiver = singleton() ?: return null
        val bind = Gd.getMethodBind?.invoke(cachedStringName("EngineDebugger").address, cachedStringName(name).address, hash)
            ?: return null
        val slots = args.map { it.build(this) ?: return null }
        val argv = allocArray<GDExtensionConstVariantPtrVar>(maxOf(slots.size, 1))
        slots.forEachIndexed { index, slot -> argv[index] = slot.pointer }
        val result = VariantSlot.raw(this)
        val callError = alloc<GDExtensionCallError>()
        requireNotNull(Gd.methodBindCall).invoke(bind, receiver, argv, slots.size.toLong(), result.pointer, callError.ptr)
        result.markConstructed()
        slots.forEach { it.destroy() }
        if (callError.error != GDEXTENSION_CALL_OK) {
            result.destroy()
            return null
        }
        return result
    }

    private fun answer(name: String, hash: Long, vararg args: CValue): String? = memScoped {
        val slot = call(name, hash, *args) ?: return null
        val text = variantText(slot.pointer)
        slot.destroy()
        text
    }

    /** `EngineDebugger.is_active()` — fixed for the life of the process (`-d`, or launched by the editor). */
    fun isActive(): Boolean {
        if (!checked) {
            active = answer("is_active", 2240911060L) == "true"
            checked = true
        }
        return active
    }

    private fun linesLeft(): Long = answer("get_lines_left", 3905245786L)?.toLongOrNull() ?: 0L
    private fun depth(): Long = answer("get_depth", 3905245786L)?.toLongOrNull() ?: 0L
    private fun setLinesLeft(lines: Long) { answer("set_lines_left", 1286410249L, CValue.Number(lines)) }
    private fun setDepth(depth: Long) { answer("set_depth", 1286410249L, CValue.Number(depth)) }

    /** Method entry, after the frame is on [ScriptDebugStack] and before the body runs. */
    fun enter(method: ScriptMethod) {
        if (!isActive()) return
        // `enter_function`: a step in progress counts depth across calls.
        if (linesLeft() > 0 && depth() >= 0) setDepth(depth() + 1)
        // One "line" per entry: the countdown a step/next/out set, then the breakpoint table.
        var stop = false
        var stepped = false
        val left = linesLeft()
        if (left > 0) {
            if (depth() <= 0) setLinesLeft(left - 1)
            if (linesLeft() <= 0) {
                stop = true
                stepped = true
            }
        }
        val breakpoint = answer("is_breakpoint", 921227809L, CValue.Number(method.line.toLong()), CValue.Name(method.sourcePath)) == "true"
        if (breakpoint) stop = true
        if (!stop) return
        val language = KotlinLanguage.objectPtr ?: return
        if (stepped && !breakpoint) stepStops++ else breaks++
        withBindingLock { reason = "Breakpoint" }
        try {
            answer("script_debug", 2442343672L, CValue.Instance(NodeAccess.idOf(language)), CValue.Flag(true), CValue.Flag(false))
        } finally {
            withBindingLock { reason = null }
        }
    }

    /** Method exit, on every path (`exit_function`). */
    fun exit() {
        if (!isActive()) return
        if (linesLeft() > 0 && depth() >= 0) setDepth(depth() - 1)
    }
}
