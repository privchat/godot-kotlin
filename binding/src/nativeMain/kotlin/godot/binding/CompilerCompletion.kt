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
import godot.api.ScriptEditor
import godot.api.ScriptEditorBase
import godot.api.Time
import godot.api.asCodeEditOrNull

internal const val COMPILER_COMPLETION_MARKER = "__godot_kotlin_editor_receiver_42"

internal data class CompilerMember(
    val kind: Long,
    val name: String,
    val location: CompletionLocation?,
    val indexedDigest: String?,
)

internal data class CompilerReceiver(
    val className: String,
    val nullable: Boolean,
    val sourceClass: Boolean,
    val members: List<CompilerMember>,
) {
    fun usable(target: CompletionTarget): Boolean = !nullable || target.safeCall

    fun memberTable(target: CompletionTarget): ScriptClass? =
        if (!usable(target) || sourceClass) null else generatedScriptPaths.values.singleOrNull { it.qualifiedName == className }

    fun location(target: CompletionTarget, symbol: String): CompletionLocation? {
        if (!usable(target)) return null
        val candidates = members.filter { it.name == symbol }.map { member ->
            val location = member.location
            if (location != null && member.indexedDigest != null &&
                FileAccess.getSha256(location.path) != member.indexedDigest) null else location
        }.distinct()
        if (candidates.size > 1) return null
        return candidates.singleOrNull() ?: memberTable(target)?.completionLocation(symbol)
    }
}

