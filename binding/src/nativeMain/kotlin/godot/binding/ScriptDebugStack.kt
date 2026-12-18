@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.api.VariantType
import godot.gdext.*
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.EmptyCallable
import godot.scripting.FileDictionarySnapshot
import godot.scripting.PackedArray
import godot.scripting.RID
import godot.scripting.NodePath
import godot.scripting.PackedArrayKey
import godot.scripting.StringName
import godot.scripting.float32KeyBits
import kotlinx.cinterop.*
import platform.posix.*

/**
 * B7b — the Kotlin half of Godot's script debugger: what this language can answer about a running call.
 *
 * **What is reachable, and what is not.** Every debug hook 4.8 gives an extension language is a *question about
 * the current stack* — `_debug_get_current_stack_info`, `_debug_get_stack_level_{count,line,function,source,
 * locals,members,instance}`, `_debug_get_globals`, `_debug_parse_stack_level_expression`
 * ([core/object/script_language_extension.h:590-684](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L590)).
 * The **stop** half is not in that list at all: a breakpoint only halts because the *language* notices the line and
 * calls `ScriptDebugger::debug()` itself (GDScript does it in
 * [modules/gdscript/gdscript_vm.cpp:3908-3936](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L3908)),
 * and both `ScriptDebugger` and `EngineDebugger` are plain C++ classes, not `Object`s
 * ([core/debugger/script_debugger.h:44](file:///Users/brian/projects/MMORPG/godot/core/debugger/script_debugger.h#L44),
 * [core/debugger/engine_debugger.h:43](file:///Users/brian/projects/MMORPG/godot/core/debugger/engine_debugger.h#L43)),
 * so no GDExtension proc and no `ClassDB` method reaches them. `gdextension_interface.json` has zero debug
 * entries. A `.kt` line breakpoint therefore can never hit, and this file is the honest substitute: truthful
 * frames, which land in every engine error line, in the crash handlers, and in the editor's Errors panel.
 *
 * **Who reads it.** `ScriptBacktrace(ScriptLanguage*, bool)` calls `_debug_get_current_stack_info` once, then
 * `_debug_get_globals`, then `_debug_get_stack_level_locals` and `_members` per frame
 * ([core/object/script_backtrace.cpp:76-113](file:///Users/brian/projects/MMORPG/godot/core/object/script_backtrace.cpp#L76)).
 * That constructor runs on every engine error print
 * ([core/error/error_macros.cpp:126](file:///Users/brian/projects/MMORPG/godot/core/error/error_macros.cpp#L126) →
 * [core/io/logger.cpp:71-75](file:///Users/brian/projects/MMORPG/godot/core/io/logger.cpp#L71)), in the crash
 * handlers, and from script through `Engine.capture_script_backtraces(include_variables)`. Level 0 is the
 * **innermost** frame — GDScript walks `_call_stack` from the top
 * ([modules/gdscript/gdscript.cpp:2884-2893](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L2884))
 * and `format()` prints "most recent call first"
 * ([core/object/script_backtrace.cpp:187](file:///Users/brian/projects/MMORPG/godot/core/object/script_backtrace.cpp#L187)).
 *
 * C# in 4.8 answers only the frame triple and leaves locals/members/globals/expression as empty stubs
 * ([modules/mono/csharp_script.h:595-607](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.h#L595)),
 * so this file is ahead of the parity baseline on the variables and behind it on nothing.
 */

/**
 * One engine→Kotlin call currently running on *this* thread.
 *
 * [arguments] and [supplied] are the caller's own argument array and its length, borrowed for exactly as long as
 * the frame is on the stack: [godot.binding.siCall] pops in a `finally`, so the array is alive for every read a
 * debugger can make, and no read can outlive it. That is the same borrow contract
 * [godot.binding.ScriptCallFrame]'s `borrowIds` relies on, and it is why a local costs nothing to report — the
 * alternative, copying every argument Variant on every script call, would tax the 50k-call dispatch benchmark
 * for information only a stopped debugger ever asks for.
 */
