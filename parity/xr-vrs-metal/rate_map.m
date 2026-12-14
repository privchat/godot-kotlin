/* Test-only GDExtension for creating a Metal fixture on Godot's logical device. */
#include "stages.h"
#include "gdextension_interface.h"

static GDExtensionInterfaceGetProcAddress lookup;
static GDExtensionClassLibraryPtr extension;
static GDExtensionTypeFromVariantConstructorFunc read_int;
static GDExtensionVariantFromTypeConstructorFunc write_int;
static GDExtensionInterfaceVariantGetType variant_type;
static GDExtensionPtrDestructor destroy_name;
static GDExtensionPtrDestructor destroy_string;
static GDExtensionInterfaceStringNewWithUtf8Chars string_value;
static GDExtensionInterfaceStringNameNewWithLatin1Chars string_name;

/* NewStringName is pointer-sized on the locked macOS ARM64 ABI. */
typedef uintptr_t Name;
static Name fixture_class;
// All access is serialized on the rendering thread. Weak slots must not keep
// retired attachments alive while we measure the driver's deferred release.
static __weak id<MTLRasterizationRateMap> maps[32];
static unsigned int created;
static int64_t geometry;

static void map_geometry(void *unused, GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args, GDExtensionInt count,
        GDExtensionVariantPtr result, GDExtensionCallError *error) {
    (void)unused;
    (void)instance;
    (void)args;
    error->error = count == 0 ? GDEXTENSION_CALL_OK : GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS;
    write_int(result, &geometry);
}

static void live_maps(void *unused, GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args, GDExtensionInt count,
        GDExtensionVariantPtr result, GDExtensionCallError *error) {
    (void)unused;
    (void)instance;
    (void)args;
    error->error = count == 0 ? GDEXTENSION_CALL_OK : GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS;
    @autoreleasepool {
        int64_t live = 0;
        for (unsigned int i = 0; i < created; ++i) {
            if (maps[i]) {
                ++live;
            }
        }
        write_int(result, &live);
    }
}

static bool read_parameters(const GDExtensionConstVariantPtr *args, GDExtensionInt count,
        int64_t parameters[4], GDExtensionCallError *error) {
    if (count != 4) {
        error->error = count < 4 ? GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS : GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS;
        error->expected = 4;
        return false;
    }
    for (int i = 0; i < 4; i++) {
        if (variant_type(args[i]) != GDEXTENSION_VARIANT_TYPE_INT) {
            error->error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT;
            error->argument = i;
            error->expected = GDEXTENSION_VARIANT_TYPE_INT;
            return false;
        }
        read_int(&parameters[i], (GDExtensionVariantPtr)args[i]);
    }
    return true;
}

static void sample_queues(void *unused, GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args, GDExtensionInt count,
        GDExtensionVariantPtr result, GDExtensionCallError *error) {
    (void)unused;
    (void)instance;
    int64_t p[4] = {0};
    if (!read_parameters(args, count, p, error)) {
        return;
    }
    @autoreleasepool {
        int64_t rounds = measure_stages((__bridge id<MTLCommandQueue>)(void *)(uintptr_t)p[0],
                (__bridge id<MTLCommandQueue>)(void *)(uintptr_t)p[1],
                (__bridge id<MTLRasterizationRateMap>)(void *)(uintptr_t)p[2],
                (__bridge id<MTLRasterizationRateMap>)(void *)(uintptr_t)p[3]);
        write_int(result, &rounds);
    }
    error->error = GDEXTENSION_CALL_OK;
}

static void make_map(void *unused, GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args, GDExtensionInt count,
        GDExtensionVariantPtr result, GDExtensionCallError *error) {
    (void)unused;
    (void)instance;
    int64_t result_value = 0;
    int64_t parameters[4] = {0};
    if (!read_parameters(args, count, parameters, error)) {
        return;
    }
    static id<MTLRasterizationRateMap> held_map;
    if (parameters[0] == 0) {
        held_map = nil;
    } else if (parameters[1] > 0 && parameters[1] <= 4096 &&
            parameters[2] > 0 && parameters[2] <= 4096 &&
            (parameters[3] == 0 || parameters[3] == 1)) {
        @autoreleasepool {
            id<MTLDevice> device = (__bridge id<MTLDevice>)(void *)(uintptr_t)parameters[0];
            float horizontal[] = {1.0f, parameters[3] == 0 ? 1.0f : 0.5f};
            float vertical[] = {1.0f};
            MTLRasterizationRateLayerDescriptor *layer = [[MTLRasterizationRateLayerDescriptor alloc]
                initWithSampleCount:MTLSizeMake(2, 1, 1) horizontal:horizontal vertical:vertical];
            MTLRasterizationRateMapDescriptor *description = [MTLRasterizationRateMapDescriptor
                rasterizationRateMapDescriptorWithScreenSize:MTLSizeMake(parameters[1], parameters[2], 1)
                layer:layer];
            held_map = [device newRasterizationRateMapWithDescriptor:description];
            if (held_map) {
                if (created == sizeof(maps) / sizeof(maps[0])) {
                    held_map = nil;
                } else {
                    maps[created++] = held_map;
                    // Count actual sample centers on either side of the test shader's edge.
                    // Physical allocations include padding beyond the logical screen.
                    NSUInteger width = [held_map physicalSizeForLayer:0].width;
                    int64_t covered = 0, red = 0;
                    for (NSUInteger x = 0; x < width; ++x) {
                        MTLCoordinate2D sample = { (float)x + 0.5f, 0.5f };
                        float screen = [held_map mapPhysicalToScreenCoordinates:sample forLayer:0].x;
                        if (screen >= (float)parameters[1]) {
                            break;
                        }
                        ++covered;
                        red += screen < 224.0f;
                    }
                    geometry = (covered << 16) | red;
                }
            }
            result_value = (int64_t)(uintptr_t)(__bridge void *)held_map;
        }
    }
    write_int(result, &result_value);
    error->error = GDEXTENSION_CALL_OK;
}