/** Main-thread coordinator for the opt-in, isolated Kotlin/Native K2 editor tool. */
internal object CompilerCompletion {
    private data class Overlay(val path: String, val source: String)
    private data class Request(val path: String, val source: String, val editorId: Long, val overlays: List<Overlay>)
    private data class Job(val request: Request, val directory: String, val pid: Long, val startedAt: Long)
    private data class Result(val request: Request, val receiver: CompilerReceiver?, val indexedAt: Long = Time.getTicksMsec())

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
        val scripts = EditorInterface.getScriptEditor() ?: return null
        val editor = scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull() ?: return null
        val request = Request(path, source, editor.instanceId, overlays(scripts, path, editor.instanceId, source.length))
        result?.takeIf { it.request == request && Time.getTicksMsec() - it.indexedAt < 5_000 }
            ?.let { return it.receiver }
        if (running?.request == request) {
            pending = null
        } else if (running != null) {
            pending = request
        } else {
            start(command, request)
        }
        return null
    }

    private fun overlays(scripts: ScriptEditor, activePath: String, activeEditor: Long, sourceLength: Int): List<Overlay> {
        val dirty = scripts.getUnsavedFiles().filter { it != activePath && it.startsWith("res://") && it.endsWith(".kt") }.toSet()
        if (dirty.isEmpty() || dirty.size > 8) return emptyList()
        val editorIds = objectIds(scripts, "get_open_script_editors") { it }
        val paths = objectIds(scripts, "get_open_scripts") { id ->
            EngineCall.string(id, "Resource", "get_path", 201670096L, 0)
        }
        // Both lists follow the same tab order in the pinned editor, but the resource list omits
        // plain-text tabs. Check cardinality and the current path-to-editor pair before using it.
        if (paths.size != editorIds.size || paths.distinct().size != paths.size) return emptyList()
        val editors = paths.zip(editorIds).toMap()
        fun base(path: String): CodeEdit? = editors[path]?.let {
            ScriptEditorBase().also { tab -> tab.instanceId = it }.getBaseEditor()?.asCodeEditOrNull()
        }
        if (base(activePath)?.instanceId != activeEditor) return emptyList()
        val result = mutableListOf<Overlay>()
        var total = sourceLength
        for (path in dirty.sorted()) {
            val editor = base(path) ?: return emptyList()
            val source = editor.text
            total += source.length
            if (total > 256_000 || source.contains(COMPILER_COMPLETION_MARKER)) return emptyList()
            result += Overlay(path, source)
        }
        return result
    }

    private fun <T> objectIds(scripts: ScriptEditor, method: String, read: (Long) -> T): List<T> {
        var values = emptyList<T>()
        NodeAccess.callGenerated(scripts.instanceId, "ScriptEditor", method, 3995934104L, 0, emptyList()) { value ->
            val elements = (value as? SArg.Items)?.values ?: return@callGenerated
            val ids = elements.map { (it as? CValue.Instance)?.value ?: return@callGenerated }
            values = ids.map(read)
        }
        return values
    }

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
            !writeTextFile(source, request.source) ||
            request.overlays.withIndex().any { (index, overlay) -> !writeTextFile("$directory/overlay-$index.kt", overlay.source) }) {
            cleanup(directory, request.overlays.size)
            return
        }
        val paths = listOf(request.path) + request.overlays.map { it.path }
        val pid = OS.createProcess(command,
            listOf(source, "$directory/answer", ProjectSettings.globalizePath("res://")) + paths)
        if (pid <= 0) {
            cleanup(directory, request.overlays.size)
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
        val receiver = if (FileAccess.fileExists(answer)) parseAnswer(FileAccess.getFileAsString(answer), job.request) else null
        cleanup(job.directory, job.request.overlays.size)
        // Removing the source cancels the host's compiler without signaling a potentially reused PID.
        running = null
        val next = pending
        pending = null
        if (next != null) {
            host?.let { start(it, next) }
            return
        }
        result = Result(job.request, receiver)
        if (receiver == null) return
        val scripts = EditorInterface.getScriptEditor() ?: return
        val editor = scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull() ?: return
        if (editor.instanceId == job.request.editorId &&
            completionTarget(editor.getTextForCodeCompletion())?.compilerSource == job.request.source &&
            overlays(scripts, job.request.path, editor.instanceId, job.request.source.length) == job.request.overlays) {
            editor.requestCodeCompletion(true)
        }
    }

    private fun parseAnswer(text: String, request: Request): CompilerReceiver? {
        val rows = text.trim().lines()
        val header = rows.first().split(' ')
        if (header.size != 3 || header[0].isEmpty() || rows.size > 4353) return null
        val nullable = header[1].toBooleanStrictOrNull() ?: return null
        val sourceClass = header[2].toBooleanStrictOrNull() ?: return null
        val (files, symbolRows) = rows.drop(1).partition { it.startsWith("FILE\t") }
        val indexed = mutableMapOf<String, Pair<String, String>>()
        for (row in files) {
            val fields = row.split('\t')
            if (fields.size != 4) return null
            val (_, id, digest, resource) = fields
            if (!id.matches(Regex("indexed-[0-9]{1,3}\\.kt")) || !digest.matches(Regex("[0-9a-f]{64}")) ||
                !resource.startsWith("res://") || !resource.endsWith(".kt") ||
                resource.removePrefix("res://").split('/').any { it.isEmpty() || it.startsWith('.') } ||
                indexed.put(id, resource to digest) != null) return null
        }
        val members = symbolRows.map { row ->
            val fields = row.split(' ')
            if (fields.size != 4) return null
            val kind = fields[0].toLongOrNull()?.takeIf { it == 1L || it == 4L } ?: return null
            val file = fields[2]
            val line = fields[3].toIntOrNull() ?: return null
            val indexedFile = indexed[file]
            val location = when {
                file == "-" && line == 0 -> null
                file == "buffer.kt" && line > 0 -> CompletionLocation(request.path, line)
                file.startsWith("overlay-") && file.endsWith(".kt") && line > 0 -> {
                    val index = file.removePrefix("overlay-").removeSuffix(".kt").toIntOrNull() ?: return null
                    val path = request.overlays.getOrNull(index)?.path ?: return null
                    CompletionLocation(path, line)
                }
                indexedFile != null && line > 0 -> indexedFile.first.takeIf { it in generatedScriptPaths }
                    ?.let { CompletionLocation(it, line) }
                else -> return null
            }
            CompilerMember(kind, fields[1], location, indexedFile?.second)
        }
        return CompilerReceiver(header[0], nullable, sourceClass, members)
    }

    fun stop() {
        running?.let { cleanup(it.directory, it.request.overlays.size) }
        running = null
        pending = null
        result = null
    }

    private fun cleanup(directory: String, overlayCount: Int) {
        for (name in listOf("buffer.kt", "answer", "answer.partial") + (0 until overlayCount).map { "overlay-$it.kt" }) {
            val path = "$directory/$name"
            if (FileAccess.fileExists(path)) DirAccess.removeAbsolute(path)
        }
        DirAccess.removeAbsolute(directory)
    }
}
