package godot.scripting

import godot.binding.CValue
import godot.binding.ContainerRules
import godot.binding.KotlinScriptType
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.unwrapGodotObject
import godot.binding.unwrapNode
import godot.binding.unwrapNode2D
import godot.binding.unwrapRefCounted
import godot.gdext.GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY

@OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)
private fun SArg.packedBytesOrNull(): PackedByteArray? {
    val packed = this as? SArg.Items ?: return null
    if (packed.packedType != GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) return null
    return PackedByteArray(packed.values.map { item ->
        val value = (item as? CValue.Number)?.value ?: return null
        if (value !in 0L..255L) return null
        value.toUByte()
    })
}

/**
 * The arguments of one signal emission, as a connected Kotlin handler sees them.
 *
 * A connection is made by *name* (`Godot.connectArgs(target, "body_entered", …)`), so unlike
 * [GodotScript.emitSignal] — which takes a `KFunctionN` reference to the declaration and is type-checked by the
 * Kotlin compiler — there is no compile-time arity check on this side. This type is the runtime one: it holds the
 * snapshot the boundary read before the handler ran, and each getter refuses the shapes it cannot name.
 *
 * The values are **snapshots**, so they stay valid after the emitting call returns and after this handler
 * returns; an object argument is an instance id, re-validated by the wrapper it is read into. A `Node`/`Node2D`
 * wrapper is still a borrow in the documented sense (§5ter): the engine may free the node before the handler's
 * *next* call, and the wrapper answers "no longer alive" rather than touching memory.
 *
 * A refusal is an exception, which the closure boundary catches: the handler call ends, the process does not,
 * and `sig_arg_refused` counts it. That is deliberate — a wrong-shaped read is a bug in the handler, and the
 * alternative (a silent zero) would hide it.
 */
class SignalArgs internal constructor(internal val values: List<SArg>) {
    /** How many arguments the emitter passed. Not the arity the handler expects, which nothing here can know. */
    val size: Int get() = values.size

    /** Whether [index] is the engine's NIL — including an object argument whose object died before this read. */
    fun isNil(index: Int): Boolean = values.getOrNull(index) is SArg.Nil

    /** The Variant kind at [index]: `INT`, `FLOAT`, `BOOL`, `STRING`, `OBJECT`, `NIL`, or the name of a type this channel cannot read. */
    fun kind(index: Int): String {
        val argument = values.getOrNull(index) ?: return refused(index, "any value", null)
        return argument.kind()
    }

