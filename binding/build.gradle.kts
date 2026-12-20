import groovy.json.JsonOutput
import java.io.ByteArrayOutputStream
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.component.ProjectComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedDependencyResult
import org.gradle.api.attributes.Category
import org.gradle.api.attributes.DocsType
import org.jetbrains.kotlin.gradle.plugin.KotlinPlatformType
import org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget

plugins {
    kotlin("multiplatform") version "2.4.21"
}

group = "io.qoder.godotkotlin"
version = "0.1.0"

val libBaseName = "godot_kotlin_binding"

// Compile the debugger's IR pass for the compiler host. This JAR is a compiler input only, never a
// Kotlin source-set dependency or part of a Godot project/export.
val continuationCompilerTools = configurations.detachedConfiguration(
    dependencies.create("org.jetbrains.kotlin:kotlin-compiler-embeddable:${kotlin.coreLibrariesVersion}"),
    dependencies.create("org.jetbrains.kotlin:kotlin-stdlib:${kotlin.coreLibrariesVersion}"),
).apply { isTransitive = false }
val continuationToolDir = layout.projectDirectory.dir("compiler-tools/continuation-debug")
val compileContinuationTools = tasks.register<JavaCompile>("compileContinuationTools") {
    source(continuationToolDir.dir("src"))
    classpath = continuationCompilerTools
    options.release.set(17)
    destinationDirectory.set(layout.buildDirectory.dir("compiler-tools/continuation-classes"))
}
val continuationPluginJar = tasks.register<Jar>("continuationPluginJar") {
    archiveFileName.set("godot-continuation-debug.jar")
    destinationDirectory.set(layout.buildDirectory.dir("compiler-tools"))
    from(compileContinuationTools.flatMap { it.destinationDirectory })
    from(continuationToolDir.dir("resources"))
}


// The editor runs this K2 checker in a separate Native compiler process, using the project KLIB.
val completionToolDir = layout.projectDirectory.dir("compiler-tools/editor-completion")
val compileCompletionTool = tasks.register<JavaCompile>("compileCompletionTool") {
    source(completionToolDir.dir("src"))
    classpath = continuationCompilerTools
    options.release.set(17)
    destinationDirectory.set(layout.buildDirectory.dir("compiler-tools/completion-classes"))
}
val editorCompletionPluginJar = tasks.register<Jar>("editorCompletionPluginJar") {
    archiveFileName.set("godot-editor-completion.jar")
    destinationDirectory.set(layout.buildDirectory.dir("compiler-tools"))
    from(compileCompletionTool.flatMap { it.destinationDirectory })
    from(completionToolDir.dir("resources"))
}

// The one pin of the Godot API this build targets, read by both applied scripts below: `godot-api.gradle.kts`
// generates the engine API from `godot-api/<version>/extension_api.json`, and `script-tables.gradle.kts` reads the
// same dump's class names to refuse a `@GlobalClass` that would shadow an engine class (P1-8).
val godotToolLock = groovy.json.JsonSlurper().parse(rootProject.file("../tools.lock.json")) as Map<*, *>
extra["godotApiVersion"] = godotToolLock["godot_release"] as String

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
// The compiler's PSI identifies the lambda parameter arrow before textual debug hooks are inserted.
val debugLambdaRuntime = configurations.detachedConfiguration(
    dependencies.create("org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm:1.8.0"),
).apply { isTransitive = false }
val debugLambdaOutput = layout.buildDirectory.dir("generated/godotLambdaHeaders")
val debugLambdaHeaders = tasks.register<JavaExec>("debugLambdaHeaders") {
    val scripts = file(godotScriptsPath)
    val output = debugLambdaOutput.get().asFile
    classpath = files(compileContinuationTools.flatMap { it.destinationDirectory }, continuationCompilerTools, debugLambdaRuntime)
    mainClass.set("godot.tools.DebugLambdaHeaders")
    jvmArgs("-Djava.awt.headless=true")
    maxHeapSize = "768m"
    args(scripts.absolutePath, output.absolutePath)
    inputs.files(fileTree(scripts).matching { include("*.kt") })
    outputs.dir(output)
    doFirst { output.deleteRecursively() }
}
apply(from = "script-tables.gradle.kts")
tasks.named("generateScriptTables") {
    dependsOn(debugLambdaHeaders)
    inputs.dir(debugLambdaOutput)
}

