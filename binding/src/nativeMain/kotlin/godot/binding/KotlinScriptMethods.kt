@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.api.duplicate
import godot.api.asImage
import godot.api.asGLTFObjectModelProperty
import godot.api.AnimationLibrary
import godot.api.Material
import godot.api.Texture2D
import godot.scripting.AudioStreamParameters
import godot.scripting.CameraFeedFormats
import godot.scripting.FontFeatureOverrides
import godot.scripting.FontGlyphContours
import godot.scripting.FontSizeCacheInfo
import godot.scripting.FontSupportedFeatures
import godot.scripting.FontOpenTypeNames
import godot.scripting.FontVariationAxes
import godot.scripting.FontVariationCoordinates
import godot.scripting.FontVariationCoordinates.Coordinate
import godot.scripting.ShapedTextObjectKeys
import godot.scripting.XrSystemInfo
import godot.scripting.Callable
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.NodePath
import godot.scripting.PackedByteArray
import godot.scripting.PackedStringArray
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.PreviewMetadata
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3i
import kotlinx.cinterop.*

/**
 * M2-A/#17 — the script table's *shape*: the classes a generated table is written against, and the frame
 * object a call crosses in.
 *
 * Spike 2 answered method names inside the C-facing callbacks (`_ready` and `kotlin_ping` were written
 * out in two places). Spike 3 replaced that with a per-instance table, written by hand. This file now holds
 * only the vocabulary of that table — `ScriptClass`, `ScriptMethod`, `ScriptSignal`, `ScriptObject`,
 * `ScriptCallFrame` — because since #17 **no script's contents are written here at all**: they come from
 * Kotlin files in `binding/src/scripts/kotlin` through `binding/script-tables.gradle.kts`, which emits
 * Kotlin files in `build/generated/godotScripts` on every build.
 *
 * Measuring this made a second point clear: the engine, not the language, invokes `_ready`. Godot's
 * `Node::_notification(NOTIFICATION_READY)` runs `GDVIRTUAL_CALL(_ready)` (scene/main/node.cpp:279), and
 * for an object whose script comes from an extension that arrives here as `has_method` + `call_func`. A
 * script therefore only has to *declare* the virtual; dispatching it again from the notification callback
 * runs it twice.
 */

/** One declared argument of a script method or signal. */
internal class ScriptArg(
    val name: String,
    val type: GDExtensionVariantType,
    val enumClass: String = "",
    enumIsBitfield: Boolean = false,
    isVariant: Boolean = false,
    /** Uses the method's exact reader for an effective scalar representation in the debugger. */
    val debugRead: ((ScriptCallFrame, Int) -> CValue?)? = null,
) {
    val usage: UInt = methodValueUsage(enumClass, enumIsBitfield, isVariant)
}

private fun methodValueUsage(enumClass: String, bitfield: Boolean, isVariant: Boolean): UInt = when {
    isVariant -> PROPERTY_USAGE_DEFAULT or PROPERTY_USAGE_NIL_IS_VARIANT
    enumClass.isEmpty() -> PROPERTY_USAGE_DEFAULT
    bitfield -> PROPERTY_USAGE_DEFAULT or PROPERTY_USAGE_CLASS_IS_BITFIELD
    else -> PROPERTY_USAGE_DEFAULT or PROPERTY_USAGE_CLASS_IS_ENUM
}

internal class ScriptDebugRest(
    val name: String,
    val containerType: GDExtensionVariantType? = null,
    val read: (ScriptCallFrame, Int) -> Any?,
)

/**
 * One script-visible method: the name the engine calls, its declared signature, and the Kotlin body.
 *
 * [requiredCount] and [defaults] are the two halves of a default argument, and they are separate fields because
 * they are answered by two different things. The engine's `ScriptInstanceExtension::callp` forwards the caller's
 * `p_args/p_argcount` unchanged (core/object/script_language_extension.h:950-958), so the **call** half is
 * substituted in the generated entry (`frame.hasArgument(i)`); the **metadata** half is published in the class's
 * method list, the same way `MethodBind` publishes its own (`method_bind.h:71` reads the trailing run of the
 * parameter list — which is why the generator only accepts trailing defaults).
 *
 * [varargType] is the third shape the same forwarding rule makes this language's job rather than the engine's: a
 * `vararg` parameter collects *every* argument past the declared ones, and nothing on the engine side knows the
 * declaration ended, so the collecting loop lives in the generated entry. See [isVararg] for what that does to the
 * arity window and to the published metadata.
 */
internal class ScriptMethod(
    val name: String,
    val arguments: List<ScriptArg> = emptyList(),
    /** null means "returns nothing", which the engine sees as a NIL-typed return value. */
    val returnType: GDExtensionVariantType? = null,
    /** P5-99 — `Owner.Enum` for a script enum return, published with `CLASS_IS_ENUM`; empty otherwise. */
    val returnEnumClass: String = "",
    returnEnumIsBitfield: Boolean = false,
    returnIsVariant: Boolean = false,
    /** Lowest argument count that reaches this entry; equals [argumentCount] when nothing is defaulted. */
    val requiredCount: Int = arguments.size,
    /** The trailing defaults, one per defaulted parameter, in declaration order. */
    val defaults: List<PropValue> = emptyList(),
    /**
     * The element type of this entry's `vararg` parameter, or null when it has none.
     *
     * The parameter itself is deliberately **not** in [arguments]. That is the engine's own shape for a vararg
     * method, not a shortcut: GDScript keeps the rest parameter out of its published list and sets a flag instead
     * (`p_func->parameters` is pushed into `method_info.arguments` while `p_func->rest_parameter` only reaches
     * `method_info.flags |= METHOD_FLAG_VARARG`, modules/gdscript/gdscript_compiler.cpp:2361-2376, with the two
     * stored apart in modules/gdscript/gdscript_parser.h:880-882), and `MethodInfo(const GDExtensionMethodInfo &)`
     * copies `flags` through unchanged (core/object/method_info.h:80). Two consumers read that flag rather than the
     * width: the analyzer bounds a static call by `INT_MAX` when it is set
     * (modules/gdscript/gdscript_analyzer.cpp:1924) and the Connections dialog by `UINT_MAX`
     * (editor/scene/connections_dialog.cpp:341).
     */
    val varargType: GDExtensionVariantType? = null,
    /** Debugger-only reader for value types that require no engine ownership or call-scoped wrapper. */
    val debugRest: ScriptDebugRest? = null,
    /** P1-10 — this entry's `@Rpc` configuration, or null. See [ScriptClass.rpcConfig]. */
    val rpc: ScriptRpc? = null,
    /**
     * Where this entry is declared, as the `res://` path and 1-based line the engine's debugger reports.
     *
     * Both come from the generator, which read them off the declaration token — an inherited entry carries the
     * ancestor's file and line, because that is the body the call runs. They exist because the compiled binary's
     * own debug info can only name the *generated* table entry, so a frame recovered by unwinding would point at
     * `build/generated/godotScripts/…` instead of the author's `.kt`. See [godot.binding.ScriptDebugStack].
     */
    val sourcePath: String = "",
    val line: Int = 0,
    val completionType: String? = null,
    val invoke: (ScriptObject, ScriptCallFrame) -> Unit,
) {
    val returnUsage: UInt = methodValueUsage(returnEnumClass, returnEnumIsBitfield, returnIsVariant)

    /** Derived from the declaration, so the arity check and the published list can never disagree. */
    val argumentCount: Int get() = arguments.size

    /** Whether the last declared parameter collects everything past it. */
    val isVararg: Boolean get() = varargType != null

    /** Whether a call may legitimately arrive short of [argumentCount]. */
    val hasDefaults: Boolean get() = requiredCount < argumentCount

    /**
     * The widest call this entry answers — [argumentCount], except for a vararg entry, which has no upper bound.
     *
     * Only [resolve]'s too-many diagnostic reads it, and a name carrying a vararg entry can never reach that
     * branch: such an entry answers every count at or above its [requiredCount], so a count that misses every
     * entry under the name is necessarily below that minimum and answers too-few instead.
     */
    val maxArity: Int get() = if (isVararg) Int.MAX_VALUE else argumentCount

    /** Whether a call carrying [count] arguments is answered by this entry. */
    fun answers(count: Int): Boolean =
        if (isVararg) count >= requiredCount else count in requiredCount..argumentCount
}

/**
 * A signal the script declares — the `signal kotlin_damaged(amount: int)` line of a `Player.kt`.
 *
 * Signals are a *Script* concept, not an instance one: `GDExtensionScriptInstanceInfo3` has 26 callbacks and
 * none of them mentions a signal
 * ([gdextension_interface.h:656-676](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L656)).
 * The only channel is `ScriptExtension`'s `_get_script_signal_list` / `_has_script_signal`
 * ([core/object/script_language_extension.h:150-160](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L150)).
 */
internal class ScriptSignal(
    val name: String,
    val arguments: List<ScriptArg> = emptyList(),
    /** P5-24 — the 1-based line of the `@Signal` declaration in its `.kt`, or 0 when unknown. */
    val line: Int = 0,
)

/**
 * What a dispatch meets when it looks a name up *with* the argument count the call carried.
 *
 * Three answers because the engine's `Callable::CallError` has three different codes for them: an undeclared name
 * is `INVALID_METHOD`, a short call is `TOO_FEW_ARGUMENTS` and a long one `TOO_MANY_ARGUMENTS` — and collapsing
 * the last two into the first would turn a "call it with at least 1 argument" diagnostic into "no such method".
 */
internal sealed class ArityAnswer {
    class Found(val method: ScriptMethod) : ArityAnswer()

    /** The name is declared; no entry answers [count]. [min] is the too-few `expected`, [max] the too-many one. */
    class OutOfWindow(val min: Int, val max: Int) : ArityAnswer()

    object Absent : ArityAnswer()
}

/**
 * The engine-facing mirror of a [ScriptClass]'s methods: one scene-lifetime `GDExtensionMethodInfo` array.
 *
 * Same ownership contract as the property table — `ScriptInstanceExtension::get_method_list` copies every
 * element into a `MethodInfo` and then calls `free_method_list_func(instance, minfo, mcount)`
 * ([core/object/script_language_extension.h:913-928](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L913)),
 * so a per-class table plus a counting free callback is legal.
 *
 * Two shapes matter. `return_value` is a `GDExtensionPropertyInfo` **by value**
 * ([gdextension_interface.h:218-231](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L218)),
 * not a pointer, and `MethodInfo(const GDExtensionMethodInfo &)` reads `default_arguments[j]` as live Variants
 * ([core/object/method_info.h:77-89](file:///Users/brian/projects/MMORPG/godot/core/object/method_info.h#L77))
 * ⇒ the count is only ever published together with the block that backs it, and the block is spaced by the
 * engine's own `sizeof(Variant)` rather than by this binding's slot width. The return value's own `name` is
 * empty, which is what a `PropertyInfo(Variant::Type)` makes it in the engine.
 */
internal class MethodInfoTable(private val methods: List<ScriptMethod>) {
    private val nameRefs = methods.map { cachedStringName(it.name) }
    private val argumentNameRefs = methods.map { method -> method.arguments.map { cachedStringName(it.name) } }
    private val argumentClassRefs = methods.map { method -> method.arguments.map { cachedStringName(it.enumClass) } }
    private val returnClassRefs = methods.map { cachedStringName(it.returnEnumClass) }

    /** Shared by every empty `class_name` and every return value name — both are the same interned `StringName("")`. */
    private val emptyName = cachedStringName("")

    /**
     * One argument array per method, in the same order as [methods]; null where the method takes nothing,
     * because `MethodInfo(const GDExtensionMethodInfo &)` never reads `arguments` when the count is 0
     * (core/object/method_info.h:81-83).
     */
    private val argumentArrays: List<CArrayPointer<GDExtensionPropertyInfo>?> =
        methods.mapIndexed { methodIndex, method ->
            method.arguments.takeIf { it.isNotEmpty() }?.let { arguments ->
                nativeHeap.allocArray<GDExtensionPropertyInfo>(arguments.size).also { array ->
                    for (argumentIndex in arguments.indices) {
                        val argument = arguments[argumentIndex]
                        val slot = array[argumentIndex]
                        slot.type = argument.type
                        slot.name = argumentNameRefs[methodIndex][argumentIndex].address
                        slot.class_name = argumentClassRefs[methodIndex][argumentIndex].address
                        slot.hint = PROPERTY_HINT_NONE
                        slot.hint_string = emptyString()
                        slot.usage = argument.usage
                    }
                }
            }
        }

    /**
     * One default-value block per method that has defaults, in the same order as [methods]; null where it has none.
     *
     * The block is `defaults.size * engineVariantLongs` longs, and each Variant starts where the *engine's* stride
     * says, not where a [VariantSlot] would — the consumer indexes the field as an inline array of Variants. The table owns the
     * blocks and destroys each constructed value with the same stride at SCENE teardown.
     *
     * Nothing is published when the witness has not answered ([engineVariantLongs] is 0) rather than guessing a
     * stride: `default_argument_count` stays 0 and the call site still substitutes the value, so a metadata miss
     * is a listing gap and not a misread array.
     */
    private val defaultStride = engineVariantLongs
    private val defaultBlocks: List<CPointer<COpaquePointerVar>?> = run {
        val stride = defaultStride
        if (stride == 0L) return@run methods.map { null }
        methods.map { method ->
            method.defaults.takeIf { it.isNotEmpty() }?.let { defaults ->
                val block = nativeHeap.allocArray<LongVar>(defaults.size * stride.toInt())
                for (index in defaults.indices) {
                    val slot = (block + index * stride)!!.reinterpret<COpaquePointerVar>()
                    if (!defaults[index].writeInto(slot)) {
                        for (prior in 0 until index) {
                            Gd.variantDestroy?.invoke((block + prior * stride)!!)
                        }
                        nativeHeap.free(block)
                        return@let null
                    }
                }
                block.reinterpret()
            }
        }
    }

    val count: UInt = methods.size.toUInt()
    val array: CArrayPointer<GDExtensionMethodInfo> =
        nativeHeap.allocArray<GDExtensionMethodInfo>(methods.size.coerceAtLeast(1))

    fun release() {
        for ((index, block) in defaultBlocks.withIndex()) {
            if (block == null) continue
            for (offset in 0 until methods[index].defaults.size) {
                Gd.variantDestroy?.invoke((block.reinterpret<LongVar>() + offset * defaultStride)!!)
            }
            nativeHeap.free(block)
        }
        argumentArrays.forEach { if (it != null) nativeHeap.free(it) }
        nativeHeap.free(array)
    }

    init {
        for (index in methods.indices) {
            val method = methods[index]
            val slot = array[index]
            slot.name = nameRefs[index].address
            slot.return_value.type = method.returnType ?: GDEXTENSION_VARIANT_TYPE_NIL
            slot.return_value.name = emptyName.address
            slot.return_value.class_name = returnClassRefs[index].address
            slot.return_value.hint = PROPERTY_HINT_NONE
            slot.return_value.hint_string = emptyString()
            slot.return_value.usage = method.returnUsage
            slot.flags =
                (if (method.isVararg) METHOD_FLAGS_DEFAULT or METHOD_FLAG_VARARG else METHOD_FLAGS_DEFAULT).toUInt()
            slot.id = 0
            slot.argument_count = method.arguments.size.toUInt()
            slot.arguments = argumentArrays[index]
            val block = defaultBlocks[index]
            slot.default_argument_count =
                if (method.hasDefaults && block != null) method.defaults.size.toUInt() else 0u
            slot.default_arguments = block
        }
    }
}

/**
 * A compiled script class as the language sees it. `newState` runs once per attached instance, which is
 * what makes state per-instance rather than per-`KotlinScript` object.
 */
/** Matrix 5.5 — one debugger member row for a plain field: its name, its 1-based declaration line, its reader. */
internal class ScriptDebugField(
    val name: String, val line: Int, val read: (ScriptObject) -> PropValue?, val computed: Boolean = false,
    val engineReadable: Boolean = false,
)

internal class ScriptClass(
    val name: String,
    /**
     * The engine class an owner must derive from, straight from the user's declared Kotlin base: `Node2D` for
     * `: Node2D()`, `Object` for `: GodotScript()` (which is how a script attaches to a `Resource` too).
     * `_get_instance_base_type` answers this and `_instance_create` refuses an owner that is not one.
     */
    val baseType: String,
    private val methods: List<ScriptMethod>,
    val properties: List<ScriptProperty> = emptyList(),
    val signals: List<ScriptSignal> = emptyList(),
    val newState: (className: String, instanceId: Long) -> ScriptObject,
    /**
     * P1-8 — the global name `@GlobalClass` publishes, or null. It is the class's own name, answered by
     * `Script::get_global_name` and by the language's `get_global_class_name(path)` — the second is the one the
     * editor's filesystem scan registers a global class through (editor/file_system/editor_file_system.cpp:2098).
     */
    val globalName: String? = null,
    /** P1-8 — the `@Icon` path (`Script::get_class_icon_path` and the global-class answer's `icon_path`), or empty. */
    val iconPath: String = "",
    /**
     * P1-9 — `@Tool`. `Script::is_tool` answers it, the global-class answer carries it, and `_can_instantiate` lets a
     * tool script build a real instance in the editor where every other script gets a placeholder — the same rule
     * GDScript applies (`GDScript::can_instantiate`: `valid && (tool || ScriptServer::is_scripting_enabled())`).
     */
    val isTool: Boolean = false,
    /** P5-41 — the `res://` path of the parent script class's file, or empty for a class on an engine base. */
    val parentPath: String = "",
    /** Matrix 5.7 — this class's own `res://` file: the source of a constructor or closure fault on the Errors page. */
    val sourcePath: String = "",
    /** Matrix 5.5 — plain public scalar fields, listed by the debugger after the exports; never written. */
    val debugFields: List<ScriptDebugField> = emptyList(),
    /**
     * Matrix 1.12 (P5-99) — the script's constants: every plain `enum class` declared in its file, as GDScript's
     * `enum Stance { IDLE, GUARD, CHARGE }` is a constant `Stance = { "IDLE": 0, … }` of its script
     * (`Script.get_script_constant_map`, and what GDScript's analyzer resolves `Loadout.Stance` through).
     */
    val constants: Map<String, List<String>> = emptyMap(),
    val qualifiedName: String = name,
    /** SHA-256 of the authored UTF-8 source with CRLF normalized to LF. */
    val sourceDigest: String = "",
) {
    /** StringNames built once per method: `stringNameEquals` allocates two Variants per comparison. */
    private val nameRefs by SceneSlot { methods.map { cachedStringName(it.name) } }
    val completionMethods: List<String> by lazy { methods.map { it.name }.distinct() }

    fun completionPropertyType(name: String): String? =
        properties.singleOrNull { it.name == name }?.completionType

    fun completionReturnType(name: String, count: Int): String? =
        methods.filter { it.name == name && (count >= it.requiredCount && (it.isVararg || count <= it.argumentCount)) }
            .map { it.completionType }.distinct().singleOrNull()

    fun completionLocation(name: String): CompletionLocation? {
        val candidates = buildList {
            methods.filter { it.name == name && it.line > 0 && it.sourcePath.isNotEmpty() }
                .forEach { add(CompletionLocation(it.sourcePath, it.line)) }
            properties.filter { it.name == name && it.line > 0 && it.ownerPath.isNotEmpty() }
                .forEach { add(CompletionLocation(it.ownerPath, it.line)) }
        }
        return candidates.distinct().singleOrNull()
    }

    private val propertyRefs by SceneSlot { properties.map { cachedStringName(it.name) } }
    private val signalRefs by SceneSlot { signals.map { cachedStringName(it.name) } }

    /** The engine-facing mirror of [properties]; built on first use because it allocates outside the heap. */
    private val propertyInfo: PropertyInfoTable by SceneSlot(PropertyInfoTable::release) { PropertyInfoTable(withScriptCategories(properties, includeLeaf = false)) }

    /** Matrix 2.4 — [properties] with a section header per declaring script, for the engine's property lists. */
    val listedProperties: List<ScriptProperty> by lazy { withScriptCategories(properties) }

    /**
     * The subset of [properties] whose declared type can name a `RefCounted`, which is the set
     * [godot.binding.PropertyRefs.reconcile] reads back after a dispatch into user code.
     *
     * Computed once per class rather than per call, because the answer comes from the table and never changes: a
     * class with no resource export carries an empty list and its calls skip the reconcile entirely. See
     * [godot.binding.ScriptProperty.holdsReferences] for why the declared spelling is enough to decide it.
     */
    val refBearingProperties: List<ScriptProperty> = properties.filter { it.holdsReferences }

    /** The engine-facing mirror of [methods]; same lazy discipline, and the same scene-lifetime contract. */
    private val methodInfo: MethodInfoTable by SceneSlot(MethodInfoTable::release) { MethodInfoTable(methods) }

    /**
     * The first entry under this name — the answer for the channels that have no argument count to ask with.
     *
     * With an overload set in the class it is *a* match rather than *the* match, which is why the callers that
     * publish an arity from it count [nameMatches] alongside: the engine's own
     * `Script::get_script_method_argument_count` is keyed by name alone
     * ([core/object/script_language.cpp:122-136](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L122)),
     * so a language cannot do better than answer for one of them and say so.
     */
    fun lookup(name: GDExtensionConstStringNamePtr?): ScriptMethod? {
        if (name == null) return null
        for (index in methods.indices) {
            if (stringNameEquals(name, nameRefs[index].address)) return methods[index]
        }
        return null
    }

    /** How many entries carry this name. More than one is an overload set. */
    fun nameMatches(name: GDExtensionConstStringNamePtr?): Int {
        if (name == null) return 0
        var hits = 0
        for (index in methods.indices) {
            if (stringNameEquals(name, nameRefs[index].address)) hits++
        }
        return hits
    }

    /**
     * What a call asking for [name] with [count] arguments meets, in one scan.
     *
     * The generator guarantees two same-name entries never share a call count, so at most one window can hold the
     * count; [ArityAnswer.OutOfWindow] still reports the union of every window under the name because that is what
     * the engine's two diagnostics need — GDScript answers too-few with `_argument_count - _default_arg_count`
     * and too-many with `_argument_count` (modules/gdscript/gdscript_vm.cpp:526-534), which are exactly this
     * window's ends. A vararg entry contributes an unbounded upper end ([ScriptMethod.maxArity]), which the
     * too-many branch can never print — see that property for why.
     */
    fun resolve(name: GDExtensionConstStringNamePtr?, count: Int): ArityAnswer {
        if (name == null) return ArityAnswer.Absent
        var foundMin = -1
        var foundMax = -1
        for (index in methods.indices) {
            if (!stringNameEquals(name, nameRefs[index].address)) continue
            val method = methods[index]
            if (method.answers(count)) return ArityAnswer.Found(method)
            if (foundMin < 0) {
                foundMin = method.requiredCount
                foundMax = method.maxArity
            } else {
                foundMin = minOf(foundMin, method.requiredCount)
                foundMax = maxOf(foundMax, method.maxArity)
            }
        }
        return if (foundMin < 0) ArityAnswer.Absent else ArityAnswer.OutOfWindow(foundMin, foundMax)
    }

    fun contains(name: GDExtensionConstStringNamePtr?): Boolean = lookup(name) != null

    private val namedReaders = debugFields.filter { it.engineReadable }
    fun namedReader(name: GDExtensionConstStringNamePtr?): ScriptDebugField? =
        if (name == null) null else namedReaders.firstOrNull { stringNameEquals(name, cachedStringName(it.name).address) }

    fun lookupProperty(name: GDExtensionConstStringNamePtr?): ScriptProperty? {
        if (name == null) return null
        for (index in properties.indices) {
            if (stringNameEquals(name, propertyRefs[index].address)) return properties[index]
        }
        return null
    }

    fun propertyList(): PropertyInfoTable = propertyInfo

    fun methodList(): MethodInfoTable = methodInfo

    fun hasSignal(name: GDExtensionConstStringNamePtr?): Boolean {
        if (name == null) return false
        for (index in signals.indices) {
            if (stringNameEquals(name, signalRefs[index].address)) return true
        }
        return false
    }

    /**
     * [hasSignal]'s answer with the declaration attached — the shape the attribute channel needs, because
     * `obj.kotlin_renamed` in GDScript has to be given back the signal's own name, not a yes/no.
     */
    fun lookupSignal(name: GDExtensionConstStringNamePtr?): ScriptSignal? {
        if (name == null) return null
        for (index in signals.indices) {
            if (stringNameEquals(name, signalRefs[index].address)) return signals[index]
        }
        return null
    }

    /**
     * [hasSignal] for a name the caller already holds as text — the emitting side, which never sees a StringName.
     *
     * `Object::emit_signalp` answers `ERR_UNAVAILABLE` for a declared signal that has no connections yet, because
     * the engine only creates the `SignalData` slot on the first `connect` (object.cpp:1274-1281 with 1600-1616),
     * and that is the same code it answers for a signal nobody declared. The declaration is the only thing that
     * tells the two apart, and this layer holds it.
     */
    fun declaresSignal(name: String): Boolean = signals.any { it.name == name }

    /**
     * The `_get_script_signal_list` answer: one `MethodInfo`-shaped dictionary per declared signal.
     *
     * Built per call rather than cached, because the value it carries is a set of temporary Variants —
     * caching would mean engine-owned storage with no owner, and this is not a hot path (the two consumers
     * are `Object::get_signal_list`, via `Script::get_script_signal_list`
     * [core/object/object.cpp:1505-1513](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1505),
     * and `Script.get_script_signal_list`, bound directly at
     * [core/object/script_language.cpp:180](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L180)).
     */
    fun signalValues(): List<CValue> = signals.map { signal ->
        methodDict(
            name = signal.name,
            arguments = signal.arguments.map { argument ->
                propertyDict(argument.name, argument.type, usage = argument.usage.toLong(), className = argument.enumClass)
            },
            // A signal has no return value; `MethodInfo::operator Dictionary` still writes the field, and
            // GDScript's signal MethodInfo leaves the type at NIL.
            returnType = GDEXTENSION_VARIANT_TYPE_NIL,
        )
    }

    /**
     * The `_get_script_method_list` answer — the Script-level twin of [methodList], in the dictionary shape
     * `MethodInfo::operator Dictionary` writes.
     *
     * It is a `GDVIRTUAL0RC_REQUIRED`
     * ([core/object/script_language_extension.h:178](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L178)),
     * so a language that leaves it empty is claiming its script defines no methods while its instances list
     * seven; GDScript's own answer includes engine overrides like `_ready`, so this mirror does too.
     */
    /**
     * P1-10 — `Script::get_rpc_config`: `{method_name: {rpc_mode, transfer_mode, call_local, channel}}` for every entry
     * that carries `@Rpc`, or null when none does (NIL is the parser's "no configuration", :76-78). A name with several
     * entries answers once: the network call carries a name, and the configuration belongs to the name.
     */
    fun rpcConfig(): CValue? {
        val entries = methods.filter { it.rpc != null }.distinctBy { it.name }.map { method ->
            val rpc = method.rpc!!
            method.name to CValue.Entries(
                listOf(
                    "rpc_mode" to CValue.Number(rpc.mode.toLong()),
                    "transfer_mode" to CValue.Number(rpc.transferMode.toLong()),
                    "call_local" to CValue.Flag(rpc.callLocal),
                    "channel" to CValue.Number(rpc.channel.toLong()),
                ),
            )
        }
        return if (entries.isEmpty()) null else CValue.Entries(entries)
    }

    fun methodValues(): List<CValue> = methods.map { method ->
        methodDict(
            name = method.name,
            arguments = method.arguments.map { argument ->
                propertyDict(argument.name, argument.type, usage = argument.usage.toLong(), className = argument.enumClass)
            },
            returnType = method.returnType ?: GDEXTENSION_VARIANT_TYPE_NIL,
            returnEnumClass = method.returnEnumClass,
            returnUsage = method.returnUsage,
            // The Script-level list has to carry the same VARARG bit the instance list does: GDScript's analyzer
            // reads *this* channel for a typed call and bounds it by INT_MAX only when the flag is set
            // (modules/gdscript/gdscript_analyzer.cpp:1924).
            flags = if (method.isVararg) METHOD_FLAGS_DEFAULT or METHOD_FLAG_VARARG else METHOD_FLAGS_DEFAULT,
            // The same values [methodList] publishes as Variants, in the shape `MethodInfo::operator Dictionary`
            // writes: the two channels are read by different consumers (the Script-level list by GDScript's parser
            // and the debugger, the instance list by `Object.get_method_list`) and have to agree.
            defaultArgs = method.defaults.map { value -> defaultCValue(value) },
        )
    }
}

