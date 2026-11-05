import org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget

plugins {
    kotlin("multiplatform") version "2.4.21"
}

group = "io.qoder.godotkotlin"
version = "0.1.0"

val libBaseName = "godot_kotlin_binding"

// The one pin of the Godot API this build targets, read by both applied scripts below: `godot-api.gradle.kts`
// generates the engine API from `godot-api/<version>/extension_api.json`, and `script-tables.gradle.kts` reads the
// same dump's class names to refuse a `@GlobalClass` that would shadow an engine class (P1-8).
extra["godotApiVersion"] = "4.8-beta2"

// P5-3 — the Godot project this build serves. Defaults to this repository's test project; a game passes its own
// (`-Pgodot.project=<dir> -Pgodot.scripts=<dir> -Pgodot.buildDir=<dir>`): the Kotlin sources are read from
// `godot.scripts`, deployed to `<godot.project>/scripts`, the libraries to `<godot.project>/addons/godot-kotlin/bin`,
// and every output goes to `godot.buildDir` so two projects' generated tables never overwrite each other.
val godotProjectPath = (findProperty("godot.project") as String?) ?: "../test-project"
val godotScriptsPath = (findProperty("godot.scripts") as String?) ?: "src/scripts/kotlin"
extra["godotProjectPath"] = godotProjectPath
extra["godotScriptsPath"] = godotScriptsPath
(findProperty("godot.buildDir") as String?)?.let { layout.buildDirectory.set(file(it)) }

// #17 — the engine-facing script table is generated from the script sources, and the dispatch layer reads
// that table through `scriptObjectToClass`, keyed by the load path in `generatedScriptPaths`.
// `script-tables.gradle.kts` registers `generateScriptTables` and nothing else; it stays a separate script
// so the generator needs no typed access to the Kotlin plugin (its header documents the supported subset
// and why the read is textual).
apply(from = "script-tables.gradle.kts")

// B4 — the engine-facing API is generated from the pinned `godot-api/4.8-beta2/extension_api.json`, never from a
// hand-written mirror table. `godot-api.gradle.kts` registers `verifyEngineApi` (the build fails when a
// hand-written `("Class", "method", hash)` triple in `src/nativeMain` disagrees with the dump) and
// `generateEngineApi` (the typed `godot.api` members, plus `logs/development/api-coverage.json`). It is a
// separate script for the same reason as the one above: it needs no typed access to the Kotlin plugin.
apply(from = "godot-api.gradle.kts")

// The same path `script-tables.gradle.kts` declares as its output directory; keep the two in step.
val generatedScriptDir = layout.buildDirectory.dir("generated/godotScripts").get().asFile

// The same path `script-tables.gradle.kts` declares as its *rewritten-source* output directory; keep in step.
val rewrittenScriptDir = layout.buildDirectory.dir("generated/godotScriptSources").get().asFile

// The same path `godot-api.gradle.kts` declares as its output directory; keep the two in step.
val generatedApiDir = layout.buildDirectory.dir("generated/godotApi").get().asFile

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
    val iosSimulatorArm64 = iosSimulatorArm64 {
        binaries { staticLib { baseName = libBaseName } }
    }

    // P4-4 — the desktop targets Godot ships templates for besides macOS. Cross-compiled from this host by
    // Kotlin/Native's own toolchains; the products are exported with the official Linux/Windows templates.
    val linuxX64 = linuxX64 {
        binaries { sharedLib { baseName = libBaseName } }
    }
    val mingwX64 = mingwX64 {
        binaries { sharedLib { baseName = libBaseName } }
    }

    val nativeTargets = listOf(macosArm64, androidNativeArm64, iosArm64, iosSimulatorArm64, linuxX64, mingwX64)

    val cinteropDir = file("src/nativeInterop/cinterop")

    nativeTargets.forEach { target ->
        target.compilations.getByName("main").cinterops.create("godot") {
            defFile(cinteropDir.resolve("godot.def"))
            includeDirs(cinteropDir)
        }
    }

    // Apply the default hierarchy template to create nativeMain source set
    applyDefaultHierarchyTemplate()

    // Add script sources and generated tables to the nativeMain source set
    sourceSets.named("nativeMain").configure {
        // Not `src/scripts/kotlin` itself: the generator compiles a **line-preserving** copy of it in which every
        // reference-bearing `@Export var` carries the ownership accessors `godot.binding.ExportedRefs` documents.
        // The author's bytes are still what the table is parsed from and what `deployScriptSources` deploys, and the
        // rewrite only appends to a declaration's last line, so the two agree on every line number.
        kotlin.srcDir(rewrittenScriptDir)
        kotlin.srcDir(generatedScriptDir)
        kotlin.srcDir(generatedApiDir)
    }

    // Generation precedes every Kotlin compilation, for every target, so a script that does not parse can
    // never leave this build deploying a dylib built from the previous table (§8 6.8 clause ④).
    nativeTargets.forEach { target ->
        target.compilations.configureEach {
            compileTaskProvider.configure {
                dependsOn("generateScriptTables")
                dependsOn("generateEngineApi")
            }
        }
    }

    compilerOptions {
        allWarningsAsErrors = false
        // P4-4's PlatformMutex is an expect/actual class (Beta in Kotlin 2.4); stated, not warned about every build.
        freeCompilerArgs.add("-Xexpect-actual-classes")
        optIn.addAll(
            "kotlinx.cinterop.ExperimentalForeignApi",
            // The GDExtension ABI uses uint32_t/uint64_t, which map to UInt/ULong.
            "kotlinx.cinterop.UnsafeNumber",
            // Required for @CName.
            "kotlin.experimental.ExperimentalNativeApi",
        )
    }
}

