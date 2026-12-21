@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class, kotlin.io.encoding.ExperimentalEncodingApi::class)

package godot.binding

import godot.api.AcceptDialog
import godot.api.CodeEdit
import godot.api.Control
import godot.api.DirAccess
import godot.api.DisplayServer
import godot.api.EditorInterface
import godot.api.EditorSettings
import godot.api.Engine
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.StringName
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Label
import godot.api.OS
import godot.api.PanelContainer
import godot.api.ProjectSettings
import godot.api.ResourceLoader
import godot.api.ScriptEditor
import godot.api.ScriptEditorBase
import godot.api.Time
import godot.api.TextServer
import godot.gdext.GDEXTENSION_CALL_OK
import godot.gdext.GDExtensionCallError
import godot.api.asCodeEditOrNull
import godot.scripting.SignalArgs
import godot.scripting.Vector2
import godot.scripting.Vector2i
import kotlinx.cinterop.alloc
import kotlinx.cinterop.invoke
import kotlinx.cinterop.memScoped
import kotlinx.cinterop.ptr
import kotlin.io.encoding.Base64

internal const val COMPILER_COMPLETION_MARKER = "__godot_kotlin_editor_receiver_42"
internal const val CALLABLE_REFERENCE_COMPLETION_MARKER = "__godot_kotlin_editor_reference_42"
internal const val BARE_EXPRESSION_COMPLETION_MARKER = "__godot_kotlin_editor_value_42"
internal const val TEMPLATE_MEMBER_COMPLETION_MARKER = "__godot_kotlin_editor_template_member_42"
internal const val QUOTED_ARGUMENT_COMPLETION_MARKER = "__godot_kotlin_editor_quoted_label_42"
internal const val ANNOTATION_COMPLETION_MARKER = "__godot_kotlin_editor_annotation_42"

private const val COMPILED_LOOKUP_SOURCE_LIMIT = 256_000

private fun String.sha256ForCompiledLookup(): String? = memScoped {
    if ('\u0000' in this@sha256ForCompiledLookup) return null
    val call = Gd.variantCall ?: return null
    val input = VariantSlot.uninitialized(this)
    if (!variantWriteString(input.pointer, this@sha256ForCompiledLookup.replace("\r\n", "\n"))) return null
    input.markConstructed()
    val result = VariantSlot.uninitialized(this)
    val error = alloc<GDExtensionCallError>()
    try {
        // variant_call constructs its return Variant even when the method refuses.
        call.invoke(input.pointer, cachedStringName("sha256_text").address, null, 0, result.pointer, error.ptr)
        result.markConstructed()
        return if (error.error == GDEXTENSION_CALL_OK) variantText(result.pointer) else null
    } finally {
        result.destroy()
        input.destroy()
    }
}

internal data class CompilerMember(
    val kind: Long,
    val name: String,
    val location: CompletionLocation?,
    val indexedDigest: String?,
    val sourceSnapshot: String?,
) {
    val isLibrarySource: Boolean get() = location?.path?.let {
        it.startsWith("stdlib/") || it.startsWith("library/")
    } == true

    fun currentLocation(): CompletionLocation? = location?.takeIf {
        indexedDigest == null || (FileAccess.fileExists(it.path) && FileAccess.getSha256(it.path) == indexedDigest)
    }
}

internal data class CompilerReceiver(
    val className: String,
    val nullable: Boolean,
    val sourceClass: Boolean,
    val members: List<CompilerMember>,
    val requiresVerification: Boolean,
    val incompleteIndex: Boolean,
    val attachedLibrary: Boolean,
) {
    fun usable(target: CompletionTarget): Boolean = !nullable || target.safeCall

    fun indexedMembersAreCurrent(): Boolean = members.asSequence()
        .filter { it.indexedDigest != null }
        .distinctBy { it.location?.path }
        .all { it.currentLocation() != null }

    fun memberTable(target: CompletionTarget): ScriptClass? =
        if (!usable(target) || sourceClass) null else generatedScriptPaths.values.singleOrNull { it.qualifiedName == className }

    fun location(target: CompletionTarget, symbol: String): CompletionLocation? {
        if (!usable(target)) return null
        val candidates = members.filter { it.name == symbol }.map { member ->
            member.currentLocation()?.takeIf {
                !member.isLibrarySource && (member.indexedDigest == null || it.path in generatedScriptPaths)
            }
        }.distinct()
        if (candidates.size > 1) return null
        return candidates.singleOrNull() ?: memberTable(target)?.completionLocation(symbol)
    }
}

/** Main-thread coordinator for the opt-in, isolated Kotlin/Native K2 editor tool. */
internal object CompilerCompletion {
    private data class Overlay(val path: String, val source: String)
    private data class Request(
        val path: String,
        val source: String,
        val editorId: Long,
        val scriptId: Long,
        val overlays: List<Overlay>,
        val lookup: CompilerLookup?,
        val prefix: String,
        val hover: Boolean,
        val hoverRevision: Long,
    ) {
        val isExactCompletion: Boolean
            get() = lookup == null && (CALLABLE_REFERENCE_COMPLETION_MARKER in source ||
                BARE_EXPRESSION_COMPLETION_MARKER in source || ANNOTATION_COMPLETION_MARKER in source ||
                QUOTED_ARGUMENT_COMPLETION_MARKER in source || TEMPLATE_MEMBER_COMPLETION_MARKER in source ||
                (prefix.isEmpty() && COMPILER_COMPLETION_MARKER in source))

        val isOrdinaryCompletion: Boolean
            get() = lookup == null && !isExactCompletion

        fun matchesEditor(editorId: Long, hoverRevision: Long): Boolean =
            this.editorId == editorId && (!hover || this.hoverRevision == hoverRevision)

        fun covers(other: Request): Boolean =
            copy(prefix = other.prefix) == other && other.prefix.startsWith(prefix) &&
                (prefix == other.prefix || !isExactCompletion)
    }
    private data class Verification(
        val receiver: CompilerReceiver,
        val digest: String,
        val cache: Result?,
        val refreshOnFailure: Boolean,
        val deliveryCheck: DeliveryCheck?,
        val checkingDelivery: Boolean = false,
    )
    private enum class DeliveryCheck(val stamp: String, val recheck: String) {
        SOURCE("source-stamp", "--source-scope-only"),
        ATTACHMENT("attachment-stamps", "--attachment-identities-only"),
    }
    private data class Job(
        val request: Request, val directory: String, val pid: Long, val startedAt: Long,
        val verification: Verification? = null,
    )
    private data class Result(
        val request: Request,
        val receiver: CompilerReceiver?,
        val sealedAnswer: String? = null,
        val indexedAt: Long = Time.getTicksMsec(),
    )
    private data class HoverTooltip(
        val editor: CodeEdit, val panel: PanelContainer, val label: Label, val lookup: CompilerLookup,
        val version: Long, val scriptId: Long, val path: String,
    )
    private data class HoverBinding(
        val editor: CodeEdit, val connection: Long, val filesystemConnection: Long, val wasEnabled: Boolean,
    )
    private data class SymbolEvent(val path: String, val code: String, val symbol: String)