internal class ScriptStackFrame(
    val method: ScriptMethod,
    val state: ScriptObject,
    val scriptClass: ScriptClass,
    private val arguments: CPointer<GDExtensionConstVariantPtrVar>?,
    private val supplied: Int,
    val accessorInvocation: Boolean = false,
    val propertyGetter: ScriptProperty? = null,
    val storedCallbackInvocation: Boolean = false,
    // Authored setter/callback parameters do not borrow an engine Variant slot.
    private val authoredArguments: List<Pair<String, Any?>> = emptyList(),
    private val snapshotObjectLocals: Boolean = false,
    private val engineCall: ScriptCallFrame? = null,
) {
    /** The `res://` path the editor loads to show this frame — `ResourceLoader::load(file)` in the frame click. */
    val source: String get() = method.sourcePath
    val function: String get() = method.name
    /**
     * Matrix 5.1/5.2 (P5-111) — the line this frame is executing: the declaration line on entry, then each statement
     * line the body's hooks report ([ScriptBreaks.line]). What `_debug_get_stack_level_line` answers.
     */
    var currentLine: Int = method.line
    val line: Int get() = currentLine

    /**
     * Matrix 5.4 (P5-112) — the body's locals in scope at [currentLine], name/value as the last hook passed them
     * (`val`/`var` declarations already completed in the enclosing blocks). Shown after the parameters.
     */
    var bodyLocals: List<Pair<String, Any?>> = emptyList()
        set(locals) {
            field = if (snapshotObjectLocals) locals.map { (name, value) ->
                name to snapshotObjectCallbackLocal(value)
            } else locals
        }
    var maskedLocalNames: Set<String> = emptySet()

    var authoredProfile: ScriptProfiler.Sample? = null

    var continuationLinesBlocked: Boolean = false
    var continuationIdentity: DebugContinuationFrameIdentity? = null
        private set

    fun getOrCreateContinuationIdentity(): DebugContinuationFrameIdentity {
        continuationIdentity?.let { return it }
        // Detached callbacks can only prove the old invocation has left the main-thread stack.
        val scriptIdentity = if (godot.api.Thread.isMainThread()) state.scriptUser?.referenceIdentity else null
        return DebugContinuationFrameIdentity(scriptIdentity).also { continuationIdentity = it }
    }

    /**
     * The parameters this call actually supplied, in declaration order, as aligned name/value pairs.
     *
     * Bounded by [supplied] rather than by the declaration's width because a defaulted parameter the caller
     * omitted has **no** Variant behind it: reading `arguments[i]` past the count would be reading unowned
     * memory, which is the same bound every typed reader in [ScriptCallFrame] applies. A parameter whose Variant
     * cannot be read still keeps its name, answered as NIL, because the engine asserts that the two lists it
     * receives are the same length (see [fillVariableDictionary]).
     */
    private var authoredRest: Any? = null
    private var pendingRest: CValue? = null

    fun bindEngineRest(receiver: Any?, value: Any?) {
        if (engineCall == null || authoredRest != null || method.debugRest == null ||
            receiver !== state.scriptUser || value == null) return
        authoredRest = value
        pendingRest = null
    }

    private fun defaultArgument(index: Int): CValue? {
        if (engineCall == null || index < supplied) return null
        return method.defaults.getOrNull(index - method.requiredCount)?.let { CValue.Prop(it) }
    }

    private fun engineRest(): CValue? {
        val call = engineCall ?: return null
        val rest = method.debugRest ?: return null
        authoredRest?.let { return snapshotDebugArray(it) }
        pendingRest?.let { return it }
        val count = (call.argumentCount - method.argumentCount).coerceAtLeast(0L)
        val elementSize = rest.containerType?.let { type ->
            { index: Int -> call.debugCollectionSize(method.argumentCount + index, type) }
        }
        return snapshotDebugRest(count, elementSize) { index -> rest.read(call, method.argumentCount + index) }
            .also { pendingRest = it }
    }

    private fun isEngineArgumentShadowed(name: String): Boolean =
        name in maskedLocalNames || bodyLocals.any { it.first == name }

    private fun additionalEngineArguments(): List<Pair<String, CValue>> = buildList {
        for (index in supplied until method.argumentCount) {
            val name = method.arguments[index].name
            if (!isEngineArgumentShadowed(name)) defaultArgument(index)?.let { add(name to it) }
        }
        val rest = method.debugRest
        if (rest != null && !isEngineArgumentShadowed(rest.name)) engineRest()?.let { add(rest.name to it) }
    }

    private fun suppliedArgument(index: Int, argument: ScriptArg): CValue {
        val call = engineCall
        val read = argument.debugRead
        if (call != null && read != null) return read(call, index) ?: CValue.Nil
        val slot = arguments?.get(index.toLong())
        return if (slot == null) CValue.Nil else CValue.Copy(slot)
    }

    fun locals(): List<Pair<String, CValue>> =
        method.arguments.take(supplied).mapIndexedNotNull { index, argument ->
            if (isEngineArgumentShadowed(argument.name)) return@mapIndexedNotNull null
            argument.name to suppliedArgument(index, argument)
        } + additionalEngineArguments() + authoredArguments.mapNotNull { (name, value) ->
            if (name in maskedLocalNames || bodyLocals.any { it.first == name }) null else name to debugValue(value)
        } + bodyLocals.map { (name, value) -> name to debugValue(value) }

    /**
     * P5-301R — a debugger value read runs the author's accessor, so it mounts the *selected frame's* own owner and
     * restores the previous context. The stop happens before [siCall] mounts the owner, and a nested stop must charge
     * the inner instance rather than whichever owner is ambient, so a reference counted read inside the getter takes
     * its lease for this frame's instance. The read is reached from a bare C callback
     * ([godot.binding.gdVirtualDebugStackMembers] / [godot.binding.gdVirtualDebugParseExpression]), where an escaping
     * exception ends the process, so a throwing accessor is contained and answered as an error value instead.
     */
    private fun debugRead(read: () -> PropValue?): PropValue? =
        ScriptDebugStack.inspect {
            ScriptOwner.withOwner(state.scriptUser) {
                try {
                    read()
                } catch (failure: Throwable) {
                    ScriptDebugStack.count("member_read_error")
                    DynamicDebugValue("<${failure::class.simpleName ?: "error"}>")
                }
            }
        }

    /**
     * The instance's `@Export` values, read through the property channel's own readers, then its plain public
     * scalar fields (matrix 5.5) through the generated read-only readers.
     */
    private fun debugProperty(property: ScriptProperty, enumerate: Boolean = false): PropValue? =
        if (isDebugGetterActive(state, property)) DynamicDebugValue(ACTIVE_ENGINE_GETTER)
        // A remote member listing is implicit. Only an explicit watch may invoke user code.
        else if (enumerate && property.customGetter) DynamicDebugValue("<computed property>")
        else debugRead { property.read(state) }

    fun members(): List<Pair<String, CValue>> =
        scriptClass.properties.map { property ->
            property.name to (debugProperty(property, enumerate = true)?.let { CValue.Prop(it) } ?: CValue.Nil)
        } + scriptClass.debugFields.map { field ->
            val value = if (field.computed) DynamicDebugValue("<computed property>") else debugRead { field.read(state) }
            field.name to (value?.let { CValue.Prop(it) } ?: CValue.Nil)
        }

    /**
     * Matrix 5.4 (P5-113) — a composite expression (`times * 2 + hits`, `note.to_upper()`, `path.size()`), evaluated
     * by the engine's `Expression` class — the evaluator GDScript's own debugger front ends use — with this frame's
     * locals and the script's members as its inputs and the script's object as its base instance. `const_calls_only`
     * is set, so evaluating an expression in a stopped frame cannot change the program's state. Null when it does not
     * parse or fails to execute; the debugger then answers nothing, as for an unknown name.
     */
    private fun evaluate(expression: String): String? = memScoped {
        val construct = Gd.constructObject3 ?: return null
        val call = Gd.variantCall ?: return null
        val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return null
        val pointer = construct.invoke(cachedStringName("Expression").address) ?: return null
        val evaluator = VariantSlot.uninitialized(this)
        // constructObject3 owns a construction reference. The Object Variant holds a separate reference.
        alloc<COpaquePointerVar>().also { it.value = pointer }.let { holder -> toVariant.invoke(evaluator.pointer, holder.ptr) }
        try {
            val localInputs = locals().distinctBy { it.first }
            val localNames = localInputs.mapTo(HashSet()) { it.first }
            val members = (scriptClass.properties.map { it.name } + scriptClass.debugFields.map { it.name })
                .distinct().filterNot { it in localNames || it in maskedLocalNames }
            val names = localInputs.map { it.first } + members
            fun invoke(method: String, args: List<CValue>): VariantSlot? {
                val slots = ArrayList<VariantSlot>(args.size)
                try {
                    for (argument in args) slots.add(argument.build(this) ?: return null)
                    val argv = allocArray<GDExtensionConstVariantPtrVar>(maxOf(slots.size, 1))
                    slots.forEachIndexed { index, slot -> argv[index] = slot.pointer }
                    val result = VariantSlot.uninitialized(this)
                    val error = alloc<GDExtensionCallError>()
                    error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
                    call.invoke(evaluator.pointer, cachedStringName(method).address, argv, slots.size.toLong(), result.pointer, error.ptr)
                    if (error.error != GDEXTENSION_CALL_OK) {
                        result.destroy()
                        return null
                    }
                    return result
                } finally {
                    slots.forEach { it.destroy() }
                }
            }
            // Parse the whole path before reading a getter. Only simple safe selectors
            // are lowered, so quoted text and normal Expression operators stay untouched.
            val chain = if ("?." in expression && "?." in debuggerExpressionCode(expression)) {
                safeWatchPath(expression, localInputs) ?: return null
            } else null
            val receiver = chain?.root ?: expression
            // A malformed later selector must not cause an earlier getter to run.
            fun parseStep(step: WatchStep): Boolean {
                val status = invoke("parse", listOf(CValue.Text("\$0." + step.selector))) ?: return false
                return try { variantReadInt(status.pointer) == 0L } finally { status.destroy() }
            }
            if (chain != null && !chain.steps.all(::parseStep)) return null
            if (chain != null && receiver !in names && receiver !in listOf("self", "null") &&
                !debuggerExpressionPositions.matches(receiver)) return null
            val parsed = invoke("parse", listOf(CValue.Text(receiver), CValue.Items(names.map { CValue.Text(it) }))) ?: return null
            val parseError = variantReadInt(parsed.pointer)
            parsed.destroy()
            if (parseError != 0L) return null
            // Expression owns parsing and evaluation. Keep the original slot order for $n and
            // materialize only possible identifiers or positional slots, once per member.
            val code = debuggerExpressionCode(receiver)
            val positions = debuggerExpressionPositions.findAll(code).map { it.groupValues[1].toIntOrNull() }.toSet()
            // Godot's Expression evaluates both operands, including for AND and OR. A known
            // out-of-range input cannot succeed, so refuse it before reading any named getters.
            if (positions.any { it != null && it >= names.size }) return null
            val continuations = HashMap<String, Boolean>()
            fun isUnicodeContinuation(character: String): Boolean = continuations.getOrPut(character) {
                // Prefix a valid start character so Godot tests the adjacent code point as XID_Continue.
                val probe = CValue.Text("A$character").build(this) ?: return@getOrPut true
                try {
                    val result = callNoArgs(this, probe.pointer, "is_valid_unicode_identifier") ?: return@getOrPut true
                    try { variantReadBoolean(result.pointer) ?: true } finally { result.destroy() }
                } finally {
                    probe.destroy()
                }
            }
            fun references(name: String, position: Int): Boolean =
                position in positions || null in positions || code.mayReferenceDebuggerName(name, ::isUnicodeContinuation)
            val localValues = localInputs.mapIndexed { position, (name, value) ->
                if (!references(name, position)) CValue.Nil
                else {
                    // A snapshot with an unavailable part is not a trustworthy Expression operand.
                    // Refuse it before evaluating any member getters.
                    if (value.hasDebuggerPlaceholder()) return null
                    value
                }
            }
            val inputs = localValues + members.mapIndexed { index, name ->
                if (references(name, localInputs.size + index))
                    memberValue(name)?.let { CValue.Prop(it) } ?: CValue.Nil
                else CValue.Nil
            }
            fun execute(arguments: List<CValue>): VariantSlot? {
                val value = ScriptDebugStack.inspect(expression = true) {
                    invoke("execute", listOf(CValue.Items(arguments), CValue.Instance(state.instanceId),
                        CValue.Flag(false), CValue.Flag(true)))
                } ?: return null
                val failed = invoke("has_execute_failed", emptyList())
                val didFail = failed?.let { variantReadInt(it.pointer) != 0L } ?: true
                failed?.destroy()
                if (!didFail) return value
                value.destroy()
                return null
            }
            var current = execute(inputs) ?: return null
            try {
                if (chain != null) {
                    for (step in chain.steps) {
                        val type = variantTypeOf(current.pointer)
                        if (type == GDEXTENSION_VARIANT_TYPE_NIL ||
                            (type == GDEXTENSION_VARIANT_TYPE_OBJECT &&
                                Gd.variantGetObjectInstanceId?.invoke(current.pointer)?.toLong() == 0L)
                        ) return "<null>"
                        if (step.stringOnly && type != GDEXTENSION_VARIANT_TYPE_STRING) return null
                        if (!parseStep(step)) return null
                        val arguments = listOf(CValue.Copy(current.pointer)) + step.locals.map { localInputs[it].second }
                        val next = execute(arguments) ?: return null
                        current.destroy()
                        current = next
                    }
                }
                variantText(current.pointer)
            } finally {
                current.destroy()
            }
        } finally {
            evaluator.destroy()
            RefCountBridge.release(pointer)
        }
    }

    private fun memberValue(name: String): PropValue? =
        scriptClass.properties.firstOrNull { it.name == name }?.let(::debugProperty)
            ?: scriptClass.debugFields.firstOrNull { it.name == name }?.let { field ->
                if (field.computed && ScriptDebugStack.hasActiveFieldGetter(state, name)) DynamicDebugValue(ACTIVE_ENGINE_GETTER)
                else debugRead { field.read(state) }
            }

    /**
     * Resolve bare parameters and properties directly. Composite watches use Godot's Expression semantics.
     * The consumer is the terminal debugger
     * ([core/debugger/local_debugger.cpp:222](file:///Users/brian/projects/MMORPG/godot/core/debugger/local_debugger.cpp#L222));
     * the remote path builds its own `Expression` out of the locals and members above instead
     * ([core/debugger/remote_debugger.cpp:598-612](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L598)).
     */
    fun expressionValue(expression: String): String? {
        val name = expression.trim()
        if (name.isEmpty()) return null
        if (name in maskedLocalNames)
            return bodyLocals.lastOrNull { it.first == name }?.let { debugText(it.second) }
        // Matrix 5.4 (P5-113) — anything but a bare name goes to the engine's own Expression evaluator.
        if (name.any { !it.isLetterOrDigit() && it != '_' }) return evaluate(name)
        bodyLocals.lastOrNull { it.first == name }?.let { (_, value) -> return debugText(value) }
        val localIndex = method.arguments.take(supplied).indexOfFirst { it.name == name }
        if (localIndex >= 0) return when (val value = suppliedArgument(localIndex, method.arguments[localIndex])) {
            is CValue.Copy -> variantText(value.source)
            else -> debugText(value)
        }
        authoredArguments.firstOrNull { it.first == name }?.let { (_, value) -> return debugText(value) }
        val effective = if (name == method.debugRest?.name) engineRest()
            else defaultArgument(method.arguments.indexOfFirst { it.name == name })
        if (effective != null) return memScoped {
            val slot = effective.build(this) ?: return@memScoped null
            try { variantText(slot.pointer) } finally { slot.destroy() }
        }
        val value = memberValue(name)
            ?: return if (method.arguments.none { it.name == name }) evaluate(name) else null
        return memScoped {
            val slot = VariantSlot.uninitialized(this)
            val written = value.writeInto(slot.pointer)
            val text = if (written) variantText(slot.pointer) else null
            if (written) slot.destroy()
            text
        }
    }
}

