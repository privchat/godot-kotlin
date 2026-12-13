@file:OptIn(NativeRuntimeApi::class, ExperimentalStdlibApi::class)

package godot.binding

import godot.gdext.*
import kotlin.native.runtime.GC
import kotlin.native.runtime.NativeRuntimeApi
import kotlinx.cinterop.*

/**
 * Phase 1B — the six cases that decide whether the binding architecture holds, as opposed to
 * "the extension loaded once".
 *
 * Lifecycle is delivered through `notification_func`, not `get_virtual_func`. That is deliberate:
 * `Object::_notification_forward` (core/object/object.cpp:988-1001) calls the extension's
 * notification hook directly, whereas the GDVIRTUAL path would additionally require matching the
 * incoming StringName against a known name — and `_ready`, `_enter_tree` and `_exit_tree` share
 * one compatibility hash (3218959716 in extension_api.json), so the hash alone cannot dispatch.
 * A statically compiled Kotlin class knows its own overrides, so the notification hook is enough
 * here; the dynamic virtual lookup belongs to the M2 script-instance path.
 */
@OptIn(ExperimentalForeignApi::class)
internal object Phase1B {
    var nodeHandle: NativeClassHandle? = null
    var counterHandle: NativeClassHandle? = null
    var spriteHandle: NativeClassHandle? = null

    /** The single exported property of NativeSprite; kept alive for the extension lifetime. */
    val labelProperty by SceneSlot { ExportedProperty("label", GDEXTENSION_VARIANT_TYPE_STRING, cachedStringName("label")) }
    val labelPropertyArray: CArrayPointer<GDExtensionPropertyInfo> by SceneSlot<CArrayPointer<GDExtensionPropertyInfo>>({ nativeHeap.free(it) }) {
        nativeHeap.allocArray<GDExtensionPropertyInfo>(1).also { array ->
            val empty = cachedStringName("")
            array[0].type = GDEXTENSION_VARIANT_TYPE_STRING
            array[0].name = labelProperty.nameRef.address
            array[0].class_name = empty.address
            array[0].hint = PROPERTY_HINT_NONE
            array[0].hint_string = emptyString()
            array[0].usage = PROPERTY_USAGE_DEFAULT
        }
    }

    fun register() {
        nodeHandle = registerNativeClass(
            className = "NativeNode2D",
            parentClass = "Node2D",
            create = staticCFunction(::node2dCreate),
            free = staticCFunction(::instanceFree),
            recreate = staticCFunction(::instanceRecreate),
            notification = staticCFunction(::node2dNotification),
        )
        nodeHandle?.let { handle ->
            registerNativeMethod(handle, "notification_log", returnType = GDEXTENSION_VARIANT_TYPE_STRING,
                call = staticCFunction(::node2dCallLog), ptrcall = staticCFunction(::node2dPtrCallLog))
            registerNativeMethod(handle, "process_ticks", returnType = GDEXTENSION_VARIANT_TYPE_INT,
                call = staticCFunction(::node2dCallTicks), ptrcall = staticCFunction(::node2dPtrCallTicks))
            registerNativeMethod(handle, "signal_hits", returnType = GDEXTENSION_VARIANT_TYPE_INT,
                call = staticCFunction(::node2dCallHits), ptrcall = staticCFunction(::node2dPtrCallHits))
            registerNativeMethod(handle, "on_signal",
                call = staticCFunction(::node2dCallOnSignal), ptrcall = staticCFunction(::node2dPtrCallOnSignal))
            registerNativeMethod(handle, "reset",
                call = staticCFunction(::node2dCallReset), ptrcall = staticCFunction(::node2dPtrCallReset))
        }

        counterHandle = registerNativeClass(
            className = "NativeCounter",
            parentClass = "RefCounted",
            create = staticCFunction(::counterCreate),
            free = staticCFunction(::instanceFree),
            recreate = staticCFunction(::instanceRecreate),
            reference = staticCFunction(::counterReference),
            unreference = staticCFunction(::counterUnreference),
        )
        counterHandle?.let { handle ->
            registerNativeMethod(handle, "bump",
                call = staticCFunction(::counterCallBump), ptrcall = staticCFunction(::counterPtrCallBump))
            registerNativeMethod(handle, "value", returnType = GDEXTENSION_VARIANT_TYPE_INT,
                call = staticCFunction(::counterCallValue), ptrcall = staticCFunction(::counterPtrCallValue))
        }

        spriteHandle = registerNativeClass(
            className = "NativeSprite",
            parentClass = "Sprite2D",
            create = staticCFunction(::spriteCreate),
            free = staticCFunction(::spriteFree),
            recreate = staticCFunction(::instanceRecreate),
            setter = staticCFunction(::spriteSet),
            getter = staticCFunction(::spriteGet),
            propertyList = staticCFunction(::spriteGetPropertyList),
            freePropertyList = staticCFunction(::spriteFreePropertyList),
        )
        spriteHandle?.let { handle ->
            registerNativeMethod(handle, "has_label", returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::spriteCallHasLabel), ptrcall = staticCFunction(::spritePtrCallHasLabel))
        }

