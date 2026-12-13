package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * Registration helpers for GDExtension native classes.
 *
 * Field order and nullability come from `GDExtensionClassCreationInfo6`
 * (gdextension_interface.h:415-438) and `GDExtensionClassMethodInfo` (:475-502);
 * see docs/GDEXTENSION_ABI_4.8-BETA2.md.
 */
@OptIn(ExperimentalForeignApi::class)
internal class NativeClassHandle(
    val className: String,
    val nameRef: StringNameRef,
    val parentRef: StringNameRef,
) {
    /** Everything `registerNativeMethod` put on the native heap for this class, in registration order. */
    val methods = ArrayList<NativeMethodRegistration>()

    /** `class_userdata` handed to the engine when this class answers virtuals; a StableRef to the table. */
    var virtualTableUserdata: COpaquePointer? = null
}

/**
 * One engine virtual method (the underscore-prefixed name the engine looks up, e.g. `_get_name`)
 * and the C callback that implements it. All of them share the
 * `GDExtensionClassCallVirtual` signature (gdextension_interface.h:244), which is what makes a
 * single name-keyed table possible.
 */
internal class NativeVirtual(val name: String, val implementation: GDExtensionClassCallVirtual?)

/**
 * `GDExtensionClassGetVirtual2` (header :260). The engine caches the returned pointer per object, so
 * this runs once per (instance, virtual) — comparing names is cheap enough not to need the hash.
 */
@OptIn(ExperimentalForeignApi::class)
private fun nativeGetVirtual(
    classUserdata: COpaquePointer?,
    name: GDExtensionConstStringNamePtr?,
    methodHash: UInt,
): GDExtensionClassCallVirtual? {
    val table = classUserdata?.asStableRef<List<NativeVirtual>>()?.get() ?: return null
    for (entry in table) {
        if (stringNameEquals(name, cachedStringName(entry.name).address)) return entry.implementation
    }
    return null
}

/**
 * The engine copies registration info during `classdb_register_extension_class*`, so all of this
 * storage is ours to free once the class is unregistered. Nothing released here is reachable from
 * the engine afterwards.
 */
@OptIn(ExperimentalForeignApi::class)
internal class NativeMethodRegistration(
    val nameRef: StringNameRef,
    val scratchRef: StringNameRef,
    val resultRef: StringNameRef?,
    val argumentNames: List<StringNameRef>,
    val returnInfo: CPointer<GDExtensionPropertyInfo>,
    val argumentsInfo: CArrayPointer<GDExtensionPropertyInfo>?,
    val argumentsMetadata: CArrayPointer<GDExtensionClassMethodArgumentMetadataVar>?,
    val methodInfo: CPointer<GDExtensionClassMethodInfo>,
    val methodUserdata: COpaquePointer?,
)

@OptIn(ExperimentalForeignApi::class)
internal fun NativeMethodRegistration.release() {
    // Unregistering the owning class is what makes these unreachable from ClassDB; call_func
    // userdata points into `methodUserdata`, which the engine no longer holds after that.
    nameRef.release()
    scratchRef.release()
    resultRef?.release()
    argumentNames.forEach { it.release() }
    nativeHeap.free(returnInfo)
    argumentsInfo?.let { nativeHeap.free(it) }
    argumentsMetadata?.let { nativeHeap.free(it) }
    nativeHeap.free(methodInfo)
    methodUserdata?.let { nativeHeap.free(it) }
}

@OptIn(ExperimentalForeignApi::class)
private val registeredClasses = HashMap<String, NativeClassHandle>()

@OptIn(ExperimentalForeignApi::class)
internal fun nativeClassHandle(className: String): NativeClassHandle? = registeredClasses[className]

/**
 * `class_db.cpp:2057` warns for every extension class still registered at exit. Unregistering is
 * only legal once no instance is alive, which is why it runs at SCENE deinitialize.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun unregisterNativeClass(className: String) {
    val handle = registeredClasses.remove(className) ?: return
    Gd.unregisterExtensionClass?.invoke(Gd.library, handle.nameRef.address)
    handle.methods.forEach { it.release() }
    handle.methods.clear()
    handle.virtualTableUserdata?.let { it.asStableRef<List<NativeVirtual>>().dispose() }
    handle.virtualTableUserdata = null
    handle.nameRef.release()
    handle.parentRef.release()
}

/**
 * A property a native class exposes to the engine. Only used for properties the extension owns;
 * inherited engine properties never reach `set_func`/`get_func` unless we claim the name.
 */
