@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2 spike 2 — a Kotlin-owned `Script` that produces a real script instance.
 *
 * Two ABI facts drive the shape of this file, both read out of engine source rather than guessed:
 *
 *  * `_instance_create` returns `GDExtensionPtr<void>` (core/object/script_language_extension.h:63-68),
 *    i.e. a **raw pointer**, so the `ScriptInstanceExtension` the engine builds for us via
 *    `script_instance_create3` is handed straight back — no `Ref` refcount migration, no
 *    `ref_set_object` — that trap belongs to `Ref<T>` returns, and `_get_base_script` is the one such
 *    return this spike can reach from GDScript, so it is exercised here too (S2-i).
 *  * Every callback in `GDExtensionScriptInstanceInfo3` is null-guarded by the engine
 *    (script_language_extension.h:785-1010), so a spike may leave most of the 26 unset. Two of them are
 *    *not* optional in practice: `get_script_func` (else `ScriptInstance::get_script()` is null) and
 *    `refcount_decremented_func` — the extension override returns **false** when unset, and
 *    `RefCounted::unreference()` computes `die = die && script_ret` (core/object/ref_counted.cpp:96-101),
 *    so a null func means the instance wrapper can never be freed.
 *
 * `refcount_decremented` therefore returns 1 ("it can die", core/object/script_instance.h:84).
 *
 * This is also the §6.4 bypass experiment: the script object is built by `KotlinScript.new()` in
 * Kotlin/KF, assigned with `Node.set_script()`, and never goes through `ResourceLoader` — which is what
 * decides whether the missing `ResourceFormatLoaderExtension` blocks M2-A/M2-B or only "load from .kt".
 *
 * Spike 3 widened it: the instance now carries a [ScriptObject] and every lookup goes through the
 * [ScriptClass] table, so no script method name is written in this file any more.
 */
internal object KotlinScriptType {
    const val CLASS_NAME = "KotlinScript"
    const val PARENT_NAME = "ScriptExtension"

    var handle: NativeClassHandle? = null
        private set

    /** Aggregate counters the acceptance script reads back through `probe_state`. */
    var classCreated = 0L
        private set
    var classFreed = 0L
    var classRecreated = 0L
        private set

    /**
     * Class-resolution misses, counted separately from `table_miss`.
     *
     * `table_miss` says "this class does not have that name"; `unbound` says "this object has no class at
     * all", which is the state a load that failed to resolve leaves behind. Folding the two together would
     * make an unresolved script look like an empty one.
     */
    var unboundAnswers = 0L
        private set

    /**
     * A generated engine call this layer refused **before** reaching the engine, because one of the arguments the
     * dump declares has no Variant spelling here.
     *
     * It is its own cell rather than a fold into `err_invalid_argument`: the engine never saw the call, so an
     * engine-side error count would blame a call that never happened. Nothing in today's generated surface can
     * raise it — every argument type the generator emits is writable — so `desktop:api_probe` asserts it at 0, and
     * a non-zero value is the shape a future type family (`Vector2` as an argument is the candidate) takes when it
     * is declared in the table but not implemented at the boundary.
     */
    var apiCallRefused = 0L
        private set

    /**
     * A generated engine call this layer refused **before** reaching the engine, because the argument count the
     * call site passed is not the argument count the pinned dump declares for that bind.
     *
     * It is its own cell rather than a fold into [apiCallRefused] because the two answer different questions: that
     * one says an argument has no Variant spelling, this one says the call site and the bind disagree about how
     * many arguments there are. The engine cannot be left to answer it. `MethodBind::call` reaches
     * `call_with_variant_args_dv`, whose TOO_MANY_ARGUMENTS and TOO_FEW_ARGUMENTS guards are both inside
     * `#ifdef DEBUG_ENABLED` (core/variant/binder_common.h:177-183 and :188-194), so on a release template an
     * under-arity call is not refused at all: `missing > dvs` goes unchecked and :201 indexes the bind's empty
     * default-argument vector at `-1`. Measured, not argued — the release macOS product died there with
     * `EXC_BREAKPOINT/SIGTRAP` on the `Label.set_text`-with-no-argument shape while the debug engine answered
     * `engine call error 4` (logs/qoder-parity/p0-5-release-arity-before.log and the archived frame chain in
     * p0-5-release-arity-before-crash.txt). The template is stripped, so frames 0-3 there carry offsets only; the
     * four dylib frames below them name `slot_engine_refused` → `EngineCall.void` → `callGenerated`.
     *
     * `desktop:api_probe` M6 pins this cell at exactly 1, the one deliberate under-arity call, so a guard that
     * stops firing is a red rather than a silent return of the crash.
     */
    var apiCallArityRefused = 0L
        private set
    // P5-164 — editor API calls refused outside the editor.
    var apiEditorRefused = 0L
        private set
    var bindOk = 0L
        private set
    var bindMisses = 0L
        private set

    /** The names or paths that failed to resolve, so a wrong guess is readable in the exit counters. */
    private val bindMissNames = HashMap<String, Long>()

    fun noteBindMiss(name: String) {
        withBindingLock { bindMissNames[name] = (bindMissNames[name] ?: 0L) + 1L }
    }