        nodeHandle?.let { handle ->
            registerGlobalInt(handle, "created") { Phase1Counters.node2dCreated }
            registerGlobalInt(handle, "freed") { Phase1Counters.node2dFreed }
        }
        counterHandle?.let { handle ->
            registerGlobalInt(handle, "created") { Phase1Counters.counterCreated }
            registerGlobalInt(handle, "freed") { Phase1Counters.counterFreed }
            registerGlobalInt(handle, "refs") { Phase1Counters.engineReferences }
            registerGlobalInt(handle, "unrefs") { Phase1Counters.engineUnreferences }
            // Distinguishes "Kotlin forgot to let go" from "the collector has not run yet".
            // Members confirmed against `klib dump-abi` of the 2.4.21 stdlib, not from memory:
            // `GC.lastGCInfo` snapshots the last completed cycle, and `rootSet.stableReferences`
            // counts live StableRef cells — the exact quantity this binding can leak.
            registerGlobalLong(handle, "gc_epoch") { GC.lastGCInfo?.epoch ?: -1L }
            registerGlobalLong(handle, "gc_heap_bytes") { gcHeapBytes() }
            registerGlobalLong(handle, "gc_stable_refs") { GC.lastGCInfo?.rootSet?.stableReferences ?: -1L }
            registerGlobalLong(handle, "gc_marked_count") { GC.lastGCInfo?.markedCount ?: -1L }
            registerNativeMethod(handle, "collect_garbage",
                call = staticCFunction(::collectGcCall), ptrcall = staticCFunction(::collectGcPtrCall))
        }
        spriteHandle?.let { handle ->
            registerGlobalInt(handle, "created") { Phase1Counters.spriteCreated }
            registerGlobalInt(handle, "freed") { Phase1Counters.spriteFreed }
        }
    }

    fun unregister() {
        unregisterNativeClass("NativeNode2D")
        unregisterNativeClass("NativeCounter")
        unregisterNativeClass("NativeSprite")
        nodeHandle = null
        counterHandle = null
        spriteHandle = null
    }

    /**
     * Split in two so the driver can read ClassDB's answer between the calls: one combined probe
     * cannot tell whether the engine forgot the class or kept a defunct entry for it. The driver
     * must free every instance first — unregistering with live instances is not something the
     * engine supports.
     */
    fun unregisterForSelfTest() = unregister()

    fun registerForSelfTest(): Boolean {
        if (nodeHandle != null || counterHandle != null || spriteHandle != null) return false
        register()
        return nodeHandle != null && counterHandle != null && spriteHandle != null
    }
}

/**
 * Counters the acceptance script reads back. `method_userdata` carries the slot index, which is
 * how the ABI expects a shared callback to be specialised — `staticCFunction` cannot capture.
 */
@OptIn(ExperimentalForeignApi::class)
private val globalCounters = ArrayList<() -> Long>()

@OptIn(ExperimentalForeignApi::class)
private fun registerGlobalInt(handle: NativeClassHandle, methodName: String, read: () -> Int) {
    registerGlobalLong(handle, methodName) { read().toLong() }
}