/**
 * P1-10 — one `@Rpc`, in the four keys `SceneRPCInterface::_parse_rpc_config` reads
 * (modules/multiplayer/scene_rpc_interface.cpp:92-95).
 */
internal class ScriptRpc(val mode: Int, val transferMode: Int, val callLocal: Boolean, val channel: Int)

/**
 * A published default in dictionary form.
 *
 * Only the four families the generator accepts reach here, and the fall-through is `Nil` rather than a crash
 * because a metadata channel must not take the engine down: the call-site substitution in the generated entry is
 * the half that actually runs, and it has no idea this list exists.
 */
private fun defaultCValue(value: PropValue): CValue = when (value) {
    is IntValue -> CValue.Number(value.value)
    is FloatValue -> CValue.Decimal(value.value)
    is BoolValue -> CValue.Flag(value.value)
    is StringValue -> CValue.Text(value.value)
    else -> CValue.Nil
}

/**
 * Per-instance Kotlin state — the object the dispatch layer holds, one per owner, keyed by the owner's id.
 *
 * Since #17 the *script's* state lives one level down: the generated holder wraps an instance of the
 * compiled user class, and every table entry reaches the user through it. What stays here is only what the
 * binding itself needs — identity, and the read-back channel.
 */
internal open class ScriptObject(val scriptName: String, val instanceId: Long) {
    // Borrowed, never owned. Only KotlinScriptType accesses this under BindingLock.
    internal var debuggerInstance: GDExtensionScriptInstancePtr? = null
    internal var debuggerData: GDExtensionScriptInstanceDataPtr? = null

    open val scriptUser: godot.scripting.GodotScript? get() = null

    /**
     * The reference tickets each exported property currently holds, keyed by property name.
     *
     * Written by [godot.binding.PropertyRefs] and read by nothing else in the binding; [OwnedRefs.releaseAll] is
     * what gives the references back when this instance dies, because the tickets are registered against the same
     * owner identity. Mutated under [BindingLock] only for the map itself — `RefCounted.unreference` runs after the
     * lock is dropped, since it can free an object and reenter the language.
     */
    internal val propertyLeases = HashMap<String, MutableList<Long>>()

    /**
     * The string the acceptance drivers read through `script.instance_state(id)`.
     *
     * The generated holder overrides this with the script's own `kotlin_state()`, so the registry channel and
     * the dispatched channel are the *same code*, not two implementations that happen to agree — which is
     * what turns phase1e's S3-c into an assertion about instance lookup rather than about string builders.
     */
    open fun snapshot(): String = "id=$instanceId script=$scriptName"
}

/**
 * One engine→Kotlin call. The C shapes stay inside this class so the bodies in the table read like
 * ordinary Kotlin.
 */