    /** Read only from [probeState], which holds [BindingLock]; the mutex is not recursive. */
    val bindMissReport: String
        get() = bindMissNames.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }
    var instanceCreateCalls = 0L
        private set
    var instanceCreateFails = 0L
        private set
    /** Attachments refused because the owner is not of the class the script's Kotlin base declares. */
    var baseRefused = 0L
        private set
    var instanceFreeCalls = 0L
        private set
    var notificationCalls = 0L
        private set
    var readyNotifications = 0L
    var userNotifications = 0L
    var userNotificationFails = 0L
        private set
    var hasMethodCalls = 0L
        private set
    var callCalls = 0L
        private set
    var refIncremented = 0L
        private set
    var refDecremented = 0L
        private set
    var toStringCalls = 0L
        private set
    var ownerCalls = 0L
        private set
    var scriptCalls = 0L
        private set
    var languageCalls = 0L
        private set
    var nullInstanceCalls = 0L
        private set
    var baseScriptCalls = 0L
        private set
    var baseScriptSets = 0L
        private set
    var languageVirtualCalls = 0L
        private set
    var tableHits = 0L
        private set
    var tableMisses = 0L
        private set
    var argumentReads = 0L
        private set
    var dispatchErrors = 0L
        private set

    /** Split by `Callable::CallError` kind, so `dispatch_error=0` is no longer the only evidence. */
    var errorInvalidMethod = 0L
        private set
    var errorInvalidArgument = 0L
        private set
    var errorTooFewArguments = 0L
        private set
    var errorTooManyArguments = 0L
        private set

    /** Times a user exception reached a C boundary and [userBoundary] caught it instead of letting it unwind. */
    var boundaryErrors = 0L
        private set

    /**
     * M2-B property channel. The first eight count *reaches* (which callback the engine used), the last five
     * count *answers* — `prop_miss` is the deliberate "not mine, fall through to ClassDB" answer, so it is
     * not an error and must not be folded into `prop_set_fail`.
     */
    var setCalls = 0L
        private set
    var getCalls = 0L
        private set
    var propertyListCalls = 0L
        private set
    var propertyFreeCalls = 0L
        private set
    var propertyTypeCalls = 0L
        private set
    var validateCalls = 0L
        private set
    var canRevertCalls = 0L
        private set
    var getRevertCalls = 0L
        private set
    var propertyMisses = 0L
        private set
    var propSetOk = 0L
        private set
    var propSetFail = 0L
        private set
    var propGetOk = 0L
        private set
    var propGetFail = 0L
        private set
    /**
     * B2 — the attribute channel's second answer. When a name is not a declared property, `Object::get` has
     * nothing else to ask us with, so [godot.scripting.Godot] style member access (`obj.kotlin_state` in
     * GDScript) would fail even though the method exists and `has_method` says true.
     *
     * `*_ok` counts a handle actually handed over; `*_fail` counts a declared name whose construction the engine
     * refused — a silent no there would look identical to "not a member" on every other counter.
     */
    var methodGetOk = 0L
        private set
    var methodGetFail = 0L
        private set
    var signalGetOk = 0L
        private set
    var signalGetFail = 0L
        private set
    /**
     * B2 — arity answers. `arity_ok` counts a declared method whose count this binding reported; `arity_miss`
     * counts a name the engine asked about that is not in the table, which is the honest answer that sends
     * `Object::get_method_argument_count` on to ClassDB instead of leaving a native method reading 0 arguments.
     */
    var arityOk = 0L
        private set
    var arityMiss = 0L
        private set

    /**
     * B5c — the two cells a default argument set needs that no other shape can raise.
     *
     * `defaults_applied` counts a dispatch accepted with fewer arguments than the winning entry declares. It is
     * the only proof the substitution happened *in this binding*: the engine forwards `p_argcount` unchanged, so a
     * missing call-site branch would surface as `err_too_few`, and a driver asserting values alone cannot tell
     * "the default was used" from "the caller happened to pass it".
     *
     * `arity_ambiguous` counts the name-keyed channels (`get_method_argument_count`, the attribute fallback)
     * meeting an overload set. Answering for one of the entries is what the engine's own
     * `Script::get_script_method_argument_count` does with a name, so the answer is not wrong — but a driver has
     * to be able to see that the question had no unique answer.
     */
    var defaultsApplied = 0L
        private set
    var arityAmbiguous = 0L
        private set

    /**
     * P1-6 — NIL arguments a declared nullable object parameter (`Node?`) accepted as Kotlin `null`. The only
     * evidence that a `null` reached a body because the caller passed one, rather than because a refused value
     * fell through.
     */
    var nilArgs = 0L
        private set

    /** P1-8c — `KotlinScript.new()` answers that attached a Kotlin instance, and the ones that refused. */
    var newOk = 0L
        private set

    /** P2-3 — generated engine calls whose reference counted answer was taken over for an owner. */
    var apiOwnedReturns = 0L
        private set
    var newFail = 0L
        private set

    /**
     * M2-B 收尾 — the method and signal channels. `method_list`/`method_free` are the two instance callbacks,
     * `signal_list`/`has_signal` the two `ScriptExtension` virtuals; `signal_appended` counts the dictionaries
     * that actually landed in the engine's `Array` slot, which is the only answer that proves the container
     * chain in [GodotContainers] works, and `container_fail` counts each construction that did not.
     */
    var methodListCalls = 0L
        private set
    var methodFreeCalls = 0L
        private set
    var signalListCalls = 0L
        private set
    var signalAppended = 0L
        private set
    var hasSignalCalls = 0L
        private set
    var hasSignalTrue = 0L
        private set
    var containerFails = 0L
        private set
    /**
     * A `StringName` this layer was asked to write and could not — a return slot whose type constructor refused, or
     * a name emission the engine would not build.
     *
     * The bucket exists because a name is not a string here: the write goes through `variant_construct(STRING_NAME,
     * …, String)` rather than the lossless `variantWriteString`, and a refusal of that one constructor would
     * otherwise be invisible — the call still answers NIL, and every other counter would look clean.
     */
    var nameFails = 0L
        private set
    /**
     * A3 — an OBJECT Variant this layer refused because the object behind its id is gone: an argument, a container
     * element, a dictionary value, or an element of a return value.
     *
     * The count exists because the refusal has a *reason*, and the generic buckets cannot say it: `container_fail`
     * also fires for a nested container or a wrong-typed map key, and `err_invalid_argument` for any argument whose
     * type does not match. What a driver is proving here is that a freed object is looked up and refused instead of
     * dereferenced — 4.8 keeps no list of the Variants pointing at an object, so the pointer in `ObjData` survives
     * it — and only `obj_gone` says that happened.
     */
    var objectGone = 0L
        private set
    /**
     * B3 — an exported object property read back after its object died, answered as NIL rather than as a failure.
     *
     * The cell exists because the answer is *deliberately* the same Variant that a null property writes, and a
     * driver has to be able to tell "the field was cleared" from "the field still names a freed object".
     * `prop_get_ok` counts both, and `prop_get_fail` must not fire: Godot nulls an `Object` property on free, so a
     * read that succeeds with null is the engine's own behaviour, not a refusal.
     */
    var propGetDead = 0L
        private set
    /**
     * B3 — a reference an exported property needed to take and could not: the object went away between the read
     * and the take, no script identity owned the lease, or the engine refused `RefCounted.reference`.
     *
     * Without this cell the set simply fails like any wrong-typed write, and the difference matters — a lease
     * failure says the *lifetime* rule bit, where `prop_set_fail` alone says the shape rule did.
     */
    var propLeaseFails = 0L
        private set
    /**
     * P0-2 — the Kotlin-side write path's ownership cells, one per thing [godot.binding.PropertyRefs.reconcile] can
     * do at a dispatch boundary.
     *
     * They exist because the fix is invisible in every other number: a lease that is not given back looks exactly
     * like a lease that is still correctly held (`owned_live` stays positive, the resource stays alive, nothing
     * crashes), and the only way a driver can tell "the field stopped naming it and the reference came back" from
     * "the host died and took everything with it" is a counter that fires at the moment of the return. `take` and
     * `drop` are the two directions, `fail` is a name the property could not be given a reference for, and `skip` is
     * a table that produced no accessor — which must stay 0, because a skipped property is a lease that never comes
     * back.
     */
    var propertyReconcileTakes = 0L
        private set
    var propertyReconcileDrops = 0L
        private set
    var propertyReconcileFails = 0L
        private set
    var propertyReconcileSkips = 0L
        private set
    /**
     * P0-2 — the **write-time** ownership cells, one per thing [godot.binding.ExportedRefs] does when a generated
     * accessor runs.
     *
     * They exist because the write path and the dispatch-boundary pass produce the same end state, and a driver has
     * to be able to say which one produced it: `take`/`release` are the tickets a write took for the new value and
     * gave back for the old one, `detached` is a write by an incarnation that is not the mounted one (whose lease
     * nothing could ever reclaim, so it is deliberately not taken), and `settle_changed` is a container **read** that
     * found the tickets out of agreement with the elements — which should stay 0 once the container itself owns them,
     * and is the cell that says so.
     */
    var propertyWriteTakes = 0L
        private set
    var propertyWriteReleases = 0L
    private var propertyNestedRollbacks = 0L
        private set
    var propertyWriteDetached = 0L
        private set
    var propertySettleChanges = 0L
        private set
    /**
     * P0-2 container half — the **change-time** ownership cells, one per thing [godot.binding.ContainerRefs] and
     * [godot.binding.ExportedRefs.reattach] do.
     *
     * `take`/`release` are the element credentials a container mutation took and gave back *inside the mutating
     * call*, which is the only thing that separates change-time ownership from the read-time settle above: both end
     * with the same tickets, and only these fire before the method returns. `attach`/`detach` are the property claims
     * a container gained and lost, so a driver can assert that a list the property stopped naming stopped owing it
     * references. `raw` is a container the property was assigned that this layer does **not** own — a value it did not
     * create and therefore could not hook — so its delta is 0 across any step whose value came from a covered factory
     * or from the engine's own `set`, and nonzero only for a read-only literal such as `pack = listOf()`, which is safe
     * by construction and is not what this cell defends. `unheld` is a removal that found no ticket for the element,
     * which is a defect outside the detached-incarnation path and must stay 0, and `take_dead` is a mutation or a write
     * refused because the element was an already-freed `RefCounted`.
     */
    var containerTakes = 0L
        private set
    var containerReleases = 0L
        private set
    var containerAttaches = 0L
        private set
    var containerDetaches = 0L
        private set
    var containerRaws = 0L
        private set
    var containerUnheld = 0L
        private set
    var takeDeads = 0L
        private set
    /**
     * 子项 C 三续 — a write refused at its own setter because the container it was handed is not one this binding
     * owns, i.e. a raw `List`/`Map` behind a `RefCounted` export. [godot.binding.ExportedRefs.take] answers it before
     * anything is taken, assigned or detached, so the field keeps its value, its tickets and its claim.
     *
     * Every channel that legitimately reaches a setter builds an owning container — the factory rewrite for script
     * sources, `owningList` for the engine's `set`, `seedLiteral` for the state constructor's own seeding — so this
     * cell is a defence line's silence and must stay 0; the generator's static refusals are what keeps it that way for
     * the shapes it can read, and this is what keeps an unreadable one from dangling silently.
     */
    var writeRawRefusals = 0L
        private set
    /**
     * B3 — the engine's typed-container constructor refused the element rule this binding asked for, one cell for
     * `Array` and one for `Dictionary` because the two constructors have different argument lists and a driver
     * narrowing a failure to one of them should not have to read the ledger around it.
     *
     * These were already being counted by [godot.binding.typedArraySlot] and
     * [godot.binding.typedDictionarySlot] before B3 added the fields, which is the one shape of mistake worth
     * naming: `KotlinScriptType.count` ignores an unknown name silently, so a counter that exists only at its call
     * site reads as a clean ledger forever.
     */
    var typedArrayFails = 0L
        private set
    var typedDictionaryFails = 0L
        private set
    /**
     * A3 — the emission channel. `sig_emits` counts each `Object.emit_signal` the engine accepted, whatever the
     * arity, and `sig_emit_refused` each argument this layer could not turn into a Variant — an unsupported
     * declared type, or an object whose id was already gone. A driver needs the first because the engine answers
     * OK for a signal with no connections, so "the emission succeeded" is not evidence anything received it.
     */
    var signalEmits = 0L
        private set
    var signalEmitRefused = 0L
        private set
    /**
     * A declared signal that reached no connection. The engine answers ERR_UNAVAILABLE for this and for a signal
     * that was never declared, so [ScriptClass.declaresSignal] is what tells them apart; counting the heard
     * emissions separately is what lets a driver assert that a zero `sig_emits` means "no listener", not "no
     * emission".
     */
    var signalEmitQuiet = 0L
    /** Matrix 6.11 — emissions in which a connected handler failed (the engine printed it; the emitter carried on). */
    var signalEmitHandlerFailed = 0L
    /** Matrix 2.14 (P5-71) — property reads/writes a user `_get`/`_set` handled, and ones it declined. */
    var userPropFallback = 0L
    var userPropFallbackMiss = 0L
    var signalEmitDeferred = 0L
        private set
    /**
     * Arguments read out of an emission on the receiving side — one per Variant a connected closure was handed,
     * counted before the handler sees it. `sig_arg_refused` is the other half: a handler asked a typed getter for
     * a shape that argument is not, which raises inside the exception boundary instead of answering a silent zero.
     */
    var signalArgumentReads = 0L
        private set
    var signalArgumentRefusals = 0L
        private set
    var scriptMethodListCalls = 0L
        private set
    var scriptMethodsAppended = 0L
        private set

    /** How many attached instances currently hold a reference on their `Script`. */
    var scriptRefsHeld = 0L
        private set
    var scriptRefsDestroyed = 0L
        private set
    var scriptRefTakeFails = 0L
        private set

    /** Set when the base-script probe was destroyed by its own refcount reaching zero elsewhere. */
    var baseScriptExternallyFreed = 0L
        private set
    var refReadsEmpty = 0L
        private set
    var refReadsHit = 0L
        private set
    var lastInstanceCreateError = -1L
        private set

    /** Derived from the state registry, so it cannot drift from the entries it counts. */
    val instancesAlive: Long get() = withBindingLock { instanceStates.size.toLong() }

    /** Last `Node` notification seen, so the driver can assert it was NOTIFICATION_READY (13). */
    var lastNotification = -1
        private set

    /**
     * A second, Kotlin-owned `KotlinScript` handed back from `_get_base_script`. It exists to exercise
     * the one return-slot shape this spike has no other way to reach: `Ref<Script>` is a live C++ `Ref`,
     * so filling it means `ref_set_object` (gdextension_interface.h:2673-2681), not a pointer write.
     * Refcount 1 from `classdb_construct_object3` (class_db.cpp:636-640 `init_ref()`) is ours; every
     * `Ref` the engine copies out balances itself, so destroying it at deinitialize leaves no residue.
     */
    var baseScript: GDExtensionObjectPtr? = null
        private set

    /**
     * Forgets the probe object after the engine destroyed it. An attached instance holds a reference on
     * its script (see [gdVirtualInstanceCreate]), so if a driver attaches `baseScript` itself, that
     * instance can be the last holder and the probe is already gone when `unregister` runs.
     */
    fun noteBaseScriptDestroyed(pointer: GDExtensionObjectPtr) {
        // Reached from `gdScriptFreeInstance`, i.e. from whichever thread released the last reference — which a
        // threaded load can make a worker. One acquisition around both the field and the counter, which is why
        // this calls the unlocked `counted` rather than `count`.
        withBindingLock {
            if (baseScript == pointer) {
                baseScript = null
                counted("base_script_gone")
            }
        }
    }

    fun register(): Boolean {
        val classHandle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT_NAME,
            create = staticCFunction(::gdScriptCreateInstance),
            free = staticCFunction(::gdScriptFreeInstance),
            recreate = staticCFunction(::gdScriptRecreateInstance),
            virtuals = scriptVirtuals(),
        ) ?: run {
            report("KotlinScript class registration failed")
            return false
        }
        handle = classHandle
        if (scriptInstanceInfo == null) buildScriptInstanceInfo()
        registerNativeMethod(
            classHandle,
            "probe_state",
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::gdScriptProbeCall),
            ptrcall = staticCFunction(::gdScriptProbePtrCall),
        )
        // Reads one instance out of the state registry by its owner's engine id — a channel that does
        // not go through the script instance, so `kotlin_state` and this agreeing is real evidence.
        registerNativeMethod(
            classHandle,
            "instance_state",
            arguments = listOf("owner_id" to GDEXTENSION_VARIANT_TYPE_INT),
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::gdScriptInstanceStateCall),
            ptrcall = staticCFunction(::gdScriptInstanceStatePtrCall),
        )
        // Binding the table is an explicit act, and these are the two ways to perform it from the engine
        // side: by the class name a driver knows, or by the load path a format loader knows. `KotlinScript.new()`
        // has no path, so the spike drivers use the name form.
        registerNativeMethod(
            classHandle,
            "kotlin_bind_class",
            arguments = listOf("class_name" to GDEXTENSION_VARIANT_TYPE_STRING),
            returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
            call = staticCFunction(::gdScriptBindClassCall),
            ptrcall = staticCFunction(::gdScriptBindClassPtrCall),
        )
        registerNativeMethod(
            classHandle,
            "kotlin_bind_path",
            arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
            returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
            call = staticCFunction(::gdScriptBindPathCall),
            ptrcall = staticCFunction(::gdScriptBindPathPtrCall),
        )
        registerNativeMethod(
            classHandle,
            "kotlin_requires_object_elements",
            arguments = listOf("property" to GDEXTENSION_VARIANT_TYPE_STRING),
            returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
            call = staticCFunction(::gdScriptRequiresObjectElementsCall),
            ptrcall = staticCFunction(::gdScriptRequiresObjectElementsPtrCall),
        )
        registerNativeMethod(
            classHandle,
            "kotlin_integer_constraint",
            arguments = listOf("property" to GDEXTENSION_VARIANT_TYPE_STRING),
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::gdScriptIntegerConstraintCall),
            ptrcall = staticCFunction(::gdScriptIntegerConstraintPtrCall),
        )
        registerNativeMethod(
            classHandle,
            "kotlin_compiled_source_digest",
            arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::gdScriptCompiledSourceDigestCall),
            ptrcall = staticCFunction(::gdScriptCompiledSourceDigestPtrCall),
        )
        // P1-8c — `Script.new()` for a Kotlin script, the call GDScript makes for `SomeGlobalClass.new()`.
        registerNativeMethod(
            classHandle,
            "new",
            returnType = GDEXTENSION_VARIANT_TYPE_OBJECT,
            call = staticCFunction(::gdScriptNewCall),
            ptrcall = staticCFunction(::gdScriptNewPtrCall),
        )
        // The artificial base resource is an ABI probe, not script inheritance in a normal project.
        baseScript = if (platform.posix.getenv("GODOT_KOTLIN_MANUAL_LOADER")?.toKString() == "1")
            Gd.constructObject3?.invoke(classHandle.nameRef.address) else null
        report("KotlinScript registered (parent $PARENT_NAME), base script probe ${if (baseScript == null) "unavailable" else "alive"}")
        return true
    }

    fun unregister() {
        // Destroy before unregistering the class: ClassDB refuses to drop a class that still has instances.
        // Cleared first, because destroying it here runs `gdScriptFreeInstance` and that callback reports
        // "someone else already freed the probe" by the `base_script_gone` counter.
        val base = baseScript
        baseScript = null
        base?.let { Gd.objectDestroy?.invoke(it) }
        // The registry is deliberately left alone. An owner that nobody freed keeps its script instance, and
        // `siFree` will never arrive for it — `ObjectDB::cleanup` (core/object/object.cpp:2605-2642) reports
        // leaked instances instead of deleting them, and `ResourceCache::clear` (core/io/resource.cpp:814-827)
        // only clears its map. Zeroing `instances_alive` here would hide exactly the residue scene/leak_probe.gd
        // sets out to measure, so the exit counters say what is still held and the driver's leak stays visible.
        handle?.let { unregisterNativeClass(it.className) }
        handle = null
        // The engine keeps no copy of the Info3 struct (gdextension_interface.cpp:1543-1548 assigns the
        // pointer, `free_native_info` stays false). A leaked owner's `ScriptInstance` still points at this
        // extension's instance data after teardown, and the `StableRef` underneath it is still pinned, so that
        // pointer is into live memory rather than a dangling one. Whether anything could call through it after
        // this point is the part scene/leak_probe.gd measures: in all six cases the exit counters print and the
        // process then leaves, because nothing deletes a leaked object on the way out.
    }

    /**
     * Every counter this class keeps, in one funnel — and locked, because the set is not main-thread-only:
     * `_load` runs on a WorkerThreadPool thread (scene/threaded_load.gd measures `load_off=10 load_main=0`) and
     * counts `bind_ok` there, while the `KotlinScript` object it constructs raises `created` on that thread and
     * `freed` on whichever thread drops the last reference. The drivers assert these numbers absolutely, so a
     * lost increment is a failed acceptance, not a rounding error. No engine call happens inside the region.
     */
    fun count(field: String) = withBindingLock { counted(field) }

    private fun counted(field: String) {
        when (field) {
            "instance_create" -> instanceCreateCalls++
            "instance_create_fail" -> instanceCreateFails++
            "base_refused" -> baseRefused++
            "instance_free" -> instanceFreeCalls++
            "notification" -> notificationCalls++
            "ready" -> readyNotifications++
            "user_notification" -> userNotifications++
            "user_notification_fail" -> userNotificationFails++
            "has_method" -> hasMethodCalls++
            "call" -> callCalls++
            "ref_inc" -> refIncremented++
            "ref_dec" -> refDecremented++
            "to_string" -> toStringCalls++
            "owner" -> ownerCalls++
            "script" -> scriptCalls++
            "language" -> languageCalls++
            "null_instance" -> nullInstanceCalls++
            "base_calls" -> baseScriptCalls++
            "base_sets" -> baseScriptSets++
            "lang_virtual" -> languageVirtualCalls++
            "table_hits" -> tableHits++
            "table_miss" -> tableMisses++
            "arg_reads" -> argumentReads++
            "dispatch_error" -> dispatchErrors++
            "err_invalid_method" -> errorInvalidMethod++
            "err_invalid_argument" -> errorInvalidArgument++
            "err_too_few" -> errorTooFewArguments++
            "err_too_many" -> errorTooManyArguments++
            "boundary_error" -> boundaryErrors++
            "prop_set" -> setCalls++
            "prop_get" -> getCalls++
            "prop_list" -> propertyListCalls++
            "prop_free" -> propertyFreeCalls++
            "prop_type" -> propertyTypeCalls++
            "prop_validate" -> validateCalls++
            "prop_can_revert" -> canRevertCalls++
            "prop_get_revert" -> getRevertCalls++
            "prop_miss" -> propertyMisses++
            "prop_set_ok" -> propSetOk++
            "prop_set_fail" -> propSetFail++
            "prop_get_ok" -> propGetOk++
            "prop_get_fail" -> propGetFail++
            "method_get_ok" -> methodGetOk++
            "method_get_fail" -> methodGetFail++
            "signal_get_ok" -> signalGetOk++
            "signal_get_fail" -> signalGetFail++
            "arity_ok" -> arityOk++
            "arity_miss" -> arityMiss++
            "defaults_applied" -> defaultsApplied++
            "arity_ambiguous" -> arityAmbiguous++
            "nil_args" -> nilArgs++
            "api_owned_return" -> apiOwnedReturns++
            "new_ok" -> newOk++
            "new_fail" -> newFail++
            "method_list" -> methodListCalls++
            "method_free" -> methodFreeCalls++
            "signal_list" -> signalListCalls++
            "signal_appended" -> signalAppended++
            "has_signal" -> hasSignalCalls++
            "has_signal_true" -> hasSignalTrue++
            "container_fail" -> containerFails++
            "name_fail" -> nameFails++
            "obj_gone" -> objectGone++
            "prop_get_dead" -> propGetDead++
            "prop_lease_fail" -> propLeaseFails++
            "prop_reconcile_take" -> propertyReconcileTakes++
            "prop_reconcile_drop" -> propertyReconcileDrops++
            "prop_reconcile_fail" -> propertyReconcileFails++
            "prop_reconcile_skip" -> propertyReconcileSkips++
            "prop_write_take" -> propertyWriteTakes++
            "prop_write_release" -> propertyWriteReleases++
            "prop_nested_rollback" -> propertyNestedRollbacks++
            "prop_write_detached" -> propertyWriteDetached++
            "prop_settle_changed" -> propertySettleChanges++
            "prop_container_take" -> containerTakes++
            "prop_container_release" -> containerReleases++
            "prop_container_attach" -> containerAttaches++
            "prop_container_detach" -> containerDetaches++
            "prop_container_raw" -> containerRaws++
            "prop_container_unheld" -> containerUnheld++
            "prop_take_dead" -> takeDeads++
            "prop_write_raw_refused" -> writeRawRefusals++
            "typed_array_fail" -> typedArrayFails++
            "typed_dict_fail" -> typedDictionaryFails++
            "sig_emits" -> signalEmits++
            "sig_emit_refused" -> signalEmitRefused++
            "sig_emit_quiet" -> signalEmitQuiet++
            "sig_emit_handler_failed" -> signalEmitHandlerFailed++
            "user_prop_fallback" -> userPropFallback++
            "user_prop_fallback_miss" -> userPropFallbackMiss++
            "sig_emit_deferred" -> signalEmitDeferred++
            "sig_reads" -> signalArgumentReads++
            "sig_arg_refused" -> signalArgumentRefusals++
            "script_methods" -> scriptMethodListCalls++
            "script_methods_appended" -> scriptMethodsAppended++
            "script_ref_held" -> scriptRefsHeld++
            "script_ref_released" -> scriptRefsHeld--
            "script_ref_destroy" -> scriptRefsDestroyed++
            "script_ref_fail" -> scriptRefTakeFails++
            "base_script_gone" -> baseScriptExternallyFreed++
            "ref_empty" -> refReadsEmpty++
            "ref_hit" -> refReadsHit++
            "created" -> classCreated++
            "freed" -> classFreed++
            "recreated" -> classRecreated++
            "unbound" -> unboundAnswers++
            "api_call_refused" -> apiCallRefused++
            "api_call_arity_refused" -> apiCallArityRefused++
            "api_editor_refused" -> apiEditorRefused++
            "bind_ok" -> bindOk++
            "bind_miss" -> bindMisses++
        }
    }

    /** Live per-instance tables, keyed by owner id. `instancesAlive` is derived from it. */
    private val instanceStates = HashMap<Long, ScriptObject>()

    /**
     * Registers the state object the engine-side instance will carry. The owner id is the key the
     * debugger and `Object.get_instance_id()` use, so two nodes can never collide.
     *
     * Locked with the rest of the shared tables. No instance callback has been measured off the main thread —
     * a threaded load produces the `Script` resource, and `set_script` that attaches an instance is a main-thread
     * act — but this map is read by `kotlin_state` while a load may still be in flight, so the rule is applied
     * uniformly rather than per-field.
     */
    fun noteInstanceCreated(
        state: ScriptObject,
        built: GDExtensionScriptInstancePtr,
        data: GDExtensionScriptInstanceDataPtr,
    ) {
        withBindingLock {
            state.debuggerInstance = built
            state.debuggerData = data
            instanceStates[state.instanceId] = state
        }
    }

    fun noteInstanceFreed(state: ScriptObject) {
        withBindingLock {
            state.debuggerInstance = null
            state.debuggerData = null
            if (instanceStates[state.instanceId] === state) instanceStates.remove(state.instanceId)
        }
    }

    fun debuggerInstance(state: ScriptObject): GDExtensionScriptInstancePtr? {
        // Ask Godot for the currently attached userdata outside BindingLock:
        // get_language can call back into this binding. Never dereference that
        // borrowed pointer or treat it as the engine's ScriptInstance wrapper.
        if (!godot.api.Thread.isMainThread()) return null
        val owner = Gd.objectFromId?.invoke(state.instanceId.toULong()) ?: return null
        val language = KotlinLanguage.objectPtr ?: return null
        val attached = Gd.objectGetScriptInstance?.invoke(owner, language) ?: return null
        return withBindingLock {
            if (instanceStates[state.instanceId] === state && state.debuggerData == attached)
                state.debuggerInstance else null
        }
    }

    /** The Kotlin state of one owner node, if its script instance is still attached. */
    fun instanceState(ownerId: Long): ScriptObject? = withBindingLock { instanceStates[ownerId] }

    /** P5-16 — every live script instance as (owner id, script class), a snapshot taken under the lock. */
    fun liveInstances(): List<Pair<Long, String>> =
        withBindingLock { instanceStates.map { (owner, state) -> owner to state.scriptName } }

    /** Caller holds BindingLock; reference equality rejects detached and replaced script incarnations. */
    fun isCurrentInstanceUnderLock(owner: godot.scripting.GodotScript): Boolean =
        owner.instanceId != 0L && instanceStates[owner.instanceId]?.scriptUser === owner

    /**
     * Whether the script attached to [ownerId] declares a signal named [signal].
     *
     * [ScriptClass.declaresSignal] is the table's answer; this is the same question asked of whichever instance
     * the node actually carries, so a driver that swapped a script gets the new class's declaration list.
     */
    fun declaresSignal(ownerId: Long, signal: String): Boolean =
        instanceState(ownerId)?.let { generatedScriptClasses[it.scriptName]?.declaresSignal(signal) } == true

    /**
     * Put the leases of [ownerId]'s exported properties back in agreement with what its Kotlin fields name, from an
     * entry point that has only the owner id — the closure channel, which reaches user code without going through
     * [siCall] and therefore has no `ScriptInstanceData` to read the class off.
     *
     * Resolving the class through the *instance's* `scriptName` rather than through the connection is what keeps this
     * honest after a re-script: [declaresSignal] asks the same question the same way, so a host whose script was
     * swapped reconciles against the table it actually carries.
     */
    fun reconcilePropertyLeases(ownerId: Long) {
        val state = instanceState(ownerId) ?: return
        val scriptClass = generatedScriptClasses[state.scriptName] ?: return
        // Reached after the closure's boundary has closed, so nothing is ambient here: an emission the engine fires
        // outside any script call has no outer mount to borrow, and the getter still needs an owner. The reconcile
        // reads each export back through the author's getter, which can throw; this channel is reached from a bare C
        // callback ([CallableBridge.invokeHandler]), so the throw is contained here rather than unwinding into it.
        userBoundary("${state.scriptName}.property-reconcile", Unit, scriptClass.sourcePath) {
            ScriptOwner.withOwner(state.scriptUser) {
                PropertyRefs.reconcile(state, scriptClass.refBearingProperties)
            }
        }
    }

    /**
     * Dispatch counts per method name, so the driver can tell *which* table entries the engine itself
     * called — that is the difference between "a name matched" and "`Player`'s `_ready` ran because the
     * node became ready".
     */
    private val hitNames = HashMap<String, Long>()

    fun noteHit(name: String) {
        withBindingLock { hitNames[name] = (hitNames[name] ?: 0L) + 1L }
    }

    /** Read only from [probeState], which holds [BindingLock]; the mutex is not recursive. */
    val hitNamesReport: String
        get() = hitNames.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }

    /**
     * Names the engine asked our instances for that the table does not have, counted per name.
     *
     * `err_invalid_method` on its own is not readable: `Object::callp` forwards *any* name the caller did
     * not resolve through ClassDB straight to the script instance
     * ([core/object/object.cpp:883](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L883)),
     * so the aggregate mixes the driver's negative tests with engine-initiated calls. The histogram makes
     * each window attributable, which is what turns "dispatch_error is the sum of the kinds" into a check
     * rather than a tautology. Names come from `variant_stringify` — 4.8's only text exit for a StringName.
     */
    private val missNames = HashMap<String, Long>()

    fun noteMissName(name: GDExtensionConstStringNamePtr?) {
        // Read the name outside the region: `stringNameText` reaches the engine, and no engine call is taken while
        // the lock is held.
        val text = stringNameText(name) ?: return
        withBindingLock { missNames[text] = (missNames[text] ?: 0L) + 1L }
    }

    /** Read only from [probeState], which holds [BindingLock]; the mutex is not recursive. */
    val missNamesReport: String
        get() = missNames.entries.sortedByDescending { it.value }.joinToString(",") { "${it.key}:${it.value}" }

    /**
     * Declared property names the engine actually consumed, per name. Taken from the table entry's own
     * Kotlin string, so proving "the Inspector asked for `speed`" costs no StringName→text round trip on a
     * path the editor can hit every refresh.
     */
    private val propNames = HashMap<String, Long>()

    fun notePropName(name: String) {
        withBindingLock { propNames[name] = (propNames[name] ?: 0L) + 1L }
    }

    /** Also read outside [probeState] (by the property-list virtual), so this one does hold the lock. */
    val propNamesReport: String
        get() = withBindingLock { propNamesText() }

    /** Read only with [BindingLock] already held. */
    private fun propNamesText(): String =
        propNames.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }

    fun noteNotification(what: Int) {
        withBindingLock { lastNotification = what }
    }

    fun noteCreateError(code: Long) {
        withBindingLock { lastInstanceCreateError = code }
    }

    /**
     * Which boundary caught what, per qualified member name.
     *
     * `boundary_errors` alone would say "a user exception was caught"; the site says which of the three
     * user-code entries it came through, which is the difference between the constructor guard working and the
     * dispatch guard having swallowed something it should not have.
     */
    private val boundarySites = HashMap<String, Long>()

    fun noteBoundary(site: String) {
        withBindingLock { boundarySites[site] = (boundarySites[site] ?: 0L) + 1L }
    }

    /** Read only from [probeState], which holds [BindingLock]; the mutex is not recursive. */
    private fun boundaryText(): String =
        boundarySites.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }

    /** One acquisition for the whole line, so a driver off a threaded load reads a set of values that were true together. */
    fun probeState(): String = withBindingLock {
        "created=$classCreated freed=$classFreed recreated=$classRecreated " +
            "instance_create=$instanceCreateCalls instance_create_fail=$instanceCreateFails " +
            "base_refused=$baseRefused " +
            "instance_free=$instanceFreeCalls " +
            "notification=$notificationCalls ready=$readyNotifications user_notification=$userNotifications " +
            "user_notification_fail=$userNotificationFails last_notification=$lastNotification " +
            "has_method=$hasMethodCalls call=$callCalls " +
            "ref_inc=$refIncremented ref_dec=$refDecremented to_string=$toStringCalls " +
            "owner=$ownerCalls script=$scriptCalls language=$languageCalls " +
            "base_calls=$baseScriptCalls base_sets=$baseScriptSets lang_virtual=$languageVirtualCalls " +
            "base_live=${if (baseScript == null) 0 else 1} " +
            "table_hits=$tableHits table_miss=$tableMisses hits=$hitNamesReport " +
            "miss_names=$missNamesReport " +
            "arg_reads=$argumentReads dispatch_error=$dispatchErrors instances_alive=${instanceStates.size} " +
            "err_invalid_method=$errorInvalidMethod err_invalid_argument=$errorInvalidArgument " +
            "err_too_few=$errorTooFewArguments err_too_many=$errorTooManyArguments " +
            "boundary=$boundaryErrors boundary_sites=${boundaryText()} " +
            "script_refs_held=$scriptRefsHeld script_refs_destroyed=$scriptRefsDestroyed " +
            "script_ref_fails=$scriptRefTakeFails base_script_gone=$baseScriptExternallyFreed " +
            "refcount[${RefCountBridge.stateUnderLock()}] " +
            "owned[${OwnedRefs.stateUnderLock()}] " +
            "conn[${CallableBridge.stateUnderLock()}] " +
            "ref_empty=$refReadsEmpty ref_hit=$refReadsHit " +
            "prop_set=$setCalls prop_get=$getCalls prop_list=$propertyListCalls prop_free=$propertyFreeCalls " +
            "prop_type=$propertyTypeCalls prop_validate=$validateCalls " +
            "can_revert=$canRevertCalls get_revert=$getRevertCalls prop_miss=$propertyMisses " +
            "prop_set_ok=$propSetOk prop_set_fail=$propSetFail prop_get_ok=$propGetOk prop_get_fail=$propGetFail " +
            "method_get_ok=$methodGetOk method_get_fail=$methodGetFail " +
            "signal_get_ok=$signalGetOk signal_get_fail=$signalGetFail " +
            "arity_ok=$arityOk arity_miss=$arityMiss arity_ambiguous=$arityAmbiguous nil_args=$nilArgs new_ok=$newOk new_fail=$newFail api_owned_return=$apiOwnedReturns " +
            "defaults_applied=$defaultsApplied variant_longs=$engineVariantLongs " +
            "${SlotLedger.state()} " +
            "props=${propNamesText()} " +
            "method_list=$methodListCalls method_free=$methodFreeCalls " +
            "signal_list=$signalListCalls signal_appended=$signalAppended " +
            "has_signal=$hasSignalCalls has_signal_true=$hasSignalTrue container_fail=$containerFails " +
            "name_fail=$nameFails " +
            "obj_gone=$objectGone typed_array_fail=$typedArrayFails typed_dict_fail=$typedDictionaryFails " +
            "prop_get_dead=$propGetDead prop_lease_fail=$propLeaseFails " +
            "prop_reconcile_take=$propertyReconcileTakes prop_reconcile_drop=$propertyReconcileDrops " +
            "prop_reconcile_fail=$propertyReconcileFails prop_reconcile_skip=$propertyReconcileSkips " +
            "prop_write_take=$propertyWriteTakes prop_write_release=$propertyWriteReleases " +
            "prop_nested_rollback=$propertyNestedRollbacks " +
            "prop_write_detached=$propertyWriteDetached prop_settle_changed=$propertySettleChanges " +
            "prop_container_take=$containerTakes prop_container_release=$containerReleases " +
            "prop_container_attach=$containerAttaches prop_container_detach=$containerDetaches " +
            "prop_container_raw=$containerRaws prop_container_unheld=$containerUnheld " +
            "prop_take_dead=$takeDeads prop_write_raw_refused=$writeRawRefusals " +
            "sig_emits=$signalEmits sig_emit_refused=$signalEmitRefused sig_emit_quiet=$signalEmitQuiet sig_emit_handler_failed=$signalEmitHandlerFailed user_prop_fallback=$userPropFallback user_prop_fallback_miss=$userPropFallbackMiss " +
            "sig_emit_deferred=$signalEmitDeferred " +
            "sig_reads=$signalArgumentReads sig_arg_refused=$signalArgumentRefusals " +
            "script_methods=$scriptMethodListCalls script_methods_appended=$scriptMethodsAppended " +
            "null_instance=$nullInstanceCalls last_create_error=$lastInstanceCreateError " +
            "unbound=$unboundAnswers api_call_refused=$apiCallRefused api_call_arity_refused=$apiCallArityRefused api_editor_refused=$apiEditorRefused " +
            "bind_ok=$bindOk bind_miss=$bindMisses bind_miss_names=$bindMissReport"
    }
}