@OptIn(ExperimentalForeignApi::class)
private fun registerGlobalLong(handle: NativeClassHandle, methodName: String, read: () -> Long) {
    val slot = nativeHeap.alloc<IntVar>()
    slot.value = globalCounters.size
    globalCounters.add(read)
    registerNativeMethod(
        handle,
        methodName,
        returnType = GDEXTENSION_VARIANT_TYPE_INT,
        call = staticCFunction(::globalIntCall),
        ptrcall = staticCFunction(::globalIntPtrCall),
        methodUserdata = slot.ptr,
    )
}

@OptIn(NativeRuntimeApi::class)
private fun gcHeapBytes(): Long {
    val info = GC.lastGCInfo ?: return -1L
    var total = 0L
    for (usage in info.memoryUsageAfter.values) total += usage.totalObjectsSizeBytes
    return total
}

@OptIn(ExperimentalForeignApi::class)
private fun collectGcCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    GC.collect()
}

@OptIn(ExperimentalForeignApi::class)
private fun collectGcPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    GC.collect()
}

@OptIn(ExperimentalForeignApi::class)
private fun globalIntCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteInt(rReturn, globalCounter(methodUserdata))
}

@OptIn(ExperimentalForeignApi::class)
private fun globalIntPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeInt(rReturn, globalCounter(methodUserdata))
}

@OptIn(ExperimentalForeignApi::class)
private fun globalCounter(methodUserdata: COpaquePointer?): Long {
    val index = methodUserdata?.reinterpret<IntVar>()?.pointed?.value ?: -1
    return globalCounters.getOrNull(index)?.invoke() ?: 0L
}

// --- shared instance plumbing ---------------------------------------------------------

internal object Phase1Counters {
    var node2dCreated = 0
    var node2dFreed = 0
    var counterCreated = 0
    var counterFreed = 0
    var spriteCreated = 0
    var spriteFreed = 0
    var engineReferences = 0
    var engineUnreferences = 0
}

internal class NodeState {
    val notifications = ArrayList<Int>()
    var processTicks = 0
    var signalHits = 0
}

internal class CounterState {
    var value = 0
}

@OptIn(ExperimentalForeignApi::class)
internal class SpriteState {
    var label: CPointer<LongVar>? = null

    fun setLabel(value: GDExtensionConstVariantPtr?) {
        clearLabel()
        val copy = Gd.variantNewCopy ?: run {
            report("variant_new_copy unavailable")
            return
        }
        val storage = nativeHeap.allocArray<LongVar>(VARIANT_LONGS)
        copy.invoke(storage.reinterpret(), value)
        label = storage
    }

    private fun clearLabel() {
        label?.let {
            Gd.variantDestroy?.invoke(it.reinterpret())
            nativeHeap.free(it)
        }
        label = null
    }

    fun copyLabelTo(dest: GDExtensionVariantPtr?) {
        val source = label ?: return
        Gd.variantNewCopy?.invoke(dest, source.reinterpret())
    }

    fun dispose() = clearLabel()
}

@OptIn(ExperimentalForeignApi::class)
private fun stateOf(instance: GDExtensionClassInstancePtr?): NodeState? =
    instance?.asStableRef<NodeState>()?.get()

@OptIn(ExperimentalForeignApi::class)
private fun counterOf(instance: GDExtensionClassInstancePtr?): CounterState? =
    instance?.asStableRef<CounterState>()?.get()

@OptIn(ExperimentalForeignApi::class)
private fun spriteOf(instance: GDExtensionClassInstancePtr?): SpriteState? =
    instance?.asStableRef<SpriteState>()?.get()