private fun CValue.hasDebuggerPlaceholder(): Boolean = when (this) {
    is CValue.Text -> isDebuggerPlaceholder
    is CValue.Items -> items.any { it.hasDebuggerPlaceholder() }
    is CValue.Entries -> entries.any { (_, value) -> value.hasDebuggerPlaceholder() }
    is CValue.FileDictionary -> entries.any { (key, value) ->
        key.hasDebuggerPlaceholder() || value.hasDebuggerPlaceholder()
    }
    else -> false
}

private val debuggerExpressionPositions = Regex("\\$([0-9]+)")

// An anchored path cannot match operators or literals embedded in another watch.
private val watchIdentifier = Regex("[a-zA-Z_][a-zA-Z_0-9]*")

private data class WatchStep(val selector: String, val locals: List<Int>, val stringOnly: Boolean)
private data class WatchPath(val root: String, val steps: List<WatchStep>)

// Only bounded string queries and slices take arguments. Never dispatch a method with
// arguments on an Object, resolve an implicit getter, or evaluate arbitrary argument code.
private val watchStringArity = mapOf(
    "substr" to 1..2, "left" to 1..1, "right" to 1..1,
    "find" to 1..2, "rfind" to 1..2, "findn" to 1..2, "rfindn" to 1..2,
    "begins_with" to 1..1, "ends_with" to 1..1, "contains" to 1..1,
)
private val watchInteger = Regex("-?[0-9]+")
private val watchQuoted = Regex("""(?:"[^"]*"|'[^']*')""")

// Evaluate before any getter. Floating values are permitted only inside an
// explicit int(...) conversion. Keep integer operations exact and bounded.
private class WatchIndex(private val text: String, private val locals: List<Pair<String, CValue>>) {
    private var cursor = 0
    private var terms = 0

    private fun peek(): Char? {
        while (text.getOrNull(cursor)?.isWhitespace() == true) cursor++
        return text.getOrNull(cursor)
    }

    fun read(): Long? {
        if (text.length > 256) return null
        val value = expression(0, 0) as? Long ?: return null
        return value.takeIf { peek() == null }
    }

    private fun checked(value: Long): Long? = value.takeIf { it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }

    private fun bounded(value: Double): Double? = value.takeIf {
        it.isFinite() && it >= Int.MIN_VALUE.toDouble() && it <= Int.MAX_VALUE.toDouble()
    }

    private fun expression(minimum: Int, depth: Int, mixed: Boolean = false): Number? {
        if (depth > 16 || ++terms > 64) return null
        val first = peek() ?: return null
        var value: Number = when (first) {
            '(' -> {
                cursor++
                val inner = expression(0, depth + 1, mixed) ?: return null
                if (peek() != ')') return null
                cursor++
                inner
            }
            '-' -> {
                cursor++
                val operand = expression(3, depth + 1, mixed) ?: return null
                if (operand is Double) -operand else checked(-operand.toLong()) ?: return null
            }
            else -> {
                val start = cursor
                if (first == '$') cursor++
                while (cursor < text.length && (text[cursor].isLetterOrDigit() || text[cursor] == '_')) cursor++
                val token = text.substring(start, cursor)
                val decimal = mixed && watchInteger.matches(token) && text.getOrNull(cursor) == '.'
                if (decimal) {
                    cursor++
                    val fraction = cursor
                    while (cursor < text.length && text[cursor] in '0'..'9') cursor++
                    if (cursor == fraction) return null
                }
                val raw: Number? = when {
                    token == "int" && peek() == '(' -> {
                        cursor++
                        val inner = expression(0, depth + 1, true) ?: return null
                        if (peek() != ')') return null
                        cursor++
                        inner.toLong()
                    }
                    decimal ->
                        text.substring(start, cursor).toDoubleOrNull()
                    watchInteger.matches(token) -> token.toLongOrNull()
                    else -> {
                        val index = when {
                            first == '$' -> token.drop(1).toIntOrNull() ?: return null
                            watchIdentifier.matches(token) -> locals.indexOfFirst { it.first == token }
                            else -> return null
                        }
                        when (val local = locals.getOrNull(index)?.second) {
                            is CValue.Number -> local.value
                            is CValue.Decimal -> local.value
                            is CValue.Copy -> when (variantTypeOf(local.source)) {
                                GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(local.source)
                                GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(local.source)
                                else -> null
                            }
                            else -> null
                        }
                    }
                }
                when (raw) {
                    is Double -> if (mixed) bounded(raw) ?: return null else return null
                    is Long -> checked(raw) ?: return null
                    else -> return null
                }
            }
        }
        while (true) {
            val op = peek()
            val precedence = when (op) {
                '+', '-' -> 1
                '*', '/', '%' -> 2
                else -> return value
            }
            if (precedence < minimum) return value
            cursor++
            val rhs = expression(precedence + 1, depth + 1, mixed) ?: return null
            if (value is Double || rhs is Double) {
                val a = value.toDouble()
                val b = rhs.toDouble()
                value = bounded(when (op) {
                    '+' -> a + b
                    '-' -> a - b
                    '*' -> a * b
                    '/' -> if (b == 0.0) return null else a / b
                    else -> return null
                }) ?: return null
            } else {
                val a = value.toLong()
                val b = rhs.toLong()
                value = checked(when (op) {
                    '+' -> a + b
                    '-' -> a - b
                    '*' -> a * b
                    '/' -> if (b == 0L) return null else a / b
                    '%' -> if (b == 0L) return null else a % b
                    else -> return null
                }) ?: return null
            }
        }
    }
}

// Validate every operand before resolving the receiver. Keep captured strings in
// positional slots: their contents must never become Expression source code.
private fun watchStringSum(
    masked: String, literal: String, locals: List<Pair<String, CValue>>, slots: MutableList<Int>,
): String? {
    if (masked.length != literal.length || masked.length > 256) return null
    val result = StringBuilder()
    var index = 0
    var depth = 0
    var operands = 0
    var needValue = true
    while (index < masked.length) {
        val ch = masked[index]
        if (ch.isWhitespace()) {
            index++
            continue
        }
        if (needValue && ch == '(') {
            if (++depth > 16) return null
            index++
            continue
        }
        if (!needValue) {
            when (ch) {
                ')' -> if (--depth < 0) return null
                '+' -> {
                    needValue = true
                    result.append('+')
                }
                else -> return null
            }
            index++
            continue
        }
        if (++operands > 16) return null
        val start = index
        if (ch == '\'' || ch == '"') {
            val closing = masked.indexOf(ch, start + 1)
            if (closing < 0) return null
            index = closing + 1
            result.append(literal.substring(start, index))
        } else {
            if (ch == '$') index++
            while (index < masked.length && (masked[index].isLetterOrDigit() || masked[index] == '_')) index++
            val name = masked.substring(start, index)
            val slot = when {
                debuggerExpressionPositions.matches(name) -> name.drop(1).toIntOrNull() ?: return null
                watchIdentifier.matches(name) -> locals.indexOfFirst { it.first == name }
                else -> return null
            }
            when (val local = locals.getOrNull(slot)?.second) {
                is CValue.Text -> if (local.isDebuggerPlaceholder) return null
                is CValue.Copy -> if (variantTypeOf(local.source) != GDEXTENSION_VARIANT_TYPE_STRING) return null
                else -> return null
            }
            slots.add(slot)
            result.append('$').append(slots.size)
        }
        needValue = false
    }
    // String addition is associative. Removing grouping keeps evaluation shallow.
    return result.toString().takeIf { !needValue && depth == 0 && operands > 0 }
}

private fun safeWatchPath(expression: String, locals: List<Pair<String, CValue>>): WatchPath? {
    val code = debuggerExpressionCode(expression)
    val parts = code.split("?.")
    if (parts.size !in 2..65) return null
    val root = parts.first().trim()
    if (!watchIdentifier.matches(root) && !debuggerExpressionPositions.matches(root)) return null
    var offset = parts.first().length
    val steps = parts.drop(1).map { raw ->
        val start = offset + 2
        offset = start + raw.length
        val part = raw.trim()
        if (watchIdentifier.matches(part.removeSuffix("()"))) return@map WatchStep(part, emptyList(), false)
        val method = part.substringBefore('(')
        val arity = watchStringArity[method] ?: return null
        if (!part.endsWith(')') || '(' !in part) return null
        val args = part.substringAfter('(').dropLast(1).split(',')
        if (args.size !in arity) return null
        var index = start + raw.indexOf('(') + 1
        val slots = mutableListOf<Int>()
        val values = args.mapIndexed { argument, masked ->
            val literal = expression.substring(index, index + masked.length).trim()
            index += masked.length + 1
            val token = masked.trim()
            // Check the complete argument contract before evaluating the receiver.
            // Expression.parse accepts mismatched types and a null root could hide them.
            val needle = argument == 0 && method != "substr" && method != "left" && method != "right"
            when {
                needle && watchQuoted.matches(token) -> literal
                needle -> watchStringSum(token, literal, locals, slots) ?: return null
                // Preserve Int.MIN_VALUE, whose positive magnitude cannot be an index.
                watchInteger.matches(token) -> (token.toIntOrNull() ?: return null).toString()
                else -> (WatchIndex(token, locals).read() ?: return null).toString()
            }
        }
        WatchStep(method + values.joinToString(",", "(", ")"), slots, true)
    }
    return WatchPath(root, steps)
}