    // The executable is selected by the launch environment, never by a project setting.
    private val host by lazy { OS.getEnvironment("GODOT_KOTLIN_COMPLETION_HOST").takeIf { it.startsWith('/') } }
    private val compilerDeadline by lazy {
        when {
            OS.getEnvironment("GODOT_KOTLIN_COMPLETION_SLOW_HOST") == "authored" -> 45_000
            OS.getEnvironment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") != "1" -> 20_000
            OS.getEnvironment("GODOT_KOTLIN_COMPLETION_SLOW_HOST") == "overlay" -> 120_000
            OS.getEnvironment("GODOT_KOTLIN_COMPLETION_SLOW_HOST") == "1" -> 80_000
            else -> 40_000
        }
    }
    private var running: Job? = null
    private var pending: Request? = null
    private var result: Result? = null
    private var sequence = 0L
    private var connectedEditor = 0L
    private var lookupConnection = -1L
    private var templateConnection = -1L
    private var hoverBinding: HoverBinding? = null
    private var hoverTooltip: HoverTooltip? = null
    private var hoverRevision = 0L
    private var navigation: Request? = null
    private var replaying: Job? = null
    private var sourceViewer: Pair<AcceptDialog, CodeEdit>? = null

    fun canResolveLookup(): Boolean = host != null && usesBuiltinKotlinEditor()

    fun needsExactCompiledLocation(sourcePath: String?, location: CompletionLocation): Boolean {
        if (sourcePath == null || !MainThread.isCurrent()) return true
        // The generated owner can differ from the receiver's table for inherited members.
        val digest = generatedScriptPaths[location.path]?.sourceDigest?.takeIf { it.isNotEmpty() } ?: return true
        val scripts = EditorInterface.getScriptEditor() ?: return true
        if (sourcePath == location.path) {
            val scriptId = currentScriptId(scripts) ?: return true
            if (scriptPath(scriptId) != sourcePath) return true
            val editor = scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull() ?: return true
            // The actual open editor text owns this same-file coordinate.
            val source = editor.text
            if (source.length > COMPILED_LOOKUP_SOURCE_LIMIT) return true
            return source.sha256ForCompiledLookup() != digest
        }
        val relative = location.path.takeIf { it.startsWith("res://") }?.removePrefix("res://") ?: return true
        if (location.path in scripts.getUnsavedFiles()) return true
        val project = canonicalLocalPath(ProjectSettings.globalizePath("res://")) ?: return true
        // This only runs for tentative compiled navigation, never for a completion keystroke.
        val source = readCanonicalLocalText("$project/$relative", maxBytes = COMPILED_LOOKUP_SOURCE_LIMIT) ?: return true
        return source.sha256ForCompiledLookup() != digest || !destinationMatches(scripts, location.path, source)
    }

    fun typeOf(path: String?, target: CompletionTarget, clicked: Boolean = false,
               cachedOnly: Boolean = false, hover: Boolean = false, helperInput: Boolean = false): CompilerReceiver? {
        if (!MainThread.isCurrent() || path == null || !path.startsWith("res://") || !path.endsWith(".kt")) return null
        val source = target.compilerSource ?: return null
        val command = host ?: return null
        if (hover && navigation != null) return null
        if (!Engine.isEditorHint() || !usesBuiltinKotlinEditor()) return null
        val scripts = EditorInterface.getScriptEditor() ?: return null
        val editor = if (helperInput) helperEditor() ?: return null
            else scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull() ?: return null
        val scriptId = if (helperInput) 0L else currentScriptId(scripts) ?: return null
        if (helperInput) {
            if (helperPath() != path || path in generatedScriptPaths || editor.instanceId != helperId) return null
        } else if (scriptPath(scriptId) != path) return null
        // Godot replaces the rest of its string rather than the current word when the caret is in a delimiter.
        if (QUOTED_ARGUMENT_COMPLETION_MARKER in source &&
            (editor.getCaretCount() != 1L || editor.hasSelection() ||
                editor.isInString(editor.getCaretLine(), editor.getCaretColumn()) != -1L)) return null
        val buffers = overlays(scripts, path, editor.instanceId, source.length) ?: return null
        val request = Request(path, source, editor.instanceId, scriptId, buffers, target.compilerLookup,
            if (target.compilerLookup == null) target.prefix else "", hover, if (hover) hoverRevision else 0L)
        val replay = replaying?.takeIf { it.request == request }
        var reusable: Result? = null
        // Only the synchronous callback for this job may bypass the warm-cache lease.
        // An ordinary requery still uses the lease even when the text is identical.
        result?.takeIf { it.request.covers(request) && (replay != null || Time.getTicksMsec() - it.indexedAt < 5_000) }
            ?.let { cached ->
                // Verified answers can only replay inside the delivery callback.
                // A sealed ordinary result can ask for another receipt without repeating compilation.
                val receiver = cached.receiver
                if ((receiver?.requiresVerification != true || replay != null) &&
                    (!request.isExactCompletion || replay != null) &&
                    (request.lookup != null || receiver?.indexedMembersAreCurrent() != false)
                ) {
                    val member = cached.receiver?.members?.singleOrNull()
                    if (request.lookup != null && member != null &&
                        !indexedDestinationMatches(scripts, member)) return null
                    // Validation can itself take time on a large document. Keep the original job deadline.
                    if (replay != null && Time.getTicksMsec() - replay.startedAt >= compilerDeadline) return null
                    if (clicked && member != null) previewSource(member, request)
                    if (hover && member != null) {
                        member.currentLocation()?.let { showHover(editor, request, it, member) }
                    }
                    return cached.receiver
                }
                if (!cachedOnly && replay == null && request.isOrdinaryCompletion && cached.sealedAnswer != null) {
                    reusable = cached
                }
                result = null
            }
        if (cachedOnly) return null
        if (clicked) navigation = request
        running?.let { job ->
            val active = job.request
            // An older snapshot from this tab cannot supply options for changed text or overlays.
            // Same-snapshot requests still coalesce, and completion cannot displace symbol navigation.
            val obsoleteCompletion = active.lookup == null && request.lookup == null &&
                navigation == null && pending?.lookup == null &&
                active.editorId == request.editorId && active.scriptId == request.scriptId && active.path == request.path &&
                (active.source != request.source || active.overlays != request.overlays)
            // A new explicit destination replaces the old lookup; identical clicks still coalesce.
            val supersededLookup = clicked && !active.covers(request)
            if (supersededLookup || obsoleteCompletion) {
                // Removing the snapshot lets the host cancel cooperatively.
                cleanup(job.directory, active.overlays.size)
                running = null
                pending = null
            }
        }
        val active = running?.request
        if (active?.covers(request) == true) {
            if (clicked || pending?.lookup == null) pending = null
        } else if (active != null) {
            if (clicked || (navigation == null && (!hover || pending == null) &&
                    (request.lookup != null || (active.lookup == null && pending?.lookup == null)))) pending = request
        } else {
            start(command, request, reusable)
            if (running == null && navigation == request) navigation = null
        }
        return null
    }