/**
 * One attached script instance. `state` is the Kotlin object the engine's calls dispatch into, so it
 * exists exactly once per owner; `scriptClass` is the table that object was built from.
 *
 * Invariant: while this object is alive it holds exactly one `RefCounted` reference on `script`. 4.8's
 * `Object` keeps only `ScriptInstance *script_instance` (core/object/object.h:451) — `set_script`'s
 * `Ref<Script>` is a local that dies with the call (core/object/object.cpp:1050-1085) and `get_script()`
 * rebuilds a temporary from the raw pointer (object.cpp:1089-1090) — so without that reference the script
 * resource is destroyed as soon as the last outside holder goes, leaving this instance with a dangling
 * pointer. GDScript's own instance holds `Ref<GDScript> script` for the same reason
 * (modules/gdscript/gdscript.h:350).
 */
internal class ScriptInstanceData(
    val owner: GDExtensionObjectPtr?,
    val script: GDExtensionObjectPtr?,
    val scriptClass: ScriptClass,
    val state: ScriptObject,
) {
    // EditorPropertyRevert consults custom hooks before PropertyUtils. Claiming every export
    // as a custom revert would pin tool instances to the script initializer instead of the
    // nearest inherited/instanced scene value. Keep the game-side default query unchanged.
    val activeNamedReads = mutableSetOf<ScriptDebugField>()
    val editorTool = scriptClass.isTool && editorHint()
    val hasRevertPredicate = editorTool &&
        scriptClass.resolve(cachedStringName("_property_can_revert").address, 1) is ArityAnswer.Found
    val hasRevertGetter = editorTool &&
        scriptClass.resolve(cachedStringName("_property_get_revert").address, 1) is ArityAnswer.Found
}

/**
 * Kotlin state of a `KotlinScript` object. `objectPtr` is what `get_script_func` must hand back, and the key
 * [scriptClassOf] resolves through.
 *
 * It deliberately holds **no** `ScriptClass`. A class carried here would be a second source of truth next to
 * [scriptObjectToClass], and the two can disagree — that disagreement is what this used to be. The loader
 * wrote the map, so `_instance_create` dispatched `Player`, while every `ScriptExtension` metadata virtual
 * read this field, so the editor was handed the table of whatever `defaultScriptClass` pointed at: method
 * lists, signal lists, `has_method` and `has_script_signal` all answered for a class the node was not
 * running. One object, one resolution: the map.
 */
internal class ScriptState {
    var objectPtr: GDExtensionObjectPtr? = null
}

/**
 * The table each `KotlinScript` object carries, keyed by the object pointer.
 *
 * The single class-resolution source: [`_instance_create`][gdVirtualInstanceCreate] and the four metadata
 * virtuals all reach a table through [scriptClassOf], so the list the editor shows and the methods a node
 * dispatches cannot come from different classes.
 *
 * An entry exists only once the object has been **bound**, and binding is explicit:
 *  * [KotlinFormatLoader][gdVirtualLoaderLoad] binds a path [generatedScriptPaths] resolves;
 *  * a GDScript-side loader or a spike driver binds through the bound methods `kotlin_bind_path` /
 *    `kotlin_bind_class`, which is what `KotlinScript.new()` needs, since an in-memory script has no path;
 *  * [gdScriptFreeInstance] drops the entry with the object.
 *
 * There is no default. An unbound object answers "no methods, no signals, cannot instantiate": a language
 * that served one class's metadata for another class's instances is the failure this replaced, and a miss
 * belongs in the counters rather than in a table that looks like it worked.
 *
 * Private, and every access goes through [bindScriptObject], [forgetScriptObject] or [scriptClassOf]: the writer
 * can be a WorkerThreadPool thread (`_load`) while the readers are main-thread dispatches, so the lock is part of
 * the contract of this map rather than an implementation detail of one caller.
 */
private val scriptObjectToClass: MutableMap<GDExtensionObjectPtr, ScriptClass> = mutableMapOf()

/**
 * Binds a table to a script object from the thread that loaded it. `_load` runs this on a WorkerThreadPool thread
 * (scene/threaded_load.gd: `load_off=10 load_main=0`) while the main thread resolves through [scriptClassOf] on
 * every dispatch, so both directions go through [BindingLock]. The map is the one place the two threads share a
 * pointer-keyed table, which makes this the sharpest of the locked regions: a resize racing a lookup is a corrupt
 * map, not a wrong count.
 */
internal fun bindScriptObject(objectPtr: GDExtensionObjectPtr, table: ScriptClass) {
    withBindingLock { scriptObjectToClass[objectPtr] = table }
}

/** Drops the entry with the object. [gdScriptFreeInstance] can run on whatever thread released the last reference. */
internal fun forgetScriptObject(objectPtr: GDExtensionObjectPtr) {
    withBindingLock {
        scriptObjectToClass.remove(objectPtr)
        scriptSourceOverrides.remove(objectPtr)
    }
}

/**
 * P3-3/3.1 — source text a script object carries in memory: what `make_template` generated for a new script, or what
 * `_set_source_code` was given. It is what `_get_source_code` answers and what [KotlinFormatSaver] writes; a bound
 * script without one answers the `.kt` its table was generated from.
 */
private val scriptSourceOverrides: MutableMap<GDExtensionObjectPtr, String> = mutableMapOf()

internal fun setScriptSource(objectPtr: GDExtensionObjectPtr, text: String) {
    withBindingLock { scriptSourceOverrides[objectPtr] = text }
}

/** The in-memory text only. A missing override means a bound script reads the file. */
internal fun scriptSourceOverrideOf(objectPtr: GDExtensionObjectPtr): String? =
    withBindingLock { scriptSourceOverrides[objectPtr] }

/** The text a script object stands for: its in-memory source, else its bound table's file, else null. */
internal fun scriptSourceOf(objectPtr: GDExtensionObjectPtr?): String? {
    if (objectPtr == null) return null
    return scriptSourceOverrideOf(objectPtr) ?: scriptClassOf(objectPtr)?.let { readScriptSource(it) }
}

/** The table bound to a `KotlinScript` object, or null when nothing bound it. */
internal fun scriptClassOf(objectPtr: GDExtensionObjectPtr?): ScriptClass? =
    objectPtr?.let { withBindingLock { scriptObjectToClass[it] } }

/**
 * [scriptClassOf] for the `ScriptExtension` virtuals, whose receiver is the script object's own instance.
 *
 * A distinct name rather than an overload: `GDExtensionClassInstancePtr` and `GDExtensionObjectPtr` are
 * typealiases for the same `CPointer`, so the compiler cannot tell the two apart.
 */
