@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Callable
import godot.scripting.GodotObject
import godot.scripting.PackedArray
import godot.scripting.PackedByteArray
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedStringArray
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.PackedColorArray
import kotlinx.cinterop.*

/** Called by the compiler-host IR pass immediately before a continuation expression evaluates. */
internal fun debugContinuationLine(line: Int, source: String) {
    ScriptBreaks.line(line, source)
}

internal fun debugContinuationActive(): Boolean = ScriptBreaks.on

internal const val ACTIVE_ENGINE_GETTER = "<active getter>"

private class EngineDebugProperty(
    val instance: ScriptInstanceData,
    val property: ScriptProperty,
    val getter: Boolean,
    val previous: EngineDebugProperty?,
) {
    fun matches(receiver: Any, source: String, name: String): Boolean =
        receiver === instance.state.scriptUser && source == property.ownerPath &&
            name == if (getter) "get ${property.name}" else "set ${property.name}"
}

@kotlin.native.concurrent.ThreadLocal
private var engineDebugProperty: EngineDebugProperty? = null

internal fun <T> withEngineDebugProperty(
    instance: ScriptInstanceData,
    property: ScriptProperty,
    getter: Boolean,
    run: () -> T,
): T {
    if (property.ownerPath.isEmpty() || property.type !in scalarEngineDebugProperties ||
        !ScriptBreaks.on || ScriptDebugStack.inspecting()) return run()
    val previous = engineDebugProperty
    engineDebugProperty = EngineDebugProperty(instance, property, getter, previous)
    try {
        return run()
    } finally {
        engineDebugProperty = previous
    }
}

private val scalarEngineDebugProperties = setOf(
    GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_FLOAT,
    GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
)

internal fun isDebugGetterActive(state: ScriptObject, property: ScriptProperty): Boolean {
    var active = engineDebugProperty
    while (active != null) {
        if (active.getter && active.instance.state === state && active.property === property) return true
        active = active.previous
    }
    return ScriptDebugStack.hasActiveGetter(state, property)
}

internal fun beginDebugAccessor(
    receiver: Any?,
    source: String,
    name: String,
    line: Int,
    argumentName: String?,
    argumentValue: Any?,
    hasValueReceiver: Boolean,
    valueReceiver: Any?,
    mainThreadOnly: Boolean,
    exportedGetterStart: Int,
): ScriptStackFrame? {
    if (receiver == null || !ScriptBreaks.on || ScriptDebugStack.inspecting() ||
        withBindingLock { ScriptBreaks.reason != null }) return null
    val caller = ScriptDebugStack.frameAt(0)
    val external = engineDebugProperty?.takeIf { it.matches(receiver, source, name) }?.instance
    if (external == null && (caller == null || caller.continuationLinesBlocked || receiver !== caller.state.scriptUser))
        return null
    if (mainThreadOnly && !godot.api.Thread.isMainThread()) return null
    val state = external?.state ?: caller?.state ?: return null
    val scriptClass = external?.scriptClass ?: caller?.scriptClass ?: return null
    val method = ScriptMethod(name, sourcePath = source, line = line, invoke = { _, _ -> })
    // The generator reports the exported declaration's keyword line. The compiler may start
    // the property range at an annotation, so match that line inside the exact getter's header.
    val propertyGetter = if (exportedGetterStart > 0) {
        val propertyName = name.removePrefix("get ")
        scriptClass.properties.singleOrNull {
            it.name == propertyName && it.ownerPath == source && it.line in exportedGetterStart..line
        }
    } else null
    val frame = ScriptStackFrame(
        method, state, scriptClass, null, 0,
        accessorInvocation = true,
        propertyGetter = propertyGetter,
        authoredArguments = buildList {
            if (hasValueReceiver) {
                // Keep the entry value across the accessor body, which may edit the receiver.
                // Engine objects retain only their opaque instance identity.
                val value = if (valueReceiver is GodotObject) snapshotAuthoredObject(valueReceiver)
                else snapshotAuthoredContainer(valueReceiver) ?: debugValue(valueReceiver)
                add("this" to value)
            }
            if (argumentName != null) add(argumentName to snapshotAccessorArgument(argumentValue))
        },
    )
    return enterAuthoredDebugFrame(frame)
}