    // The project helper window is not a ScriptEditor tab. Read its live CodeEdit
    // on the main thread at request and delivery, never retain the node in a job.
    private fun helperPath() = Engine.getMeta(StringName("godot_kotlin_helper_path"), "") as? String

    private fun helperEditor(): CodeEdit? {
        val id = Engine.getMeta(StringName("godot_kotlin_helper_editor"), 0L) as? Long ?: return null
        if (id == 0L || NodeAccess.pointerOrNull(id) == null || NodeAccess.classNameOf(id) != "CodeEdit") return null
        return CodeEdit.wrap(id)
    }

    private fun overlays(scripts: ScriptEditor, activePath: String, activeEditor: Long, sourceLength: Int): List<Overlay>? {
        val dirty = scripts.getUnsavedFiles().filter { it != activePath && it.startsWith("res://") && it.endsWith(".kt") }.toSet()
        val openHelper = helperPath() ?: return null
        val fromHelper = activePath == openHelper && activeEditor == helperId
        val helper = if (fromHelper) "" else openHelper
        if (helper.isNotEmpty() && (!helper.startsWith("res://") || !helper.endsWith(".kt") ||
                helper == activePath || helper in generatedScriptPaths || helper in dirty)) return null
        if (dirty.isEmpty() && helper.isEmpty()) return emptyList()
        // A disk version can select a different declaration than an unavailable dirty tab.
        if (dirty.size > 8 || (dirty.size == 8 && helper.isNotEmpty())) return null
        val editors = openScriptEditors(scripts) ?: return null
        if (!fromHelper && editors[activePath]?.let(::scriptCodeEdit)?.instanceId != activeEditor) return null
        val result = mutableListOf<Overlay>()
        var total = sourceLength
        if (helper.isNotEmpty()) {
            val source = helperEditor()?.text ?: return null
            total += source.length
            if (total > 256_000 || source.contains(COMPILER_COMPLETION_MARKER)) return null
            result += Overlay(helper, source)
        }
        for (path in dirty.sorted()) {
            val editor = editors[path]?.let(::scriptCodeEdit) ?: return null
            val source = editor.text
            total += source.length
            if (total > 256_000 || source.contains(COMPILER_COMPLETION_MARKER)) return null
            result += Overlay(path, source)
        }
        return result
    }

    private fun openScriptEditors(scripts: ScriptEditor): Map<String, Long>? {
        val editorIds = mutableListOf<Long>()
        for (id in objectIds(scripts, "get_open_script_editors") { it }) {
            when (NodeAccess.classNameOf(id)) {
                "ScriptTextEditor" -> editorIds += id
                "TextEditor" -> Unit
                else -> return null
            }
        }
        val paths = objectIds(scripts, "get_open_scripts") { id ->
            EngineCall.string(id, "Resource", "get_path", 201670096L, 0)
        }
        // In beta3 both lists walk the same tab container order. ScriptTextEditor is created
        // for Scripts and TextEditor for TextFile/JSON, which get_open_scripts omits.
        // Keep refusing if a candidate class, path, or active editor cannot be paired.
        if (paths.size != editorIds.size || paths.distinct().size != paths.size) return null
        return paths.zip(editorIds).toMap()
    }

    private fun scriptCodeEdit(id: Long): CodeEdit? =
        ScriptEditorBase().also { tab -> tab.instanceId = id }.getBaseEditor()?.asCodeEditOrNull()

    private fun destinationMatches(scripts: ScriptEditor, path: String, expected: String?): Boolean {
        val editors = openScriptEditors(scripts) ?: return false
        val destination = editors[path] ?: return cachedDestinationMatches(path, expected)
        val text = scriptCodeEdit(destination)?.text ?: return false
        return destinationTextMatches(text, expected)
    }

    private fun destinationTextMatches(text: String, expected: String?): Boolean =
        expected != null && (text == expected || text == expected.replace("\r\n", "\n"))

    private fun cachedDestinationMatches(path: String, expected: String?): Boolean {
        val table = generatedScriptPaths[path] ?: return false
        var matches = false
        // The native editor loads the target in cache-reuse mode. Read a cached
        // KotlinScript's override while the return Variant keeps it alive.
        // A bound script without an override reads its already-checked disk source.
        NodeAccess.callGenerated(ResourceLoader.instanceId, "ResourceLoader", "get_cached_ref", 1748875256L, 1,
            listOf(SArg.Text(path))) { resource ->
            matches = when (resource) {
                SArg.Nil -> true
                is SArg.Object -> {
                    val pointer = NodeAccess.pointerOrNull(resource.instanceId)
                    pointer != null && scriptClassOf(pointer) === table &&
                        scriptSourceOverrideOf(pointer)?.let { destinationTextMatches(it, expected) } != false
                }
                else -> false
            }
        }
        return matches
    }