internal class ScriptCallFrame(
    private val args: CPointer<GDExtensionConstVariantPtrVar>?,
    val argumentCount: Long,
    private val rReturn: GDExtensionVariantPtr?,
    private val rError: CPointer<GDExtensionCallError>?,
) {
    /**
     * The borrow ids this frame handed out, and nothing else. A `Callable` argument is a pointer into *this call's*
     * argument array, so it is this frame's job to expire it — and only its own: a nested dispatch from a handler
     * (a callback that calls back into Kotlin) ends its own frame while this one is still running, and a shared
     * "clear every borrow" registry would invalidate a pointer that is still live. See
     * [godot.binding.CallableBridge.endCall].
     */
    private val borrowIds = mutableListOf<Long>()
    private var debugCollections: MutableMap<Int, Any>? = null

    /** Use the value already converted for this body. These generated entries admit detached collections only. */
    fun bindDebugCollection(index: Int, value: Any?) {
        if (value == null) return
        val resolved = debugCollections ?: HashMap<Int, Any>().also { debugCollections = it }
        resolved[index] = value
    }

    fun debugCollectionArgument(index: Int, type: GDExtensionVariantType, read: () -> Any?): CValue {
        debugCollections?.get(index)?.let { return snapshotDebugCollection(it) }
        if (isNilArg(index)) return CValue.Nil
        val size = debugCollectionSize(index, type) ?: return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
        if (size > MAX_DEBUG_COLLECTION_ITEMS) return debugDisplayPlaceholder(DEBUG_COLLECTION_TOO_LARGE)
        val value = read() ?: return debugDisplayPlaceholder(DEBUG_COLLECTION_UNAVAILABLE)
        return snapshotDebugCollection(value)
    }

    fun debugValueRowsArgument(
        index: Int,
        type: GDExtensionVariantType,
        nullableCells: Boolean,
        read: (GDExtensionConstVariantPtr?, Boolean) -> CValue,
        snapshot: (Any) -> CValue = ::snapshotDebugCollection,
    ): CValue {
        debugCollections?.get(index)?.let { return snapshot(it) }
        if (isNilArg(index)) return CValue.Nil
        return read(containerArgument(index, type), nullableCells)
    }

    /**
     * Whether the caller supplied argument [index], as opposed to leaving it to the declaration's default.
     *
     * This is the whole reason the generated entry can honour a default at all: `ScriptInstanceExtension::callp`
     * forwards `p_args/p_argcount` untouched (core/object/script_language_extension.h:950-958), so a short call
     * arrives as a short frame and nothing else in the engine knows which parameters the caller meant to omit.
     * Reading `arguments[i]` past that count would be reading unowned memory — every typed reader here
     * bound-checks for exactly this reason, and [hasArgument] is the question they answer *before* reading.
     */
    fun hasArgument(index: Int): Boolean = index >= 0 && index.toLong() < argumentCount

    /**
     * Whether the caller *supplied* argument [index] and supplied it as NIL — GDScript's `null`.
     *
     * Only a declared nullable object parameter (`Node?`, P1-6) asks this, and it asks before the class-checked
     * reader, because the two refusals the reader answers with null — "not this class" and "a freed object" — must
     * stay refusals: only an actual NIL Variant is the caller's `null`. An omitted argument is not NIL; that is
     * [hasArgument]'s question, and the default's.
     */
    fun isNilArg(index: Int): Boolean {
        val arguments = args ?: return false
        if (index < 0 || index.toLong() >= argumentCount) return false
        val value = arguments[index.toLong()] ?: return false
        val type = variantTypeOf(value)
        // P5-196 — an OBJECT Variant that holds no object (instance id 0) is the engine's null too: a `Ref<Resource>()`
        // argument (EditorScenePostImportPlugin._internal_process's `resource` for a node, resource_importer_scene.cpp
        // :1519) or a GDScript `get_node_or_null` miss arrives that way, and GDScript's typed parameters take it as null.
        // The same rule the container walk already applies (containerElement: OBJECT with id 0 reads as Nil). An object
        // that died keeps its non-zero id and is still refused; non-null parameters never ask this question.
        val nullObject = type == GDEXTENSION_VARIANT_TYPE_OBJECT && Gd.variantGetObjectInstanceId?.invoke(value)?.toLong() == 0L
        if (type != GDEXTENSION_VARIANT_TYPE_NIL && !nullObject) return false
        KotlinScriptType.count("arg_reads")
        KotlinScriptType.count("nil_args")
        return true
    }

    /**
     * Reads one argument as an engine int. INT's `PtrToArg::EncodeT` is int64 (spike 1) and
     * `get_variant_to_type_constructor(INT)` is `VariantTypeConstructor<int64_t>::type_from_variant`
     * (core/extension/gdextension_interface.cpp:649-654, core/variant/variant_internal.h:1001-1004),
     * so an 8-byte destination is the whole job. A type mismatch answers null and the caller reports
     * `INVALID_ARGUMENT` rather than reinterpreting a Variant it does not hold.
     */
    /**
     * P5-14 — a script `enum class` argument: the engine INT read as the entry with that ordinal. An INT outside
     * `0 until entries.size` is refused like a wrong Variant type, so the body never sees a value its enum lacks.
     */
    fun <E : Enum<E>> enumArg(index: Int, entries: List<E>): E? {
        val raw = longArg(index) ?: return null
        return if (raw >= 0L && raw < entries.size.toLong()) entries[raw.toInt()] else null
    }

    /** P5-30 — a declared `Int`: an INT inside Int's range; outside it the argument is refused, never truncated. */
    fun intArg(index: Int): Int? = longArg(index)?.takeIf { it >= Int.MIN_VALUE.toLong() && it <= Int.MAX_VALUE.toLong() }?.toInt()

    /** Matrix 2.6 — a declared `Short`/`Byte`: [intArg]'s rule at that width (out of range is refused). */
    fun shortArg(index: Int): Short? = longArg(index)?.takeIf { it >= Short.MIN_VALUE.toLong() && it <= Short.MAX_VALUE.toLong() }?.toShort()

    fun byteArg(index: Int): Byte? = longArg(index)?.takeIf { it >= Byte.MIN_VALUE.toLong() && it <= Byte.MAX_VALUE.toLong() }?.toByte()

    /** Matrix 2.6 (P5-86) — unsigned parameters: a negative or too-large INT is refused, never wrapped. */
    fun uintArg(index: Int): UInt? = longArg(index)?.takeIf { it in 0L..UInt.MAX_VALUE.toLong() }?.toUInt()

    fun ushortArg(index: Int): UShort? = longArg(index)?.takeIf { it in 0L..UShort.MAX_VALUE.toLong() }?.toUShort()

    fun ubyteArg(index: Int): UByte? = longArg(index)?.takeIf { it in 0L..UByte.MAX_VALUE.toLong() }?.toUByte()

    fun ulongArg(index: Int): ULong? = longArg(index)?.takeIf { it >= 0L }?.toULong()

    /** P5-30 — a declared `Float`: [doubleArg]'s rule, narrowed to single precision as C#'s `float` is. */
    fun floatArg(index: Int): Float? = doubleArg(index)?.toFloat()

    fun longArg(index: Int): Long? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_INT) return null
        val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return null
        return memScoped {
            val out = alloc<LongVar>()
            fromVariant.invoke(out.ptr, value)
            KotlinScriptType.count("arg_reads")
            out.value
        }
    }

    /**
     * A text argument, accepting both STRING and STRING_NAME. The Inspector hands `_get_property_warning` a
     * StringName-valued Variant (editor/inspector/editor_inspector.cpp:309-315) while a GDScript driver
     * naturally writes a String (`phase1j.gd:214`'s `callv(…, ["lives"])`), and a script has no `StringName`
     * type to declare — so the boundary reader has to be the tolerant one or one of the two callers gets
     * `INVALID_ARGUMENT`. `variant_stringify` renders either to text losslessly.
     */
    fun stringArg(index: Int): String? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val type = variantTypeOf(value)
        if (type != GDEXTENSION_VARIANT_TYPE_STRING_NAME && type != GDEXTENSION_VARIANT_TYPE_STRING) return null
        KotlinScriptType.count("arg_reads")
        return variantText(value)
    }

    /**
     * A FLOAT argument as a Kotlin `Double`. FLOAT's `EncodeT` is `double` (§3.1 width table), so this is the
     * same 8-byte read the property channel does. Declaring a Kotlin `Float` in a script is *rejected by the
     * generator* rather than silently widened or narrowed: the engine has no 32-bit float in its Variant set.
     *
     * INT is also accepted and converted: §0.4 第 7 条's controlled coercion — `5` (INT) arriving at a
     * `Double` parameter becomes `5.0`. The engine's `Variant` carries the source type, and
     * `variantToTypeConstructor` does not convert widths, so the read path branches on the incoming type
     * and widens manually. Out-of-range values are *not* rejected here: the property channel pairs with
     * the `PROPERTY_HINT_RANGE` metadata (task #21) for range enforcement, while a method argument has no
     * range to check against.
     */
    fun doubleArg(index: Int): Double? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val incoming = variantTypeOf(value)
        return memScoped {
            when (incoming) {
                GDEXTENSION_VARIANT_TYPE_FLOAT -> {
                    val out = alloc<DoubleVar>()
                    val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return null
                    fromVariant.invoke(out.ptr, value)
                    KotlinScriptType.count("arg_reads")
                    out.value
                }
                GDEXTENSION_VARIANT_TYPE_INT -> {
                    val out = alloc<LongVar>()
                    val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return null
                    fromVariant.invoke(out.ptr, value)
                    KotlinScriptType.count("arg_reads")
                    out.value.toDouble()
                }
                else -> null
            }
        }
    }

    /** A BOOL argument; BOOL crosses as one byte (spike 1, §3.1 width table), so the destination is a UByte. */
    fun boolArg(index: Int): Boolean? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val result = variantReadBoolean(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return result
    }

    /**
     * An OBJECT argument's instance id, or null when the Variant is not an object, is NIL, or names an
     * object that is gone.
     *
     * The id comes from `variant_get_object_instance_id`, which reads `ObjData::id`
     * ([core/variant/variant.cpp:1549-1557](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1549))
     * and never touches the pointer sitting next to it. That is the whole reason this read does not use
     * `variant_get_ptr_from_type_constructor(OBJECT)`: `Variant::operator Object *()` answers `ObjData::obj` raw
     * ([core/variant/variant.cpp:2056-2062](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2056))
     * and 4.8-beta2 has nothing that clears it when the object dies — `Object` keeps no list of the Variants that
     * point at it, and `Variant::_clear_internal`'s OBJECT branch only unreferences what the Variant itself held
     * ([core/variant/variant.cpp:1395,1445-1451](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1395)).
     * So an argument array that outlives its object — GDScript keeping the array, or a deferred emission — carries
     * a dangling pointer, and asking that pointer for *its* id (`object_get_instance_id`) is a use-after-free read
     * on the way to the answer. Reading the id first makes liveness a `ObjectDB` lookup, exactly like
     * [godot.scripting.Godot.isAlive], and a gone object is refused as `obj_gone` before any address is formed.
     *
     * The id, not a pointer, is what crosses into the Kotlin wrapper: `Node` holds an id and re-validates it on
     * every call, so a wrapper cannot outlive its object by accident. The wrapper is still a **borrow** — no
     * reference is taken on either side, which is the documented rule for an argument.
     */
    private fun objectArgId(index: Int): Long? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_OBJECT) return null
        val id = liveObjectId(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return id
    }

    /** A declared `Node` parameter: any engine Node, borrowed. */
    fun nodeArg(index: Int): Node? =
        objectArgId(index)?.takeIf { NodeAccess.isNode(it) }?.let { Node().also { wrapped -> wrapped.instanceId = it } }

    /**
     * A declared `Node2D` parameter. A 3D node or a Resource answers null, which the generated table turns
     * into `INVALID_ARGUMENT` with expected type OBJECT — the class distinction is Kotlin's compile-time
     * check at the call site and this runtime check, never a silent reinterpretation.
     */
    fun node2DArg(index: Int): Node2D? =
        objectArgId(index)?.takeIf { NodeAccess.isNode2D(it) }?.let { Node2D().also { wrapped -> wrapped.instanceId = it } }

    /**
     * A declared `RefCounted` parameter — the mirror image of [node2DArg]: a Node or a plain Object answers null,
     * because `is_ref_counted` is the engine's own distinction
     * ([core/object/ref_counted.h:48](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.h#L48)),
     * not a convention of this binding.
     *
     * The wrapper is **borrowed**. Reading an OBJECT Variant through `type_from_variant` takes no reference
     * (see [objectArgId]'s note on `Variant::operator Object *`), so the caller's Variant keeps owning the object
     * for the length of the call; a script that wants to keep it calls
     * [godot.scripting.RefCounted.retainFor].
     */
    fun refCountedArg(index: Int): RefCounted? =
        objectArgId(index)?.takeIf { NodeAccess.isRefCounted(it) }?.let { RefCounted.wrap(it) }

    /**
     * A declared `Callable` parameter: the caller's own Variant, taken by address and registered as a *borrow*
     * belonging to this frame.
     *
     * No copy is made — that is what [godot.scripting.Callable.retainFor] is for — so this wrapper is only
     * meaningful while the engine's `call_func` has the argument array alive, and [endCall] ends it. A script that
     * keeps the wrapper and calls it later gets a refused call, never a read of the caller's stack.
     */
    /**
     * Matrix 2.14 (P5-70) — a declared `Any?` parameter: the Variant read as its Kotlin value by the same mapping a
     * signal argument uses (scalars, text, StringName, NodePath, RID, math structs, objects, containers). A Callable is
     * borrowed for this call like a `Callable` parameter. Null for a Variant this boundary cannot carry, which the
     * generated call site refuses as an invalid argument (a NIL never gets here: it is Kotlin's `null`).
     */
    fun variantArg(index: Int): Any? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        KotlinScriptType.count("arg_reads")
        val read = readSignalArgument(value, borrowIds)
        if (read is SArg.Unsupported) return null
        if (read is SArg.CallableArg) return read.value
        return runCatching { variantValue(read) { "argument $index" } }.getOrNull()
    }

    /** AnimationMixer may apply whole nested state dictionaries to a discrete keyed target property. */
    fun animationKeyValueArg(index: Int): Any? {
        val arguments = args ?: return null
        if (!hasArgument(index)) return null
        val detached = readAnimationKeyDictionary(arguments[index.toLong()]) ?: return variantArg(index)
        KotlinScriptType.count("arg_reads")
        return detached
    }

    /** Preserve the original unsupported Dictionary, including its schema, and continue the native blend. */
    fun returnOriginalAnimationKeyDictionary(index: Int): Boolean {
        val arguments = args ?: return false
        if (!hasArgument(index) || argumentCount != 5L ||
            variantTypeOf(arguments[3L]) != GDEXTENSION_VARIANT_TYPE_INT ||
            variantTypeOf(arguments[4L]) != GDEXTENSION_VARIANT_TYPE_INT
        ) return false
        val original = arguments[index.toLong()] ?: return false
        if (variantTypeOf(original) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return false
        val copy = Gd.variantNewCopy ?: return false
        copy.invoke(rReturn, original)
        ok(rError)
        return true
    }

    /** Matrix 1.13 — a declared `GodotSignal` parameter: a SIGNAL Variant only (no conversion from anything else). */
    fun signalArg(index: Int): godot.scripting.GodotSignal? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        KotlinScriptType.count("arg_reads")
        return SignalBridge.read(value)
    }

    fun callableArg(index: Int): Callable? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_CALLABLE) return null
        val id = CallableBridge.borrowArgument(value)
        if (id < 0) return null
        borrowIds.add(id)
        KotlinScriptType.count("arg_reads")
        return Callable.ofBorrow(id)
    }

    /**
     * A declared `StringName` parameter.
     *
     * Both spellings of a name are accepted: the engine's own `StringName` (what `&"player"`, a node name, or a
     * signal name arrives as) and a `String`. The reader takes the *text* either way, because a `StringName`'s
     * identity is its contents — the engine interns a name it is handed, and this boundary has no second name table
     * to keep in step with. The tolerance lives in the reader rather than in a conversion the script cannot see:
     * [stringArg] already reads both, and interning is lossless in that direction.
     *
     * What a declared `StringName` *changes* is the published metadata — the engine now sees `TYPE_STRING_NAME` at
     * this argument slot, which is what makes a name-returning script method able to be called by GDScript code
     * that types its variable as `StringName`.
     */
    fun stringNameArg(index: Int): StringName? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val type = variantTypeOf(value)
        if (type != GDEXTENSION_VARIANT_TYPE_STRING_NAME && type != GDEXTENSION_VARIANT_TYPE_STRING) return null
        KotlinScriptType.count("arg_reads")
        val text = variantText(value)
        if (text == null) {
            KotlinScriptType.count("name_fail")
            return null
        }
        return StringName(text)
    }

    /**
     * A declared `GodotObject` parameter: any engine object this layer can name, by id.
     *
     * No class test, and that is the whole difference from [nodeArg]: the reader accepts whatever
     * `variant_get_object_instance_id` resolves in `ObjectDB`, so a mixed list of resources and nodes reaches a
     * script that intends to ask each element what it is. A dead element is still refused, and refused the same way
     * — [liveObjectId] counts `obj_gone` and never forms an address from `ObjData::obj`.
     */
    fun objectArg(index: Int): GodotObject? =
        objectArgId(index)?.let { GodotObject.wrap(it) }

    /**
     * P3-2c — a declared parameter of a generated wrapper class (`InputEvent`, `CharacterBody2D`, `Texture2D`, …):
     * a live object whose engine class is [className] or derives from it, handed over as a borrowed wrapper built by
     * [make]. Anything else answers null, which the generated table turns into `INVALID_ARGUMENT` — the same runtime
     * half of the class contract [node2DArg] states for `Node2D`.
     */
    /**
     * P3-2e — a declared parameter whose type is a script class: the live object, if the script on it is that class
     * ([find] is the generated instance-table lookup), answered as the script object itself.
     */
    fun <T> scriptArg(index: Int, find: (Long) -> T?): T? = objectArgId(index)?.let(find)

    fun <T : GodotObject> classArg(index: Int, className: String, make: () -> T): T? =
        objectArgId(index)?.takeIf { NodeAccess.isClassOf(it, className) }?.let { id -> make().also { it.instanceId = id } }

    /**
     * An ARRAY argument, walked element by element, or null when the Variant is not an array or holds anything
     * outside the scalar set.
     *
     * No size proc is involved and none is needed: `variant_get_indexed` answers `r_oob`
     * ([core/extension/gdextension_interface.cpp:440-448](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L440))
     * and 4.8 exports no `array_size`. The read is a **snapshot** — the engine's array is not retained, so a
     * later mutation by GDScript is invisible to the script, which is the same borrow rule the object
     * boundary already states.
     */
    private fun arrayElements(index: Int): List<CValue>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        // P2-10 — a Packed array is accepted wherever an Array is: engine signals and GDScript hand over
        // `PackedStringArray`/`PackedVector2Array`/… as often as `Array`, and the element rule (applied to each element
        // below) is what decides, exactly as for an Array.
        val type = variantTypeOf(value)
        if (type != GDEXTENSION_VARIANT_TYPE_ARRAY && type !in packedTypes) return null
        val walked = memScoped { walkIndexed(this, value) } ?: return null
        KotlinScriptType.count("arg_reads")
        return walked
    }

    /** Inspect only verified collection Variants with a built-in size, before walking debugger arguments. */
    fun debugCollectionSize(index: Int, declared: GDExtensionVariantType): Long? {
        val arguments = args ?: return null
        if (!hasArgument(index)) return null
        val value = arguments[index.toLong()] ?: return null
        val type = variantTypeOf(value)
        val sized = when (declared) {
            GDEXTENSION_VARIANT_TYPE_ARRAY -> type == declared || type in packedTypes
            GDEXTENSION_VARIANT_TYPE_DICTIONARY -> type == declared
            else -> false
        }
        if (!sized) return null
        return memScoped {
            val result = callNoArgs(this, value, "size") ?: return@memScoped null
            try { variantReadInt(result.pointer)?.takeIf { it >= 0L } } finally { result.destroy() }
        }
    }

    /** A DICTIONARY argument as (key, value) pairs; keys are text and values are scalars or the read fails. */
    private fun dictionaryPairs(index: Int): List<Pair<CValue, CValue>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
        val pairs = readDictionary(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return pairs
    }

    /** P5-95 — the raw Variant of an ARRAY/DICTIONARY argument, for the walkers that read live element Variants. */
    private fun containerArgument(index: Int, type: GDExtensionVariantType): GDExtensionConstVariantPtr? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        if (variantTypeOf(value) != type) return null
        KotlinScriptType.count("arg_reads")
        return value
    }

    /**
     * Matrix 1.13 (P5-95) — a declared `List<Callable>` parameter: every element must be a CALLABLE (an empty
     * `Callable()` included — it is a value, whose `isValid()` answers false). Each arrives as a **borrowed** wrapper
     * over a copy this frame owns ([CallableBridge.borrowCopy]): it expires with the call, as a scalar `Callable`
     * argument does, and `retainFor` keeps it past that. A non-CALLABLE element refuses the whole array.
     */
    fun callableListArg(index: Int): List<Callable>? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY) ?: return null
        return walkIndexedWith(value) { element -> borrowElement(element) }
    }

    /** The `Map<String, Callable>` counterpart of [callableListArg]. */
    fun callableMapArg(index: Int): Map<String, Callable>? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readDictionaryWith(value) { element -> borrowElement(element) }
    }

    private fun borrowElement(element: GDExtensionConstVariantPtr): Callable? {
        if (variantTypeOf(element) != GDEXTENSION_VARIANT_TYPE_CALLABLE) return null
        val id = CallableBridge.borrowCopy(element)
        if (id < 0) return null
        // Registered at once, so a later element that refuses the array still has this copy expired at the frame end.
        borrowIds.add(id)
        return Callable.ofBorrow(id)
    }

    /** Matrix 1.13 (P5-95) — a declared `List<GodotSignal>` parameter: every element a SIGNAL Variant (a plain value). */
    fun signalListArg(index: Int): List<godot.scripting.GodotSignal>? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY) ?: return null
        return walkIndexedWith(value) { element -> SignalBridge.read(element) }
    }

    fun signalMapArg(index: Int): Map<String, godot.scripting.GodotSignal>? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readDictionaryWith(value) { element -> SignalBridge.read(element) }
    }

    /** A declared `List<Long>` parameter. One FLOAT or STRING element refuses the whole array — no truncation. */
    fun longListArg(index: Int): List<Long>? = arrayElements(index)?.let { items -> ContainerRules.longs(items) }

    fun nullableLongListArg(index: Int): List<Long?>? = arrayElements(index)?.let(ContainerRules::nullableLongs)

    /**
     * Matrix 2.6 — `List<Int|Short|Byte>` / `Map<String, Int|Short|Byte>` parameters: [longListArg]'s INT-only element
     * rule, then every element checked against the declared width; one out-of-range element refuses the whole
     * container, as one wrong-typed element does. `Float` elements are [doubleListArg]'s, narrowed.
     */
    private fun <T> narrowed(values: List<Long>?, range: LongRange, convert: (Long) -> T): List<T>? =
        values?.takeIf { list -> list.all { it in range } }?.map(convert)

    private fun <T> narrowedMap(values: Map<String, Long>?, range: LongRange, convert: (Long) -> T): Map<String, T>? =
        values?.takeIf { map -> map.values.all { it in range } }?.mapValues { convert(it.value) }

    fun intListArg(index: Int): List<Int>? = narrowed(longListArg(index), Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()) { it.toInt() }

    // Matrix 2.6 (P5-97) — unsigned elements: every INT element checked against the type's range (no wrap-around; a
    // negative element or one above the maximum refuses the whole container). `ULong` stops at Long.MAX: an engine
    // INT is signed.
    fun uintListArg(index: Int): List<UInt>? = narrowed(longListArg(index), 0L..UInt.MAX_VALUE.toLong()) { it.toUInt() }
    fun ushortListArg(index: Int): List<UShort>? = narrowed(longListArg(index), 0L..UShort.MAX_VALUE.toLong()) { it.toUShort() }
    fun ubyteListArg(index: Int): List<UByte>? = narrowed(longListArg(index), 0L..UByte.MAX_VALUE.toLong()) { it.toUByte() }
    fun ulongListArg(index: Int): List<ULong>? = narrowed(longListArg(index), 0L..Long.MAX_VALUE) { it.toULong() }
    fun uintMapArg(index: Int): Map<String, UInt>? = narrowedMap(longMapArg(index), 0L..UInt.MAX_VALUE.toLong()) { it.toUInt() }
    fun ushortMapArg(index: Int): Map<String, UShort>? = narrowedMap(longMapArg(index), 0L..UShort.MAX_VALUE.toLong()) { it.toUShort() }
    fun ubyteMapArg(index: Int): Map<String, UByte>? = narrowedMap(longMapArg(index), 0L..UByte.MAX_VALUE.toLong()) { it.toUByte() }
    fun ulongMapArg(index: Int): Map<String, ULong>? = narrowedMap(longMapArg(index), 0L..Long.MAX_VALUE) { it.toULong() }

    fun shortListArg(index: Int): List<Short>? = narrowed(longListArg(index), Short.MIN_VALUE.toLong()..Short.MAX_VALUE.toLong()) { it.toShort() }

    fun byteListArg(index: Int): List<Byte>? = narrowed(longListArg(index), Byte.MIN_VALUE.toLong()..Byte.MAX_VALUE.toLong()) { it.toByte() }

    fun floatListArg(index: Int): List<Float>? = doubleListArg(index)?.map { it.toFloat() }

    fun intMapArg(index: Int): Map<String, Int>? = narrowedMap(longMapArg(index), Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()) { it.toInt() }

    fun shortMapArg(index: Int): Map<String, Short>? = narrowedMap(longMapArg(index), Short.MIN_VALUE.toLong()..Short.MAX_VALUE.toLong()) { it.toShort() }

    fun byteMapArg(index: Int): Map<String, Byte>? = narrowedMap(longMapArg(index), Byte.MIN_VALUE.toLong()..Byte.MAX_VALUE.toLong()) { it.toByte() }

    fun floatMapArg(index: Int): Map<String, Float>? = doubleMapArg(index)?.mapValues { it.value.toDouble().toFloat() }

    /** Port names from the engine's typed Array[String] virtual arguments. */
    fun visualShaderNamesArg(index: Int): List<String>? =
        readTypedStringArray(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    /** A declared `List<String>` parameter; STRING_NAME elements are accepted as text, as [stringArg] does. */
    fun stringListArg(index: Int): List<String>? = arrayElements(index)?.let { items -> ContainerRules.texts(items) }

    fun nullableStringListArg(index: Int): List<String?>? = arrayElements(index)?.let(ContainerRules::nullableStrings)

    fun multiplayerRpcPayloadArg(index: Int): godot.scripting.MultiplayerRpcPayload? =
        readMultiplayerRpcPayload(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun rejectMultiplayerRpcPayload() {
        KotlinScriptType.count("container_fail")
        returnLong(godot.api.GodotError.ERR_INVALID_DATA.value)
    }

    fun editorDebuggerPayloadArg(index: Int): godot.scripting.EditorDebuggerPayload? =
        readEditorDebuggerPayload(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun rejectEditorDebuggerPayload() {
        KotlinScriptType.count("container_fail")
        returnBoolean(false)
    }

    private fun editorDockConfig(index: Int): Pair<Long, String>? {
        if (!godot.api.Thread.isMainThread()) return null
        val id = objectArgId(index) ?: return null
        val section = stringArg(index + 1) ?: return null
        if (!NodeAccess.isClassOf(id, "ConfigFile") || section.isEmpty() ||
            !godot.scripting.validWorkspaceText(section)
        ) return null
        return id to section
    }

    fun editorDockLayoutDraftArg(index: Int): godot.scripting.EditorDockLayoutDraft? =
        editorDockConfig(index)?.let { (id, section) -> godot.scripting.EditorDockLayoutDraft(id, section) }

    fun editorDockLayoutSnapshotArg(index: Int): godot.scripting.EditorDockLayoutSnapshot? =
        editorDockConfig(index)?.let { (id, section) -> readDockLayout(id, section) }

    fun rejectEditorDockLayoutArgument() {
        KotlinScriptType.count("container_fail")
        returnVoid()
    }

    fun returnEditorDockLayoutDraft(draft: godot.scripting.EditorDockLayoutDraft, invoke: () -> Unit) {
        var completed = false
        try {
            invoke()
            completed = true
        } finally {
            val state = draft.finish()
            if (completed && state != null) writeDockLayout(draft, state)
        }
        returnVoid()
    }

    fun editorWorkspaceStateArg(index: Int): godot.scripting.EditorWorkspaceState? =
        readEditorWorkspaceState(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun rejectEditorWorkspaceState() {
        KotlinScriptType.count("container_fail")
        variantWriteNil(rReturn)
    }

    fun returnEditorWorkspaceState(state: godot.scripting.EditorWorkspaceState) {
        val verified = godot.scripting.EditorWorkspaceState.copyOf(state.values)
        if (verified == null) KotlinScriptType.count("container_fail")
        returnContainer(editorWorkspaceDictionary(verified?.values.orEmpty()))
    }

    fun cameraFeedFormatParametersArg(index: Int): godot.scripting.CameraFeedFormatParameters? =
        readCameraFeedFormatParameters(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun rejectCameraFeedFormatParameters() {
        KotlinScriptType.count("container_fail")
        returnBoolean(false)
    }

    fun editorImportValuesArg(index: Int): godot.scripting.EditorImportValues? =
        readEditorImportValues(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun rejectEditorImportValues(forImport: Boolean) {
        KotlinScriptType.count("container_fail")
        if (forImport) returnLong(godot.api.GodotError.ERR_INVALID_DATA.value) else returnBoolean(false)
    }

    fun returnEditorImportSchema(schema: godot.scripting.EditorImportSchema) {
        val rows = editorImportSchemaItems(schema)
        if (rows == null) KotlinScriptType.count("container_fail")
        returnContainer(CValue.Items(rows.orEmpty(), elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    fun publishSceneImportSchema(
        append: (godot.api.VariantType, String, Any, godot.api.PropertyHint, String, Long) -> Unit,
        site: String,
        sourcePath: String,
        line: Int,
        invoke: () -> godot.scripting.EditorImportSchema,
    ) {
        val schema = userBoundary<godot.scripting.EditorImportSchema?>(site, null, sourcePath, line, invoke)
        if (schema != null && !godot.binding.publishSceneImportSchema(schema, append)) {
            KotlinScriptType.count("container_fail")
        }
        returnVoid()
    }

    fun editorImportOutputArg(index: Int): godot.scripting.EditorImportOutput? {
        val slot = containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY) ?: return null
        val values = readTypedStringArray(slot) ?: return null
        return godot.scripting.EditorImportOutput(values)
    }

    fun returnEditorImportOutputs(
        platforms: godot.scripting.EditorImportOutput,
        files: godot.scripting.EditorImportOutput,
        importerId: Long,
        importedPath: String,
        site: String,
        sourcePath: String,
        line: Int,
        invoke: () -> godot.api.GodotError,
    ) {
        val platformValues: List<String>?
        val fileValues: List<String>?
        val result = try {
            // The editor falls back to OK when the virtual call itself fails. Return an explicit
            // engine Error while preserving the ordinary Kotlin error and debugger report.
            withEditorImportCallback(importerId, importedPath) {
                userBoundary(site, godot.api.GodotError.FAILED, sourcePath, line, invoke)
            }
        } finally {
            platformValues = platforms.finish()
            fileValues = files.finish()
        }
        // Validate the full callback value before the engine narrows it to Error.
        val code = validatedGodotErrorCode(result)
        if (code == godot.api.GodotError.OK.value &&
            (platformValues == null || fileValues == null || !writeEditorImportOutputs(
                args?.get(3L), args?.get(4L), platforms.initial, platformValues, fileValues,
            ))
        ) {
            KotlinScriptType.count("container_fail")
            returnLong(godot.api.GodotError.ERR_INVALID_DATA.value)
        } else {
            returnLong(code)
        }
    }

    private fun validatedGodotErrorCode(result: godot.api.GodotError): Long =
        result.value.takeIf { it in godot.api.GodotError.OK.value..godot.api.GodotError.ERR_PRINTER_ON_FIRE.value }
            ?: godot.api.GodotError.FAILED.value

    fun gltfNodeJsonArg(index: Int): godot.scripting.GltfNodeJson? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val json = readGltfNodeJson(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return json
    }

    fun gltfNodeExportArg(index: Int): godot.scripting.GltfNodeExport? =
        gltfNodeJsonArg(index)?.let { godot.scripting.GltfNodeExport(it) }

    fun returnGltfNodeExport(
        index: Int, value: godot.scripting.GltfNodeExport, invoke: () -> godot.api.GodotError,
    ) {
        val edits: Map<String, godot.scripting.GltfNodeJson.Value>?
        val result = try {
            invoke()
        } finally {
            edits = value.finish()
        }
        val code = validatedGodotErrorCode(result)
        if (code == godot.api.GodotError.OK.value &&
            (edits == null || !writeGltfNodeExport(args?.get(index.toLong()), value.json, edits))) {
            KotlinScriptType.count("container_fail")
            returnLong(godot.api.GodotError.ERR_INVALID_DATA.value)
        } else {
            returnLong(code)
        }
    }

    fun gltfImageExportArg(index: Int): godot.scripting.GltfImageExport? {
        val json = gltfNodeJsonArg(index) ?: return null
        val name = (json["name"] as? godot.scripting.GltfNodeJson.Value.Text)?.value ?: return null
        return godot.scripting.GltfImageExport(name)
    }

    fun gltfTextureExportArg(index: Int): godot.scripting.GltfTextureExport? {
        containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return godot.scripting.GltfTextureExport()
    }

    fun returnGltfImageExport(index: Int, metadata: godot.scripting.GltfImageExport, invoke: () -> PackedByteArray) {
        val mime: String?
        val payload = try {
            invoke()
        } finally {
            mime = metadata.finish()
        }
        if (payload.values.isEmpty()) {
            returnPackedByteArray(payload)
            return
        }
        if (mime == null || !mime.startsWith("image/") || mime.length !in 7..64 ||
            mime.drop(6).any { it !in 'a'..'z' && it !in '0'..'9' && it !in ".+-" }
        ) {
            KotlinScriptType.count("container_fail")
            returnPackedByteArray(PackedByteArray(emptyList()))
            return
        }
        val packedType = GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY
        returnContainer {
            if (Gd.variantDuplicate == null) return@returnContainer null
            val staged = CValue.Packed(packedType, payload.values.map { CValue.Number(it.toLong()) }).build(this)
                ?: return@returnContainer null
            // Keep the Dictionary intact if the corresponding byte-array return cannot be built.
            if (writeGltfExportField(args?.get(index.toLong()), "mimeType", CValue.Text(mime))) {
                staged
            } else {
                staged.destroy()
                KotlinScriptType.count("container_fail")
                CValue.Packed(packedType, emptyList()).build(this)
            }
        }
    }

    fun returnGltfTextureExport(
        index: Int, metadata: godot.scripting.GltfTextureExport, source: Long, invoke: () -> godot.api.GodotError,
    ) {
        val staged: Long?
        val result = try {
            invoke()
        } finally {
            staged = metadata.finish()
        }
        val code = validatedGodotErrorCode(result)
        if (code == godot.api.GodotError.OK.value &&
            (staged == null || staged < 0L || staged != source ||
                !writeGltfExportField(args?.get(index.toLong()), "source", CValue.Number(staged)))
        ) {
            KotlinScriptType.count("container_fail")
            returnLong(godot.api.GodotError.ERR_INVALID_DATA.value)
        } else {
            returnLong(code)
        }
    }

    fun previewMetadataArg(index: Int): PreviewMetadata? {
        if (!godot.api.Thread.isMainThread()) return null
        val dictionary = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readPreviewMetadata(dictionary)?.let(::PreviewMetadata)
    }

    fun returnPreviewMetadata(index: Int, metadata: PreviewMetadata, invoke: () -> GodotObject?) {
        val output: Map<String, String>?
        val texture = try {
            invoke()
        } finally {
            output = metadata.finish()
        }
        if (texture == null) {
            returnGodotObject(null)
            return
        }
        val id = texture.instanceId
        val validTexture = NodeAccess.isClassOf(id, "ImageTexture") && NodeAccess.classNameOf(id) == "ImageTexture" &&
            NodeAccess.callGenerated(id, "Object", "get_script", 1214101251L, 0, emptyList()) === SArg.Nil &&
            EngineCall.long(id, "Texture2D", "get_width", 3905245786L, 0) > 0L &&
            EngineCall.long(id, "Texture2D", "get_height", 3905245786L, 0) > 0L &&
            NodeAccess.callGenerated(id, "Texture2D", "get_image", 4190603485L, 0, emptyList()) is SArg.Object
        if (!validTexture) {
            KotlinScriptType.count("container_fail")
            returnGodotObject(null)
            return
        }
        if (output == null || !writePreviewMetadata(args?.get(index.toLong()), metadata.initial, output)) {
            KotlinScriptType.count("container_fail")
        }
        returnGodotObject(texture)
    }

    /** P5-193 — a declared `SceneImportOptions` parameter: a read-only deep copy of the option Dictionary ([readSceneImportOptions]). */
    fun sceneImportOptionsArg(index: Int): godot.scripting.SceneImportOptions? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val options = readSceneImportOptions(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return options
    }

    /**
     * P5-346b — a declared `CodeCompletionOptions` parameter: the engine's `Array[Dictionary]` of completion
     * candidates, read by [readCodeCompletionOptions]. A refusal is the whole argument, as for every other
     * container parameter, and [readCodeCompletionOptions] is what says whether the count came from the walk or here.
     */
    fun codeCompletionOptionsArg(index: Int): godot.scripting.CodeCompletionOptions? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val candidates = readCodeCompletionOptions(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return candidates
    }

    /** Read the modern FileSystem menu's one supported context shape into a Kotlin-owned snapshot. */
    fun fileSystemMenuContextArg(index: Int): godot.scripting.FileSystemMenuContext? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val context = readFileSystemMenuContext(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return context
    }

    fun sceneTreeMenuContextArg(index: Int): godot.scripting.SceneTreeMenuContext? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val context = readSceneTreeMenuContext(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return context
    }

    fun scriptCodeMenuContextArg(index: Int): godot.scripting.ScriptCodeMenuContext? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readScriptCodeMenuContext(value)
    }

    fun editorPathMenuContextArg(index: Int): godot.scripting.EditorPathMenuContext? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readEditorPathMenuContext(value)
    }

    fun editorObjectMenuContextArg(index: Int): godot.scripting.EditorObjectMenuContext? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readEditorObjectMenuContext(value)
    }

    fun packedStringArrayArg(index: Int): godot.scripting.PackedStringArray? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val strings = packedStringRow(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return godot.scripting.PackedStringArray(strings)
    }

    private fun <T> packedArgument(
        index: Int, type: GDExtensionVariantType, convert: (CValue) -> T?,
    ): List<T>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val argument = arguments[index.toLong()] ?: return null
        if (variantTypeOf(argument) != type) return null
        val values = memScoped { walkIndexed(this, argument) } ?: return null
        val snapshot = values.map { convert(it) ?: return null }
        KotlinScriptType.count("arg_reads")
        return snapshot
    }

    fun packedByteArrayArg(index: Int): PackedByteArray? =
        packedArgument(index, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) {
            (it as? CValue.Number)?.value?.takeIf { value -> value in 0L..255L }?.toUByte()
        }?.let(::PackedByteArray)

    fun packedInt32ArrayArg(index: Int): PackedInt32Array? =
        packedArgument(index, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY) {
            (it as? CValue.Number)?.value?.takeIf { value -> value in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }?.toInt()
        }?.let(::PackedInt32Array)

    fun packedInt64ArrayArg(index: Int): PackedInt64Array? =
        packedArgument(index, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY) {
            (it as? CValue.Number)?.value
        }?.let(::PackedInt64Array)

    fun packedFloat32ArrayArg(index: Int): PackedFloat32Array? =
        packedArgument(index, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY) {
            (it as? CValue.Decimal)?.value?.toFloat()
        }?.let(::PackedFloat32Array)

    fun packedFloat64ArrayArg(index: Int): PackedFloat64Array? =
        packedArgument(index, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY) {
            (it as? CValue.Decimal)?.value
        }?.let(::PackedFloat64Array)

    private inline fun <reified T> packedMathArgument(
        index: Int, packedType: GDExtensionVariantType, kind: MathKind,
    ): List<T>? = packedArgument(index, packedType) {
        val prop = (it as? CValue.Prop)?.value as? MathPropValue
        prop?.takeIf { value -> value.kind == kind }
            ?.let { value -> mathValue(kind, value.components()) as? T }
    }

    fun packedVector2ArrayArg(index: Int): PackedVector2Array? =
        packedMathArgument<godot.scripting.Vector2>(index, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, MathKind.VECTOR2)
            ?.let(::PackedVector2Array)

    fun packedVector3ArrayArg(index: Int): PackedVector3Array? =
        packedMathArgument<godot.scripting.Vector3>(index, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, MathKind.VECTOR3)
            ?.let(::PackedVector3Array)

    fun packedVector4ArrayArg(index: Int): PackedVector4Array? =
        packedMathArgument<godot.scripting.Vector4>(index, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, MathKind.VECTOR4)
            ?.let(::PackedVector4Array)

    fun packedColorArrayArg(index: Int): PackedColorArray? =
        packedMathArgument<godot.scripting.Color>(index, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, MathKind.COLOR)
            ?.let(::PackedColorArray)

    fun intRowsArg(index: Int): List<List<Int>>? =
        readIntRows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun nullableIntRowsArg(index: Int): List<List<Int?>>? =
        readNullableIntRows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun doubleRowsArg(index: Int): List<List<Double>>? =
        readDoubleRows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun nullableDoubleRowsArg(index: Int): List<List<Double?>>? =
        readNullableDoubleRows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun booleanRowsArg(index: Int): List<List<Boolean>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readBooleanRows(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun longRowsArg(index: Int): List<List<Long>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readLongRows(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableLongRowsArg(index: Int): List<List<Long?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableLongRows(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableStringRowsArg(index: Int): List<List<String?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableStringRows(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableBooleanRowsArg(index: Int): List<List<Boolean?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableBooleanRows(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun shortRowMapArg(index: Int): Map<String, List<Short>>? =
        readShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableShortRowMapArg(index: Int): Map<String, List<Short?>>? =
        readNullableShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyShortRowMapArg(index: Int): Map<Long, List<Short>>? =
        readIntKeyShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableShortRowMapArg(index: Int): Map<Long, List<Short?>>? =
        readIntKeyNullableShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun ushortRowMapArg(index: Int): Map<String, List<UShort>>? =
        readUShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableUShortRowMapArg(index: Int): Map<String, List<UShort?>>? =
        readNullableUShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyUShortRowMapArg(index: Int): Map<Long, List<UShort>>? =
        readIntKeyUShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableUShortRowMapArg(index: Int): Map<Long, List<UShort?>>? =
        readIntKeyNullableUShortRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun byteRowMapArg(index: Int): Map<String, List<Byte>>? =
        readByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableByteRowMapArg(index: Int): Map<String, List<Byte?>>? =
        readNullableByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyByteRowMapArg(index: Int): Map<Long, List<Byte>>? =
        readIntKeyByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableByteRowMapArg(index: Int): Map<Long, List<Byte?>>? =
        readIntKeyNullableByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun ubyteRowMapArg(index: Int): Map<String, List<UByte>>? =
        readUByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableUByteRowMapArg(index: Int): Map<String, List<UByte?>>? =
        readNullableUByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyUByteRowMapArg(index: Int): Map<Long, List<UByte>>? =
        readIntKeyUByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableUByteRowMapArg(index: Int): Map<Long, List<UByte?>>? =
        readIntKeyNullableUByteRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun uintRowMapArg(index: Int): Map<String, List<UInt>>? =
        readUIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableUIntRowMapArg(index: Int): Map<String, List<UInt?>>? =
        readNullableUIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyUIntRowMapArg(index: Int): Map<Long, List<UInt>>? =
        readIntKeyUIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableUIntRowMapArg(index: Int): Map<Long, List<UInt?>>? =
        readIntKeyNullableUIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intRowMapArg(index: Int): Map<String, List<Int>>? =
        readIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableIntRowMapArg(index: Int): Map<String, List<Int?>>? =
        readNullableIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyIntRowMapArg(index: Int): Map<Long, List<Int>>? =
        readIntKeyIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableIntRowMapArg(index: Int): Map<Long, List<Int?>>? =
        readIntKeyNullableIntRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun doubleRowMapArg(index: Int): Map<String, List<Double>>? =
        readDoubleRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nullableDoubleRowMapArg(index: Int): Map<String, List<Double?>>? =
        readNullableDoubleRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyDoubleRowMapArg(index: Int): Map<Long, List<Double>>? =
        readIntKeyDoubleRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableDoubleRowMapArg(index: Int): Map<Long, List<Double?>>? =
        readIntKeyNullableDoubleRowMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun stringRowMapArg(index: Int): Map<String, List<String>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readStringRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableStringRowMapArg(index: Int): Map<String, List<String?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableStringRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyStringRowMapArg(index: Int): Map<Long, List<String>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyStringRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyNullableStringRowMapArg(index: Int): Map<Long, List<String?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyNullableStringRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun booleanRowMapArg(index: Int): Map<String, List<Boolean>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readBooleanRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableBooleanRowMapArg(index: Int): Map<String, List<Boolean?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableBooleanRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyBooleanRowMapArg(index: Int): Map<Long, List<Boolean>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyBooleanRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyNullableBooleanRowMapArg(index: Int): Map<Long, List<Boolean?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyNullableBooleanRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun longRowMapArg(index: Int): Map<String, List<Long>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readLongRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun nullableLongRowMapArg(index: Int): Map<String, List<Long?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readNullableLongRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyLongRowMapArg(index: Int): Map<Long, List<Long>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyLongRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun intKeyNullableLongRowMapArg(index: Int): Map<Long, List<Long?>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val rows = readIntKeyNullableLongRowMap(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    fun packedVector2RowsArg(index: Int): List<List<Vector2>>? =
        readPackedVector2Rows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun packedColorMapArg(index: Int): Map<String, PackedColorArray>? =
        readPackedColorMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector2MapArg(index: Int): Map<String, PackedVector2Array>? =
        readPackedVector2Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedByteMapArg(index: Int): Map<StringName, PackedByteArray>? =
        readNamedPackedByteMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedInt32MapArg(index: Int): Map<StringName, PackedInt32Array>? =
        readNamedPackedInt32Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedInt64MapArg(index: Int): Map<StringName, PackedInt64Array>? =
        readNamedPackedInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedFloat32MapArg(index: Int): Map<StringName, PackedFloat32Array>? =
        readNamedPackedFloat32Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedFloat64MapArg(index: Int): Map<StringName, PackedFloat64Array>? =
        readNamedPackedFloat64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedStringMapArg(index: Int): Map<StringName, PackedStringArray>? =
        readNamedPackedStringMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun <T : RefCounted> namedResourceMapArg(index: Int, className: String, wrap: (Long) -> T): Map<StringName, T>? =
        readNamedResourceMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY), className, nullable = false)
            ?.let { resourceMapReferences(it, wrap) }

    fun <T : RefCounted> nullableNamedResourceMapArg(
        index: Int, className: String, wrap: (Long) -> T,
    ): Map<StringName, T?>? =
        readNamedResourceMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY), className, nullable = true)
            ?.let { nullableResourceMapReferences(it, wrap) }

    fun <T : RefCounted> pathResourceMapArg(index: Int, className: String, wrap: (Long) -> T): Map<NodePath, T>? =
        readPathResourceMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY), className, nullable = false)
            ?.let { resourceMapReferences(it, wrap) }

    fun <T : RefCounted> nullablePathResourceMapArg(
        index: Int, className: String, wrap: (Long) -> T,
    ): Map<NodePath, T?>? =
        readPathResourceMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY), className, nullable = true)
            ?.let { nullableResourceMapReferences(it, wrap) }

    fun <T : RefCounted> nullableTextResourceMapArg(
        index: Int, className: String, wrap: (Long) -> T,
    ): Map<String, T?>? =
        readTextResourceMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY), className, nullable = true)
            ?.let { nullableResourceMapReferences(it, wrap) }

    fun namedAnimationLibraryMapArg(index: Int): Map<StringName, AnimationLibrary>? =
        namedResourceMapArg(index, "AnimationLibrary") { AnimationLibrary.wrap(it) }

    fun nullableNamedAnimationLibraryMapArg(index: Int): Map<StringName, AnimationLibrary?>? =
        nullableNamedResourceMapArg(index, "AnimationLibrary") { AnimationLibrary.wrap(it) }

    fun pathMaterialMapArg(index: Int): Map<NodePath, Material>? =
        pathResourceMapArg(index, "Material") { Material.wrap(it) }

    fun nullablePathMaterialMapArg(index: Int): Map<NodePath, Material?>? =
        nullablePathResourceMapArg(index, "Material") { Material.wrap(it) }

    fun pathTexture2DMapArg(index: Int): Map<NodePath, Texture2D>? =
        pathResourceMapArg(index, "Texture2D") { Texture2D.wrap(it) }

    fun nullablePathTexture2DMapArg(index: Int): Map<NodePath, Texture2D?>? =
        nullablePathResourceMapArg(index, "Texture2D") { Texture2D.wrap(it) }

    fun <K : Any, L : Any, T : RefCounted> requiredResourceGroupsArg(
        index: Int, shape: ResourceGroupShape<K, L>, wrap: (Long) -> T,
    ): Map<K, Map<L, T>>? =
        shape.read(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))
            ?.let { requiredResourceGroups(it, wrap) }

    fun <K : Any, L : Any, T : RefCounted> nullableResourceGroupsArg(
        index: Int, shape: ResourceGroupShape<K, L>, wrap: (Long) -> T,
    ): Map<K, Map<L, T?>>? =
        shape.read(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))
            ?.let { nullableResourceGroups(it, wrap) }

    fun <K : Any, T : RefCounted> requiredResourceRowsArg(
        index: Int, shape: ResourceRowShape<K>, wrap: (Long) -> T,
    ): Map<K, List<T>>? =
        shape.read(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))
            ?.let { requiredResourceRows(it, wrap) }

    fun <K : Any, T : RefCounted> nullableResourceRowsArg(
        index: Int, shape: ResourceRowShape<K>, wrap: (Long) -> T,
    ): Map<K, List<T?>>? =
        shape.read(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))
            ?.let { nullableResourceRows(it, wrap) }

    fun pathPackedVector3MapArg(index: Int): Map<NodePath, PackedVector3Array>? =
        readPathPackedVector3Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun pathPackedInt32GroupsArg(index: Int): Map<NodePath, List<PackedInt32Array>>? =
        readPathPackedInt32Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun pathPackedVector2MapArg(index: Int): Map<NodePath, PackedVector2Array>? =
        readPathPackedVector2Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun pathPackedColorMapArg(index: Int): Map<NodePath, PackedColorArray>? =
        readPathPackedColorMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector2MapArg(index: Int): Map<StringName, PackedVector2Array>? =
        readNamedPackedVector2Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector3MapArg(index: Int): Map<StringName, PackedVector3Array>? =
        readNamedPackedVector3Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector4MapArg(index: Int): Map<StringName, PackedVector4Array>? =
        readNamedPackedVector4Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedColorMapArg(index: Int): Map<StringName, PackedColorArray>? =
        readNamedPackedColorMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector3MapArg(index: Int): Map<String, PackedVector3Array>? =
        readPackedVector3Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector2GroupsArg(index: Int): Map<String, List<PackedVector2Array>>? =
        readPackedVector2Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector4GroupsArg(index: Int): Map<String, List<PackedVector4Array>>? =
        readPackedVector4Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedColorGroupsArg(index: Int): Map<String, List<PackedColorArray>>? =
        readPackedColorGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedFloat32GroupsArg(index: Int): Map<String, List<PackedFloat32Array>>? =
        readPackedFloat32Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedFloat64GroupsArg(index: Int): Map<String, List<PackedFloat64Array>>? =
        readPackedFloat64Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedInt32GroupsArg(index: Int): Map<String, List<PackedInt32Array>>? =
        readPackedInt32Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedInt64GroupsArg(index: Int): Map<String, List<PackedInt64Array>>? =
        readPackedInt64Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedStringGroupsArg(index: Int): Map<String, List<PackedStringArray>>? =
        readPackedStringGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedByteGroupsArg(index: Int): Map<String, List<PackedByteArray>>? =
        readPackedByteGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedByteGroupsArg(index: Int): Map<StringName, List<PackedByteArray>>? =
        readNamedPackedByteGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedInt32GroupsArg(index: Int): Map<StringName, List<PackedInt32Array>>? =
        readNamedPackedInt32Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedInt64GroupsArg(index: Int): Map<StringName, List<PackedInt64Array>>? =
        readNamedPackedInt64Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedFloat32GroupsArg(index: Int): Map<StringName, List<PackedFloat32Array>>? =
        readNamedPackedFloat32Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedFloat64GroupsArg(index: Int): Map<StringName, List<PackedFloat64Array>>? =
        readNamedPackedFloat64Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector2GroupsArg(index: Int): Map<StringName, List<PackedVector2Array>>? =
        readNamedPackedVector2Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector4GroupsArg(index: Int): Map<StringName, List<PackedVector4Array>>? =
        readNamedPackedVector4Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedColorGroupsArg(index: Int): Map<StringName, List<PackedColorArray>>? =
        readNamedPackedColorGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedStringGroupsArg(index: Int): Map<StringName, List<PackedStringArray>>? =
        readNamedPackedStringGroups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun namedPackedVector3GroupsArg(index: Int): Map<StringName, List<PackedVector3Array>>? =
        readNamedPackedVector3Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector3GroupsArg(index: Int): Map<String, List<PackedVector3Array>>? =
        readPackedVector3Groups(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedVector4MapArg(index: Int): Map<String, PackedVector4Array>? =
        readPackedVector4Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedInt32MapArg(index: Int): Map<String, PackedInt32Array>? =
        readPackedInt32Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))
    fun packedInt64MapArg(index: Int): Map<String, PackedInt64Array>? =
        readPackedInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedStringMapArg(index: Int): Map<String, PackedStringArray>? =
        readPackedStringMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedFloat32MapArg(index: Int): Map<String, PackedFloat32Array>? =
        readPackedFloat32Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedFloat64MapArg(index: Int): Map<String, PackedFloat64Array>? =
        readPackedFloat64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedByteMapArg(index: Int): Map<String, PackedByteArray>? =
        readPackedByteMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun packedBytePagesArg(index: Int): List<List<PackedByteArray>>? =
        readPackedBytePages(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    fun packedByteRowsArg(index: Int): List<PackedByteArray>? =
        readPackedByteRows(containerArgument(index, GDEXTENSION_VARIANT_TYPE_ARRAY))

    /** P5-187 — a declared `List<List<String>>` parameter: a typed `Array[PackedStringArray]` only ([readPackedStringRows]). */
    fun packedStringRowsArg(index: Int): List<List<String>>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val rows = readPackedStringRows(value) ?: return null
        KotlinScriptType.count("arg_reads")
        return rows
    }

    /** P5-28 — a declared `List<StringName>` parameter: either text spelling per element. */
    fun stringNameListArg(index: Int): List<godot.scripting.StringName>? =
        stringListArg(index)?.map { godot.scripting.StringName(it) }

    fun nullableStringNameListArg(index: Int): List<StringName?>? =
        nullableStringListArg(index)?.map { it?.let(::StringName) }

    fun gltfPointerPathsArg(index: Int): List<NodePath>? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val paths = readGltfPointerPaths(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return paths
    }

    fun nullableNodePathListArg(index: Int): List<NodePath?>? = arrayElements(index)?.let(ContainerRules::nullableNodePaths)

    fun nullableVector2ListArg(index: Int): List<Vector2?>? = arrayElements(index)?.let(ContainerRules::nullableVector2s)

    fun nullableVector2iListArg(index: Int): List<Vector2i?>? = arrayElements(index)?.let(ContainerRules::nullableVector2is)

    /** P5-28 — a declared `Map<String, StringName>` parameter. */
    fun stringNameMapArg(index: Int): Map<String, godot.scripting.StringName>? =
        stringMapArg(index)?.mapValues { godot.scripting.StringName(it.value) }

    fun nullableStringNameMapArg(index: Int): Map<String, StringName?>? =
        nullableStringMapArg(index)?.mapValues { (_, item) -> item?.let(::StringName) }

    fun nullableNodePathMapArg(index: Int): Map<String, NodePath?>? = dictionaryPairs(index)?.let(ContainerRules::nullableNodePathMap)

    fun nullableVector2MapArg(index: Int): Map<String, Vector2?>? = dictionaryPairs(index)?.let(ContainerRules::nullableVector2Map)

    fun nullableVector2iMapArg(index: Int): Map<String, Vector2i?>? = dictionaryPairs(index)?.let(ContainerRules::nullableVector2iMap)

    /** A declared `List<Double>` parameter — [doubleArg]'s rule applied elementwise: FLOAT, or INT widened. */
    fun doubleListArg(index: Int): List<Double>? = arrayElements(index)?.let { items -> ContainerRules.doubles(items) }

    fun nullableDoubleListArg(index: Int): List<Double?>? = arrayElements(index)?.let(ContainerRules::nullableDoubles)

    fun nullableBooleanListArg(index: Int): List<Boolean?>? = arrayElements(index)?.let(ContainerRules::nullableBooleans)

    /**
     * A declared `List<Boolean>` parameter. BOOL only: [boolArg] refuses an INT, so `0` does not become false
     * inside an array either — GDScript's truthiness is not this boundary's conversion rule.
     */
    fun booleanListArg(index: Int): List<Boolean>? = arrayElements(index)?.let { items -> ContainerRules.booleans(items) }

    /** A declared `Map<String, Long>` parameter. */
    fun longMapArg(index: Int): Map<String, Long>? = dictionaryPairs(index)?.let { pairs -> ContainerRules.longMap(pairs) }

    /** Read method-only dictionaries that can use integer keys before invoking user code. */
    private fun intKeyPairs(index: Int): List<Pair<CValue, CValue>>? {
        val value = containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        return readDictionary(value, allowValueKeys = true)
    }

    fun fontVariationCoordinatesArg(index: Int): FontVariationCoordinates? {
        val pairs = intKeyPairs(index) ?: return null
        val tags = mutableMapOf<Long, Coordinate>()
        val names = mutableMapOf<String, Coordinate>()
        for ((key, item) in pairs) {
            val coordinate = when (item) {
                is CValue.Number -> Coordinate.Integer(item.value)
                is CValue.Decimal -> Coordinate.Floating(item.value)
                else -> return null
            }
            when (key) {
                is CValue.Number -> if (tags.put(key.value, coordinate) != null) return null
                is CValue.Text -> if (names.put(key.value, coordinate) != null) return null
                else -> return null
            }
        }
        return FontVariationCoordinates(tags, names)
    }

    fun fontFeatureOverridesArg(index: Int): FontFeatureOverrides? {
        val pairs = intKeyPairs(index) ?: return null
        val tags = mutableMapOf<Long, Long>()
        val names = mutableMapOf<String, Long>()
        for ((key, item) in pairs) {
            val number = (item as? CValue.Number)?.value ?: return null
            when (key) {
                is CValue.Number -> if (tags.put(key.value, number) != null) return null
                is CValue.Text -> if (names.put(key.value, number) != null) return null
                else -> return null
            }
        }
        return FontFeatureOverrides(tags, names)
    }

    fun intKeyLongMapArg(index: Int): Map<Long, Long>? = intKeyPairs(index)?.let(ContainerRules::intKeyLongMap)

    fun nestedInt64MapArg(index: Int): Map<String, Map<Long, Long>>? =
        readNestedInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nameKeyNestedNullableInt64MapArg(index: Int): Map<StringName, Map<Long, Long?>>? =
        readNameKeyNestedNullableInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNestedNullableInt64MapArg(index: Int): Map<Long, Map<Long, Long?>>? =
        readIntKeyNestedNullableInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nameKeyNestedInt64MapArg(index: Int): Map<StringName, Map<Long, Long>>? =
        readNameKeyNestedInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNestedInt64MapArg(index: Int): Map<Long, Map<Long, Long>>? =
        readIntKeyNestedInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nestedNullableInt64MapArg(index: Int): Map<String, Map<Long, Long?>>? =
        readNestedNullableInt64Map(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nameKeyNestedDoubleMapArg(index: Int): Map<StringName, Map<Long, Double>>? =
        readNameKeyNestedDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nameKeyNestedNullableDoubleMapArg(index: Int): Map<StringName, Map<Long, Double?>>? =
        readNameKeyNestedNullableDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nestedDoubleMapArg(index: Int): Map<String, Map<Long, Double>>? =
        readNestedDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun nestedNullableDoubleMapArg(index: Int): Map<String, Map<Long, Double?>>? =
        readNestedNullableDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNestedDoubleMapArg(index: Int): Map<Long, Map<Long, Double>>? =
        readIntKeyNestedDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNestedNullableDoubleMapArg(index: Int): Map<Long, Map<Long, Double?>>? =
        readIntKeyNestedNullableDoubleMap(containerArgument(index, GDEXTENSION_VARIANT_TYPE_DICTIONARY))

    fun intKeyNullableLongMapArg(index: Int): Map<Long, Long?>? = intKeyPairs(index)?.let(ContainerRules::intKeyNullableLongMap)

    fun intKeyNullableDoubleMapArg(index: Int): Map<Long, Double?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableDoubleMap)

    fun intKeyNullableBooleanMapArg(index: Int): Map<Long, Boolean?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableBooleanMap)

    fun intKeyNullableStringMapArg(index: Int): Map<Long, String?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableStringMap)

    fun intKeyNullableStringNameMapArg(index: Int): Map<Long, StringName?>? =
        intKeyNullableStringMapArg(index)?.mapValues { (_, item) -> item?.let(::StringName) }

    fun intKeyNullableNodePathMapArg(index: Int): Map<Long, NodePath?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableNodePathMap)

    fun intKeyNullableVector2MapArg(index: Int): Map<Long, Vector2?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableVector2Map)

    fun intKeyNullableVector2iMapArg(index: Int): Map<Long, Vector2i?>? =
        intKeyPairs(index)?.let(ContainerRules::intKeyNullableVector2iMap)

    fun nullableLongMapArg(index: Int): Map<String, Long?>? = dictionaryPairs(index)?.let(ContainerRules::nullableLongMap)

    /** A declared `Map<String, Double>` parameter — same value rule as [doubleListArg]. */
    fun doubleMapArg(index: Int): Map<String, Double>? = dictionaryPairs(index)?.let { pairs -> ContainerRules.doubleMap(pairs) }

    fun nullableDoubleMapArg(index: Int): Map<String, Double?>? = dictionaryPairs(index)?.let(ContainerRules::nullableDoubleMap)

    fun nullableBooleanMapArg(index: Int): Map<String, Boolean?>? =
        dictionaryPairs(index)?.let(ContainerRules::nullableBooleanMap)

    /** A declared `Map<String, Boolean>` parameter — same value rule as [booleanListArg]. */
    fun booleanMapArg(index: Int): Map<String, Boolean>? = dictionaryPairs(index)?.let { pairs -> ContainerRules.booleanMap(pairs) }

    /** A declared `Map<String, String>` parameter. */
    fun stringMapArg(index: Int): Map<String, String>? = dictionaryPairs(index)?.let { pairs -> ContainerRules.textMap(pairs) }

    fun nullableStringMapArg(index: Int): Map<String, String?>? = dictionaryPairs(index)?.let(ContainerRules::nullableStringMap)

    /**
     * A declared `List<Node>` parameter: a snapshot of the caller's array, every element an alive Node.
     *
     * The wrappers are **borrows**, one per element, with the same lifetime as a scalar object argument — alive
     * for the call, useless after it, and each re-validates its id on every method call. Nothing here takes a
     * reference: reading the id never touched the object, and a Node is not reference-counted anyway. A
     * `RefCounted` element is the case where that matters, which is why [refCountedListArg] is a separate reader
     * with a separate driver assertion: the engine's own array copy holds the reference, the Kotlin wrapper holds
     * none, and the count a script observes is unchanged by the walk.
     */
    fun nodeListArg(index: Int): List<Node>? =
        arrayElements(index)?.let { ContainerRules.memberIds(it) { id -> NodeAccess.isNode(id) } }?.map { id ->
            Node().also { wrapped -> wrapped.instanceId = id }
        }

    /** A declared `List<Node2D>` parameter — the same element rule as [node2DArg], applied to every element. */
    fun node2DListArg(index: Int): List<Node2D>? =
        arrayElements(index)?.let { ContainerRules.memberIds(it) { id -> NodeAccess.isNode2D(id) } }?.map { id ->
            Node2D().also { wrapped -> wrapped.instanceId = id }
        }

    /**
     * A declared `List<RefCounted>` parameter. A `Resource` passes: `is_ref_counted` is true for it, as it is for
     * [refCountedArg]'s scalar form, so the test is the class family, not the exact class.
     *
     * The answer is an **owning** container, not the `ArrayList` `map { … }` produces. A script method's parameter is
     * one of the two routes by which a container reaches a `RefCounted` export — `pack = items` installs whatever this
     * hands over — and a read-only `List` type says nothing about the object behind it, so `(items as MutableList<T>)
     * .add(…)` would mutate a container whose elements nothing holds. [OwnedContainers.listOfElements] is the same
     * build the property channel uses, where the generated setter wraps its value the same way.
     */
    fun refCountedListArg(index: Int): List<RefCounted>? =
        arrayElements(index)
            ?.let { ContainerRules.memberIds(it) { id -> NodeAccess.isRefCounted(id) } }
            ?.let { ids -> OwnedContainers.listOfElements(ids.map { id -> RefCounted.wrap(id) }) }

    /** A declared `Map<String, Node>` parameter. */
    fun nodeMapArg(index: Int): Map<String, Node>? =
        dictionaryPairs(index)?.let { ContainerRules.memberValues(it) { id -> NodeAccess.isNode(id) } }
            ?.mapValues { entry -> Node().also { wrapped -> wrapped.instanceId = entry.value } }

    /** A declared `Map<String, Node2D>` parameter. */
    fun node2DMapArg(index: Int): Map<String, Node2D>? =
        dictionaryPairs(index)?.let { ContainerRules.memberValues(it) { id -> NodeAccess.isNode2D(id) } }
            ?.mapValues { entry -> Node2D().also { wrapped -> wrapped.instanceId = entry.value } }

    /** A declared `Map<String, RefCounted>` parameter — [refCountedListArg]'s ownership rule on the map family. */
    fun refCountedMapArg(index: Int): Map<String, RefCounted>? =
        dictionaryPairs(index)
            ?.let { ContainerRules.memberValues(it) { id -> NodeAccess.isRefCounted(id) } }
            ?.let { values ->
                OwnedContainers.mapOfEntries(values.mapValues { entry -> RefCounted.wrap(entry.value) })
            }

    /**
     * A declared `List<GodotObject>` parameter — the object container with **no class test**.
     *
     * [ContainerRules.ids] is the whole rule: every element must be an object this layer can name, and a dead
     * element still refuses the array (`obj_gone`, raised at the walk). What is *not* asked is "are they all
     * Nodes", which is what a `List<Node>` asks — so a mixed array of resources, nodes and anything else the
     * engine can address reads through here, and the script decides per element
     * ([godot.scripting.GodotObject.asNode] and its siblings).
     */
    /**
     * P5-9 — `List<W>` / `Map<String, W>` of a generated wrapper class: every element must be a live object of class
     * [className] (or a subclass), or the whole container is refused, as for `List<Node2D>`; each element arrives as
     * a borrowed wrapper built by [make].
     *
     * P5-93 — answered as an **owning** container, as [refCountedListArg] is: a `List<Texture2D>` argument can be
     * assigned straight to a `List<Texture2D>` export, whose setter takes one lease per element and refuses a raw
     * container. For a Node class the owning container takes nothing (it leases only reference-counted objects).
     */
    fun <T : GodotObject> classListArg(index: Int, className: String, make: () -> T): List<T>? =
        arrayElements(index)?.let { ContainerRules.memberIds(it) { id -> NodeAccess.isClassOf(id, className) } }
            ?.let { ids -> OwnedContainers.listOfElements(ids.map { id -> make().also { wrapped -> wrapped.instanceId = id } }) }

    fun <T : GodotObject> classMapArg(index: Int, className: String, make: () -> T): Map<String, T>? =
        dictionaryPairs(index)?.let { ContainerRules.memberValues(it) { id -> NodeAccess.isClassOf(id, className) } }
            ?.let { values -> OwnedContainers.mapOfEntries(values.mapValues { entry -> make().also { wrapped -> wrapped.instanceId = entry.value } }) }

    /**
     * P5-9 — `List<S>` / `Map<String, S>` of a script class: every element must be a live object whose script is
     * that class ([find] is the generated instance-table lookup); it arrives as the script object itself.
     */
    fun <T> scriptListArg(index: Int, find: (Long) -> T?): List<T>? {
        val ids = arrayElements(index)?.let { ContainerRules.ids(it) } ?: return null
        return ids.map { id -> find(id) ?: return null }
    }

    fun <T> scriptMapArg(index: Int, find: (Long) -> T?): Map<String, T>? {
        val ids = dictionaryPairs(index)?.let { ContainerRules.idMap(it) } ?: return null
        return ids.mapValues { entry -> find(entry.value) ?: return null }
    }

    fun objectListArg(index: Int): List<GodotObject>? =
        arrayElements(index)?.let { ContainerRules.ids(it) }?.map { id -> GodotObject.wrap(id) }

    /** A declared `Map<String, GodotObject>` parameter — [objectListArg]'s rule on a dictionary's values. */
    fun objectMapArg(index: Int): Map<String, GodotObject>? =
        dictionaryPairs(index)?.let { ContainerRules.idMap(it) }
            ?.mapValues { entry -> GodotObject.wrap(entry.value) }

    /**
     * A Node-returning script method. The Variant is built from the pointer through
     * `VariantTypeConstructor<Object *>::variant_from_type`, i.e. `Variant(Object *)` →
     * `ObjData::ref_pointer` ([core/variant/variant.cpp:1122-1143](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1122)):
     * a **non-reference-counted** object (every Node) is stored as id+pointer and takes no reference, so the
     * engine's Variant neither needs nor gets a release from us. A RefCounted answer *would* take one, and
     * the engine drops it when its Variant dies — net zero, which is why returning a live object here does
     * not need the loader's deferred-release queue.
     *
     * A freed or null wrapper answers NIL, matching GDScript's `null`, rather than an OBJECT Variant whose
     * id points at nothing.
     */
    private fun writeObjectId(value: Long): Boolean {
        val target = rReturn ?: return false
        val pointer = NodeAccess.pointerOrNull(value) ?: return false
        val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return false
        memScoped {
            val holder = alloc<COpaquePointerVar>()
            holder.value = pointer
            toVariant.invoke(target, holder.ptr)
        }
        ok(rError)
        return true
    }

    private fun returnObjectId(value: Long?, missingError: Long? = null) {
        if (value != null && writeObjectId(value)) return
        if (missingError != null) returnLong(missingError) else returnVoid()
    }

    private fun returnRefHandoff(owner: godot.scripting.GodotScript, resource: RefCounted?) {
        if (resource == null || !OwnedRefs.handoff(owner, resource.referenceTicket, resource.instanceId, ::writeObjectId)) {
            returnVoid()
        }
    }

    fun returnAudioPlaybackHandoff(owner: godot.scripting.GodotScript, result: godot.scripting.AudioPlaybackHandoff?) =
        returnRefHandoff(owner, result?.playback)

    fun returnTextureImageHandoff(owner: godot.scripting.GodotScript, result: godot.scripting.TextureImageHandoff?) =
        returnRefHandoff(owner, result?.image)

    fun returnExportResourceCopy(
        owner: godot.scripting.GodotScript,
        source: godot.api.Resource,
        site: String,
        sourcePath: String,
        line: Int,
        choose: () -> godot.scripting.ExportResourceCopy?,
    ) {
        val published = userBoundary(site, false, sourcePath, line) {
            val plan = choose() ?: return@userBoundary false
            val copy = source.duplicate(owner, deep = true) ?: return@userBoundary false
            try {
                copy.instanceId != source.instanceId && plan.edit(copy) && copy.ownsReference &&
                    writeObjectId(copy.instanceId)
            } finally {
                copy.release()
            }
        }
        if (!published) returnVoid()
    }

    fun returnExportSceneCopy(
        source: Node,
        site: String,
        sourcePath: String,
        line: Int,
        choose: () -> godot.scripting.ExportSceneCopy?,
    ) {
        if (!publishDetachedSceneCopy(source, site, sourcePath, line) { choose()?.edit }) returnVoid()
    }

    fun returnPostImportSceneCopy(
        source: Node,
        site: String,
        sourcePath: String,
        line: Int,
        choose: () -> godot.scripting.PostImportSceneCopy?,
    ) {
        if (!publishDetachedSceneCopy(source, site, sourcePath, line) { choose()?.edit }) {
            returnObjectId(source.instanceId.takeIf { source.isAlive })
        }
    }

    private fun publishDetachedSceneCopy(
        source: Node,
        site: String,
        sourcePath: String,
        line: Int,
        chooseEdit: () -> ((Node) -> Boolean)?,
    ): Boolean = userBoundary(site, false, sourcePath, line) {
        if (!source.isAlive || source.isInsideTree || source.parent != null) return@userBoundary false
        val edit = chooseEdit() ?: return@userBoundary false
        val copy = source.duplicate() ?: return@userBoundary false
        if (copy.instanceId == source.instanceId) return@userBoundary false
        var handedOff = false
        try {
            if (edit(copy) && copy.isAlive && !copy.isInsideTree && copy.parent == null && source.isAlive) {
                handedOff = writeObjectId(copy.instanceId)
                // The pipeline owns the published root. Release its displaced temporary source.
                if (handedOff) source.free()
            }
            handedOff
        } finally {
            if (!handedOff && copy.isAlive) copy.free()
        }
    }

    /** A loader result is a live Resource or a non-OK Godot error before native narrowing. */
    fun returnResourceLoadResult(owner: godot.scripting.GodotScript, value: Any?) {
        val failed = godot.api.GodotError.FAILED.value
        if (value is godot.scripting.ResourceLoadHandoff) {
            val resource = value.resource
            val published = godot.api.Thread.isMainThread() &&
                OwnedRefs.handoff(owner, resource.referenceTicket, resource.instanceId) { id ->
                    NodeAccess.isClassOf(id, "Resource") && writeObjectId(id)
                }
            if (!published) returnLong(failed)
            return
        }
        val id = (value as? godot.scripting.GodotScript)?.instanceId
        if (id != null && NodeAccess.isClassOf(id, "Resource")) {
            returnObjectId(id, missingError = failed)
            return
        }
        val code = when (value) {
            is godot.api.GodotError -> value.value
            is Long -> value
            is Int -> value.toLong()
            is Short -> value.toLong()
            is Byte -> value.toLong()
            is ULong -> value.takeIf { it <= Long.MAX_VALUE.toULong() }?.toLong()
            is UInt -> value.toLong()
            is UShort -> value.toLong()
            is UByte -> value.toLong()
            else -> null
        }
        returnLong(code?.takeIf { it in failed..godot.api.GodotError.ERR_PRINTER_ON_FIRE.value } ?: failed)
    }

    fun returnTextureVolumeImages(
        owner: godot.scripting.GodotScript,
        site: String,
        sourcePath: String,
        line: Int,
        choose: () -> godot.scripting.TextureVolumeImages?,
    ) {
        val prepared = ArrayList<godot.api.Image>()
        try {
            val elements = userBoundary(site, null, sourcePath, line) {
                val slices = choose()?.slices ?: return@userBoundary null
                if (slices.any { !it.validGeometry() }) return@userBoundary null
                for (slice in slices) {
                    val image = godot.api.Image.create(
                        owner, slice.width.toLong(), slice.height.toLong(), slice.useMipmaps, slice.format,
                    ) ?: return@userBoundary null
                    prepared.add(image)
                    val borrowed = image.asImage()
                    if (!slice.configure(borrowed) || !image.ownsReference || !image.isAlive || image.isEmpty() ||
                        image.getWidth() != slice.width.toLong() || image.getHeight() != slice.height.toLong() ||
                        image.getFormat() != slice.format
                    ) return@userBoundary null
                }
                prepared.map { CValue.Instance(it.instanceId) }
            }
            returnContainer(CValue.Items(
                elements.orEmpty(), elementBuiltin = GDEXTENSION_VARIANT_TYPE_OBJECT.toLong(), elementClass = "Image",
            ))
        } finally {
            // The native array has retained the images it received.
            prepared.forEach { it.release() }
        }
    }

    fun returnGltfObjectModelMapping(
        owner: godot.scripting.GodotScript,
        importing: Boolean,
        site: String,
        sourcePath: String,
        line: Int,
        choose: () -> godot.scripting.GltfObjectModelMapping?,
    ) {
        val published = userBoundary(site, false, sourcePath, line) {
            val plan = choose() ?: return@userBoundary false
            val owned = godot.scripting.Godot.instantiateRef("GLTFObjectModelProperty", owner)
            try {
                val mapping = owned.asGLTFObjectModelProperty()
                if (!plan.configure(mapping) || !owned.isAlive || !owned.ownsReference) return@userBoundary false
                val mapped = if (importing) mapping.hasNodePaths() else mapping.hasJsonPointers()
                mapped && writeObjectId(mapping.instanceId)
            } finally {
                // The native return Variant holds the accepted mapping independently of this ticket.
                owned.release()
            }
        }
        if (!published) returnVoid()
    }

    /** A declared `Node` return value. */
    fun returnEditorHighlighterFactoryResult(
        owner: godot.scripting.GodotScript, value: godot.scripting.EditorHighlighterFactoryResult?,
    ) {
        val owned = value?.takeFor(owner)
        try {
            returnObjectId(owned?.instanceId)
        } finally {
            // The return Variant has taken the native reference before this binding's lease is returned.
            owned?.release()
        }
    }

    fun returnEditorGizmoFactoryResult(
        owner: godot.scripting.GodotScript,
        site: String,
        sourcePath: String,
        line: Int,
        invoke: () -> godot.scripting.EditorGizmoFactoryResult?,
    ) {
        godot.scripting.withEditorGizmoFactory(owner) { scope ->
            val result = userBoundary(site, null, sourcePath, line, invoke)
            // The return Variant holds its own reference before the scope returns the author leases.
            returnObjectId(scope.select(result))
        }
    }

    fun returnEditorIconResult(
        owner: godot.scripting.GodotScript,
        site: String,
        sourcePath: String,
        line: Int,
        create: () -> godot.scripting.EditorIconResult?,
    ) {
        godot.scripting.withEditorResourceScope(owner, "Texture2D") { scope ->
            val result = userBoundary(site, null, sourcePath, line, create)
            returnObjectId(scope.select(result?.resource))
        }
    }

    fun returnEditorResourceConversionResult(
        owner: godot.scripting.GodotScript,
        site: String,
        sourcePath: String,
        line: Int,
        convert: () -> godot.scripting.EditorResourceConversionResult?,
    ) {
        godot.scripting.withEditorResourceScope(owner, "Resource") { scope ->
            val result = userBoundary(site, null, sourcePath, line, convert)
            returnObjectId(scope.select(result?.resource))
        }
    }

    fun returnNode(value: Node?) = returnObjectId(value?.instanceId)

    /** A declared `Node2D` return value — separate from [returnNode] so the generated call site stays typed. */
    fun returnNode2D(value: Node2D?) = returnObjectId(value?.instanceId)

    /**
     * A declared `RefCounted` return value. The write path is the same [returnObjectId] call, and the reason it
     * is safe for a counted object is the one line in [core/variant/variant.cpp:2541-2549](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2541):
     * `Variant(const Object *)` runs `init_ref()`, so the engine's Variant takes its own reference and drops it
     * when it dies. The binding's reference — if the wrapper owns one — stays on top of that, which is why
     * handing the same object to GDScript raises `get_reference_count()` by 1 rather than transferring it.
     */
    fun returnRefCounted(value: RefCounted?) = returnObjectId(value?.instanceId)

    /**
     * A declared `GodotObject` return value — the same [returnObjectId] write, with no class to promise.
     *
     * The Variant the engine receives is an OBJECT either way; what the declared type adds is the published
     * metadata (`class_name` stays empty at the argument slot, and GDScript's own `is Instance`-style checks read
     * the id back through `ObjectDB`). A wrapper whose object died answers NIL, like every other object return.
     */
    fun returnGodotObject(value: GodotObject?) = returnObjectId(value?.instanceId)

    /** P3-2e — a declared script-class return: the object its instance is attached to. */
    fun returnScript(value: godot.scripting.GodotScript?) = returnObjectId(value?.instanceId)

    /**
     * A declared `Callable` return value — the boundary GDScript could not reach before #42, when the only
     * callable a Kotlin closure could produce was one it never got back.
     *
     * Two writes, one per direction the wrapper can be in:
     *  * a **handout** is our own `Callable`, still living in the 16-byte slot `callable_custom_create2` built in.
     *    `variant_get_ptr_from_type_constructor(CALLABLE)` is `Variant(*(Callable *)p_from)`
     *    ([core/variant/variant_internal.h:996-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L996)),
     *    so the engine's copy takes its own reference on the custom and the handout outlives this call by exactly
     *    as many references as GDScript kept.
     *  * a **borrow or retained copy** is passed through with `variant_new_copy`, which is
     *    `memnew_placement(r_dest, Variant(*p_src))` — the same copy the engine would make for `var x = argument`.
     *
     * A wrapper whose registration is already gone answers NIL, like a dead object wrapper does: the callable was
     * freed with its script instance, and `null` is the value that says so.
     */
    /** Matrix 2.14 (P5-70) — a declared `Any?` return: the Kotlin value written as its Variant. */
    fun returnVariant(value: Any) {
        val written = memScoped {
            val slot = runCatching { variantSArg(value).build(this) }.getOrNull() ?: return@memScoped false
            Gd.variantNewCopy?.invoke(rReturn, slot.pointer)
            slot.destroy()
            true
        }
        if (written) ok(rError) else {
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        }
    }

    /** Matrix 1.13 — a declared `GodotSignal` return: a SIGNAL Variant naming the same object and signal. */
    fun returnSignal(value: godot.scripting.GodotSignal) {
        if (SignalBridge.write(rReturn, value)) ok(rError) else {
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        }
    }

    fun returnCallable(value: Callable?) {
        if (value == null) {
            variantWriteNil(rReturn)
            ok(rError)
            return
        }
        if (value.isHandout) {
            val slot = CallableBridge.handoutSource(value.handoutId)
            val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE)
            if (slot != null && toVariant != null) {
                toVariant.invoke(rReturn, slot)
                ok(rError)
                return
            }
        } else {
            val source = CallableBridge.incomingSource(value.incomingId)
            val copy = Gd.variantNewCopy
            if (source != null && copy != null) {
                copy.invoke(rReturn, source)
                ok(rError)
                return
            }
        }
        variantWriteNil(rReturn)
        ok(rError)
    }

    /**
     * Ends a dispatched call. The [callableArg] borrows *this frame* read are invalid from here, because the
     * Variant each points at belongs to this call's argument array and that array is gone with the frame. Borrows
     * of an outer frame — a nested dispatch that ended inside a handler — are left alone, because their array is
     * still alive. `siCall` runs this after its dispatch branches, on every path.
     */
    fun endCall() {
        if (borrowIds.isNotEmpty()) {
            CallableBridge.endCall(borrowIds)
        }
    }

    // P2-1 — the five math structs, all through the one codec in MathMarshalling.kt. A parameter accepts exactly its
    // own Variant type: no Vector2i→Vector2 or Vector3→Vector2 conversion, so a caller that hands the wrong struct is
    // refused at its index rather than silently truncated or widened.
    private fun mathArg(index: Int, kind: MathKind): DoubleArray? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val components = readMath(arguments[index.toLong()], kind) ?: return null
        KotlinScriptType.count("arg_reads")
        return components
    }

    fun vector2Arg(index: Int): godot.scripting.Vector2? = mathArg(index, MathKind.VECTOR2)?.toVector2()
    fun vector2iArg(index: Int): godot.scripting.Vector2i? = mathArg(index, MathKind.VECTOR2I)?.toVector2i()
    fun vector3Arg(index: Int): godot.scripting.Vector3? = mathArg(index, MathKind.VECTOR3)?.toVector3()
    fun rect2Arg(index: Int): godot.scripting.Rect2? = mathArg(index, MathKind.RECT2)?.toRect2()
    fun colorArg(index: Int): godot.scripting.Color? = mathArg(index, MathKind.COLOR)?.toColor()
    fun vector3iArg(index: Int): godot.scripting.Vector3i? = mathArg(index, MathKind.VECTOR3I)?.toVector3i()
    fun vector4Arg(index: Int): godot.scripting.Vector4? = mathArg(index, MathKind.VECTOR4)?.toVector4()
    fun vector4iArg(index: Int): godot.scripting.Vector4i? = mathArg(index, MathKind.VECTOR4I)?.toVector4i()
    fun rect2iArg(index: Int): godot.scripting.Rect2i? = mathArg(index, MathKind.RECT2I)?.toRect2i()
    fun quaternionArg(index: Int): godot.scripting.Quaternion? = mathArg(index, MathKind.QUATERNION)?.toQuaternion()
    fun planeArg(index: Int): godot.scripting.Plane? = mathArg(index, MathKind.PLANE)?.toPlane()
    fun aabbArg(index: Int): godot.scripting.AABB? = mathArg(index, MathKind.AABB)?.toAABB()
    fun transform2DArg(index: Int): godot.scripting.Transform2D? = mathArg(index, MathKind.TRANSFORM2D)?.toTransform2D()
    fun basisArg(index: Int): godot.scripting.Basis? = mathArg(index, MathKind.BASIS)?.toBasis()
    fun transform3DArg(index: Int): godot.scripting.Transform3D? = mathArg(index, MathKind.TRANSFORM3D)?.toTransform3D()
    fun projectionArg(index: Int): godot.scripting.Projection? = mathArg(index, MathKind.PROJECTION)?.toProjection()

    private fun returnMath(value: Any) {
        val (kind, components) = mathComponents(value) ?: run {
            variantWriteNil(rReturn)
            ok(rError)
            return
        }
        writeMath(rReturn, kind, components)
        ok(rError)
    }

    fun returnVector2(value: godot.scripting.Vector2) = returnMath(value)
    fun returnVector2i(value: godot.scripting.Vector2i) = returnMath(value)
    fun returnVector3(value: godot.scripting.Vector3) = returnMath(value)
    fun returnRect2(value: godot.scripting.Rect2) = returnMath(value)
    fun returnColor(value: godot.scripting.Color) = returnMath(value)
    fun returnVector3i(value: godot.scripting.Vector3i) = returnMath(value)
    fun returnVector4(value: godot.scripting.Vector4) = returnMath(value)
    fun returnVector4i(value: godot.scripting.Vector4i) = returnMath(value)
    fun returnRect2i(value: godot.scripting.Rect2i) = returnMath(value)
    fun returnQuaternion(value: godot.scripting.Quaternion) = returnMath(value)
    fun returnPlane(value: godot.scripting.Plane) = returnMath(value)
    fun returnAABB(value: godot.scripting.AABB) = returnMath(value)
    fun returnTransform2D(value: godot.scripting.Transform2D) = returnMath(value)
    fun returnBasis(value: godot.scripting.Basis) = returnMath(value)
    fun returnTransform3D(value: godot.scripting.Transform3D) = returnMath(value)
    fun returnProjection(value: godot.scripting.Projection) = returnMath(value)

    // P2-10 — math-element lists, all-or-nothing like every other list: one element of the wrong kind refuses it.
    private fun mathListArg(index: Int, kind: MathKind): List<DoubleArray>? = arrayElements(index)?.let { items ->
        val out = ArrayList<DoubleArray>(items.size)
        for (item in items) {
            val prop = (item as? CValue.Prop)?.value as? MathPropValue ?: return null
            if (prop.kind != kind) return null
            out.add(prop.components())
        }
        out
    }

    fun vector2ListArg(index: Int): List<godot.scripting.Vector2>? = mathListArg(index, MathKind.VECTOR2)?.map { it.toVector2() }
    fun vector3ListArg(index: Int): List<godot.scripting.Vector3>? = mathListArg(index, MathKind.VECTOR3)?.map { it.toVector3() }
    fun colorListArg(index: Int): List<godot.scripting.Color>? = mathListArg(index, MathKind.COLOR)?.map { it.toColor() }

    /** Matrix 1.4 (P5-80) — a `List<T>` of any math struct, each element exactly [kind]. */
    @Suppress("UNCHECKED_CAST")
    fun <T> mathListArgOf(index: Int, kind: MathKind): List<T>? = mathListArg(index, kind)?.map { mathValue(kind, it) as T }

    /** Matrix 1.4 (P5-85) — a `Map<String, T>` of any math struct, each value exactly [kind]. */
    @Suppress("UNCHECKED_CAST")
    fun <T> mathMapArgOf(index: Int, kind: MathKind): Map<String, T>? =
        dictionaryPairs(index)?.let { mathEntries(it, kind) }?.mapValues { mathValue(kind, it.value.components()) as T }

    /** The matching return: each value written by its own math property writer. */
    fun returnMathMap(value: Map<String, Any>) = returnContainer(CValue.Entries(value.entries.map { (key, element) ->
        val (kind, components) = requireNotNull(mathComponents(element)) { "$element is not a math struct" }
        key to CValue.Prop(mathPropOf(kind, components))
    }))

    /**
     * Matrix 1.13 (P5-95) — `List<Callable>` / `Map<String, Callable>` returns: each element written as the CALLABLE it
     * stands for (a handout as the Callable this binding built, a retained or borrowed one as a copy); one that is gone
     * is written as the empty `Callable()`, as the export does.
     */
    fun returnCallableList(value: List<Callable>) = returnContainer(CValue.Items(value.map { CValue.Prop(CallableValue(it)) }))
    fun returnCallableMap(value: Map<String, Callable>) =
        returnContainer(CValue.Entries(value.entries.map { (key, element) -> key to CValue.Prop(CallableValue(element)) }))
    fun returnSignalList(value: List<godot.scripting.GodotSignal>) = returnContainer(CValue.Items(value.map { CValue.Prop(SignalValue(it)) }))
    fun returnSignalMap(value: Map<String, godot.scripting.GodotSignal>) =
        returnContainer(CValue.Entries(value.entries.map { (key, element) -> key to CValue.Prop(SignalValue(element)) }))

    /** The matching return: each element written by its own math property writer. */
    fun returnMathList(value: List<Any>, elementKind: MathKind? = null) {
        val items = value.map { element ->
            val (kind, components) = requireNotNull(mathComponents(element)) { "$element is not a math struct" }
            require(elementKind == null || elementKind == kind) { "Expected ${elementKind?.label}, received ${kind.label}" }
            CValue.Prop(mathPropOf(kind, components))
        }
        returnContainer(CValue.Items(items, elementBuiltin = elementKind?.variantType?.toLong() ?: 0L))
    }

    fun returnTypedVector2iList(value: List<godot.scripting.Vector2i>) = returnMathList(value, MathKind.VECTOR2I)

    fun returnStructuredTextRanges(text: String, ranges: List<godot.scripting.Vector3i>) {
        val valid = structuredTextRangesCover(text, ranges)
        if (!valid) KotlinScriptType.count("container_fail")
        // Preserve authored visual order. Refuse the entire answer with a typed empty array.
        val items = if (valid) ranges.map { CValue.Prop(Vector3iValue(it)) } else emptyList()
        returnContainer(CValue.Items(items, elementBuiltin = GDEXTENSION_VARIANT_TYPE_VECTOR3I.toLong()))
    }

    private fun structuredTextRangesCover(text: String, ranges: List<godot.scripting.Vector3i>): Boolean {
        if (ranges.isEmpty()) return true
        // Godot String indices count code points, including Label's paragraph sentinel.
        val length = text.count { !it.isLowSurrogate() }
        if (ranges.size > length) return false
        var end = 0
        for (range in ranges.sortedBy { it.x }) {
            // TextServer.Direction has four values: auto, LTR, RTL and inherited.
            if (range.x != end || range.y <= end || range.y > length || range.z !in 0..3) return false
            end = range.y
        }
        return end == length
    }

    fun returnVector2List(value: List<godot.scripting.Vector2>) = returnContainer(CValue.Items(value.map { CValue.Prop(Vector2Value(it)) }))
    fun returnVector3List(value: List<godot.scripting.Vector3>) = returnContainer(CValue.Items(value.map { CValue.Prop(Vector3Value(it)) }))
    fun returnColorList(value: List<godot.scripting.Color>) = returnContainer(CValue.Items(value.map { CValue.Prop(ColorValue(it)) }))

    /** P2-10 — a `NodePath` parameter: a NODE_PATH Variant, or a String the engine would itself parse into one. */
    fun nodePathArg(index: Int): godot.scripting.NodePath? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val type = variantTypeOf(value)
        if (type != GDEXTENSION_VARIANT_TYPE_NODE_PATH && type != GDEXTENSION_VARIANT_TYPE_STRING) return null
        KotlinScriptType.count("arg_reads")
        return variantText(value)?.let { godot.scripting.NodePath(it) }
    }

    /** P2-15 — an `RID` parameter and return. */
    fun ridArg(index: Int): godot.scripting.RID? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val id = readRid(arguments[index.toLong()]) ?: return null
        KotlinScriptType.count("arg_reads")
        return godot.scripting.RID(id)
    }

    fun returnRid(value: godot.scripting.RID) {
        writeRid(rReturn, value.id)
        ok(rError)
    }

    fun returnNodePath(value: godot.scripting.NodePath) {
        memScoped {
            val built = buildNodePath(this, value.path)
            if (built == null) variantWriteNil(rReturn) else {
                Gd.variantNewCopy?.invoke(rReturn, built.pointer)
                built.destroy()
            }
        }
        ok(rError)
    }

    /** P5-14 — a script `enum class` return: the entry's ordinal, as the engine INT. */
    fun returnEnum(value: Enum<*>) = returnLong(value.ordinal.toLong())

    /** P5-30 — a declared `Int`/`Float` return, widened to the engine's INT/FLOAT. */
    fun returnInt(value: Int) = returnLong(value.toLong())

    fun returnFloat(value: Float) = returnDouble(value.toDouble())

    fun returnShort(value: Short) = returnLong(value.toLong())

    fun returnByte(value: Byte) = returnLong(value.toLong())

    fun returnUInt(value: UInt) = returnLong(value.toLong())

    fun returnUShort(value: UShort) = returnLong(value.toLong())

    fun returnUByte(value: UByte) = returnLong(value.toLong())

    /** An engine INT is signed: a ULong above Long.MAX cannot be answered and fails the call rather than wrap. */
    fun returnULong(value: ULong) {
        if (value > Long.MAX_VALUE.toULong()) {
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnLong(value.toLong())
    }

    fun returnLong(value: Long) {
        variantWriteInt(rReturn, value)
        ok(rError)
    }

    fun returnDouble(value: Double) {
        variantWriteFloat(rReturn, value)
        ok(rError)
    }

    fun returnAStarCost(value: Double) {
        if (value.isFinite() && value.toFloat().isInfinite()) {
            // The pinned engine reads these results as real_t. Declining an unrepresentable
            // finite cost lets GDVIRTUAL use the original distance or the configured grid heuristic.
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnDouble(value)
    }

    fun returnBoolean(value: Boolean) {
        variantWriteBool(rReturn, value)
        ok(rError)
    }

    /**
     * 4.8 exports no `variant_assign`, and the slot the engine hands us is a live Variant it owns
     * (`ScriptInstanceExtension::call` forwards `Variant &r_ret` straight through,
     * script_language_extension.h:915-923), so the write here is the from-type constructor over the top of
     * it. That is only safe because the slot arrives NIL: `Object::callp` declares the return Variant
     * unassigned and GDScript's `Callable::callp` passes a fresh one, and a NIL Variant holds no resources
     * (`core/variant/variant.h` unions over `Ref<RefCounted>`-style members that are null at NIL).
     *
     * **Property getters use the same slot discipline without a "destroy first" step**, for a reason that had
     * to be corrected once: `Object::get` declares `Variant ret;`
     * ([core/object/object.cpp:271-279](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271))
     * and `Variant`'s `Type type = NIL;` default member initializer
     * ([core/variant/variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)) runs
     * even though the constructor body is empty
     * ([variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)), and the typedef
     * calls the slot the *initialised* flavour
     * (`GDExtensionScriptInstanceGet.r_ret` is `GDExtensionVariantPtr`, gdextension_interface.h:578 vs :140).
     * So the slot arrives **live and NIL**: constructing in place is what a successful answer does, and
     * "destroy then construct" is legal but unnecessary here. An earlier revision of these comments called the
     * slot uninitialised and treated not-writing as UB — retracted 2026-11-01, see spec §4 "返回槽初始化契约更正".
     * What remains forbidden is constructing over a slot that may already hold a value. See
     * `KotlinScriptProperties.kt`.
     */
    fun returnString(value: String) {
        variantWriteString(rReturn, value)
        ok(rError)
    }

    /**
     * A declared `StringName` return value — the answer a script gives when the receiver asked for a *name*, not
     * for text: an `AnimationPlayer` track, a node name, a signal name.
     *
     * Written through [variantWriteStringName] rather than [returnString]'s `variantWriteString`, because the two
     * Variants are not interchangeable to GDScript: `var track: StringName = anim.get_track_name(0, 0)` compiles
     * against the declared type, and a TYPE_STRING answer to a call whose published metadata says
     * `TYPE_STRING_NAME` is a conversion the caller has to perform. The failure branch writes NIL and counts
     * `name_fail` — the slot the engine handed over always ends live, as every branch here guarantees.
     */
    fun returnStringName(value: StringName?) {
        if (value == null) {
            variantWriteNil(rReturn)
            ok(rError)
            return
        }
        if (!variantWriteStringName(rReturn, value.text)) {
            variantWriteNil(rReturn)
            KotlinScriptType.count("name_fail")
        }
        ok(rError)
    }

    /**
     * A container return value: build it in our own memory, then let the engine place a duplicate in its slot.
     *
     * `variant_duplicate` is the only 4.8 proc that moves a whole Variant rather than one type's raw value —
     * `memnew_placement(r_ret, Variant(self->duplicate(p_deep)))`
     * ([core/extension/gdextension_interface.cpp:503-506](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L503)),
     * so the payload's lifetime is the engine's: `Array` is copy-on-write behind one `ArrayPrivate *_p`
     * ([core/variant/array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)), which is
     * why a shallow duplicate is enough and why the slot we built can be destroyed right after.
     *
     * A failed build writes NIL and counts `container_fail`, so the two rules every other return keeps still hold:
     * the slot always ends live, and the call always answers an error code.
     *
     * An element that could not be built — the case a `List<RefCounted>` reaches when one of its wrappers' objects
     * died — has already been counted at the site that refused it (`obj_gone` for a dead object, `container_fail`
     * by the container that rolled back), so [returnContainer] does not raise the generic total a second time: a
     * driver reading `container_fail=1` knows one thing went wrong, not two.
     */
    private fun returnContainer(value: CValue) = returnContainer { value.build(this) }

    private fun returnContainer(build: MemScope.() -> VariantSlot?) {
        val duplicate = Gd.variantDuplicate
        memScoped {
            val slot = build()
            when {
                slot == null -> variantWriteNil(rReturn)
                duplicate == null -> {
                    slot.destroy()
                    variantWriteNil(rReturn)
                    KotlinScriptType.count("container_fail")
                }
                else -> {
                    // `p_deep` is 0: the elements this boundary writes are scalars and object ids, and a deep
                    // duplicate would recurse into the engine's own `Array::duplicate`/`Dictionary::duplicate` for
                    // no gain — an OBJECT element's copy is an id+pointer pair either way.
                    duplicate.invoke(slot.pointer, rReturn, 0u.toUByte())
                    slot.destroy()
                }
            }
        }
        ok(rError)
    }

    /** A declared `List<Long>` return value. */
    fun returnLongList(value: List<Long>) = returnContainer(CValue.Items(value.map { CValue.Number(it) }))

    fun returnNullableLongList(value: List<Long?>) =
        returnContainer(CValue.Items(value.map { it?.let { number -> CValue.Number(number) } ?: CValue.Nil }))

    /** Matrix 2.6 — narrow numeric containers return as the engine's INT/FLOAT elements. */
    fun returnIntList(value: List<Int>) = returnLongList(value.map { it.toLong() })

    fun returnShortList(value: List<Short>) = returnLongList(value.map { it.toLong() })

    fun returnByteList(value: List<Byte>) = returnLongList(value.map { it.toLong() })

    fun returnFloatList(value: List<Float>) = returnDoubleList(value.map { it.toDouble() })

    fun returnIntMap(value: Map<String, Int>) = returnLongMap(value.mapValues { it.value.toLong() })

    // Matrix 2.6 (P5-97) — unsigned element returns. A `ULong` element above Long.MAX has no INT spelling: the call is
    // answered NIL with INVALID_METHOD, as the scalar `returnULong` does.
    fun returnUIntList(value: List<UInt>) = returnLongList(value.map { it.toLong() })
    fun returnUShortList(value: List<UShort>) = returnLongList(value.map { it.toLong() })
    fun returnUByteList(value: List<UByte>) = returnLongList(value.map { it.toLong() })
    fun returnULongList(value: List<ULong>) {
        if (value.any { it > Long.MAX_VALUE.toULong() }) return refuseUnsignedReturn()
        returnLongList(value.map { it.toLong() })
    }
    fun returnUIntMap(value: Map<String, UInt>) = returnLongMap(value.mapValues { it.value.toLong() })
    fun returnUShortMap(value: Map<String, UShort>) = returnLongMap(value.mapValues { it.value.toLong() })
    fun returnUByteMap(value: Map<String, UByte>) = returnLongMap(value.mapValues { it.value.toLong() })
    fun returnULongMap(value: Map<String, ULong>) {
        if (value.values.any { it > Long.MAX_VALUE.toULong() }) return refuseUnsignedReturn()
        returnLongMap(value.mapValues { it.value.toLong() })
    }

    // NIL retains an absent cell; a present UInt64 outside signed Variant INT refuses the whole result.
    fun returnNullableULongList(value: List<ULong?>) {
        returnNullableLongList(nullableULongListForVariant(value) ?: return refuseUnsignedReturn())
    }

    fun returnNullableULongMap(value: Map<String, ULong?>) {
        returnNullableLongMap(nullableULongMapForVariant(value) ?: return refuseUnsignedReturn())
    }

    fun returnIntKeyNullableULongMap(value: Map<Long, ULong?>) {
        returnIntKeyNullableLongMap(nullableULongMapForVariant(value) ?: return refuseUnsignedReturn())
    }

    private fun refuseUnsignedReturn() {
        variantWriteNil(rReturn)
        rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    }

    fun returnShortMap(value: Map<String, Short>) = returnLongMap(value.mapValues { it.value.toLong() })

    fun returnByteMap(value: Map<String, Byte>) = returnLongMap(value.mapValues { it.value.toLong() })

    fun returnFloatMap(value: Map<String, Float>) = returnDoubleMap(value.mapValues { it.value.toDouble() })

    /** A declared `List<String>` return value; GDScript receives an untyped `Array` of `String`s. */
    fun returnStringList(value: List<String>) = returnContainer(CValue.Items(value.map { CValue.Text(it) }))

    fun returnPackedStringArray(value: godot.scripting.PackedStringArray) =
        returnContainer(CValue.PackedTexts(value.values))

    fun returnPackedByteArray(value: PackedByteArray) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, value.values.map { CValue.Number(it.toLong()) }))

    fun returnPackedInt32Array(value: PackedInt32Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, value.values.map { CValue.Number(it.toLong()) }))

    fun returnPackedVector2Array(value: PackedVector2Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, value.values.map { CValue.Prop(Vector2Value(it)) }))

    fun returnShapedTextSelection(value: PackedVector2Array) {
        val spans = value.values
        if (spans.size > 4096 || spans.any { !it.x.toFloat().isFinite() || !it.y.toFloat().isFinite() || it.x > it.y }) {
            KotlinScriptType.count("container_fail")
            returnPackedVector2Array(PackedVector2Array(emptyList()))
        } else {
            returnPackedVector2Array(value)
        }
    }

    fun returnPackedInt64Array(value: PackedInt64Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, value.values.map { CValue.Number(it) }))

    fun returnPackedFloat32Array(value: PackedFloat32Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, value.values.map { CValue.Decimal(it.toDouble()) }))

    fun returnPackedFloat64Array(value: PackedFloat64Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, value.values.map { CValue.Decimal(it) }))

    fun returnPackedVector3Array(value: PackedVector3Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, value.values.map { CValue.Prop(Vector3Value(it)) }))

    fun returnPackedVector4Array(value: PackedVector4Array) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, value.values.map { CValue.Prop(Vector4Value(it)) }))

    fun returnPackedColorArray(value: PackedColorArray) =
        returnContainer(CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, value.values.map { CValue.Prop(ColorValue(it)) }))

    fun returnIntRows(value: List<List<Int>>) = returnContainer { buildIntRows(this, value) }

    fun returnNullableIntRows(value: List<List<Int?>>) = returnContainer { buildNullableIntRows(this, value) }

    fun returnDoubleRows(value: List<List<Double>>) = returnContainer { buildDoubleRows(this, value) }

    fun returnNullableDoubleRows(value: List<List<Double?>>) = returnContainer { buildNullableDoubleRows(this, value) }

    fun returnBooleanRows(value: List<List<Boolean>>) = returnContainer { buildBooleanRows(this, value) }

    fun returnLongRows(value: List<List<Long>>) = returnContainer { buildLongRows(this, value) }

    fun returnNullableLongRows(value: List<List<Long?>>) = returnContainer { buildNullableLongRows(this, value) }

    fun returnNullableStringRows(value: List<List<String?>>) = returnContainer { buildNullableStringRows(this, value) }

    fun returnNullableBooleanRows(value: List<List<Boolean?>>) = returnContainer { buildNullableBooleanRows(this, value) }

    fun returnShortRowMap(value: Map<String, List<Short>>) =
        returnContainer { buildShortRowMap(this, value) }

    fun returnNullableShortRowMap(value: Map<String, List<Short?>>) =
        returnContainer { buildNullableShortRowMap(this, value) }

    fun returnIntKeyShortRowMap(value: Map<Long, List<Short>>) =
        returnContainer { buildIntKeyShortRowMap(this, value) }

    fun returnIntKeyNullableShortRowMap(value: Map<Long, List<Short?>>) =
        returnContainer { buildIntKeyNullableShortRowMap(this, value) }

    fun returnUShortRowMap(value: Map<String, List<UShort>>) =
        returnContainer { buildUShortRowMap(this, value) }

    fun returnNullableUShortRowMap(value: Map<String, List<UShort?>>) =
        returnContainer { buildNullableUShortRowMap(this, value) }

    fun returnIntKeyUShortRowMap(value: Map<Long, List<UShort>>) =
        returnContainer { buildIntKeyUShortRowMap(this, value) }

    fun returnIntKeyNullableUShortRowMap(value: Map<Long, List<UShort?>>) =
        returnContainer { buildIntKeyNullableUShortRowMap(this, value) }

    fun returnByteRowMap(value: Map<String, List<Byte>>) =
        returnContainer { buildByteRowMap(this, value) }

    fun returnNullableByteRowMap(value: Map<String, List<Byte?>>) =
        returnContainer { buildNullableByteRowMap(this, value) }

    fun returnIntKeyByteRowMap(value: Map<Long, List<Byte>>) =
        returnContainer { buildIntKeyByteRowMap(this, value) }

    fun returnIntKeyNullableByteRowMap(value: Map<Long, List<Byte?>>) =
        returnContainer { buildIntKeyNullableByteRowMap(this, value) }

    fun returnUByteRowMap(value: Map<String, List<UByte>>) =
        returnContainer { buildUByteRowMap(this, value) }

    fun returnNullableUByteRowMap(value: Map<String, List<UByte?>>) =
        returnContainer { buildNullableUByteRowMap(this, value) }

    fun returnIntKeyUByteRowMap(value: Map<Long, List<UByte>>) =
        returnContainer { buildIntKeyUByteRowMap(this, value) }

    fun returnIntKeyNullableUByteRowMap(value: Map<Long, List<UByte?>>) =
        returnContainer { buildIntKeyNullableUByteRowMap(this, value) }

    fun returnUIntRowMap(value: Map<String, List<UInt>>) =
        returnContainer { buildUIntRowMap(this, value) }

    fun returnNullableUIntRowMap(value: Map<String, List<UInt?>>) =
        returnContainer { buildNullableUIntRowMap(this, value) }

    fun returnIntKeyUIntRowMap(value: Map<Long, List<UInt>>) =
        returnContainer { buildIntKeyUIntRowMap(this, value) }

    fun returnIntKeyNullableUIntRowMap(value: Map<Long, List<UInt?>>) =
        returnContainer { buildIntKeyNullableUIntRowMap(this, value) }

    fun returnIntRowMap(value: Map<String, List<Int>>) =
        returnContainer { buildIntRowMap(this, value) }

    fun returnNullableIntRowMap(value: Map<String, List<Int?>>) =
        returnContainer { buildNullableIntRowMap(this, value) }

    fun returnIntKeyIntRowMap(value: Map<Long, List<Int>>) =
        returnContainer { buildIntKeyIntRowMap(this, value) }

    fun returnIntKeyNullableIntRowMap(value: Map<Long, List<Int?>>) =
        returnContainer { buildIntKeyNullableIntRowMap(this, value) }

    fun returnDoubleRowMap(value: Map<String, List<Double>>) =
        returnContainer { buildDoubleRowMap(this, value) }

    fun returnNullableDoubleRowMap(value: Map<String, List<Double?>>) =
        returnContainer { buildNullableDoubleRowMap(this, value) }

    fun returnIntKeyDoubleRowMap(value: Map<Long, List<Double>>) =
        returnContainer { buildIntKeyDoubleRowMap(this, value) }

    fun returnIntKeyNullableDoubleRowMap(value: Map<Long, List<Double?>>) =
        returnContainer { buildIntKeyNullableDoubleRowMap(this, value) }

    fun returnStringRowMap(value: Map<String, List<String>>) =
        returnContainer { buildStringRowMap(this, value) }

    fun returnNullableStringRowMap(value: Map<String, List<String?>>) =
        returnContainer { buildNullableStringRowMap(this, value) }

    fun returnIntKeyStringRowMap(value: Map<Long, List<String>>) =
        returnContainer { buildIntKeyStringRowMap(this, value) }

    fun returnIntKeyNullableStringRowMap(value: Map<Long, List<String?>>) =
        returnContainer { buildIntKeyNullableStringRowMap(this, value) }

    fun returnBooleanRowMap(value: Map<String, List<Boolean>>) =
        returnContainer { buildBooleanRowMap(this, value) }

    fun returnNullableBooleanRowMap(value: Map<String, List<Boolean?>>) =
        returnContainer { buildNullableBooleanRowMap(this, value) }

    fun returnIntKeyBooleanRowMap(value: Map<Long, List<Boolean>>) =
        returnContainer { buildIntKeyBooleanRowMap(this, value) }

    fun returnIntKeyNullableBooleanRowMap(value: Map<Long, List<Boolean?>>) =
        returnContainer { buildIntKeyNullableBooleanRowMap(this, value) }

    fun returnLongRowMap(value: Map<String, List<Long>>) = returnContainer { buildLongRowMap(this, value) }

    fun returnNullableLongRowMap(value: Map<String, List<Long?>>) = returnContainer { buildNullableLongRowMap(this, value) }

    fun returnIntKeyLongRowMap(value: Map<Long, List<Long>>) = returnContainer { buildIntKeyLongRowMap(this, value) }

    fun returnIntKeyNullableLongRowMap(value: Map<Long, List<Long?>>) =
        returnContainer { buildIntKeyNullableLongRowMap(this, value) }

    fun returnPackedVector2Rows(value: List<List<Vector2>>) = returnContainer { buildPackedVector2Rows(this, value) }

    fun returnPackedColorMap(value: Map<String, PackedColorArray>) = returnContainer { buildPackedColorMap(this, value) }

    fun returnPackedVector2Map(value: Map<String, PackedVector2Array>) = returnContainer { buildPackedVector2Map(this, value) }

    fun returnNamedPackedByteMap(value: Map<StringName, PackedByteArray>) =
        returnContainer { buildNamedPackedByteMap(this, value) }

    fun returnNamedPackedInt32Map(value: Map<StringName, PackedInt32Array>) =
        returnContainer { buildNamedPackedInt32Map(this, value) }

    fun returnNamedPackedInt64Map(value: Map<StringName, PackedInt64Array>) =
        returnContainer { buildNamedPackedInt64Map(this, value) }

    fun returnNamedPackedFloat32Map(value: Map<StringName, PackedFloat32Array>) =
        returnContainer { buildNamedPackedFloat32Map(this, value) }

    fun returnNamedPackedFloat64Map(value: Map<StringName, PackedFloat64Array>) =
        returnContainer { buildNamedPackedFloat64Map(this, value) }

    fun returnNamedPackedStringMap(value: Map<StringName, PackedStringArray>) =
        returnContainer { buildNamedPackedStringMap(this, value) }

    fun returnNamedResourceMap(value: Map<StringName, RefCounted?>, className: String, nullable: Boolean) =
        returnContainer { buildNamedResourceMap(this, value.mapValues { it.value?.instanceId ?: 0L }, className, nullable) }

    fun returnPathResourceMap(value: Map<NodePath, RefCounted?>, className: String, nullable: Boolean) =
        returnContainer { buildPathResourceMap(this, value.mapValues { it.value?.instanceId ?: 0L }, className, nullable) }

    fun returnTextResourceMap(value: Map<String, RefCounted?>, className: String, nullable: Boolean) =
        returnContainer { buildTextResourceMap(this, value.mapValues { it.value?.instanceId ?: 0L }, className, nullable) }

    fun returnNamedAnimationLibraryMap(value: Map<StringName, AnimationLibrary>) =
        returnNamedResourceMap(value, "AnimationLibrary", nullable = false)

    fun returnNullableNamedAnimationLibraryMap(value: Map<StringName, AnimationLibrary?>) =
        returnNamedResourceMap(value, "AnimationLibrary", nullable = true)

    fun returnPathMaterialMap(value: Map<NodePath, Material>) =
        returnPathResourceMap(value, "Material", nullable = false)

    fun returnNullablePathMaterialMap(value: Map<NodePath, Material?>) =
        returnPathResourceMap(value, "Material", nullable = true)

    fun returnPathTexture2DMap(value: Map<NodePath, Texture2D>) =
        returnPathResourceMap(value, "Texture2D", nullable = false)

    fun returnNullablePathTexture2DMap(value: Map<NodePath, Texture2D?>) =
        returnPathResourceMap(value, "Texture2D", nullable = true)

    fun <K : Any, L : Any> returnResourceGroups(
        value: Map<K, Map<L, RefCounted?>>, shape: ResourceGroupShape<K, L>,
    ) = returnContainer {
        if (shape.bounded(value)) shape.build(this, resourceGroupIds(value))
        else {
            KotlinScriptType.count("container_fail")
            null
        }
    }

    fun <K : Any> returnResourceRows(
        value: Map<K, List<RefCounted?>>, shape: ResourceRowShape<K>,
    ) = returnContainer {
        if (shape.bounded(value)) shape.build(this, resourceRowIds(value))
        else {
            KotlinScriptType.count("container_fail")
            null
        }
    }

    fun returnPathPackedVector3Map(value: Map<NodePath, PackedVector3Array>) =
        returnContainer { buildPathPackedVector3Map(this, value) }

    fun returnPathPackedInt32Groups(value: Map<NodePath, List<PackedInt32Array>>) =
        returnContainer { buildPathPackedInt32Groups(this, value) }

    fun returnPathPackedVector2Map(value: Map<NodePath, PackedVector2Array>) =
        returnContainer { buildPathPackedVector2Map(this, value) }

    fun returnPathPackedColorMap(value: Map<NodePath, PackedColorArray>) =
        returnContainer { buildPathPackedColorMap(this, value) }

    fun returnNamedPackedVector2Map(value: Map<StringName, PackedVector2Array>) =
        returnContainer { buildNamedPackedVector2Map(this, value) }

    fun returnNamedPackedVector3Map(value: Map<StringName, PackedVector3Array>) =
        returnContainer { buildNamedPackedVector3Map(this, value) }

    fun returnNamedPackedVector4Map(value: Map<StringName, PackedVector4Array>) =
        returnContainer { buildNamedPackedVector4Map(this, value) }

    fun returnNamedPackedColorMap(value: Map<StringName, PackedColorArray>) =
        returnContainer { buildNamedPackedColorMap(this, value) }

    fun returnPackedVector3Map(value: Map<String, PackedVector3Array>) = returnContainer { buildPackedVector3Map(this, value) }

    fun returnPackedVector2Groups(value: Map<String, List<PackedVector2Array>>) =
        returnContainer { buildPackedVector2Groups(this, value) }

    fun returnPackedVector4Groups(value: Map<String, List<PackedVector4Array>>) =
        returnContainer { buildPackedVector4Groups(this, value) }

    fun returnPackedColorGroups(value: Map<String, List<PackedColorArray>>) =
        returnContainer { buildPackedColorGroups(this, value) }

    fun returnPackedFloat32Groups(value: Map<String, List<PackedFloat32Array>>) =
        returnContainer { buildPackedFloat32Groups(this, value) }

    fun returnPackedFloat64Groups(value: Map<String, List<PackedFloat64Array>>) =
        returnContainer { buildPackedFloat64Groups(this, value) }

    fun returnPackedInt32Groups(value: Map<String, List<PackedInt32Array>>) =
        returnContainer { buildPackedInt32Groups(this, value) }

    fun returnPackedInt64Groups(value: Map<String, List<PackedInt64Array>>) =
        returnContainer { buildPackedInt64Groups(this, value) }

    fun returnPackedStringGroups(value: Map<String, List<PackedStringArray>>) =
        returnContainer { buildPackedStringGroups(this, value) }

    fun returnPackedByteGroups(value: Map<String, List<PackedByteArray>>) =
        returnContainer { buildPackedByteGroups(this, value) }

    fun returnNamedPackedByteGroups(value: Map<StringName, List<PackedByteArray>>) =
        returnContainer { buildNamedPackedByteGroups(this, value) }

    fun returnNamedPackedInt32Groups(value: Map<StringName, List<PackedInt32Array>>) =
        returnContainer { buildNamedPackedInt32Groups(this, value) }

    fun returnNamedPackedInt64Groups(value: Map<StringName, List<PackedInt64Array>>) =
        returnContainer { buildNamedPackedInt64Groups(this, value) }

    fun returnNamedPackedFloat32Groups(value: Map<StringName, List<PackedFloat32Array>>) =
        returnContainer { buildNamedPackedFloat32Groups(this, value) }

    fun returnNamedPackedFloat64Groups(value: Map<StringName, List<PackedFloat64Array>>) =
        returnContainer { buildNamedPackedFloat64Groups(this, value) }

    fun returnNamedPackedVector2Groups(value: Map<StringName, List<PackedVector2Array>>) =
        returnContainer { buildNamedPackedVector2Groups(this, value) }

    fun returnNamedPackedVector4Groups(value: Map<StringName, List<PackedVector4Array>>) =
        returnContainer { buildNamedPackedVector4Groups(this, value) }

    fun returnNamedPackedColorGroups(value: Map<StringName, List<PackedColorArray>>) =
        returnContainer { buildNamedPackedColorGroups(this, value) }

    fun returnNamedPackedStringGroups(value: Map<StringName, List<PackedStringArray>>) =
        returnContainer { buildNamedPackedStringGroups(this, value) }

    fun returnNamedPackedVector3Groups(value: Map<StringName, List<PackedVector3Array>>) =
        returnContainer { buildNamedPackedVector3Groups(this, value) }

    fun returnPackedVector3Groups(value: Map<String, List<PackedVector3Array>>) =
        returnContainer { buildPackedVector3Groups(this, value) }

    fun returnPackedVector4Map(value: Map<String, PackedVector4Array>) = returnContainer { buildPackedVector4Map(this, value) }

    fun returnPackedInt32Map(value: Map<String, PackedInt32Array>) =
        returnContainer { buildPackedInt32Map(this, value) }
    fun returnPackedInt64Map(value: Map<String, PackedInt64Array>) =
        returnContainer { buildPackedInt64Map(this, value) }

    fun returnPackedStringMap(value: Map<String, PackedStringArray>) =
        returnContainer { buildPackedStringMap(this, value) }

    fun returnPackedFloat32Map(value: Map<String, PackedFloat32Array>) =
        returnContainer { buildPackedFloat32Map(this, value) }

    fun returnPackedFloat64Map(value: Map<String, PackedFloat64Array>) =
        returnContainer { buildPackedFloat64Map(this, value) }

    fun returnPackedByteMap(value: Map<String, PackedByteArray>) = returnContainer { buildPackedByteMap(this, value) }

    fun returnPackedBytePages(value: List<List<PackedByteArray>>) = returnContainer { buildPackedBytePages(this, value) }

    fun returnPackedByteRows(value: List<PackedByteArray>) = returnContainer { buildPackedByteRows(this, value) }

    /** P5-187 — a declared `List<List<String>>` return: a typed `Array[PackedStringArray]`, the engine's own shape. */
    fun returnPackedStringRows(value: List<List<String>>) = returnContainer(
        CValue.Items(value.map { CValue.PackedTexts(it) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()))

    fun returnCustomizedTranslationRows(value: List<List<String>>) {
        val snapshot = value.map { row -> row.toList() }
        if (snapshot.any { row -> row.firstOrNull().isNullOrEmpty() && row.getOrNull(1).isNullOrEmpty() }) {
            // Generate POT writes its own context-free empty message header. An additional
            // header invalidates the file. Declining this optional callback keeps all source rows.
            KotlinScriptType.count("container_fail")
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnPackedStringRows(snapshot)
    }

    fun returnMeshBlendShapeArrays(value: godot.scripting.MeshBlendShapeArrays) = returnContainer(meshBlendShapeItems(value))

    fun returnPrimitiveMeshArrays(owner: godot.api.PrimitiveMesh, value: godot.scripting.PrimitiveMeshArrays) {
        val vertices = value.vertices.values
        val normals = value.normals?.values
        val uvs = value.uvs?.values
        val indices = value.indices?.values
        val tangents = value.tangents?.values
        val colors = value.colors?.values
        val secondaryUvs = value.secondaryUvs?.values
        val skin = value.skin
        val invalidSkin = skin != null && run {
            val bones = skin.bones.values
            val weights = skin.weights.values
            val slots = bones.size.toLong()
            (slots != 4L * vertices.size && slots != 8L * vertices.size) ||
                bones.size != weights.size || bones.any { it !in 0..65535 } ||
                weights.any { !it.isFinite() || it < 0.0f || it > 1.0f }
        }
        val drawCount = indices?.size ?: vertices.size
        // A script declared on PrimitiveMesh can be installed on a PointMesh by Godot.
        val points = NodeAccess.isClassOf(owner.instanceId, "PointMesh")
        // PrimitiveMesh::_update reverses indexed normals in triples even on a PointMesh.
        val invalidTopology = if (points) {
            vertices.isEmpty() || drawCount == 0 ||
                (normals != null && indices != null && drawCount % 3 != 0 && owner.flipFaces)
        } else {
            vertices.size < 3 || drawCount < 3 || drawCount % 3 != 0
        }
        // PrimitiveMesh supplies no format flags, so each custom slot is RGBA8_UNORM.
        val customChannels = arrayOf(value.custom0, value.custom1, value.custom2, value.custom3)
        val customSize = 4L * vertices.size
        val invalidCustom = customChannels.any { it != null && it.values.size.toLong() != customSize }
        if (invalidTopology || invalidCustom ||
            (normals != null && normals.size != vertices.size) || (uvs != null && uvs.size != vertices.size) ||
            (tangents != null && tangents.size.toLong() != 4L * vertices.size) ||
            (colors != null && colors.size != vertices.size) ||
            (secondaryUvs != null && secondaryUvs.size != vertices.size) ||
            (indices != null && indices.any { it < 0 || it >= vertices.size }) || invalidSkin
        ) {
            KotlinScriptType.count("container_fail")
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        // RenderingServer's ArrayType slots. Unused channels must remain NIL.
        val fields = MutableList<CValue>(13) { CValue.Nil }
        fields[0] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, vertices.map { CValue.Prop(Vector3Value(it)) })
        if (normals != null) {
            fields[1] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, normals.map { CValue.Prop(Vector3Value(it)) })
        }
        if (tangents != null) {
            fields[2] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, tangents.map { CValue.Decimal(it.toDouble()) })
        }
        if (colors != null) {
            fields[3] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, colors.map { CValue.Prop(ColorValue(it)) })
        }
        if (secondaryUvs != null) {
            fields[5] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, secondaryUvs.map { CValue.Prop(Vector2Value(it)) })
        }
        if (uvs != null) {
            fields[4] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, uvs.map { CValue.Prop(Vector2Value(it)) })
        }
        for ((slot, channel) in customChannels.withIndex()) {
            if (channel != null) {
                fields[6 + slot] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
                    channel.values.map { CValue.Number(it.toLong()) })
            }
        }
        if (skin != null) {
            fields[10] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
                skin.bones.values.map { CValue.Number(it.toLong()) })
            fields[11] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
                skin.weights.values.map { CValue.Decimal(it.toDouble()) })
        }
        if (indices != null) {
            fields[12] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, indices.map { CValue.Number(it.toLong()) })
        }
        returnContainer(CValue.Items(fields))
    }

    fun returnFontGlyphContours(value: FontGlyphContours) = returnContainer(fontGlyphContourValues(value))

    fun returnFontVariationCoordinates(value: FontVariationCoordinates) = returnContainer {
        buildDictionaryEntries(this, fontVariationEntries(value), 0L, 0L)
    }

    fun returnFontFeatureOverrides(value: FontFeatureOverrides) = returnContainer {
        buildDictionaryEntries(this, fontFeatureEntries(value), 0L, 0L)
    }

    fun returnShapedTextObjectKeys(value: ShapedTextObjectKeys) = returnContainer(
        CValue.Items(value.keys.map { key ->
            when (key) {
                is ShapedTextObjectKeys.Key.Text -> CValue.Text(key.value)
                is ShapedTextObjectKeys.Key.Name -> CValue.Name(key.value.text)
                is ShapedTextObjectKeys.Key.Path -> CValue.Prop(NodePathValue(key.value))
                is ShapedTextObjectKeys.Key.Integer -> CValue.Number(key.value)
            }
        })
    )

    fun returnXrSystemInfo(value: XrSystemInfo) = returnContainer {
        val entries = value.fields.map { (name, field) ->
            CValue.Name(name.text) to when (field) {
                is XrSystemInfo.Field.Text -> CValue.Text(field.value)
                is XrSystemInfo.Field.Integer -> CValue.Number(field.value)
                is XrSystemInfo.Field.Decimal -> CValue.Decimal(field.value)
                is XrSystemInfo.Field.Flag -> CValue.Flag(field.value)
            }
        }
        buildDictionaryEntries(this, entries, 0L, 0L)
    }

    fun returnFontSupportedFeatures(value: FontSupportedFeatures) = returnContainer {
        val entries = value.features.map { (tag, feature) ->
            CValue.Number(tag.toLong()) to CValue.Entries(buildList {
                add("type" to CValue.Number(feature.type.value))
                add("hidden" to CValue.Flag(feature.hidden))
                feature.label?.let { add("label" to CValue.Text(it)) }
            })
        }
        buildDictionaryEntries(this, entries, 0L, 0L)
    }

    fun returnFontOpenTypeNames(value: FontOpenTypeNames) = returnContainer(
        CValue.Entries(value.languages.map { (language, names) ->
            language to CValue.Entries(names.map { (field, text) -> field to CValue.Text(text) })
        })
    )

    fun returnFontVariationAxes(value: FontVariationAxes) {
        val axes = value.axes
        val valid = axes.size <= 256 && axes.all { it.default in it.minimum..it.maximum } &&
            axes.mapTo(HashSet()) { it.tag }.size == axes.size
        if (!valid) KotlinScriptType.count("container_fail")
        val entries = if (valid) axes.map { axis ->
            CValue.Number(axis.tag.toLong()) to CValue.Prop(Vector3iValue(Vector3i(axis.minimum, axis.maximum, axis.default)))
        } else emptyList()
        returnContainer { buildDictionaryEntries(this, entries, 0L, 0L) }
    }

    fun returnFontSizeCacheInfo(value: FontSizeCacheInfo) {
        val entries = value.entries
        val valid = entries.size <= 256 && entries.all { entry ->
            entry.sizePx.x >= 0 && entry.sizePx.y >= 0 &&
                entry.glyphs >= 0 && entry.textures >= 0 && entry.texturesSize >= 0 &&
                (entry.viewportOversampling?.let { it.isFinite() && it > 0.0 } ?: true)
        }
        if (!valid) KotlinScriptType.count("container_fail")
        val rows = if (valid) entries.map { entry ->
            CValue.Entries(buildList {
                add("size_px" to CValue.Prop(Vector2iValue(entry.sizePx)))
                add("glyphs" to CValue.Number(entry.glyphs))
                add("textures" to CValue.Number(entry.textures))
                add("textures_size" to CValue.Number(entry.texturesSize))
                entry.viewportOversampling?.let { add("viewport_oversampling" to CValue.Decimal(it)) }
            })
        } else emptyList()
        returnContainer(CValue.Items(rows, elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    fun returnCameraFeedFormats(value: CameraFeedFormats) {
        val formats = cameraFeedFormatItems(value)
        if (formats == null) KotlinScriptType.count("container_fail")
        // CameraFeed::get_formats uses an empty untyped Array as its native no-formats result.
        returnContainer(CValue.Items(formats.orEmpty()))
    }

    fun returnAudioStreamParameters(value: AudioStreamParameters) {
        val items = audioStreamParameterItems(value)
        if (items == null) KotlinScriptType.count("container_fail")
        returnContainer(CValue.Items(items.orEmpty(), elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    /**
     * P5-346b — a declared `CodeCompletionOptions` return: a typed `Array[Dictionary]`, the shape the engine's own
     * `GDVIRTUAL1RC` can assign (see [codeCompletionCandidateItems]).
     *
     * Unlike [returnAudioStreamParameters], a refused record is **not** published as an empty list. Here an empty
     * answer is a statement the engine acts on — "nothing to complete" runs `cancel_code_completion()`
     * ([scene/gui/code_edit.cpp:3900-3902](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3900)) — so writing an empty array for an answer
     * this layer could not build would make the popup close for a reason the script never gave. The call fails
     * instead, counted, and the engine's own `GDVIRTUAL_CALL` return value is what says so.
     */
    fun returnCodeCompletionOptions(value: godot.scripting.CodeCompletionOptions) {
        val items = codeCompletionCandidateItems(value)
        if (items == null) {
            KotlinScriptType.count("container_fail")
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnContainer(CValue.Items(items, elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    fun returnGltfExportProperties(value: godot.scripting.GltfExportProperties) {
        val names = HashSet<String>()
        val items = value.properties.map { property ->
            if (property.name.isEmpty() || property.name.contains(Char.MIN_VALUE) || !names.add(property.name) ||
                property.type !in 0L..GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY.toLong() ||
                property.hint !in 0L..Int.MAX_VALUE.toLong() || property.usage !in 0L..UInt.MAX_VALUE.toLong()
            ) {
                rejectExportOptionsReturn()
                return
            }
            CValue.Entries(listOf(
                "name" to CValue.Text(property.name),
                "type" to CValue.Number(property.type),
                "class_name" to CValue.Text(property.className),
                "hint" to CValue.Number(property.hint),
                "hint_string" to CValue.Text(property.hintString),
                "usage" to CValue.Number(property.usage),
            ))
        }
        returnContainer(CValue.Items(items, elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    fun returnExportPresetOptions(value: godot.scripting.ExportPresetOptions) = returnExportOptions(value, forPlugin = false)

    fun returnExportPluginOptions(value: godot.scripting.ExportPresetOptions) = returnExportOptions(value, forPlugin = true)

    fun returnExportPresetOverrides(value: godot.scripting.ExportPresetOverrides) {
        val overrides = exportPresetOverrideValues(value)
        if (overrides == null) {
            rejectExportOptionsReturn()
            return
        }
        returnContainer(overrides)
    }

    private fun returnExportOptions(value: godot.scripting.ExportPresetOptions, forPlugin: Boolean) {
        val items = exportPresetOptionItems(value, forPlugin)
        if (items == null) {
            rejectExportOptionsReturn()
            return
        }
        returnContainer(CValue.Items(items, elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    private fun rejectExportOptionsReturn() {
        KotlinScriptType.count("container_fail")
        variantWriteNil(rReturn)
        rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    }

    /**
     * P5-347a — a declared `AnimationNodeParameters` return: an `Array` of the six-key records
     * `PropertyInfo::from_dict` reads (see [animationNodeParameterItems]).
     *
     * The refusal follows [returnCodeCompletionOptions], not [returnAudioStreamParameters]. Publishing an empty list
     * would be an answer the script never gave, and here the engine acts on that answer in a way a game cannot undo:
     * a failed `GDVIRTUAL_CALL` at scene/animation/animation_tree.cpp:46 skips the loop and the hub then lists only the
     * three timing parameters it appends itself (:54-56) — the same outcome, but reached without this layer having
     * claimed the script named nothing. Counting the failure in `container_fail` — not in `err_invalid_argument`, which
     * only [invalidArgument] opens for an argument that would not convert, nor in `err_invalid_method`, which only the
     * method-miss path opens (`invalidMethod`, KotlinScript.kt:1953-1956) — and answering the call as
     * `GDEXTENSION_CALL_ERROR_INVALID_METHOD` keeps "the script's answer was unusable" and "the script answered
     * nothing" two different facts in the ledger.
     */
    fun returnAnimationNodeParameters(value: godot.scripting.AnimationNodeParameters) {
        val items = animationNodeParameterItems(value)
        if (items == null) {
            KotlinScriptType.count("container_fail")
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnContainer(CValue.Items(items, elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()))
    }

    /**
     * P5-347b — a declared `AnimationNodeChildren` return: the key/value pairs the engine walks with
     * `Dictionary cn; GDVIRTUAL_CALL(_get_child_nodes, cn)`
     * ([scene/animation/animation_tree.cpp:96-105](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L96);
     * see [animationNodeChildEntries] for the four rules and the line each comes from).
     *
     * An **untyped** `Dictionary`, deliberately: the engine's own reader only ever asks the pairs, and GDScript's
     * literal `{alpha: node}` is untyped too, so a typed answer would be one more thing the two channels could
     * disagree about for no engine-visible gain — unlike [returnPackedStringRows], where the engine's caller reads
     * `Array[PackedStringArray]` and a plain `Array` would not convert.
     *
     * The refusal follows [returnAnimationNodeParameters], not [returnAudioStreamParameters]. The engine's `if` at :98
     * treats a *failed* call as "this node has no children" and pushes nothing, which is the same shape of hub as an
     * empty dictionary the script genuinely answered — so publishing empty would turn "the answer was unusable" into
     * "the script said nothing", and on this virtual there is no later consequence (a leaf) that would make the two
     * distinguishable. `container_fail` plus `GDEXTENSION_CALL_ERROR_INVALID_METHOD` keeps them two facts; the ledger
     * does not open `err_invalid_argument` here (that is [invalidArgument]'s, for an argument that would not convert)
     * and `ok(rError)` at the bottom of [returnContainer] is never reached, so the error code stays the one written.
     */
    fun returnAnimationNodeChildren(value: godot.scripting.AnimationNodeChildren) {
        val entries = animationNodeChildEntries(value)
        if (entries == null) {
            KotlinScriptType.count("container_fail")
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnContainer(CValue.Entries(entries))
    }

    /** Color transitions for one line. Refuse invalid columns before constructing any Variant. */
    fun returnSyntaxHighlighting(value: godot.scripting.SyntaxHighlighting) {
        if (value.colors.keys.any { it < 0 }) {
            variantWriteNil(rReturn)
            rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            return
        }
        returnContainer(CValue.LineColors(value.colors))
    }

    /** P5-28 — a declared `List<StringName>` return: an `Array` of real STRING_NAME elements. */
    fun returnStringNameList(value: List<godot.scripting.StringName>) =
        returnContainer(CValue.Items(value.map { CValue.Name(it.text) }))

    fun returnNullableStringNameList(value: List<StringName?>) =
        returnContainer(CValue.Items(value.map { it?.let { name -> CValue.Name(name.text) } ?: CValue.Nil }))

    fun returnNullableNodePathList(value: List<NodePath?>) = returnContainer(CValue.Items(
        value.map { if (it == null) CValue.Nil else CValue.Prop(NodePathValue(it)) },
    ))

    fun returnNullableVector2List(value: List<Vector2?>) = returnContainer(CValue.Items(
        value.map { if (it == null) CValue.Nil else CValue.Prop(Vector2Value(it)) },
    ))

    fun returnNullableVector2iList(value: List<Vector2i?>) = returnContainer(CValue.Items(
        value.map { if (it == null) CValue.Nil else CValue.Prop(Vector2iValue(it)) },
    ))

    /** P5-28 — a declared `Map<String, StringName>` return. */
    fun returnStringNameMap(value: Map<String, godot.scripting.StringName>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Name(value.text) }))

    fun returnNullableStringNameMap(value: Map<String, StringName?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (item?.let { CValue.Name(it.text) } ?: CValue.Nil)
        }, typedStringKeys = true))

    fun returnNullableNodePathMap(value: Map<String, NodePath?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (if (item == null) CValue.Nil else CValue.Prop(NodePathValue(item)))
        }, typedStringKeys = true))

    fun returnNullableVector2Map(value: Map<String, Vector2?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (if (item == null) CValue.Nil else CValue.Prop(Vector2Value(item)))
        }, typedStringKeys = true))

    fun returnNullableVector2iMap(value: Map<String, Vector2i?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (if (item == null) CValue.Nil else CValue.Prop(Vector2iValue(item)))
        }, typedStringKeys = true))

    /** A declared `List<Double>` return value; GDScript receives an untyped `Array` of floats. */
    fun returnDoubleList(value: List<Double>) = returnContainer(CValue.Items(value.map { CValue.Decimal(it) }))

    fun returnNullableDoubleList(value: List<Double?>) =
        returnContainer(CValue.Items(value.map { it?.let { decimal -> CValue.Decimal(decimal) } ?: CValue.Nil }))

    fun returnNullableBooleanList(value: List<Boolean?>) =
        returnContainer(CValue.Items(value.map { it?.let { flag -> CValue.Flag(flag) } ?: CValue.Nil }))

    fun returnNullableStringList(value: List<String?>) =
        returnContainer(CValue.Items(value.map { it?.let { text -> CValue.Text(text) } ?: CValue.Nil }))

    /** A declared `List<Boolean>` return value. */
    fun returnBooleanList(value: List<Boolean>) = returnContainer(CValue.Items(value.map { CValue.Flag(it) }))

    /** A declared `Map<String, Double>` return value. */
    fun returnDoubleMap(value: Map<String, Double>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Decimal(value) }))

    fun returnNullableDoubleMap(value: Map<String, Double?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (item?.let { CValue.Decimal(it) } ?: CValue.Nil)
        }, typedStringKeys = true))

    fun returnNullableBooleanMap(value: Map<String, Boolean?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (item?.let { CValue.Flag(it) } ?: CValue.Nil)
        }, typedStringKeys = true))

    fun returnNullableStringMap(value: Map<String, String?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (item?.let { CValue.Text(it) } ?: CValue.Nil)
        }, typedStringKeys = true))

    /** A declared `Map<String, Boolean>` return value. */
    fun returnBooleanMap(value: Map<String, Boolean>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Flag(value) }))

    /** A declared `Map<String, Long>` return value. */
    fun returnLongMap(value: Map<String, Long>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Number(value) }))

    private fun returnIntKeyMap(value: Map<Long, Long?>, valueType: GDExtensionVariantType) = returnContainer {
        buildIntKeyLongDictionary(this, value, valueType)
    }

    fun returnIntKeyLongMap(value: Map<Long, Long>) = returnIntKeyMap(value, GDEXTENSION_VARIANT_TYPE_INT)

    /** The keys stay typed INT; Variant values are required to represent both INT and NIL. */
    fun returnNestedInt64Map(value: Map<String, Map<Long, Long>>) =
        returnContainer { buildNestedInt64Map(this, value) }

    fun returnNameKeyNestedNullableInt64Map(value: Map<StringName, Map<Long, Long?>>) =
        returnContainer { buildNameKeyNestedNullableInt64Map(this, value) }

    fun returnIntKeyNestedNullableInt64Map(value: Map<Long, Map<Long, Long?>>) =
        returnContainer { buildIntKeyNestedNullableInt64Map(this, value) }

    fun returnNameKeyNestedInt64Map(value: Map<StringName, Map<Long, Long>>) =
        returnContainer { buildNameKeyNestedInt64Map(this, value) }

    fun returnIntKeyNestedInt64Map(value: Map<Long, Map<Long, Long>>) =
        returnContainer { buildIntKeyNestedInt64Map(this, value) }

    fun returnNestedNullableInt64Map(value: Map<String, Map<Long, Long?>>) =
        returnContainer { buildNestedNullableInt64Map(this, value) }

    fun returnNameKeyNestedDoubleMap(value: Map<StringName, Map<Long, Double>>) =
        returnContainer { buildNameKeyNestedDoubleMap(this, value) }

    fun returnNameKeyNestedNullableDoubleMap(value: Map<StringName, Map<Long, Double?>>) =
        returnContainer { buildNameKeyNestedNullableDoubleMap(this, value) }

    fun returnNestedDoubleMap(value: Map<String, Map<Long, Double>>) =
        returnContainer { buildNestedDoubleMap(this, value) }

    fun returnNestedNullableDoubleMap(value: Map<String, Map<Long, Double?>>) =
        returnContainer { buildNestedNullableDoubleMap(this, value) }

    fun returnIntKeyNestedDoubleMap(value: Map<Long, Map<Long, Double>>) =
        returnContainer { buildIntKeyNestedDoubleMap(this, value) }

    fun returnIntKeyNestedNullableDoubleMap(value: Map<Long, Map<Long, Double?>>) =
        returnContainer { buildIntKeyNestedNullableDoubleMap(this, value) }

    fun returnIntKeyNullableLongMap(value: Map<Long, Long?>) = returnIntKeyMap(value, GDEXTENSION_VARIANT_TYPE_NIL)

    fun returnIntKeyNullableDoubleMap(value: Map<Long, Double?>) =
        returnContainer { buildIntKeyNullableDoubleDictionary(this, value) }

    fun returnIntKeyNullableBooleanMap(value: Map<Long, Boolean?>) =
        returnContainer { buildIntKeyNullableBooleanDictionary(this, value) }

    fun returnIntKeyNullableStringMap(value: Map<Long, String?>) =
        returnContainer { buildIntKeyNullableStringDictionary(this, value) }

    fun returnIntKeyNullableStringNameMap(value: Map<Long, StringName?>) =
        returnContainer { buildIntKeyNullableStringNameDictionary(this, value) }

    fun returnIntKeyNullableNodePathMap(value: Map<Long, NodePath?>) =
        returnContainer { buildIntKeyNullableNodePathDictionary(this, value) }

    fun returnIntKeyNullableVector2Map(value: Map<Long, Vector2?>) =
        returnContainer { buildIntKeyNullableVector2Dictionary(this, value) }

    fun returnIntKeyNullableVector2iMap(value: Map<Long, Vector2i?>) =
        returnContainer { buildIntKeyNullableVector2iDictionary(this, value) }

    fun returnNullableLongMap(value: Map<String, Long?>) =
        returnContainer(CValue.Entries(value.entries.map { (key, item) ->
            key to (item?.let { CValue.Number(it) } ?: CValue.Nil)
        }))

    /** A declared `Map<String, String>` return value. */
    fun returnStringMap(value: Map<String, String>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Text(value) }))

    /**
     * A declared `List<Node>` return value. GDScript receives an untyped `Array` of object Variants, which is what
     * a `for child in array` loop wants.
     *
     * One dead wrapper refuses the whole answer — NIL to GDScript, `obj_gone` plus `container_fail` to the ledger —
     * rather than writing an OBJECT Variant whose `ObjData::obj` dangles: the engine's own readers of such a
     * Variant dereference it (`Variant::callp`
     * [core/variant/variant_call.cpp:1390-1406](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_call.cpp#L1390)
     * guards only in DEBUG builds), so a half-written array is a crash handed to the caller, not a value.
     */
    fun returnNodeList(value: List<Node>) =
        returnContainer(CValue.Items(value.map { CValue.Instance(it.instanceId) }))

    /** A declared `List<Node2D>` return value. */
    fun returnNode2DList(value: List<Node2D>) =
        returnContainer(CValue.Items(value.map { CValue.Instance(it.instanceId) }))

    /**
     * A declared `List<RefCounted>` return value — the handover this task exists to define.
     *
     * Each element is written with `Variant(const Object *)`, which for a counted object runs `init_ref()`
     * ([core/variant/variant.cpp:2540-2547](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2540)),
     * so **the array owns one reference per element** and GDScript may keep the element past this call. The
     * temporary slot the element was built in is destroyed right after the append, so exactly one reference lands
     * per element rather than two; and the script's own wrapper stays a borrow, so `owned_open` does not move.
     * Case I of scene/object_list_probe.gd measures that arithmetic through the argument channel, because a
     * driver-side `array[0]` is itself a Variant copy and adds a reference of its own.
     */
    fun returnRefCountedList(value: List<RefCounted>) =
        returnContainer(CValue.Items(value.map { CValue.Instance(it.instanceId) }))

    /** A declared `Map<String, Node>` return value. */
    fun returnNodeMap(value: Map<String, Node>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Instance(value.instanceId) }))

    /** A declared `Map<String, Node2D>` return value. */
    fun returnNode2DMap(value: Map<String, Node2D>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Instance(value.instanceId) }))

    /** A declared `Map<String, RefCounted>` return value — same one-reference-per-value handover as [returnRefCountedList]. */
    fun returnRefCountedMap(value: Map<String, RefCounted>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Instance(value.instanceId) }))

    /**
     * A declared `List<GodotObject>` return value — the mixed container, with the same per-element rule as
     * [returnRefCountedList].
     *
     * The write does not know or care which class an element is: `Variant(Object *)` `init_ref()`s a counted object
     * and stores a plain one as id+pointer
     * ([core/variant/variant.cpp:2541-2549](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2541)),
     * so an array of a resource and a node hands GDScript exactly one reference — for the resource — and nothing
     * for the node. A declared element class would have promised a test this type does not make, which is the
     * difference between `List<Node2D>` and `List<GodotObject>` on this side of the boundary too.
     */
    /** P5-9 — a container of wrapper or script objects, written as the objects they are attached to. */
    fun returnScriptObjectList(value: List<godot.scripting.GodotScript>) =
        returnContainer(CValue.Items(value.map { CValue.Instance(it.instanceId) }))

    fun returnScriptObjectMap(value: Map<String, godot.scripting.GodotScript>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Instance(value.instanceId) }))

    fun returnObjectList(value: List<GodotObject>) =
        returnContainer(CValue.Items(value.map { CValue.Instance(it.instanceId) }))

    /** A declared `Map<String, GodotObject>` return value. */
    fun returnObjectMap(value: Map<String, GodotObject>) =
        returnContainer(CValue.Entries(value.entries.map { (key, value) -> key to CValue.Instance(value.instanceId) }))

    /**
     * A void script method answers through the engine's `Variant ret` slot described on [returnString]. Writing
     * NIL makes the returned value explicit; leaving the slot alone would also be defined, because it arrives as
     * a live NIL Variant. Note the *other* void convention in this ABI: language virtuals whose C++ signature
     * returns nothing get `r_ret == nullptr` (spike 1, verified), and those must not be written at all — see
     * [godot.binding.writeBoolSlot].
     */
    fun returnVoid() {
        variantWriteNil(rReturn)
        ok(rError)
    }

    /**
     * `expected` is the **Variant type** the argument missed (core/variant/callable.h:60), and GDScript
     * renders it with `Variant::get_type_name(Variant::Type(p_err.expected))`
     * (modules/gdscript/gdscript_vm.cpp:144). `get_type_name` has no case for a negative value and falls
     * through to `return ""` (core/variant/variant.cpp:195-199), so writing -1 made the engine report
     * "Cannot convert argument 1 from String to ." Callers hand in the type they wanted, and the slot is
     * `int32_t` (godot-api/4.8-beta2/gdextension_interface.h:175-176).
     *
     * Every error branch here also writes NIL into `rReturn`, for explicitness — not to avoid UB. The slot is
     * the engine's **live** object: `ScriptInstanceExtension::callp` declares `Variant ret;`
     * (core/object/script_language_extension.h:950) and `Variant`'s `Type type = NIL;` default member
     * initializer (core/variant/variant.h:168) runs even though the constructor body is empty, so a branch that
     * filled only `r_error` was already returning a well-formed NIL. Re-constructing NIL over that NIL leaks
     * nothing; over a slot that held a value it would (4.8-beta2 exports no `variant_assign`), which is why the
     * write stays valid only while the arriving slot is empty — verified for `Object::callp`/`Object::get`, and
     * listed as an open audit item for any other caller.
     */
    fun invalidArgument(index: Int, expectedType: GDExtensionVariantType?) {
        variantWriteNil(rReturn)
        KotlinScriptType.count("err_invalid_argument")
        KotlinScriptType.count("dispatch_error")
        rError?.pointed?.apply {
            error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            argument = index
            expected = expectedType?.toLong()?.toInt() ?: 0
        }
    }

    /** Here `expected` is the argument count, not a type — the other half of callable.h:61-62. */
    fun wrongArgumentCount(expected: Int, tooMany: Boolean) {
        variantWriteNil(rReturn)
        KotlinScriptType.count(if (tooMany) "err_too_many" else "err_too_few")
        KotlinScriptType.count("dispatch_error")
        rError?.pointed?.apply {
            this.error = if (tooMany) GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS else GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS
            argument = -1
            this.expected = expected
        }
    }
}