private fun boundClassOf(instance: GDExtensionClassInstancePtr?): ScriptClass? =
    scriptClassOf(scriptState(instance)?.objectPtr)

/**
 * Binds the table [className] names to the object identified by [objectPtr]; false when the registry has no
 * such class, so a driver sees the miss instead of an object quietly carrying another class's table.
 */
internal fun bindScriptClass(objectPtr: GDExtensionObjectPtr?, className: String): Boolean {
    if (objectPtr == null) return false
    val table = generatedScriptClasses[className] ?: return false
    bindScriptObject(objectPtr, table)
    return true
}

/**
 * [bindScriptClass] keyed by load path. This is the form that can tell two same-named files in different
 * directories apart, and the one a `ResourceFormatLoader` can answer with, because a path is all it is given.
 */
internal fun bindScriptPath(objectPtr: GDExtensionObjectPtr?, path: String): Boolean {
    if (objectPtr == null) return false
    val table = generatedScriptPaths[path] ?: return false
    bindScriptObject(objectPtr, table)
    return true
}

private fun scriptState(instance: GDExtensionClassInstancePtr?): ScriptState? =
    instance?.asStableRef<ScriptState>()?.get()

private fun instanceData(data: GDExtensionScriptInstanceDataPtr?): ScriptInstanceData? =
    data?.asStableRef<ScriptInstanceData>()?.get()

/** The owner's engine id, used as the key of the per-instance state registry (`GDObjectInstanceID` is uint64). */
private fun objectId(objectPtr: GDExtensionObjectPtr?): Long =
    objectPtr?.let { Gd.objectGetId?.invoke(it)?.toLong() } ?: 0L

private fun editorHint(): Boolean = memScoped {
    val engine = Gd.globalGetSingleton?.invoke(cachedStringName("Engine").address) ?: return true
    val bind = Gd.getMethodBind?.invoke(cachedStringName("Engine").address,
        cachedStringName("is_editor_hint").address, 36873697L) ?: return true
    val result = alloc<UByteVar>()
    val call = Gd.methodBindPtrcall ?: return true
    call.invoke(bind, engine, null, result.ptr)
    result.value.toInt() != 0
}

private fun gdVirtualCanInstantiate(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, ret: GDExtensionTypePtr?) {
    // P1-9: a tool script instantiates in the editor too; every other script keeps the placeholder there.
    val table = boundClassOf(instance)
    writeBoolSlot(ret, table != null && (table.isTool || !editorHint()))
}

private fun gdVirtualPlaceholderCreate(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, ret: GDExtensionTypePtr?) {
    val owner = args?.get(0)?.reinterpret<COpaquePointerVar>()?.pointed?.value
    val table = boundClassOf(instance)
    val script = scriptState(instance)?.objectPtr
    var built: GDExtensionScriptInstancePtr? = null
    if (owner != null && table != null && script != null) {
        built = Gd.placeholderCreate?.invoke(KotlinLanguage.objectPtr, script, owner)
        if (built != null) {
            try { updatePlaceholder(built, table.properties) }
            catch (failure: Throwable) { report("ERROR: placeholder metadata failed: ${failure.message}") }
        }
    }
    ret?.reinterpret<COpaquePointerVar>()?.pointed?.value = built
}

private fun gdVirtualScriptPropertyList(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, ret: GDExtensionTypePtr?) {
    val properties = boundClassOf(instance)?.listedProperties ?: return
    fillDictionaryArray(
        ret,
        properties.map {
            propertyDict(it.name, it.type, it.hint.toLong(), it.hintString, it.usage.toLong(), it.className)
        },
    )
}

private fun gdVirtualHasScriptDefault(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, ret: GDExtensionTypePtr?) {
    writeBoolSlot(ret, boundClassOf(instance)?.lookupProperty(args?.get(0)) != null)
}

private fun gdVirtualScriptDefault(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, ret: GDExtensionTypePtr?) {
    val property = boundClassOf(instance)?.lookupProperty(args?.get(0))
    if (property == null) variantWriteNil(ret) else property.default.writeInto(ret)
}

// --- class registration ---------------------------------------------------------------

/**
 * The required virtuals of `ScriptExtension` (37 in the 4.8-beta2 snapshot; 33 carry `is_required`).
 * Unimplemented required ones are registered as callbacks that write nothing rather than left out: a
 * missing callback logs "Required virtual method ... must be overridden" (core/object/gdvirtual.gen.h:23),
 * and every object-typed return slot is a live default-constructed object, so "writes nothing" is a
 * well-formed empty answer (docs/M2_SCRIPT_LANGUAGE_ABI.md §3bis). Scalar slots are always written
 * explicitly, because `ZeroInitializer` does not touch them in the `GDVIRTUAL` path.
 */
private fun scriptVirtuals(): List<NativeVirtual> {
    val noOp = staticCFunction(::gdVirtualNoOp)
    val falseReturn = staticCFunction(::gdVirtualReturnFalse)
    return listOf(
        NativeVirtual("_can_instantiate", staticCFunction(::gdVirtualCanInstantiate)),
        NativeVirtual("_get_instance_base_type", staticCFunction(::gdVirtualGetInstanceBaseType)),
        NativeVirtual("_get_language", staticCFunction(::gdVirtualGetLanguage)),
        NativeVirtual("_instance_create", staticCFunction(::gdVirtualInstanceCreate)),
        NativeVirtual("_placeholder_instance_create", staticCFunction(::gdVirtualPlaceholderCreate)),
        NativeVirtual("_is_valid", staticCFunction(::gdVirtualReturnTrue)),
        NativeVirtual("_has_method", staticCFunction(::gdVirtualScriptHasMethod)),
        // P3-3 — the editor shows the `.kt` the table was built from, so "open the script at line N" lands on the
        // author's text. Read-only for now: `_set_source_code` stays a no-op and there is no `.kt` saver yet.
        NativeVirtual("_has_source_code", staticCFunction(::gdVirtualScriptHasSource)),
        NativeVirtual("_get_source_code", staticCFunction(::gdVirtualScriptGetSource)),
        NativeVirtual("_set_source_code", staticCFunction(::gdVirtualScriptSetSource)),
        NativeVirtual("_is_tool", staticCFunction(::gdVirtualIsTool)),
        NativeVirtual("_get_script_method_list", staticCFunction(::gdVirtualGetScriptMethodList)),
        NativeVirtual("_get_script_property_list", staticCFunction(::gdVirtualScriptPropertyList)),
        NativeVirtual("_get_script_signal_list", staticCFunction(::gdVirtualGetScriptSignalList)),
        NativeVirtual("_has_script_signal", staticCFunction(::gdVirtualHasScriptSignal)),
        NativeVirtual("_get_property_default_value", staticCFunction(::gdVirtualScriptDefault)),
        NativeVirtual("_has_property_default_value", staticCFunction(::gdVirtualHasScriptDefault)),
        NativeVirtual("_update_exports", noOp),
        NativeVirtual("_get_constants", staticCFunction(::gdVirtualGetConstants)),
        NativeVirtual("_get_members", noOp),
        NativeVirtual("_get_rpc_config", staticCFunction(::gdVirtualGetRpcConfig)),
        NativeVirtual("_get_method_info", noOp),
        NativeVirtual("_get_doc_class_name", noOp),
        NativeVirtual("_get_documentation", noOp),
        NativeVirtual("_get_member_line", staticCFunction(::gdVirtualMemberLine)),
        NativeVirtual("_is_placeholder_fallback_enabled", falseReturn),
        NativeVirtual("_get_base_script", staticCFunction(::gdVirtualGetBaseScript)),
        NativeVirtual("_get_global_name", staticCFunction(::gdVirtualGetGlobalName)),
        NativeVirtual("_inherits_script", falseReturn),
        NativeVirtual("_reload", staticCFunction(::gdVirtualReturnOk)),
        NativeVirtual("_editor_can_reload_from_file", falseReturn),
        NativeVirtual("_placeholder_erased", noOp),
        NativeVirtual("_has_static_method", falseReturn),
        NativeVirtual("_instance_has", staticCFunction(::gdVirtualReturnFalse)),
        NativeVirtual("_is_abstract", falseReturn),
        NativeVirtual("_get_class_icon_path", staticCFunction(::gdVirtualGetClassIconPath)),
        NativeVirtual("_get_script_method_argument_count", noOp),
    )
}

// --- class instance callbacks -----------------------------------------------------------

private fun gdScriptCreateInstance(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    KotlinScriptType.count("created")
    val state = ScriptState()
    val objectPtr = createWithParent(
        parent = KotlinScriptType.PARENT_NAME,
        className = KotlinScriptType.CLASS_NAME,
        state = state,
        notifyPostinitialize = notifyPostinitialize,
    ) ?: return null
    state.objectPtr = objectPtr
    return objectPtr
}

/**
 * P5-16 — editor GDExtension hot reload: an existing `KotlinScript` object (a cached `Resource`, the same pointer
 * every node's `script` names) gets a fresh state from the *new* library, and is bound again by its resource path
 * to the new library's table. An in-memory script (no path) comes back unbound, as a fresh `KotlinScript.new()` is.
 */
private fun gdScriptRecreateInstance(
    userdata: COpaquePointer?,
    objectPtr: GDExtensionObjectPtr?,
): GDExtensionClassInstancePtr? {
    KotlinScriptType.count("recreated")
    val state = ScriptState()
    state.objectPtr = objectPtr
    if (objectPtr != null) {
        val path = godot.api.Resource().also { it.instanceId = NodeAccess.idOf(objectPtr) }.resourcePath
        if (path.isNotEmpty()) bindScriptPath(objectPtr, path)
    }
    return StableRef.create(state).asCPointer()
}

private fun gdScriptFreeInstance(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    val state = instance.asStableRef<ScriptState>()
    state.get().objectPtr?.let {
        forgetScriptObject(it)
        KotlinScriptType.noteBaseScriptDestroyed(it)
    }
    state.dispose()
    KotlinScriptType.count("freed")
}

// --- class virtuals ---------------------------------------------------------------------

private fun gdVirtualReturnTrue(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    rRet?.reinterpret<UByteVar>()?.pointed?.value = 1.toUByte()
}

private fun gdVirtualNullPointer(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
}

private fun gdVirtualEmptyString(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    // Leaving the slot untouched is the correct "empty String" answer here; writing nothing is also
    // what `gdVirtualNoOp` does, kept separate so the intent is readable at the call site.
    stringConstructInPlace(rRet, "")
}

/**
 * P5-24 — `int _get_member_line(StringName member)`: the declaration line of a method, an exported property or a
 * signal of this script's class, for the editor's "go to method" (`DocumentEditorContainer::script_goto_method`,
 * editor/script/script_editor_plugin.cpp:3873-3880, used by the Connections dock). That consumer hands the answer to
 * `ScriptEditor::edit` unchanged, whose line is 0-based (`EditorInterface::edit_script` passes `p_line - 1`), and our
 * `_open_in_external_editor` adds the 1 back — so this answers the 0-based line and the developer's editor lands on
 * the declaration itself. -1 for a name the class does not declare, as GDScript answers.
 */
private fun gdVirtualMemberLine(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val out = rRet?.reinterpret<LongVar>()?.pointed ?: return
    out.value = -1L
    val table = scriptClassOf(scriptState(instance)?.objectPtr) ?: return
    val name = args?.get(0) ?: return
    val line = table.lookup(name)?.line
        ?: stringNameText(name)?.let { member ->
            table.properties.firstOrNull { it.name == member }?.line ?: table.signals.firstOrNull { it.name == member }?.line
        }
    if (line != null && line > 0) out.value = (line - 1).toLong()
}

private fun gdVirtualReturnOk(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    // `Error` is an enum; its EncodeT is int64_t and OK is 0.
    rRet?.reinterpret<LongVar>()?.pointed?.value = 0L
}

/**
 * `StringName` return slot: `PtrToArg<StringName>::EncodeT` is the StringName itself
 * (core/variant/method_ptrcall.h), default-constructed, so constructing in place is the whole job.
 */
private fun gdVirtualGetInstanceBaseType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val construct = Gd.stringNameNewUtf8 ?: return
    val slot = rRet?.reinterpret<COpaquePointerVar>() ?: return
    // The user's declared Kotlin base, not a constant: a `: GodotScript()` class answers "Object" so the same
    // script can attach to a Node or to a Resource, and a `: Node2D()` class answers "Node2D" so the editor's
    // attach list and the instance check below agree with each other. An unbound script answers "Object", the
    // answer that refuses nothing.
    val base = scriptClassOf(scriptState(instance)?.objectPtr)?.baseType ?: "Object"
    memScoped { construct.invoke(slot, base.cstr.getPointer(memScope)) }
}

/**
 * P1-8 — `StringName Script::get_global_name()`: the `@GlobalClass` name, or the empty name. The slot is a live,
 * default-constructed `StringName` (`PtrToArg<StringName>::EncodeT` is the name itself), constructed in place exactly
 * as [gdVirtualGetInstanceBaseType] does; an unbound script or a class without the annotation leaves it empty, which
 * is the engine's own "not a global class" answer.
 */
private fun gdVirtualGetGlobalName(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val name = boundClassOf(instance)?.globalName ?: return
    val construct = Gd.stringNameNewUtf8 ?: return
    val slot = rRet?.reinterpret<COpaquePointerVar>() ?: return
    memScoped { construct.invoke(slot, name.cstr.getPointer(memScope)) }
}

/**
 * P1-10 — `Variant Script::get_rpc_config()`. The slot is a live NIL Variant (`PtrToArg<Variant>::EncodeT` is the
 * Variant itself), so a class without `@Rpc` leaves it alone and a class with one gets the dictionary copied in.
 */
private fun gdVirtualGetRpcConfig(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val config = boundClassOf(instance)?.rpcConfig() ?: return
    val copy = Gd.variantNewCopy ?: return
    memScoped {
        val built = config.build(this) ?: return
        copy.invoke(rRet?.reinterpret(), built.pointer)
        built.destroy()
    }
}

/**
 * Matrix 1.12 (P5-99) — `Dictionary _get_constants()`: the script's enums, each `{ "ENTRY": ordinal }`, written into the
 * engine's own Dictionary return slot (`PtrToArg<Dictionary>::EncodeT` is the dictionary itself).
 */
private fun gdVirtualGetConstants(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val table = boundClassOf(instance) ?: return
    if (table.constants.isEmpty()) return
    val entries = table.constants.map { (name, values) ->
        name to CValue.Entries(values.mapIndexed { ordinal, entry -> entry to CValue.Number(ordinal.toLong()) })
    }
    if (fillDictionary(rRet, entries) < 0) KotlinScriptType.count("container_fail")
}

/** P3-3 — the `res://` path a bound table was generated from (the registry is exact, so the reverse is too). */
internal fun sourcePathOf(table: ScriptClass): String? =
    generatedScriptPaths.entries.firstOrNull { it.value === table }?.key

/**
 * P3-3 — the source text of a bound script, read from the project directory, or null when the file is not there
 * (an exported product packs no `.kt`).
 */
internal fun readScriptSource(table: ScriptClass): String? {
    val path = sourcePathOf(table) ?: return null
    val global = godot.api.ProjectSettings.globalizePath(path)
    val file = platform.posix.fopen(global, "rb") ?: return null
    try {
        val bytes = ArrayList<Byte>()
        memScoped {
            val buffer = allocArray<ByteVar>(4096)
            while (true) {
                val read = platform.posix.fread(buffer, 1u, 4096u, file).toInt()
                if (read <= 0) break
                for (i in 0 until read) bytes.add(buffer[i])
            }
        }
        return bytes.toByteArray().decodeToString()
    } finally {
        platform.posix.fclose(file)
    }
}

private fun gdVirtualScriptHasSource(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    writeBoolSlot(rRet, scriptSourceOf(scriptState(instance)?.objectPtr) != null)
}

private fun gdVirtualScriptGetSource(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rRet, scriptSourceOf(scriptState(instance)?.objectPtr) ?: "")
}

private fun gdVirtualScriptSetSource(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val self = scriptState(instance)?.objectPtr ?: return
    val text = stringFromSlot(args?.get(0)) ?: return
    setScriptSource(self, text)
}

/** P1-9 — `bool Script::is_tool()`: the `@Tool` flag; an unbound script is not a tool. */
private fun gdVirtualIsTool(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    writeBoolSlot(rRet, boundClassOf(instance)?.isTool == true)
}

/** P1-8 — `String Script::get_class_icon_path()`: the `@Icon` path, or `""`. */
private fun gdVirtualGetClassIconPath(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rRet, boundClassOf(instance)?.iconPath ?: "")
}

private fun gdVirtualGetLanguage(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("lang_virtual")
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = KotlinLanguage.objectPtr
}

