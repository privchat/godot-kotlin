package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.EditorToaster
import godot.api.GodotError
import godot.api.OS
import godot.api.ProjectSettings
import godot.api.ResourceLoader
import godot.api.Time
import godot.api.asConfigFile
import godot.api.asEditorExportPlatform
import godot.api.call
import godot.api.setScript
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinCustomExportPlatformHost : EditorPlugin() {
    private var platform: RefCounted? = null
    private var runMenu: Callable? = null
    private var childPid: Long = 0
    private var runDeadline: Long = 0
    private val runLabel = "Run Kotlin Pack App (Headless)"

    override fun _enter_tree() {
        val created = Godot.instantiateRef("EditorExportPlatformExtension", this)
        try {
            val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_custom_export_platform.kt"))
            try {
                created.setScript(script)
            } finally {
                script.release()
            }
            addExportPlatform(created.asEditorExportPlatform())
            platform = created
        } finally {
            if (platform == null) created.release()
        }
        setProcess(false)
        if (OS.hasFeature("macos") && OS.hasFeature("arm64")) {
            // The editor calls Tools menu actions with no Variant arguments.
            val menu = Godot.makeCallableArgs(this, "custom_app_run") { runExistingApp() }
            runMenu = menu
            addToolMenuItem(runLabel, menu)
        }
        PipelineLog.note("custom_platform:register:${created.instanceId}")
    }

    override fun _exit_tree() {
        setProcess(false)
        if (childPid > 0 && OS.isProcessRunning(childPid)) OS.kill(childPid)
        childPid = 0
        runMenu?.let {
            removeToolMenuItem(runLabel)
            it.release()
        }
        runMenu = null
        val registered = platform ?: return
        platform = null
        try {
            removeExportPlatform(registered.asEditorExportPlatform())
        } finally {
            registered.release()
        }
        PipelineLog.note("custom_platform:unregister")
    }

    override fun _process(delta: Double) {
        if (childPid <= 0) return
        if (!OS.isProcessRunning(childPid)) {
            val exit = OS.getProcessExitCode(childPid)
            PipelineLog.note("custom_platform:tool_run:exit=$exit")
            reportRun("Kotlin Pack App exited with code $exit.", exit != 0L)
        } else if (Time.getTicksMsec() >= runDeadline) {
            OS.kill(childPid)
            PipelineLog.note("custom_platform:tool_run:timeout")
            reportRun("Kotlin Pack App exceeded its headless run timeout.", true)
        } else {
            return
        }
        childPid = 0
        setProcess(false)
    }

    private fun configuredAppPath(): String? {
        val owned = Godot.instantiateRef("ConfigFile", this)
        try {
            val config = owned.asConfigFile()
            if (config.load("res://export_presets.cfg") != GodotError.OK) return null
            val presetName = config.getValue("runnable_presets", "Kotlin Pack", "") as? String
            if (presetName.isNullOrBlank()) return null
            val section = config.getSections().singleOrNull {
                it.startsWith("preset.") && it.substringAfter("preset.").toIntOrNull() != null &&
                    config.getValue(it, "platform", "") == "Kotlin Pack" && config.getValue(it, "name", "") == presetName
            } ?: return null
            val features = (config.getValue(section, "custom_features", "") as? String).orEmpty()
                .split(",").map { it.trim() }.filter { it.isNotEmpty() }.toSet()
            if (features != setOf("kotlin_pack", "kotlin_macos_app")) return null
            val path = config.getValue(section, "export_path", "") as? String ?: return null
            if (!path.endsWith(".app")) return null
            return if (path.startsWith("/")) path else
                ProjectSettings.globalizePath(if (path.startsWith("res://")) path else "res://$path")
        } finally {
            owned.release()
        }
    }

    private fun runExistingApp() {
        if (childPid > 0) {
            rejectRun("A Kotlin Pack App run is already active.")
            return
        }
        val app = configuredAppPath()
        if (app == null) {
            rejectRun("Set a runnable Kotlin Pack standalone preset with an existing .app export path.")
            return
        }
        val runtime = platform?.call(StringName("inspect_standalone"), app) as? Map<*, *>
        val executable = runtime?.get("executable") as? String
        val resources = runtime?.get("resources") as? String
        if (executable == null || resources == null) {
            rejectRun(runtime?.get("error") as? String ?: "The configured Kotlin Pack App could not be validated.")
            return
        }
        // Official release templates reject project-path overrides. Start outside the source tree and
        // let the app locate its bundled PCK as it does when run directly.
        val launched = OS.createProcess("/usr/bin/env",
            listOf("-C", resources, executable, "--headless", "--quit-after", "300"))
        if (launched <= 0) {
            rejectRun("Could not launch the Kotlin Pack App executable.")
            return
        }
        childPid = launched
        runDeadline = Time.getTicksMsec() + 30_000
        setProcess(true)
        PipelineLog.note("custom_platform:tool_run:start")
        reportRun("Started Kotlin Pack App headlessly.", false)
    }

    private fun rejectRun(message: String) {
        PipelineLog.note("custom_platform:tool_run:reject:$message")
        reportRun(message, true)
    }

    private fun reportRun(message: String, error: Boolean) {
        val severity = if (error) EditorToaster.Severity.ERROR else EditorToaster.Severity.INFO
        EditorInterface.getEditorToaster()?.pushToast(message, severity)
    }

    fun kotlin_state(): String = "script=KotlinCustomExportPlatformHost"
}
