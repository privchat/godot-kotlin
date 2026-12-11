package test.project

import godot.api.ClassDB
import godot.api.DirAccess
import godot.api.EditorExportPlatform
import godot.api.EditorExportPlatformExtension
import godot.api.EditorExportPreset
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Image
import godot.api.ImageTexture
import godot.api.OS
import godot.api.ProjectSettings
import godot.api.ResourceUID
import godot.api.Time
import godot.api.asEditorExportPlatform
import godot.api.call
import godot.scripting.Color
import godot.scripting.EditorExportArchiveKind
import godot.scripting.EditorExportArchiveResult
import godot.scripting.saveProjectArchive
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool

/** Export a portable PCK, or opt in to a local Apple Silicon app built by the stock macOS exporter. */
@Tool
class KotlinCustomExportPlatform : EditorExportPlatformExtension() {
    private var logo: ImageTexture? = null
    private var requestedProbeError: Long? = null

    private var deployOptions = 0L
    private var deployChanged = false

    fun kotlin_configure_deploy_options(count: Long) {
        deployOptions = count
        deployChanged = true
    }

    fun _poll_export(): Boolean {
        val changed = deployChanged
        deployChanged = false
        return changed
    }

    fun _get_options_count(): Long = deployOptions
    fun _get_option_label(index: Long): String = "Parity Local Preview ${index + 1}"
    fun _get_option_tooltip(index: Long): String = "Preview available on local device ${index + 1}"


    fun kotlin_configure_export_probe_error(value: Long) {
        requestedProbeError = value
    }


    fun _initialize() {
        if (logo != null) return
        val image = requireNotNull(Image.create(this, 2, 2, false, Image.Format.RGBA8))
        try {
            image.fill(Color(0.2, 0.5, 0.8, 1.0))
            logo = requireNotNull(ImageTexture.createFromImage(this, image))
        } finally {
            image.release()
        }
        PipelineLog.note("custom_platform:initialize")
    }

    fun _cleanup() {
        val texture = logo ?: return
        logo = null
        texture.release()
        PipelineLog.note("custom_platform:cleanup")
    }

    fun _get_name(): String = "Kotlin Pack"
    fun _get_os_name(): String = "KotlinPack"
    fun _get_logo(): GodotObject? = logo
    fun _get_platform_features(): PackedStringArray {
        PipelineLog.note("custom_platform:features:platform")
        return PackedStringArray(listOf("kotlin_platform"))
    }

    fun _get_preset_features(preset: EditorExportPreset): PackedStringArray {
        PipelineLog.note("custom_platform:features:preset")
        val features = if (hasPackFeature(preset)) listOf("kotlin_pack") else emptyList()
        return PackedStringArray(if (isMacApp(preset)) features + listOf("macos", "arm64", "etc2", "astc") else features)
    }

    private fun presetFeatures(preset: EditorExportPreset): Set<String> =
        preset.getCustomFeatures().split(",").map { it.trim() }.filter { it.isNotEmpty() }.toSet()

    private fun hasPackFeature(preset: EditorExportPreset): Boolean = "kotlin_pack" in presetFeatures(preset)

    private fun isMacApp(preset: EditorExportPreset): Boolean = "kotlin_macos_app" in presetFeatures(preset)

    fun _get_binary_extensions(preset: EditorExportPreset): PackedStringArray =
        PackedStringArray(listOf(if (isMacApp(preset)) "app" else "pck"))

    fun _has_valid_project_configuration(preset: EditorExportPreset): Boolean = true

    fun _has_valid_export_configuration(preset: EditorExportPreset, debug: Boolean): Boolean {
        val problem = when {
            !hasPackFeature(preset) -> "Kotlin Pack requires the kotlin_pack preset feature."
            isMacApp(preset) -> standaloneProblem(preset, debug)
            else -> null
        }
        val valid = problem == null
        if (problem != null) setConfigError(problem)
        PipelineLog.note("custom_platform:validate:debug=$debug:valid=$valid")
        return valid
    }