/**
 * `Ref<Script>` return slot (§3bis had this as landed-but-unverified). `PtrToArg<Ref<Script>>::EncodeT`
 * is the `Ref` object itself, so the only correct write is `ref_set_object`; the slot arrives as a live,
 * default-constructed empty `Ref`, which is also the answer we give to break the inheritance chain on the
 * probe object and whenever the slot or the probe object is missing.
 *
 * Spike 3 adds the read half: `ref_get_object` runs on that **engine-allocated** slot before the write
 * (must be NULL) and after it (must be the object we put in), so the proc pair is measured rather than
 * assumed. What it still does not measure is an *incoming* `Ref<T>` argument — in 4.8-beta2 the only
 * virtuals that carry one are `ScriptLanguageExtension._reload_tool_script`,
 * `_open_in_external_editor` and `ScriptExtension._inherits_script`, and none of the three is
 * ClassDB-bound or reachable from a method bind (`Script::_bind_methods` in
 * core/object/script_language.cpp:163-198 binds `get_base_script` but not `inherits_script`, and
 * `reload_from_file` has no bind at all), so that direction stays unverified and needs the editor's
 * script plugin.
 */
/** P5-41 — `ResourceLoader.load(path)` through the Variant path; the answer is a constructed slot the caller destroys. */
private fun loadResourceVariant(mem: MemScope, path: String): VariantSlot? = with(mem) {
    val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ResourceLoader").address) ?: return null
    val bind = Gd.getMethodBind?.invoke(cachedStringName("ResourceLoader").address, cachedStringName("load").address, 3358495409L)
        ?: return null
    val argument = CValue.Text(path).build(this) ?: return null
    val argv = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = argument.pointer }
    val result = VariantSlot.raw(this)
    val callError = alloc<GDExtensionCallError>()
    requireNotNull(Gd.methodBindCall).invoke(bind, singleton, argv, 1L, result.pointer, callError.ptr)
    result.markConstructed()
    argument.destroy()
    if (callError.error != GDEXTENSION_CALL_OK) {
        result.destroy()
        return null
    }
    result
}

private fun gdVirtualGetBaseScript(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("base_calls")
    val getRef = Gd.refGetObject
    if (rRet != null && getRef != null && getRef.invoke(rRet) == null) KotlinScriptType.count("ref_empty")
    val self = scriptState(instance)?.objectPtr
    // P5-41 — a script class deriving from another script class answers that script (GDScript's `get_base_script`
    // is the `extends` script), loaded through the engine's ResourceLoader so the cached resource is the one handed
    // back; the Ref slot takes its own reference while the loading Variant is still alive.
    val parentPath = scriptClassOf(self)?.parentPath.orEmpty()
    if (parentPath.isNotEmpty() && rRet != null) {
        val setParent = Gd.refSetObject ?: return
        memScoped {
            val loaded = loadResourceVariant(this, parentPath) ?: return@memScoped
            val pointer = Gd.variantGetObjectInstanceId?.invoke(loaded.pointer)?.toLong()?.takeIf { it != 0L }
                ?.let { Gd.objectFromId?.invoke(it.toULong()) }
            if (pointer != null) {
                setParent.invoke(rRet, pointer)
                KotlinScriptType.count("base_sets")
            }
            loaded.destroy()
        }
        return
    }
    val base = KotlinScriptType.baseScript
    val setRef = Gd.refSetObject
    if (self == null || base == null || setRef == null || self == base || rRet == null) return
    setRef.invoke(rRet, base)
    KotlinScriptType.count("base_sets")
    if (getRef != null && getRef.invoke(rRet) == base) KotlinScriptType.count("ref_hit")
}

private fun gdVirtualScriptHasMethod(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("has_method")
    val table = boundClassOf(instance)
    if (table == null) {
        KotlinScriptType.count("unbound")
        rRet?.reinterpret<UByteVar>()?.pointed?.value = 0.toUByte()
        return
    }
    val known = table.contains(args?.get(0))
    if (!known) KotlinScriptType.count("table_miss")
    rRet?.reinterpret<UByteVar>()?.pointed?.value = if (known) 1.toUByte() else 0.toUByte()
}

/**
 * `GDVIRTUAL0RC_REQUIRED(TypedArray<Dictionary>, _get_script_signal_list)`
 * ([core/object/script_language_extension.h:152-161](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L152)) —
 * the one channel a GDExtension language has for signals, since
 * `GDExtensionScriptInstanceInfo3` has no signal callback at all.
 *
 * `PtrToArg<TypedArray<T>>::EncodeT` is **`Array`** (core/variant/method_ptrcall.h:401-410) and the codegen
 * passes `&ret` of that local (core/object/make_virtuals.py:19-40), so [rRet] addresses a live,
 * default-constructed, **untyped** `Array` — not a Variant. Filling it is the whole job; the engine then
 * `TypedArray<Dictionary>`-constructs from it, which `assign()`s each element and requires them to really be
 * Dictionaries. The consumer is `Script::get_script_signal_list`, which the Connections panel calls on the
 * script ([editor/scene/connections_dialog.cpp:1603](file:///Users/brian/projects/MMORPG/godot/editor/scene/connections_dialog.cpp#L1603)).
 */
private fun gdVirtualGetScriptSignalList(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("signal_list")
    val table = boundClassOf(instance)
    if (table == null) {
        KotlinScriptType.count("unbound")
        return
    }
    val values = table.signalValues()
    val appended = fillDictionaryArray(rRet, values)
    if (appended < 0) KotlinScriptType.count("container_fail")
    for (index in 0 until appended) KotlinScriptType.count("signal_appended")
}

/**
 * `GDVIRTUAL0RC_REQUIRED(TypedArray<Dictionary>, _get_script_method_list)`
 * ([core/object/script_language_extension.h:178-185](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L178)) —
 * the Script-level mirror of [siGetMethodList], reached from the bound `Script.get_script_method_list`
 * ([core/object/script_language.cpp:179](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L179)).
 * Same slot shape as [gdVirtualGetScriptSignalList]: an `Array`, not a Variant.
 */
private fun gdVirtualGetScriptMethodList(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("script_methods")
    val table = boundClassOf(instance)
    if (table == null) {
        KotlinScriptType.count("unbound")
        return
    }
    val values = table.methodValues()
    val appended = fillDictionaryArray(rRet, values)
    if (appended < 0) KotlinScriptType.count("container_fail")
    for (index in 0 until appended) KotlinScriptType.count("script_methods_appended")
}

/**
 * `ScriptExtension::has_script_signal` — generated from `EXBIND1RC(bool, has_script_signal, const StringName &)`
 * into `GDVIRTUAL1RC_REQUIRED` plus a `ZeroInitializer<bool>` return slot
 * ([core/extension/make_wrappers.py:56-70](file:///Users/brian/projects/MMORPG/godot/core/extension/make_wrappers.py#L56),
 * [core/object/script_language_extension.cpp:82](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L82)),
 * so a callback that wrote nothing would answer false rather than crash.
 *
 * This is the gatekeeper: `Object::has_signal` (core/object/object.cpp:1488), `Object::connect`
 * (object.cpp:1604-1606) and `Object::emit_signal` all ask it, which is why a declared signal becomes
 * connectable even though no `SignalData` exists in the engine until the first `connect` creates one.
 */
private fun gdVirtualHasScriptSignal(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("has_signal")
    val table = boundClassOf(instance)
    if (table == null) {
        KotlinScriptType.count("unbound")
        rRet?.reinterpret<UByteVar>()?.pointed?.value = 0.toUByte()
        return
    }
    val known = table.hasSignal(args?.get(0))
    if (known) KotlinScriptType.count("has_signal_true")
    rRet?.reinterpret<UByteVar>()?.pointed?.value = if (known) 1.toUByte() else 0.toUByte()
}

/**
 * The engine's `ScriptExtension::instance_create` declares `GDExtensionPtr<void> ret = nullptr;` and
 * reinterprets whatever we write as a `ScriptInstance *` (script_language_extension.h:63-68).
 *
 * The Kotlin half of the instance is created here, one [ScriptObject] per owner, keyed by the owner's
 * engine id. That key is what makes "two nodes, one script" two independent objects.
 */
private fun gdVirtualInstanceCreate(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val owner = args?.get(0)?.reinterpret<COpaquePointerVar>()?.pointed?.value
    val script = scriptState(instance)?.objectPtr
    val scriptClass = scriptClassOf(script)
    val create = Gd.scriptInstanceCreate3
    val info = scriptInstanceInfo
    if (scriptClass == null) {
        // No table resolved, so there is nothing to attach. Answering "no instance" is the point: the
        // previous behaviour here was to fall through to a default class, which is how a second script
        // mounted the first script's methods and the run still looked green.
        KotlinScriptType.count("unbound")
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-3)
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    if (owner == null || script == null || create == null || info == null) {
        KotlinScriptType.count("null_instance")
        KotlinScriptType.count("instance_create_fail")
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    val ownerId = objectId(owner)
    if (scriptClass.baseType != "Object" && !NodeAccess.isClassOf(ownerId, scriptClass.baseType)) {
        // The engine leaves this decision to the language: `Object::set_script` only asks the script for an
        // instance, and GDScript answers with the same refusal here (modules/gdscript/gdscript.cpp:427-429).
        // Refusing instead of attaching anyway is what keeps a `: Node2D()` class from reading `position` off a
        // Resource, and it is the shape the acceptance driver asserts.
        KotlinScriptType.count("base_refused")
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-5)
        report("Kotlin script ${scriptClass.name} inherits from ${scriptClass.baseType}, so it cannot attach to object $ownerId")
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    val state = userBoundary("${scriptClass.name}.<init>", null, scriptClass.sourcePath) {
        // P5-301 — no owner is mounted here: `noteInstanceCreated` below runs only after this returns, so a
        // reference counted property read in a constructor or a property initializer refuses by name instead of
        // charging its lease to whichever script instance happened to create this one.
        ScriptOwner.withOwner(null) { scriptClass.newState(scriptClass.name, ownerId) }
    }
    if (state == null) {
        // The user constructor (or one of its property initializers) threw. `_instance_create` answers "no
        // instance", which is the same shape as every other failure path here: `Node::set_script` keeps
        // working, the node simply has no script attached, and the fault is one reported line. Nothing had
        // been referenced yet — the script reference below is taken only once a state object exists.
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-4)
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    // The reference is taken *before* the engine-side wrapper exists, so every failure path below has
    // something to hand back and every live `ScriptInstanceData` holds exactly one reference on its script.
    if (!RefCountBridge.reference(script)) {
        state.scriptUser?.let(DebugLazy::forget)
        KotlinScriptType.count("script_ref_fail")
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-2)
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    KotlinScriptType.count("script_ref_held")
    val dataRef = StableRef.create(ScriptInstanceData(owner, script, scriptClass, state))
    val built = create.invoke(info, dataRef.asCPointer())
    if (built == null) {
        state.scriptUser?.let(DebugLazy::forget)
        dataRef.dispose()
        KotlinScriptType.count("script_ref_released")
        RefCountBridge.release(script)
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-1)
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    KotlinScriptType.noteInstanceCreated(state, built, dataRef.asCPointer())
    KotlinScriptType.count("instance_create")
    KotlinScriptType.noteCreateError(0)
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = built
}

// --- script instance callback table -----------------------------------------------------

/** Process-lifetime copy of `GDExtensionScriptInstanceInfo3`; the engine stores the pointer, not a copy. */
private var scriptInstanceInfo: CPointer<GDExtensionScriptInstanceInfo3>? = null

private fun buildScriptInstanceInfo() {
    val info = nativeHeap.alloc<GDExtensionScriptInstanceInfo3>()
    // M2-B: the property channel. `get_property_state_func` stays null on purpose — the C++ base walks our
    // list, keeps the entries with PROPERTY_USAGE_STORAGE and calls our get_func for each
    // (core/object/script_instance.cpp:61-72), which is the same work done once, in engine code.
    // M2-B 收尾 adds the method channel below: `get_method_list_func` is what
    // `ScriptInstanceExtension::get_method_list` reads, and that is the list the Connections panel fills its
    // "Method" tree from (editor/scene/connections_dialog.cpp:401-413).
    info.set_func = staticCFunction(::siSet)
    info.get_func = staticCFunction(::siGet)
    info.get_property_list_func = staticCFunction(::siGetPropertyList)
    info.free_property_list_func = staticCFunction(::siFreePropertyList)
    info.get_class_category_func = null
    info.property_can_revert_func = staticCFunction(::siPropertyCanRevert)
    info.property_get_revert_func = staticCFunction(::siPropertyGetRevert)
    info.get_owner_func = staticCFunction(::siGetOwner)
    info.get_property_state_func = null
    info.get_method_list_func = staticCFunction(::siGetMethodList)
    info.free_method_list_func = staticCFunction(::siFreeMethodList)
    info.get_property_type_func = staticCFunction(::siGetPropertyType)
    info.validate_property_func = staticCFunction(::siValidateProperty)
    info.has_method_func = staticCFunction(::siHasMethod)
    info.get_method_argument_count_func = staticCFunction(::siGetMethodArgumentCount)
    info.call_func = staticCFunction(::siCall)
    info.notification_func = staticCFunction(::siNotification)
    info.to_string_func = staticCFunction(::siToString)
    info.refcount_incremented_func = staticCFunction(::siRefcountIncremented)
    info.refcount_decremented_func = staticCFunction(::siRefcountDecremented)
    info.get_script_func = staticCFunction(::siGetScript)
    info.is_placeholder_func = null
    info.set_fallback_func = null
    info.get_fallback_func = null
    info.get_language_func = staticCFunction(::siGetLanguage)
    info.free_func = staticCFunction(::siFree)
    scriptInstanceInfo = info.ptr
}

private fun siGetOwner(data: GDExtensionScriptInstanceDataPtr?): GDExtensionObjectPtr? {
    val instance = instanceData(data)
    if (instance == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("owner")
    return instance?.owner
}

private fun siHasMethod(data: GDExtensionScriptInstanceDataPtr?, name: GDExtensionConstStringNamePtr?): GDExtensionBool {
    KotlinScriptType.count("has_method")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return 0.toUByte()
    }
    val known = instance.scriptClass.contains(name)
    if (!known) KotlinScriptType.count("table_miss")
    return if (known) 1.toUByte() else 0.toUByte()
}

/**
 * `int get_method_argument_count(const StringName &p_method, bool *r_is_valid) const`.
 *
 * Without this callback a Kotlin method answers arity as though it took nothing. The chain is
 * `Callable.get_argument_count()` → [Object::get_method_argument_count](file:///Users/brian/projects/MMORPG/godot/core/variant/callable.cpp#L186),
 * which asks the script instance first and only uses the answer when `r_is_valid` says yes
 * ([core/object/object.cpp:772-781](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L772));
 * with the field null, `ScriptInstanceExtension::get_method_argument_count` falls to the base implementation
 * ([core/object/script_language_extension.h:936-946](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L936)),
 * which routes through `ScriptExtension::get_script_method_list` — a channel this language does not implement —
 * and the engine then answers `0, invalid`. Before B2 nothing in this binding asked, so the gap stayed invisible;
 * once `store.kotlin_add` yields a `Callable` from the attribute channel, `handle.get_argument_count()` is the
 * first thing a caller does with it, and a 0-arity method is a method that cannot be called correctly.
 *
 * Declaring `r_is_valid = false` for a name that is not in this class's table is what keeps the native methods
 * honest: `host.get_child`'s arity comes from ClassDB on the very next line of `Object::get_method_argument_count`,
 * not from us.
 */
private fun siGetMethodArgumentCount(
    data: GDExtensionScriptInstanceDataPtr?,
    name: GDExtensionConstStringNamePtr?,
    rIsValid: CPointer<UByteVar>?,
): GDExtensionInt {
    rIsValid?.pointed?.value = 0.toUByte()
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return 0
    }
    val method = instance.scriptClass.lookup(name)
    if (method == null) {
        KotlinScriptType.count("arity_miss")
        return 0
    }
    if (instance.scriptClass.nameMatches(name) > 1) KotlinScriptType.count("arity_ambiguous")
    KotlinScriptType.count("arity_ok")
    rIsValid?.pointed?.value = 1.toUByte()
    return method.argumentCount.toLong()
}

/**
 * The funnel every entry into **user** Kotlin code has to run through.
 *
 * A `staticCFunction` is a C boundary: an exception that unwinds out of one does not fail one call, it
 * terminates the process — the whole editor for a typo in a game script. So each entry catches `Throwable`,
 * answers the way the callback does when it has nothing to give, and leaves a counter behind rather than
 * staying silent.
 *
 * Four entries reach user code, measured by what they call: [siCall] (every declared method, including the
 * lifecycle overrides the engine dispatches through `GDVIRTUAL_CALL`), [gdVirtualInstanceCreate] (the class
 * constructor and its property initializers, via `ScriptClass.newState`), the `instance_state` channel
 * (`snapshot()` recomputes by calling the user's own `kotlin_state`) and `CallableBridge.dispatch` (a Kotlin
 * closure the engine reaches from `emit_signal` through a custom `Callable`'s `call_func`). P5-301 added two
 * more: [siGet]/[siSet] run the author's own `get()`/`set(value)` when an `@Export` declares a custom accessor,
 * and `reconcilePropertyLeases` reads each reference-bearing export back through that getter after a closure —
 * all three are user code and now run inside this funnel. A plain field with a literal default still runs no
 * user logic, but the boundary cannot tell the two apart by name, so it guards every property access.
 *
 * [site] is the qualified member name, so the report line and the [KotlinScriptType.noteBoundary] histogram
 * both point at one declaration.
 */