internal fun beginDebugDirectMethod(
    receiver: Any?,
    source: String,
    name: String,
    line: Int,
    callerName: String,
    callerDeclaration: Int,
    invocationLine: Int,
    vararg formals: Any?,
): ScriptStackFrame? {
    if (receiver == null || !ScriptBreaks.on || ScriptDebugStack.inspecting() ||
        withBindingLock { ScriptBreaks.reason != null }) return null
    val caller = activeContinuationFrame(source, callerName, callerDeclaration) ?: return null
    if (receiver !== caller.state.scriptUser) return null
    // Arguments have already evaluated, including any authored helper calls.
    caller.currentLine = invocationLine
    val method = ScriptMethod(name, sourcePath = source, line = line, invoke = { _, _ -> })
    return enterAuthoredDebugFrame(
        ScriptStackFrame(
            method, caller.state, caller.scriptClass, null, 0,
            authoredArguments = authoredScalarArguments(formals),
        ),
        profile = true,
    )
}

private fun authoredScalarArguments(formals: Array<out Any?>): List<Pair<String, Any?>> =
    (formals.indices step 2).map { index -> (formals[index] as String) to formals[index + 1] }

// A direct T may carry any user object. Only immutable scalars cross into
// authoredArguments. Never dispatch formatting, equality or collection access.
internal fun snapshotDebugOperatorOperand(value: Any?): Any? = when (value) {
    null, is Boolean, is Char, is Byte, is Short, is Int, is Long, is Float, is Double, is String -> value
    else -> value::class.simpleName?.let { "<$it>" } ?: "<Kotlin value>"
}

internal fun beginDebugMemberOperator(
    receiver: Any?,
    source: String,
    name: String,
    line: Int,
    vararg formals: Any?,
): ScriptStackFrame? {
    if (receiver == null || !ScriptBreaks.on || ScriptDebugStack.inspecting() ||
        withBindingLock { ScriptBreaks.reason != null }) return null
    val caller = ScriptDebugStack.frameAt(0) ?: return null
    if (caller.continuationLinesBlocked || caller.source != source || receiver !== caller.state.scriptUser) return null
    val method = ScriptMethod(name, sourcePath = source, line = line, invoke = { _, _ -> })
    // The compiler only provides initialized scalar actuals, without querying the extension receiver.
    return enterAuthoredDebugFrame(ScriptStackFrame(
        method, caller.state, caller.scriptClass, null, 0, authoredArguments = authoredScalarArguments(formals),
    ))
}

internal fun inDebugMemberOperator(frame: ScriptStackFrame?): Boolean =
    frame != null && ScriptDebugStack.frameAt(0) === frame && !ScriptDebugStack.inspecting() &&
        !withBindingLock { ScriptBreaks.reason != null }

private fun enterAuthoredDebugFrame(frame: ScriptStackFrame, profile: Boolean = false): ScriptStackFrame {
    ScriptDebugStack.push(frame)
    try {
        ScriptBreaks.enter(frame.method)
        // Only compiler-proven direct calls opt in. Declaration breakpoints wait before sampling.
        if (profile) frame.authoredProfile = ScriptProfiler.enter(frame.method)
    } catch (failure: Throwable) {
        ScriptDebugStack.pop()
        throw failure
    }
    return frame
}

private fun snapshotAccessorArgument(value: Any?): Any? {
    if (value is GodotObject) return snapshotAuthoredObject(value)
    snapshotAuthoredContainer(value)?.let { return it }
    if (value !is Callable) return value
    // Godot's debugger packets discard Callable targets. Keep only an entry-time description.
    if (value.isHandout) return "Callable(handout)"
    val kind = if (value.isRetained) "retained" else "borrowed"
    return if (CallableBridge.isIncomingRegistered(value.incomingId)) "Callable($kind)"
    else "Callable($kind, unavailable)"
}

internal fun snapshotDebugPackedArray(
    value: Any?,
    depth: Int = 0,
    budget: DebugCollectionBudget? = null,
): CValue? = when (value) {
    is PackedByteArray -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, depth, budget) { it.toLong() }
    is PackedInt32Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, depth, budget) { it.toLong() }
    is PackedInt64Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, depth, budget) { it }
    is PackedFloat32Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, depth, budget) { it.toDouble() }
    is PackedFloat64Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, depth, budget) { it }
    is PackedStringArray -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, depth, budget) { it }
    is PackedVector2Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, depth, budget) { it }
    is PackedVector3Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, depth, budget) { it }
    is PackedVector4Array -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, depth, budget) { it }
    is PackedColorArray -> packedAccessorValue(value.values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, depth, budget) { it }
    else -> null
}