@OptIn(ExperimentalForeignApi::class)
internal class ExportedProperty(
    val name: String,
    val type: GDExtensionVariantType,
    val nameRef: StringNameRef,
)

@OptIn(ExperimentalForeignApi::class)
internal fun registerNativeClass(
    className: String,
    parentClass: String,
    create: GDExtensionClassCreateInstance3,
    free: GDExtensionClassFreeInstance,
    recreate: GDExtensionClassRecreateInstance? = null,
    notification: GDExtensionClassNotification2? = null,
    setter: GDExtensionClassSet? = null,
    getter: GDExtensionClassGet? = null,
    propertyList: GDExtensionClassGetPropertyList? = null,
    freePropertyList: GDExtensionClassFreePropertyList2? = null,
    reference: GDExtensionClassReference? = null,
    unreference: GDExtensionClassUnreference? = null,
    virtuals: List<NativeVirtual> = emptyList(),
    runtime: Boolean = true,
): NativeClassHandle? {
    val register = Gd.registerExtensionClass6 ?: run {
        report("classdb_register_extension_class6 unavailable")
        return null
    }
    val handle = NativeClassHandle(className, makeStringName(className), makeStringName(parentClass))
    val creation = nativeHeap.alloc<GDExtensionClassCreationInfo6>()
    creation.is_virtual = 0u
    creation.is_abstract = 0u
    creation.is_exposed = 1u
    creation.is_runtime = if (runtime) 1u else 0u
    creation.icon_path = null
    creation.set_func = setter
    creation.get_func = getter
    creation.get_property_list_func = propertyList
    creation.free_property_list_func = freePropertyList
    creation.property_can_revert_func = null
    creation.property_get_revert_func = null
    creation.validate_property_func = null
    creation.notification_func = notification
    creation.to_string_func = null
    creation.reference_func = reference
    creation.unreference_func = unreference
    creation.create_instance_func = create
    creation.free_instance_func = free
    creation.recreate_instance_func = recreate
    creation.get_virtual_func = null
    creation.get_virtual_call_data_func = null
    creation.call_virtual_with_data_func = null
    creation.class_userdata = null
    // `class_userdata` is unused by every current create/free callback, so when a class does expose
    // virtuals it carries the StableRef to that class's virtual table instead.
    if (virtuals.isNotEmpty()) {
        val tableRef = StableRef.create(virtuals)
        creation.class_userdata = tableRef.asCPointer()
        creation.get_virtual_func = staticCFunction(::nativeGetVirtual)
        handle.virtualTableUserdata = tableRef.asCPointer()
    }
    register.invoke(Gd.library, handle.nameRef.address, handle.parentRef.address, creation.ptr)
    nativeHeap.free(creation)
    registeredClasses[className] = handle
    report("registered $className : $parentClass")
    return handle
}