    private fun indexedDestinationMatches(scripts: ScriptEditor, member: CompilerMember): Boolean {
        val path = member.location?.path ?: return false
        if (member.indexedDigest == null || path !in generatedScriptPaths) return true
        // A clean tab can still display a previous revision after an external write.
        // The cached editor will use its displayed text when applying the line.
        return destinationMatches(scripts, path, member.sourceSnapshot)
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

    private fun start(command: String, request: Request, cached: Result? = null,
                      startedAt: Long = Time.getTicksMsec()) {
        if (!FileAccess.fileExists(command)) {
            result = Result(request, null)
            return
        }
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
        val cachedReceiver = cached?.receiver
        val cachedAnswer = cached?.sealedAnswer
        if (cachedReceiver != null && cachedAnswer != null) {
            val job = Job(request, directory, 0L, startedAt)
            if (writeTextFile("$directory/answer", cachedAnswer) &&
                beginVerification(command, job, cachedReceiver, cached, refreshOnFailure = true)) return
            cleanup(directory, request.overlays.size)
            start(command, request, startedAt = startedAt)
            return
        }
        val paths = buildList {
            if (request.prefix.isNotEmpty() && request.prefix.length <= 256) add("--prefix=${request.prefix}")
            request.lookup?.let { add("--lookup=${it.start}:${it.end}") }
            add(request.path)
            addAll(request.overlays.map { it.path })
        }
        val pid = OS.createProcess(command,
            listOf(source, "$directory/answer", ProjectSettings.globalizePath("res://")) + paths)
        if (pid <= 0) {
            cleanup(directory, request.overlays.size)
            result = Result(request, null)
            return
        }
        running = Job(request, directory, pid, startedAt)
    }

    private var helperId = 0L
    private var helperCompletion = -1L
    private var helperLookup = -1L

    private fun detachHelper() {
        if (helperCompletion >= 0) CallableBridge.disconnect(helperCompletion)
        if (helperLookup >= 0) CallableBridge.disconnect(helperLookup)
        helperCompletion = -1L
        helperLookup = -1L
        helperId = 0L
    }

    // Stock CodeEdit replaces the surrounding string. Only an explicit plugin
    // request may receive a template range; never submit it to the native popup.
    private fun templateRequest(editor: CodeEdit): String? {
        val request = (editor.getMeta(StringName("godot_kotlin_template_request"), "") as? String)
            ?.takeIf { it.isNotEmpty() } ?: return null
        if (editor.getCaretCount() != 1L || editor.hasSelection()) return null
        return request.takeIf { it == "${editor.getVersion()}:${editor.getCaretLine()}:${editor.getCaretColumn()}" }
    }

    private fun editorTarget(editor: CodeEdit, helper: Boolean): CompletionTarget? {
        val ranges = helper && Engine.getMeta(StringName("godot_kotlin_helper_ranges"), 0L) == editor.instanceId
        val code = editor.getTextForCodeCompletion()
        if (!helper && templateRequest(editor) != null) {
            // Resolve against the proposed replacement, never a chain the user is deleting.
            val tail = editor.getMeta(StringName("godot_kotlin_template_tail"), "") as? String ?: return null
            val query = if (tail.isEmpty()) code else {
                val caret = code.indexOf('\uFFFF')
                if (caret < 0 || code.length > 256_000 || '\n' !in tail || !code.startsWith(tail, caret + 1) ||
                    tail.length > 4096 || tail.count { it == '\n' } >= 64 ||
                    tail.any { it == '\uFFFF' || it.isISOControl() && it !in "\t\n" }) return null
                code.removeRange(caret + 1, caret + 1 + tail.length)
            }
            val target = completionTarget(query, helperRanges = true)
            if (target?.editRange != null && target.compilerOnlyCompletion &&
                target.compilerSource?.let { TEMPLATE_MEMBER_COMPLETION_MARKER in it || BARE_EXPRESSION_COMPLETION_MARKER in it } == true)
                return target
        }
        return completionTarget(code, helperRanges = ranges)
    }

    private fun monitorHelper() {
        val editor = helperEditor()
        if ((editor?.instanceId ?: 0L) == helperId) return
        detachHelper()
        if (editor == null) return
        helperId = editor.instanceId
        helperCompletion = CallableBridge.connectHelperCompletion(helperId) {
            if (editor.instanceId != helperId) return@connectHelperCompletion
            val target = editorTarget(editor, true) ?: return@connectHelperCompletion
            val range = target.editRange
            if (range != null && Engine.getMeta(StringName("godot_kotlin_helper_ranges"), 0L) != helperId) return@connectHelperCompletion
            val answer = typeOf(helperPath(), target, helperInput = true) ?: return@connectHelperCompletion
            if (!answer.usable(target)) return@connectHelperCompletion
            val options = answer.members.filter { it.name.startsWith(target.prefix) && it.name != target.prefix }
                .distinctBy { it.name }.sortedBy { it.name }.take(64)
            val line = editor.getCaretLine()
            val column = editor.getCaretColumn()
            val start = range?.start?.toLong() ?: (column - target.prefix.count { !it.isLowSurrogate() })
            val end = range?.end?.toLong() ?: column
            if (range != null && range.line.toLong() != line) return@connectHelperCompletion
            val edit = "${editor.getVersion()}:$line:$column:$start:$end"
            for (option in options) {
                editor.addCodeCompletionOption(CodeEdit.CodeCompletionKind(option.kind), option.name, option.name, value = edit)
            }
            editor.updateCodeCompletionOptions(true)
        }
        helperLookup = CallableBridge.connectEditorLookup(helperId) { args ->
            if (editor.instanceId != helperId) return@connectEditorLookup
            val symbol = (args.values.getOrNull(0) as? SArg.Text)?.value ?: return@connectEditorLookup
            val row = (args.values.getOrNull(1) as? SArg.Number)?.value ?: return@connectEditorLookup
            val column = (args.values.getOrNull(2) as? SArg.Number)?.value ?: return@connectEditorLookup
            if (row !in 0L until editor.getLineCount() || column !in 0L..editor.getLine(row).length.toLong()) return@connectEditorLookup
            val target = completionTarget(editor.getTextWithCursorChar(row, column), symbol, qualifiedLookup = true)
                ?: return@connectEditorLookup
            if (target.compilerLookup != null) typeOf(helperPath(), target, clicked = true, helperInput = true)
        }
    }

    private fun Request.liveEditorId() = if (scriptId == 0L) helperId else connectedEditor

    private fun monitorEditor() {
        monitorHelper()
        val scripts = EditorInterface.getScriptEditor()
        val editor = scripts?.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull()
        val id = editor?.instanceId ?: 0L
        if (id == connectedEditor) {
            hoverTooltip?.let { tooltip ->
                val scriptId = scripts?.let(::currentScriptId)
                if (scriptId == null || scriptId != tooltip.scriptId || scriptPath(scriptId) != tooltip.path) {
                    invalidateHover()
                }
            }
            return
        }
        if (templateConnection >= 0) CallableBridge.disconnect(templateConnection)
        templateConnection = -1L
        if (lookupConnection >= 0) CallableBridge.disconnect(lookupConnection)
        disconnectHover()
        connectedEditor = id
        lookupConnection = -1L
        if (navigation?.editorId != id && navigation?.scriptId != 0L) navigation = null
        result = null
        if (editor == null) return
        val scriptId = currentScriptId(scripts) ?: return
        if (scriptPath(scriptId) !in generatedScriptPaths) return
        templateConnection = CallableBridge.connectHelperCompletion(id) {
            if (id != connectedEditor) return@connectHelperCompletion
            val stamp = templateRequest(editor) ?: return@connectHelperCompletion
            val target = editorTarget(editor, false) ?: return@connectHelperCompletion
            val range = target.editRange ?: return@connectHelperCompletion
            val source = target.compilerSource ?: return@connectHelperCompletion
            if (!target.compilerOnlyCompletion || (TEMPLATE_MEMBER_COMPLETION_MARKER !in source &&
                BARE_EXPRESSION_COMPLETION_MARKER !in source)) return@connectHelperCompletion
            val answer = typeOf(scriptPath(scriptId), target) ?: return@connectHelperCompletion
            if (!answer.usable(target) || range.line.toLong() != editor.getCaretLine()) return@connectHelperCompletion
            val names = answer.members.map { it.name }.filter { it.startsWith(target.prefix) && it != target.prefix }
                .distinct().sorted().take(64)
            editor.setMeta(StringName("godot_kotlin_template_answer"),
                "$stamp:${range.start}:${range.end}:" + names.joinToString(":"))
        }
        lookupConnection = CallableBridge.connectEditorLookup(id) { args ->
            val (path, code, symbol) = symbolEvent(scripts, editor, args) ?: return@connectEditorLookup
            var target = completionTarget(code, symbol) ?: return@connectEditorLookup
            if (target.compilerLookup == null) {
                // A warm compiled coordinate still needs the source used to generate its target line.
                val cached = typeOf(path, target, cachedOnly = true)?.location(target, symbol)
                if (cached != null && !needsExactCompiledLocation(path, cached)) return@connectEditorLookup
                target = completionTarget(code, symbol, qualifiedLookup = true) ?: return@connectEditorLookup
            }
            if (target.compilerLookup != null) typeOf(path, target, clicked = true)
        }
        val hoverConnection = CallableBridge.connectEditorHover(id) { args ->
            clearHover()
            if (!documentationTooltipsEnabled()) return@connectEditorHover
            val (path, code, symbol) = symbolEvent(scripts, editor, args) ?: return@connectEditorHover
            val target = completionTarget(code, symbol, qualifiedLookup = true) ?: return@connectEditorHover
            if (target.compilerLookup != null) typeOf(path, target, hover = true)
        }
        if (hoverConnection >= 0) {
            val filesystemConnection = EditorInterface.getResourceFilesystem()?.let { filesystem ->
                CallableBridge.connectEditorFilesystemChanged(filesystem.instanceId) {
                    if (MainThread.isCurrent() && connectedEditor == id) {
                        // A closed dependency can change a shown coordinate without editing this tab.
                        invalidateHover()
                    }
                }
            } ?: -1L
            hoverBinding = HoverBinding(editor, hoverConnection, filesystemConnection, editor.isSymbolTooltipOnHoverEnabled())
            editor.setSymbolTooltipOnHoverEnabled(true)
        }
    }

    private fun symbolEvent(scripts: ScriptEditor, editor: CodeEdit, args: SignalArgs): SymbolEvent? {
        if (scripts.getCurrentEditor()?.getBaseEditor()?.instanceId != editor.instanceId) return null
        val current = currentScriptId(scripts) ?: return null
        val path = scriptPath(current)
        if (path !in generatedScriptPaths) return null
        val symbol = (args.values.getOrNull(0) as? SArg.Text)?.value ?: return null
        val row = (args.values.getOrNull(1) as? SArg.Number)?.value ?: return null
        val column = (args.values.getOrNull(2) as? SArg.Number)?.value ?: return null
        if (row < 0 || row >= editor.getLineCount() || column < 0 || column > editor.getLine(row).length) return null
        return SymbolEvent(path, editor.getTextWithCursorChar(row, column), symbol)
    }

    private fun documentationTooltipsEnabled(): Boolean {
        var enabled = true
        // Read the singleton-owned settings within the lifetime of the returned Variant.
        NodeAccess.callGenerated(EditorInterface.instanceId, "EditorInterface", "get_editor_settings", 4086932459L, 0, emptyList()) {
            if (it is SArg.Object) {
                enabled = EditorSettings().also { settings -> settings.instanceId = it.instanceId }
                    .getSetting("text_editor/behavior/documentation/enable_tooltips") != false
            }
        }
        return enabled
    }

    private fun clearHover() {
        hoverTooltip?.panel?.takeIf { it.isAlive }?.queueFree()
        hoverTooltip = null
    }

    private fun invalidateHover() {
        hoverRevision++
        clearHover()
        if (result?.request?.hover == true) result = null
    }

    private fun disconnectHover() {
        clearHover()
        hoverBinding?.let {
            CallableBridge.disconnect(it.connection)
            if (it.filesystemConnection >= 0) CallableBridge.disconnect(it.filesystemConnection)
            if (it.editor.isAlive) it.editor.setSymbolTooltipOnHoverEnabled(it.wasEnabled)
        }
        hoverBinding = null
    }

    private fun pointerMatches(editor: CodeEdit, lookup: CompilerLookup): Boolean {
        if (DisplayServer.getName() == "headless") return true
        val position = editor.getLocalMousePosition()
        val hit = editor.getLineColumnAtPos(Vector2i(position.x.toInt(), position.y.toInt()), false, false)
        return hit.y == lookup.row && hit.x == lookup.column
    }

    private fun showHover(editor: CodeEdit, request: Request, location: CompletionLocation, member: CompilerMember) {
        val lookup = request.lookup ?: return
        if (!documentationTooltipsEnabled() || !pointerMatches(editor, lookup) ||
            editor.getCodeCompletionSelectedIndex() >= 0L) return
        val source = member.sourceSnapshot ?: if (location.path == request.path) request.source else
            request.overlays.firstOrNull { it.path == location.path }?.source ?: return
        val declaration = source.lineSequence().elementAtOrNull(location.line - 1)?.trim()
            ?.takeIf { it.isNotEmpty() }?.take(220) ?: return
        clearHover()
        val panelId = NodeAccess.construct("PanelContainer").takeIf { it != 0L } ?: return
        val panel = PanelContainer.wrap(panelId)
        val labelId = NodeAccess.construct("Label").takeIf { it != 0L } ?: run {
            panel.free()
            return
        }
        val label = Label.wrap(labelId)
        label.text = "$declaration\n${location.path}:${location.line}"
        label.setMouseFilter(Control.MouseFilter.IGNORE)
        panel.name = "KotlinSymbolTooltip"
        panel.setMouseFilter(Control.MouseFilter.IGNORE)
        panel.setZIndex(10L)
        panel.addChild(label)
        editor.addChild(panel)
        panel.resetSize()
        val tooltip = HoverTooltip(editor, panel, label, lookup, editor.getVersion(), request.scriptId, request.path)
        hoverTooltip = tooltip
        positionHover(tooltip)
    }

    private fun positionHover(tooltip: HoverTooltip) {
        val (editor, panel, label) = tooltip
        val area = editor.getSize()
        val maxWidth = minOf(640.0, area.x)
        if (panel.getSize().x > maxWidth) {
            label.setClipText(true)
            label.setTextOverrunBehavior(TextServer.OverrunBehavior.TRIM_ELLIPSIS)
            panel.setSize(Vector2(maxWidth, 0.0))
        }
        val mouse = editor.getLocalMousePosition()
        val size = panel.getSize()
        val position = Vector2(
            (mouse.x + 12).coerceIn(0.0, (area.x - size.x).coerceAtLeast(0.0)),
            (mouse.y + 20).coerceIn(0.0, (area.y - size.y).coerceAtLeast(0.0)),
        )
        if (position != panel.getPosition()) panel.setPosition(position)
    }

    private fun currentScriptId(scripts: ScriptEditor): Long? =
        EngineCall.objectIdOrNull(scripts.instanceId, "ScriptEditor", "get_current_script", 2146468882L, 0)

    private fun scriptPath(scriptId: Long): String =
        EngineCall.string(scriptId, "Resource", "get_path", 201670096L, 0)

    private fun beginVerification(command: String, job: Job, receiver: CompilerReceiver,
                                  cache: Result? = null, refreshOnFailure: Boolean = false): Boolean {
        val answer = "${job.directory}/answer"
        val digest = FileAccess.getSha256(answer)
        if (digest.length != 64) return false
        val deliveryCheck = when {
            receiver.attachedLibrary && OS.getName() == "macOS" -> DeliveryCheck.ATTACHMENT
            job.request.lookup != null -> DeliveryCheck.SOURCE
            else -> null
        }
        val args = listOf(
            "--verify-inputs", "${job.directory}/buffer.kt", answer, ProjectSettings.globalizePath("res://"),
            "${job.directory}/verified", digest,
        )
        val pid = OS.createProcess(command, deliveryCheck?.let { args + "--${it.stamp}" } ?: args)
        if (pid <= 0) return false
        running = job.copy(pid = pid, verification = Verification(receiver, digest, cache, refreshOnFailure, deliveryCheck))
        return true
    }

    private fun beginDeliveryCheck(command: String, job: Job, verification: Verification): Boolean {
        val check = verification.deliveryCheck ?: return false
        // Rescan metadata in the host, within the original request deadline.
        val pid = OS.createProcess(command, listOf(
            "--verify-inputs", "${job.directory}/buffer.kt", "${job.directory}/${check.stamp}",
            ProjectSettings.globalizePath("res://"), "${job.directory}/verified-delivery", verification.digest,
            check.recheck,
        ))
        if (pid <= 0) return false
        running = job.copy(pid = pid, verification = verification.copy(checkingDelivery = true))
        return true
    }

    fun tick() {
        val command = host ?: return
        if (!Engine.isEditorHint()) return
        if (!usesBuiltinKotlinEditor()) {
            // The already-open CodeEdit can outlive the editor mode that created it.
            stop()
            return
        }
        monitorEditor()
        hoverTooltip?.let {
            if (!documentationTooltipsEnabled() || !it.editor.isAlive || !it.panel.isAlive || it.editor.getVersion() != it.version ||
                it.editor.getCodeCompletionSelectedIndex() >= 0L || !pointerMatches(it.editor, it.lookup)) {
                clearHover()
            } else {
                positionHover(it)
            }
        }
        if (pending?.let { !it.matchesEditor(it.liveEditorId(), hoverRevision) } == true) pending = null
        val job = running ?: return
        val answer = "${job.directory}/answer"
        val active = job.request.matchesEditor(job.request.liveEditorId(), hoverRevision)
        val runningProcess = active && OS.isProcessRunning(job.pid)
        val withinDeadline = Time.getTicksMsec() - job.startedAt < compilerDeadline
        if (runningProcess && withinDeadline) return
        // Completion must be observed within the monotonic deadline. A host may exit after the budget
        // while the editor is busy, so process completion alone cannot make its answer timely.
        val verification = job.verification
        pending?.takeIf { it.lookup == null }?.let { queued ->
            // The caret or prefix may have moved again while this answer was in flight.
            // An obsolete menu must not displace verification of the current one.
            val editor = if (queued.scriptId == 0L) helperEditor() else EditorInterface.getScriptEditor()?.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull()
            val target = editor?.takeIf { it.instanceId == queued.editorId }?.let {
                editorTarget(it, queued.scriptId == 0L)
            }
            if (target == null || target.compilerSource != queued.source || target.prefix != queued.prefix) {
                pending = null
            }
        }
        val receiver = if (active && !runningProcess && withinDeadline && FileAccess.fileExists(answer)) {
            if (verification != null) {
                val receiptName = if (verification.checkingDelivery) "verified-delivery" else "verified"
                val receipt = "${job.directory}/$receiptName"
                val verified = FileAccess.fileExists(receipt) && FileAccess.getFileAsString(receipt) == verification.digest
                if (verified && verification.deliveryCheck != null && !verification.checkingDelivery) {
                    if (pending == null && beginDeliveryCheck(command, job, verification)) return
                    null
                } else {
                    verification.receiver.takeIf { verified }
                }
            } else {
                val text = FileAccess.getFileAsString(answer)
                val parsed = parseAnswer(text, job.request)
                if (parsed?.requiresVerification == true) {
                    val reusable = if (job.request.isOrdinaryCompletion) Result(job.request, parsed, text) else null
                    if (pending == null && beginVerification(command, job, parsed, reusable)) return
                    null
                } else parsed
            }
        } else null
        cleanup(job.directory, job.request.overlays.size)
        // Removing the source cancels the host's compiler without signaling a potentially reused PID.
        running = null
        val next = pending
        pending = null
        if (next != null) {
            host?.let { start(it, next) }
            if (running == null && navigation == next) navigation = null
            return
        }
        if (!active) return
        val clicked = navigation == job.request
        if (clicked) navigation = null
        val scripts = EditorInterface.getScriptEditor() ?: return
        val fromHelper = job.request.scriptId == 0L
        val editor = if (fromHelper) helperEditor() ?: return
            else scripts.getCurrentEditor()?.getBaseEditor()?.asCodeEditOrNull() ?: return
        val scriptId = if (fromHelper) 0L else currentScriptId(scripts) ?: return
        // A rename can leave the CodeEdit instance and its text unchanged.
        if (editor.instanceId != job.request.editorId || scriptId != job.request.scriptId ||
            (if (fromHelper) helperPath() else scriptPath(scriptId)) != job.request.path ||
            overlays(scripts, job.request.path, editor.instanceId, job.request.source.length) != job.request.overlays) return
        if (receiver == null && verification?.refreshOnFailure == true) {
            result = null
            val target = editorTarget(editor, fromHelper)
            if (withinDeadline && target?.compilerSource == job.request.source && target?.prefix == job.request.prefix) {
                // Reuse the current request deadline and retry only once, after a cached receipt fails.
                start(command, job.request, startedAt = job.startedAt)
            }
            return
        }
        val verifiedCache = verification?.cache?.takeIf { receiver != null }
        result = when {
            verifiedCache == null -> Result(job.request, receiver)
            verification?.refreshOnFailure == true -> verifiedCache
            // Start the lease on first delivery and keep it unchanged across warm receipts.
            else -> verifiedCache.copy(indexedAt = Time.getTicksMsec())
        }
        if (receiver == null) return
        val lookup = job.request.lookup
        if (lookup != null) {
            if (editor.text != job.request.source) return
            val member = receiver.members.singleOrNull() ?: return
            val location = member.currentLocation() ?: return
            if (!indexedDestinationMatches(scripts, member)) {
                result = null
                return
            }
            if (job.request.hover) {
                showHover(editor, job.request, location, member)
                return
            }
            // Headless editors have no pointer hit-test; explicit navigation still uses the request position.
            if (DisplayServer.getName() != "headless" &&
                completionTarget(editor.getTextForSymbolLookup(), lookup.symbol, qualifiedLookup = true)?.compilerLookup == lookup) {
                editor.setSymbolLookupWordAsValid(true)
            }
            if (clicked) {
                if (!previewSource(member, job.request)) {
                    replaying = job
                    try {
                        NodeAccess.emitSignal(editor.instanceId, "symbol_lookup", listOf(
                            SArg.Text(lookup.symbol),
                            SArg.Number(lookup.row.toLong()),
                            SArg.Number(lookup.column.toLong()),
                        ))
                    } finally {
                        replaying = null
                    }
                }
            }
        } else if (editorTarget(editor, fromHelper)?.compilerSource == job.request.source) {
            replaying = job
            try {
                editor.requestCodeCompletion(true)
            } finally {
                replaying = null
            }
        }
    }

    private fun previewSource(member: CompilerMember, request: Request): Boolean {
        val location = member.currentLocation() ?: return false
        if (location.path == helperPath()) {
            val code = helperEditor() ?: return true
            code.setCaretLine(location.line.toLong() - 1)
            code.setCaretColumn(0)
            code.grabFocus()
            return true
        }
        if (request.scriptId == 0L) {
            val source = request.overlays.firstOrNull { it.path == location.path }?.source ?: member.sourceSnapshot
            if (source != null) showSource(location, source)
            return true
        }
        if (!member.isLibrarySource && (member.indexedDigest == null || location.path in generatedScriptPaths)) return false
        member.sourceSnapshot?.let { showSource(location, it) }
        return true
    }

    private fun showSource(location: CompletionLocation, source: String) {
        if (source.isEmpty() || location.line > source.count { it == '\n' } + 1) return
        val (dialog, code) = sourceViewer?.takeIf { it.first.isAlive && it.second.isAlive } ?: run {
            val base = EditorInterface.getBaseControl() ?: return
            val dialogId = NodeAccess.construct("AcceptDialog").takeIf { it != 0L } ?: return
            val dialog = AcceptDialog.wrap(dialogId)
            val codeId = NodeAccess.construct("CodeEdit").takeIf { it != 0L } ?: run {
                dialog.free()
                return
            }
            val code = CodeEdit.wrap(codeId)
            dialog.name = "KotlinCompletionSource"
            dialog.okButtonText = "Close"
            dialog.forceNative = false
            code.name = "KotlinSourceCode"
            code.editable = false
            dialog.addChild(code)
            base.addChild(dialog)
            (dialog to code).also { sourceViewer = it }
        }
        dialog.title = location.path
        code.text = source
        dialog.popupCenteredClamped(Vector2i(760, 500))
        code.setCaretLine(location.line.toLong() - 1)
    }

    private fun parseAnswer(text: String, request: Request): CompilerReceiver? {
        val rows = text.trim().lines()
        val header = rows.first().split(' ')
        if (header.size != 3 || header[0].isEmpty() || rows.size > 4866 ||
            (header[0] == "LOOKUP") != (request.lookup != null)) return null
        val nullable = header[1].toBooleanStrictOrNull() ?: return null
        val sourceClass = header[2].toBooleanStrictOrNull() ?: return null
        val (coverage, content) = rows.drop(1).partition { it.startsWith("INDEX\t") }
        if (coverage.isNotEmpty() && (request.lookup != null || coverage != listOf("INDEX\tpartial"))) return null
        val (library, remaining) = content.partition { it.startsWith("LIB\t") }
        if (library.size > 1 || (request.lookup == null && library.isNotEmpty())) return null
        val librarySource = library.singleOrNull()?.let { row ->
            val fields = row.split('\t', limit = 4)
            if (fields.size != 4) return null
            val path = fields[1]
            val library = path.removePrefix("library/").substringBefore('/')
            val validLibrary = path.startsWith("library/$library/") && library.matches(Regex("[a-z][a-z0-9_-]{0,31}"))
            if ((!path.startsWith("stdlib/") && !validLibrary) || !path.endsWith(".kt") ||
                path.split('/').any { it.isEmpty() || it.startsWith('.') }) return null
            val line = fields[2].toIntOrNull()?.takeIf { it > 0 } ?: return null
            CompletionLocation(path, line) to (decodeSource(fields[3]) ?: return null)
        }
        val (modelProofs, withoutModelProofs) = remaining.partition {
            it.startsWith("ATTACHMENTS\t") || it.startsWith("ROOTS\t")
        }
        val exactCompletion = request.isExactCompletion
        if (modelProofs.isNotEmpty() && ((request.lookup == null && modelProofs.none { it.startsWith("ROOTS\t") }) ||
                modelProofs.map { it.substringBefore('\t') }.distinct().size != modelProofs.size ||
                !modelProofs.all { it.matches(Regex("(ATTACHMENTS|ROOTS)\t[0-9a-f]{64}")) })) return null
        val (guards, body) = withoutModelProofs.partition { it.startsWith("GUARD\t") }
        if (!validInputManifest(guards, request.lookup != null)) return null
        val (files, payload) = body.partition { it.startsWith("FILE\t") }
        val (sources, symbolRows) = payload.partition { it.startsWith("SOURCE\t") }
        // Checks on an individual declaration cannot establish the selected overload or receiver.
        // Every nonempty lookup or exact menu needs both parts of the host's input proof.
        if ((request.lookup != null || exactCompletion) && symbolRows.isNotEmpty() &&
            (modelProofs.none { it.startsWith("ROOTS\t") } || modelProofs.none { it.startsWith("ATTACHMENTS\t") })) return null
        if (sources.size > 1 || (request.lookup == null && sources.isNotEmpty())) return null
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
        val snapshot = sources.singleOrNull()?.let { row ->
            val fields = row.split('\t', limit = 3)
            if (fields.size != 3 || fields[1] !in indexed) return null
            fields[1] to (decodeSource(fields[2]) ?: return null)
        }
        val members = symbolRows.map { row ->
            val fields = row.split(' ')
            if (fields.size != 4) return null
            val kind = fields[0].toLongOrNull()?.takeIf {
                it == 1L || it == 4L || it == 5L ||
                    (it == 0L && (request.lookup != null || ANNOTATION_COMPLETION_MARKER in request.source))
            } ?: return null
            val file = fields[2]
            val line = fields[3].toIntOrNull() ?: return null
            val indexedFile = indexed[file]
            val location = when {
                file == "-" && line == 0 -> librarySource?.first
                file == "buffer.kt" && line > 0 -> CompletionLocation(request.path, line)
                file.startsWith("overlay-") && file.endsWith(".kt") && line > 0 -> {
                    val index = file.removePrefix("overlay-").removeSuffix(".kt").toIntOrNull() ?: return null
                    val path = request.overlays.getOrNull(index)?.path ?: return null
                    CompletionLocation(path, line)
                }
                indexedFile != null && line > 0 -> CompletionLocation(indexedFile.first, line)
                else -> return null
            }
            val wireName = fields[1]
            val name = if (request.lookup != null && wireName.startsWith("~")) {
                val symbol = request.lookup.symbol
                if (wireName != "~" + Base64.UrlSafe.encode(symbol.encodeToByteArray())) return null
                symbol
            } else if (request.lookup == null && QUOTED_ARGUMENT_COMPLETION_MARKER in request.source) {
                val value = runCatching { Base64.UrlSafe.decode(wireName.removePrefix("~")).decodeToString() }
                    .getOrNull() ?: return null
                val right = request.source.substringAfter(QUOTED_ARGUMENT_COMPLETION_MARKER).substringBefore('`')
                val suffix = right.takeWhile(Char::isQuotedArgumentWordPart)
                val currentWord = request.prefix + suffix
                if (!wireName.startsWith("~") || !isQuotedArgumentLabel(value) ||
                    value.any { it == '"' || it == '\'' } || !value.last().isQuotedArgumentWordPart() ||
                    !value.startsWith(currentWord) || value == currentWord ||
                    (right.length != suffix.length && !value.all(Char::isQuotedArgumentWordPart))) return null
                value
            } else wireName
            if (request.lookup != null && name != request.lookup.symbol) return null
            val source = if (file == "-") librarySource?.second else snapshot?.takeIf { it.first == file }?.second
            CompilerMember(kind, name, location, indexedFile?.second, source)
        }
        val libraryPath = librarySource?.first?.path
        val attachedLibrary = libraryPath?.startsWith("library/") == true && guards.none { it.substringAfterLast('\t') == libraryPath }
        return CompilerReceiver(header[0], nullable, sourceClass, members,
            guards.isNotEmpty() || modelProofs.isNotEmpty(), coverage.isNotEmpty(), attachedLibrary)
    }

    private fun validInputManifest(rows: List<String>, lookup: Boolean): Boolean {
        if (rows.size > 768 || (!lookup && rows.isNotEmpty())) return false
        val paths = mutableSetOf<String>()
        val digestPattern = Regex("[0-9a-f]{64}")
        val workspacePrefix = Regex("^library/workspace-root-(?:[1-9]|1[0-6])/")
        var total = 0L
        for (row in rows) {
            val fields = row.split('\t')
            if (fields.size != 4) return false
            val (_, rawSize, digest, path) = fields
            val size = rawSize.toLongOrNull()?.takeIf { it in 0..2L * 1024 * 1024 } ?: return false
            total += size
            val relative = if (path.startsWith("res://")) path.removePrefix("res://")
                else workspacePrefix.find(path)?.let { path.substring(it.range.last + 1) } ?: return false
            if (total > 12L * 1024 * 1024 || !digest.matches(digestPattern) ||
                !relative.endsWith(".kt") ||
                relative.split('/').any { it.isEmpty() || it.startsWith('.') } ||
                !paths.add(path)) return false
        }
        return true
    }

    private fun decodeSource(encoded: String): String? {
        if (encoded.length > 341_336) return null
        val bytes = runCatching { Base64.decode(encoded) }.getOrNull() ?: return null
        return bytes.takeIf { it.size <= 256_000 }?.decodeToString()
    }

    fun stop() {
        detachHelper()
        if (templateConnection >= 0) CallableBridge.disconnect(templateConnection)
        templateConnection = -1L
        if (lookupConnection >= 0) CallableBridge.disconnect(lookupConnection)
        lookupConnection = -1L
        disconnectHover()
        connectedEditor = 0L
        navigation = null
        replaying = null
        sourceViewer?.first?.takeIf { it.isAlive }?.queueFree()
        sourceViewer = null
        running?.let { cleanup(it.directory, it.request.overlays.size) }
        running = null
        pending = null
        result = null
    }

    private fun cleanup(directory: String, overlayCount: Int) {
        val files = listOf("buffer.kt", "answer", "answer.partial", "verified", "verified.partial",
            "source-stamp", "source-stamp.partial", "attachment-stamps", "attachment-stamps.partial",
            "verified-delivery", "verified-delivery.partial")
        for (name in files + (0 until overlayCount).map { "overlay-$it.kt" }) {
            val path = "$directory/$name"
            if (FileAccess.fileExists(path)) DirAccess.removeAbsolute(path)
        }
        DirAccess.removeAbsolute(directory)
    }
}