private fun snapshotAuthoredContainer(value: Any?): Any? {
    snapshotDebugPackedArray(value)?.let { return it }
    snapshotDebugArray(value)?.let { return it }
    if (value is List<*> || value is Map<*, *>) {
        if (!godot.api.Thread.isMainThread()) return DEBUG_COLLECTION_UNAVAILABLE
        return snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
            captureAccessorItem(value, 0, budget)
        }
    }
    return null
}

internal const val MAX_DEBUG_COLLECTION_ITEMS = 64
internal const val MAX_DEBUG_COLLECTION_TEXT = 4096L
internal const val DEBUG_COLLECTION_UNAVAILABLE = "<collection unavailable>"
internal const val DEBUG_COLLECTION_TOO_LARGE = "<collection exceeds debug limit>"

internal fun debugDisplayPlaceholder(text: String): CValue.Text = CValue.Text(text, isDebuggerPlaceholder = true)

private fun scalarAccessorItem(value: Any?): CValue? = when (value) {
    null -> CValue.Nil
    is Byte, is Short, is Int, is Long -> CValue.Number((value as Number).toLong())
    is UByte -> CValue.Number(value.toLong())
    is UShort -> CValue.Number(value.toLong())
    is UInt -> CValue.Number(value.toLong())
    // Fixed engine inputs fit a signed Variant INT. Authored snapshots can also contain a wider ULong.
    is ULong -> if (value <= Long.MAX_VALUE.toULong()) CValue.Number(value.toLong()) else CValue.Text(value.toString())
    is Float, is Double -> CValue.Decimal((value as Number).toDouble())
    is Boolean -> CValue.Flag(value)
    is Char -> CValue.Text(value.toString())
    is String -> CValue.Text(value)
    else -> null
}

private const val MAX_ACCESSOR_COLLECTION_NESTING = 3

internal class DebugCollectionBudget(private val depthLimit: Int = MAX_ACCESSOR_COLLECTION_NESTING) {
    private var itemsLeft = MAX_DEBUG_COLLECTION_ITEMS
    private var textLeft = MAX_DEBUG_COLLECTION_TEXT
    var exceeded = false
        private set

    fun canEnter(depth: Int, count: Long): Boolean {
        if (depth >= depthLimit || count > itemsLeft) exceeded = true
        return !exceeded
    }

    fun enter(depth: Int, count: Int): Boolean {
        if (!canEnter(depth, count.toLong())) return false
        itemsLeft -= count
        return true
    }

    fun text(length: Int): Boolean {
        textLeft -= length
        if (textLeft < 0) exceeded = true
        return !exceeded
    }
}

internal inline fun snapshotCollection(
    unavailable: String,
    tooLarge: String,
    depthLimit: Int = MAX_ACCESSOR_COLLECTION_NESTING,
    capture: (DebugCollectionBudget) -> CValue?,
): CValue {
    val budget = DebugCollectionBudget(depthLimit)
    return try {
        val value = capture(budget)
        if (budget.exceeded) debugDisplayPlaceholder(tooLarge) else value ?: debugDisplayPlaceholder(unavailable)
    } catch (_: ConcurrentModificationException) {
        debugDisplayPlaceholder(unavailable)
    } catch (_: IndexOutOfBoundsException) {
        debugDisplayPlaceholder(unavailable)
    }
}

private class DebugArrayView(val size: Int, val item: (Int) -> Any?)

@OptIn(ExperimentalUnsignedTypes::class)
private fun debugArrayView(value: Any?): DebugArrayView? = when (value) {
    is Array<*> -> DebugArrayView(value.size) { value[it] }
    is BooleanArray -> DebugArrayView(value.size) { value[it] }
    is ByteArray -> DebugArrayView(value.size) { value[it] }
    is CharArray -> DebugArrayView(value.size) { value[it] }
    is DoubleArray -> DebugArrayView(value.size) { value[it] }
    is FloatArray -> DebugArrayView(value.size) { value[it] }
    is IntArray -> DebugArrayView(value.size) { value[it] }
    is LongArray -> DebugArrayView(value.size) { value[it] }
    is ShortArray -> DebugArrayView(value.size) { value[it] }
    is UByteArray -> DebugArrayView(value.size) { value[it].toLong() }
    is UShortArray -> DebugArrayView(value.size) { value[it].toLong() }
    is UIntArray -> DebugArrayView(value.size) { value[it].toLong() }
    // Godot's INT is signed. Use decimal text for every element, including low values,
    // so the display stays uniform and never wraps or rounds a full-width value.
    is ULongArray -> DebugArrayView(value.size) { value[it].toString() }
    else -> null
}