/**
 * Binds one method. `arguments` are (name, type) pairs; `returnType` null means void.
 *
 * `PROPERTY_USAGE_DEFAULT` is 6 in 4.x (STORAGE 1<<1 | EDITOR 1<<2), not the 3.x value 9 —
 * core/object/property_info.h:91-124.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun registerNativeMethod(
    handle: NativeClassHandle,
    methodName: String,
    arguments: List<Pair<String, GDExtensionVariantType>> = emptyList(),
    returnType: GDExtensionVariantType? = null,
    call: GDExtensionClassMethodCall,
    ptrcall: GDExtensionClassMethodPtrCall? = null,
    methodUserdata: COpaquePointer? = null,
    isConst: Boolean = false,
): Boolean {
    val register = Gd.registerExtensionClassMethod ?: return false
    val empty = makeStringName("")
    val nameRef = makeStringName(methodName)
    val resultRef = makeStringName("result")

    val info = nativeHeap.alloc<GDExtensionPropertyInfo>()
    info.type = returnType ?: GDEXTENSION_VARIANT_TYPE_NIL
    info.name = if (returnType == null) empty.address else resultRef.address
    info.class_name = empty.address
    info.hint = PROPERTY_HINT_NONE
    info.hint_string = emptyString()
    info.usage = PROPERTY_USAGE_DEFAULT

    val argumentNames = ArrayList<StringNameRef>(arguments.size)
    val argumentArray = if (arguments.isEmpty()) {
        null
    } else {
        nativeHeap.allocArray<GDExtensionPropertyInfo>(arguments.size).also { array ->
            for (index in arguments.indices) {
                val (argumentName, argumentType) = arguments[index]
                val slot = array[index]
                val argumentRef = makeStringName(argumentName)
                argumentNames.add(argumentRef)
                slot.type = argumentType
                slot.name = argumentRef.address
                slot.class_name = empty.address
                slot.hint = PROPERTY_HINT_NONE
                slot.hint_string = emptyString()
                slot.usage = PROPERTY_USAGE_DEFAULT
            }
        }
    }

    val metadata = if (arguments.isEmpty()) {
        null
    } else {
        // The engine reads `arguments_metadata[i]` for every argument while copying the registration
        // (core/extension/gdextension.cpp:211-215) with no null check, so a method that takes
        // arguments cannot leave this unset — a null array segfaults `classdb_register_extension_class_method`.
        nativeHeap.allocArray<GDExtensionClassMethodArgumentMetadataVar>(arguments.size).also { array ->
            for (index in arguments.indices) array[index] = GDEXTENSION_METHOD_ARGUMENT_METADATA_NONE
        }
    }

    val method = nativeHeap.alloc<GDExtensionClassMethodInfo>()
    method.name = nameRef.address
    method.method_userdata = methodUserdata
    method.call_func = call
    method.ptrcall_func = ptrcall
    method.method_flags = if (isConst) GDEXTENSION_METHOD_FLAG_NORMAL or GDEXTENSION_METHOD_FLAG_CONST else GDEXTENSION_METHOD_FLAG_NORMAL
    method.has_return_value = if (returnType == null) 0u else 1u
    method.return_value_info = info.ptr
    method.return_value_metadata = GDEXTENSION_METHOD_ARGUMENT_METADATA_NONE
    method.argument_count = arguments.size.toUInt()
    method.arguments_info = argumentArray
    method.arguments_metadata = metadata
    method.default_argument_count = 0u
    method.default_arguments = null

    register.invoke(Gd.library, handle.nameRef.address, method.ptr)
    // `methodUserdata` ownership transfers here: it is freed with the rest of this registration.
    handle.methods.add(
        NativeMethodRegistration(
            nameRef = nameRef,
            scratchRef = empty,
            resultRef = resultRef,
            argumentNames = argumentNames,
            returnInfo = info.ptr,
            argumentsInfo = argumentArray,
            argumentsMetadata = metadata,
            methodInfo = method.ptr,
            methodUserdata = methodUserdata,
        )
    )
    return true
}

internal const val PROPERTY_USAGE_DEFAULT: UInt = 6u
internal const val PROPERTY_HINT_NONE: UInt = 0u

/**
 * `MethodInfo::METHOD_FLAGS_DEFAULT = METHOD_FLAG_NORMAL` — core/object/method_info.h:45, and
 * `GDEXTENSION_METHOD_FLAG_NORMAL = 1` (gdextension_interface.h:444). The header has no `*_FLAGS_DEFAULT`
 * name, so the C++ value is restated here for the script method/signal lists.
 */
internal const val METHOD_FLAGS_DEFAULT: Long = 1L

/**
 * `METHOD_FLAG_VARARG = 16` — core/object/method_info.h:41, the same value as
 * `GDEXTENSION_METHOD_FLAG_VARARG = 16` (gdextension_interface.h:448), which
 * `MethodInfo(const GDExtensionMethodInfo &)` copies into the engine's own `flags` unchanged
 * (core/object/method_info.h:80).
 *
 * It is the only channel a script instance has for saying "this method takes more arguments than its list
 * declares": GDScript sets exactly this bit and leaves the rest parameter out of `method_info.arguments`
 * (modules/gdscript/gdscript_compiler.cpp:2361-2376), and two engine consumers then bound a call by an unbounded
 * maximum instead of by the width — the analyzer at modules/gdscript/gdscript_analyzer.cpp:1924 and the
 * Connections dialog at editor/scene/connections_dialog.cpp:341.
 */
