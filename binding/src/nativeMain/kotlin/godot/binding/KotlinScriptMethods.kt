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

/** One script-visible method: the name the engine calls, its arity, and the Kotlin body. */
internal class ScriptMethod(
    val name: String,
    val argumentCount: Int,
    val invoke: (ScriptObject, ScriptCallFrame) -> Unit,
)

/**
 * A compiled script class as the language sees it. `newState` runs once per attached instance, which is
 * what makes state per-instance rather than per-`KotlinScript` object.
 */
internal class ScriptClass(
    val name: String,
    private val methods: List<ScriptMethod>,
    val properties: List<ScriptProperty> = emptyList(),
    val newState: (className: String, instanceId: Long) -> ScriptObject,
) {
    /** StringNames built once per method: `stringNameEquals` allocates two Variants per comparison. */
    private val nameRefs = methods.map { cachedStringName(it.name) }
    private val propertyRefs = properties.map { cachedStringName(it.name) }

    /** The engine-facing mirror of [properties]; built on first use because it allocates outside the heap. */
    private val propertyInfo: PropertyInfoTable by lazy { PropertyInfoTable(properties) }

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
}

/**
 * Per-instance Kotlin state — the object a `Player.kt` file compiles into. Every mutable field lives
 * here, never in the callback table, so two nodes sharing one `KotlinScript` get two independent copies.
 */
internal open class ScriptObject(val scriptName: String, val instanceId: Long) {
    var readyCount = 0
    var bumps = 0L
    var readyTag = "none"

    /** The two exported properties below start here, which is what makes them per-instance defaults. */
    var speed = 1.0
    var lives = 3L

    open fun _ready() {
        readyCount++
        readyTag = "base-ready"
    }

    open fun kotlinPing(): String = "pong"

    /** Read back by the acceptance driver; only this instance's own fields, so it doubles as the proof
     *  that dispatch found *this* object rather than a class-level singleton. */
    open fun snapshot(): String =
        "id=$instanceId script=$scriptName ready=$readyCount bumps=$bumps tag=$readyTag " +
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
     * 4.8 exports no `variant_assign`, and the slot the engine hands us is a live Variant it owns
     * (`ScriptInstanceExtension::call` forwards `Variant &r_ret` straight through,
     * script_language_extension.h:915-923), so the write here is the from-type constructor over the top of
     * it. That is only safe because the slot arrives NIL: `Object::callp` declares the return Variant
     * unassigned and GDScript's `Callable::callp` passes a fresh one, and a NIL Variant holds no resources
     * (`core/variant/variant.h` unions over `Ref<RefCounted>`-style members that are null at NIL).
     *
     * **The same rule covers the property getters, and there it does not need a "destroy first" step** — that
     * is the correction M2-B measures. `Object::get` declares `Variant ret;`
     * ([core/object/object.cpp:272](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L272))
     * and `Variant()` is `{}`
     * ([core/variant/variant.h:879](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L879)),
     * i.e. the slot is *uninitialised*, not NIL: `~Variant()` would read `needs_deinit[type]` off garbage
     * bytes, so no helper may inspect or destroy a property return slot before writing it. "Destroy then
     * construct" is only for a slot *proved* live (a NIL Variant the engine constructed), and nothing on the
     * property path gives us that guarantee. See `KotlinScriptProperties.kt`.
     */
    fun returnString(value: String) {
        variantWriteString(rReturn, value)
        ok(rError)
    }

    /**
     * A void script method still has to answer with a Variant, because the engine's slot is the
     * uninitialised `Variant ret` described on [invalidArgument]. Writing NIL is what makes `_ready` — which
     * every node runs — return a value the engine can move and destruct; "wrote nothing" only looked correct
     * while the stack bytes happened to be zero (`Variant::NIL` is 0).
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
     * Every error branch here also writes NIL into `rReturn`. That is not decoration:
     * `ScriptInstanceExtension::callp` declares `Variant ret;` (core/object/script_language_extension.h:950)
     * and returns it by value, and `Variant()` leaves `type` uninitialised, so a branch that filled only
     * `r_error` made the engine move-construct from memory nothing had written.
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
        ScriptMethod("_ready", 0) { self, frame ->
            self._ready()
            frame.returnVoid()
        },
        ScriptMethod("kotlin_ping", 0) { self, frame ->
            // The counter belongs to the script, not to the dispatch shim: spike 2's `ping=` assertion
            // now measures "the table found this method", which is the same thing from the other side.
            KotlinScriptType.count("ping")
            frame.returnString(self.kotlinPing())
        },
        ScriptMethod("kotlin_bump", 1) { self, frame ->
            val amount = frame.longArg(0)
            if (amount == null) {
                frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_INT)
            } else {
                self.bumps += amount
                frame.returnString("bumps=${self.bumps}")
            }
        },
        ScriptMethod("kotlin_state", 0) { self, frame ->
            frame.returnString(self.snapshot())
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
)