private fun DebugArrayView.capture(depth: Int, budget: DebugCollectionBudget): CValue? {
    if (!budget.enter(depth, size)) return null
    return CValue.Items(List(size) { captureAccessorItem(item(it), depth + 1, budget) ?: return null })
}

internal fun snapshotDebugArray(value: Any?): CValue? {
    val array = debugArrayView(value) ?: return null
    return snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
        array.capture(0, budget)
    }
}

internal fun snapshotNestedDebugArrayOrTuple(value: Any?, depth: Int, budget: DebugCollectionBudget): CValue? {
    debugArrayView(value)?.let { return it.capture(depth, budget) ?: debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE) }
    if (value is Pair<*, *> || value is Triple<*, *, *>)
        return captureAccessorItem(value, depth, budget) ?: debugDisplayPlaceholder("<tuple unavailable>")
    return null
}

internal fun snapshotDebugCollection(value: Any): CValue =
    snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
        accessorCollection(value, 0, budget)
    }

/** Only for an engine argument with a generated Map<ULong, List<ULong[?]>> reader. */
internal fun snapshotDebugUnsignedKeyRows(value: Any): CValue =
    snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
        accessorCollection(value, 0, budget, unsignedKeys = true)
    }

internal fun debugUnsignedInteger(value: ULong, budget: DebugCollectionBudget): CValue? {
    if (value <= Long.MAX_VALUE.toULong()) return CValue.Number(value.toLong())
    val text = value.toString()
    return if (budget.text(text.length)) CValue.Text(text) else null
}

/** The generated reader yields only detached values; a bad engine argument refuses the entire snapshot. */
internal fun snapshotDebugRest(count: Long, elementSize: ((Int) -> Long?)?, read: (Int) -> Any?): CValue {
    if (count > MAX_DEBUG_COLLECTION_ITEMS) return debugDisplayPlaceholder(DEBUG_COLLECTION_TOO_LARGE)
    return snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
        val size = count.toInt()
        if (!budget.enter(0, size)) return@snapshotCollection null
        val values = ArrayList<CValue>(size)
        for (index in 0 until size) {
            if (elementSize != null) {
                val cells = elementSize(index) ?: return@snapshotCollection null
                if (!budget.canEnter(1, cells)) return@snapshotCollection null
            }
            val value = read(index) ?: return@snapshotCollection null
            values.add(captureAccessorItem(value, 1, budget) ?: return@snapshotCollection null)
        }
        CValue.Items(values)
    }
}

internal fun detachedGodotDebugValue(value: Any?, budget: DebugCollectionBudget? = null): CValue? = when (value) {
    is godot.scripting.StringName ->
        if (budget != null && !debugTextFits(value.text, budget)) null else CValue.Name(value.text)
    is godot.scripting.NodePath ->
        if (budget != null && !debugTextFits(value.path, budget)) null else CValue.Prop(NodePathValue(value))
    is godot.scripting.RID -> CValue.Prop(RidPropValue(value.id))
    else -> null
}

private fun captureAccessorItem(value: Any?, depth: Int, budget: DebugCollectionBudget): CValue? {
    if (isDebugRange(value)) return captureDebugRange(value, depth, budget)
    if (value is StringBuilder) return captureDebugStringBuilder(value, budget)
    debugArrayView(value)?.let { return it.capture(depth, budget) }
    if (value is PackedArray) return packedAccessorValue(value.values, value.type, depth, budget) { it }
    snapshotDebugPackedArray(value, depth, budget)?.let { return it }
    if (value is List<*> || value is Set<*> || value is Map<*, *>) return accessorCollection(value, depth, budget)
    // Pair and Triple have final fields. Their children share the same bound as list and map children.
    val tuple = when (value) {
        is Pair<*, *> -> listOf(value.first, value.second)
        is Triple<*, *, *> -> listOf(value.first, value.second, value.third)
        else -> null
    }
    if (tuple != null) {
        if (!budget.enter(depth, tuple.size)) return null
        return CValue.Items(tuple.map { captureAccessorItem(it, depth + 1, budget) ?: return null })
    }
    val scalar = scalarAccessorItem(value)
    if (scalar != null) return if (scalar is CValue.Text) captureDebugText(scalar.value, budget) else scalar
    return detachedGodotDebugValue(value, budget)
        ?: mathComponents(value)?.let { (kind, components) -> CValue.Prop(mathPropOf(kind, components)) }
}

