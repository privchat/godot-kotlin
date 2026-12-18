package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * Loading of Godot's GDExtension interface functions.
 *
 * Every proc name and signature comes from `gdextension_interface.h` (Godot 4.8-stable, MIT);
 * see docs/GDEXTENSION_ABI_4.8-BETA2.md for line references (enumerated against the 4.8-beta2 header).
 */
@OptIn(ExperimentalForeignApi::class)
internal object Gd {
    private var resolver: GDExtensionInterfaceGetProcAddress? = null

    /** The token identifying this library; also `p_token` for instance bindings. */
    var library: GDExtensionClassLibraryPtr? = null
        private set

    /** The typed engine comparator is read by script callbacks, including worker threads. */
    @kotlin.concurrent.Volatile
    var stringNameEqualEvaluator: GDExtensionPtrOperatorEvaluator? = null
        private set

    fun boot(getProcAddress: GDExtensionInterfaceGetProcAddress?, library: GDExtensionClassLibraryPtr) {
        resolver = getProcAddress
        this.library = library
        val operator = proc<GDExtensionInterfaceVariantGetPtrOperatorEvaluator>("variant_get_ptr_operator_evaluator")
        stringNameEqualEvaluator = operator?.invoke(
            GDEXTENSION_VARIANT_OP_EQUAL,
            GDEXTENSION_VARIANT_TYPE_STRING_NAME,
            GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        )
    }

    fun raw(name: String): COpaquePointer? {
        val resolve = resolver ?: return null
        return memScoped { resolve.invoke(name.cstr.getPointer(memScope)) }
    }

    @Suppress("UNCHECKED_CAST")
    private fun <F> proc(name: String): F? = raw(name) as F?

    // --- class & method registration ---
    val registerExtensionClass6: GDExtensionInterfaceClassdbRegisterExtensionClass6?
        get() = proc("classdb_register_extension_class6")
    val registerExtensionClassMethod: GDExtensionInterfaceClassdbRegisterExtensionClassMethod?
        get() = proc("classdb_register_extension_class_method")
    val unregisterExtensionClass: GDExtensionInterfaceClassdbUnregisterExtensionClass?
        get() = proc("classdb_unregister_extension_class")

    // --- objects ---
    val constructObject3: GDExtensionInterfaceClassdbConstructObject3?
        get() = proc("classdb_construct_object3")
    val objectSetInstance: GDExtensionInterfaceObjectSetInstance?
        get() = proc("object_set_instance")
    val objectDestroy: GDExtensionInterfaceObjectDestroy?
        get() = proc("object_destroy")
    val objectGetId: GDExtensionInterfaceObjectGetInstanceId?
        get() = proc("object_get_instance_id")
    val objectFromId: GDExtensionInterfaceObjectGetInstanceFromId?
        get() = proc("object_get_instance_from_id")
    val classTag: GDExtensionInterfaceClassdbGetClassTag?
        get() = proc("classdb_get_class_tag")
    val objectCast: GDExtensionInterfaceObjectCastTo?
        get() = proc("object_cast_to")
    val getMethodBind: GDExtensionInterfaceClassdbGetMethodBind?
        get() = proc("classdb_get_method_bind")
    val methodBindPtrcall: GDExtensionInterfaceObjectMethodBindPtrcall?
        get() = proc("object_method_bind_ptrcall")
    val methodBindCall: GDExtensionInterfaceObjectMethodBindCall?
        get() = proc("object_method_bind_call")
    val globalGetSingleton: GDExtensionInterfaceGlobalGetSingleton?
        get() = proc("global_get_singleton")

    // --- custom callables (gdextension_interface.h:2794-2805) ---
    /**
     * Builds a `Callable` the engine can call back into. "Provided struct can be safely freed once the function
     * returns", so the info is a stack temporary and the *destination slot* becomes the extension's own owned
     * reference to the callable.
     */
    val callableCustomCreate2: GDExtensionInterfaceCallableCustomCreate2?
        get() = proc("callable_custom_create2")

