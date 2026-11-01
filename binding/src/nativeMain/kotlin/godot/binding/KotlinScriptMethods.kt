@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2 spike 3 — the language-semantics half of M2-A.
 *
 * Spike 2 answered method names inside the C-facing callbacks (`_ready` and `kotlin_ping` were written
 * out in two places). This file replaces that with the shape a real Kotlin script has: a class that
 * declares its own method table plus a per-instance state object, and a dispatcher that only knows how
 * to look a name up in that table. No script method name is written in `KotlinScript.kt` any more.
 *
 * Measuring this made a second point clear: the engine, not the language, invokes `_ready`. Godot's
 * `Node::_notification(NOTIFICATION_READY)` runs `GDVIRTUAL_CALL(_ready)` (scene/main/node.cpp:279), and
 * for an object whose script comes from an extension that arrives here as `has_method` + `call_func`. A
 * script therefore only has to *declare* the virtual; dispatching it again from the notification callback
 * runs it twice.
 *
 * The K/N compiler will emit this table from `Player.kt` one day; writing it by hand is the stand-in
 * that proves the dispatch path, so `override fun _ready()` in a script subclass is what the engine's
 * ready call actually reaches.
 */

/** One declared argument of a script method or signal. */
internal class ScriptArg(val name: String, val type: GDExtensionVariantType)

/** One script-visible method: the name the engine calls, its declared signature, and the Kotlin body. */
internal class ScriptMethod(
    val name: String,
    val arguments: List<ScriptArg> = emptyList(),
    /** null means "returns nothing", which the engine sees as a NIL-typed return value. */
    val returnType: GDExtensionVariantType? = null,
    val invoke: (ScriptObject, ScriptCallFrame) -> Unit,
) {
    /** Derived from the declaration, so the arity check and the published list can never disagree. */
    val argumentCount: Int get() = arguments.size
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
internal class ScriptSignal(val name: String, val arguments: List<ScriptArg> = emptyList())

/**
 * The engine-facing mirror of a [ScriptClass]'s methods: one permanent `GDExtensionMethodInfo` array.
 *
 * Same ownership contract as the property table — `ScriptInstanceExtension::get_method_list` copies every
 * element into a `MethodInfo` and then calls `free_method_list_func(instance, minfo, mcount)`
 * ([core/object/script_language_extension.h:913-928](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L913)),
 * so a per-class table plus a counting free callback is legal.
 *
 * Two shapes matter. `return_value` is a `GDExtensionPropertyInfo` **by value**
 * ([gdextension_interface.h:218-231](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L218)),
 * not a pointer, and `MethodInfo(const GDExtensionMethodInfo &)` reads `default_arguments[j]` as live
 * Variants ([core/object/method_info.h:77-89](file:///Users/brian/projects/MMORPG/godot/core/object/method_info.h#L77))
 * ⇒ `default_argument_count` stays 0 with a null array, because a count without real Variants is UB. The
 * return value's own `name` is empty, which is what a `PropertyInfo(Variant::Type)` makes it in the engine.
 */
internal class MethodInfoTable(methods: List<ScriptMethod>) {
    private val nameRefs = methods.map { makeStringName(it.name) }
    private val argumentNameRefs = methods.map { method -> method.arguments.map { makeStringName(it.name) } }

    /** Shared by every empty `class_name` and every return value name — both are the same interned `StringName("")`. */
    private val emptyName = makeStringName("")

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
                        slot.class_name = emptyName.address
                        slot.hint = PROPERTY_HINT_NONE
                        slot.hint_string = emptyString()
                        slot.usage = PROPERTY_USAGE_DEFAULT
                    }
                }
            }
        }

    val count: UInt = methods.size.toUInt()
    val array: CArrayPointer<GDExtensionMethodInfo> =
        nativeHeap.allocArray<GDExtensionMethodInfo>(methods.size.coerceAtLeast(1))

    init {
        for (index in methods.indices) {
            val method = methods[index]
            val slot = array[index]
            slot.name = nameRefs[index].address
            slot.return_value.type = method.returnType ?: GDEXTENSION_VARIANT_TYPE_NIL
            slot.return_value.name = emptyName.address
            slot.return_value.class_name = emptyName.address
            slot.return_value.hint = PROPERTY_HINT_NONE
            slot.return_value.hint_string = emptyString()
            slot.return_value.usage = PROPERTY_USAGE_DEFAULT
            slot.flags = METHOD_FLAGS_DEFAULT.toUInt()
            slot.id = 0
            slot.argument_count = method.arguments.size.toUInt()
            slot.arguments = argumentArrays[index]
            slot.default_argument_count = 0u
            slot.default_arguments = null
        }
    }
}

/**
 * A compiled script class as the language sees it. `newState` runs once per attached instance, which is
 * what makes state per-instance rather than per-`KotlinScript` object.
 */