private val singletonAccessorListClass = listOf(Unit)::class
private val arrayAccessorListClass = arrayOf(Unit, Unit).asList()::class
private val singletonAccessorMapClass = mapOf("" to Unit)::class

private fun accessorCollection(
    value: Any, depth: Int, budget: DebugCollectionBudget, unsignedKeys: Boolean = false,
): CValue? {
    return when (value) {
        is List<*> -> {
            // Test storage before reading size or iterating. Author collections can run callbacks.
            if (value !== emptyList<Any?>() && value::class != ArrayList::class &&
                value::class != singletonAccessorListClass && value::class != arrayAccessorListClass
            ) return null
            if (!budget.enter(depth, value.size)) return null
            CValue.Items(value.map { captureAccessorItem(it, depth + 1, budget) ?: return null })
        }
        is Set<*> -> {
            if (!isInspectableDebugSet(value) || !budget.enter(depth, value.size)) return null
            CValue.Items(value.map { captureAccessorItem(it, depth + 1, budget) ?: return null })
        }
        is Map<*, *> -> {
            if (value !== emptyMap<String, Any?>() && value::class != LinkedHashMap::class &&
                value::class != HashMap::class && value::class != singletonAccessorMapClass
            ) return null
            if (!budget.enter(depth, value.size)) return null
            if (unsignedKeys) CValue.FileDictionary(value.entries.map { (key, item) ->
                if (key !is ULong || item !is List<*>) return null
                val preview = debugUnsignedInteger(key, budget) ?: return null
                preview to (accessorCollection(item, depth + 1, budget) ?: return null)
            }) else CValue.Entries(value.entries.map { (key, item) ->
                if (key !is String || !debugTextFits(key, budget)) return null
                key to (captureAccessorItem(item, depth + 1, budget) ?: return null)
            })
        }
        else -> null
    }
}

private fun <E> packedAccessorValue(
    items: List<E>,
    type: GDExtensionVariantType,
    depth: Int,
    budget: DebugCollectionBudget?,
    widen: (E) -> Any,
): CValue {
    // Charge nested packed values to the enclosing snapshot before copying or widening.
    val allowance = budget ?: DebugCollectionBudget()
    if (!allowance.enter(depth, items.size)) return debugDisplayPlaceholder("<packed array exceeds debug limit>")
    val values = items.map(widen)
    if (values.any { !debugPackedItemFits(type, it, allowance) }) {
        return debugDisplayPlaceholder(if (allowance.exceeded) "<packed array exceeds debug limit>" else "<packed array unavailable>")
    }
    return PackedArray.snapshot(type, values).containerValue()
}

internal fun debugPackedItemFits(type: GDExtensionVariantType, value: Any, budget: DebugCollectionBudget): Boolean =
    when (type) {
        GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY -> value is Long && value in 0L..255L
        GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY -> value is Long && value in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()
        GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY -> value is Double && (!value.isFinite() || value.toFloat().isFinite())
        GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY ->
            mathComponents(value)?.second?.all { !it.isFinite() || it.toFloat().isFinite() } == true
        GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY -> value is String && debugTextFits(value, budget)
        else -> true
    }

private fun snapshotAuthoredObject(value: GodotObject): BorrowedDebugObject {
    val id = value.instanceId
    // Record only an ID. The paused frame does not keep the wrapper, cast the target or acquire a reference.
    return BorrowedDebugObject(if (godot.api.Thread.isMainThread() && NodeAccess.isAlive(id)) id else 0L)
}

internal fun snapshotObjectCallbackLocal(value: Any?): Any? = when (value) {
    is BorrowedDebugObject -> value
    is GodotObject -> snapshotAuthoredObject(value)
    // Only final Godot math values have a component snapshot. Arbitrary objects and
    // containers remain unavailable without consulting their fields or rendering them.
    else -> if (mapComponentScalar(value)) value else detachedGodotDebugValue(value)
        ?: mathComponents(value)?.let { (kind, components) ->
        CValue.Prop(mathPropOf(kind, components))
    }
}

internal fun endDebugAuthoredFrame(frame: ScriptStackFrame?) {
    if (frame == null || ScriptDebugStack.frameAt(0) !== frame) return
    try {
        ScriptProfiler.exit(frame.authoredProfile)
    } finally {
        try {
            ScriptBreaks.exit()
        } finally {
            ScriptDebugStack.pop()
        }
    }
}

