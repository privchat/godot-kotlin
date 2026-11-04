# GDExtension ABI — extracted from the official Godot 4.8-beta2 header

Source of truth: [`gdextension_interface.h`](file:///Users/brian/projects/MMORPG/godot-api/4.8-beta2/gdextension_interface.h)
SHA256 `c312ed1dfe6bba973018f0937b38220069467c000ee2aa3f23c34997b56f299a` (MIT-licensed Godot engine file).
Working copy pinned for cinterop: [`binding/src/nativeInterop/cinterop/gdextension_interface.h`](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeInterop/cinterop/gdextension_interface.h) — same hash, verified with `shasum -a 256`.

Every declaration below is quoted with its line number in that file. Nothing here is derived from any
third-party binding implementation.

## 1. Entry point

`gdextension_interface.h:752`

```c
typedef GDExtensionBool (*GDExtensionInitializationFunction)(
    GDExtensionInterfaceGetProcAddress p_get_proc_address,
    GDExtensionClassLibraryPtr p_library,
    GDExtensionInitialization *r_initialization);
```

The function's name must match `entry_symbol` in the `.gdextension` manifest. Header comment at
`:720-724` gives `my_extension_init` as the canonical example.

`gdextension_interface.h:749`

```c
typedef GDExtensionInterfaceFunctionPtr (*GDExtensionInterfaceGetProcAddress)(const char *p_function_name);
```

`GDExtensionInterfaceFunctionPtr` is `void (*)()` (`:748`).

## 2. Initialization record

`gdextension_interface.h:699-715`

```c
typedef enum {
    GDEXTENSION_INITIALIZATION_CORE = 0,
    GDEXTENSION_INITIALIZATION_SERVERS = 1,
    GDEXTENSION_INITIALIZATION_SCENE = 2,
    GDEXTENSION_INITIALIZATION_EDITOR = 3,
    GDEXTENSION_MAX_INITIALIZATION_LEVEL = 4,
} GDExtensionInitializationLevel;

typedef void (*GDExtensionInitializeCallback)(void *p_userdata, GDExtensionInitializationLevel p_level);
typedef void (*GDExtensionDeinitializeCallback)(void *p_userdata, GDExtensionInitializationLevel p_level);

typedef struct {
    GDExtensionInitializationLevel minimum_initialization_level;
    void *userdata;
    GDExtensionInitializeCallback initialize;
    GDExtensionDeinitializeCallback deinitialize;
} GDExtensionInitialization;
```

`initialize`/`deinitialize` are called once per level from `minimum_initialization_level` upward, so the
class-registration work belongs in the `SCENE` (or `EDITOR`) level callback, not in the entry point.

## 3. Class registration

Current creation-info struct is version 6; `:401` documents that `GDExtensionClassCreationInfo5` is only a
typedef alias of `...4` and that everything up to 5 is deprecated.

`gdextension_interface.h:415-438`

```c
typedef struct {
    GDExtensionBool is_virtual;
    GDExtensionBool is_abstract;
    GDExtensionBool is_exposed;
    GDExtensionBool is_runtime;
    GDExtensionConstStringPtr icon_path;
    GDExtensionClassSet set_func;
    GDExtensionClassGet get_func;
    GDExtensionClassGetPropertyList get_property_list_func;
    GDExtensionClassFreePropertyList2 free_property_list_func;
    GDExtensionClassPropertyCanRevert property_can_revert_func;
    GDExtensionClassPropertyGetRevert property_get_revert_func;
    GDExtensionClassValidateProperty validate_property_func;
    GDExtensionClassNotification2 notification_func;
    GDExtensionClassToString to_string_func;
    GDExtensionClassReference reference_func;
    GDExtensionClassUnreference unreference_func;
    GDExtensionClassCreateInstance3 create_instance_func;  /* required unless abstract/virtual */
    GDExtensionClassFreeInstance free_instance_func;       /* mandatory */
    GDExtensionClassRecreateInstance recreate_instance_func;
    GDExtensionClassGetVirtual2 get_virtual_func;
    GDExtensionClassGetVirtualCallData2 get_virtual_call_data_func;
    GDExtensionClassCallVirtualWithData call_virtual_with_data_func;
    void *class_userdata;
} GDExtensionClassCreationInfo6;
```

Note the field order differs from the older structs (`recreate_instance_func` moved before the virtual
lookups, `get_rid_func` was dropped in 4/5/6). Field order is the ABI — it cannot be guessed.

`gdextension_interface.h:2988-2990`

```c
typedef void (*GDExtensionInterfaceClassdbRegisterExtensionClass6)(
    GDExtensionClassLibraryPtr p_library,
    GDExtensionConstStringNamePtr p_class_name,
    GDExtensionConstStringNamePtr p_parent_class_name,
    const GDExtensionClassCreationInfo6 *p_extension_funcs);
```
Proc name: `classdb_register_extension_class6`.

### Instance callbacks

```c
/* :255 */ typedef GDExtensionObjectPtr (*GDExtensionClassCreateInstance3)(void *p_class_userdata, GDExtensionBool p_notify_postinitialize);
/* :259 */ typedef void (*GDExtensionClassFreeInstance)(void *p_class_userdata, GDExtensionClassInstancePtr p_instance);
/* :260 */ typedef GDExtensionClassInstancePtr (*GDExtensionClassRecreateInstance)(void *p_class_userdata, GDExtensionObjectPtr p_object);
```

Contract from the comment at `:251-255`: *"For classes descending from RefCounted, the reference count
should already be incremented by 1."* `NativeHello` therefore extends `Object`, not `RefCounted`, in
Phase 1 so this rule is not exercised yet.

## 4. Method registration

`gdextension_interface.h:475-502`

```c
typedef void (*GDExtensionClassMethodCall)(
    void *method_userdata,
    GDExtensionClassInstancePtr p_instance,
    const GDExtensionConstVariantPtr *p_args,
    GDExtensionInt p_argument_count,
    GDExtensionVariantPtr r_return,
    GDExtensionCallError *r_error);

typedef struct {
    GDExtensionStringNamePtr name;
    void *method_userdata;
    GDExtensionClassMethodCall call_func;
    GDExtensionClassMethodPtrCall ptrcall_func;
    uint32_t method_flags;               /* bitfield of GDExtensionClassMethodFlags */
    GDExtensionBool has_return_value;
    GDExtensionPropertyInfo *return_value_info;
    GDExtensionClassMethodArgumentMetadata return_value_metadata;
    uint32_t argument_count;
    GDExtensionPropertyInfo *arguments_info;
    GDExtensionClassMethodArgumentMetadata *arguments_metadata;
    uint32_t default_argument_count;
    GDExtensionVariantPtr *default_arguments;
} GDExtensionClassMethodInfo;
```

`method_flags`: `NORMAL=1`, `EDITOR=2`, `CONST=4`, `VIRTUAL=8`, `VARARG=16`, `STATIC=32`,
`VIRTUAL_REQUIRED=128` (`:444-450`). `GDEXTENSION_METHOD_FLAGS_DEFAULT = 1`.

`r_return` is written by the extension; the caller owns the Variant and `GDExtensionCallError.error`
must be set (`GDEXTENSION_CALL_OK = 0`, `:160`).

Proc name `classdb_register_extension_class_method` (`:2993-3001`); the header states the supplied struct
*"can be safely freed once the function returns"*.

## 5. Property info

`gdextension_interface.h:215-224`

```c
typedef struct {
    GDExtensionVariantType type;
    GDExtensionStringNamePtr name;
    GDExtensionStringNamePtr class_name;
    uint32_t hint;         /* bitfield of PropertyHint */
    GDExtensionStringPtr hint_string;
    uint32_t usage;        /* bitfield of PropertyUsageFlags */
} GDExtensionPropertyInfo;
```

`GDEXTENSION_VARIANT_TYPE_NIL = 0`, `..._STRING = 4`, `..._STRING_NAME = 21` (`:51`, `:55`, `:72`).

## 6. Object ↔ instance binding

```c
/* :2540-2548 */ typedef void *(*GDExtensionInterfaceObjectGetInstanceBinding)(
        GDExtensionObjectPtr p_o, void *p_token, const GDExtensionInstanceBindingCallbacks *p_callbacks);
/* :2550-2558 */ typedef void (*GDExtensionInterfaceObjectSetInstanceBinding)(
        GDExtensionObjectPtr p_o, void *p_token, void *p_binding, const GDExtensionInstanceBindingCallbacks *p_callbacks);
/* :2564-2573 */ typedef void (*GDExtensionInterfaceObjectSetInstance)(
        GDExtensionObjectPtr p_o, GDExtensionConstStringNamePtr p_classname, GDExtensionClassInstancePtr p_instance);
```

`GDExtensionInstanceBindingCallbacks` (`:196-202`) carries create/free/reference callbacks and is what
lets the binding own the Kotlin object's lifetime; `p_token` is the `GDExtensionClassLibraryPtr` handed to
the entry point ("token should point to an address that uniquely identifies the GDExtension", `:533-536`).

## 7. String / Variant marshalling

There is **no** `variant_new_string` proc in 4.8-beta2. The proc list in the Variant section
(`:1300-1560`) offers the generic conversion route instead:

```c
/* :1348 */ typedef GDExtensionVariantFromTypeConstructorFunc (*GDExtensionInterfaceGetVariantFromTypeConstructor)(GDExtensionVariantType p_type);
/* :1402 */ typedef GDExtensionTypeFromVariantConstructorFunc (*GDExtensionInterfaceGetVariantToTypeConstructor)(GDExtensionVariantType p_type);
```

with

```c
/* :178 */ typedef void (*GDExtensionVariantFromTypeConstructorFunc)(GDExtensionUninitializedVariantPtr, GDExtensionTypePtr);
/* :179 */ typedef void (*GDExtensionTypeFromVariantConstructorFunc)(GDExtensionUninitializedTypePtr, GDExtensionVariantPtr);
```

String construction/destruction (`:1658`, `:1714`, `:1727`, and the `string_del` proc):

```c
typedef void (*GDExtensionInterfaceStringNewWithUtf8CharsAndLen)(
    GDExtensionUninitializedStringPtr r_dest, const char *p_contents, GDExtensionInt p_size);
typedef GDExtensionInt (*GDExtensionInterfaceStringNewWithUtf8CharsAndLen2)(
    GDExtensionUninitializedStringPtr r_dest, const char *p_contents, GDExtensionInt p_size);
```

So `String hello()` return marshalling is: build a Godot `String` → `get_variant_from_type_constructor(STRING)`
→ write into `r_return` → `string_del` the temporary. Lifetime rule from `:120-135`: return values must be
initialized via the ptr-constructor, never by zeroing memory.

## 8. Version / capability probe

```c
/* :814 */ typedef void (*GDExtensionInterfaceGetGodotVersion2)(GDExtensionGodotVersion2 *r_godot_version);
```
Proc names `get_godot_version` (`:796`) and `get_godot_version2` (`:807`).

## 9. Historical ABI comparison with 4.7.2 (unsupported)

Header diff against [`godot-api/4.7.2-stable/gdextension_interface.h`](file:///Users/brian/projects/MMORPG/godot-api/4.7.2-stable/gdextension_interface.h)
is 12 lines, one real change: `GDExtensionInterfaceObjectSetScriptInstance` takes `GDExtensionScriptInstancePtr`
instead of `...DataPtr`. 4.7.2's newest creation struct is `GDExtensionClassCreationInfo5` (= `...4`), so
`classdb_register_extension_class6` and `GDExtensionClassCreateInstance3` **do not exist in 4.7.2** and the
binding built for this 4.8 baseline cannot be treated as compatible with 4.7.2.
Per the user decision on 2026-11-05, 4.7.2 support is out of scope: do not add registration fallbacks or a separate old-version cinterop path. This comparison is historical evidence, not a Phase 3 compatibility task. Future engine upgrades advance the pinned baseline after validation.