internal inline fun <R> userBoundary(site: String, onFailure: R, sourcePath: String = "", line: Int = 0, block: () -> R): R =
    try {
        block()
    } catch (failure: Throwable) {
        KotlinScriptType.count("boundary_error")
        KotlinScriptType.noteBoundary(site)
        // `message` alone is not enough: measured, `"ctor-boom".toLong()` reaches the guard with a null
        // message, so a fault would otherwise be reported as "failed: null". `toString()` cannot be used
        // instead — the drivers match the message text itself.
        val reason = failure.message ?: failure::class.simpleName ?: "unknown"
        // B7b — the same text `_debug_get_error` answers with, so the editor's debugger and the log line cannot
        // name two different failures for one throw.
        KotlinLanguage.noteScriptError("Kotlin script $site failed: $reason")
        report("Kotlin script $site failed: $reason")
        // Matrix 5.7 — also a real engine *script error* naming the `.kt` declaration, as C# reports an unhandled
        // exception: the editor's Debugger → Errors page lists it as a Kotlin error with its Kotlin stack (the frame
        // is still on [ScriptDebugStack] here), and a double-click there opens the source line.
        if (sourcePath.isNotEmpty()) reportScriptError("Kotlin script $site failed: $reason", site.substringAfterLast('.'), sourcePath, line)
        onFailure
    }

/** `print_script_error` with C strings this call owns; a missing interface entry is not a reason to fail the caller. */
internal fun reportScriptError(description: String, function: String, file: String, line: Int) {
    val print = Gd.printScriptError ?: return
    kotlinx.cinterop.memScoped {
        print.invoke(description.cstr.ptr, function.cstr.ptr, file.cstr.ptr, line, 1u.toUByte())
    }
}

private fun siCall(
    data: GDExtensionScriptInstanceDataPtr?,
    method: GDExtensionConstStringNamePtr?,
    arguments: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    KotlinScriptType.count("call")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        invalidMethod(rReturn, rError)
        return
    }
    val frame = ScriptCallFrame(arguments, argumentCount, rReturn, rError)
    // Set only on the path that actually ran a body: an arity refusal and a name miss execute no user code, so
    // there is nothing for the reconcile at the bottom to agree with and running it would only cost reads.
    var ranUserBody = false
    // The name alone does not pick a body any more: a class may hold two entries under one name as long as no call
    // count reaches both, so the window is part of the lookup and a miss against the window is an arity answer,
    // not "no such method".
    when (val answer = instance.scriptClass.resolve(method, frame.argumentCount.toInt())) {
        is ArityAnswer.Found -> {
            // Godot 4.8 ScriptInstance::call_const delegates to callp. Kotlin methods
            // have no const contract, so a terminal watch must not run their bodies.
            if (ScriptDebugStack.evaluatingExpression()) {
                variantWriteNil(rReturn)
                rError?.pointed?.apply {
                    error = GDEXTENSION_CALL_ERROR_METHOD_NOT_CONST
                    argument = -1
                    expected = -1
                }
                return
            }
            if (frame.argumentCount.toInt() < answer.method.argumentCount) {
                KotlinScriptType.count("defaults_applied")
            }
            KotlinScriptType.count("table_hits")
            KotlinScriptType.noteHit(answer.method.name)
            // B7b — the frame goes on this thread's debug stack for exactly as long as the body runs, so a
            // backtrace taken from *inside* it (an engine error this call triggered, or a callback it invoked
            // that asked) names this declaration instead of nothing. The `finally` is the whole point of the
            // shape: a body that throws is caught by [userBoundary] one level down, and a frame left behind by
            // an exception would make every later capture on this thread report a call that already returned.
            ScriptDebugStack.push(
                ScriptStackFrame(
                    method = answer.method,
                    state = instance.state,
                    scriptClass = instance.scriptClass,
                    arguments = arguments,
                    supplied = frame.argumentCount.toInt(),
                    engineCall = frame,
                ),
            )
            val completed = try {
                // P5-25 — Godot's debugger may stop here (a breakpoint on the declaration line, or a step).
                ScriptBreaks.enter(answer.method)
                userBoundary("${instance.scriptClass.name}.${answer.method.name}", false, answer.method.sourcePath, answer.method.line) {
                    val sample = ScriptProfiler.enter(answer.method)
                    try {
                        ScriptOwner.withOwner(instance.state.scriptUser) {
                            answer.method.invoke(instance.state, frame)
                        }
                        true
                    } finally {
                        ScriptProfiler.exit(sample)
                    }
                }
            } finally {
                ScriptBreaks.exit()
                ScriptDebugStack.pop()
            }
            // On the throwing path too: a body that wrote a field and then raised left the same stale lease behind,
            // and [userBoundary] has already caught it, so this is the only place the rollback can happen.
            ranUserBody = true
            if (!completed) invalidMethod(rReturn, rError)
        }
        // GDScript's own two numbers (gdscript_vm.cpp:526-534): the minimum a defaulted method accepts, and the
        // width of the parameter list it refuses to go past.
        is ArityAnswer.OutOfWindow ->
            if (frame.argumentCount.toInt() < answer.min) {
                frame.wrongArgumentCount(answer.min, tooMany = false)
            } else {
                frame.wrongArgumentCount(answer.max, tooMany = true)
            }

        ArityAnswer.Absent -> {
            KotlinScriptType.count("table_miss")
            KotlinScriptType.noteMissName(method)
            invalidMethod(rReturn, rError)
        }
    }
    // The caller's argument Variants die with this frame, so a `Callable` argument that was never retained has
    // nowhere left to point. Every path above has already answered; this one does the bookkeeping.
    frame.endCall()
    // P0-2 — the defence line behind write-time ownership, and the reason a Kotlin field write is not a leak.
    //
    // The rule itself is [godot.binding.ExportedRefs]: the accessor the generator appends to every reference-bearing
    // `@Export var` takes the new credential, installs the field and hands the old credential back at the instant of
    // the assignment, and a container property settles on every read as well. What is left for this pass is the one
    // shape no accessor can intercept — a mutable alias changed underneath a container between two accesses of it —
    // plus anything a future declaration spells in a way the generator did not rewrite. Running it here bounds both
    // by the call rather than by the host's lifetime, which is what [OwnedRefs.releaseAll] in `siFree` used to be the
    // only answer for; on a property the accessors already settled it is a no-op, because the tickets match.
    //
    // After `endCall` deliberately: releasing a lease can drop a resource to zero, its destructor can reenter this
    // language, and a reentrant dispatch must not find this frame's `Callable` borrows still live.
    if (ranUserBody) {
        userBoundary("${instance.scriptClass.name}.property-reconcile", Unit) {
            // The reconcile reads each export back through the author's getter, so it is user code too and needs
            // the same ambient owner the call itself had — the frame is gone by now, the instance is not.
            ScriptOwner.withOwner(instance.state.scriptUser) {
                PropertyRefs.reconcile(instance.state, instance.scriptClass.refBearingProperties)
            }
        }
    }
}

/**
 * `Callable::CallError::argument` and `expected` are documented per error kind
 * (core/variant/callable.h:56-69): for `INVALID_METHOD` both are unused, for `INVALID_ARGUMENT` `expected`
 * is a **Variant type**, and for the two arity errors it is an argument count. GDScript reads them through
 * `_get_call_error` (modules/gdscript/gdscript_vm.cpp:121-152), so a wrong `expected` silently changes the
 * diagnostic the engine prints.
 */
private fun invalidMethod(rReturn: GDExtensionVariantPtr?, rError: CPointer<GDExtensionCallError>?) {
    variantWriteNil(rReturn)
    KotlinScriptType.count("err_invalid_method")
    KotlinScriptType.count("dispatch_error")
    rError?.pointed?.apply {
        this.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        argument = -1
        expected = -1
    }
}

// --- property callbacks (M2-B) -----------------------------------------------------------

/**
 * `bool set(StringName name, const Variant &value)`.
 *
 * Returning false is not a failure — it is the answer that lets `Object::set` fall through to the extension
 * table and then to ClassDB (core/object/object.cpp:203-224), which is the only reason
 * `node.set("position", …)` still moves a `Node2D`. A name we do not declare therefore counts as
 * `prop_miss`, never as `prop_set_fail`; the latter means the caller handed a Variant this property does not
 * accept. [godot.binding.readPropertyValue] decides what is acceptable: the declared type for a scalar — with only
 * lossless INT -> FLOAT conversion allowed — the declared engine class for an object, and the declared element rule
 * for a container. A refusal also costs no references: the lease the property owes is taken by the property's own
 * generated accessor, which a refused write never reaches.
 */
private fun siSet(
    data: GDExtensionScriptInstanceDataPtr?,
    name: GDExtensionConstStringNamePtr?,
    value: GDExtensionConstVariantPtr?,
): GDExtensionBool {
    KotlinScriptType.count("prop_set")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return 0.toUByte()
    }
    val property = instance.scriptClass.lookupProperty(name)
    if (property == null) {
        KotlinScriptType.count("prop_miss")
        if (instance.scriptClass.namedReader(name) != null) return 0.toUByte()
        // Matrix 2.14 (P5-71) — a script's own `_set(property, value): Boolean` handles names it does not declare.
        return if (userPropertyFallback(data, instance, "_set", name, value, null)) 1.toUByte() else 0.toUByte()
    }
    val incoming = readPropertyValue(value, property)
    if (incoming == null) {
        KotlinScriptType.count("prop_set_fail")
        return 0.toUByte()
    }
    // The generated write assigns the user's property, and that property's own accessor — the one the generator
    // appends to every reference-bearing `@Export var` — takes the new lease, installs the field and gives the
    // replaced lease back. So this channel needs no lease bookkeeping of its own, and a refusal costs nothing
    // because both refusals above happen *before* the assignment. [godot.binding.ExportedRefs] is the rule.
    // P5-301 — an author's own `set(value)` is user code, so the write runs inside [userBoundary]: a setter that
    // throws is reported by name and refused (`false`), never unwound across this C callback.
    val written = try {
        userBoundary("${instance.scriptClass.name}.${property.name}.set", false, property.ownerPath, property.line) {
            ScriptOwner.withOwner(instance.state.scriptUser) {
                withEngineDebugProperty(instance, property, getter = false) { property.write(instance.state, incoming) }
            }
        }
    } finally {
        // P5-96 — the borrowed copies of a `List<Callable>` value's elements end here, kept or refused.
        incoming.expireElementCopies()
    }
    if (!written) {
        KotlinScriptType.count("prop_set_fail")
        return 0.toUByte()
    }
    KotlinScriptType.count("prop_set_ok")
    KotlinScriptType.notePropName(property.name)
    return 1.toUByte()
}

/**
 * `bool get(StringName name, Variant &r_ret) const`.
 *
 * `r_ret` is `Object::get`'s **live** `Variant ret` (core/object/object.cpp:271-279), which arrives typed NIL
 * (`Type type = NIL;`, variant.h:168). The success path constructs into it — safe because it is empty — and the
 * failure path writes nothing, because the engine hands the *same* slot to the extension and native getters
 * next, and 4.8-beta2 has no `variant_assign` to undo a write. See the header of `KotlinScriptProperties.kt`.
 */
private fun siGet(
    data: GDExtensionScriptInstanceDataPtr?,
    name: GDExtensionConstStringNamePtr?,
    rRet: GDExtensionVariantPtr?,
): GDExtensionBool {
    KotlinScriptType.count("prop_get")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return 0.toUByte()
    }
    val property = instance.scriptClass.lookupProperty(name)
    if (property == null) {
        KotlinScriptType.count("prop_miss")
        if (memberHandleAnswer(instance, name, rRet) != 0.toUByte()) return 1.toUByte()
        val reader = instance.scriptClass.namedReader(name)
        if (reader != null) {
            if (!instance.activeNamedReads.add(reader)) return 0.toUByte()
            try {
                val answer = userBoundary<PropValue?>("${instance.scriptClass.name}.${reader.name}.get", null,
                    instance.scriptClass.sourcePath, reader.line) {
                    ScriptOwner.withOwner(instance.state.scriptUser) { reader.read(instance.state) }
                }
                return if (answer?.writeInto(rRet) == true) 1.toUByte() else 0.toUByte()
            } finally {
                instance.activeNamedReads.remove(reader)
            }
        }
        // Matrix 2.14 (P5-71) — a script's own `_get(property): Any?` answers names it does not declare; null is
        // "not handled", as GDScript's `_get` returning null is.
        return if (userPropertyFallback(data, instance, "_get", name, null, rRet)) 1.toUByte() else 0.toUByte()
    }
    // A qualified Watch can come through the engine property channel as well as the frame's Members list.
    if (ScriptDebugStack.inspecting() && isDebugGetterActive(instance.state, property))
        return if (variantWriteString(rRet, ACTIVE_ENGINE_GETTER)) 1.toUByte() else 0.toUByte()
    // P5-301 — an author's own `get()` is user code, so the read runs inside [userBoundary]: a getter that throws
    // is reported by name and answers nothing (`null` → `prop_get_fail`), never unwound across this C callback.
    val current = userBoundary("${instance.scriptClass.name}.${property.name}.get", null, property.ownerPath, property.line) {
        ScriptOwner.withOwner(instance.state.scriptUser) {
            withEngineDebugProperty(instance, property, getter = true) { property.read(instance.state) }
        }
    }
    if (current == null || !current.writeInto(rRet)) {
        KotlinScriptType.count("prop_get_fail")
        return 0.toUByte()
    }
    KotlinScriptType.count("prop_get_ok")
    KotlinScriptType.notePropName(property.name)
    return 1.toUByte()
}

/**
 * The attribute channel's second answer: the name is not a declared property, but it **is** a declared method or
 * signal, so `obj.kotlin_state` gets a real handle to it instead of an invalid access.
 *
 * Why this has to live here rather than in the engine: `obj.anything` in GDScript is one `OPCODE_GET_NAMED`
 * ([modules/gdscript/gdscript_vm.cpp:1227-1254](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L1227)),
 * which for an OBJECT Variant calls `Object::get`
 * ([core/variant/variant_setget.cpp:280-289](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L280)).
 * `Object::get` asks the script instance **first** and only then falls through to the extension and native getters
 * ([core/object/object.cpp:271-294](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271)), and the
 * "this name is a method, here is a `Callable`" branch exists **inside** the native path, for ClassDB members
 * ([core/object/object.cpp:435-448](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L435)). An
 * extension script therefore gets no method fallback from the engine at all — GDScript's own instance does it in
 * its own `get`. So a Kotlin method was reachable as `store.call("kotlin_state")` and unreachable as
 * `store.kotlin_state`, which is the spelling C# users already use.
 *
 * The order is GDScript's own: members, then constants, then **signals**, then methods
 * ([modules/gdscript/gdscript.cpp:1632-1685](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1632),
 * with `r_ret = Signal(owner, name)` at 1672-1676 and `r_ret = Callable(owner, name)` at 1679-1684). The order is not
 * cosmetic here: a Kotlin `@Signal` declaration is *also* a method, because the method body is what emits it, so the
 * one name is in both tables and the signal has to win or `store.kotlin_renamed.connect(…)` would never be spelled.
 *
 * A declared member with the text of an engine property (`fun visible()` on a `CanvasItem` script) wins here the same
 * way a GDScript member wins over the native getter: the script instance is consulted first. That is the documented
 * rule, and the reason a property lookup runs before this function is called.
 */
/**
 * Matrix 2.14 (P5-71) — the user's `_get(property)` / `_set(property, value)` fallback, run through [siCall] itself
 * so the call is a normal script method call (arity check, debugger frame, exception boundary, lease reconcile).
 * `_get`'s answer is copied into [rRet] when it is not NIL; `_set` is handled when it answers `true`.
 */
private fun userPropertyFallback(
    data: GDExtensionScriptInstanceDataPtr?,
    instance: ScriptInstanceData,
    method: String,
    name: GDExtensionConstStringNamePtr?,
    value: GDExtensionConstVariantPtr?,
    rRet: GDExtensionVariantPtr?,
): Boolean {
    if (name == null) return false
    val methodName = cachedStringName(method)
    val arity = if (value == null && rRet != null) 1 else 2
    if (instance.scriptClass.resolve(methodName.address, arity) !is ArityAnswer.Found) return false
    return memScoped {
        val nameSlot = VariantSlot.uninitialized(this)
        Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME)?.invoke(nameSlot.pointer, name)
            ?: return@memScoped false
        val args = allocArray<GDExtensionConstVariantPtrVar>(2)
        args[0] = nameSlot.pointer
        if (arity == 2) args[1] = value
        val result = VariantSlot.uninitialized(this)
        variantWriteNil(result.pointer)
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_OK
        siCall(data, methodName.address, args, arity.toLong(), result.pointer, error.ptr)
        val ok = error.error == GDEXTENSION_CALL_OK
        val type = variantTypeOf(result.pointer)
        val handled = when {
            !ok -> false
            arity == 1 -> type != GDEXTENSION_VARIANT_TYPE_NIL && rRet != null &&
                (Gd.variantNewCopy?.invoke(rRet, result.pointer) != null)
            else -> type == GDEXTENSION_VARIANT_TYPE_BOOL && variantText(result.pointer) == "true"
        }
        result.destroy()
        nameSlot.destroy()
        KotlinScriptType.count(if (handled) "user_prop_fallback" else "user_prop_fallback_miss")
        handled
    }
}