internal fun inDebugAccessor(receiver: Any?, source: String, name: String, declarationLine: Int): Boolean {
    val frame = ScriptDebugStack.frameAt(0) ?: return false
    return receiver != null && frame.accessorInvocation && receiver === frame.state.scriptUser &&
        frame.source == source && frame.function == name && frame.method.line == declarationLine &&
        !ScriptDebugStack.inspecting() &&
        !withBindingLock { ScriptBreaks.reason != null }
}

/**
 * A stored lambda may capture this identity, but it never retains the engine frame or its borrowed
 * Variant arguments. Each actual engine entry gets a different identity, even on recursion.
 */
internal class DebugContinuationFrameIdentity(val scriptIdentity: Any?)

internal class DebugContinuationScope(
    private val frame: ScriptStackFrame,
    blockForeignLines: Boolean = false,
    private val callbackFrame: ScriptStackFrame? = null,
) {
    private val callerLine = frame.currentLine
    private val callerLocals = frame.bodyLocals
    private val callerMask = frame.maskedLocalNames
    private val callerLinesBlocked = frame.continuationLinesBlocked

    init {
        if (blockForeignLines) frame.continuationLinesBlocked = true
    }

    fun restore() {
        try {
            if (callbackFrame != null && ScriptDebugStack.frameAt(0) === callbackFrame) {
                try {
                    ScriptBreaks.exit()
                } finally {
                    ScriptDebugStack.pop()
                }
            }
        } finally {
            frame.currentLine = callerLine
            frame.bodyLocals = callerLocals
            frame.maskedLocalNames = callerMask
            frame.continuationLinesBlocked = callerLinesBlocked
        }
    }
}

private fun activeContinuationFrame(source: String, function: String, declarationLine: Int): ScriptStackFrame? {
    if (!ScriptBreaks.on) return null
    val frame = ScriptDebugStack.frameAt(0) ?: return null
    if (frame.source != source || frame.function != function || frame.method.line != declarationLine ||
        frame.continuationLinesBlocked) return null
    return frame
}

internal fun bindDebugEngineRest(source: String, function: String, declarationLine: Int, receiver: Any?, rest: Any?) {
    if (ScriptDebugStack.inspecting()) return
    val frame = ScriptDebugStack.frameAt(0) ?: return
    if (frame.source == source && frame.function == function && frame.method.line == declarationLine)
        frame.bindEngineRest(receiver, rest)
}

internal fun saveDebugContinuationScope(source: String, function: String, declarationLine: Int): DebugContinuationScope? =
    activeContinuationFrame(source, function, declarationLine)?.let { DebugContinuationScope(it) }

internal fun setDebugContinuationPosition(source: String, function: String, declarationLine: Int, line: Int) {
    if (!ScriptDebugStack.inspecting()) activeContinuationFrame(source, function, declarationLine)?.currentLine = line
}

internal fun refreshDebugIndexedWritebackLocals(
    source: String,
    function: String,
    declarationLine: Int,
    vararg values: Any?,
) {
    if (ScriptDebugStack.inspecting()) return
    val frame = activeContinuationFrame(source, function, declarationLine) ?: return
    val refreshed = (values.indices step 2).associate { values[it] as String to values[it + 1] }
    frame.bodyLocals = frame.bodyLocals.map { (name, previous) ->
        name to if (name in refreshed && name !in frame.maskedLocalNames) refreshed.getValue(name) else previous
    }
}

internal fun captureDebugContinuationFrame(source: String, function: String, declarationLine: Int): DebugContinuationFrameIdentity? =
    activeContinuationFrame(source, function, declarationLine)?.getOrCreateContinuationIdentity()

internal fun saveStoredDebugContinuationScope(owner: DebugContinuationFrameIdentity?): DebugContinuationScope? {
    if (!ScriptBreaks.on) return null
    val frame = ScriptDebugStack.frameAt(0) ?: return null
    // A returned callback may run under a different registered method, or under a later invocation
    // of the same method. Neither frame can report these authored locals. A real nested engine
    // entry pushes another frame and keeps its own statement/continuation hooks.
    return DebugContinuationScope(frame, blockForeignLines = owner == null || owner !== frame.continuationIdentity)
}