internal class ScriptClass(
    val name: String,
    private val methods: List<ScriptMethod>,
    val properties: List<ScriptProperty> = emptyList(),
    val signals: List<ScriptSignal> = emptyList(),
    val newState: (className: String, instanceId: Long) -> ScriptObject,
) {
    /** StringNames built once per method: `stringNameEquals` allocates two Variants per comparison. */
    private val nameRefs = methods.map { cachedStringName(it.name) }
    private val propertyRefs = properties.map { cachedStringName(it.name) }
    private val signalRefs = signals.map { cachedStringName(it.name) }

    /** The engine-facing mirror of [properties]; built on first use because it allocates outside the heap. */
    private val propertyInfo: PropertyInfoTable by lazy { PropertyInfoTable(properties) }

    /** The engine-facing mirror of [methods]; same lazy discipline, and the same permanent-storage contract. */
    private val methodInfo: MethodInfoTable by lazy { MethodInfoTable(methods) }

    fun lookup(name: GDExtensionConstStringNamePtr?): ScriptMethod? {
        if (name == null) return null
        for (index in methods.indices) {
            if (stringNameEquals(name, nameRefs[index].address)) return methods[index]
        }
        return null
    }

    fun contains(name: GDExtensionConstStringNamePtr?): Boolean = lookup(name) != null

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
                propertyDict(argument.name, argument.type)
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
    fun methodValues(): List<CValue> = methods.map { method ->
        methodDict(
            name = method.name,
            arguments = method.arguments.map { argument ->
                propertyDict(argument.name, argument.type)
            },
            returnType = method.returnType ?: GDEXTENSION_VARIANT_TYPE_NIL,
        )
    }
}

/**
 * Per-instance Kotlin state — the object a `Player.kt` file compiles into. Every mutable field lives
 * here, never in the callback table, so two nodes sharing one `KotlinScript` get two independent copies.
 */
internal open class ScriptObject(val scriptName: String, val instanceId: Long) {
    var readyCount = 0
    var bumps = 0L
    var readyTag = "none"

    /** Engine virtuals the user may override: the tree hooks, counted per instance. */
    var enterTreeCount = 0
    var exitTreeCount = 0

    /** How many times the Inspector asked this instance for a property warning, and the last name it asked for. */
    var warningAsks = 0
    var lastWarning = "none"

    /** The two exported properties below start here, which is what makes them per-instance defaults. */
    var speed = 1.0
    var lives = 3L

    open fun _ready() {
        readyCount++
        readyTag = "base-ready"
    }

    open fun _enterTree() {
        enterTreeCount++
    }

    open fun _exitTree() {
        exitTreeCount++
    }

    open fun kotlinPing(): String = "pong"

    /** Read back by the acceptance driver; only this instance's own fields, so it doubles as the proof
     *  that dispatch found *this* object rather than a class-level singleton. */
    open fun snapshot(): String =
        "id=$instanceId script=$scriptName ready=$readyCount bumps=$bumps tag=$readyTag " +
            "enter=$enterTreeCount exit=$exitTreeCount warns=$warningAsks last_warn=$lastWarning " +
            "speed=$speed lives=$lives"
}