private fun memberHandleAnswer(
    instance: ScriptInstanceData,
    name: GDExtensionConstStringNamePtr?,
    rRet: GDExtensionVariantPtr?,
): GDExtensionBool {
    val signal = instance.scriptClass.lookupSignal(name)
    if (signal != null) {
        val written = variantWriteObjectMember(
            rRet, instance.owner, signal.name, GDEXTENSION_VARIANT_TYPE_SIGNAL,
        )
        KotlinScriptType.count(if (written) "signal_get_ok" else "signal_get_fail")
        return if (written) 1.toUByte() else 0.toUByte()
    }
    val method = instance.scriptClass.lookup(name)
    if (method != null) {
        // An overloaded name still gives a *name*-bound handle: the engine carries the argument count into
        // [siCall], where the window picks the body. So this channel has no ambiguity to report, unlike the
        // arity question above.
        val written = variantWriteObjectMember(
            rRet, instance.owner, method.name, GDEXTENSION_VARIANT_TYPE_CALLABLE,
        )
        KotlinScriptType.count(if (written) "method_get_ok" else "method_get_fail")
        return if (written) 1.toUByte() else 0.toUByte()
    }
    return 0.toUByte()
}

/**
 * `const GDExtensionPropertyInfo *get_property_list(uint32_t *r_count)`.
 *
 * The pointer we return is only required to stay valid until the engine's copy loop and the free callback
 * (core/object/script_language_extension.h:815-836), which is why a permanent per-class table is legal and
 * why [siFreePropertyList] has nothing to release.
 */
private fun siGetPropertyList(
    data: GDExtensionScriptInstanceDataPtr?,
    rCount: CPointer<UIntVar>?,
): CPointer<GDExtensionPropertyInfo>? {
    KotlinScriptType.count("prop_list")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        rCount?.pointed?.value = 0u
        return null
    }
    val table = instance.scriptClass.propertyList()
    // P5-146 — a script's own `_get_property_list()` (an Array of property Dictionaries, as GDScript's) is appended to
    // the declared table, the order `GDScriptInstance::get_property_list` uses. That list is built per call; its
    // array is released in [siFreePropertyList], and its names and hint strings come from the process-lifetime caches.
    val extra = userCall(data, instance, "_get_property_list", emptyList()) { result ->
        // An Array of Dictionaries is a nested container, read with nesting allowed as a generated call's answer is.
        val read = ContainerNesting.allowing { readSignalArgument(result, ArrayList()) }
        (runCatching { variantValue(read) { "_get_property_list" } }.getOrNull() as? List<*>)
    }?.mapNotNull { it as? Map<*, *> }?.filter { (it["name"] as? String)?.isNotEmpty() == true }
    if (extra.isNullOrEmpty()) {
        rCount?.pointed?.value = table.count
        return table.array
    }
    KotlinScriptType.count("user_prop_list")
    val total = table.count.toInt() + extra.size
    val array = nativeHeap.allocArray<GDExtensionPropertyInfo>(total)
    for (index in 0 until table.count.toInt()) {
        val from = table.array[index]
        val to = array[index]
        to.type = from.type; to.name = from.name; to.class_name = from.class_name
        to.hint = from.hint; to.hint_string = from.hint_string; to.usage = from.usage
    }
    extra.forEachIndexed { offset, entry ->
        val to = array[table.count.toInt() + offset]
        to.type = ((entry["type"] as? Long) ?: 0L).toUInt()
        to.name = cachedStringName(entry["name"] as String).address
        to.class_name = cachedStringName((entry["class_name"] as? Any)?.toString() ?: "").address
        to.hint = ((entry["hint"] as? Long) ?: 0L).toUInt()
        to.hint_string = internedString((entry["hint_string"] as? String) ?: "")
        to.usage = ((entry["usage"] as? Long) ?: 6L /* PROPERTY_USAGE_DEFAULT */).toUInt()
    }
    withBindingLock { userPropertyLists.add(array.rawValue) }
    rCount?.pointed?.value = total.toUInt()
    return array
}

/** P5-146 — the per-call arrays [siGetPropertyList] built from a user `_get_property_list`, until the engine frees them. */
private val userPropertyLists = HashSet<NativePtr>()

/** The engine already copied every element out of our array, so this only proves the callback is reached. */
private fun siFreePropertyList(
    data: GDExtensionScriptInstanceDataPtr?,
    list: CPointer<GDExtensionPropertyInfo>?,
    count: UInt,
) {
    KotlinScriptType.count("prop_free")
    if (instanceData(data) == null) KotlinScriptType.count("null_instance")
    // P5-146 — only a list built for this call is released; the declared table lives for the process.
    if (list != null && withBindingLock { userPropertyLists.remove(list.rawValue) }) nativeHeap.free(list)
}

/**
 * `const GDExtensionMethodInfo *get_method_list(uint32_t *r_count)` — the C-struct twin of
 * [siGetPropertyList], and the reason the Connections panel can list Kotlin methods at all
 * ([editor/scene/connections_dialog.cpp:401-413](file:///Users/brian/projects/MMORPG/godot/editor/scene/connections_dialog.cpp#L401)).
 *
 * Unlike `_get_script_method_list`, this channel needs no container work: the engine builds a `MethodInfo`
 * per element from the struct array (`MethodInfo(minfo[i])`, script_language_extension.h:917-919), reading
 * `name` and each `arguments[i]` as live StringName/String pointers, so the table's own storage is the whole
 * contract. `default_arguments` is the exception — `MethodInfo::from` derefs those as Variants
 * (core/object/method_info.h:77-89), which is why [MethodInfoTable] leaves the count at 0 with a null array.
 */
private fun siGetMethodList(
    data: GDExtensionScriptInstanceDataPtr?,
    rCount: CPointer<UIntVar>?,
): CPointer<GDExtensionMethodInfo>? {
    KotlinScriptType.count("method_list")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        rCount?.pointed?.value = 0u
        return null
    }
    val table = instance.scriptClass.methodList()
    rCount?.pointed?.value = table.count
    return table.array
}

/** Info3's free callback is the 3-argument `GDExtensionScriptInstanceFreeMethodList2` (gdextension_interface.h:592,675). */
private fun siFreeMethodList(
    data: GDExtensionScriptInstanceDataPtr?,
    list: CPointer<GDExtensionMethodInfo>?,
    count: UInt,
) {
    KotlinScriptType.count("method_free")
    if (instanceData(data) == null) KotlinScriptType.count("null_instance")
}

/**
 * `Variant::Type get_property_type(StringName name, bool *r_is_valid) const` — what the Inspector uses to
 * pick the editor control before it has a value. An undeclared name answers invalid rather than NIL-and-valid,
 * because the caller would otherwise see a type of `NIL` for `position`.
 *
 * Wired, zero reaches so far: the only path into it is `Object::get_static_property_type`
 * (core/object/object.cpp:2089-2101) and that method is not script-bound (no `Object.get_static_property_type`
 * in 4.8-beta2's `extension_api.json`), so no headless scene run can trigger it. The editor's property-list
 * builder is the caller to measure against, which is the Inspector half of M2-B.
 */
private fun siGetPropertyType(
    data: GDExtensionScriptInstanceDataPtr?,
    name: GDExtensionConstStringNamePtr?,
    rIsValid: CPointer<UByteVar>?,
): GDExtensionVariantType {
    KotlinScriptType.count("prop_type")
    rIsValid?.pointed?.value = 0.toUByte()
    val property = instanceData(data)?.scriptClass?.lookupProperty(name) ?: return GDEXTENSION_VARIANT_TYPE_NIL
    rIsValid?.pointed?.value = 1.toUByte()
    return property.type
}

/**
 * `bool validate_property(PropertyInfo *p_property) const`.
 *
 * Measured, and it is *not* an editor-only callback the way this batch first assumed: every
 * `Object::get_property_list()` walks the owner's class chain through
 * `Object::_get_property_list_inner` → `_get_property_list_from_classdb(class, list, true, this)`
 * (core/object/object.cpp:2069-2072), which validates each **native** entry with the object as validator
 * (core/object/class_db.cpp:1385), and `Object::validate_property` forwards to the script instance *last*
 * (object.cpp:646-649). One headless scene run reached it 260 times (`logs/m2b-phase1i.log`). Our own
 * entries never appear here — the script's list is appended by `ScriptInstance::get_property_list`, not
 * validated.
 *
 * P5-151 — it answers the script's own `_validate_property` now (see the body): the write-back is limited to what the
 * engine reads back on `true`, and every pointer left in the struct names storage that outlives the call.
 */
private fun siValidateProperty(data: GDExtensionScriptInstanceDataPtr?, property: CPointer<GDExtensionPropertyInfo>?): GDExtensionBool {
    KotlinScriptType.count("prop_validate")
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return 0.toUByte()
    }
    if (property == null) return 0.toUByte()
    // P5-151 — a script's own `_validate_property(property)`, with Kotlin's value semantics: it receives the entry as a
    // Dictionary and answers a changed copy (or null to leave it). The engine reads the struct back only on `true`
    // (core/object/script_language_extension.h:871-878): the scalars by value, and `name`/`class_name`/`hint_string`
    // through their pointers — which point either at the engine's own locals (left as they are) or at this binding's
    // process-lifetime StringName/String caches, so nothing the engine dereferences can be freed under it. Any key of
    // the wrong type refuses the whole answer and the struct is left exactly as the engine made it.
    if (instance.scriptClass.resolve(cachedStringName("_validate_property").address, 1) !is ArityAnswer.Found) return 0.toUByte()
    val info = property.pointed
    val current = mapOf(
        "name" to (stringNameText(info.name) ?: return 0.toUByte()),
        "class_name" to (stringNameText(info.class_name) ?: ""),
        "type" to info.type.toLong(),
        "hint" to info.hint.toLong(),
        "hint_string" to (godotStringText(info.hint_string) ?: ""),
        "usage" to info.usage.toLong(),
    )
    val answer: Map<*, *> = memScoped {
        val argument = signalArgument(current)?.build(this) ?: return@memScoped null
        val read = userCall(data, instance, "_validate_property", listOf(argument.pointer)) { result ->
            if (variantTypeOf(result) == GDEXTENSION_VARIANT_TYPE_NIL) null
            else runCatching { variantValue(ContainerNesting.allowing { readSignalArgument(result, ArrayList()) }) { "_validate_property" } }
                .getOrNull() as? Map<*, *>
        }
        argument.destroy()
        read
    } ?: return 0.toUByte()
    fun text(key: String): String? = when (val v = answer[key]) { null -> null; is String -> v; is godot.scripting.StringName -> v.text; else -> "\u0000" }
    fun number(key: String): Long? = when (val v = answer[key]) { null -> null; is Long -> v; else -> Long.MIN_VALUE }
    val name = text("name")
    val className = text("class_name")
    val hintString = text("hint_string")
    val type = number("type")
    val hint = number("hint")
    val usage = number("usage")
    val malformed = listOf(name, className, hintString).any { it == "\u0000" } ||
        listOf(type, hint, usage).any { it == Long.MIN_VALUE || (it != null && it < 0) } || name?.isEmpty() == true
    if (malformed || answer.keys.any { it !in current.keys }) {
        KotlinScriptType.count("user_validate_refused")
        return 0.toUByte()
    }
    type?.let { info.type = it.toUInt() }
    hint?.let { info.hint = it.toUInt() }
    usage?.let { info.usage = it.toUInt() }
    if (name != null && name != current["name"]) info.name = cachedStringName(name).address
    if (className != null && className != current["class_name"]) info.class_name = cachedStringName(className).address
    if (hintString != null && hintString != current["hint_string"]) info.hint_string = internedString(hintString)
    KotlinScriptType.count("user_validate")
    return 1.toUByte()
}

/**
 * `bool property_can_revert(StringName name) const` — the Inspector's revert button. Reachable from a plain
 * scene run because `Object::property_can_revert` is ClassDB-bound (core/object/object.cpp:1915).
 */
private fun siPropertyCanRevert(data: GDExtensionScriptInstanceDataPtr?, name: GDExtensionConstStringNamePtr?): GDExtensionBool {
    KotlinScriptType.count("prop_can_revert")
    val instance = instanceData(data) ?: return 0.toUByte()
    if (instance.editorTool && !instance.hasRevertPredicate) return 0.toUByte()
    // P5-146 — a script's own `_property_can_revert(property)` decides when it is declared, as in GDScript.
    userCallWithName(data, instance, "_property_can_revert", name) { result ->
        variantTypeOf(result) == GDEXTENSION_VARIANT_TYPE_BOOL && variantText(result) == "true"
    }?.let { return if (it) 1.toUByte() else 0.toUByte() }
    val known = instance.scriptClass.lookupProperty(name) != null
    return if (known) 1.toUByte() else 0.toUByte()
}

/** Project a missing tool getter to the typed editor default without relaxing ordinary assignments. */
private fun ScriptProperty.inspectorScalarZero(): PropValue? {
    // Generated engine enums and masks wrap arbitrary Int64 values. Script enums
    // have a finite ordinal range, and must still satisfy their declared domain.
    if (type == GDEXTENSION_VARIANT_TYPE_INT && hint == PROPERTY_HINT_NONE &&
        usage and PROPERTY_USAGE_CLASS_IS_BITFIELD != 0u && hintString.startsWith("godot_kotlin:flags64:")) {
        return IntValue(0L)
    }
    if (hint == PROPERTY_HINT_ENUM) {
        val acceptsZero = integerDomain?.contains(0L) ?: (usage and PROPERTY_USAGE_CLASS_IS_ENUM != 0u)
        return if (type == GDEXTENSION_VARIANT_TYPE_INT && acceptsZero) IntValue(0L) else null
    }
    if (hint != PROPERTY_HINT_NONE && hint != PROPERTY_HINT_RANGE) return null
    if (usage and (PROPERTY_USAGE_CLASS_IS_ENUM or PROPERTY_USAGE_CLASS_IS_BITFIELD) != 0u) return null
    return when (type) {
        GDEXTENSION_VARIANT_TYPE_INT -> IntValue(0L)
        GDEXTENSION_VARIANT_TYPE_FLOAT -> FloatValue(0.0)
        GDEXTENSION_VARIANT_TYPE_BOOL -> BoolValue(false)
        GDEXTENSION_VARIANT_TYPE_STRING -> StringValue("")
        GDEXTENSION_VARIANT_TYPE_STRING_NAME -> StringNameValue(godot.scripting.StringName(""))
        else -> null
    }
}

/**
 * `bool property_get_revert(StringName name, Variant &r_ret) const` — the value the revert button restores.
 * Same slot discipline as [siGet]: construct only on the success path (core/object/object.cpp:668-686).
 */
private fun siPropertyGetRevert(
    data: GDExtensionScriptInstanceDataPtr?,
    name: GDExtensionConstStringNamePtr?,
    rRet: GDExtensionVariantPtr?,
): GDExtensionBool {
    KotlinScriptType.count("prop_get_revert")
    val instance = instanceData(data) ?: return 0.toUByte()
    if (instance.editorTool && !instance.hasRevertGetter) {
        if (!instance.hasRevertPredicate) return 0.toUByte()
        // C# returns NIL without a getter. Its setters project NIL to the scalar
        // zero. Supply the typed result here so ordinary NIL writes stay strict.
        val property = instance.scriptClass.lookupProperty(name) ?: return 0.toUByte()
        // NIL converted by the managed setter uses each math type's native default
        // constructor (not zeroed bytes for Color, Quaternion, Basis or transforms).
        if (property.hint == PROPERTY_HINT_NONE && MathKind.of(property.type) != null) {
            return if (variantWriteEmpty(rRet, property.type)) 1.toUByte() else 0.toUByte()
        }
        val zero = property.inspectorScalarZero()
        if (zero != null) return if (zero.writeInto(rRet)) 1.toUByte() else 0.toUByte()
    }
    // P5-146 — a script's own `_property_get_revert(property)`: a non-null answer is the revert value.
    val user = userCallWithName(data, instance, "_property_get_revert", name) { result ->
        if (variantTypeOf(result) == GDEXTENSION_VARIANT_TYPE_NIL || rRet == null) false
        else Gd.variantNewCopy?.invoke(rRet, result) != null
    }
    if (user == true) return 1.toUByte()
    if (instance.editorTool && !instance.hasRevertPredicate) return 0.toUByte()
    val property = instance.scriptClass.lookupProperty(name)
    if (property == null || !property.default.writeInto(rRet)) {
        return 0.toUByte()
    }
    return 1.toUByte()
}