    /**
     * The engine's own answer for the size of a native struct (`"CaretInfo"`, `"ObjectID"`, …). `Variant` and
     * `Callable` are not registered here, but a struct holding two `Rect2`s is, and its size flips with
     * `real_t`: `Variant` is 24 bytes when `real_t` is float and 40 when it is double
     * ([core/variant/variant.h:163-167](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L163)),
     * which is what decides how large a Variant slot has to be.
     */
    val nativeStructSize: GDExtensionInterfaceGetNativeStructSize?
        get() = proc("get_native_struct_size")

    // --- script instances (gdextension_interface.h:2722 / :2681) ---
    /** Builds the engine-side `ScriptInstanceExtension` wrapper around our callback table. */
    val scriptInstanceCreate3: GDExtensionInterfaceScriptInstanceCreate3?
        get() = proc("script_instance_create3")
    val objectGetScriptInstance: GDExtensionInterfaceObjectGetScriptInstance?
        get() = proc("object_get_script_instance")
    val placeholderCreate: GDExtensionInterfacePlaceholderScriptInstanceCreate?
        get() = proc("placeholder_script_instance_create")
    val placeholderUpdate: GDExtensionInterfacePlaceholderScriptInstanceUpdate?
        get() = proc("placeholder_script_instance_update")

    /** Fills a `Ref<T>` return slot. */
    val refSetObject: GDExtensionInterfaceRefSetObject?
        get() = proc("ref_set_object")

    /**
     * Reads the object out of a `Ref<T>` slot (:2670). Spike 3 uses it on the engine-owned `Ref<Script>`
     * return slot of `_get_base_script`, both before and after the write.
     */
    val refGetObject: GDExtensionInterfaceRefGetObject?
        get() = proc("ref_get_object")