    fun _export_project(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): Long {
        requestedProbeError?.let { return it }
        if (isMacApp(preset)) return exportStandalone(preset, debug, path, flags).value
        if (!path.endsWith(".pck")) {
            PipelineLog.note("custom_platform:reject_suffix")
            return GodotError.ERR_INVALID_PARAMETER.value
        }
        val result = saveDataArchive(preset, debug, path, zip = false)
        PipelineLog.note("custom_platform:export:debug=$debug:result=$result")
        return result
    }

    fun _export_pack(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): Long =
        requestedProbeError ?: exportDataOnly(preset, debug, path, zip = false)

    fun _export_zip(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): Long =
        requestedProbeError ?: exportDataOnly(preset, debug, path, zip = true)

    fun _export_pack_patch(preset: EditorExportPreset, debug: Boolean, path: String, patches: PackedStringArray, flags: Long): Long =
        requestedProbeError ?: exportDataOnly(preset, debug, path, zip = false, patches = patches)

    fun _export_zip_patch(preset: EditorExportPreset, debug: Boolean, path: String, patches: PackedStringArray, flags: Long): Long =
        requestedProbeError ?: exportDataOnly(preset, debug, path, zip = true, patches = patches)

    private fun exportDataOnly(
        preset: EditorExportPreset, debug: Boolean, path: String, zip: Boolean, patches: PackedStringArray? = null,
    ): Long {
        val kind = if (zip) "zip" else "pack"
        val expectedSuffix = if (zip) ".zip" else ".pck"
        val result = if (!hasPackFeature(preset) || !path.endsWith(expectedSuffix)) {
            GodotError.ERR_INVALID_PARAMETER.value
        } else {
            saveDataArchive(preset, debug, path, zip, patch = patches != null)
        }
        val operation = if (patches == null) kind else kind + "_patch"
        val bases = if (patches == null) "" else ":bases=" + patches.values.size
        PipelineLog.note("custom_platform:data:$operation:debug=$debug:result=$result$bases")
        return result
    }

    private fun saveDataArchive(preset: EditorExportPreset, debug: Boolean, path: String, zip: Boolean, patch: Boolean = false): Long {
        val kind = when {
            zip && patch -> EditorExportArchiveKind.ZIP_PATCH
            patch -> EditorExportArchiveKind.PACK_PATCH
            zip -> EditorExportArchiveKind.ZIP
            else -> EditorExportArchiveKind.PACK
        }
        return when (val archive = saveProjectArchive(preset, debug, path, kind)) {
            is EditorExportArchiveResult.Saved -> GodotError.OK.value
            is EditorExportArchiveResult.Failed -> archive.error.value
        }
    }

    private fun templatePath(): String =
        OS.getEnvironment("GODOT_KOTLIN_CUSTOM_MACOS_TEMPLATE").ifBlank {
            findExportTemplate("macos.zip")["path"] as? String ?: ""
        }

    private fun variantLibrary(debug: Boolean): String {
        val variant = if (debug) "debug" else "release"
        return "res://addons/godot-kotlin/bin/$variant/libgodot_kotlin_binding.dylib"
    }

    private fun hasResourceSelection(preset: EditorExportPreset): Boolean =
        preset.getExportFilter() != EditorExportPreset.ExportFilter.EXPORT_ALL_RESOURCES ||
            preset.getIncludeFilter().isNotEmpty() || preset.getExcludeFilter().isNotEmpty()

    private fun mainScenePath(preset: EditorExportPreset): String {
        val path = preset.getProjectSetting(StringName("application/run/main_scene")) as? String ?: return ""
        return if (path.startsWith("uid://")) {
            val id = ResourceUID.textToId(path)
            if (id < 0 || !ResourceUID.hasId(id)) "" else ResourceUID.getIdPath(id)
        } else path
    }