/**
 * One command to deploy what the Godot project loads.
 *
 * The `.dSYM` is not optional: on Darwin the DWARF lives beside the dylib in it, and a deploy that copies
 * only the dylib yields a binary that runs but cannot be breakpointed from source (spec §4, M2-F
 * conclusion 6). The `.gdextension` manifest already names this directory, and `.dSYM` next to the dylib was
 * measured not to disturb the resource importer (`logs/m2f-editor-import-with-dsym.log`).
 *
 * `:deployScriptSources` runs first so the loader's `res://scripts/` copy is the same bytes the compiler
 * just built — drift between the two is the failure mode clause ① of the spec's build section warns about.
 */
tasks.register<Copy>("deployDebugMacos") {
    group = "godot-kotlin"
    description = "Copies the macOS debug dylib and its .dSYM into test-project/addons/godot-kotlin/bin/debug"
    dependsOn("linkDebugSharedMacosArm64", "deployScriptSources")
    from(layout.buildDirectory.dir("bin/macosArm64/debugShared")) {
        include("lib$libBaseName.dylib", "**/*.dSYM/**")
    }
    into(layout.projectDirectory.dir("$godotProjectPath/addons/godot-kotlin/bin/debug"))
}

/**
 * The release counterpart of [deployDebugMacos], for the library an exported **release** product loads.
 *
 * Two selections, and both land on `macos.release.arm64` only for this variant:
 * the exporter decides what to copy with the feature set `EditorExportPlatform::get_features` builds from the
 * variant flag — `--export-release` adds `release` and `template_release`, `--export-debug` adds `debug` and
 * `template_debug` (editor_export_platform.cpp:756-794) — and the running product picks its library with
 * `OS::has_feature`, which answers `debug` only under `DEBUG_ENABLED` and `release` only in a non-TOOLS,
 * non-DEBUG binary. `GDExtensionLibraryLoader::find_extension_library` then keeps the entry whose tag list is
 * longest, so the two entries can never both match.
 *
 * A missing file here does not fail the export either. Measured (`logs/development/macos-release-export-without-library.log`):
 * exit 0, and the copy step says `LipO: Can't open file: …`, `MachO: Can't open file: …`, `Failed to open …`;
 * the debug variant instead prints `Can't open dynamic library` because the editor itself dlopens that entry.
 * `dev.py export-macos-release` reads the log for the sabotaged filename, so the absence is caught rather than assumed.
 *
 * The `.dSYM` is copied for the same reason as the debug variant: K/N puts the DWARF in the bundle, not in the
 * dylib, and it is what turns a crash address in the released product back into a Kotlin frame. The exported
 * bundle carries no symbols (`debug/export_debug_symbols=1` means "Debug Only"), so this directory is the only
 * place the release symbols live.
 */
tasks.register<Copy>("deployReleaseMacos") {
    group = "godot-kotlin"
    description = "Copies the macOS release dylib and its .dSYM into test-project/addons/godot-kotlin/bin/release"
    dependsOn("linkReleaseSharedMacosArm64", "deployScriptSources")
    from(layout.buildDirectory.dir("bin/macosArm64/releaseShared")) {
        include("lib$libBaseName.dylib", "**/*.dSYM/**")
    }
    into(layout.projectDirectory.dir("$godotProjectPath/addons/godot-kotlin/bin/release"))
}

