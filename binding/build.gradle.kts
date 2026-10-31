import org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget

plugins {
    kotlin("multiplatform") version "2.4.21"
}

group = "io.qoder.godotkotlin"
version = "0.1.0"

val libBaseName = "godot_kotlin_binding"

kotlin {
    // Phase 1: this is the only target required to build on the current host.
    val macosArm64 = macosArm64 {
        binaries { sharedLib { baseName = libBaseName } }
    }

    // Phase 2: declared so the ABI layer is written target-neutral from day one.
    // Not required to compile yet (needs NDK sysroot / iPhoneOS SDK).
    val androidNativeArm64 = androidNativeArm64 {
        binaries { sharedLib { baseName = libBaseName } }
    }

    // Static, because Godot links GDExtensions into the Apple-embedded binary and
    // resolves the entry symbol through RTLD_SELF (see core/extension/gdextension_library_loader.cpp).
    val iosArm64 = iosArm64 {
        binaries { staticLib { baseName = libBaseName } }
    }

    val nativeTargets = listOf(macosArm64, androidNativeArm64, iosArm64)

    val cinteropDir = file("src/nativeInterop/cinterop")

    nativeTargets.forEach { target ->
        target.compilations.getByName("main").cinterops.create("godot") {
            defFile(cinteropDir.resolve("godot.def"))
            includeDirs(cinteropDir)
        }
    }

    compilerOptions {
        allWarningsAsErrors = false
        optIn.addAll(
            "kotlinx.cinterop.ExperimentalForeignApi",
            // The GDExtension ABI uses uint32_t/uint64_t, which map to UInt/ULong.
            "kotlinx.cinterop.UnsafeNumber",
            // Required for @CName.
            "kotlin.experimental.ExperimentalNativeApi",
        )
    }
}