    /** An `INT` argument. A `FLOAT` is *not* narrowed to it — reading `0.5` as `0` would be a silent truncation. */
    fun long(index: Int): Long {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Number) argument.value else refused(index, "INT", argument)
    }

    /** A `FLOAT` argument, and an `INT` widened — the same controlled coercion §0.4 第 7 条 allows at a method parameter. */
    fun double(index: Int): Double {
        val argument = values.getOrNull(index)
        return when (argument) {
            is SArg.Decimal -> argument.value
            is SArg.Number -> argument.value.toDouble()
            else -> refused(index, "FLOAT", argument)
        }
    }

    // P2-1 — the math structs. Each getter accepts exactly its own kind, as a method parameter does.
    private fun math(index: Int, kind: godot.binding.MathKind): DoubleArray {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Math && argument.mathKind == kind) argument.components
        else refused(index, kind.label, argument)
    }

    fun vector2(index: Int): Vector2 = math(index, godot.binding.MathKind.VECTOR2).let { Vector2(it[0], it[1]) }
    fun vector2i(index: Int): Vector2i = math(index, godot.binding.MathKind.VECTOR2I).let { Vector2i(it[0].toInt(), it[1].toInt()) }
    fun vector3(index: Int): Vector3 = math(index, godot.binding.MathKind.VECTOR3).let { Vector3(it[0], it[1], it[2]) }
    fun rect2(index: Int): Rect2 = math(index, godot.binding.MathKind.RECT2).let { Rect2(it[0], it[1], it[2], it[3]) }
    fun color(index: Int): Color = math(index, godot.binding.MathKind.COLOR).let { Color(it[0], it[1], it[2], it[3]) }
    fun vector3i(index: Int): Vector3i = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.VECTOR3I).asVector3i() }
    fun vector4(index: Int): Vector4 = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.VECTOR4).asVector4() }
    fun vector4i(index: Int): Vector4i = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.VECTOR4I).asVector4i() }
    fun rect2i(index: Int): Rect2i = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.RECT2I).asRect2i() }
    fun quaternion(index: Int): Quaternion = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.QUATERNION).asQuaternion() }
    fun plane(index: Int): Plane = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.PLANE).asPlane() }
    fun aabb(index: Int): AABB = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.AABB).asAABB() }
    fun transform2D(index: Int): Transform2D = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.TRANSFORM2D).asTransform2D() }
    fun basis(index: Int): Basis = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.BASIS).asBasis() }
    fun transform3D(index: Int): Transform3D = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.TRANSFORM3D).asTransform3D() }
    fun projection(index: Int): Projection = with(godot.binding.MathMarshallingAccess) { math(index, godot.binding.MathKind.PROJECTION).asProjection() }

    /** P2-15 — an `RID` argument. */
    fun rid(index: Int): RID {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Rid) RID(argument.id) else refused(index, "RID", argument)
    }

    /** An exact PACKED_BYTE_ARRAY snapshot, including an empty payload. A plain ARRAY is refused. */
    fun packedByteArray(index: Int): PackedByteArray {
        val argument = values.getOrNull(index)
        return argument?.packedBytesOrNull() ?: refused(index, "PACKED_BYTE_ARRAY", argument)
    }

    /** P2-10 — a `NODE_PATH` argument. */
    fun nodePath(index: Int): NodePath {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Path) NodePath(argument.path) else refused(index, "NODE_PATH", argument)
    }

    fun boolean(index: Int): Boolean {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Flag) argument.value else refused(index, "BOOL", argument)
    }

    /**
     * A `STRING` argument; a `STRING_NAME` is read as its text, the way [godot.binding.ScriptCallFrame.stringArg]
     * accepts both spellings for a declared `String` parameter.
     */
    fun string(index: Int): String {
        val argument = values.getOrNull(index)
        val text = when (argument) {
            is SArg.Text -> argument.value
            is SArg.Name -> argument.value
            else -> null
        }
        return text ?: refused(index, "STRING", argument)
    }

    /**
     * A `STRING_NAME` argument — and a `STRING` widened, because the text *is* the name and the engine interns
     * whichever spelling it is handed. What the declared type changes is the answer a *return* gives
     * ([godot.binding.ScriptCallFrame.returnStringName] writes a real `TYPE_STRING_NAME` Variant); on this
     * receiving side the emitter's spelling is visible through [kind] and both read here.
     */
    fun stringName(index: Int): StringName {
        val argument = values.getOrNull(index)
        val text = when (argument) {
            is SArg.Name -> argument.value
            is SArg.Text -> argument.value
            else -> null
        }
        return text?.let { StringName(it) } ?: refused(index, "STRING_NAME", argument)
    }

    /** Any engine `Node` at [index], wrapped by id. */
    fun node(index: Int): Node =
        values.getOrNull(index)?.unwrapNode() ?: refused(index, "OBJECT:Node", values.getOrNull(index))

    /** A `Node2D` argument; a 3D node, a `Resource`, or a plain `Node` that is not a `Node2D` refuses. */
    fun node2D(index: Int): Node2D =
        values.getOrNull(index)?.unwrapNode2D() ?: refused(index, "OBJECT:Node2D", values.getOrNull(index))

    /** A reference-counted argument (`Resource`, and anything else deriving from `RefCounted`). */
    fun refCounted(index: Int): RefCounted =
        values.getOrNull(index)?.unwrapRefCounted() ?: refused(index, "OBJECT:RefCounted", values.getOrNull(index))

    /**
     * Any live engine object at [index] — no class promised, exactly as [GodotObject] promises none for a declared
     * parameter. A `Resource` and a `Node` answer here, and the wrapper's own `asNodeOrNull`/`asRefCountedOrNull`
     * is where the handler decides what it got.
     *
     * Named `engineObject`, not `object`: `object` is a reserved word in Kotlin and cannot be a member name.
     */
    fun engineObject(index: Int): GodotObject =
        values.getOrNull(index)?.unwrapGodotObject() ?: refused(index, "OBJECT", values.getOrNull(index))

    // --- containers --------------------------------------------------------------------------
    //
    // Sixteen container getters, one per spelling the method-parameter channel declares, because the rule behind
    // each is the same function ([godot.binding.ContainerRules]) a `List<Long>` parameter runs. Two things differ
    // from a parameter, and both are consequences of there being no declaration to check on this side:
    //  * an element that is *not of the declared kind* is refused here, at the getter the handler asked for, while a
    //    parameter refuses at the dispatcher before the method body runs — `sig_arg_refused` and `err_invalid_argument`
    //    count the two places;
    //  * a container whose *walk* failed (a nested array, a dead object element) never reaches a rule at all: the read
    //    already refused it, counted `container_fail` or `obj_gone`, and `kind(0)` still answers `ARRAY`, so these
    //    getters refuse with the kind the handler saw.
    // The wrappers an object container answers are borrows of the same ids the snapshot holds, so a node freed after
    // the emission makes the wrapper answer "no longer alive" rather than reading a stale pointer.

    /** A `List<Long>` argument — the element rule a `List<Long>` parameter uses, on this emission. */
    fun longList(index: Int): List<Long> = rule(index, "ARRAY of INT") { ContainerRules.longs(it) }

    /** A `List<Double>` argument; an INT element widens, exactly as [double] does for a scalar. */
    fun doubleList(index: Int): List<Double> = rule(index, "ARRAY of FLOAT") { ContainerRules.doubles(it) }

    /** A `List<Boolean>` argument. BOOL elements only — `[1]` is not an array of true. */
    fun booleanList(index: Int): List<Boolean> = rule(index, "ARRAY of BOOL") { ContainerRules.booleans(it) }

    /** A `List<String>` argument; STRING_NAME elements arrive as text, as [string] does for a scalar. */
    fun stringList(index: Int): List<String> = rule(index, "ARRAY of STRING") { ContainerRules.texts(it) }

    /** A `List<Node>` argument: every element an alive `Node`, wrapped by id. */
    fun nodeList(index: Int): List<Node> = objects(index, "ARRAY of Node", NodeAccess::isNode) { id ->
        Node().also { wrapped -> wrapped.instanceId = id }
    }

    /** A `List<Node2D>` argument. A plain `Node` or a `Resource` element refuses the whole array. */
    fun node2DList(index: Int): List<Node2D> =
        objects(index, "ARRAY of Node2D", NodeAccess::isNode2D) { id ->
            Node2D().also { wrapped -> wrapped.instanceId = id }
        }

    /** A `List<RefCounted>` argument. The wrappers hold no reference: the engine's array owns one per element. */
    fun refCountedList(index: Int): List<RefCounted> =
        objects(index, "ARRAY of RefCounted", NodeAccess::isRefCounted) { id -> RefCounted.wrap(id) }

    /** A `List<GodotObject>` argument: every element a live engine object, whatever class it turns out to be. */
    fun objectList(index: Int): List<GodotObject> =
        objects(index, "ARRAY of Object", NodeAccess::isAlive) { id -> GodotObject.wrap(id) }

    /** A `Map<String, Long>` argument. Key order is the engine's, not the emitter's — `Dictionary` is a hash map. */
    fun longMap(index: Int): Map<String, Long> = pairs(index, "DICTIONARY of INT") { ContainerRules.longMap(it) }

    /** A `Map<String, Double>` argument. */
    fun doubleMap(index: Int): Map<String, Double> = pairs(index, "DICTIONARY of FLOAT") { ContainerRules.doubleMap(it) }

    /** A `Map<String, Boolean>` argument. */
    fun booleanMap(index: Int): Map<String, Boolean> = pairs(index, "DICTIONARY of BOOL") { ContainerRules.booleanMap(it) }

    /** A `Map<String, String>` argument. */
    fun stringMap(index: Int): Map<String, String> = pairs(index, "DICTIONARY of STRING") { ContainerRules.textMap(it) }

    /** A `Map<String, Node>` argument. */
    fun nodeMap(index: Int): Map<String, Node> =
        objectValues(index, "DICTIONARY of Node", NodeAccess::isNode) { id ->
            Node().also { wrapped -> wrapped.instanceId = id }
        }

    /** A `Map<String, Node2D>` argument. */
    fun node2DMap(index: Int): Map<String, Node2D> =
        objectValues(index, "DICTIONARY of Node2D", NodeAccess::isNode2D) { id ->
            Node2D().also { wrapped -> wrapped.instanceId = id }
        }

    /** A `Map<String, RefCounted>` argument. */
    fun refCountedMap(index: Int): Map<String, RefCounted> =
        objectValues(index, "DICTIONARY of RefCounted", NodeAccess::isRefCounted) { id ->
            RefCounted.wrap(id)
        }

    /** A `Map<String, GodotObject>` argument — [objectList]'s rule on a dictionary's values. */
    fun objectMap(index: Int): Map<String, GodotObject> =
        objectValues(index, "DICTIONARY of Object", NodeAccess::isAlive) { id -> GodotObject.wrap(id) }

    /**
     * A `Callable` argument, as a **borrow of the emission**.
     *
     * It is callable for as long as this handler runs and stops being callable when the handler returns, because the
     * Variant behind it belongs to the emitter's argument array — [godot.binding.CallableBridge.endCall] releases it
     * the way a method frame releases its own callable parameter. A handler that needs it longer calls
     * [Callable.retainFor]; a handler that stored it and calls it later gets false from [Callable.isValid] and a
     * counted `cb_stale`, never a read of freed memory.
     */
    fun callable(index: Int): Callable {
        val argument = values.getOrNull(index)
        return if (argument is SArg.CallableArg) argument.value else refused(index, "CALLABLE", argument)
    }

    /** Matrix 1.13 (P5-95) — a `Signal` argument (`GodotSignal`): a plain value, kept as long as the handler likes. */
    fun signal(index: Int): GodotSignal {
        val argument = values.getOrNull(index)
        return if (argument is SArg.SignalValue) argument.value else refused(index, "SIGNAL", argument)
    }

    override fun toString(): String = "SignalArgs(${values.joinToString(", ") { it.kind() }})"

    /** One container argument through the [rule] that matches the getter the handler called. */
    private fun <T> rule(index: Int, expected: String, apply: (List<CValue>) -> T?): T {
        val argument = values.getOrNull(index)
        val items = (argument as? SArg.Items)?.values
        val found = if (items == null) null else apply(items)
        return found ?: refused(index, expected, argument)
    }

    /** One dictionary argument, as the (key, value) pairs the read produced. */
    private fun <T> pairs(index: Int, expected: String, apply: (List<Pair<CValue, CValue>>) -> T?): T {
        val argument = values.getOrNull(index)
        val entries = (argument as? SArg.Entries)?.values
        val found = if (entries == null) null else apply(entries)
        return found ?: refused(index, expected, argument)
    }

    /** A container whose every element is an object of the class [isMember] names, then wrapped by [build]. */
    private fun <T> objects(index: Int, expected: String, isMember: (Long) -> Boolean, build: (Long) -> T): List<T> {
        val ids = rule(index, expected) { items -> ContainerRules.memberIds(items, isMember) }
        return ids.map(build)
    }

    /** A dictionary whose every **value** is an object of the class [isMember] names, then wrapped by [build]. */
    private fun <T> objectValues(index: Int, expected: String, isMember: (Long) -> Boolean, build: (Long) -> T): Map<String, T> {
        val ids = pairs(index, expected) { entries -> ContainerRules.memberValues(entries, isMember) }
        val out = LinkedHashMap<String, T>(ids.size)
        for ((name, id) in ids) out[name] = build(id)
        return out
    }

    private fun refused(index: Int, expected: String, actual: SArg?): Nothing {
        KotlinScriptType.count("sig_arg_refused")
        val found = if (actual == null) "out of range (the emission had ${values.size} argument(s))" else actual.kind()
        error("signal argument $index is $found, not $expected")
    }
}