internal fun snapshotDebugTuple(value: Any?): CValue? {
    if (value !is Pair<*, *> && value !is Triple<*, *, *>) return null
    return snapshotCollection("<tuple unavailable>", "<tuple exceeds debug limit>") { budget ->
        captureAccessorItem(value, 0, budget)
    }
}

internal fun beginStoredDebugCallback(
    original: DebugContinuationFrameIdentity?,
    source: String,
    name: String,
    line: Int,
    hasObjectArguments: Boolean,
    vararg formals: Any?,
): DebugContinuationScope? {
    if (!ScriptBreaks.on) return null
    val caller = ScriptDebugStack.frameAt(0) ?: return null
    if (original == null || original === caller.continuationIdentity || original.scriptIdentity == null ||
        original.scriptIdentity !== caller.state.scriptUser?.referenceIdentity ||
        caller.accessorInvocation || caller.storedCallbackInvocation || caller.continuationLinesBlocked ||
        ScriptDebugStack.inspecting() || withBindingLock { ScriptBreaks.reason != null } ||
        !godot.api.Thread.isMainThread() || ScriptDebugStack.hasContinuationIdentity(original)
    ) return saveStoredDebugContinuationScope(original)

    // The active engine invocation supplies its own live context. The callback
    // has kept only an opaque script identity, never the departed frame.
    val method = ScriptMethod(name, sourcePath = source, line = line, invoke = { _, _ -> })
    val callback = ScriptStackFrame(
        method, caller.state, caller.scriptClass, null, 0,
        storedCallbackInvocation = true,
        snapshotObjectLocals = hasObjectArguments,
        authoredArguments = buildList {
            for (index in formals.indices step 2) {
                val argumentName = formals[index] as String
                val value = formals[index + 1]
                val tuple = snapshotDebugTuple(value)
                if (argumentName.startsWith('\u0000')) {
                    val components = (tuple as? CValue.Items)?.items
                    for ((slot, localName) in argumentName.drop(1).split('\u0000').withIndex()) {
                        if (localName != "_") add(localName to (components?.getOrNull(slot) ?: tuple))
                    }
                } else {
                    val snapshot = tuple ?: snapshotAuthoredContainer(value)
                        ?: if (hasObjectArguments) snapshotObjectCallbackLocal(value) else value
                    add(argumentName to snapshot)
                }
            }
        },
    )
    val scope = DebugContinuationScope(caller, callbackFrame = callback)
    ScriptDebugStack.push(callback)
    try {
        ScriptBreaks.enter(method)
    } catch (failure: Throwable) {
        ScriptDebugStack.pop()
        throw failure
    }
    return scope
}

internal fun restoreDebugContinuationScope(scope: DebugContinuationScope?) {
    scope?.restore()
}

private fun mapComponentScalar(value: Any?): Boolean = when (value) {
    null, is String, is Char, is Boolean, is Long, is Int, is Short, is Byte, is Double, is Float,
    is godot.scripting.StringName -> true
    else -> false
}

private fun mapComponentValue(value: Any?): Any? {
    if (mapComponentScalar(value)) return value
    // Translation.messages provides ArrayList values converted from Godot Arrays.
    // Refuse custom collections and arbitrary objects without invoking user code.
    if (value is ArrayList<*> && value::class == ArrayList::class &&
        value.size <= 64 && value.all(::mapComponentScalar)) return value.toList()
    return "<not available>"
}