// B4 — the engine-facing API is generated from the pinned `godot-api/<release>/extension_api.json`, never from a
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
    // Editor file handles and the Git backend use POSIX APIs unavailable to MinGW.
    val posixMain = sourceSets.create("posixMain") {
        dependsOn(sourceSets.getByName("nativeMain"))
    }
    listOf("appleMain", "linuxMain", "androidNativeMain").forEach { family ->
        sourceSets.named(family).configure { dependsOn(posixMain) }
    }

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

    // Publish the actual macOS compilation model for the opt-in editor host.
    // The editor reads data only. It never configures or runs a project's Gradle build.
    val editorCompilationName = providers.gradleProperty("godot.editorCompilation").orElse("main")
    val editorCompilation = editorCompilationName.map { macosArm64.compilations.getByName(it) }
    val editorProjectDir = file(godotProjectPath).canonicalFile.toPath()
    val sourceRootsFile = editorProjectDir.resolve(".godot/kotlin-source-roots.txt").toFile()
    val writeSourceRoots = tasks.register("writeEditorCompletionSourceRoots") {
        val projectDir = editorProjectDir
        val manifest = sourceRootsFile
        val roots = providers.provider {
            val compilation = editorCompilation.get()
            (listOf(compilation) + compilation.allAssociatedCompilations)
                .flatMap { it.allKotlinSourceSets }
                .flatMap { it.kotlin.srcDirs }
                .filterNot { it in setOf(rewrittenScriptDir, generatedScriptDir, generatedApiDir) }
                .map { it.canonicalFile.toPath() }
                .filter { it != projectDir && !projectDir.startsWith(it) }
                .map { path -> if (path.startsWith(projectDir)) projectDir.relativize(path).joinToString("/") else path.toString() }
                .filter { path -> path.none { it.code < 32 || it.code == 127 } }
                .distinct().sorted()
                .partition { !Path.of(it).isAbsolute }
        }
        inputs.property("compilation", editorCompilationName)
        inputs.property("localRoots", roots.map { it.first })
        inputs.property("externalRoots", roots.map { it.second })
        outputs.file(manifest)
        doLast {
            manifest.parentFile.mkdirs()
            val temporary = Files.createTempFile(manifest.parentFile.toPath(), "kotlin-source-roots-", ".tmp")
            try {
                val compilation = editorCompilationName.get()
                require(compilation.none { it.isISOControl() })
                val model = StringBuilder("godot-kotlin-source-roots-v1\nCOMPILATION\t")
                    .append(compilation).append('\n')
                val (local, external) = roots.get()
                val partial = "INDEX\tpartial\n"
                var incomplete = local.size > 32 || external.size > 32
                var remaining = 16_384 - model.toString().toByteArray(Charsets.UTF_8).size - partial.length
                for (root in local.take(32) + external.take(32)) {
                    val bytes = root.toByteArray(Charsets.UTF_8).size + 1
                    if (bytes > remaining) {
                        incomplete = true
                        continue
                    }
                    model.append(root).append('\n')
                    remaining -= bytes
                }
                if (incomplete) model.append(partial)
                Files.writeString(temporary, model)
                Files.move(temporary, manifest.toPath(), StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING)
            } finally {
                Files.deleteIfExists(temporary)
            }
        }
    }

    val binaryConfiguration = providers.provider {
        configurations.getByName(editorCompilation.get().compileDependencyConfigurationName)
    }
    val binaryArtifacts = binaryConfiguration.map { configuration ->
        configuration.incoming.artifactView {
            isLenient = true
            componentFilter { it is ModuleComponentIdentifier || it is ProjectComponentIdentifier }
        }
    }
    val sourceArtifacts = binaryConfiguration.map { configuration ->
        configuration.incoming.artifactView {
            isLenient = true
            withVariantReselection()
            componentFilter { it is ModuleComponentIdentifier || it is ProjectComponentIdentifier }
            attributes {
                attribute(Category.CATEGORY_ATTRIBUTE, objects.named(Category.DOCUMENTATION))
                attribute(DocsType.DOCS_TYPE_ATTRIBUTE, objects.named(DocsType.SOURCES))
                attribute(KotlinPlatformType.attribute, KotlinPlatformType.native)
                attribute(Attribute.of("org.jetbrains.kotlin.native.target", String::class.java), macosArm64.konanTarget.name)
            }
        }
    }

    tasks.register("writeEditorCompletionDependencyAttachments") {
        group = "godot-kotlin"
        description = "Publishes offline macOS Native dependency and source artifacts for the Kotlin editor"
        dependsOn(writeSourceRoots)
        if (gradle.startParameter.isOffline) {
            dependsOn(binaryArtifacts.map { it.files }, sourceArtifacts.map { it.files })
        }
        val model = layout.buildDirectory.dir("compiler-tools/gradle-dependencies")
        outputs.dir(model)
        outputs.upToDateWhen { false }
        doLast {
            check(gradle.startParameter.isOffline) {
                "Run writeEditorCompletionDependencyAttachments with --offline to use only locally available artifacts"
            }
            val target = model.get().asFile.toPath()
            Files.createDirectories(target)
            val direct = binaryConfiguration.get().incoming.resolutionResult.rootComponent.get().dependencies
                .filterIsInstance<ResolvedDependencyResult>().map { it.selected.id }.toSet()
            val binaries = binaryArtifacts.get().artifacts.artifacts
                .filter { (it.file.isFile && it.file.extension == "klib") ||
                    (it.id.componentIdentifier is ProjectComponentIdentifier &&
                        it.file.resolve("default/manifest").isFile) }
                .groupBy { it.id.componentIdentifier }
            val sources = sourceArtifacts.get().artifacts.artifacts.filter { it.file.extension in setOf("jar", "zip") }
                .groupBy { it.id.componentIdentifier }

            var binaryBytes = 64L * 1024 * 1024
            var sourceBytes = 16L * 1024 * 1024
            val retained = mutableSetOf<String>()
            fun packLibrary(root: Path, budget: Long): ByteArray? {
                val entries = Files.walk(root).use { paths -> paths.limit(8193).sorted().toList() }
                if (entries.size > 8192 || entries.any(Files::isSymbolicLink)) return null
                val output = ByteArrayOutputStream()
                var remaining = budget
                ZipOutputStream(output).use { archive ->
                    for (path in entries) {
                        if (Files.isDirectory(path)) continue
                        if (!Files.isRegularFile(path) || Files.size(path) > remaining) return null
                        val content = Files.newInputStream(path).use { it.readNBytes((remaining + 1).toInt()) }
                        if (content.size > remaining) return null
                        remaining -= content.size
                        archive.putNextEntry(ZipEntry(root.relativize(path).joinToString("/")).apply { time = 0L })
                        archive.write(content)
                        archive.closeEntry()
                    }
                }
                return output.toByteArray()
            }

            fun snapshot(artifact: File, budget: Long, unpackedLibrary: Boolean = false): Pair<String, String>? {
                val bytes = if (unpackedLibrary) packLibrary(artifact.toPath(), budget) ?: return null
                else {
                    if (!artifact.isFile || artifact.length() !in 1..budget) return null
                    artifact.inputStream().use { it.readNBytes((budget + 1).toInt()) }
                }
                if (bytes.size.toLong() !in 1..budget) return null
                val digest = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
                val extension = if (unpackedLibrary) "klib" else artifact.extension
                val filename = "dep-$digest.$extension"
                val temporary = Files.createTempFile(target, "attachment-", ".tmp")
                try {
                    Files.write(temporary, bytes)
                    Files.move(temporary, target.resolve(filename), StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING)
                    retained.add(filename)
                    return filename to digest
                } finally {
                    Files.deleteIfExists(temporary)
                }
            }

            val ordered = binaries.entries.sortedWith(compareBy({ it.key !in direct }, { it.key.displayName }))
            var incomplete = false
            val attachments = mutableListOf<Map<String, String>>()
            for ((component, artifacts) in ordered) {
                if (attachments.size == 8) {
                    incomplete = true
                    break
                }
                val binary = artifacts.singleOrNull()?.file
                val published = binary?.let { snapshot(it, binaryBytes, unpackedLibrary = it.isDirectory) }
                if (published == null) {
                    incomplete = true
                    continue
                }
                val (binaryFile, binaryHash) = published
                binaryBytes -= Files.size(target.resolve(binaryFile))
                val id = "gradle-${binaryHash.take(24)}"
                val fields = linkedMapOf("id" to id, "component" to component.displayName,
                    "klib" to binaryFile, "klib_sha256" to binaryHash)
                sources[component]?.singleOrNull()?.file?.let { source ->
                    snapshot(source, minOf(sourceBytes, 8L * 1024 * 1024))?.let { (sourceFile, sourceHash) ->
                        sourceBytes -= Files.size(target.resolve(sourceFile))
                        fields["sources"] = sourceFile
                        fields["sources_sha256"] = sourceHash
                    }
                }
                attachments.add(fields)
            }
            val rootDigest = MessageDigest.getInstance("SHA-256").digest(sourceRootsFile.readBytes())
                .joinToString("") { "%02x".format(it) }
            val content = JsonOutput.toJson(mapOf("version" to 1, "project" to editorProjectDir.toString(),
                "compilation" to editorCompilationName.get(), "roots_sha256" to rootDigest,
                "libraries" to attachments, "complete" to !incomplete))
            val temporary = Files.createTempFile(target, "manifest-", ".tmp")
            try {
                Files.writeString(temporary, content)
                Files.move(temporary, target.resolve("attachments.json"), StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING)
            } finally {
                Files.deleteIfExists(temporary)
            }
            Files.list(target).use { paths ->
                paths.filter { it.fileName.toString().matches(Regex("dep-[a-f0-9]{64}\\.(klib|zip|jar)"))
                    && it.fileName.toString() !in retained }.forEach { Files.deleteIfExists(it) }
            }
            logger.lifecycle("KOTLIN_GRADLE_DEPENDENCIES binaries=${attachments.size} sources=${attachments.count { "sources" in it }}")
        }
    }

    // Generation precedes every Kotlin compilation, for every target, so a script that does not parse can
    // never leave this build deploying a dylib built from the previous table (§8 6.8 clause ④).
    nativeTargets.forEach { target ->
        target.compilations.configureEach {
            compileTaskProvider.configure {
                val debuggerPlugin = continuationPluginJar.flatMap { it.archiveFile }
                // The option's path stays constant when the host plugin changes.
                inputs.file(debuggerPlugin).withPathSensitivity(PathSensitivity.NONE)
                inputs.files(fileTree(rewrittenScriptDir) { include("*.lambda-signatures") })
                    .withPathSensitivity(PathSensitivity.RELATIVE)
                compilerOptions.freeCompilerArgs.add(debuggerPlugin
                    .map { "-Xplugin=${it.asFile.absolutePath}" })
                dependsOn("generateScriptTables")
                dependsOn("generateEngineApi")
                // Kotlin/Native only: no compilation runs before the JVM-regression gate has passed.
                dependsOn("verifyNativeOnly")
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
    dependsOn("linkDebugSharedMacosArm64", "deployScriptSources", "writeEditorCompletionSourceRoots", editorCompletionPluginJar)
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
            // P5-165 — since the editor lists `.kt` files it gives each one a `.uid` sidecar, as it does a `.gd`; a
            // removed script takes its sidecar with it, so no UID of a script that is gone stays in the project.
            val sidecar = File(deployedDir, leftover.name + ".uid")
            if (sidecar.exists() && !sidecar.delete()) {
                throw org.gradle.api.GradleException("could not remove the stale sidecar ${sidecar.name}")
            }
        }
    }
}


