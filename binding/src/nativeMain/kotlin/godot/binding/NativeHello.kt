package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * The first bound class: `NativeHello`, extending Godot `Object`, exposing one method `hello()`.
 *
 * Constants are read from Godot 4.8-beta2 sources, not assumed:
 *  - `NOTIFICATION_POSTINITIALIZE = 0` — core/object/object.h:663
 *  - `Object.notification` hash `4023243586` — extension_api.json
 *  - `PROPERTY_USAGE_DEFAULT = STORAGE(1<<1) | EDITOR(1<<2) = 6` — core/object/property_info.h:93-124
 *  - `PROPERTY_HINT_NONE = 0` — core/object/property_info.h:41
 *
 * Every callback handed to the engine is a top-level function, because `staticCFunction` rejects
 * bound (this-capturing) references.
 */
@OptIn(ExperimentalForeignApi::class)
internal object NativeHello {
    const val CLASS_NAME: String = "NativeHello"
    const val PARENT_NAME: String = "Object"
    const val HELLO: String = "Hello from Kotlin/Native"

    var className: StringNameRef? = null
    var parentName: StringNameRef? = null
    var notificationClass: StringNameRef? = null
    var notificationMethod: StringNameRef? = null
    var registered = false

    fun register() {
        if (registered) return
        val classRef = makeStringName(CLASS_NAME)
        val parentRef = makeStringName(PARENT_NAME)
        className = classRef
        parentName = parentRef

        val creation = nativeHeap.alloc<GDExtensionClassCreationInfo6>()
        creation.is_virtual = 0u
        creation.is_abstract = 0u
        creation.is_exposed = 1u
        creation.is_runtime = 1u
        creation.icon_path = null
        creation.set_func = null
        creation.get_func = null
        creation.get_property_list_func = null
        creation.free_property_list_func = null
        creation.property_can_revert_func = null
        creation.property_get_revert_func = null
        creation.validate_property_func = null
        creation.notification_func = null
        creation.to_string_func = null
        creation.reference_func = null
        creation.unreference_func = null
        creation.create_instance_func = staticCFunction(::gdNativeHelloCreateInstance)
        creation.free_instance_func = staticCFunction(::gdNativeHelloFreeInstance)
        creation.recreate_instance_func = staticCFunction(::gdNativeHelloRecreateInstance)
        creation.get_virtual_func = null
        creation.get_virtual_call_data_func = null
        creation.call_virtual_with_data_func = null
        creation.class_userdata = null

        val register = Gd.registerExtensionClass6
        if (register == null) {
            report("classdb_register_extension_class6 unavailable")
            return
        }
        register.invoke(Gd.library, classRef.address, parentRef.address, creation.ptr)

        registerHelloMethod(classRef)
        // NativeHello is never unregistered, so it is a safe carrier for the reload probe.
        val helloHandle = NativeClassHandle(CLASS_NAME, classRef, parentRef)
        registerNativeMethod(
            helloHandle,
            "phase1b_unregister",
            returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
            call = staticCFunction(::gdPhase1bUnregisterCall),
            ptrcall = staticCFunction(::gdPhase1bUnregisterPtrCall),
        )
        registerNativeMethod(
            helloHandle,
            "phase1b_register",
            returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
            call = staticCFunction(::gdPhase1bRegisterCall),
            ptrcall = staticCFunction(::gdPhase1bRegisterPtrCall),
        )
        registered = true
        report("registered $CLASS_NAME")
    }

    private fun registerHelloMethod(classRef: StringNameRef) {
        val methodRef = makeStringName("hello")
        val emptyRef = makeStringName("")
        val resultRef = makeStringName("result")

        val returnType = nativeHeap.alloc<GDExtensionPropertyInfo>()
        returnType.type = GDEXTENSION_VARIANT_TYPE_STRING
        returnType.name = resultRef.address
        returnType.class_name = emptyRef.address
        returnType.hint = PROPERTY_HINT_NONE
        returnType.hint_string = emptyString()
        returnType.usage = PROPERTY_USAGE_DEFAULT

        val method = nativeHeap.alloc<GDExtensionClassMethodInfo>()
        method.name = methodRef.address
        method.method_userdata = null
        method.call_func = staticCFunction(::gdNativeHelloCall)
        method.ptrcall_func = staticCFunction(::gdNativeHelloPtrCall)
        method.method_flags = GDEXTENSION_METHOD_FLAG_NORMAL or GDEXTENSION_METHOD_FLAG_CONST
        method.has_return_value = 1u
        method.return_value_info = returnType.ptr
        method.return_value_metadata = GDEXTENSION_METHOD_ARGUMENT_METADATA_NONE
        method.argument_count = 0u
        method.arguments_info = null
        method.arguments_metadata = null
        method.default_argument_count = 0u
        method.default_arguments = null

        val registerMethod = Gd.registerExtensionClassMethod
        if (registerMethod == null) {
            report("classdb_register_extension_class_method unavailable")
            return
        }
        registerMethod.invoke(Gd.library, classRef.address, method.ptr)
    }

    fun unregister() {
        if (!registered) return
        Gd.unregisterExtensionClass?.invoke(Gd.library, className?.address)
        registered = false
    }
}

/** Per-instance Kotlin state; empty in Phase 1 but exercised by the real create/free path. */
internal class HelloInstance

// --- instance callbacks ---------------------------------------------------------------