/** The IR hook reads initialized locals directly without calling getters. */
internal fun debugContinuationWithLocals(
    line: Int,
    source: String,
    function: String,
    declarationLine: Int,
    vararg values: Any?,
) {
    if (ScriptDebugStack.inspecting()) return
    val frame = ScriptDebugStack.frameAt(0)
    if (frame?.continuationLinesBlocked == true) return
    if (frame == null || frame.source != source || frame.function != function || frame.method.line != declarationLine) {
        ScriptBreaks.line(line, source)
        return
    }

    // Proven late assignments, nullable scalars, callback components and lexical
    // bindings can introduce names absent from the token-based snapshot.
    val previous = frame.bodyLocals
    val indexedReads = (values.indices step 3).associate { index -> (values[index] as String) to index }
    val masked = indexedReads.filterValues { values[it + 2] == "masked-local" }.keys
    val lexicalBindings = indexedReads.filterValues {
        values[it + 2] == "lexical-binding" || values[it + 2] == "statement-local"
    }.keys
    val previousMask = frame.maskedLocalNames
    fun readLocal(index: Int): Any? {
        val value = values[index + 1]
        return when (values[index + 2]) {
            "map-component" -> mapComponentValue(value)
            "lexical-binding" -> if (value is Throwable) value else mapComponentValue(value)
            else -> value
        }
    }
    val knownNames = previous.mapTo(HashSet()) { it.first }
    val discovered = indexedReads.mapNotNull { (name, index) ->
        val marker = values[index + 2]
        if ((marker == true || marker == "map-component" || marker == "nullable-scalar" ||
                name in lexicalBindings) && name !in knownNames)
            name to readLocal(index) else null
    }
    frame.bodyLocals = previous.mapNotNull { (name, value) ->
        if (name in masked) return@mapNotNull null
        val index = indexedReads[name]
        val refreshed = when {
            index == null -> value
            values[index + 2] == "map-component" || values[index + 2] == "nullable-scalar" ||
                name in lexicalBindings -> readLocal(index)
            else -> values[index + 1] ?: value
        }
        name to refreshed
    } + discovered
    if (masked.isNotEmpty() || lexicalBindings.isNotEmpty())
        frame.maskedLocalNames = previousMask + masked + lexicalBindings
    try {
        ScriptBreaks.line(line, source)
    } finally {
        frame.maskedLocalNames = previousMask
        frame.bodyLocals = previous
    }
}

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
 * P5-111 — and since then a **statement line** as well: the generator inserts a same-line hook,
 * `godot.binding.ScriptBreaks.line(N, "res://…")`, at the start of each statement line of a function body in the
 * compiled copy (line numbers unchanged), so a breakpoint on a body line stops there, the frame reports that line, and
 * step/next count lines exactly as GDScript's OPCODE_LINE does, with method entries still counting depth. Some
 * conditions also hook at a typed literal's evaluation site. The IR pass adds resolved expression continuations
 * after type checking. A short-circuited expression has no stop. Continuation stops refresh supported initialized
 * scalar locals and use the last statement snapshot for other locals.
 */
// Generated statement hooks also appear inside public Kotlin inline bodies.
@PublishedApi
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
        if (!MainThread.isCurrent()) return false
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

    /**
     * Matrix 5.1/5.2 (P5-111) — one statement line of a Kotlin body is about to run. Inactive debugger: one cached
     * boolean. Active: the innermost frame takes the line when it is this file's (a helper Kotlin calls directly has
     * no frame of its own, so it does not repaint the caller's), then the step countdown and the breakpoint table
     * decide, as for a method entry.
     */
    /** P5-112 — the guard the generated hook tests first: a debugger is attached (one cached answer per process). */
    val on: Boolean get() = isActive()

    /** P5-112 — [line] with the body's locals in scope, as alternating name/value pairs. */
    fun line(line: Int, source: String, locals: Array<Any?>) {
        // Reading debugger members can execute authored getters and their ordinary helpers.
        // Their line hooks must preserve the stopped frame's line and local snapshot.
        if (ScriptDebugStack.inspecting()) return
        val frame = ScriptDebugStack.frameAt(0)
        if (frame?.continuationLinesBlocked == true) return
        if (frame != null && frame.source == source) {
            frame.bodyLocals = (locals.indices step 2).map { index -> (locals[index] as String) to locals[index + 1] }
        }
        line(line, source)
    }

    fun line(line: Int, source: String) {
        if (!isActive() || ScriptDebugStack.inspecting()) return
        val frame = ScriptDebugStack.frameAt(0) ?: return
        if (frame.source != source || frame.continuationLinesBlocked) return
        frame.currentLine = line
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
        val breakpoint = answer("is_breakpoint", 921227809L, CValue.Number(line.toLong()), CValue.Name(source)) == "true"
        if (breakpoint) stop = true
        if (!stop) return
        val language = KotlinLanguage.objectPtr ?: return
        if (stepped && !breakpoint) stepStops++ else breaks++
        lineStops++
        withBindingLock { reason = "Breakpoint" }
        try {
            answer("script_debug", 2442343672L, CValue.Instance(NodeAccess.idOf(language)), CValue.Flag(true), CValue.Flag(false))
        } finally {
            withBindingLock { reason = null }
        }
    }

    /** P5-111 — stops made at a statement line (a breakpoint or a step), as opposed to a method entry. */
    var lineStops = 0L
        private set

    /** Method exit, on every path (`exit_function`). */
    fun exit() {
        if (!isActive()) return
        if (linesLeft() > 0 && depth() >= 0) setDepth(depth() - 1)
    }
}