/**
 * Kotlin/Native only — the gate against JVM regressions, run before every Kotlin compilation (and on its own as
 * `./gradlew verifyNativeOnly`, which `dev.py verify-native-only` and CI also exercise with negative cases).
 *
 * The product is a native GDExtension library: there is no JVM in the game process, so three things must never come
 * back. (1) JVM-only annotations and APIs in Kotlin the product compiles — hand-written sources, the user scripts,
 * their deployed copies, and the generated engine API, script tables and rewritten script sources (`@JvmInline`,
 * `@JvmStatic`, `@JvmField`, `@Synchronized`, `@Transient`, `@Strictfp`, `kotlin.jvm.*`, `java.*`, `javax.*`).
 * (2) A JVM compilation target (`jvm()`, `androidTarget()`): the target list here is read from the Kotlin model, not
 * from text. (3) A JVM runtime dependency declared for any compilation (`*-jvm`, `kotlin-stdlib-jdk*`, `kotlin-reflect`,
 * a `.jar` file): checked on the declared dependencies, so the gate needs no network. Gradle's own host JVM is the
 * build tool and is out of scope. Comments are stripped before scanning, so documentation may name these.
 */
// A use-site target (`@get:JvmName`, `@file:JvmName`, `@field:Transient`, …) and an annotation array
// (`@[JvmStatic]`, `@get:[JvmName("x") JvmSynthetic]`) apply the same JVM-only annotation, so both forms are matched;
// a star import (`import kotlin.jvm.*`, `import java.util.*`) brings the same JVM-only API in by another spelling.
val jvmUseSite = """(?:file|get|set|field|param|setparam|property|receiver|delegate|all)\s*:\s*"""
val jvmOnlyName = """(?:kotlin\.jvm\.)?(Jvm[A-Za-z]+|Synchronized|Transient|Strictfp)\b"""
val jvmOnlyAnnotation = Regex("""@(?:$jvmUseSite)?$jvmOnlyName""")
val jvmAnnotationArray = Regex("""@(?:$jvmUseSite)?\[([^\]]*)]""")
val jvmOnlyArrayEntry = Regex("""(?:^|[\s,])$jvmOnlyName""")
val jvmOnlyReference = Regex("""\b(?:import\s+)?(kotlin\.jvm\.(?:[A-Za-z]+|\*)|java\.[a-z]+\.(?:[A-Za-z]+|\*)|javax\.[a-z]+\.(?:[A-Za-z]+|\*))""")