    private fun standaloneProblem(preset: EditorExportPreset, debug: Boolean): String? {
        val template = templatePath()
        return when {
            !OS.hasFeature("macos") || !OS.hasFeature("arm64") ->
                "Kotlin standalone apps require an Apple Silicon macOS editor."
            presetFeatures(preset) != setOf("kotlin_pack", "kotlin_macos_app") ||
                preset.isDedicatedServer() || preset.getEncryptPck() || preset.getEncryptDirectory() ||
                preset.getPatches().isNotEmpty() || preset.getScriptExportMode() != EditorExportPreset.ScriptExportMode.BINARY_TOKENS_COMPRESSED ->
                "Kotlin standalone apps require the default script export mode, and no extra features, encryption or patches."
            hasResourceSelection(preset) &&
                !ClassDB.classHasMethod(StringName("EditorExportPlatform"), StringName("copy_resource_selection_to_preset")) ->
                "Kotlin standalone apps require export all resources on stock Godot. Filtered export requires the resource selection patch."
            mainScenePath(preset).isBlank() ->
                "Kotlin standalone apps require a project main scene."
            !template.endsWith(".zip") || !FileAccess.fileExists(template) ->
                "Kotlin standalone apps require the official Godot 4.8-stable macos.zip template."
            !FileAccess.fileExists("res://addons/godot-kotlin/godot_kotlin.gdextension") ||
                !FileAccess.fileExists(variantLibrary(debug)) ->
                "Kotlin standalone app runtime is missing: ${variantLibrary(debug)} or its extension manifest."
            else -> null
        }
    }

    private fun exportStandalone(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): GodotError {
        standaloneProblem(preset, debug)?.let { return standaloneError(GodotError.ERR_UNCONFIGURED, it) }
        val template = templatePath()
        // SHA-256 of templates/macos.zip inside the verified archive in tools.lock.json.
        if (FileAccess.getSha256(template) != "f96640cbbf5c126cd32f021459a08635e184aa04a7d98aabf10cbaec97946197") {
            return standaloneError(GodotError.ERR_INVALID_DATA, "Kotlin standalone app template SHA-256 mismatch.")
        }
        val output = ProjectSettings.globalizePath(path)
        if (!output.startsWith("/") || !output.substringAfterLast('/').endsWith(".app")) {
            return standaloneError(GodotError.ERR_FILE_BAD_PATH, "Choose an absolute .app destination.")
        }
        val parent = output.substringBeforeLast('/').ifEmpty { "/" }
        val name = output.substringAfterLast('/')
        val target = DirAccess.open(this, parent)
            ?: return standaloneError(GodotError.ERR_FILE_BAD_PATH, "The app destination directory does not exist.")
        try {
            if (target.fileExists(name) || target.dirExists(name) || target.isLink(name)) {
                return standaloneError(GodotError.ERR_ALREADY_EXISTS, "The app destination already exists: $output")
            }
            val staging = "$parent/.godot-kotlin-app-${OS.getProcessId()}-${Time.getTicksUsec()}"
            val created = DirAccess.makeDirAbsolute(staging)
            if (created != GodotError.OK) return standaloneError(created, "Could not stage the app in $parent.")
            try {
                val stagedApp = "$staging/$name"
                val filtered = hasResourceSelection(preset)
                val exported = exportWithMacPreset(if (filtered) preset else null, debug, template, stagedApp, flags)
                if (exported != GodotError.OK) {
                    return standaloneError(exported, "The native macOS exporter failed (${exported.value}).")
                }
                val runtime = inspectStandalone(stagedApp, if (filtered) mainScenePath(preset) else null)
                if ("error" in runtime) return standaloneError(GodotError.ERR_INVALID_DATA, runtime.getValue("error"))
                // Reserve the name atomically so concurrent exporters cannot overwrite each other's app.
                val reserved = DirAccess.makeDirAbsolute(output)
                if (reserved != GodotError.OK) return standaloneError(reserved, "Could not reserve the app destination: $output")
                val moved = DirAccess.renameAbsolute(stagedApp, output)
                if (moved != GodotError.OK) {
                    DirAccess.removeAbsolute(output)
                    return standaloneError(moved, "Could not publish the staged app at $output.")
                }
                PipelineLog.note("custom_platform:standalone:debug=$debug:result=0")
                return GodotError.OK
            } finally {
                if (!removeStaging(staging)) {
                    addMessage(EditorExportPlatform.ExportMessageType.WARNING,
                        "Kotlin Standalone", "Could not remove staging directory: $staging")
                }
            }
        } finally {
            target.release()
        }
    }

