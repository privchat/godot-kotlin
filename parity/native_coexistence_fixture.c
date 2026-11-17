/* Independent GDExtension used to exercise the engine's native loader alongside Kotlin. */
#include "gdextension_interface.h"
#include <stdio.h>

static void initialize(void *data, GDExtensionInitializationLevel level) {
    (void)data;
    if (level == GDEXTENSION_INITIALIZATION_SCENE) {
        puts("COEXISTENCE_NATIVE initialize");
        fflush(stdout);
    }
}

static void deinitialize(void *data, GDExtensionInitializationLevel level) {
    (void)data;
    if (level == GDEXTENSION_INITIALIZATION_SCENE) {
        puts("COEXISTENCE_NATIVE deinitialize");
        fflush(stdout);
    }
}

GDExtensionBool coexistence_fixture_init(GDExtensionInterfaceGetProcAddress get_proc_address,
        GDExtensionClassLibraryPtr library, GDExtensionInitialization *initialization) {
    (void)get_proc_address;
    (void)library;
    initialization->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE;
    initialization->userdata = NULL;
    initialization->initialize = initialize;
    initialization->deinitialize = deinitialize;
    return 1;
}