internal const val METHOD_FLAG_VARARG: Long = 16L

/** `PROPERTY_USAGE_STORAGE = 1 << 1` / `EDITOR = 1 << 2` — core/object/property_info.h:92-124. */
internal const val PROPERTY_USAGE_STORAGE: UInt = 2u
internal const val PROPERTY_USAGE_EDITOR: UInt = 4u

/** `PropertyHint::PROPERTY_HINT_RANGE` — property_info.h:39-41, the second member of the enum. */
internal const val PROPERTY_HINT_RANGE: UInt = 1u

/** `PROPERTY_HINT_ENUM` — the third member; `hint_string` is "A:0,B:1", the Inspector's drop-down (P5-14). */
internal const val PROPERTY_HINT_ENUM: UInt = 2u

/** `PROPERTY_HINT_TOOL_BUTTON` (39 in the pinned dump): a CALLABLE drawn as an Inspector button (P5-36). */
internal const val PROPERTY_HINT_TOOL_BUTTON: UInt = 39u

/**
 * The three hints an object or container export needs, restated from the same enum
 * ([core/object/property_info.h:41-76](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.h#L41)).
 *
 * They are not decoration. `SceneState::pack` turns a node reference into a `NodePath` only for
 * `type == OBJECT && hint == PROPERTY_HINT_NODE_TYPE`, and turns a *container element* reference into a path only
 * when `hint == PROPERTY_HINT_TYPE_STRING` names an OBJECT element
 * ([scene/resources/packed_scene.cpp:640-720](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L640)),
 * so a wrong hint saves an object pointer into a `.tscn` instead of a path, and the value then loads back as null.
 * The numbers were read off the engine rather than counted out of the enum: the thirteen GDScript twin `@export`s in
 * `test-project/scene/export_probe.gd` are compared to this table's own output on every run (a `Node2D` export is 34,
 * a `Resource` export 17, `Array[Node2D]` 23 with hint_string `24/34:Node2D`), so a hint that drifts fails the probe.
 */
internal const val PROPERTY_HINT_RESOURCE_TYPE: UInt = 17u
internal const val PROPERTY_HINT_TYPE_STRING: UInt = 23u
internal const val PROPERTY_HINT_DICTIONARY_TYPE: UInt = 38u
internal const val PROPERTY_HINT_NODE_TYPE: UInt = 34u

/**
 * `PROPERTY_USAGE_SCRIPT_VARIABLE = 1 << 12` — property_info.h:105.
 *
 * GDScript marks every `@export var` with it on top of `PROPERTY_USAGE_DEFAULT` (the measured `usage=4102`), and
 * `ScriptInstanceExtension`'s property list goes through `Script::get_script_property_list`, so an exported script
 * property that omits the bit advertises a shape GDScript's own properties do not have.
 */
internal const val PROPERTY_USAGE_SCRIPT_VARIABLE: UInt = 4096u

/**
 * Matrix 1.12 (P5-99) — `PROPERTY_USAGE_CLASS_IS_ENUM` = 1 << 16 (core/object/property_info.h:109): GDScript sets it,
 * with `class_name = "Owner.Enum"`, on every enum-typed export, parameter and return, and its analyzer turns that pair
 * back into an enum type (gdscript_analyzer.cpp:5937-5946).
 */
internal const val PROPERTY_USAGE_CLASS_IS_ENUM: UInt = 65536u

// core/object/property_info.h: a flagged engine enum publishes this bit instead of CLASS_IS_ENUM.
internal const val PROPERTY_USAGE_CLASS_IS_BITFIELD: UInt = 512u

// core/object/property_info.h: distinguishes a Variant declaration from void in a NIL-typed signature.
internal const val PROPERTY_USAGE_NIL_IS_VARIANT: UInt = 131072u

/** Matrix 2.4 — `PROPERTY_USAGE_CATEGORY` = 1 << 7 (core/object/property_info.h:100): an Inspector section header, not a property. */
internal const val PROPERTY_USAGE_CATEGORY: UInt = 128u