    // The editor Tools action and the exporter check the same on-disk bundle before using it.
    fun inspect_standalone(path: String): Map<String, String> = inspectStandalone(path, null)

    private fun inspectStandalone(path: String, mainScene: String?): Map<String, String> {
        val contents = "$path/Contents"
        val infoPath = "$contents/Info.plist"
        val library = "$contents/Frameworks/libgodot_kotlin_binding.dylib"
        if (!path.endsWith(".app") || !FileAccess.fileExists(infoPath) || !FileAccess.fileExists(library) ||
            !DirAccess.dirExistsAbsolute("$contents/MacOS") || !DirAccess.dirExistsAbsolute("$contents/Resources")) {
            return mapOf("error" to "The standalone app is missing its bundle, pack or Kotlin runtime: $path")
        }
        val info = FileAccess.getFileAsString(infoPath)
        val identifier = Regex("<key>CFBundleIdentifier</key>\\s*<string>org\\.godotkotlin\\.standalone</string>")
        val executables = DirAccess.getFilesAt("$contents/MacOS")
        val packs = DirAccess.getFilesAt("$contents/Resources").filter { it.endsWith(".pck") }
        if (!identifier.containsMatchIn(info) || executables.size != 1 || packs.size != 1) {
            return mapOf("error" to "The app is not a Kotlin Pack standalone bundle: $path")
        }
        val executable = "$contents/MacOS/${executables.single()}"
        // A valid bundle seal can cover a non-code file called .dylib. Check the actual native headers.
        if (!isArm64MachO(executable, 2L) || !isArm64MachO(library, 6L)) {
            return mapOf("error" to "The standalone app requires a thin arm64 executable and Kotlin dylib: $path")
        }
        val pack = FileAccess.open(this, "$contents/Resources/${packs.single()}", FileAccess.ModeFlags.READ)
        val validPack = pack?.let {
            try {
                it.getLength() >= 32L && it.get32() == 0x43504447L // GDPC
            } finally {
                it.release()
            }
        } ?: false
        if (!validPack) return mapOf("error" to "The standalone app contains an invalid PCK: $path")
        if (mainScene != null && !packContainsScene("$contents/Resources/${packs.single()}", mainScene)) {
            return mapOf("error" to "Kotlin standalone resource selection omits the project main scene: $mainScene")
        }
        if (OS.execute("/usr/bin/codesign", listOf("--verify", "--deep", "--strict", path)) != 0L) {
            return mapOf("error" to "The standalone app failed ad-hoc signature verification: $path")
        }
        return mapOf("executable" to executable, "resources" to "$contents/Resources")
    }

    // Godot 4.8-beta2 writes an unencrypted, non-sparse PCK v4 directory. Inspect the
    // staged pack without mounting it or executing project code in the exporting editor.
    private fun packContainsScene(path: String, mainScene: String): Boolean {
        val pack = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return false
        try {
            val length = pack.getLength()
            if (length < 76L || pack.get32() != 0x43504447L || pack.get32() != 4L) return false
            pack.seek(20L)
            if (pack.get32() and 5L != 0L) return false // Encrypted directory or sparse bundle.
            pack.seek(32L)
            val offset = pack.get64()
            if (offset !in 72L..(length - 4L)) return false
            pack.seek(offset)
            val count = pack.get32()
            if (count > (length - pack.getPosition()) / 40L) return false
            val plain = mainScene.removePrefix("res://")
            val names = listOf(plain, "$plain.remap").map { it.encodeToByteArray().toList() }
            for (index in 0L until count) {
                if (length - pack.getPosition() < 40L) return false
                val size = pack.get32()
                if (size <= 0 || size % 4 != 0L || size > length - pack.getPosition() - 36L) return false
                if (names.any { ((it.size.toLong() + 3L) and -4L) == size }) {
                    val bytes = pack.getBuffer(size).map { it.toByte() }
                    if (names.any { bytes.take(it.size) == it && bytes.drop(it.size).all { byte -> byte == 0.toByte() } }) {
                        return true
                    }
                } else {
                    pack.seek(pack.getPosition() + size)
                }
                pack.seek(pack.getPosition() + 36L) // File offset, size, MD5, and flags.
            }
            return false
        } finally {
            pack.release()
        }
    }