fun stripKotlinComments(text: String): String {
    val out = StringBuilder(text.length)
    var i = 0
    var inString = false
    while (i < text.length) {
        val c = text[i]
        if (!inString && c == '/' && i + 1 < text.length && text[i + 1] == '/') {
            while (i < text.length && text[i] != '\n') i++
            continue
        }
        if (!inString && c == '/' && i + 1 < text.length && text[i + 1] == '*') {
            val end = text.indexOf("*/", i + 2).let { if (it < 0) text.length else it + 2 }
            for (k in i until end) if (text[k] == '\n') out.append('\n')
            i = end
            continue
        }
        if (c == '"' && (i == 0 || text[i - 1] != '\\')) inString = !inString
        out.append(c)
        i++
    }
    return out.toString()
}

fun isJvmArtifact(group: String?, name: String): Boolean =
    name.endsWith("-jvm") || name.startsWith("kotlin-stdlib-jdk") || name == "kotlin-reflect" ||
        name.endsWith("-android") || group?.startsWith("javax.") == true

tasks.register("verifyNativeOnly") {
    group = "godot-kotlin"
    description = "Refuses JVM-only annotations/APIs, JVM targets and JVM runtime dependencies (Kotlin/Native only)"
    dependsOn("generateScriptTables", "generateEngineApi")
    doLast {
        val problems = ArrayList<String>()
        val roots = listOf(file("src"), file(godotScriptsPath), file("$godotProjectPath/scripts"),
            generatedApiDir, generatedScriptDir, rewrittenScriptDir)
        var scanned = 0
        for (root in roots.filter { it.exists() }.distinct()) {
            root.walkTopDown().filter { it.isFile && it.extension == "kt" }.forEach { source ->
                scanned++
                stripKotlinComments(source.readText()).lineSequence().forEachIndexed { index, line ->
                    jvmOnlyAnnotation.find(line)?.let {
                        problems += "${source.relativeTo(rootDir)}:${index + 1}: JVM-only annotation `${it.value}`"
                    }
                    jvmAnnotationArray.findAll(line).forEach { array ->
                        jvmOnlyArrayEntry.find(array.groupValues[1])?.let {
                            problems += "${source.relativeTo(rootDir)}:${index + 1}: JVM-only annotation `${it.groupValues[1]}` in `${array.value}`"
                        }
                    }
                    jvmOnlyReference.find(line)?.let {
                        problems += "${source.relativeTo(rootDir)}:${index + 1}: JVM-only API `${it.groupValues[1]}`"
                    }
                }
            }
        }
        val targets = kotlin.targets.map { "${it.name}:${it.platformType.name}" }
        for (target in kotlin.targets) {
            if (target.platformType.name == "jvm" || target.platformType.name == "androidJvm") {
                problems += "JVM compilation target `${target.name}` (${target.platformType.name}) — this product is Kotlin/Native only"
            }
        }
        var declared = 0
        for (configuration in configurations) {
            for (dependency in configuration.dependencies) {
                declared++
                val jar = (dependency as? org.gradle.api.artifacts.FileCollectionDependency)?.files?.any { it.name.endsWith(".jar") } == true
                if (jar || isJvmArtifact(dependency.group, dependency.name)) {
                    problems += "JVM runtime dependency `${dependency.group}:${dependency.name}` in `${configuration.name}`"
                }
            }
        }
        if (problems.isNotEmpty()) {
            throw GradleException("verifyNativeOnly refused ${problems.size} JVM regression(s):\n  " + problems.joinToString("\n  "))
        }
        logger.lifecycle("verifyNativeOnly: $scanned Kotlin file(s) clean; targets ${targets.joinToString(",")}; " +
            "$declared declared dependency(ies), none JVM")
    }
}