/** The script the acceptance driver runs against: same table as the base, different `_ready` override. */
internal class PlayerObject(scriptName: String, instanceId: Long) : ScriptObject(scriptName, instanceId) {
    override fun _ready() {
        super._ready()
        readyTag = "player-ready"
    }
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
     * Reads one argument as an engine int. INT's `PtrToArg::EncodeT` is int64 (spike 1) and
     * `get_variant_to_type_constructor(INT)` is `VariantTypeConstructor<int64_t>::type_from_variant`
     * (core/extension/gdextension_interface.cpp:649-654, core/variant/variant_internal.h:1001-1004),
     * so an 8-byte destination is the whole job. A type mismatch answers null and the caller reports
     * `INVALID_ARGUMENT` rather than reinterpreting a Variant it does not hold.
     */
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
     * A name argument as text, accepting both STRING and STRING_NAME because the Inspector passes
     * `SNAME("_get_property_warning")`'s argument as a StringName while a GDScript driver naturally writes a
     * String. `variant_stringify` renders either, and no other reader exists in 4.8.
     */
    fun stringNameArg(index: Int): String? {
        val arguments = args ?: return null
        if (index < 0 || index.toLong() >= argumentCount) return null
        val value = arguments[index.toLong()] ?: return null
        val type = variantTypeOf(value)
        if (type != GDEXTENSION_VARIANT_TYPE_STRING_NAME && type != GDEXTENSION_VARIANT_TYPE_STRING) return null
        KotlinScriptType.count("arg_reads")
        return variantText(value)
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

/**
 * What a compiled `Player.kt` contributes: the class name, the state factory, the method table and the
 * exported-property table. Nothing outside this file names any of these members.
 *
 * `speed` carries `PROPERTY_HINT_RANGE` with the range as text because that is the one hint the Inspector
 * renders differently (a slider) and `hint_string` is the second field of `GDExtensionPropertyInfo` whose
 * width already bit us once (task #6): it is a `String` pointer, not a `StringName`.
 *
 * `lives` is INT for the same reason a second test language would be: it proves the value channel dispatches
 * on the declared Variant type instead of hardcoding one accessor.
 *
 * The `default` of each entry is the state initialiser in [ScriptObject] — the driver asserts that a fresh
 * instance reads back equal to `property_get_revert`, so if the two ever drift apart the run goes red.
 */
internal val playerScriptClass = ScriptClass(
    name = "Player",
    newState = { className, id -> PlayerObject(className, id) },
    methods = listOf(
        // The three engine hooks the node lifecycle actually asks for by name. `_ready` has been in the table
        // since spike 3; `_enter_tree`/`_exit_tree` are the ones M2-B 收尾 adds, and they arrive the same way:
        // `GDVIRTUAL_CALL(_enter_tree)` on a scripted object first tries
        // `_script_instance->callp("_enter_tree", …)`
        // ([core/object/make_virtuals.py:1-8](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L1)),
        // so declaring the name is enough — `notification_func` must not dispatch it again.
        ScriptMethod("_ready") { self, frame ->
            self._ready()
            frame.returnVoid()
        },
        ScriptMethod("_enter_tree") { self, frame ->
            self._enterTree()
            frame.returnVoid()
        },
        ScriptMethod("_exit_tree") { self, frame ->
            self._exitTree()
            frame.returnVoid()
        },
        ScriptMethod("kotlin_ping", returnType = GDEXTENSION_VARIANT_TYPE_STRING) { self, frame ->
            // The counter belongs to the script, not to the dispatch shim: spike 2's `ping=` assertion
            // now measures "the table found this method", which is the same thing from the other side.
            KotlinScriptType.count("ping")
            frame.returnString(self.kotlinPing())
        },
        ScriptMethod(
            "kotlin_bump",
            arguments = listOf(ScriptArg("amount", GDEXTENSION_VARIANT_TYPE_INT)),
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
        ) { self, frame ->
            val amount = frame.longArg(0)
            if (amount == null) {
                frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_INT)
            } else {
                self.bumps += amount
                frame.returnString("bumps=${self.bumps}")
            }
        },
        ScriptMethod("kotlin_state", returnType = GDEXTENSION_VARIANT_TYPE_STRING) { self, frame ->
            frame.returnString(self.snapshot())
        },
        // Two names the *Inspector* calls on the edited object, measured in `logs/m2b-editor-probe.log`
        // (`_get_property_warning:29`, `_is_read_only:1`) and both through `Object::callp`
        // ([editor/inspector/editor_inspector.cpp:315](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L315),
        // [:1003](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L1003),
        // [:4470](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L4470)) —
        // a GDScript author can override them, so parity means putting them in the table.
        //
        // The arity is worth stating because it is the engine's, not ours: `EditorProperty::update_editor_property_status`
        // calls `_get_property_warning` with **zero** arguments while `get_property_warning` passes one. The
        // one-argument declaration is the faithful copy of GDScript's own signature, so the zero-argument call
        // answers TOO_FEW exactly as it would for a GDScript `func _get_property_warning(property)`, and the
        // driver measures that split rather than assuming it.
        ScriptMethod(
            "_get_property_warning",
            arguments = listOf(ScriptArg("property", GDEXTENSION_VARIANT_TYPE_STRING_NAME)),
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
        ) { self, frame ->
            val property = frame.stringNameArg(0)
            if (property == null) {
                frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING_NAME)
            } else {
                self.warningAsks++
                self.lastWarning = property
                frame.returnString(if (property == "lives") "kotlin: lives is managed by the script" else "")
            }
        },
        ScriptMethod("_is_read_only", returnType = GDEXTENSION_VARIANT_TYPE_BOOL) { _, frame ->
            // Nothing this script edits is read-only; the answer has to be a real bool, because the editor
            // does `.operator bool()` on it.
            frame.returnBoolean(false)
        },
    ),
    properties = listOf(
        ScriptProperty(
            name = "speed",
            type = GDEXTENSION_VARIANT_TYPE_FLOAT,
            hint = PROPERTY_HINT_RANGE,
            hintString = "0.0,20.0,0.1",
            read = { FloatValue(it.speed) },
            write = { self, value ->
                if (value is FloatValue) {
                    self.speed = value.value
                    true
                } else {
                    false
                }
            },
            default = FloatValue(1.0),
        ),
        ScriptProperty(
            name = "lives",
            type = GDEXTENSION_VARIANT_TYPE_INT,
            read = { IntValue(it.lives) },
            write = { self, value ->
                if (value is IntValue) {
                    self.lives = value.value
                    true
                } else {
                    false
                }
            },
            default = IntValue(3),
        ),
    ),
    // The signal the Connections panel is supposed to be able to pick. `kotlin_damaged` carries one INT so
    // the acceptance driver can connect it to `kotlin_bump(amount: INT)` above and measure a real
    // emit→dispatch→state-change round trip, not only the list the panel reads.
    // `Object::add_signal` is not an option — a script instance has no way to reach it — so the declaration
    // lives here and reaches the engine through `_get_script_signal_list`.
    signals = listOf(
        ScriptSignal("kotlin_damaged", listOf(ScriptArg("amount", GDEXTENSION_VARIANT_TYPE_INT))),
    ),
)