static void destroy_instance(void *userdata, GDExtensionClassInstancePtr instance) {
    (void)userdata;
    (void)instance;
}

static void initialize(void *unused, GDExtensionInitializationLevel level) {
    (void)unused;
    if (level != GDEXTENSION_INITIALIZATION_SCENE) {
        return;
    }
    created = 0;
    Name parent, method, empty;
    uintptr_t no_hint;
    string_value(&no_hint, "");
    string_name(&fixture_class, "XrRateMapFixture", false);
    string_name(&parent, "Object", false);
    string_name(&method, "replace_map", false);
    string_name(&empty, "", false);
    GDExtensionClassCreationInfo6 properties = {
        .is_abstract = 1, .is_exposed = 1, .free_instance_func = destroy_instance,
    };
    ((GDExtensionInterfaceClassdbRegisterExtensionClass6)lookup("classdb_register_extension_class6"))(
        extension, &fixture_class, &parent, &properties);
    GDExtensionPropertyInfo integer = {
        .type = GDEXTENSION_VARIANT_TYPE_INT, .name = &empty, .class_name = &empty, .hint_string = &no_hint,
    };
    GDExtensionPropertyInfo args[4] = {integer, integer, integer, integer};
    GDExtensionClassMethodArgumentMetadata metadata[4] = {0};
    GDExtensionClassMethodInfo entry = {
        .name = &method, .call_func = make_map, .method_flags = GDEXTENSION_METHOD_FLAG_STATIC,
        .has_return_value = 1, .return_value_info = &integer, .argument_count = 4,
        .arguments_info = args, .arguments_metadata = metadata,
    };
    ((GDExtensionInterfaceClassdbRegisterExtensionClassMethod)lookup("classdb_register_extension_class_method"))(
        extension, &fixture_class, &entry);
    destroy_name(&method);
    string_name(&method, "sample_queues", false);
    entry.call_func = sample_queues;
    ((GDExtensionInterfaceClassdbRegisterExtensionClassMethod)lookup("classdb_register_extension_class_method"))(
        extension, &fixture_class, &entry);
    destroy_name(&method);
    string_name(&method, "live_maps", false);
    entry.call_func = live_maps;
    entry.argument_count = 0;
    entry.arguments_info = NULL;
    entry.arguments_metadata = NULL;
    ((GDExtensionInterfaceClassdbRegisterExtensionClassMethod)lookup("classdb_register_extension_class_method"))(
        extension, &fixture_class, &entry);
    destroy_name(&method);
    string_name(&method, "map_geometry", false);
    entry.call_func = map_geometry;
    ((GDExtensionInterfaceClassdbRegisterExtensionClassMethod)lookup("classdb_register_extension_class_method"))(
        extension, &fixture_class, &entry);
    destroy_string(&no_hint);
    destroy_name(&empty);
    destroy_name(&method);
    destroy_name(&parent);
}

static void deinitialize(void *unused, GDExtensionInitializationLevel level) {
    (void)unused;
    if (level == GDEXTENSION_INITIALIZATION_SCENE) {
        ((GDExtensionInterfaceClassdbUnregisterExtensionClass)lookup("classdb_unregister_extension_class"))(
            extension, &fixture_class);
        destroy_name(&fixture_class);
        created = 0;
    }
}

GDExtensionBool xr_rate_map_fixture_init(GDExtensionInterfaceGetProcAddress get_proc_address,
        GDExtensionClassLibraryPtr library, GDExtensionInitialization *initialization) {
    lookup = get_proc_address;
    extension = library;
    GDExtensionInterfaceGetVariantToTypeConstructor to_type =
        (GDExtensionInterfaceGetVariantToTypeConstructor)lookup("get_variant_to_type_constructor");
    GDExtensionInterfaceGetVariantFromTypeConstructor from_type =
        (GDExtensionInterfaceGetVariantFromTypeConstructor)lookup("get_variant_from_type_constructor");
    GDExtensionInterfaceVariantGetPtrDestructor get_destructor =
        (GDExtensionInterfaceVariantGetPtrDestructor)lookup("variant_get_ptr_destructor");
    read_int = to_type(GDEXTENSION_VARIANT_TYPE_INT);
    write_int = from_type(GDEXTENSION_VARIANT_TYPE_INT);
    destroy_name = get_destructor(GDEXTENSION_VARIANT_TYPE_STRING_NAME);
    destroy_string = get_destructor(GDEXTENSION_VARIANT_TYPE_STRING);
    string_value = (GDExtensionInterfaceStringNewWithUtf8Chars)lookup("string_new_with_utf8_chars");
    variant_type = (GDExtensionInterfaceVariantGetType)lookup("variant_get_type");
    string_name = (GDExtensionInterfaceStringNameNewWithLatin1Chars)lookup("string_name_new_with_latin1_chars");
    initialization->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE;
    initialization->userdata = NULL;
    initialization->initialize = initialize;
    initialization->deinitialize = deinitialize;
    return 1;
}