/**
 * The Android pair, for the two `[libraries]` rows the macOS batches left dangling.
 *
 * Unlike macOS there is no `.dSYM` to carry: Kotlin/Native puts DWARF *inside* the ELF when the variant asks for
 * it. Measured on the pair this task deploys — the debug `.so` carries `.debug_info`/`.debug_line` (10,859,592 B,
 * 6,005 `kfun:` symbols) and the release one carries only `.symtab` (5,229,952 B, 1,904 `kfun:`), so on Android a
 * released product attributes a crash frame to a function name and not to a `file.kt:line`. Neither has a
 * `.note.gnu.build-id`, so library identity here travels as the file's own sha256, not as a UUID.
 *
 * The filename and the directory are decided by the exporter, not here: `EditorExportPlatformAndroid::save_apk_so`
 * (platform/android/export/export_plugin.cpp:798-828) refuses anything that does not begin with `lib` and copies
 * the selected entry to `lib/<abi>/<file>` inside the APK, with `<abi>` taken from the tag in the manifest —
 * `android.debug.arm64` matches `ABI("arm64-v8a", "arm64")` on its arch half. So `lib$libBaseName.so` is the only
 * name that can ship, and the row must point at it before the export runs.
 */
tasks.register<Copy>("deployDebugAndroid") {
    group = "godot-kotlin"
    description = "Copies the Android debug .so into test-project/addons/godot-kotlin/bin/debug"
    dependsOn("linkDebugSharedAndroidNativeArm64", "deployScriptSources")
    from(layout.buildDirectory.dir("bin/androidNativeArm64/debugShared")) {
        include("lib$libBaseName.so")
    }
    into(layout.projectDirectory.dir("$godotProjectPath/addons/godot-kotlin/bin/debug"))
}

tasks.register<Copy>("deployReleaseAndroid") {
    group = "godot-kotlin"
    description = "Copies the Android release .so into test-project/addons/godot-kotlin/bin/release"
    dependsOn("linkReleaseSharedAndroidNativeArm64", "deployScriptSources")
    from(layout.buildDirectory.dir("bin/androidNativeArm64/releaseShared")) {
        include("lib$libBaseName.so")
    }
    into(layout.projectDirectory.dir("$godotProjectPath/addons/godot-kotlin/bin/release"))
}

/**
 * The loader-side copy of the script sources. `KotlinFormatLoader` reads the `.kt` files under
 * `res://scripts/` off disk, and
 * the editor's breakpoint UI walks that same path — so the bytes the loader sees must be the bytes the author
 * wrote. What the *compiler* sees is the generator's line-preserving copy under
 * `build/generated/godotScriptSources` — ownership accessors appended to reference-bearing exports, nothing moved —
 * so the two agree on every line number while only the deployed one is a source a developer reads or edits.
 * Uses `Copy` (not `Sync`) to avoid deleting the `.gd` and `.uid` files that live
 * alongside the scripts in `test-project/scripts/`.
 *
 * `Copy` alone still leaves the other half of the drift: rename or delete a source and the old file stays
 * deployed under its old name. The engine then sees a `.kt` on disk that the generated registry never
 * recorded, so the load is refused (`load_unbound`, with the path in `bind_miss_names`) — an honest failure,
 * but one the developer reads as "my script stopped working". The prune below removes exactly the `.kt`
 * files the source directory no longer has, which is what keeps the deployed file set and
 * `generatedScriptPaths` describing the same project after every build.
 *
 * A glob is written out longhand here on purpose: `scripts/` followed by `*` inside a block comment opens a
 * nested comment (Kotlin block comments nest), which swallows the rest of this file, silently unregisters
 * this task, and only fails later when `deployDebugMacos` resolves its dependency by name.
 */
tasks.register<Copy>("deployScriptSources") {
    // A failed compile/link must leave the already deployed script/library pair untouched.
    dependsOn("linkDebugSharedMacosArm64")
    group = "godot-kotlin"
    description = "Copies binding/src/scripts/kotlin/*.kt into test-project/scripts so the loader reads the same bytes the compiler did"
    from(godotScriptsPath) {
        include("*.kt")
    }
    into(layout.projectDirectory.dir("$godotProjectPath/scripts"))
    doLast {
        val sourceDir = file(godotScriptsPath)
        val deployedDir = layout.projectDirectory.dir("$godotProjectPath/scripts").asFile
        val current = sourceDir.listFiles { f -> f.extension == "kt" }?.mapTo(mutableSetOf()) { it.name } ?: mutableSetOf()
        val stale = deployedDir.listFiles { f -> f.extension == "kt" && f.name !in current }?.sortedBy { it.name } ?: emptyList()
        for (leftover in stale) {
            if (!leftover.delete()) {
                throw org.gradle.api.GradleException("could not remove the stale script copy ${leftover.name}")
            }
            logger.lifecycle("deployScriptSources: removed stale ${leftover.name} (no longer in src/scripts/kotlin)")
        }
    }
}