/**
 * `GDExtensionClassCreateInstance3`. The engine casts the result to `Object*`
 * (core/object/class_db.cpp:532-552), so this must build the parent Godot object and attach our
 * instance — it must not return the Kotlin handle.
 */
@OptIn(ExperimentalForeignApi::class)
private fun gdNativeHelloCreateInstance(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    val construct = Gd.constructObject3 ?: return null
    val parentRef = NativeHello.parentName ?: return null
    val classRef = NativeHello.className ?: return null
    val objectPtr = construct.invoke(parentRef.address) ?: return null

    val handle = StableRef.create(HelloInstance()).asCPointer()
    val setInstance = Gd.objectSetInstance
    if (setInstance == null) {
        handle.asStableRef<HelloInstance>().dispose()
        Gd.objectDestroy?.invoke(objectPtr)
        return null
    }
    setInstance.invoke(objectPtr, classRef.address, handle)
    if (notifyPostinitialize != 0.toUByte()) postInitialize(objectPtr)
    return objectPtr
}

@OptIn(ExperimentalForeignApi::class)
private fun gdNativeHelloFreeInstance(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    instance.asStableRef<HelloInstance>().dispose()
}

@OptIn(ExperimentalForeignApi::class)
private fun gdNativeHelloRecreateInstance(
    userdata: COpaquePointer?,
    objectPtr: GDExtensionObjectPtr?,
): GDExtensionClassInstancePtr? = StableRef.create(HelloInstance()).asCPointer()

/**
 * `classdb_construct_object3` deliberately skips postinitialization and no proc sends it, so the
 * extension invokes the exposed `Object.notification` method itself.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun postInitialize(objectPtr: GDExtensionObjectPtr?) {
    val classRef = NativeHello.notificationClass
        ?: makeStringName(NativeHello.PARENT_NAME).also { NativeHello.notificationClass = it }
    val methodRef = NativeHello.notificationMethod
        ?: makeStringName("notification").also { NativeHello.notificationMethod = it }
    val methodBind = Gd.getMethodBind?.invoke(classRef.address, methodRef.address, NOTIFICATION_HASH) ?: return
    memScoped {
        // `Object.notification(what: int /*int32*/, reversed: bool)`: `PtrToArg<int32_t>::EncodeT` is
        // **int64_t** (core/variant/method_ptrcall.h:156) and the engine reinterprets the slot as
        // `const int64_t*`, so a 4-byte IntVar makes it read past the allocation. `reversed` is a
        // real `bool`, whose EncodeT is uint8_t — that one stays a UByteVar.
        val what = alloc<LongVar>().apply { value = NOTIFICATION_POSTINITIALIZE.toLong() }
        val reversed = alloc<UByteVar>().apply { value = 0u }
        val args = allocArray<GDExtensionConstTypePtrVar>(2)
        args[0] = what.ptr
        args[1] = reversed.ptr
        Gd.methodBindPtrcall?.invoke(methodBind, objectPtr, args, null)
    }
}

// --- method callbacks -----------------------------------------------------------------

/** Variant-based call — the path GDScript and `Object::call` use. */
@OptIn(ExperimentalForeignApi::class)
private fun gdNativeHelloCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    fun setError(code: GDExtensionCallErrorType, argument: Int = -1, expected: Int = -1) {
        if (rError == null) return
        rError.pointed.error = code
        rError.pointed.argument = argument
        rError.pointed.expected = expected
    }
    setError(GDEXTENSION_CALL_OK)
    if (instance == null) {
        setError(GDEXTENSION_CALL_ERROR_INSTANCE_IS_NULL)
        return
    }
    if (argumentCount != 0L) {
        setError(GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS, 0, 0)
        return
    }
    if (!variantWriteString(rReturn, NativeHello.HELLO)) {
        setError(GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT, 0, 0)
    }
}

/**
 * Type-based call — `rReturn` is the method-bind return slot for a `String`-typed method. The engine
 * default-constructs the declared return type before invoking us (`VariantInternal::initialize` at
 * core/extension/gdextension.cpp:133), so this is an empty live `String`, and [stringConstructInPlace] over it
 * is the intended write. Slot-flavour audit item: `docs/M2_SCRIPT_LANGUAGE_ABI.md` §6.
 */
@OptIn(ExperimentalForeignApi::class)
private fun gdNativeHelloPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, NativeHello.HELLO)
}

private const val NOTIFICATION_POSTINITIALIZE: Int = 0
private const val NOTIFICATION_HASH: GDExtensionInt = 4023243586L

@OptIn(ExperimentalForeignApi::class)
private fun writeBool(dest: GDExtensionTypePtr?, value: Boolean) {
    dest?.reinterpret<UByteVar>()?.pointed?.value = if (value) 1.toUByte() else 0.toUByte()
}

@OptIn(ExperimentalForeignApi::class)
private fun gdPhase1bUnregisterCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    Phase1B.unregisterForSelfTest()
    variantWriteBool(rReturn, true)
}

@OptIn(ExperimentalForeignApi::class)
private fun gdPhase1bUnregisterPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    Phase1B.unregisterForSelfTest()
    writeBool(rReturn, true)
}

@OptIn(ExperimentalForeignApi::class)
private fun gdPhase1bRegisterCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteBool(rReturn, Phase1B.registerForSelfTest())
}

@OptIn(ExperimentalForeignApi::class)
private fun gdPhase1bRegisterPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeBool(rReturn, Phase1B.registerForSelfTest())
}