/**
 * Builds `<parent>` and attaches a Kotlin-owned instance. `classdb_construct_object3` already
 * establishes refcount 1 for RefCounted parents (core/object/class_db.cpp:636-640 calls
 * `init_ref()`), which is exactly what `GDExtensionClassCreateInstance3` promises.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun createWithParent(
    parent: String,
    className: String,
    state: Any,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    val construct = Gd.constructObject3 ?: return null
    val setInstance = Gd.objectSetInstance ?: return null
    val objectPtr = construct.invoke(cachedStringName(parent).address) ?: return null
    val handle = StableRef.create(state).asCPointer()
    setInstance.invoke(objectPtr, cachedStringName(className).address, handle)
    if (notifyPostinitialize != 0.toUByte()) postInitialize(objectPtr)
    return objectPtr
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dCreate(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    Phase1Counters.node2dCreated += 1
    return createWithParent("Node2D", "NativeNode2D", NodeState(), notifyPostinitialize)
}

@OptIn(ExperimentalForeignApi::class)
private fun counterCreate(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    Phase1Counters.counterCreated += 1
    return createWithParent("RefCounted", "NativeCounter", CounterState(), notifyPostinitialize)
}

@OptIn(ExperimentalForeignApi::class)
private fun spriteCreate(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    Phase1Counters.spriteCreated += 1
    return createWithParent("Sprite2D", "NativeSprite", SpriteState(), notifyPostinitialize)
}

@OptIn(ExperimentalForeignApi::class)
private fun instanceFree(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    val ref = instance.asStableRef<Any>()
    // Every Phase 1B state type is disposed here; SpriteState additionally owns a Variant copy.
    when (val state = ref.get()) {
        is SpriteState -> state.dispose()
        is NodeState -> Phase1Counters.node2dFreed += 1
        is CounterState -> Phase1Counters.counterFreed += 1
    }
    ref.dispose()
}

@OptIn(ExperimentalForeignApi::class)
private fun instanceRecreate(userdata: COpaquePointer?, objectPtr: GDExtensionObjectPtr?): GDExtensionClassInstancePtr? =
    StableRef.create(NodeState()).asCPointer()

@OptIn(ExperimentalForeignApi::class)
private fun spriteFree(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    val ref = instance.asStableRef<SpriteState>()
    ref.get().dispose()
    ref.dispose()
    Phase1Counters.spriteFreed += 1
}

/** Node notifications are recorded in arrival order so the script can assert the sequence. */
@OptIn(ExperimentalForeignApi::class)
private fun node2dNotification(instance: GDExtensionClassInstancePtr?, what: Int, reversed: UByte) {
    val state = stateOf(instance) ?: return
    state.notifications.add(what)
    if (what == NOTIFICATION_PROCESS) state.processTicks += 1
}

@OptIn(ExperimentalForeignApi::class)
private fun counterReference(instance: GDExtensionClassInstancePtr?) {
    Phase1Counters.engineReferences += 1
}

@OptIn(ExperimentalForeignApi::class)
private fun counterUnreference(instance: GDExtensionClassInstancePtr?) {
    Phase1Counters.engineUnreferences += 1
}

// --- NativeNode2D methods -------------------------------------------------------------