    private fun isArm64MachO(path: String, fileType: Long): Boolean {
        val file = FileAccess.open(this, path, FileAccess.ModeFlags.READ) ?: return false
        try {
            if (file.getLength() < 32L || file.get32() != 0xfeedfacfL || file.get32() != 0x0100000cL) return false
            file.seek(12L) // Skip the CPU subtype; the next word is Mach-O filetype.
            return file.get32() == fileType
        } finally {
            file.release()
        }
    }

    private fun exportWithMacPreset(
        selection: EditorExportPreset?, debug: Boolean, template: String, output: String, flags: Long,
    ): GodotError {
        val nativeOwner = Godot.instantiateRef("EditorExportPlatformMacOS", this)
        try {
            val native = nativeOwner.asEditorExportPlatform()
            val nativePreset = native.createPreset(this)
                ?: return standaloneError(GodotError.ERR_CANT_CREATE, "Could not create the native macOS export preset.")
            try {
                if (selection != null &&
                    native.call(StringName("copy_resource_selection_to_preset"), selection, nativePreset) != true) {
                    return standaloneError(GodotError.ERR_INVALID_DATA, "Could not copy the Kotlin standalone resource selection.")
                }
                val options = mapOf(
                    "binary_format/architecture" to "arm64",
                    "application/bundle_identifier" to "org.godotkotlin.standalone",
                    "debug/export_console_wrapper" to 0L,
                    "codesign/codesign" to 3L,
                    "codesign/identity" to "-",
                    (if (debug) "custom_template/debug" else "custom_template/release") to template,
                )
                for ((option, value) in options) nativePreset.call(StringName("set"), StringName(option), value)
                // The custom platform already notified editor plugins for this export.
                val result = native.exportProject(nativePreset, debug, output, EditorExportPlatform.DebugFlags(flags), notify = false)
                for (i in 0L until native.getMessageCount()) {
                    addMessage(native.getMessageType(i), native.getMessageCategory(i), native.getMessageText(i))
                }
                return if (result == GodotError.OK &&
                    native.getWorstMessageType() == EditorExportPlatform.ExportMessageType.ERROR) {
                    GodotError.FAILED
                } else result
            } finally {
                nativePreset.release()
            }
        } finally {
            nativeOwner.release()
        }
    }

    private fun standaloneError(code: GodotError, message: String): GodotError {
        addMessage(EditorExportPlatform.ExportMessageType.ERROR, "Kotlin Standalone", message)
        PipelineLog.note("custom_platform:standalone:reject:$message")
        return code
    }

    private fun removeStaging(path: String): Boolean {
        val dir = DirAccess.open(this, path) ?: return false
        try {
            dir.includeHidden = true
            for (file in dir.getFiles()) if (dir.remove(file) != GodotError.OK) return false
            for (child in dir.getDirectories()) {
                if (dir.isLink(child)) {
                    if (dir.remove(child) != GodotError.OK) return false
                } else if (!removeStaging("$path/$child")) return false
            }
        } finally {
            dir.release()
        }
        return DirAccess.removeAbsolute(path) == GodotError.OK
    }

    fun packed_strings_echo(value: PackedStringArray): PackedStringArray = value
    fun kotlin_state(): String = "script=KotlinCustomExportPlatform"
}