// Godot's Expression accepts both quote styles and backslash escapes.
// Keep string delimiters so skipping lexical whitespace cannot join tokens across a literal.
// The native parser still owns keywords, identifiers and short-circuit semantics.
private fun debuggerExpressionCode(expression: String): String = buildString(expression.length) {
    var quote: Char? = null
    var escape = false
    for (character in expression) {
        if (quote == null) {
            if (character == '\'' || character == '"') {
                quote = character
            }
            append(character)
        } else {
            if (escape) escape = false
            else if (character == '\\') escape = true
            else if (character == quote) {
                quote = null
                append(character)
                continue
            }
            append(' ')
        }
    }
}

private fun String.isDebuggerNamePart(index: Int, isUnicodeContinuation: (String) -> Boolean): Boolean {
    val character = getOrNull(index) ?: return false
    if (character <= '\u007f') {
        return character in 'a'..'z' || character in 'A'..'Z' || character in '0'..'9' || character == '_'
    }
    val start = if (character.isLowSurrogate() && getOrNull(index - 1)?.isHighSurrogate() == true) index - 1 else index
    val width = if (this[start].isHighSurrogate() && getOrNull(start + 1)?.isLowSurrogate() == true) 2 else 1
    return isUnicodeContinuation(substring(start, start + width))
}

private fun String.mayReferenceDebuggerName(name: String, isUnicodeContinuation: (String) -> Boolean): Boolean {
    if (name.isEmpty()) return false
    var start = indexOf(name)
    while (start >= 0) {
        val end = start + name.length
        if (!isDebuggerNamePart(start - 1, isUnicodeContinuation) && !isDebuggerNamePart(end, isUnicodeContinuation)) {
            var previous = start - 1
            while (previous >= 0 && this[previous] <= ' ') previous--
            var next = end
            while (next < length && this[next] <= ' ') next++
            // A selector after '.' reads the explicit base. An identifier followed by '(' names a call.
            // Neither shape binds that identifier to a named Expression input.
            if (getOrNull(previous) != '.' && getOrNull(next) != '(') return true
        }
        start = indexOf(name, start + 1)
    }
    return false
}

/**
 * The per-thread frame stack.
 *
 * Per-thread because the engine asks on the thread whose stack it wants: `ScriptServer::capture_script_backtraces`
 * constructs one `ScriptBacktrace` per language on the calling thread
 * ([core/object/script_language.cpp:565-583](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L565)),
 * and a breakpoint stop services its own peer connection inside the blocking loop on the stopped thread
 * ([core/debugger/remote_debugger.cpp:396-444](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L396)).
 * A single shared stack would answer a worker thread's capture with the main thread's frames — and this project
 * already measured that `ResourceLoader.load_threaded_request` runs script loads on WorkerThreadPool threads
 * (see [BindingLock]), so that is a real shape, not a hypothetical one.
 *
 * The stack itself therefore needs **no** lock: `pthread_getspecific` is the isolation. Only [answers], which the
 * main thread reads through `probe_debug_state` while a worker may be writing it, goes through [BindingLock] —
 * and never around an engine call, per that lock's first rule.
 */
private val inspectableListClasses = setOf(
    ArrayList::class, OwnedList::class, emptyList<Any?>()::class, listOf(Unit)::class,
    arrayOf(Unit, Unit).asList()::class, arrayListOf(Unit).subList(0, 1)::class,
)
private val inspectableSetClasses = setOf(
    HashSet::class, LinkedHashSet::class, emptySet<Any?>()::class, setOf(Unit)::class,
)
internal fun isInspectableDebugSet(value: Set<*>): Boolean = value::class in inspectableSetClasses

private val inspectableProgressionClasses = setOf(
    IntRange::class, LongRange::class, IntProgression::class, LongProgression::class,
    CharRange::class, CharProgression::class,
    UIntRange::class, UIntProgression::class, ULongRange::class, ULongProgression::class,
)
private val inspectableFloatingRangeClasses = setOf(
    (0f..1f)::class, (0.0..1.0)::class,
    (0f..<1f)::class, (0.0..<1.0)::class,
)
private val inspectableMapClasses = setOf(
    HashMap::class, LinkedHashMap::class, OwnedMap::class,
    emptyMap<String, Any?>()::class, mapOf("" to Unit)::class,
)

internal fun isDebugRange(value: Any?): Boolean =
    value is IntProgression || value is LongProgression || value is CharProgression ||
        value is UIntProgression || value is ULongProgression ||
        value is ClosedFloatingPointRange<*> || value is OpenEndRange<*>

private fun boundedPackedDebugValue(value: PackedArray, depth: Int, budget: DebugCollectionBudget): CValue? {
    if (!budget.enter(depth, value.size) || !value.values.all { debugPackedItemFits(value.type, it, budget) }) return null
    return containerValue(value)
}

private const val DEBUG_TEXT_UNAVAILABLE = "<text unavailable>"
private const val DEBUG_TEXT_TOO_LARGE = "<text exceeds debug limit>"

private fun debugMutableText(value: CharSequence, budget: DebugCollectionBudget): CValue? {
    // Do not ask an author-defined CharSequence for its length, characters or formatter.
    if (value !is StringBuilder) return debugDisplayPlaceholder(DEBUG_TEXT_UNAVAILABLE)
    return captureDebugStringBuilder(value, budget) ?: debugDisplayPlaceholder(DEBUG_TEXT_UNAVAILABLE)
}

internal fun captureDebugStringBuilder(value: StringBuilder, budget: DebugCollectionBudget): CValue? {
    val length = value.length
    if (!budget.text(length)) return null
    // Copy only the bounded range even if the author's builder later grows.
    val text = buildString(length) {
        for (index in 0 until length) append(value[index])
    }
    return if (value.length == length && debugTextIsValid(text)) CValue.Text(text) else null
}

internal fun captureDebugText(value: String, budget: DebugCollectionBudget): CValue? =
    if (debugTextFits(value, budget)) CValue.Text(value) else null

private fun debugCollectionItem(value: Any?, depth: Int, budget: DebugCollectionBudget): CValue? = when (value) {
    is godot.scripting.PackedArray -> boundedPackedDebugValue(value, depth, budget)
    is ArrayDictionaryKey, is DictionaryVariantKey, is PackedArrayKey -> debugCompoundKey(value, depth, budget)
    is List<*>, is Set<*>, is Map<*, *> -> debugCollection(value, depth, budget)
    is IntProgression, is LongProgression, is CharProgression,
    is UIntProgression, is ULongProgression,
    is ClosedFloatingPointRange<*>, is OpenEndRange<*> -> captureDebugRange(value, depth, budget)
    is Char -> captureDebugText(value.toString(), budget)
    is String -> captureDebugText(value, budget)
    is CharSequence -> debugMutableText(value, budget)
    is godot.scripting.StringName, is godot.scripting.NodePath -> detachedGodotDebugValue(value, budget)
    else -> snapshotNestedDebugArrayOrTuple(value, depth, budget)
        ?: snapshotDebugPackedArray(value, depth, budget)
        ?: containerValue(value)
}

private fun debugPathKey(path: NodePath): String? = memScoped {
    val encoded = buildNodePath(this, path.path) ?: return null
    try {
        variantText(encoded.pointer, MAX_DEBUG_COLLECTION_TEXT * 4L)
    } finally {
        encoded.destroy()
    }
}

internal fun debugTextFits(text: String, budget: DebugCollectionBudget): Boolean =
    budget.text(text.length) && debugTextIsValid(text)

private fun debugTextIsValid(text: String): Boolean {
    // The engine's UTF decoder consumes a leading BOM and stops at NUL.
    if ('\u0000' in text || text.firstOrNull() == '\uFEFF') return false
    if (text.any(Char::isSurrogate)) {
        try {
            text.encodeToByteArray(throwOnInvalidSequence = true)
        } catch (_: kotlin.text.CharacterCodingException) {
            return false
        }
    }
    return true
}

