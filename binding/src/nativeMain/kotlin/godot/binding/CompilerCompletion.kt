@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.api.CodeEdit
import godot.api.DirAccess
import godot.api.EditorInterface
import godot.api.Engine
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.OS
import godot.api.ProjectSettings
import godot.api.Time
import godot.api.asCodeEditOrNull

internal const val COMPILER_COMPLETION_MARKER = "__godot_kotlin_editor_receiver_42"

internal data class CompilerReceiver(val className: String, val nullable: Boolean) {
    fun memberTable(target: CompletionTarget): ScriptClass? =
        if (nullable && !target.safeCall) null else generatedScriptPaths.values.singleOrNull { it.qualifiedName == className }
}

/** Main-thread coordinator for the opt-in, isolated Kotlin/Native K2 editor tool. */
internal object CompilerCompletion {
    private data class Request(val path: String, val source: String, val editorId: Long)
    private data class Job(val request: Request, val directory: String, val pid: Long, val startedAt: Long)
    private data class Result(val request: Request, val receiver: CompilerReceiver?)

    // The executable is selected by the launch environment, never by a project setting.
    private val host by lazy { OS.getEnvironment("GODOT_KOTLIN_COMPLETION_HOST").takeIf { it.startsWith('/') } }
    private var running: Job? = null
    private var pending: Request? = null
    private var result: Result? = null
    private var sequence = 0L

    fun typeOf(path: String?, target: CompletionTarget): CompilerReceiver? {
        if (!MainThread.isCurrent() || path == null || !path.startsWith("res://") || !path.endsWith(".kt")) return null
        val source = target.compilerSource ?: return null
        val command = host ?: return null
        if (!Engine.isEditorHint()) return null
        val editor = currentEditor() ?: return null
        val request = Request(path, source, editor.instanceId)
        result?.takeIf { it.request == request }?.let { return it.receiver }
        if (running?.request == request) {
            pending = null
        } else if (running != null) {
            pending = request
        } else {
            start(command, request)
        }
        return null
    }

    private fun currentEditor(): CodeEdit? =
        EditorInterface.getScriptEditor()?.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull()

    private fun start(command: String, request: Request) {
        if (!FileAccess.fileExists(command)) {
            result = Result(request, null)
            return
        }
        val startedAt = Time.getTicksMsec()
        val directory = ProjectSettings.globalizePath("user://.kotlin-completion-${OS.getProcessId()}-$startedAt-${sequence++}")
        if (DirAccess.makeDirAbsolute(directory) != GodotError.OK) return
        val source = "$directory/buffer.kt"
        // Protect the unsaved text before writing any of it. The helper uses only this directory and a
        // throwaway compiler output directory of its own.
        if (FileAccess.setUnixPermissions(directory, FileAccess.UnixPermissionFlags(448L)) != GodotError.OK ||
            !writeTextFile(source, request.source)) {
            cleanup(directory)
            return
        }
        val pid = OS.createProcess(command, listOf(source, "$directory/answer"))
        if (pid <= 0) {
            cleanup(directory)
            result = Result(request, null)
            return
        }
        running = Job(request, directory, pid, startedAt)
    }

    fun tick() {
        val job = running ?: return
        val answer = "${job.directory}/answer"
        val runningProcess = OS.isProcessRunning(job.pid)
        if (runningProcess && Time.getTicksMsec() - job.startedAt < 20_000) return
        val receiver = if (FileAccess.fileExists(answer)) parseAnswer(FileAccess.getFileAsString(answer)) else null
        cleanup(job.directory)
        // The supported host cancels its compiler when the request source disappears. Kill a
        // helper that ignored its own deadline only after removing the request data.
        if (runningProcess) OS.kill(job.pid)
        running = null
        val next = pending
        pending = null
        if (next != null) {
            host?.let { start(it, next) }
            return
        }
        result = Result(job.request, receiver)
        if (receiver == null) return
        val editor = currentEditor() ?: return
        if (editor.instanceId == job.request.editorId &&
            completionTarget(editor.getTextForCodeCompletion())?.compilerSource == job.request.source) {
            editor.requestCodeCompletion(true)
        }
    }

    private fun parseAnswer(text: String): CompilerReceiver? {
        val fields = text.trim().split(' ')
        if (fields.size != 2 || fields[0].isEmpty()) return null
        val nullable = fields[1].toBooleanStrictOrNull() ?: return null
        return CompilerReceiver(fields[0], nullable)
    }

    fun stop() {
        running?.let { cleanup(it.directory) }
        running = null
        pending = null
        result = null
    }

    private fun cleanup(directory: String) {
        for (name in listOf("buffer.kt", "answer", "answer.partial")) {
            val path = "$directory/$name"
            if (FileAccess.fileExists(path)) DirAccess.removeAbsolute(path)
        }
        DirAccess.removeAbsolute(directory)
    }
}