@OptIn(ExperimentalForeignApi::class)
private fun node2dCallLog(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteString(rReturn, stateOf(instance)?.notifications?.joinToString(",") ?: "")
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dPtrCallLog(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, stateOf(instance)?.notifications?.joinToString(",") ?: "")
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dCallTicks(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteInt(rReturn, (stateOf(instance)?.processTicks ?: 0).toLong())
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dPtrCallTicks(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeInt(rReturn, (stateOf(instance)?.processTicks ?: 0).toLong())
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dCallHits(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteInt(rReturn, (stateOf(instance)?.signalHits ?: 0).toLong())
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dPtrCallHits(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeInt(rReturn, (stateOf(instance)?.signalHits ?: 0).toLong())
}

/** Connected to a Godot signal by the acceptance script; proves engine -> Kotlin callbacks. */
@OptIn(ExperimentalForeignApi::class)
private fun node2dCallOnSignal(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    stateOf(instance)?.let { it.signalHits += 1 }
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dPtrCallOnSignal(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stateOf(instance)?.let { it.signalHits += 1 }
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dCallReset(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    stateOf(instance)?.let {
        it.notifications.clear()
        it.processTicks = 0
        it.signalHits = 0
    }
}

@OptIn(ExperimentalForeignApi::class)
private fun node2dPtrCallReset(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stateOf(instance)?.let {
        it.notifications.clear()
        it.processTicks = 0
        it.signalHits = 0
    }
}

// --- NativeCounter methods ------------------------------------------------------------

@OptIn(ExperimentalForeignApi::class)
private fun counterCallBump(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    counterOf(instance)?.let { it.value += 1 }
}

@OptIn(ExperimentalForeignApi::class)
private fun counterPtrCallBump(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    counterOf(instance)?.let { it.value += 1 }
}

@OptIn(ExperimentalForeignApi::class)
private fun counterCallValue(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteInt(rReturn, (counterOf(instance)?.value ?: 0).toLong())
}

@OptIn(ExperimentalForeignApi::class)
private fun counterPtrCallValue(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeInt(rReturn, (counterOf(instance)?.value ?: 0).toLong())
}

// --- NativeSprite property + method ---------------------------------------------------

@OptIn(ExperimentalForeignApi::class)
private fun spriteSet(
    instance: GDExtensionClassInstancePtr?,
    name: GDExtensionConstStringNamePtr?,
    value: GDExtensionConstVariantPtr?,
): GDExtensionBool {
    val state = spriteOf(instance) ?: return 0.toUByte()
    if (!stringNameEquals(name, Phase1B.labelProperty.nameRef.address)) {
        return 0.toUByte() // let the engine handle position/frame/... itself
    }
    state.setLabel(value)
    return 1.toUByte()
}

@OptIn(ExperimentalForeignApi::class)
private fun spriteGet(
    instance: GDExtensionClassInstancePtr?,
    name: GDExtensionConstStringNamePtr?,
    rRet: GDExtensionVariantPtr?,
): GDExtensionBool {
    val state = spriteOf(instance) ?: return 0.toUByte()
    if (!stringNameEquals(name, Phase1B.labelProperty.nameRef.address)) return 0.toUByte()
    state.copyLabelTo(rRet)
    return 1.toUByte()
}

@OptIn(ExperimentalForeignApi::class)
private fun spriteGetPropertyList(
    instance: GDExtensionClassInstancePtr?,
    rCount: CPointer<UIntVar>?,
): CPointer<GDExtensionPropertyInfo>? {
    rCount?.pointed?.value = 1u
    return Phase1B.labelPropertyArray
}

@OptIn(ExperimentalForeignApi::class)
private fun spriteFreePropertyList(
    instance: GDExtensionClassInstancePtr?,
    list: CPointer<GDExtensionPropertyInfo>?,
    count: UInt,
) {
    // The array is allocated once for the extension lifetime, so there is nothing to free.
}

@OptIn(ExperimentalForeignApi::class)
private fun spriteCallHasLabel(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteBool(rReturn, spriteOf(instance)?.label != null)
}

@OptIn(ExperimentalForeignApi::class)
private fun spritePtrCallHasLabel(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    rReturn?.reinterpret<UByteVar>()?.pointed?.value =
        if (spriteOf(instance)?.label != null) 1.toUByte() else 0.toUByte()
}

// --- tiny call helpers ----------------------------------------------------------------

private const val NOTIFICATION_PROCESS = 17

@OptIn(ExperimentalForeignApi::class)
internal fun ok(error: CPointer<GDExtensionCallError>?) {
    error?.pointed?.apply {
        this.error = GDEXTENSION_CALL_OK
        argument = -1
        expected = -1
    }
}

@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteInt(dest: GDExtensionUninitializedVariantPtr?, value: Long): Boolean {
    val ctor = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return false
    memScoped {
        val slot = alloc<LongVar>().also { it.value = value }
        ctor.invoke(dest, slot.ptr)
    }
    return true
}

@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteBool(dest: GDExtensionUninitializedVariantPtr?, value: Boolean): Boolean {
    val ctor = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_BOOL) ?: return false
    memScoped {
        val slot = alloc<UByteVar>().also { it.value = if (value) 1.toUByte() else 0.toUByte() }
        ctor.invoke(dest, slot.ptr)
    }
    return true
}

@OptIn(ExperimentalForeignApi::class)
private fun writeInt(dest: GDExtensionTypePtr?, value: Long) {
    dest?.reinterpret<LongVar>()?.pointed?.value = value
}