private fun debugArrayKeyTexts(key: List<*>, depth: Int, budget: DebugCollectionBudget): List<String>? {
    // Translation.messages exposes Array keys as detached text lists. Never walk an author-defined list.
    if (key::class !in inspectableListClasses || !budget.enter(depth, key.size)) return null
    return key.map { item ->
        val text = item as? String ?: return null
        if (!debugTextFits(text, budget)) return null
        text
    }
}

private fun debugPackedKeyFits(array: PackedArray, depth: Int, budget: DebugCollectionBudget): Boolean =
    budget.enter(depth, array.size) && array.values.all { debugPackedItemFits(array.type, it, budget) }

/** Validate the detached graph before the serialization helpers can consult an owner or Script handle. */
private fun debugCompoundKeyFits(value: Any?, depth: Int, budget: DebugCollectionBudget): Boolean = when (value) {
    is ArrayDictionaryKey -> {
        if (value.elementType == VariantType.OBJECT || value.elementClassName.isNotEmpty() ||
            value.elementScript != null || !budget.canEnter(depth, value.sizeWithChildren.toLong())) false
        else {
            val items = value.elements
            budget.enter(depth, items.size) && items.all { debugCompoundKeyFits(it, depth + 1, budget) }
        }
    }
    is DictionaryVariantKey -> {
        if (value.keyType == VariantType.OBJECT || value.valueType == VariantType.OBJECT ||
            value.keyClassName.isNotEmpty() || value.valueClassName.isNotEmpty() ||
            value.keyScript != null || value.valueScript != null ||
            !budget.canEnter(depth, value.sizeWithChildren.toLong())) false
        else {
            val entries = value.variantEntries
            budget.enter(depth, entries.size) && entries.all { (key, item) ->
                debugCompoundKeyFits(key, depth + 1, budget) && debugCompoundKeyFits(item, depth + 1, budget)
            }
        }
    }
    is PackedArray -> debugPackedKeyFits(value, depth, budget)
    is PackedArrayKey -> debugPackedKeyFits(value.array, depth, budget)
    is String -> debugTextFits(value, budget)
    is StringName -> debugTextFits(value.text, budget)
    is NodePath -> debugTextFits(value.path, budget)
    null, is Boolean, is Byte, is Short, is Int, is Long, is Float, is Double, is RID -> true
    else -> value === EmptyCallable || mathComponents(value) != null
}

private fun debugCompoundKey(value: Any, depth: Int, budget: DebugCollectionBudget): CValue? {
    if (!debugCompoundKeyFits(value, depth, budget)) return null
    return when (value) {
        is ArrayDictionaryKey -> value.containerKey()
        is DictionaryVariantKey -> value.containerKey()
        is PackedArrayKey -> value.array.containerValue()
        else -> null
    }
}

private fun CValue.matchesDebugDictionaryBuiltin(builtin: VariantType): Boolean {
    if (builtin == VariantType.NIL) return true
    if (this is CValue.Text && isDebuggerPlaceholder) return false
    val type = when (this) {
        is CValue.Flag -> GDEXTENSION_VARIANT_TYPE_BOOL
        is CValue.Number -> GDEXTENSION_VARIANT_TYPE_INT
        is CValue.Decimal -> GDEXTENSION_VARIANT_TYPE_FLOAT
        is CValue.Text -> GDEXTENSION_VARIANT_TYPE_STRING
        is CValue.Name -> GDEXTENSION_VARIANT_TYPE_STRING_NAME
        is CValue.Prop -> value.type
        is CValue.Packed -> type
        is CValue.PackedTexts -> GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY
        is CValue.Items -> packedType ?: GDEXTENSION_VARIANT_TYPE_ARRAY
        is CValue.Entries, is CValue.FileDictionary -> GDEXTENSION_VARIANT_TYPE_DICTIONARY
        else -> return false
    }
    return type.toLong() == builtin.value
}

private data class DebugRealKey(val kind: MathKind, val components: List<Int>)

private fun debugDictionary(value: Map<*, *>, depth: Int, budget: DebugCollectionBudget): CValue? {
    if (!budget.enter(depth, value.size)) return null
    val fileSnapshot = value as? FileDictionarySnapshot
    val keyBuiltin = fileSnapshot?.keyType ?: VariantType.NIL
    val valueBuiltin = fileSnapshot?.valueType ?: VariantType.NIL
    // A Watch snapshots builtins. It must never recreate an Object- or Script-owned schema.
    if (keyBuiltin == VariantType.OBJECT || valueBuiltin == VariantType.OBJECT ||
        fileSnapshot?.keyScript != null || fileSnapshot?.valueScript != null) return null
    // Resolve aliases before inspecting values. Godot shares String and StringName
    // key identity and normalizes NodePath, while Kotlin stores their original spellings.
    val numbers = HashSet<Long>()
    val decimals = HashSet<Long>()
    val names = HashSet<String>()
    val paths = HashSet<String>()
    val arrays = HashSet<ArrayDictionaryKey>()
    val dictionaries = HashSet<DictionaryVariantKey>()
    val packedArrays = HashSet<PackedArrayKey>()
    val reals = HashSet<DebugRealKey>()
    val sourceEntries = fileSnapshot?.debugEntries() ?: value.entries
    val keyed = sourceEntries.map { entry ->
        val key = when (val source = entry.key) {
            is String -> {
                if (!budget.text(source.length) || !names.add(source)) return null
                CValue.Text(source)
            }
            is StringName -> {
                val name = source.text
                if (!budget.text(name.length) || '\u0000' in name || !names.add(name)) return null
                CValue.Name(name)
            }
            is NodePath -> {
                val name = source.path
                if (!budget.text(name.length) || '\u0000' in name) return null
                val canonical = debugPathKey(source) ?: return null
                if (!paths.add(canonical)) return null
                CValue.Prop(NodePathValue(source))
            }
            is Byte, is Short, is Int, is Long -> {
                val number = (source as Number).toLong()
                if (!numbers.add(number)) return null
                CValue.Number(number)
            }
            is Float, is Double -> {
                val decimal = (source as Number).toDouble()
                // A decoded file key already has Godot's wire width. Preserve its payload,
                // but use the native key identity for collision checks across NaNs and signed zero.
                val identity = if (decimal == 0.0) 0L else decimal.toBits()
                if ((fileSnapshot == null && !decimal.isFinite()) || !decimals.add(identity)) return null
                CValue.Decimal(decimal)
            }
            is PackedArrayKey -> {
                val packed = debugCompoundKey(source, depth + 1, budget) ?: return null
                if (!packedArrays.add(source)) return null
                packed
            }
            is ArrayDictionaryKey -> {
                val wrapped = debugCompoundKey(source, depth + 1, budget) ?: return null
                if (!arrays.add(source)) return null
                wrapped
            }
            is DictionaryVariantKey -> {
                val wrapped = debugCompoundKey(source, depth + 1, budget) ?: return null
                if (!dictionaries.add(source)) return null
                wrapped
            }
            is List<*> -> {
                val items = debugArrayKeyTexts(source, depth + 1, budget) ?: return null
                if (!arrays.add(ArrayDictionaryKey(items))) return null
                CValue.Items(items.map { CValue.Text(it) })
            }
            is Boolean -> CValue.Flag(source)
            null -> CValue.Nil
            else -> {
                val (kind, parts) = mathComponents(source) ?: return null
                if (!kind.integer) {
                    // Authored Doubles can overflow the Variant's Float32 components. File snapshots
                    // already came through that wire format and may carry native NaN or infinity keys.
                    if (fileSnapshot == null && parts.any { !it.toFloat().isFinite() }) return null
                    if (!reals.add(DebugRealKey(kind, parts.map(::float32KeyBits)))) return null
                }
                CValue.Prop(mathPropOf(kind, parts))
            }
        }
        if (!key.matchesDebugDictionaryBuiltin(keyBuiltin)) return null
        key to entry
    }
    val entries = keyed.map { (key, entry) ->
        val item = debugCollectionItem(entry.value, depth + 1, budget) ?: return null
        if (!item.matchesDebugDictionaryBuiltin(valueBuiltin)) return null
        key to item
    }
    return if (keyBuiltin == VariantType.NIL && valueBuiltin == VariantType.NIL &&
        entries.all { (key, _) -> key is CValue.Text }) {
        CValue.Entries(entries.map { (key, item) -> (key as CValue.Text).value to item })
    } else {
        CValue.FileDictionary(entries, keyBuiltin.value, valueBuiltin.value)
    }
}