    // --- Variant / String marshalling (4.8 has no `variant_new_string` and no `string_del`) ---
    val variantFromTypeConstructor: GDExtensionInterfaceGetVariantFromTypeConstructor?
        get() = proc("get_variant_from_type_constructor")
    val variantToTypeConstructor: GDExtensionInterfaceGetVariantToTypeConstructor?
        get() = proc("get_variant_to_type_constructor")
    val variantGetPtrInternalGetter: GDExtensionInterfaceVariantGetPtrInternalGetter?
        get() = proc("variant_get_ptr_internal_getter")
    val packedByteArrayIndex: GDExtensionInterfacePackedByteArrayOperatorIndex?
        get() = proc("packed_byte_array_operator_index")
    val packedByteArrayIndexConst: GDExtensionInterfacePackedByteArrayOperatorIndexConst?
        get() = proc("packed_byte_array_operator_index_const")
    val variantGetPtrDestructor: GDExtensionInterfaceVariantGetPtrDestructor?
        get() = proc("variant_get_ptr_destructor")
    /** P5-138 — `_err_print_error(…, ERR_HANDLER_WARNING)`; with `editor_notify` the editor shows it as a toast. */
    val printWarning: GDExtensionInterfacePrintWarning?
        get() = proc("print_warning")
    /** Matrix 5.7 — `_err_print_error(…, ERR_HANDLER_SCRIPT)`: a script error with a source file and line. */
    val printScriptError: GDExtensionInterfacePrintScriptError?
        get() = proc("print_script_error")
    /** Matrix 1.13 — a builtin type's pointer constructor (`Signal(Object, StringName)` is constructor 2). */
    val variantGetPtrConstructor: GDExtensionInterfaceVariantGetPtrConstructor?
        get() = proc("variant_get_ptr_constructor")
    val variantNewCopy: GDExtensionInterfaceVariantNewCopy?
        get() = proc("variant_new_copy")
    /**
     * Placement-constructs a NIL Variant in an *uninitialised* slot (:1003-1010; the engine side is
     * `memnew_placement(..., Variant)` at core/extension/gdextension_interface.cpp:320-322).
     *
     * Every error path in this binding writes NIL here, so that each branch states the value it returns.
     * That is explicitness, not a crash fix: `ScriptInstanceExtension::callp` declares `Variant ret;`
     * (core/object/script_language_extension.h:950) and `Variant`'s member has the default initializer
     * `Type type = NIL;` (core/variant/variant.h:168), which the empty-bodied `Variant() {}` still runs — the
     * slot is a **live NIL Variant**, so "write nothing" already returns NIL. What this proc must never be used
     * for is a slot that may still hold a value: it placement-constructs, and over a non-NIL Variant that leaks
     * the old payload (4.8-beta2 exports no `variant_assign`).
     */
    val variantNewNil: GDExtensionInterfaceVariantNewNil?
        get() = proc("variant_new_nil")
    val variantDestroy: GDExtensionInterfaceVariantDestroy?
        get() = proc("variant_destroy")
    val variantGetType: GDExtensionInterfaceVariantGetType?
        get() = proc("variant_get_type")
    /**
     * Calls a method on whatever a Variant holds, with a **live** `p_self` and an *uninitialised* return slot
     * that receives a constructed Variant (:1037; engine side is
     * `memnew_placement(r_return, Variant)` + `self->callp(...)`,
     * [core/extension/gdextension_interface.cpp:329-343](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L329)).
     *
     * This is the only way to *grow* a container in 4.8: `array_operator_index` answers null for
     * `p_index >= size()`
     * ([gdextension_interface.cpp:1281-1287](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1281)),
     * there is no `array_append`/`array_size`/`array_new` proc, and `array_set_typed` sets the element *type*,
     * not elements. So appending is `variant_call(array, "append", …)`.
     */
    val variantCall: GDExtensionInterfaceVariantCall?
        get() = proc("variant_call")
    /**
     * Constructs a Variant of `p_type` in an uninitialised slot from **Variant** arguments
     * (:1533, engine side `memnew_placement(r_base, Variant); Variant::construct(...)` at
     * [core/extension/gdextension_interface.cpp:837-849](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L837)).
     * With `p_argument_count = 0` the engine picks the first zero-argument constructor and never touches
     * `p_args` ([core/variant/variant_construct.cpp:264-289](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.cpp#L264)),
     * which is how an empty `Array`/`Dictionary` Variant is made.
     *
     * Not to be confused with `variant_get_ptr_constructor`, whose `p_base` is the *raw payload* —
     * `PtrConstruct<Dictionary>::construct` is `memnew_placement(p_ptr, Dictionary(p_value))`
     * ([core/variant/variant_construct.h:41-47](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.h#L41)),
     * i.e. it does not write the Variant's type field at all.
     */
    val variantConstruct: GDExtensionInterfaceVariantConstruct?
        get() = proc("variant_construct")
    /**
     * `self[key] = value` for a container Variant (:1115). For a Dictionary this **inserts** a missing key
     * (`Dictionary::set_keyed` → `operator[]`), which is what makes a Dictionary growable from an extension.
     */
    val variantSetKeyed: GDExtensionInterfaceVariantSetKeyed?
        get() = proc("variant_set_keyed")
    /**
     * `self[index]` for a container Variant (:1171). Engine side
     * `memnew_placement(r_ret, Variant(self->get_indexed(p_index, valid, oob)))`
     * ([core/extension/gdextension_interface.cpp:440-448](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L440)),
     * and `Variant::get_indexed` **always returns a constructed Variant** — NIL on out-of-range
     * ([core/variant/variant_setget.cpp:1160-1175](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L1160)) —
     * so the caller must destroy `r_ret` on every call, including the one that ends a walk.
     *
     * `r_oob` is what makes bounded iteration possible without a size proc: 4.8 exports none for `Array`
     * (`array_operator_index` answers null past the end and cannot grow
     * [core/extension/gdextension_interface.cpp:1281-1287](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1281)).
     * For a type with no indexed getter at all the engine sets `valid=false, oob=false`
     * ([same file:1171-1174](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L1171)), which is why a walk stops on either flag.
     */
    val variantGetIndexed: GDExtensionInterfaceVariantGetIndexed?
        get() = proc("variant_get_indexed")
    /**
     * `self[key]` for a container Variant (:1158). Engine side
     * `memnew_placement(r_ret, Variant(self->get_keyed(*key, valid)))`
     * ([core/extension/gdextension_interface.cpp:431-438](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L431)):
     * again a *constructed* Variant every time (NIL for a missing key), so the slot needs destroying, and
     * `r_valid` is the only way to tell "the value is nil" from "the key is absent".
     */
    val variantGetKeyed: GDExtensionInterfaceVariantGetKeyed?
        get() = proc("variant_get_keyed")
    /**
     * The instance id of an OBJECT Variant, **without touching the object** (:1363; engine side
     * `if (self->get_type() == Variant::OBJECT) return self->operator ObjectID()`
     * [core/extension/gdextension_interface.cpp:537-543](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L537),
     * and `Variant::operator ObjectID()` is `return _get_obj().id`
     * ([core/variant/variant.cpp:1549-1557](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1549)) —
     * it reads the 8-byte id out of `ObjData`, never the pointer next to it.
     *
     * This is why the object read uses it and `variant_get_ptr_from_type_constructor(OBJECT)` does not: nothing
     * in 4.8-beta2 clears `ObjData::obj` when the object dies. `Object` keeps no list of the Variants that point
     * at it (`grep -rn InstanceVariant core/object/` is empty), and `Variant::_clear_internal`'s OBJECT branch
     * only mirrors `ObjData::unref` — it drops the *reference a Variant held*, and never touches a pointer an
     * already-destroyed object left behind
     * ([core/variant/variant.cpp:1395,1445-1451](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1395)).
     * So `Variant::operator Object *()` — the pointer form — hands back a dangling address for an object freed
     * while its Variant survived, and asking that pointer for *its* id dereferences it. The header documents this
     * proc's answer as valid "even if the object is no longer valid", which makes liveness a lookup
     * (`object_get_instance_by_id`) rather than a dereference. A non-OBJECT Variant answers 0, and 0 is not an id
     * `ObjectDB` can hand out.
     */
    val variantGetObjectInstanceId: GDExtensionInterfaceVariantGetObjectInstanceId?
        get() = proc("variant_get_object_instance_id")
    /**
     * Copies one Variant into an **uninitialised** slot:
     * `memnew_placement(r_ret, Variant(self->duplicate(p_deep)))`
     * ([core/extension/gdextension_interface.cpp:503-506](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L503)).
     *
     * This is how a container answer reaches the engine's return slot. The slot a script call gets is a live
     * NIL Variant (see `variantNewNil`), so placement-constructing over it is the same contract the scalar
     * writers already use, and `duplicate` is the one proc that takes a whole Variant — including its ARRAY or
     * DICTIONARY payload — rather than a raw value of one type.
     */
    val variantDuplicate: GDExtensionInterfaceVariantDuplicate?
        get() = proc("variant_duplicate")
    val variantEvaluate: GDExtensionInterfaceVariantEvaluate?
        get() = proc("variant_evaluate")
    val variantBooleanize: GDExtensionInterfaceVariantBooleanize?
        get() = proc("variant_booleanize")
    /**
     * Renders any Variant into a `String` slot (:1309). This is 4.8's text exit for values the extension
     * cannot otherwise read — there is no `string_name_to_string` proc — which is how
     * `stringNameText` names the methods the engine asked our instances for.
     */
    val variantStringify: GDExtensionInterfaceVariantStringify?
        get() = proc("variant_stringify")
    val stringNewUtf8AndLen2: GDExtensionInterfaceStringNewWithUtf8CharsAndLen2?
        get() = proc("string_new_with_utf8_chars_and_len2")
    /**
     * The only String *reader* in 4.8 (:1809). Passing a NULL buffer asks for the length, which is how
     * `stringFromSlot` sizes its scratch buffer; the return value is bytes, not characters, and never
     * includes a terminator.
     */
    val stringToUtf8Chars: GDExtensionInterfaceStringToUtf8Chars?
        get() = proc("string_to_utf8_chars")
    val stringNameNewUtf8: GDExtensionInterfaceStringNameNewWithUtf8Chars?
        get() = proc("string_name_new_with_utf8_chars")
    val getGodotVersion2: GDExtensionInterfaceGetGodotVersion2?
        get() = proc("get_godot_version2")
}