/**
 * Notifications do **not** dispatch script virtuals from here. Measured on 4.8-beta2: the engine already
 * does it through ClassDB's GDVIRTUAL machinery — `Node::_notification(NOTIFICATION_READY)` runs
 * `GDVIRTUAL_CALL(_ready)` (scene/main/node.cpp:279), and for an object whose script comes from an
 * extension that resolves to *this* instance's `has_method` + `call_func`. Dispatching `_ready` here as
 * well made it run twice per node (each instance snapshot read `ready=2` while `notification` counted a
 * single `13`), so the dispatch belongs to the engine and this callback stays a hook.
 *
 * The same block reads `GDVIRTUAL_IS_OVERRIDDEN(_process)` / `_physics_process` / `_unhandled_key_input`
 * (node.cpp:268-276) to decide whether the node should be processed at all — which is why the engine
 * probes many more names through `has_method` than a script declares: the table's negative answers are
 * what keep an idle node idle.
 *
 * The callback still has to stay wired, because M2-C needs the notification stream itself (enter/exit
 * tree, predelete) and M1B proved `NOTIFICATION_READY(13)` reaches Kotlin through it.
 */
private fun siNotification(data: GDExtensionScriptInstanceDataPtr?, what: Int, reversed: GDExtensionBool) {
    val instance = instanceData(data)
    if (instance == null) {
        KotlinScriptType.count("null_instance")
        return
    }
    KotlinScriptType.count("notification")
    KotlinScriptType.noteNotification(what)
    if (what == NOTIFICATION_READY) KotlinScriptType.count("ready")
    // P5-17 — `Object::notification` hands every notification to the script instance, and GDScript and C# answer it
    // with the script's own `_notification(what)`. The class's flattened table already holds the one body the
    // inheritance chain resolves to (a Kotlin override calls `super` itself), so `reversed` changes nothing here.
    // Dispatched through [siCall], the path a script call takes, so arity, the debug stack and [userBoundary] apply.
    val name = cachedStringName("_notification").address
    if (instance.scriptClass.lookup(name) == null) return
    memScoped {
        val argument = VariantSlot.raw(this)
        variantWriteInt(argument.pointer, what.toLong())
        argument.markConstructed()
        val argv = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = argument.pointer }
        val result = VariantSlot.raw(this)
        variantWriteNil(result.pointer)
        result.markConstructed()
        val callError = alloc<GDExtensionCallError>()
        siCall(data, name, argv, 1L, result.pointer, callError.ptr)
        KotlinScriptType.count(if (callError.error == GDEXTENSION_CALL_OK) "user_notification" else "user_notification_fail")
        result.destroy()
        argument.destroy()
    }
}

private fun siToString(data: GDExtensionScriptInstanceDataPtr?, rIsValid: CPointer<UByteVar>?, rOut: GDExtensionStringPtr?) {
    KotlinScriptType.count("to_string")
    // P5-146 — a script's own `_to_string()` answers `str(obj)`, as GDScript's and C#'s do. Without one the answer is
    // "not handled" and the engine prints its own `<Class#id>` (Object::to_string, core/object/object.cpp), which is
    // what a GDScript or C# script without the override gives too; this used to be `KotlinScriptInstance#id`.
    val instance = instanceData(data)
    val text = instance?.let { userCall(data, it, "_to_string", emptyList()) { result ->
        if (variantTypeOf(result) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(result) else null
    } }
    if (text == null) {
        rIsValid?.pointed?.value = 0.toUByte()
        return
    }
    KotlinScriptType.count("user_to_string")
    rIsValid?.pointed?.value = 1.toUByte()
    stringConstructInPlace(rOut, text)
}

/**
 * P5-146 — calls the user's [method] with [args] through [siCall] (arity, debugger frame, exception boundary), and
 * hands the answer Variant to [read]; null when the class does not declare the method with that arity or the call
 * failed.
 */
private fun <T> userCall(
    data: GDExtensionScriptInstanceDataPtr?,
    instance: ScriptInstanceData,
    method: String,
    args: List<GDExtensionConstVariantPtr?>,
    read: (GDExtensionVariantPtr) -> T?,
): T? {
    val methodName = cachedStringName(method)
    if (instance.scriptClass.resolve(methodName.address, args.size) !is ArityAnswer.Found) return null
    return memScoped {
        val argv = allocArray<GDExtensionConstVariantPtrVar>(args.size.coerceAtLeast(1))
        args.forEachIndexed { index, arg -> argv[index] = arg }
        val result = VariantSlot.uninitialized(this)
        variantWriteNil(result.pointer)
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_OK
        siCall(data, methodName.address, argv, args.size.toLong(), result.pointer, error.ptr)
        val answer = if (error.error == GDEXTENSION_CALL_OK) read(result.pointer) else null
        result.destroy()
        answer
    }
}

/** P5-146 — [userCall] with one StringName argument, the shape of `_property_can_revert` / `_property_get_revert`. */
private fun <T> userCallWithName(
    data: GDExtensionScriptInstanceDataPtr?,
    instance: ScriptInstanceData,
    method: String,
    name: GDExtensionConstStringNamePtr?,
    read: (GDExtensionVariantPtr) -> T?,
): T? {
    if (name == null) return null
    if (instance.scriptClass.resolve(cachedStringName(method).address, 1) !is ArityAnswer.Found) return null
    return memScoped {
        val nameSlot = VariantSlot.uninitialized(this)
        Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME)?.invoke(nameSlot.pointer, name)
            ?: return@memScoped null
        val answer = userCall(data, instance, method, listOf(nameSlot.pointer), read)
        nameSlot.destroy()
        answer
    }
}

private fun siRefcountIncremented(data: GDExtensionScriptInstanceDataPtr?) {
    KotlinScriptType.count("ref_inc")
}

/** `true` = the Ref may die (core/object/script_instance.h:84). `die = die && this` at ref_counted.cpp:99. */
private fun siRefcountDecremented(data: GDExtensionScriptInstanceDataPtr?): GDExtensionBool {
    KotlinScriptType.count("ref_dec")
    return 1.toUByte()
}

private fun siGetScript(data: GDExtensionScriptInstanceDataPtr?): GDExtensionObjectPtr? {
    val instance = instanceData(data)
    if (instance == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("script")
    return instance?.script
}

private fun siGetLanguage(data: GDExtensionScriptInstanceDataPtr?): GDExtensionScriptLanguagePtr? {
    if (instanceData(data) == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("language")
    return KotlinLanguage.objectPtr
}

private fun siFree(data: GDExtensionScriptInstanceDataPtr?) {
    if (data == null) {
        KotlinScriptType.count("null_instance")
        return
    }
    val ref = data.asStableRef<ScriptInstanceData>()
    val instance = ref.get()
    // Dropping the registry entry is what releases the Kotlin state object; `instances_alive` reads the
    // registry, so a detached instance disappears from the exit counters instead of lingering.
    KotlinScriptType.noteInstanceFreed(instance.state)
    ref.dispose()
    KotlinScriptType.count("instance_free")
    // This is the half of the ownership rule that makes a Kotlin field holding a resource survivable: the
    // references this instance took come back before the instance's own state is unreachable, so a
    // resource retained only by a dead script cannot outlive it. `owned_dropped_on_free` counts them.
    instance.state.scriptUser?.let {
        DebugLazy.forget(it)
        OwnedRefs.releaseAll(it)
    }
    // Same rule one level up: a closure belongs to the instance that made it. Dropping its connection here is
    // what makes "the connecting node dies first" a case that cannot reach a dead handler, and
    // `conn_dropped_on_free` counts the ones that were still live.
    CallableBridge.releaseOwner(instance.state.instanceId)
    // A retained `Callable` is the same promise in another shape: the copy of the caller's Variant was taken for
    // this instance, so it cannot outlive it. `cb_held_drops` counts the ones still held here.
    CallableBridge.releaseIncoming(instance.state.instanceId)
    // The instance's reference on its script comes back here, and it comes back last: nothing below may
    // touch `instance.script` once the refcount contract let the engine delete the object.
    KotlinScriptType.count("script_ref_released")
    if (RefCountBridge.release(instance.script)) KotlinScriptType.count("script_ref_destroy")
}

// --- probe method -----------------------------------------------------------------------

private fun gdScriptProbeCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteString(rReturn, KotlinScriptType.probeState())
}

private fun gdScriptProbePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, KotlinScriptType.probeState())
}

/** The authored source digest of this exact compiled binding. Source overrides do not change it. */
private fun compiledSourceDigest(instance: GDExtensionClassInstancePtr?, path: String?): String =
    boundClassOf(instance)?.takeIf { it.sourcePath == path }?.sourceDigest.orEmpty()

private fun gdScriptCompiledSourceDigestCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val path = frame.stringArg(0)
    if (path == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING)
        return
    }
    ok(rError)
    variantWriteString(rReturn, compiledSourceDigest(instance, path))
}

private fun gdScriptCompiledSourceDigestPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, compiledSourceDigest(instance, stringFromSlot(args?.get(0))))
}

// Report only domains checked by the generated setter. Editor hint ranges are not write constraints.
private fun integerConstraint(instance: GDExtensionClassInstancePtr?, name: String?): String {
    val domain = boundClassOf(instance)?.properties?.firstOrNull { it.name == name }?.integerDomain ?: return ""
    return "${domain.first}:${domain.last}"
}

private fun gdScriptIntegerConstraintCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val property = frame.stringArg(0)
    if (property == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING)
        return
    }
    ok(rError)
    variantWriteString(rReturn, integerConstraint(instance, property))
}

private fun gdScriptIntegerConstraintPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, integerConstraint(instance, stringFromSlot(args?.get(0))))
}

/** `KotlinScript.instance_state(owner_id)` — the state registry read from the class side. */
private fun gdScriptInstanceStateCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val ownerId = frame.longArg(0)
    if (ownerId == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_INT)
        return
    }
    val state = KotlinScriptType.instanceState(ownerId)
    frame.returnString(
        if (state == null) "missing"
        else userBoundary("${state.scriptName}.snapshot", "state-error") {
            ScriptOwner.withOwner(state.scriptUser) { state.snapshot() }
        }
    )
}

// Godot exposes identical Array[Object] hints for List<T> and List<T?>. Query the same
// generated table used by the setter instead of inferring nullability from source text.
private fun requiresObjectElements(instance: GDExtensionClassInstancePtr?, name: String?): Boolean {
    val property = boundClassOf(instance)?.properties?.firstOrNull { it.name == name } ?: return false
    return property.type == GDEXTENSION_VARIANT_TYPE_ARRAY &&
        property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_OBJECT.toLong() && !property.elementNullable
}

private fun gdScriptRequiresObjectElementsCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val name = frame.stringArg(0)
    if (name == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING)
        return
    }
    ok(rError)
    variantWriteBool(rReturn, requiresObjectElements(instance, name))
}

private fun gdScriptRequiresObjectElementsPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeBoolSlot(rReturn, requiresObjectElements(instance, stringFromSlot(args?.get(0))))
}

/** `KotlinScript.kotlin_bind_class(class_name)` — binds a generated table by class name. */
private fun gdScriptBindClassCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val className = frame.stringArg(0)
    if (className == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING)
        return
    }
    val bound = bindScriptClass(scriptState(instance)?.objectPtr, className)
    KotlinScriptType.count(if (bound) "bind_ok" else "bind_miss")
    if (!bound) KotlinScriptType.noteBindMiss(className)
    variantWriteBool(rReturn, bound)
}

/**
 * P1-8c — `KotlinScript.new()`: an instance of the script's declared native base with this script attached.
 *
 * An unbound script, or an attach the engine refused, answers NIL with `INVALID_METHOD` and counts `new_fail`
 * rather than handing back an object without the class the caller named. The base is [ScriptClass.baseType] —
 * `Object` for a `: GodotScript()` class, exactly as GDScript's `extends Object` makes a plain object the caller
 * frees.
 */
private fun gdScriptNewCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val self = scriptState(instance)?.objectPtr
    val table = scriptClassOf(self)
    val built = self != null && table != null && NodeAccess.instantiateScripted(table.baseType, self, rReturn)
    KotlinScriptType.count(if (built) "new_ok" else "new_fail")
    if (!built) {
        variantWriteNil(rReturn)
        rError?.pointed?.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    }
}

/** The ptrcall twin: the OBJECT slot gets the new object's pointer, or null when [gdScriptNewCall] would refuse. */
private fun gdScriptNewPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    val self = scriptState(instance)?.objectPtr
    val table = scriptClassOf(self)
    memScoped {
        val slot = VariantSlot.raw(this)
        val built = self != null && table != null && NodeAccess.instantiateScripted(table.baseType, self, slot.pointer)
        KotlinScriptType.count(if (built) "new_ok" else "new_fail")
        val out = rReturn?.reinterpret<COpaquePointerVar>()
        if (!built) {
            out?.pointed?.value = null
            return
        }
        slot.markConstructed()
        val toObject = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT)
        val holder = alloc<COpaquePointerVar>().also { it.value = null }
        toObject?.invoke(holder.ptr, slot.pointer)
        // A ptrcall OBJECT return carries no reference, so a RefCounted answer would die with `slot` below before
        // the caller could take one. The generator only produces `Object` and `Node2D` bases today; this guard keeps
        // a future RefCounted base from turning into a dangling pointer — it refuses instead.
        val id = holder.value?.let { Gd.objectGetId?.invoke(it)?.toLong() } ?: 0L
        if (id == 0L || NodeAccess.isClassOf(id, "RefCounted")) {
            KotlinScriptType.count("new_fail")
            out?.pointed?.value = null
            slot.destroy()
            return
        }
        out?.pointed?.value = holder.value
        slot.destroy()
    }
}

/** `KotlinScript.kotlin_bind_path(path)` — binds by the exact load path [generatedScriptPaths] is keyed on. */
private fun gdScriptBindPathCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    val frame = ScriptCallFrame(args, argumentCount, rReturn, rError)
    val path = frame.stringArg(0)
    if (path == null) {
        frame.invalidArgument(0, GDEXTENSION_VARIANT_TYPE_STRING)
        return
    }
    val bound = bindScriptPath(scriptState(instance)?.objectPtr, path)
    KotlinScriptType.count(if (bound) "bind_ok" else "bind_miss")
    if (!bound) KotlinScriptType.noteBindMiss(path)
    variantWriteBool(rReturn, bound)
}

/**
 * `kotlin_bind_class` / `kotlin_bind_path` / `instance_state` ptrcalls.
 *
 * These exist because 4.8-beta2 GDScript compiles a call on a **statically typed** variable
 * (`var s: KotlinScript = …`, or the inferred `var s := KotlinScript.new()`) to
 * `call_with_ptrargs`, and a method registered without a `ptrcall` faults there rather than falling back to
 * the varcall path. Measured: `kt_format_loader.gd` crashed at `script.kotlin_bind_path(path)` with the
 * inferred type and passed with `var script = KotlinScript.new()` (dynamic, so varcall) — same binary, same
 * arguments, only the call site's static type different. `probe_state` never crashed because it is the one
 * method here that already carried a ptrcall.
 *
 * So: any bound method a script may reach through a typed variable needs both halves. A game script written
 * as `@onready var player: KotlinScript = …` is the normal case, not an exotic one.
 */
private fun gdScriptBindClassPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    val className = stringFromSlot(args?.get(0))
    val bound = className != null && bindScriptClass(scriptState(instance)?.objectPtr, className)
    KotlinScriptType.count(if (bound) "bind_ok" else "bind_miss")
    if (!bound && className != null) KotlinScriptType.noteBindMiss(className)
    writeBoolSlot(rReturn, bound)
}

private fun gdScriptBindPathPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    val path = stringFromSlot(args?.get(0))
    val bound = path != null && bindScriptPath(scriptState(instance)?.objectPtr, path)
    KotlinScriptType.count(if (bound) "bind_ok" else "bind_miss")
    if (!bound && path != null) KotlinScriptType.noteBindMiss(path)
    writeBoolSlot(rReturn, bound)
}

private fun gdScriptInstanceStatePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    val ownerId = args?.get(0)?.reinterpret<LongVar>()?.pointed?.value ?: 0L
    val state = KotlinScriptType.instanceState(ownerId)
    stringConstructInPlace(
        rReturn,
        if (state == null) "missing"
        else userBoundary("${state.scriptName}.snapshot", "state-error") {
            ScriptOwner.withOwner(state.scriptUser) { state.snapshot() }
        },
    )
}

private const val NOTIFICATION_READY = 13

internal fun registerKotlinScript(): Boolean = KotlinScriptType.register()

internal fun unregisterKotlinScript() {
    // Teardown first so the reported counters include the base-script probe's `freed`, which is the only
    // evidence that a Kotlin-owned `Script` object can be released cleanly from inside the extension.
    KotlinScriptType.unregister()
    report("script counters: ${KotlinScriptType.probeState()}")
}