private fun debugProgression(value: Iterable<*>, depth: Int, budget: DebugCollectionBudget): CValue? {
    if (value::class !in inspectableProgressionClasses) return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
    if (!budget.enter(depth, 0)) return null
    val items = ArrayList<CValue>()
    val iterator = value.iterator()
    // Do not subtract endpoints. The standard iterator handles the signed and unsigned limits
    // and this loop stops once the shared snapshot budget is exhausted.
    while (iterator.hasNext()) {
        if (!budget.enter(depth, 1)) return null
        val item = when (val element = iterator.next()) {
            is Int -> CValue.Number(element.toLong())
            is Long -> CValue.Number(element)
            is UInt -> CValue.Number(element.toLong())
            is ULong -> {
                if (element > Long.MAX_VALUE.toULong()) return null
                CValue.Number(element.toLong())
            }
            is Char -> {
                val text = element.toString()
                if (!budget.text(text.length) || !debugTextIsValid(text)) return null
                CValue.Text(text)
            }
            else -> return null
        }
        items.add(item)
    }
    return CValue.Items(items)
}

private fun debugFloatingBound(value: Comparable<*>): Double? = when (value) {
    is Float -> value.toDouble().takeIf { it.isFinite() }
    is Double -> value.takeIf { it.isFinite() }
    else -> null
}

private fun debugFloatingRange(value: Any, depth: Int, budget: DebugCollectionBudget): CValue? {
    // The range interfaces permit author-defined endpoints and emptiness checks.
    if (value::class !in inspectableFloatingRangeClasses) return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
    if (!budget.enter(depth, 3)) return null
    val (start, end, empty) = when (value) {
        is ClosedFloatingPointRange<*> -> Triple(value.start, value.endInclusive, value.isEmpty())
        is OpenEndRange<*> -> Triple(value.start, value.endExclusive, value.isEmpty())
        else -> return null
    }
    val first = debugFloatingBound(start) ?: return null
    val last = debugFloatingBound(end) ?: return null
    val endKey = if (value is OpenEndRange<*>) "end_exclusive" else "end_inclusive"
    return CValue.Entries(listOf(
        "start" to CValue.Decimal(first),
        endKey to CValue.Decimal(last),
        "empty" to CValue.Flag(empty),
    ))
}

internal fun captureDebugRange(value: Any?, depth: Int, budget: DebugCollectionBudget): CValue? = when (value) {
    is IntProgression, is LongProgression, is CharProgression,
    is UIntProgression, is ULongProgression -> debugProgression(value as Iterable<*>, depth, budget)
    is ClosedFloatingPointRange<*>, is OpenEndRange<*> -> debugFloatingRange(value, depth, budget)
    else -> null
}

private fun debugCollection(value: Any, depth: Int, budget: DebugCollectionBudget): CValue? {
    return when (value) {
        is godot.scripting.PackedArray -> boundedPackedDebugValue(value, depth, budget)
        is List<*> -> {
            if (value::class !in inspectableListClasses) return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
            if (!budget.enter(depth, value.size)) return null
            CValue.Items(value.map { debugCollectionItem(it, depth + 1, budget) ?: return null })
        }
        is Set<*> -> {
            // Use the stored iteration order and never call author-defined Set accessors.
            if (!isInspectableDebugSet(value)) return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
            if (!budget.enter(depth, value.size)) return null
            CValue.Items(value.map { debugCollectionItem(it, depth + 1, budget) ?: return null })
        }
        is Map<*, *> -> {
            if (value !is FileDictionarySnapshot && value::class !in inspectableMapClasses) return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
            debugDictionary(value, depth, budget)
        }
        else -> null
    }
}

private fun debugValueFallback(value: Any?): String? = when (value) {
    null -> null
    is List<*>, is Set<*>, is Map<*, *>,
    is IntProgression, is LongProgression, is CharProgression,
    is UIntProgression, is ULongProgression,
    is ClosedFloatingPointRange<*>, is OpenEndRange<*> -> DEBUG_COLLECTION_UNAVAILABLE
    is Pair<*, *>, is Triple<*, *, *> -> "<tuple unavailable>"
    is Throwable -> value::class.simpleName ?: "Throwable"
    is Enum<*> -> value.name
    is Function<*> -> "<Kotlin function>"
    is Boolean, is Char, is Byte, is Short, is Int, is Long, is Float, is Double,
    is UInt, is UShort, is UByte, is ULong, is String -> value.toString()
    else -> {
        val name = value::class.simpleName
        if (name.isNullOrEmpty() || name.startsWith("<")) "<Kotlin value>" else "<$name>"
    }
}

/**
 * Matrix 5.4 (P5-112) — present the Variant for a supported value or a stable label for an opaque Kotlin value.
 * Stack inspection crosses a native debugger callback. It must not call an overridable formatter, even when
 * the value lacks an engine representation.
 */
internal fun debugValue(value: Any?): CValue {
    if (value is CValue) return value
    if (value is BorrowedDebugObject) {
        val id = value.instanceId
        return if (id != 0L) CValue.Prop(EncodedDebugObjectId(id)) else CValue.Nil
    }
    if (value is ArrayDictionaryKey || value is DictionaryVariantKey || value is PackedArrayKey) {
        return snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE, MAX_CONTAINER_NESTING + 1) { budget ->
            debugCompoundKey(value, 0, budget)
        }
    }
    if (value is Char || value is CharSequence || value is godot.scripting.StringName || value is NodePath) {
        return snapshotCollection(DEBUG_TEXT_UNAVAILABLE, DEBUG_TEXT_TOO_LARGE) { budget ->
            when (value) {
                is Char -> captureDebugText(value.toString(), budget)
                is String -> captureDebugText(value, budget)
                is CharSequence -> debugMutableText(value, budget)
                else -> detachedGodotDebugValue(value, budget)
            }
        }
    }
    snapshotDebugTuple(value)?.let { return it }
    snapshotDebugArray(value)?.let { return it }
    snapshotDebugPackedArray(value)?.let { return it }
    if (value != null && (value is List<*> || value is Set<*> || value is Map<*, *> || isDebugRange(value))) {
        // The dynamic call marshaller can invoke size, entries, iterator and
        // toString on author-defined collections. A debugger read must not.
        return snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE, MAX_CONTAINER_NESTING + 1) { budget ->
            if (isDebugRange(value)) captureDebugRange(value, 0, budget)
            else debugCollection(value, 0, budget)
        }
    }
    return when (val arg = signalArgument(value)) {
        null -> CValue.Text(debugValueFallback(value) ?: "null")
        is SArg.Nil -> CValue.Nil
        is SArg.Number -> CValue.Number(arg.value)
        is SArg.Decimal -> CValue.Decimal(arg.value)
        is SArg.Flag -> CValue.Flag(arg.value)
        is SArg.Text -> CValue.Text(arg.value)
        is SArg.Name -> CValue.Name(arg.value)
        // An unattached Kotlin script or a freed engine object has no Variant instance.
        // Keep its debugger row as NIL so it cannot discard the other local values.
        is SArg.Object -> if (NodeAccess.isAlive(arg.instanceId)) CValue.Instance(arg.instanceId) else CValue.Nil
        is SArg.Items -> CValue.Items(arg.values)
        is SArg.Entries -> CValue.Entries(arg.values.map { (key, item) -> ((key as? CValue.Text)?.value ?: key.toString()) to item })
        is SArg.Math -> CValue.Prop(mathPropOf(arg.mathKind, arg.components))
        is SArg.Path -> CValue.Prop(NodePathValue(godot.scripting.NodePath(arg.path)))
        is SArg.Rid -> CValue.Prop(RidPropValue(arg.id))
        is SArg.CallableArg -> CValue.Prop(CallableValue(arg.value))
        is SArg.SignalValue -> CValue.Prop(SignalValue(arg.value))
        else -> CValue.Text(debugValueFallback(value) ?: "null")
    }
}

internal class BorrowedDebugObject(val instanceId: Long)

/** The Godot debugger serializer forwards an EncodedObjectAsID's payload as an object ID. */
internal class EncodedDebugObjectId(private val id: Long) : PropValue(GDEXTENSION_VARIANT_TYPE_OBJECT) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        if (!godot.api.Thread.isMainThread() || !NodeAccess.isAlive(id)) return variantWriteNil(slot)
        val construct = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return false
        val envelopeId = try {
            NodeAccess.constructRef("EncodedObjectAsID")
        } catch (_: IllegalStateException) {
            return variantWriteNil(slot)
        }
        // The construction reference keeps only the envelope alive until the Variant owns it.
        val envelope = RefCountBridge.pointerOf(envelopeId) ?: return variantWriteNil(slot)
        try {
            try {
                godot.api.EncodedObjectAsID.wrap(envelopeId).setObjectId(id)
            } catch (_: IllegalStateException) {
                return variantWriteNil(slot)
            }
            if (!NodeAccess.isAlive(id)) return variantWriteNil(slot)
            memScoped {
                val pointer = alloc<COpaquePointerVar>().also { it.value = envelope }
                construct.invoke(slot, pointer.ptr)
            }
            return true
        } finally {
            RefCountBridge.release(envelope)
        }
    }
}

/** Matrix 5.5 (P5-114) — a debug field with no statically named type, written by [debugValue] when the panel reads it. */
internal class DynamicDebugValue(val value: Any?) : PropValue(GDEXTENSION_VARIANT_TYPE_NIL) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        val copy = Gd.variantNewCopy ?: return false
        return memScoped {
            val built = debugValue(value).build(this) ?: return@memScoped variantWriteString(slot, debugValueFallback(value) ?: "null")
            copy.invoke(slot, built.pointer)
            built.destroy()
            true
        }
    }
}

/** [debugValue] as the text the bare-name evaluator answers. */
internal fun debugText(value: Any?): String? = memScoped {
    val slot = debugValue(value).build(this) ?: return@memScoped debugValueFallback(value)
    val text = variantText(slot.pointer)
    slot.destroy()
    text
}

internal object ScriptDebugStack {
    private class ThreadStack {
        val frames = ArrayList<ScriptStackFrame>()
        var inspections = 0
        var expressions = 0
    }

    private val keyStorage: pthread_key_tVar = nativeHeap.alloc()
    private val keyError = pthread_key_create(keyStorage.ptr, null)
    private val key: pthread_key_t get() = keyStorage.value

    /** Which debug virtuals the engine actually called, and how often. Read by `probe_debug_state`. */
    private val answers = HashMap<String, Long>()

    private fun stack(create: Boolean): ThreadStack? {
        if (keyError != 0) return null
        val existing = pthread_getspecific(key)
        if (existing != null) return existing.asStableRef<ThreadStack>().get()
        if (!create) return null
        val fresh = ThreadStack()
        val reference = StableRef.create(fresh)
        if (pthread_setspecific(key, reference.asCPointer()) != 0) {
            reference.dispose()
            return null
        }
        return fresh
    }

    fun inspecting(): Boolean = (stack(create = false)?.inspections ?: 0) != 0

    fun evaluatingExpression(): Boolean = (stack(create = false)?.expressions ?: 0) != 0

    fun <T> inspect(expression: Boolean = false, read: () -> T): T {
        val current = stack(create = false) ?: return read()
        current.inspections++
        if (expression) current.expressions++
        return try {
            read()
        } finally {
            if (expression) current.expressions--
            current.inspections--
        }
    }

    fun push(frame: ScriptStackFrame) {
        stack(create = true)?.frames?.add(frame)
    }

    fun pop() {
        val current = stack(create = false) ?: return
        if (current.frames.isNotEmpty()) current.frames.removeAt(current.frames.size - 1)
    }

    /**
     * Releases this thread's stack. Called from `_thread_exit`, which `ScriptServer::thread_finish()` runs on the
     * worker itself ([core/object/worker_thread_pool.cpp:75](file:///Users/brian/projects/MMORPG/godot/core/object/worker_thread_pool.cpp#L75)),
     * so the `pthread_getspecific` here can only ever see the calling thread's own reference — disposing another
     * thread's is not expressible. A thread the engine never announced (a user `Thread` running a script) keeps
     * its empty list for the process lifetime, which is one small object per thread and no dangling pointer.
     */
    fun dropThread() {
        if (keyError != 0) return
        val existing = pthread_getspecific(key) ?: return
        val reference = existing.asStableRef<ThreadStack>()
        reference.get().frames.clear()
        pthread_setspecific(key, null)
        reference.dispose()
    }

    fun hasContinuationIdentity(identity: DebugContinuationFrameIdentity): Boolean =
        stack(create = false)?.frames?.any { it.continuationIdentity === identity } == true

    fun hasActiveGetter(state: ScriptObject, property: ScriptProperty): Boolean =
        stack(create = false)?.frames?.any { it.state === state && it.propertyGetter === property } == true

    fun hasActiveFieldGetter(state: ScriptObject, name: String): Boolean =
        stack(create = false)?.frames?.any { it.state === state && it.function == "get $name" } == true

    fun depth(): Int = stack(create = false)?.frames?.size ?: 0

    /** Level 0 is the innermost frame, matching GDScript's `_get_stack_level`. */
    fun frameAt(level: Int): ScriptStackFrame? {
        val frames = stack(create = false)?.frames ?: return null
        if (level < 0) return null
        return frames.getOrNull(frames.size - 1 - level)
    }

    fun count(name: String) {
        withBindingLock { answers[name] = (answers[name] ?: 0L) + 1L }
    }

    fun probeState(): String = withBindingLock {
        val counted = answers.keys.sorted().joinToString(" ") { name -> "$name=${answers[name]}" }
        "depth=${stack(create = false)?.frames?.size ?: 0} key_error=$keyError line_stops=${ScriptBreaks.lineStops} $counted"
    }
}
