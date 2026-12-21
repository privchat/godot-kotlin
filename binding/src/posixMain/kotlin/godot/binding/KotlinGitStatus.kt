@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class, kotlin.io.encoding.ExperimentalEncodingApi::class)

package godot.binding

import godot.api.DirAccess
import godot.api.EditorInterface
import godot.api.FileAccess
import godot.api.ProjectSettings
import godot.api.callDeferred
import godot.api.getMeta
import godot.api.removeMeta
import godot.api.setMeta
import godot.gdext.*
import godot.scripting.GodotObject
import godot.scripting.StringName
import kotlinx.cinterop.*
import kotlin.io.encoding.Base64
import platform.posix.AF_INET6
import platform.posix.AI_NUMERICHOST
import platform.posix.ENOENT
import platform.posix.INET6_ADDRSTRLEN
import platform.posix.NI_NUMERICHOST
import platform.posix.PATH_MAX
import platform.posix.O_CREAT
import platform.posix.O_DIRECTORY
import platform.posix.O_EXCL
import platform.posix.O_NOFOLLOW
import platform.posix.O_NONBLOCK
import platform.posix.O_RDONLY
import platform.posix.O_WRONLY
import platform.posix.S_IFDIR
import platform.posix.S_IFMT
import platform.posix.S_IFREG
import platform.posix.S_IFSOCK
import platform.posix.S_IRWXG
import platform.posix.S_IRWXO
import platform.posix.S_IRUSR
import platform.posix.S_ISVTX
import platform.posix.S_IWGRP
import platform.posix.S_IWOTH
import platform.posix.S_IWUSR
import platform.posix.X_OK
import platform.posix.access
import platform.posix.addrinfo
import platform.posix.close
import platform.posix.closedir
import platform.posix.errno
import platform.posix.fdopendir
import platform.posix.fchmod
import platform.posix.fclose
import platform.posix.feof
import platform.posix.ferror
import platform.posix.fopen
import platform.posix.fread
import platform.posix.fstat
import platform.posix.fsync
import platform.posix.fdopen
import platform.posix.freeaddrinfo
import platform.posix.getaddrinfo
import platform.posix.getnameinfo
import platform.posix.getenv
import platform.posix.getuid
import platform.posix.lstat
import platform.posix.mkdtemp
import platform.posix.open
import platform.posix.realpath
import platform.posix.readdir
import platform.posix.rename
import platform.posix.rmdir
import platform.posix.stat
import platform.posix.unlink
import platform.posix.write

/**
 * Godot's VersionControlEditorPlugin discovers native ClassDB children of EditorVCSInterface.
 * The editor owns the object it instantiates. Each native object has exactly one Kotlin state.
 */
internal actual object KotlinGitStatus {
    const val CLASS_NAME = "KotlinGitStatus"
    const val PARENT = "EditorVCSInterface"
    private var handle: NativeClassHandle? = null
    private var allocated = 0
    private var freed = 0

    actual fun register() {
        handle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT,
            create = staticCFunction(::createGitStatus),
            free = staticCFunction(::freeGitStatus),
            recreate = staticCFunction(::recreateGitStatus),
            virtuals = listOf(
                NativeVirtual("_initialize", staticCFunction(::initializeGitStatus)),
                NativeVirtual("_shut_down", staticCFunction(::shutdownGitStatus)),
                NativeVirtual("_get_vcs_name", staticCFunction(::gitStatusName)),
                NativeVirtual("_get_modified_files_data", staticCFunction(::gitStatusFiles)),
                NativeVirtual("_get_current_branch_name", staticCFunction(::gitCurrentBranch)),
                NativeVirtual("_get_branch_list", staticCFunction(::gitBranches)),
                NativeVirtual("_get_remotes", staticCFunction(::gitRemotes)),
                NativeVirtual("_set_credentials", staticCFunction(::gdVirtualNoOp)),
                NativeVirtual("_allow_amends", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_get_previous_commits", staticCFunction(::gitHistory)),
                NativeVirtual("_get_diff", staticCFunction(::gitFileDiff)),
                NativeVirtual("_get_line_diff", staticCFunction(::gitLineDiff)),
                NativeVirtual("_stage_file", staticCFunction(::gitStage)),
                NativeVirtual("_unstage_file", staticCFunction(::gitUnstage)),
                NativeVirtual("_discard_file", staticCFunction(::gitDiscard)),
                NativeVirtual("_commit", staticCFunction(::gitCommit)),
                NativeVirtual("_create_branch", staticCFunction(::gitCreateBranch)),
                NativeVirtual("_remove_branch", staticCFunction(::gitRemoveBranch)),
                NativeVirtual("_checkout_branch", staticCFunction(::gitCheckoutBranch)),
                NativeVirtual("_create_remote", staticCFunction(::gitCreateRemote)),
                NativeVirtual("_remove_remote", staticCFunction(::gitRemoveRemote)),
                NativeVirtual("_pull", staticCFunction(::gitPull)),
                NativeVirtual("_push", staticCFunction(::gitPush)),
                NativeVirtual("_fetch", staticCFunction(::gitFetch)),
            ),
            runtime = false,
        )
        handle?.let {
            registerNativeMethod(
                it,
                "indexed_buffer_diff",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING, "text" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitIndexedBufferDiffCall),
                ptrcall = staticCFunction(::gitIndexedBufferDiffPtrCall),
            )
            registerNativeMethod(
                it,
                "checkout_worktree_branch",
                arguments = listOf("branch" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitWorktreeCheckoutCall),
                ptrcall = staticCFunction(::gitWorktreeCheckoutPtrCall),
            )
            registerNativeMethod(
                it,
                "initialize_submodule",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitInitializeSubmoduleCall),
                ptrcall = staticCFunction(::gitInitializeSubmodulePtrCall),
            )
            registerNativeMethod(
                it,
                "checkout_unpopulated_submodule",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitCheckoutSubmoduleCall),
                ptrcall = staticCFunction(::gitCheckoutSubmodulePtrCall),
            )
            registerNativeMethod(
                it,
                "update_local_submodule",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitUpdateLocalSubmoduleCall),
                ptrcall = staticCFunction(::gitUpdateLocalSubmodulePtrCall),
            )
            registerNativeMethod(
                it,
                "update_attached_local_submodule",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitUpdateAttachedLocalSubmoduleCall),
                ptrcall = staticCFunction(::gitUpdateAttachedLocalSubmodulePtrCall),
            )
            registerNativeMethod(
                it,
                "preflight_local_submodule_updates",
                arguments = listOf("paths" to GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitPreflightSubmoduleUpdatesCall),
                ptrcall = staticCFunction(::gitPreflightSubmoduleUpdatesPtrCall),
            )
            registerNativeMethod(
                it,
                "preflight_authorized_submodule_updates",
                arguments = listOf("paths" to GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitPreflightAuthorizedSubmoduleUpdatesCall),
                ptrcall = staticCFunction(::gitPreflightAuthorizedSubmoduleUpdatesPtrCall),
            )
            registerNativeMethod(
                it,
                "inspect_local_submodule_update_plan",
                arguments = listOf("paths" to GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitInspectLocalSubmoduleUpdatePlanCall),
                ptrcall = staticCFunction(::gitInspectLocalSubmoduleUpdatePlanPtrCall),
            )
            registerNativeMethod(
                it,
                "apply_planned_local_submodule_step",
                arguments = listOf("witness" to GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitApplyPlannedLocalSubmoduleStepCall),
                ptrcall = staticCFunction(::gitApplyPlannedLocalSubmoduleStepPtrCall),
            )
            registerNativeMethod(
                it,
                "rollback_recorded_local_submodule_step",
                arguments = listOf("witness" to GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitRollbackRecordedLocalSubmoduleStepCall),
                ptrcall = staticCFunction(::gitRollbackRecordedLocalSubmoduleStepPtrCall),
            )
            registerNativeMethod(
                it,
                "restore_local_submodule",
                arguments = listOf("path" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitRestoreLocalSubmoduleCall),
                ptrcall = staticCFunction(::gitRestoreLocalSubmodulePtrCall),
            )
            registerNativeMethod(
                it,
                "pull_worktree_branch",
                arguments = listOf("remote" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitWorktreePullCall),
                ptrcall = staticCFunction(::gitWorktreePullPtrCall),
            )
            registerNativeMethod(
                it,
                "merge_worktree_branch",
                arguments = listOf("remote" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitWorktreeMergeCall),
                ptrcall = staticCFunction(::gitWorktreeMergePtrCall),
            )
            registerNativeMethod(
                it,
                "resolve_worktree_merge",
                arguments = listOf("remote" to GDEXTENSION_VARIANT_TYPE_STRING,
                    "resolution" to GDEXTENSION_VARIANT_TYPE_DICTIONARY),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitMergeResolutionCall),
                ptrcall = staticCFunction(::gitMergeResolutionPtrCall),
            )
            registerNativeMethod(
                it,
                "commit_history_diff",
                arguments = listOf("commit_id" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitCommitHistoryDiffCall),
                ptrcall = staticCFunction(::gitCommitHistoryDiffPtrCall),
            )
            registerNativeMethod(
                it,
                "compare_local_branch",
                arguments = listOf("branch" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitCompareBranchCall),
                ptrcall = staticCFunction(::gitCompareBranchPtrCall),
            )
            registerNativeMethod(
                it,
                "preview_linked_tracker",
                arguments = listOf("tracker" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
                call = staticCFunction(::gitPreviewLinkedTrackerCall),
                ptrcall = staticCFunction(::gitPreviewLinkedTrackerPtrCall),
            )
            registerNativeMethod(
                it,
                "apply_linked_same_tree_preview",
                arguments = listOf("snapshot" to GDEXTENSION_VARIANT_TYPE_STRING),
                returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
                call = staticCFunction(::gitApplyLinkedSameTreePreviewCall),
                ptrcall = staticCFunction(::gitApplyLinkedSameTreePreviewPtrCall),
            )
        }
    }

    fun allocate() = withBindingLock { ++allocated }

    fun free() = withBindingLock { ++freed }

    actual fun unregister() {
        val registered = handle ?: return
        unregisterNativeClass(registered.className)
        handle = null
        val witness = withBindingLock {
            val summary = "allocated=$allocated freed=$freed live=${allocated - freed}"
            allocated = 0
            freed = 0
            summary
        }
        report("KotlinGitStatus factory: $witness")
    }
}

private val projectMeta = StringName("_godot_kotlin_git_status_project")

private class GitStatusState {
    var objectId = 0L
    var project: String? = null
    val owner get() = GodotObject.wrap(objectId)
}

private fun createGitStatus(userdata: COpaquePointer?, notify: GDExtensionBool): GDExtensionObjectPtr? {
    val state = GitStatusState()
    val objectPtr = createWithParent(KotlinGitStatus.PARENT, KotlinGitStatus.CLASS_NAME, state, notify)
        ?: return null
    state.objectId = NodeAccess.idOf(objectPtr)
    KotlinGitStatus.allocate()
    return objectPtr
}

private fun recreateGitStatus(userdata: COpaquePointer?, objectPtr: GDExtensionObjectPtr?): GDExtensionClassInstancePtr? {
    if (objectPtr == null) return null
    val state = GitStatusState()
    state.objectId = NodeAccess.idOf(objectPtr)
    // Godot restores storage properties after recreation. Read the parked project lazily on the first callback.
    KotlinGitStatus.allocate()
    return StableRef.create(state).asCPointer()
}

private fun freeGitStatus(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    instance.asStableRef<GitStatusState>().dispose()
    KotlinGitStatus.free()
}

private fun GDExtensionClassInstancePtr?.gitState() = this?.asStableRef<GitStatusState>()?.get()

private fun GitStatusState.activeProject(): String? {
    check(MainThread.isCurrent())
    val cached = project ?: (owner.getMeta(projectMeta, "") as? String)?.takeIf { it.isNotEmpty() }?.also {
        project = it
        report("KotlinGitStatus restored active instance")
    } ?: return null
    if (DirAccess.dirExistsAbsolute("$cached/.git")) return cached
    return linkedGitRoot(cached)
}

private fun initializeGitStatus(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val state = instance.gitState() ?: return
    val project = runCatching {
        check(MainThread.isCurrent())
        stringFromSlot(args?.get(0))?.trimEnd('/')?.takeIf { it.isNotEmpty() }
            ?.let(::readableGitRoot)?.takeIf(::permitsStatus)
    }.getOrNull()
    if (project != null) {
        state.project = project
        state.owner.setMeta(projectMeta, project)
        report("KotlinGitStatus initialized")
    } else {
        // On false, the pinned editor returns from _load_plugin without taking ownership or freeing the object.
        // Only the editor's native initialize call reaches this virtual. Release after that stack has unwound.
        state.owner.callDeferred(StringName("free"))
        report("KotlinGitStatus refused initialization: a local Git project without configured filters is required")
    }
    writeBoolSlot(result, project != null)
}

private fun shutdownGitStatus(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val state = instance.gitState() ?: return
    state.project = null
    state.owner.removeMeta(projectMeta)
    report("KotlinGitStatus shut down")
    writeBoolSlot(result, true)
}

private fun gitStatusName(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    val name = when {
        project == null || !exactWriteGrant(project) -> "Kotlin Git (read-only)"
        DirAccess.dirExistsAbsolute("$project/.git") -> "Kotlin Git (local writes enabled)"
        else -> "Kotlin Git (linked index edits enabled)"
    }
    writeStringSlot(result, name)
}

private fun gitStatusFiles(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull() ?: return
    if (!permitsStatus(project)) {
        report("KotlinGitStatus refused status: Git filters can execute a program")
        return
    }
    val showUntracked = hasUntrackedPreviewGrant(project)
    val untracked = if (showUntracked) "--untracked-files=normal" else "--untracked-files=no"
    val status = gitRead(instance, "status", "--porcelain=v1", untracked, "--no-renames", "--ignore-submodules=all")
        ?: return
    // Keep the worktree scan out of nested repositories. Compare HEAD and the index
    // separately so staged gitlink changes still reach the native VCS panel.
    val gitlinks = stagedGitlinkStatus(project) ?: return
    // Normal status keeps untracked directories collapsed. Reveal only explicitly selected leaves.
    val selected = if (showUntracked) selectedUntrackedFiles(project) else mutableSetOf()
    val rows = mutableListOf<CValue>()
    for (line in status.lineSequence().filter { it.isNotEmpty() }) {
        if (line.length < 4 || line[2] != ' ') {
            report("KotlinGitStatus refused malformed Git status")
            return
        }
        val path = decodeGitPath(line.substring(3))
        if (path == null) {
            report("KotlinGitStatus refused an invalid Git path")
            return
        }
        selected.remove(path)
        val index = line[0]
        val workTree = line[1]
        if ("$index$workTree" in unmergedCodes) {
            rows.add(statusFile(path, 5L, 2L))
        } else if (index == '?' && workTree == '?') {
            // Stock Godot deletes "New" files itself, bypassing the adapter's discard virtual.
            if (showUntracked && previewableUntrackedFile(project, path)) rows.add(statusFile(path, 1L, 2L))
        } else {
            (gitlinks.remove(path) ?: statusType(index))?.let { rows.add(statusFile(path, it, 1L)) }
            // Intent-to-add is an unstaged A. Route its discard through the adapter too.
            statusType(if (workTree == 'A') 'M' else workTree)?.let { rows.add(statusFile(path, it, 2L)) }
        }
    }
    for ((path, change) in gitlinks) rows.add(statusFile(path, change, 1L))
    if (hasWriteGrant(project)) {
        for ((path, oid) in indexedGitlinks(project)) {
            if (checkedOutGitlinkHead(project, path, oid) != null) rows.add(statusFile(path, 1L, 2L))
        }
    }
    untrackedPaths(project, selected).forEach { rows.add(statusFile(it, 1L, 2L)) }
    linkedUntrackedSelection(project)?.let { rows.add(statusFile(it, 1L, 2L)) }
    if (fillDictionaryArray(result, rows) != rows.size) report("KotlinGitStatus could not return the status rows")
}

private fun stagedGitlinkStatus(project: String): MutableMap<String, Long>? {
    val patch = runGit(project, "diff", "--cached", "--raw", "--no-renames", "--diff-filter=ADMT", "--no-relative",
        "--no-ext-diff", "--no-textconv", "--no-color", "--ignore-submodules=none", "--submodule=short", "--") ?: return null
    val rows = mutableMapOf<String, Long>()
    for (line in patch.lineSequence().filter { it.isNotEmpty() }) {
        val tab = line.indexOf('\t')
        if (tab < 0 || !line.startsWith(':')) return null
        val fields = line.substring(1, tab).split(' ')
        if (fields.size != 5) return null
        if (fields[0] != "160000" && fields[1] != "160000") continue
        val change = fields[4].singleOrNull()?.let(::statusType) ?: return null
        val path = decodeGitPath(line.substring(tab + 1))?.takeIf(::isProjectPath) ?: return null
        if (rows.put(path, change) != null) return null
    }
    return rows
}

private val unmergedCodes = setOf("DD", "AU", "UD", "UA", "DU", "AA", "UU")

private fun statusType(code: Char): Long? = when (code) {
    'A' -> 0L
    'M' -> 1L
    'D' -> 3L
    'T' -> 4L
    else -> null
}

private fun statusFile(path: String, change: Long, area: Long) = CValue.Entries(listOf(
    "file_path" to CValue.Text(path),
    "change_type" to CValue.Number(change),
    "area" to CValue.Number(area),
))

/** Git porcelain v1 quotes control characters and emits non-ASCII UTF-8 as octal bytes. */
internal fun decodeGitPath(path: String): String? {
    if (!path.startsWith('"')) return path
    if (!path.endsWith('"') || path.length < 2) return null
    val bytes = ArrayList<Byte>()
    var index = 1
    while (index < path.lastIndex) {
        val char = path[index++]
        val value = if (char != '\\') char.code else when (val escaped = path.getOrNull(index++)) {
            'a' -> 7
            'b' -> 8
            't' -> 9
            'n' -> 10
            'v' -> 11
            'f' -> 12
            'r' -> 13
            '\\', '"' -> escaped.code
            in '0'..'3' -> {
                if (index + 2 > path.lastIndex) return null
                val octal = path.substring(index - 1, index + 2).toIntOrNull(8) ?: return null
                index += 2
                octal
            }
            else -> return null
        }
        bytes.add(value.toByte())
    }
    return runCatching { bytes.toByteArray().decodeToString(throwOnInvalidSequence = true) }.getOrNull()
}

private fun gitCurrentBranch(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    writeStringSlot(result, gitRead(instance, "branch", "--show-current")?.trim().orEmpty())
}

private fun gitBranches(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val branches = gitRead(instance, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    writeGitStringArray(result, branches)
}

private fun gitRemotes(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    writeGitStringArray(result, gitRead(instance, "remote"))
}

private fun writeGitStringArray(result: GDExtensionTypePtr?, text: String?) {
    if (result == null || text.isNullOrEmpty()) return
    val strings = text.lineSequence().filter { it.isNotEmpty() }.map { CValue.Text(it) }.toList()
    if (fillVirtualArray(result, strings) != strings.size) report("KotlinGitStatus could not return the names")
}

private fun gitRead(instance: GDExtensionClassInstancePtr?, vararg args: String): String? = runCatching {
    val project = instance.gitState()?.activeProject() ?: return null
    runGit(project, *args) ?: run {
        report("KotlinGitStatus local Git query failed: ${args.first()}")
        null
    }
}.getOrElse {
    report("KotlinGitStatus refused local Git query: ${args.first()}")
    null
}

private fun projectGitRoot(project: String): String? {
    if (!DirAccess.dirExistsAbsolute("$project/.git")) return null
    val layout = discoverGitLayout(project) ?: return null
    return layout[1].takeIf { layout[2] == "$it/.git" && layout[3] == layout[2] }
}

private fun readableGitRoot(project: String): String? = projectGitRoot(project) ?: linkedGitRoot(project)

private fun discoverGitLayout(project: String): List<String>? {
    // Unpinned discovery checks Git's own worktree association before any project query.
    val layout = runGit(
        project, "rev-parse", "--is-inside-work-tree", "--show-toplevel", "--absolute-git-dir",
        "--path-format=absolute", "--git-common-dir", "--show-prefix", pinRepository = false,
    )?.removeSuffix("\n")?.split('\n') ?: return null
    return layout.takeIf { it.size == 5 && it[0] == "true" && it[4].isEmpty() }
}

/** A linked read needs the stock Gitfile, its registered backlink and a conventional primary repository. */
private fun linkedGitRoot(project: String): String? =
    project.takeIf { linkedGitAdmin(it) != null }

private fun linkedGitAdmin(project: String): String? {
    val marker = "$project/.git"
    val admin = gitWorktreeRecord(marker)?.takeIf { it.startsWith("gitdir: /") }?.removePrefix("gitdir: ")
        ?: return null
    val worktrees = admin.substringBeforeLast('/')
    val common = worktrees.removeSuffix("/worktrees")
    if (worktrees == common || !common.endsWith("/.git") || gitWorktreeRecord("$admin/gitdir") != marker ||
        gitWorktreeRecord("$admin/commondir") != "../..") return null
    val primary = common.removeSuffix("/.git")
    if (primary == project || projectGitRoot(primary) != primary) return null
    val layout = discoverGitLayout(project) ?: return null
    return admin.takeIf { layout[1] == project && layout[2] == admin && layout[3] == common }
}

private fun gitWorktreeRecord(path: String): String? {
    val record = readCanonicalLocalText(path, maxBytes = 4096) ?: return null
    if (!record.endsWith('\n')) return null
    return record.dropLast(1).takeIf { '\n' !in it && '\r' !in it && '\u0000' !in it }
}

/** Git status can call a repository's clean/process filter when content needs a fresh comparison. */
private fun permitsStatus(project: String, gitDirectory: String = "$project/.git"): Boolean =
    runGit(project, "config", "--list", "--name-only", gitDirectory = gitDirectory)
        ?.lineSequence()?.none { it.startsWith("filter.") } == true

private fun runGit(
    project: String,
    vararg query: String,
    pinRepository: Boolean = true,
    transport: GitTransport? = null,
    temporaryIndex: String? = null,
    gitDirectory: String = "$project/.git",
): String? = runGitResult(project, *query, pinRepository = pinRepository, transport = transport,
    temporaryIndex = temporaryIndex, gitDirectory = gitDirectory)?.takeIf { it.code == 0L }?.output

private enum class GitOutput { TEXT, PATCH, UTF8 }

private data class GitResult(val code: Long, val output: String)

private data class PreparedGitRefs(val transaction: String, val tracking: String, val branch: String) {
    fun arguments(): List<String> = listOf(
        "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/bin/bash", "--noprofile", "--norc",
        "-c", linkedGitRefTransaction, "godot-kotlin-git", transaction.substringBeforeLast('/'), transaction,
        tracking, branch, "/usr/bin/env",
    )
}

/** OS.execute appends stdout to its Array argument. Keep that Variant alive and read it before destroying it. */
private fun runGitResult(
    project: String,
    vararg query: String,
    pinRepository: Boolean = true,
    transport: GitTransport? = null,
    temporaryIndex: String? = null,
    captureFile: String? = null,
    inputFile: String? = null,
    outputFormat: GitOutput = GitOutput.TEXT,
    preparedRefs: PreparedGitRefs? = null,
    gitDirectory: String = "$project/.git",
    protocol: String = transport?.protocol.orEmpty(),
    transportOptions: List<String> = transport?.gitOptions.orEmpty(),
): GitResult? = memScoped {
    val encodedOutput = outputFormat != GitOutput.TEXT
    if ((captureFile != null && inputFile != null) ||
        (encodedOutput && (captureFile != null || inputFile != null || preparedRefs != null)) ||
        (preparedRefs != null && (captureFile != null || inputFile != null || query.isNotEmpty()))) return null
    val os = Gd.globalGetSingleton?.invoke(cachedStringName("OS").address) ?: return null
    val bind = Gd.getMethodBind?.invoke(cachedStringName("OS").address, cachedStringName("execute").address, 1488299882L)
        ?: return null
    val execute = Gd.methodBindCall ?: return null
    val scope = listOf("-C", project) + if (pinRepository) {
        listOf("--git-dir=$gitDirectory", "--work-tree=$project")
    } else emptyList()
    val argv = listOf(
        "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_GLOBAL=/dev/null",
        "GIT_TERMINAL_PROMPT=0", "GIT_ASKPASS=/usr/bin/false", "GCM_INTERACTIVE=Never",
        "GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1",
        "GIT_ALLOW_PROTOCOL=$protocol",
    ) + listOfNotNull(temporaryIndex?.let { "GIT_INDEX_FILE=$it" }) + listOf(
        "/usr/bin/git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.fsmonitor=false", "-c", "core.quotePath=true",
        "-c", "core.hooksPath=/dev/null", "-c", "status.submoduleSummary=false",
        "-c", "commit.gpgSign=false", "-c", "core.editor=false", "-c", "core.logAllRefUpdates=true",
    ) + scope + transportOptions + (if (temporaryIndex != null) {
        listOf("-c", "core.splitIndex=false", "-c", "index.sparse=false")
    } else emptyList()) + query
    val slots = ArrayList<VariantSlot>()
    try {
        val executable = if (captureFile == null && inputFile == null) "/usr/bin/env" else "/bin/sh"
        val arguments = when {
            preparedRefs != null -> preparedRefs.arguments() + argv
            encodedOutput -> listOf(
                "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/bin/bash", "--noprofile", "--norc",
                "-o", "pipefail", "-c", "\"$@\" | /usr/bin/base64", "godot-kotlin-git", "/usr/bin/env",
            ) + argv
            captureFile != null -> listOf(
                "-c", "output=$1; shift; ulimit -f 2048 || exit 125; exec \"$@\" > \"\$output\"",
                "godot-kotlin-git", captureFile, "/usr/bin/env",
            ) + argv
            inputFile != null -> listOf(
                "-c", "input=$1; shift; exec \"$@\" < \"\$input\"",
                "godot-kotlin-git", inputFile, "/usr/bin/env",
            ) + argv
            else -> argv
        }
        slots.add(CValue.Text(executable).build(this) ?: return null)
        slots.add(buildPacked(this, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, arguments.map { CValue.Text(escapeGodotPipeArgument(it)) }) ?: return null)
        val output = CValue.Items(emptyList()).build(this) ?: return null
        slots.add(output)
        val args = allocArray<GDExtensionConstVariantPtrVar>(slots.size)
        for ((index, value) in slots.withIndex()) args[index] = value.pointer
        val result = VariantSlot.raw(this)
        val error = alloc<GDExtensionCallError>()
        execute.invoke(bind, os, args, slots.size.toLong(), result.pointer, error.ptr)
        result.markConstructed()
        try {
            if (error.error != GDEXTENSION_CALL_OK) return null
            val code = (readSignalArgument(result.pointer, mutableListOf()) as? SArg.Number)?.value ?: return null
            val text = (walkIndexed(this, output.pointer)?.singleOrNull() as? CValue.Text)?.value ?: return null
            val decoded = if (encodedOutput && code == 0L) {
                decodeGitOutput(text, outputFormat) ?: return null
            } else text
            GitResult(code, decoded)
        } finally {
            result.destroy()
        }
    } finally {
        for (slot in slots.asReversed()) slot.destroy()
    }
}

/**
 * The pinned Unix OS.execute output path uses popen and wraps each argument in double quotes without escaping.
 * Escape the four special characters within those quotes. The command executable is constant.
 */
private fun escapeGodotPipeArgument(argument: String): String = buildString {
    for (char in argument) {
        if (char == '\\' || char == '"' || char == '$' || char == '`') append('\\')
        append(char)
    }
}

internal fun vcsRows(rows: List<CValue>) = CValue.Items(rows, GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong())

private const val maxGitHistoryBytes = 1_048_576
private const val gitHistoryFieldCount = 5

private fun gitHistory(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val count = args?.get(0)?.reinterpret<LongVar>()?.pointed?.value?.coerceIn(0, 500)?.toInt() ?: return
    if (count == 0) return
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull() ?: return
    // An unborn branch has no history.
    val head = runGit(project, "rev-parse", "--verify", "HEAD")?.trim()?.takeIf(gitOid::matches) ?: return
    val text = boundedGitHistory(project, head, count) ?: run {
        report("KotlinGitStatus could not read bounded Git history")
        return
    }
    val maximumFields = count * gitHistoryFieldCount
    val fields = if (text.endsWith('\u0000')) text.dropLast(1).split('\u0000', limit = maximumFields + 1)
        else emptyList()
    if (fields.size !in gitHistoryFieldCount..maximumFields || fields.size % gitHistoryFieldCount != 0) {
        report("KotlinGitStatus refused malformed history framing")
        return
    }
    val rows = ArrayList<CValue>(fields.size / gitHistoryFieldCount)
    for (start in fields.indices step gitHistoryFieldCount) {
        val oid = fields[start]
        val timestamp = fields[start + 2].toLongOrNull()
        val zone = fields[start + 3].takeLast(5)
        if (!gitOid.matches(oid) || timestamp == null || !gitTimezone.matches(zone)) {
            report("KotlinGitStatus refused malformed history")
            return
        }
        val minutes = (zone.substring(1, 3).toLong() * 60 + zone.substring(3).toLong()) *
            if (zone.startsWith('-')) -1 else 1
        rows.add(CValue.Entries(listOf(
            "id" to CValue.Text(oid), "author" to CValue.Text(fields[start + 1]),
            "unix_timestamp" to CValue.Number(timestamp), "offset_minutes" to CValue.Number(minutes),
            "message" to CValue.Text(fields[start + 4]),
        )))
    }
    fillVirtualArray(result, rows)
}

/** Git's NUL framing preserves literal separators in names and messages. OS.execute's line pipe drops NULs. */
private fun boundedGitHistory(project: String, head: String, count: Int): String? = memScoped {
    val temp = getenv("TMPDIR")?.toKString()?.takeIf { it.startsWith('/') } ?: "/tmp"
    val canonicalTemp = realpath(temp, allocArray<ByteVar>(PATH_MAX))?.toKString() ?: return null
    val directory = mkdtemp("$canonicalTemp/kotlin-git-history-XXXXXX".cstr.getPointer(this))?.toKString() ?: return null
    val output = "$directory/log"
    val input = "$directory/objects"
    fun capture(vararg selection: String): String? {
        val logged = runGitResult(project, "log", "--no-show-signature", "--no-notes", "--no-color", "--encoding=UTF-8",
            "-z", "--format=tformat:%H%x00%an%x00%at%x00%ai%x00%B", *selection, "--", captureFile = output)
        if (logged?.code != 0L) return null
        return readCanonicalLocalText(output, maxGitHistoryBytes)?.takeIf { it.endsWith('\u0000') }
    }
    try {
        capture("--max-count=$count", head)?.let { return it }
        // The full result did not fit. Keep the immutable selection and only read entries with room to fit.
        val ids = runGit(project, "rev-list", "--max-count=$count", head, "--")
            ?.removeSuffix("\n")?.split('\n', limit = count + 1) ?: return null
        if (ids.size !in 1..count || ids.any { !gitOid.matches(it) } || ids.toSet().size != ids.size ||
            !writeTextFile(input, ids.joinToString("\n", postfix = "\n"))) return null
        val checked = runGitResult(project, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
            inputFile = input)?.takeIf { it.code == 0L }?.output
            ?.removeSuffix("\n")?.split('\n', limit = count + 1) ?: return null
        if (checked.size != ids.size) return null
        val selected = ArrayList<String>()
        var remaining = maxGitHistoryBytes.toLong()
        for ((index, line) in checked.withIndex()) {
            val row = line.split(' ', limit = 4)
            if (row.size != 3 || row[0] != ids[index] || row[1] != "commit") return null
            val bytes = row[2].toLongOrNull()?.takeIf { it > 0 } ?: return null
            // UTF-8 conversion can expand a commit; reserve framing and recoding room before starting Git.
            val framing = 128L
            if (remaining < framing || bytes > (remaining - framing) / 4) continue
            selected.add(ids[index])
            remaining -= bytes * 4 + framing
        }
        if (selected.isEmpty()) return null
        val text = capture("--no-walk=unsorted", *selected.toTypedArray()) ?: return null
        val omitted = ids.size - selected.size
        if (omitted > 0) report("KotlinGitStatus omitted $omitted Git history entries beyond the byte budget")
        text
    } finally {
        unlink(input)
        unlink(output)
        rmdir(directory)
    }
}

private val gitOid = Regex("(?:[a-f0-9]{40}|[a-f0-9]{64})")
private val gitTimezone = Regex("[+-][0-9]{4}")
private val boundedRenameFlags = listOf("--find-renames=50%", "-l256")
private val patchFlags = listOf(
    "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames",
    "--src-prefix=a/", "--dst-prefix=b/", "--unified=3", "--no-indent-heuristic", "--no-relative",
    "--output-indicator-new=+", "--output-indicator-old=-", "--output-indicator-context= ",
)

// Godot OS.execute uses fixed byte chunks for its text pipe. Encode patch bytes
// before that boundary, then decode complete UTF-8 without splitting a character.
private fun readGitPatch(project: String, vararg args: String): String? =
    runGitResult(project, *args, outputFormat = GitOutput.PATCH)?.takeIf { it.code == 0L }?.output

private fun decodeGitOutput(encoded: String, format: GitOutput): String? {
    // macOS base64 writes a lone LF for empty stdout. Keep an empty Git diff distinct from a failed query.
    if (encoded.isEmpty() || encoded == "\n") return ""
    val bytes = runCatching { Base64.Mime.decode(encoded) }.getOrNull() ?: return null
    if (0.toByte() in bytes) return null
    return runCatching { bytes.decodeToString(throwOnInvalidSequence = true) }.getOrElse {
        if (format != GitOutput.PATCH) return null
        // Retain the engine pipe's Latin-1 fallback for an actually non-UTF-8
        // line without applying it to other valid lines in the same patch.
        buildString {
            var start = 0
            fun appendLine(end: Int) {
                val utf8 = runCatching {
                    bytes.decodeToString(startIndex = start, endIndex = end, throwOnInvalidSequence = true)
                }.getOrNull()
                if (utf8 != null) append(utf8)
                else for (index in start until end) append(bytes[index].toUByte().toInt().toChar())
                start = end
            }
            for (index in bytes.indices) if (bytes[index] == 10.toByte()) appendLine(index + 1)
            if (start < bytes.size) appendLine(bytes.size)
        }
    }
}

private fun gitFileDiff(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val id = stringFromSlot(args?.get(0)) ?: return
    val area = args?.get(1)?.reinterpret<LongVar>()?.pointed?.value
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull() ?: return
    if (!permitsStatus(project)) return
    val files = when (area) {
        0L -> {
            if (!gitOid.matches(id)) return
            val patch = readGitPatch(project, *commitHistoryQuery(id)) ?: return
            gitPatch(patch, commitHistory = true, editorPresentation = true)
        }
        1L, 2L -> {
            if (!isProjectPath(id)) return
            val areaFlags = if (area == 1L) listOf("--cached", "--ignore-submodules=none", "--submodule=short")
                else listOf("--ignore-submodules=all")
            val query = listOf("diff") + areaFlags + patchFlags
            val path = listOf("--", id)
            val patch = readGitPatch(project, *(query + path).toTypedArray()) ?: return
            if (area == 2L && patch.isEmpty()) {
                worktreeGitlinkDiff(project, id)
                    ?: if (hasUntrackedPreviewGrant(project) || linkedUntrackedSelection(project) == id)
                        untrackedFileDiff(project, id) else emptyList()
            } else {
                val preview = if (area == 2L && patch.lineSequence().any {
                        it.startsWith("diff --cc ") || it.startsWith("diff --combined ") ||
                            it.startsWith("* Unmerged path ")
                    }) {
                    conflictWorktreePatch(instance, project, query, id) ?: return
                } else patch
                gitPatch(preview, commitHistory = false, editorPresentation = true)
            }
        }
        else -> return
    }
    if (files == null) {
        report("KotlinGitStatus refused malformed patch")
        return
    }
    fillVirtualArray(result, files)
}

/** Compare the edited worktree to the first index stage with a real two-way delta. */
private fun conflictWorktreePatch(
    instance: GDExtensionClassInstancePtr?, project: String, query: List<String>, path: String,
): String? {
    val selection = listOf("--", path)
    val unmerged = gitRead(instance, "ls-files", "--unmerged", *selection.toTypedArray()) ?: return null
    val comparisons = conflictComparisonStages(unmerged, path) ?: return null
    // An author can resolve the text to match an existing stage without staging it.
    // Try the next available baseline before presenting an empty conflict preview.
    for (against in comparisons) {
        val patch = readGitPatch(project, *(query + against + selection).toTypedArray()) ?: return null
        if (patch.lineSequence().any { it.startsWith("diff --git ") }) return patch
    }
    return ""
}

private fun conflictComparisonStages(unmerged: String, path: String): List<String>? {
    val stages = mutableSetOf<String>()
    for (row in unmerged.lineSequence().filter { it.isNotEmpty() }) {
        val fields = row.substringBefore('\t').split(' ')
        if (fields.size != 3 || !gitOid.matches(fields[1]) ||
            decodeGitPath(row.substringAfter('\t', "")) != path ||
            fields[2] !in setOf("1", "2", "3") || !stages.add(fields[2])) return null
    }
    if (stages.isEmpty()) return null
    return listOfNotNull("--base".takeIf { "1" in stages }, "--ours".takeIf { "2" in stages },
        "--theirs".takeIf { "3" in stages })
}

/**
 * Git pairs a rename or a copy only while the candidate count fits `-l256` and the similarity reaches 50%.
 * A history outside either budget comes back as separate additions and deletions instead of one entry per pair.
 */
private fun commitHistoryQuery(id: String): Array<String> = (
    listOf("show", "--format=", "--root", "--diff-merges=first-parent", "--ignore-submodules=none",
        "--submodule=short") + patchFlags +
        boundedRenameFlags + listOf("--find-copies=50%", "--find-copies-harder", id, "--")
    ).toTypedArray()

/** The same rows the panel renders for one commit, for callers that must count them without drawing thousands. */
private fun publicCommitHistoryDiff(id: String?): List<Pair<String, CValue>> {
    val files = runCatching {
        if (id == null || !gitOid.matches(id) || !MainThread.isCurrent()) return@runCatching null
        val project = readableGitRoot(ProjectSettings.globalizePath("res://").trimEnd('/'))?.takeIf(::permitsStatus)
            ?: return@runCatching null
        val patch = readGitPatch(project, *commitHistoryQuery(id)) ?: run {
            report("KotlinGitStatus local Git query failed: show")
            return@runCatching null
        }
        gitPatch(patch, commitHistory = true) ?: run {
            report("KotlinGitStatus refused malformed patch")
            return@runCatching null
        }
    }.getOrNull()
    return listOf("ok" to CValue.Flag(files != null), "files" to vcsRows(files.orEmpty()))
}

private fun gitCommitHistoryDiffCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    if (result == null) return
    val id = worktreeMethodArgument(args, count, error) ?: return
    val copy = Gd.variantNewCopy ?: return
    memScoped {
        val dictionary = CValue.Entries(publicCommitHistoryDiff(id)).build(this) ?: return
        try {
            // The GDExtension method bind starts this Variant return as NIL.
            copy.invoke(result, dictionary.pointer)
        } finally {
            dictionary.destroy()
        }
    }
}

private fun gitCommitHistoryDiffPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    if (result == null) return
    fillDictionary(result, publicCommitHistoryDiff(stringFromSlot(args?.get(0))))
}

private const val maxBranchComparisonBytes = 256_000

private fun compareLocalBranch(branch: String?): List<Pair<String, CValue>> {
    val refused = listOf("ok" to CValue.Flag(false))
    return runCatching {
        if (branch.isNullOrEmpty() || branch.length > 1024 || !MainThread.isCurrent()) return refused
        val project = readableGitRoot(ProjectSettings.globalizePath("res://").trimEnd('/'))
            ?.takeIf(::permitsStatus) ?: return refused
        if (!validBranch(project, branch)) return refused
        // Compare immutable snapshots. Staged and unstaged content is outside this workflow.
        val current = runGit(project, "rev-parse", "--verify", "HEAD^{commit}")
            ?.trim()?.takeIf(gitOid::matches) ?: return refused
        val target = runGit(project, "rev-parse", "--verify", "refs/heads/$branch^{commit}")
            ?.trim()?.takeIf(gitOid::matches) ?: return refused
        val patch = boundedBranchPatch(project, current, target) ?: return refused
        listOf("ok" to CValue.Flag(true), "current" to CValue.Text(current),
            "target" to CValue.Text(target), "patch" to CValue.Text(patch.text),
            "patch_omitted" to CValue.Flag(patch.omitted))
    }.getOrDefault(refused)
}

private data class LinkedTrackerSnapshot(val branch: String, val tracker: String, val current: String, val incoming: String) {
    fun sameTree(project: String, admin: String): Boolean? {
        fun tree(commit: String): String? = runGit(project, "rev-parse", "--verify", "$commit^{tree}", gitDirectory = admin)
            ?.removeSuffix("\n")?.takeIf(gitOid::matches)
        val before = tree(current) ?: return null
        return before == (tree(incoming) ?: return null)
    }
}

private fun linkedTrackerSnapshot(project: String, admin: String, tracker: String): LinkedTrackerSnapshot? {
    if (tracker.length > 512 || !tracker.startsWith("refs/remotes/") || '\u0000' in tracker ||
        runGit(project, "check-ref-format", tracker, gitDirectory = admin) == null) return null
    val branch = runGit(project, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", gitDirectory = admin)
        ?.removeSuffix("\n")?.takeIf { it.startsWith("refs/heads/") && it.length <= 512 } ?: return null
    if (runGit(project, "check-ref-format", branch, gitDirectory = admin) == null) return null
    fun commit(ref: String): String? {
        if (runGitResult(project, "symbolic-ref", "--quiet", "--no-recurse", ref, gitDirectory = admin)?.code != 1L)
            return null
        val oid = runGit(project, "show-ref", "--verify", "--hash", ref, gitDirectory = admin)
            ?.removeSuffix("\n")?.takeIf(gitOid::matches) ?: return null
        return oid.takeIf { runGit(project, "cat-file", "-t", oid, gitDirectory = admin) == "commit\n" }
    }
    return LinkedTrackerSnapshot(branch, tracker, commit(branch) ?: return null, commit(tracker) ?: return null)
}

private fun previewLinkedTracker(tracker: String?): List<Pair<String, CValue>> {
    val refused = listOf("ok" to CValue.Flag(false))
    return runCatching {
        if (tracker == null || !MainThread.isCurrent()) return refused
        val project = ProjectSettings.globalizePath("res://").trimEnd('/')
        val admin = linkedGitAdmin(project) ?: return refused
        if (!permitsStatus(project, admin)) return refused
        val observed = linkedTrackerSnapshot(project, admin, tracker) ?: return refused
        val (branch, _, current, incoming) = observed
        val relation = if (current == incoming) "same-commit" else when (
            runGitResult(project, "merge-base", "--is-ancestor", current, incoming, gitDirectory = admin)?.code
        ) {
            0L -> if (observed.sameTree(project, admin) ?: return refused) "same-tree" else "fast-forward"
            1L -> "not-fast-forward"
            else -> return refused
        }
        val patch = boundedBranchPatch(project, current, incoming, admin)
        val omitted = patch == null || patch.omitted
        // The ancestry result remains useful when a divergent comparison exceeds the patch budget.
        if (omitted && relation !in listOf("fast-forward", "not-fast-forward")) return refused
        if (linkedGitAdmin(project) != admin || linkedTrackerSnapshot(project, admin, tracker) != observed) return refused
        listOf("ok" to CValue.Flag(true), "branch" to CValue.Text(branch), "tracker" to CValue.Text(tracker),
            "current" to CValue.Text(current), "target" to CValue.Text(incoming), "relation" to CValue.Text(relation),
            "patch" to CValue.Text(patch?.text.orEmpty()), "patch_omitted" to CValue.Flag(omitted))
    }.getOrDefault(refused)
}

private fun applyLinkedSameTreePreview(snapshot: String?): Boolean = runCatching {
    if (!MainThread.isCurrent() || snapshot == null || snapshot.length > 1200) return false
    val fields = snapshot.split('\n')
    if (fields.size != 4) return false
    val (branch, tracker, current, incoming) = fields
    if (!gitOid.matches(current) || !gitOid.matches(incoming) || current == incoming) return false
    val expected = LinkedTrackerSnapshot(branch, tracker, current, incoming)
    val project = ProjectSettings.globalizePath("res://").trimEnd('/')
    if (!exactWriteGrant(project) || getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != project)
        return false
    val admin = linkedGitAdmin(project) ?: return false
    val indexLock = "$admin/index.lock"
    val descriptor = open(indexLock, O_CREAT or O_EXCL or O_NOFOLLOW or O_WRONLY, S_IRUSR or S_IWUSR)
    if (descriptor < 0) return false
    try {
        applyLinkedSameTreeWithIndexLock(project, admin, indexLock, descriptor, expected)
    } finally {
        if (ownsGitLock(indexLock, descriptor)) unlink(indexLock)
        close(descriptor)
    }
}.getOrDefault(false)

private fun applyLinkedSameTreeWithIndexLock(
    project: String, admin: String, indexLock: String, descriptor: Int, expected: LinkedTrackerSnapshot,
): Boolean = memScoped {
    val (branch, tracker, current, incoming) = expected
    val journals = listOf("kotlin-pull-pending", "kotlin-pull-completed", "kotlin-pull-rolled-back")
    fun ready(): Boolean =
        journals.all { missingGitPath("$admin/$it") } && gitOperationIdle(project, admin) &&
            linkedGitAdmin(project) == admin && permitsStatus(project, admin) &&
            linkedTrackerSnapshot(project, admin, tracker) == expected
    if (!ready() || expected.sameTree(project, admin) != true ||
        runGit(project, "merge-base", "--is-ancestor", current, incoming, gitDirectory = admin) == null)
        return false
    val directory = mkdtemp("$admin/kotlin-transport-XXXXXX".cstr.getPointer(this))?.toKString() ?: return false
    val registry = "$directory/registry"
    val commands = "$directory/ref-transaction"
    try {
        val updates = "start\noption no-deref\nverify $tracker $incoming\n" +
            "option no-deref\nupdate $branch $incoming $current\nprepare\n"
        return ready() && ownsLinkedBranch(project, admin, registry, branch, current) &&
            writeTextFile(commands, updates) && ownsGitLock(indexLock, descriptor) &&
            runGitResult(project, preparedRefs = PreparedGitRefs(commands, tracker, branch), gitDirectory = admin)?.code == 0L
    } finally {
        for (file in listOf(commands, registry, "$directory/request", "$directory/response", "$directory/probe")) unlink(file)
        rmdir(directory)
    }
}

private data class BranchPatchPreview(val text: String, val omitted: Boolean = false)

private fun boundedBranchPatch(
    project: String, current: String, target: String, gitDirectory: String = "$project/.git",
): BranchPatchPreview? = memScoped {
    if (current == target) return BranchPatchPreview("")
    val temp = getenv("TMPDIR")?.toKString()?.takeIf { it.startsWith('/') } ?: "/tmp"
    val canonicalTemp = realpath(temp, allocArray<ByteVar>(PATH_MAX))?.toKString() ?: return null
    val directory = mkdtemp("$canonicalTemp/kotlin-branch-diff-XXXXXX".cstr.getPointer(this))?.toKString() ?: return null
    val output = "$directory/diff"
    try {
        // Pair renames before reading the bounded patch, so a moved large file does not
        // spend the preview budget twice. Keep the same similarity limit as history.
        val result = runGitResult(project, "diff", "--patch", "--word-diff=none", "--ignore-submodules=none", "--submodule=short",
            *patchFlags.toTypedArray(), *boundedRenameFlags.toTypedArray(), current, target, "--",
            captureFile = output, gitDirectory = gitDirectory) ?: return null
        val info = alloc<stat>()
        // The temporary-file limit can stop Git after it has written more than the preview can display.
        if (lstat(output, info.ptr) == 0 && info.st_mode.toInt() and S_IFMT == S_IFREG &&
            info.st_size > maxBranchComparisonBytes) return BranchPatchPreview("", omitted = true)
        if (result.code != 0L) return null
        readCanonicalLocalText(output, maxBranchComparisonBytes)?.let { BranchPatchPreview(it) }
    } finally {
        unlink(output)
        rmdir(directory)
    }
}

private fun gitCompareBranchCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    if (result == null) return
    val branch = worktreeMethodArgument(args, count, error) ?: return
    writeGitPreviewVariant(result, compareLocalBranch(branch))
}

private fun writeGitPreviewVariant(result: GDExtensionVariantPtr, entries: List<Pair<String, CValue>>) = memScoped {
    val copy = Gd.variantNewCopy ?: return@memScoped
    val dictionary = CValue.Entries(entries).build(this) ?: return@memScoped
    try {
        copy.invoke(result, dictionary.pointer)
    } finally {
        dictionary.destroy()
    }
}

private fun gitPreviewLinkedTrackerCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    if (result == null) return
    val tracker = worktreeMethodArgument(args, count, error) ?: return
    writeGitPreviewVariant(result, previewLinkedTracker(tracker))
}

private fun gitPreviewLinkedTrackerPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    if (result == null) return
    fillDictionary(result, previewLinkedTracker(stringFromSlot(args?.get(0))))
}

private fun gitApplyLinkedSameTreePreviewCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val snapshot = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, applyLinkedSameTreePreview(snapshot))
}

private fun gitApplyLinkedSameTreePreviewPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, applyLinkedSameTreePreview(stringFromSlot(args?.get(0))))
}

private fun gitCompareBranchPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    if (result == null) return
    fillDictionary(result, compareLocalBranch(stringFromSlot(args?.get(0))))
}

private const val maxUntrackedPreviewBytes = 256_000

private fun hasUntrackedPreviewGrant(project: String): Boolean =
    DirAccess.dirExistsAbsolute("$project/.git") && getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT")?.toKString() == project

private fun previewableUntrackedFile(project: String, path: String): Boolean = memScoped {
    if (!isProjectPath(path)) return false
    val absolute = "$project/$path"
    val info = alloc<stat>()
    isCanonical(absolute) && lstat(absolute, info.ptr) == 0 &&
        info.st_mode.toInt() and S_IFMT == S_IFREG && info.st_size in 0L..maxUntrackedPreviewBytes.toLong()
}

private const val maxSelectedUntrackedFiles = 16
private const val maxSelectedDirectoryEntries = 128

private fun selectedUntrackedFiles(project: String): MutableSet<String> {
    val selected = linkedSetOf<String>()
    getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILE")?.toKString()?.let(selected::add)
    val multiple = getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILES")?.toKString()
    if (multiple != null && multiple.length <= 32_768) {
        val paths = multiple.lineSequence().filter(String::isNotEmpty).take(maxSelectedUntrackedFiles + 1).toList()
        if (selected.size + paths.size <= maxSelectedUntrackedFiles) selected.addAll(paths)
    }
    selected.removeAll { '/' !in it || !previewableUntrackedFile(project, it) }
    getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR")?.toKString()?.let { path ->
        val setting = getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR_DEPTH")?.toKString()
        val depth = if (setting == null) 1 else setting.toIntOrNull()?.takeIf { it in 1..4 }
        if (depth != null) {
            val candidates = untrackedDirectoryCandidates(project, path, depth)
            val directoryFiles = untrackedPaths(project, candidates)
            if ((selected + directoryFiles).size <= maxSelectedUntrackedFiles) selected.addAll(directoryFiles)
        }
    }
    return selected
}

/** A directory grant has one shared entry budget, including directories and refused leaves. */
private fun untrackedDirectoryCandidates(project: String, path: String, depth: Int): Set<String> = memScoped {
    if (!isProjectPath(path)) return emptySet()
    val candidates = linkedSetOf<String>()
    val info = alloc<stat>()
    var count = 0
    fun scan(relative: String, levels: Int): Boolean {
        val absolute = "$project/$relative"
        if (!isCanonical(absolute) || lstat("$absolute/.git", info.ptr) == 0) return true
        val descriptor = open(absolute, O_RDONLY or O_DIRECTORY or O_NOFOLLOW or O_NONBLOCK)
        if (descriptor < 0) return false
        val directory = fdopendir(descriptor) ?: run {
            close(descriptor)
            return false
        }
        try {
            while (true) {
                val name = readdir(directory)?.pointed?.d_name?.toKString() ?: return true
                if (name == "." || name == "..") continue
                if (++count > maxSelectedDirectoryEntries) return false
                val child = "$relative/$name"
                if (!isProjectPath(child)) continue
                if (previewableUntrackedFile(project, child)) {
                    candidates.add(child)
                } else if (levels > 1 && lstat("$project/$child", info.ptr) == 0 &&
                    info.st_mode.toInt() and S_IFMT == S_IFDIR && !scan(child, levels - 1)) return false
            }
        } finally {
            closedir(directory)
        }
    }
    if (scan(path, depth)) candidates else emptySet()
}

private fun untrackedPaths(project: String, selected: Set<String>): List<String> {
    if (selected.isEmpty()) return emptyList()
    val answer = runGit(project, "ls-files", "--others", "--exclude-standard", "--", *selected.toTypedArray())
        ?: return emptyList()
    return answer.lineSequence().mapNotNull(::decodeGitPath).filter { it in selected }.distinct().toList()
}

private fun isUntrackedFile(project: String, path: String, gitDirectory: String = "$project/.git"): Boolean =
    runGit(project, "ls-files", "--others", "--exclude-standard", "--", path, gitDirectory = gitDirectory)
        ?.removeSuffix("\n")?.takeIf { '\n' !in it }?.let(::decodeGitPath) == path

private fun linkedIndexNotSparse(project: String, admin: String): Boolean {
    val sparse = runGitResult(project, "config", "--type=bool", "--get", "core.sparseCheckout", gitDirectory = admin)
        ?: return false
    return sparse.code == 1L || (sparse.code == 0L && sparse.output.trim() == "false")
}

private fun linkedUntrackedSelection(project: String, expectedAdmin: String? = null): String? {
    if (getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT")?.toKString() != project) return null
    val selected = getenv("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILE")?.toKString()?.takeIf(::isProjectPath) ?: return null
    val admin = expectedAdmin ?: linkedGitAdmin(project) ?: return null
    if (!linkedIndexNotSparse(project, admin)) return null
    val head = runGit(project, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return null
    return selected.takeIf {
        previewableUntrackedFile(project, it) && linkedPlainFile(project, admin, it) &&
            runGit(project, "ls-tree", "--full-tree", head, "--", it, gitDirectory = admin) == "" &&
            isUntrackedFile(project, it, admin) &&
            // With a captured admin, verify it is still registered after the path reads.
            (expectedAdmin == null || linkedGitAdmin(project) == admin)
    }
}

// An exact regular path must also stay outside any repository carried inside the linked worktree.
private fun linkedPlainFile(project: String, admin: String, path: String): Boolean {
    if (!isCanonical("$project/$path") || !discardPathAvailable(project, path)) return false
    var parent = path.substringBeforeLast('/', "")
    while (parent.isNotEmpty()) {
        if (!missingGitPath("$project/$parent/.git")) return false
        parent = parent.substringBeforeLast('/', "")
    }
    return !missingGitPath("$project/$path") &&
        runGit(project, "ls-files", "--cached", "--others", "--ignored", "--exclude-standard", "--", path,
            gitDirectory = admin) == ""
}

/** Read bounded UTF-8 from the verified regular file without following links or blocking on a pipe. */
internal actual fun readCanonicalLocalText(path: String, maxBytes: Int): String? = memScoped {
    val descriptor = open(path, O_RDONLY or O_NOFOLLOW or O_NONBLOCK)
    if (descriptor < 0) return null
    val file = fdopen(descriptor, "rb") ?: run {
        close(descriptor)
        return null
    }
    try {
        val opened = alloc<stat>()
        val current = alloc<stat>()
        if (fstat(descriptor, opened.ptr) != 0 || opened.st_mode.toInt() and S_IFMT != S_IFREG ||
            lstat(path, current.ptr) != 0 || opened.st_dev != current.st_dev || opened.st_ino != current.st_ino ||
            !isCanonical(path)) return null
        val bytes = ByteArray(maxBytes + 1)
        val size = bytes.usePinned { fread(it.addressOf(0), 1u, bytes.size.convert(), file).toInt() }
        if (size > maxBytes || ferror(file) != 0) return null
        runCatching { bytes.decodeToString(endIndex = size, throwOnInvalidSequence = true) }.getOrNull()
    } finally {
        fclose(file)
    }
}

private fun untrackedFileDiff(project: String, path: String): List<CValue> {
    if (!previewableUntrackedFile(project, path)) return emptyList()
    if (!isUntrackedFile(project, path)) return emptyList()
    val text = readCanonicalLocalText("$project/$path", maxUntrackedPreviewBytes) ?: return emptyList()
    val hunks = gitUntrackedPreview(text) ?: return emptyList()
    return listOf(CValue.Entries(listOf(
        "old_file" to CValue.Text("/dev/null"), "new_file" to CValue.Text(path), "diff_hunks" to vcsRows(hunks),
    )))
}

private fun gitLineDiff(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val path = stringFromSlot(args?.get(0)) ?: return
    val text = stringFromSlot(args?.get(1)) ?: return
    val hunks = runCatching {
        instance.gitState()?.activeProject()?.let { indexedBufferDiff(it, path, text)?.hunks }
    }.getOrNull() ?: return
    fillVirtualArray(result, hunks)
}

private data class IndexedBufferComparison(
    val hunks: List<CValue>, val oldUnterminatedLine: Int, val newUnterminatedLine: Int,
)

private fun unterminatedLine(text: String): Int =
    if (text.isEmpty() || text.endsWith('\n')) 0 else text.count { it == '\n' } + 1

private fun indexedBufferDiff(project: String, path: String, text: String): IndexedBufferComparison? {
    val relative = path.removePrefix("res://")
    if (!isProjectPath(relative) || text.length > 256_000 || '\u0000' in text) return null
    // Pin the index object id so a concurrent index update cannot change which blob the size check refers to.
    val blob = runGit(project, "rev-parse", "--verify", ":0:$relative")?.trim()?.takeIf(gitOid::matches) ?: return null
    val size = runGit(project, "cat-file", "-s", blob)?.trim()?.toIntOrNull() ?: return null
    if (size !in 0..256_000) return null
    val indexed = runGitResult(project, "cat-file", "blob", blob, outputFormat = GitOutput.UTF8)
        ?.takeIf { it.code == 0L }?.output ?: return null
    // Check the decoded bytes against the size of the pinned blob.
    if (indexed.encodeToByteArray().size != size) return null
    val hunks = gitBufferDiff(indexed, text) ?: return null
    return IndexedBufferComparison(hunks, unterminatedLine(indexed), unterminatedLine(text))
}

private fun publicBufferDiff(instance: GDExtensionClassInstancePtr?, path: String?, text: String?): List<Pair<String, CValue>> {
    val comparison = runCatching {
        if (instance == null || path == null || text == null || !MainThread.isCurrent()) return@runCatching null
        val project = readableGitRoot(ProjectSettings.globalizePath("res://").trimEnd('/'))
            ?.takeIf(::permitsStatus) ?: return@runCatching null
        indexedBufferDiff(project, path, text)
    }.getOrNull()
    return buildList {
        add("ok" to CValue.Flag(comparison != null))
        add("hunks" to vcsRows(comparison?.hunks.orEmpty()))
        if (comparison != null) {
            add("old_unterminated_line" to CValue.Number(comparison.oldUnterminatedLine.toLong()))
            add("new_unterminated_line" to CValue.Number(comparison.newUnterminatedLine.toLong()))
        }
    }
}

private fun gitIndexedBufferDiffCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    if (result == null) return
    if (count != 2L) {
        error?.pointed?.apply {
            this.error = if (count < 2L) GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS else GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
            expected = 2
        }
        return
    }
    val path = args?.get(0)
    val buffer = args?.get(1)
    val invalid = when {
        variantTypeOf(path) != GDEXTENSION_VARIANT_TYPE_STRING -> 0
        variantTypeOf(buffer) != GDEXTENSION_VARIANT_TYPE_STRING -> 1
        else -> -1
    }
    if (invalid >= 0) {
        error?.pointed?.apply {
            this.error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            argument = invalid
            expected = GDEXTENSION_VARIANT_TYPE_STRING.toInt()
        }
        return
    }
    val copy = Gd.variantNewCopy ?: return
    memScoped {
        val dictionary = CValue.Entries(publicBufferDiff(instance, variantText(path), variantText(buffer))).build(this)
            ?: return
        try {
            // The GDExtension method bind starts this Variant return as NIL.
            copy.invoke(result, dictionary.pointer)
        } finally {
            dictionary.destroy()
        }
    }
}

private fun gitIndexedBufferDiffPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    if (result == null) return
    fillDictionary(result, publicBufferDiff(instance, stringFromSlot(args?.get(0)), stringFromSlot(args?.get(1))))
}

private fun isProjectPath(path: String): Boolean =
    path.isNotEmpty() && '\u0000' !in path && path.split('/').none { it.isEmpty() || it == "." || it == ".." || it == ".git" }

private fun exactWriteGrant(project: String): Boolean =
    getenv("GODOT_KOTLIN_VCS_WRITABLE_ROOT")?.toKString() == project

private fun hasWriteGrant(project: String): Boolean =
    DirAccess.dirExistsAbsolute("$project/.git") && exactWriteGrant(project)

private val inProgress = listOf("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer")

/** The launching user must explicitly name this canonical repository. The project cannot grant itself writes. */
private fun gitWrite(instance: GDExtensionClassInstancePtr?, name: String, operation: (String) -> Boolean): Boolean =
    gitWrite(runCatching { instance.gitState()?.activeProject() }.getOrNull(), name, operation)

private fun gitWrite(project: String?, name: String, operation: (String) -> Boolean): Boolean {
    val completed = runCatching {
        project != null && hasWriteGrant(project) && projectGitRoot(project) == project && permitsStatus(project) &&
            gitOperationIdle(project) && operation(project)
    }.getOrDefault(false)
    if (!completed) report("KotlinGitStatus refused $name: local write grant or Git preconditions failed")
    return completed
}

private fun gitOperationIdle(project: String, gitDirectory: String = "$project/.git"): Boolean =
    inProgress.none { FileAccess.fileExists("$gitDirectory/$it") || DirAccess.dirExistsAbsolute("$gitDirectory/$it") } &&
        runGit(project, "ls-files", "--unmerged", gitDirectory = gitDirectory) == ""

/**
 * Restrict linked writes to one ordinary tracked path in that worktree's index.
 * Other write operations still use the standalone repository gate.
 */
private fun editLinkedTrackedIndex(instance: GDExtensionClassInstancePtr?, path: String, stage: Boolean): Boolean? {
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull() ?: return null
    if (DirAccess.dirExistsAbsolute("$project/.git")) return null
    val completed = runCatching {
        val admin = linkedGitAdmin(project) ?: return@runCatching false
        if (!exactWriteGrant(project) || !isProjectPath(path) || !isCanonical("$admin/index") ||
            !missingGitPath("$admin/index.lock") || !permitsStatus(project, admin) ||
            !gitOperationIdle(project, admin)) return@runCatching false

        val row = runGit(project, "ls-files", "--stage", "--", path, gitDirectory = admin)
            ?.removeSuffix("\n") ?: return@runCatching false
        if (row.isEmpty()) {
            if (!stage) return@runCatching editLinkedDeletion(project, admin, path, indexed = null)
            return@runCatching stageUntrackedFile(project, path, admin) { linkedUntrackedSelection(project, admin) == path }
        }
        val header = row.substringBefore('\t').split(' ')
        if ('\n' in row || header.size != 3 || header[0] !in setOf("100644", "100755") ||
            !gitOid.matches(header[1]) || header[2] != "0" ||
            decodeGitPath(row.substringAfter('\t', "")) != path) return@runCatching false

        val flag = runGit(project, "ls-files", "-v", "--", path, gitDirectory = admin)
            ?.removeSuffix("\n") ?: return@runCatching false
        if (!flag.startsWith("H ") || decodeGitPath(flag.substring(2)) != path)
            return@runCatching false

        if (stage) {
            val file = "$project/$path"
            if (missingGitPath(file)) return@runCatching editLinkedDeletion(project, admin, path, row)
            if (!FileAccess.fileExists(file) || !isCanonical(file) || !discardPathAvailable(project, path) ||
                linkedGitAdmin(project) != admin) return@runCatching false
            runGit(project, "add", "--update", "--", path, gitDirectory = admin) != null
        } else {
            val head = runGit(project, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
                ?.trim()?.takeIf(gitOid::matches) ?: return@runCatching false
            val original = runGit(project, "ls-tree", "--full-tree", head, "--", path, gitDirectory = admin)
                ?.removeSuffix("\n") ?: return@runCatching false
            if (original.isEmpty()) return@runCatching unstageLinkedAddition(project, admin, path, head, row)
            val fields = original.substringBefore('\t').split(' ')
            if ('\n' in original || fields.size != 3 || fields[0] !in setOf("100644", "100755") ||
                fields[1] != "blob" || !gitOid.matches(fields[2]) ||
                decodeGitPath(original.substringAfter('\t', "")) != path ||
                linkedGitAdmin(project) != admin) return@runCatching false
            runGit(project, "reset", "--quiet", head, "--", path, gitDirectory = admin) != null
        }
    }.getOrDefault(false)
    if (!completed)
        report("KotlinGitStatus refused ${if (stage) "stage" else "unstage"}: linked index or local write preconditions failed")
    return completed
}

/** Keep deletion and restoration at one exact index entry, independent of blob size and worktree files. */
private fun editLinkedDeletion(project: String, admin: String, path: String, indexed: String?): Boolean = memScoped {
    val absolute = "$project/$path"
    val parent = absolute.substringBeforeLast('/')
    fun absent(): Boolean = isCanonical(parent) && DirAccess.dirExistsAbsolute(parent) && missingGitPath(absolute)
    if (!absent() || !linkedIndexNotSparse(project, admin)) return false
    val head = runGit(project, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return false
    val original = runGit(project, "ls-tree", "--full-tree", head, "--", path, gitDirectory = admin)
        ?.removeSuffix("\n") ?: return false
    val fields = original.substringBefore('\t').split(' ')
    if ('\n' in original || fields.size != 3 || fields[0] !in setOf("100644", "100755") ||
        fields[1] != "blob" || !gitOid.matches(fields[2]) || decodeGitPath(original.substringAfter('\t', "")) != path)
        return false
    val source = indexed?.substringBefore('\t')?.split(' ') ?: listOf(fields[0], fields[2])
    val (mode, oid) = source
    return applyLinkedIndexRemoval(project, admin, path, head, indexed, mode, oid, ::absent)
}

private fun unstageLinkedAddition(project: String, admin: String, path: String, head: String, indexed: String): Boolean {
    if (!linkedIndexNotSparse(project, admin)) return false
    val (mode, oid) = indexed.substringBefore('\t').split(' ')
    return applyLinkedIndexRemoval(project, admin, path, head, indexed, mode, oid) { linkedPlainFile(project, admin, path) }
}

private fun applyLinkedIndexRemoval(
    project: String, admin: String, path: String, head: String, indexed: String?, mode: String, oid: String,
    pathAllowed: () -> Boolean,
): Boolean = memScoped {
    if (!pathAllowed()) return false
    val directory = mkdtemp("$admin/kotlin-deletion-XXXXXX".cstr.getPointer(this))?.toKString() ?: return false
    val patch = "$directory/entry.patch"
    try {
        val oldPath = quotedGitPatchPath("a/$path")
        val newPath = quotedGitPatchPath("b/$path")
        // A binary reference patch carries exact blob IDs and lets apply verify the staged
        // preimage or absence under Git's real lock. The old blob already exists locally.
        val text = "diff --git $oldPath $newPath\ndeleted file mode $mode\n" +
            "index $oid..${"0".repeat(oid.length)}\nBinary files $oldPath and /dev/null differ\n"
        if (!writeTextFile(patch, text) ||
            runGit(project, "apply", "--summary", "--", patch, gitDirectory = admin) != " delete mode $mode $path\n" ||
            !pathAllowed() ||
            runGit(project, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)?.trim() != head ||
            runGit(project, "ls-files", "--stage", "--", path, gitDirectory = admin)?.removeSuffix("\n") != indexed.orEmpty() ||
            linkedGitAdmin(project) != admin)
            return false
        val reverse = if (indexed == null) arrayOf("--reverse") else emptyArray()
        return runGit(project, "apply", "--cached", "--whitespace=nowarn", *reverse, "--", patch, gitDirectory = admin) != null
    } finally {
        unlink(patch)
        rmdir(directory)
    }
}

private fun quotedGitPatchPath(path: String): String = buildString {
    append('"')
    for (byte in path.encodeToByteArray()) {
        val value = byte.toInt() and 0xff
        when (val char = value.toChar()) {
            '\\', '"' -> append('\\').append(char)
            in ' '..'~' -> append(char)
            else -> append('\\').append(value.toString(8).padStart(3, '0'))
        }
    }
    append('"')
}

private fun gitStage(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val path = stringFromSlot(args?.get(0)) ?: return
    if (editLinkedTrackedIndex(instance, path, stage = true) != null) return
    gitWrite(instance, "stage") { project ->
        if (!isProjectPath(path)) return@gitWrite false
        val gitlink = indexedGitlink(project, path)
        when {
            gitlink != null -> {
                val head = checkedOutGitlinkHead(project, path, gitlink) ?: return@gitWrite false
                writeGitlinkIndex(project, path, head)
            }
            isBlob(project, ":0:$path") -> runGit(project, "add", "--update", "--", path) != null
            else -> stageUntrackedFile(project, path)
        }
    }
}

private fun stageUntrackedFile(
    project: String, path: String, gitDirectory: String = "$project/.git", selected: () -> Boolean = { true },
): Boolean = memScoped {
    if (getenv("GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT")?.toKString() != project ||
        !previewableUntrackedFile(project, path) || !isUntrackedFile(project, path, gitDirectory) || !selected()) return false
    val directory = mkdtemp("$gitDirectory/kotlin-stage-XXXXXX".cstr.getPointer(this))?.toKString() ?: return false
    val index = "$directory/index"
    val patch = "$directory/new-file.patch"
    try {
        // Let Git apply its built-in attribute conversions in an isolated, initially empty index.
        // update-index processes the exact path without recursing into a replacement directory.
        if (runGit(project, "update-index", "--add", "--", path, temporaryIndex = index, gitDirectory = gitDirectory) == null) return false
        val emptyTree = runGit(project, "hash-object", "-t", "tree", "--", "/dev/null", gitDirectory = gitDirectory)
            ?.trim()?.takeIf(gitOid::matches) ?: return false
        // Applying a creation patch lets Git reject a path staged by another writer under the real index lock.
        val generated = runGitResult(project, "diff", "--cached", "--binary", "--full-index", "--ignore-submodules=all",
            *patchFlags.toTypedArray(),
            emptyTree, "--", path, temporaryIndex = index, captureFile = patch, gitDirectory = gitDirectory)
        if (generated?.code != 0L) return false
        val summary = runGit(project, "apply", "--summary", "--", patch, gitDirectory = gitDirectory) ?: return false
        // apply --summary emits the created path verbatim, control characters included, so match the
        // whole line: a single created file at exactly this path and mode, never a multi-line summary.
        if (summary != " create mode 100644 $path\n" && summary != " create mode 100755 $path\n") return false
        val stats = runGit(project, "apply", "--numstat", "--", patch, gitDirectory = gitDirectory)?.trimEnd('\n') ?: return false
        if ('\n' in stats || decodeGitPath(stats.split('\t', limit = 3).getOrNull(2) ?: return false) != path ||
            !previewableUntrackedFile(project, path) || !isUntrackedFile(project, path, gitDirectory) || !selected()) return false
        return runGit(project, "apply", "--cached", "--whitespace=nowarn", "--", patch, gitDirectory = gitDirectory) != null
    } finally {
        unlink(patch)
        unlink(index)
        unlink("$index.lock")
        rmdir(directory)
    }
}

/** Resolve the reset target once. Broken references must not be treated as the unborn branch's empty tree. */
private fun unstageTarget(project: String): String? {
    runGit(project, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")?.trim()?.takeIf(gitOid::matches)
        ?.let { return it }
    val branch = runGit(project, "symbolic-ref", "--quiet", "HEAD")?.trim() ?: return null
    if (!branch.startsWith("refs/heads/") || runGit(project, "check-ref-format", branch) == null) return null
    // show-ref also exits 1 for a malformed loose ref. Verify its absence on disk as well.
    val absentLooseRef = memScoped {
        val info = alloc<stat>()
        lstat("$project/.git/$branch", info.ptr) != 0 && errno == ENOENT
    }
    if (!absentLooseRef || runGitResult(project, "show-ref", "--verify", "--quiet", branch)?.code != 1L) return null
    return runGit(project, "hash-object", "-t", "tree", "--", "/dev/null")?.trim()?.takeIf(gitOid::matches)
}

private fun gitUnstage(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val path = stringFromSlot(args?.get(0)) ?: return
    if (editLinkedTrackedIndex(instance, path, stage = false) != null) return
    gitWrite(instance, "unstage") { project ->
        if (!isProjectPath(path)) return@gitWrite false
        val target = unstageTarget(project) ?: return@gitWrite false
        if (isBlob(project, ":0:$path") || isBlob(project, "$target:$path")) {
            runGit(project, "reset", "--quiet", target, "--", path) != null
        } else {
            unstageGitlink(project, path, target)
        }
    }
}

private fun unstageGitlink(project: String, path: String, target: String): Boolean {
    val staged = runGit(project, "ls-files", "--stage", "--", path) ?: return false
    val head = runGit(project, "ls-tree", "--full-tree", target, "--", path) ?: return false
    val stagedOid = exactGitlinkOid(staged, path, inIndex = true) ?: return false
    val headOid = exactGitlinkOid(head, path, inIndex = false) ?: return false
    if (stagedOid == headOid) return false
    // update-index addresses one literal entry. It neither visits the nested repository
    // nor replaces a directory of staged descendants, since --replace is absent.
    return if (headOid.isEmpty()) {
        runGit(project, "update-index", "--force-remove", "--", path) != null
    } else {
        writeGitlinkIndex(project, path, headOid)
    }
}

private fun exactGitlinkOid(output: String, path: String, inIndex: Boolean): String? {
    if (output.isEmpty()) return ""
    val row = output.removeSuffix("\n")
    if ('\n' in row || decodeGitPath(row.substringAfter('\t', "")) != path) return null
    val fields = row.substringBefore('\t').split(' ')
    if (fields.size != 3 || fields[0] != "160000") return null
    return if (inIndex && fields[2] == "0") fields[1].takeIf(gitOid::matches)
        else if (!inIndex && fields[1] == "commit") fields[2].takeIf(gitOid::matches)
        else null
}

private fun writeGitlinkIndex(project: String, path: String, oid: String): Boolean =
    runGit(project, "update-index", "--add", "--cacheinfo", "160000,$oid,$path") != null

private fun indexedGitlink(project: String, path: String, gitDirectory: String = "$project/.git"): String? =
    runGit(project, "ls-files", "--stage", "--", path, gitDirectory = gitDirectory)
        ?.let { exactGitlinkOid(it, path, inIndex = true) }?.takeIf { it.isNotEmpty() }

private fun indexedGitlinks(project: String): Map<String, String> {
    val staged = runGit(project, "ls-files", "--stage") ?: return emptyMap()
    val entries = mutableMapOf<String, String>()
    for (row in staged.lineSequence()) {
        if (!row.startsWith("160000 ")) continue
        val path = decodeGitPath(row.substringAfter('\t', ""))?.takeIf(::isProjectPath) ?: continue
        val oid = exactGitlinkOid(row, path, inIndex = true) ?: continue
        entries[path] = oid
    }
    return entries
}

private fun checkedOutGitlinkHead(project: String, path: String, indexed: String): String? =
    trustedSubmoduleHead(project, path)?.takeIf { it != indexed && it.length == indexed.length }

private fun trustedSubmoduleHead(
    project: String, path: String, expectedAdmin: String? = null, parentAdmin: String = "$project/.git",
): String? {
    val checkout = "$project/$path"
    if (!isCanonical(checkout) || !DirAccess.dirExistsAbsolute(checkout)) return null
    val admin = gitlinkAdminDirectory(project, checkout, parentAdmin) ?: return null
    if ((expectedAdmin != null && admin != expectedAdmin) ||
        !isCanonical(admin) || !DirAccess.dirExistsAbsolute(admin) ||
        !missingGitPath("$admin/commondir") || !missingGitPath("$admin/objects/info/alternates")) return null
    return runGit(checkout, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.removeSuffix("\n")?.takeIf(gitOid::matches)
}

private fun gitlinkAdminDirectory(
    project: String, checkout: String, parentAdmin: String = "$project/.git",
): String? = memScoped {
    val marker = "$checkout/.git"
    val info = alloc<stat>()
    if (lstat(marker, info.ptr) != 0) return null
    when (info.st_mode.toInt() and S_IFMT) {
        S_IFDIR -> marker
        S_IFREG -> {
            if (info.st_size !in 1..4096) return null
            val record = FileAccess.getFileAsString(marker).removeSuffix("\n")
            if (!record.startsWith("gitdir: ") || record.contains('\n') || record.contains('\r')) return null
            val value = record.removePrefix("gitdir: ")
            if (value.isEmpty() || '\u0000' in value) return null
            val path = if (value.startsWith('/')) value else "$checkout/$value"
            val resolved = realpath(path, allocArray<ByteVar>(PATH_MAX))?.toKString() ?: return null
            resolved.takeIf { it.startsWith("$parentAdmin/modules/") }
        }
        else -> null
    }
}

private fun missingGitPath(path: String): Boolean = memScoped {
    lstat(path, alloc<stat>().ptr) != 0 && errno == ENOENT
}

private fun worktreeGitlinkDiff(project: String, path: String): List<CValue>? {
    if (!hasWriteGrant(project)) return null
    val old = indexedGitlink(project, path) ?: return null
    val head = checkedOutGitlinkHead(project, path, old) ?: return null
    val hunks = gitBufferDiff("Subproject commit $old\n", "Subproject commit $head\n") ?: return null
    return listOf(CValue.Entries(listOf(
        "old_file" to CValue.Text(path), "new_file" to CValue.Text(path), "diff_hunks" to vcsRows(hunks),
    )))
}

/** Rewriting the work tree discards unsaved edits, so the write grant alone does not open it. */
private fun hasDiscardGrant(project: String): Boolean =
    getenv("GODOT_KOTLIN_VCS_DISCARD_ROOT")?.toKString() == project

/**
 * One porcelain row pins the exact path, so a discardable change is a work-tree modification or
 * deletion of a file the index still holds. An untracked file has no row without the untracked
 * switch, and an intent-to-add file reads as a work-tree A whose index blob is empty.
 */
private fun workTreeChange(project: String, path: String, gitDirectory: String = "$project/.git"): Boolean {
    val status = runGit(project, "status", "--porcelain=v1", "--untracked-files=no", "--", path,
        gitDirectory = gitDirectory) ?: return false
    val line = status.trimEnd('\n')
    return '\n' !in line && line.length >= 4 && line[2] == ' ' && line[0] !in "UT" &&
        line[1] in "MD" && decodeGitPath(line.substring(3)) == path
}

private fun gitDiscard(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val path = stringFromSlot(args?.get(0)) ?: return
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val restored = runCatching {
            val admin = linkedGitAdmin(project) ?: return@runCatching false
            exactWriteGrant(project) && hasDiscardGrant(project) && isProjectPath(path) &&
                isCanonical("$admin/index") && missingGitPath("$admin/index.lock") &&
                permitsStatus(project, admin) && gitOperationIdle(project, admin) &&
                editorAllowsWorktreeRewrite() && workTreeChange(project, path, admin) &&
                restoreFromIndex(project, path, admin)
        }.getOrDefault(false)
        if (!restored) report("KotlinGitStatus refused discard: linked worktree or local write preconditions failed")
        return
    }
    gitWrite(project, "discard") {
        isProjectPath(path) && hasDiscardGrant(it) && editorAllowsWorktreeRewrite() &&
            workTreeChange(it, path) && restoreFromIndex(it, path)
    }
}

/**
 * A porcelain deletion can also mean a blocking directory at the file's path, or a file or
 * symlink at a parent path. Git restore can remove those entries to materialize the index file.
 * Require actual directories along the path and a regular or absent destination.
 */
private fun discardPathAvailable(project: String, path: String): Boolean = memScoped {
    val info = alloc<stat>()
    val parts = path.split('/')
    var absolute = project
    for ((index, part) in parts.withIndex()) {
        absolute += "/$part"
        if (lstat(absolute, info.ptr) != 0) return@memScoped errno == ENOENT
        val expectedType = if (index == parts.lastIndex) S_IFREG else S_IFDIR
        if (info.st_mode.toInt() and S_IFMT != expectedType) return@memScoped false
    }
    true
}

/** The result is proven by the work tree matching the index again while the staged half, HEAD and branch stand still. */
private fun restoreFromIndex(project: String, path: String, gitDirectory: String = "$project/.git"): Boolean {
    val head = runGit(project, "rev-parse", "HEAD", gitDirectory = gitDirectory) ?: return false
    val branch = runGit(project, "branch", "--show-current", gitDirectory = gitDirectory) ?: return false
    val staged = runGit(project, "ls-files", "--stage", "--", path, gitDirectory = gitDirectory) ?: return false
    val row = staged.removeSuffix("\n")
    val header = row.substringBefore('\t').split(' ')
    if ('\n' in row || header.size != 3 || header[0] !in setOf("100644", "100755") ||
        !gitOid.matches(header[1]) || header[2] != "0" || decodeGitPath(row.substringAfter('\t', "")) != path) return false
    if (gitDirectory != "$project/.git") {
        val flag = runGit(project, "ls-files", "-v", "--", path, gitDirectory = gitDirectory)
            ?.removeSuffix("\n") ?: return false
        if (!flag.startsWith("H ") || decodeGitPath(flag.substring(2)) != path) return false
    }
    if (!discardPathAvailable(project, path) ||
        (gitDirectory != "$project/.git" && linkedGitAdmin(project) != gitDirectory)) return false
    if (runGit(project, "restore", "--worktree", "--no-recurse-submodules", "--", path, gitDirectory = gitDirectory) == null) return false
    return runGit(project, "diff", "--name-only", "--", path, gitDirectory = gitDirectory) == "" &&
        runGit(project, "ls-files", "--stage", "--", path, gitDirectory = gitDirectory) == staged &&
        runGit(project, "rev-parse", "HEAD", gitDirectory = gitDirectory) == head && runGit(project, "branch", "--show-current", gitDirectory = gitDirectory) == branch
}

private fun gitCommit(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val message = stringFromSlot(args?.get(0)) ?: return
    val valid = args?.get(1)?.reinterpret<UByteVar>()?.pointed?.value == 0.toUByte() &&
        message.isNotBlank() && message.length <= 16_384 && '\u0000' !in message
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val committed = runCatching { valid && commitLinkedWorktree(project, message) }.getOrDefault(false)
        if (committed) report("KotlinGitStatus committed authorized linked worktree index")
        else report("KotlinGitStatus refused commit: linked worktree or local write preconditions failed")
        return
    }
    gitWrite(project, "commit") {
        valid && runGit(it, "commit", "--no-gpg-sign", "--no-verify", "--cleanup=verbatim", "-m", message) != null
    }
}

/** Hold the real linked index lock while reading the staged entries and updating the occupied branch. */
private fun commitLinkedWorktree(project: String, message: String): Boolean = memScoped {
    if (!MainThread.isCurrent() || !exactWriteGrant(project)) return false
    val admin = linkedGitAdmin(project) ?: return false
    if (!isCanonical("$admin/index") || !isCanonical("$admin/HEAD") || !permitsStatus(project, admin)) return false
    val lock = "$admin/index.lock"
    val descriptor = open(lock, O_CREAT or O_EXCL or O_NOFOLLOW or O_WRONLY, S_IRUSR or S_IWUSR)
    if (descriptor < 0) return false
    try {
        if (!gitOperationIdle(project, admin)) return false
        val directory = mkdtemp("$admin/kotlin-commit-XXXXXX".cstr.getPointer(this))?.toKString() ?: return false
        try {
            commitLinkedIndex(project, admin, directory, descriptor, message)
        } finally {
            unlink("$directory/registry")
            unlink("$directory/index.lock")
            unlink("$directory/index")
            rmdir(directory)
        }
    } finally {
        if (ownsGitLock(lock, descriptor)) unlink(lock)
        close(descriptor)
    }
}

private fun ownsGitLock(lock: String, descriptor: Int): Boolean = memScoped {
    val owner = alloc<stat>()
    val current = alloc<stat>()
    fstat(descriptor, owner.ptr) == 0 && lstat(lock, current.ptr) == 0 &&
        owner.st_dev == current.st_dev && owner.st_ino == current.st_ino
}

private fun commitLinkedIndex(
    project: String, admin: String, directory: String, lockDescriptor: Int, message: String,
): Boolean {
    val branch = runGit(project, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", gitDirectory = admin)
        ?.removeSuffix("\n")?.takeIf { it.startsWith("refs/heads/") } ?: return false
    if (!validBranch(project, branch.removePrefix("refs/heads/"), admin)) return false
    val parent = runGit(project, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return false
    if (!ownsLinkedBranch(project, admin, "$directory/registry", branch, parent)) return false
    val changes = linkedCommitChanges(project, admin, parent) ?: return false
    val index = "$directory/index"
    if (runGit(project, "read-tree", parent, temporaryIndex = index, gitDirectory = admin) == null) return false
    for ((path, mode, oid) in changes.sortedBy { it.second != "000000" }) {
        val command = if (mode == "000000") listOf("update-index", "--force-remove", "--", path)
            else listOf("update-index", "--add", "--cacheinfo", "$mode,$oid,$path")
        if (runGit(project, *command.toTypedArray(), temporaryIndex = index, gitDirectory = admin) == null) return false
    }
    val tree = runGit(project, "write-tree", temporaryIndex = index, gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return false
    val commit = runGit(project, "-c", "user.useConfigOnly=true", "commit-tree", tree, "-p", parent, "-m", message,
        gitDirectory = admin)?.trim()?.takeIf(gitOid::matches) ?: return false
    // A stale-lock cleanup outside Git can revoke our lock without moving the branch.
    if (!gitOperationIdle(project, admin) || linkedGitAdmin(project) != admin ||
        !ownsLinkedBranch(project, admin, "$directory/registry", branch, parent) ||
        linkedCommitChanges(project, admin, parent) != changes ||
        !ownsGitLock("$admin/index.lock", lockDescriptor)) return false
    return runGit(project, "update-ref", "--no-deref", "-m", "commit from Godot editor", branch, commit, parent,
        gitDirectory = admin) != null
}

private fun ownsLinkedBranch(project: String, admin: String, output: String, branch: String, parent: String): Boolean {
    // Human-readable worktree output quotes unusual paths and has no reliable line delimiter.
    val result = runGitResult(project, "worktree", "list", "--porcelain", "-z", captureFile = output,
        gitDirectory = admin) ?: return false
    if (result.code != 0L) return false
    val registry = readCanonicalLocalText(output, 256_000)?.takeIf { it.endsWith("\u0000\u0000") } ?: return false
    val records = registry.dropLast(2).split("\u0000\u0000").map { it.split('\u0000') }
    val record = records.singleOrNull { "branch $branch" in it } ?: return false
    return record == listOf("worktree $project", "HEAD $parent", "branch $branch") &&
        runGit(project, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", gitDirectory = admin) == "$branch\n" &&
        runGitResult(project, "symbolic-ref", "--quiet", "--no-recurse", branch, gitDirectory = admin)?.code == 1L
}

private fun linkedCommitChanges(project: String, admin: String, parent: String): List<Triple<String, String, String>>? {
    val sparse = runGitResult(project, "config", "--type=bool", "--get", "core.sparseCheckout", gitDirectory = admin)
        ?: return null
    if (sparse.code != 1L && (sparse.code != 0L || sparse.output.trim() != "false")) return null
    val flags = runGit(project, "ls-files", "-v", gitDirectory = admin) ?: return null
    if (flags.lineSequence().any { it.isNotEmpty() && !it.startsWith("H ") }) return null
    val raw = runGit(project, "diff", "--cached", "--raw", "--no-abbrev", "--no-renames", "--no-ext-diff", "--no-textconv",
        "--ignore-submodules=none", parent, "--", gitDirectory = admin) ?: return null
    val rows = raw.removeSuffix("\n").split('\n')
    if (raw.length !in 1..256_000 || rows.size !in 1..256) return null
    val ordinaryModes = setOf("000000", "100644", "100755")
    val paths = mutableSetOf<String>()
    return rows.map { row ->
        val path = decodeGitPath(row.substringAfter('\t', ""))?.takeIf(::isProjectPath) ?: return null
        val fields = row.substringBefore('\t').split(' ')
        if (fields.size != 5 || !fields[0].startsWith(':') || fields[0].removePrefix(":") !in ordinaryModes ||
            fields[1] !in ordinaryModes || !gitOid.matches(fields[2]) || !gitOid.matches(fields[3]) ||
            fields[4] !in setOf("A", "M", "D") || !paths.add(path)) return null
        Triple(path, fields[1], fields[3])
    }
}

private fun gitCreateBranch(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val branch = stringFromSlot(args?.get(0)) ?: return
    gitWrite(instance, "create branch") { project ->
        validBranch(project, branch) && runGit(project, "branch", "--no-track", "--", branch) != null
    }
}

private fun gitRemoveBranch(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val branch = stringFromSlot(args?.get(0)) ?: return
    gitWrite(instance, "delete branch") { project ->
        validBranch(project, branch) && runGit(project, "merge-base", "--is-ancestor", "refs/heads/$branch", "HEAD") != null &&
            runGit(project, "branch", "--delete", "--", branch) != null
    }
}

private fun validBranch(project: String, branch: String, gitDirectory: String = "$project/.git"): Boolean =
    branch.isNotEmpty() && !branch.startsWith('-') && '\u0000' !in branch &&
        runGit(project, "check-ref-format", "refs/heads/$branch", gitDirectory = gitDirectory) != null

private fun isBlob(project: String, spec: String): Boolean = runGit(project, "cat-file", "-t", spec)?.trim() == "blob"

private fun gitCheckoutBranch(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val branch = stringFromSlot(args?.get(0))
    // The stock dock reloads scene tabs even when this virtual returns false. Keep the
    // existing same-tree behavior there and expose the guarded operation separately.
    val switched = branch != null && gitWrite(instance, "checkout") { project ->
        switchBranch(project, branch, allowWorktree = false)
    }
    writeBoolSlot(result, switched)
}

private fun switchBranch(
    project: String, branch: String, allowWorktree: Boolean, gitDirectory: String = "$project/.git",
): Boolean {
    if (!validBranch(project, branch, gitDirectory)) return false
    val target = runGit(project, "rev-parse", "--verify", "refs/heads/$branch^{tree}", gitDirectory = gitDirectory)
        ?.trim() ?: return false
    val head = runGit(project, "rev-parse", "--verify", "HEAD^{tree}", gitDirectory = gitDirectory)
        ?.trim() ?: return false
    if (gitDirectory != "$project/.git") {
        // A linked checkout must leave the common repository and every child repository alone.
        if (!allowWorktree || !maySwitchWorktree(project, head, target, gitDirectory = gitDirectory) ||
            !checkoutStatusMatches(project, emptySet(), gitDirectory) || linkedGitAdmin(project) != gitDirectory) return false
    } else if (target == head) {
        if (!checkoutStatusMatches(project, emptySet())) return false
    } else if (!allowWorktree || !maySwitchWorktree(project, head, target, branchCheckout = true)) {
        return false
    }
    val changed = runGit(project, "switch", "--no-guess", "--no-recurse-submodules", "--no-overwrite-ignore", branch,
        gitDirectory = gitDirectory) != null
    if (changed && target != head) report("KotlinGitStatus switched authorized different tree")
    return changed
}

private fun editorProject(instance: GDExtensionClassInstancePtr?): String? {
    if (instance == null || !MainThread.isCurrent()) return null
    return runCatching { projectGitRoot(ProjectSettings.globalizePath("res://").trimEnd('/')) }.getOrNull()
}

private fun publicWorktreeCheckout(instance: GDExtensionClassInstancePtr?, branch: String?): Boolean {
    if (instance == null || branch == null || !MainThread.isCurrent()) return false
    val switched = runCatching {
        val project = ProjectSettings.globalizePath("res://").trimEnd('/')
        if (projectGitRoot(project) == project) {
            gitWrite(project, "checkout") { switchBranch(it, branch, allowWorktree = true) }
        } else {
            val admin = linkedGitAdmin(project) ?: return@runCatching false
            // General writes remain standalone-only. This operation pins both validated linked paths.
            val completed = getenv("GODOT_KOTLIN_VCS_WRITABLE_ROOT")?.toKString() == project &&
                permitsStatus(project, admin) && gitOperationIdle(project, admin) &&
                switchBranch(project, branch, allowWorktree = true, gitDirectory = admin)
            if (!completed) report("KotlinGitStatus refused linked checkout: local write grant or Git preconditions failed")
            completed
        }
    }.getOrDefault(false)
    if (switched) EditorInterface.getResourceFilesystem()?.scan()
    return switched
}

private fun worktreeMethodArgument(
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    error: CPointer<GDExtensionCallError>?,
): String? {
    if (count != 1L) {
        error?.pointed?.apply {
            this.error = if (count < 1L) GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS else GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
            expected = 1
        }
        return null
    }
    val arg = args?.get(0)
    if (variantTypeOf(arg) != GDEXTENSION_VARIANT_TYPE_STRING) {
        error?.pointed?.apply {
            this.error = GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            argument = 0
            expected = GDEXTENSION_VARIANT_TYPE_STRING.toInt()
        }
        return null
    }
    return variantText(arg)
}

private fun gitWorktreeCheckoutCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val branch = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, publicWorktreeCheckout(instance, branch))
}

private fun gitWorktreeCheckoutPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, publicWorktreeCheckout(instance, stringFromSlot(args?.get(0))))
}

/** Only use tracked, unmodified module declarations. A project file cannot grant an alternate destination. */
private fun hasTrackedSubmoduleDeclarations(project: String, gitDirectory: String = "$project/.git"): Boolean {
    val modules = "$project/.gitmodules"
    if (!isCanonical(modules) || !FileAccess.fileExists(modules) ||
        runGit(project, "cat-file", "-t", ":0:.gitmodules", gitDirectory = gitDirectory)?.trim() != "blob") return false
    val head = runGit(project, "rev-parse", "--verify", "HEAD:.gitmodules", gitDirectory = gitDirectory) ?: return false
    val staged = runGit(project, "rev-parse", "--verify", ":0:.gitmodules", gitDirectory = gitDirectory) ?: return false
    // A stat-cache or assume-unchanged flag can hide worktree edits from git diff.
    return head == staged &&
        runGit(project, "hash-object", "--path=.gitmodules", "--", ".gitmodules", gitDirectory = gitDirectory) == staged
}

/** Initialize just the local configuration for an exact tracked gitlink. Git performs no checkout or transfer. */
private fun initializeSubmodule(instance: GDExtensionClassInstancePtr?, path: String?): Boolean {
    val project = editorProject(instance) ?: return false
    return path != null && gitWrite(project, "initialize submodule") {
        isProjectPath(path) && indexedGitlink(it, path) != null && hasTrackedSubmoduleDeclarations(it) &&
            runGit(it, "submodule", "init", "--", path) != null
    }
}

private fun gitInitializeSubmoduleCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val path = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, initializeSubmodule(instance, path))
}

private fun gitInitializeSubmodulePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, initializeSubmodule(instance, stringFromSlot(args?.get(0))))
}

private fun unpopulatedSubmodulePath(project: String, path: String): Boolean {
    val absolute = "$project/$path"
    val parent = absolute.substringBeforeLast('/')
    if (!isCanonical(parent) || !DirAccess.dirExistsAbsolute(parent)) return false
    if (!missingGitPath(absolute) && (!isCanonical(absolute) || !emptySubmoduleDirectory(absolute))) return false
    val admin = "$project/.git/modules"
    return isCanonical("$project/.git") && (missingGitPath(admin) || isCanonical(admin))
}

private fun freshSubmodulePath(project: String, path: String, name: String): Boolean =
    unpopulatedSubmodulePath(project, path) &&
        submoduleAdminPath(project, name)?.let(::missingGitPath) == true

private fun emptySubmoduleDirectory(path: String): Boolean {
    // Include hidden files and symlinks. Editor directory listings can filter both.
    val descriptor = open(path, O_RDONLY or O_DIRECTORY or O_NOFOLLOW or O_NONBLOCK)
    if (descriptor < 0) return false
    val directory = fdopendir(descriptor) ?: run {
        close(descriptor)
        return false
    }
    try {
        while (true) {
            val name = readdir(directory)?.pointed?.d_name?.toKString() ?: return true
            if (name != "." && name != "..") return false
        }
    } finally {
        closedir(directory)
    }
}

private fun trackedSubmoduleName(project: String, path: String, gitDirectory: String = "$project/.git"): String? {
    val declarations = runGit(project, "config", "--no-includes", "--file", ".gitmodules",
        "--get-regexp", "^submodule\\..*\\.path$", gitDirectory = gitDirectory) ?: return null
    val entries = declarations.lineSequence().filter(String::isNotEmpty).map { row ->
        row.substringBefore(' ').removePrefix("submodule.").removeSuffix(".path") to row.substringAfter(' ', "")
    }.toList()
    val (name) = entries.singleOrNull { (_, checkout) -> checkout == path } ?: return null
    val parts = name.split('/')
    if (name.length > 240 || parts.size > 8 || !parts.all(remoteName::matches)) return null
    // An administrative directory cannot also serve as another module's namespace.
    if (entries.count { (other) ->
            other.equals(name, ignoreCase = true) ||
                other.startsWith("$name/", ignoreCase = true) || name.startsWith("$other/", ignoreCase = true)
        } != 1) return null
    return name
}

/** Inspect every existing prefix before Git can create or use a nested admin directory. */
private fun submoduleAdminPath(project: String, name: String, gitDirectory: String = "$project/.git"): String? {
    val parts = name.split('/')
    var directory = "$gitDirectory/modules"
    for (part in parts) {
        if (!missingGitPath(directory) &&
            (!isCanonical(directory) || !DirAccess.dirExistsAbsolute(directory) ||
                listOf("HEAD", "config", "objects", "refs", "commondir").any { !missingGitPath("$directory/$it") }))
            return null
        directory += "/$part"
    }
    return directory.takeIf { missingGitPath(it) || (isCanonical(it) && DirAccess.dirExistsAbsolute(it)) }
}

/** Materialize an inactive local Git cache without a fetch, clone or recursive checkout. */
private fun checkoutCachedSubmodule(project: String, path: String, name: String, indexed: String): Boolean {
    val admin = submoduleAdminPath(project, name) ?: return false
    if (!DirAccess.dirExistsAbsolute(admin) ||
        listOf("commondir", "worktrees", "objects/info/alternates", "objects/info/http-alternates",
            "index.lock", "HEAD.lock", "config.lock").any { !missingGitPath("$admin/$it") }) return false
    if (runGit(project, "config", "--no-includes", "--file", ".gitmodules", "--get-all", "submodule.$name.path") != "$path\n")
        return false
    val worktree = runGitResult(admin, "config", "--get-all", "core.worktree", gitDirectory = admin) ?: return false
    if (worktree.code != 1L || worktree.output.isNotEmpty() ||
        runGit(admin, "config", "--type=bool", "--get", "core.bare", gitDirectory = admin)?.trim() != "false" ||
        !submoduleCheckoutIndex(admin, admin)) return false
    val current = runGit(admin, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return false
    if (runGit(admin, "diff", "--cached", "--quiet", "--no-ext-diff", current, "--", gitDirectory = admin) == null ||
        runGit(admin, "merge-base", "--is-ancestor", current, indexed, gitDirectory = admin) == null ||
        !verifiedCachedTree(admin, indexed)) return false
    val restored = runGitResult(project, "submodule", "update", "--checkout", "--no-fetch",
        "--no-recommend-shallow", "--", path, transportOptions = listOf("-c", "submodule.recurse=false"))
    return restored?.code == 0L && trustedSubmoduleHead(project, path, admin) == indexed
}

private fun verifiedCachedTree(admin: String, indexed: String): Boolean {
    val entries = runGit(admin, "ls-tree", "-r", "--full-tree", indexed, "--", gitDirectory = admin) ?: return false
    val spellings = mutableMapOf<String, String>()
    for (row in entries.lineSequence().filter { it.isNotEmpty() }) {
        val fields = row.substringBefore('\t').split(' ')
        if (fields.size != 3 || fields[0] !in setOf("100644", "100755") ||
            fields[1] != "blob" || !gitOid.matches(fields[2])) return false
        val path = decodeGitPath(row.substringAfter('\t', ""))?.takeIf(::isMergePath) ?: return false
        // A fresh materialization must preserve every path, including directory spellings on macOS.
        var prefix = ""
        for (component in path.split('/')) {
            if (component.equals(".git", ignoreCase = true)) return false
            prefix = if (prefix.isEmpty()) component else "$prefix/$component"
            val spelling = gitCheckoutSpelling(prefix) ?: return false
            val prior = spellings.put(spelling.lowercase(), prefix)
            if (prior != null && prior != prefix) return false
        }
    }
    return runGit(admin, "rev-list", "--objects", "--quiet", "--missing=error",
        "$indexed^{tree}", gitDirectory = admin) != null
}

/** Restore an initialized gitlink from its verified cache or an explicitly authorized local remote. */
private fun checkoutUnpopulatedSubmodule(instance: GDExtensionClassInstancePtr?, path: String?): Boolean {
    val project = editorProject(instance) ?: return false
    if (path == null || !isProjectPath(path)) return false
    val completed = gitWrite(project, "checkout unpopulated submodule") {
        if (getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != it ||
            !editorAllowsWorktreeRewrite() || !hasTrackedSubmoduleDeclarations(it)) return@gitWrite false
        val indexed = indexedGitlink(it, path) ?: return@gitWrite false
        val name = trackedSubmoduleName(it, path) ?: return@gitWrite false
        if (!unpopulatedSubmodulePath(it, path)) return@gitWrite false
        val url = runGit(it, "config", "--local", "--get-all", "submodule.$name.url")?.removeSuffix("\n")
            ?: return@gitWrite false
        val admin = submoduleAdminPath(it, name) ?: return@gitWrite false
        if (!missingGitPath(admin)) {
            return@gitWrite url.isNotEmpty() && '\n' !in url && checkoutCachedSubmodule(it, path, name, indexed)
        }
        val remote = allowedFileRemote(url, it) ?: return@gitWrite false
        val config = runGit(it, "config", "--list", "--name-only") ?: return@gitWrite false
        if (config.lineSequence().any { key -> key.startsWith("url.") } ||
            runGit(remote, "cat-file", "-t", indexed, gitDirectory = remote)?.trim() != "commit" ||
            !uniqueCheckoutPaths(remote, indexed, remote)) return@gitWrite false
        val result = runGitResult(it, "submodule", "update", "--checkout", "--no-fetch", "--no-recommend-shallow", "--", path,
            protocol = "file", transportOptions = listOf("-c", "submodule.$name.url=${fileRemoteUrl(remote)}"))
        result?.code == 0L && trustedSubmoduleHead(it, path, admin) == indexed
    }
    if (completed) EditorInterface.getResourceFilesystem()?.scan()
    return completed
}

private fun gitCheckoutSubmoduleCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val path = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, checkoutUnpopulatedSubmodule(instance, path))
}

private fun gitCheckoutSubmodulePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, checkoutUnpopulatedSubmodule(instance, stringFromSlot(args?.get(0))))
}

private fun authorizedSubmoduleSource(
    project: String, checkout: String, admin: String, name: String, parentAdmin: String,
): String? {
    val url = runGit(project, "config", "--local", "--get-all", "submodule.$name.url", gitDirectory = parentAdmin)
        ?.removeSuffix("\n") ?: return null
    val remote = allowedFileRemote(url, project) ?: return null
    val childConfig = runGit(checkout, "config", "--list", "--name-only", gitDirectory = admin) ?: return null
    return remote.takeUnless { childConfig.lineSequence().any { it.startsWith("url.") } }
}

/**
 * Import exactly the indexed descendant from the parent's authorized local bare remote.
 * Preflight the history and tree in the remote before writing any objects in the checkout.
 */
private fun fetchLocalSubmoduleRevision(
    project: String,
    checkout: String,
    admin: String,
    name: String,
    current: String,
    indexed: String,
    parentAdmin: String = "$project/.git",
): Boolean {
    val remote = authorizedSubmoduleSource(project, checkout, admin, name, parentAdmin) ?: return false
    if (runGit(remote, "cat-file", "-t", indexed, gitDirectory = remote)?.trim() != "commit" ||
        !localSubmoduleAdvanceReady(remote, remote, current, indexed)) return false
    val fetched = runGitResult(checkout, "fetch", "--no-tags", "--no-prune", "--no-recurse-submodules",
        "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", "--", fileRemoteUrl(remote), indexed,
        gitDirectory = admin, protocol = "file", transportOptions = listOf("-c", "fetch.writeCommitGraph=false"))
    return fetched?.code == 0L
}

private fun submoduleCheckoutIndex(checkout: String, admin: String, allowAttached: Boolean = false): Boolean {
    if (!permitsStatus(checkout, admin) || !gitOperationIdle(checkout, admin)) return false
    val head = runGitResult(checkout, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", gitDirectory = admin)
        ?: return false
    if (head.code != 1L) {
        if (!allowAttached || head.code != 0L) return false
        val branch = head.output.removeSuffix("\n")
        if (!branch.startsWith("refs/heads/") ||
            runGit(checkout, "check-ref-format", branch, gitDirectory = admin) == null ||
            runGitResult(checkout, "symbolic-ref", "--quiet", "--no-recurse", branch, gitDirectory = admin)?.code != 1L)
            return false
    }
    val sparse = runGitResult(checkout, "config", "--type=bool", "--get", "core.sparseCheckout",
        gitDirectory = admin) ?: return false
    if (sparse.code != 1L && (sparse.code != 0L || sparse.output.trim() != "false")) return false
    val flags = runGit(checkout, "ls-files", "-v", gitDirectory = admin) ?: return false
    return flags.lineSequence().none { it.isNotEmpty() && it[0] != 'H' }
}

private fun cleanSubmoduleWorktree(checkout: String, admin: String, allowAttached: Boolean = false): Boolean =
    submoduleCheckoutIndex(checkout, admin, allowAttached) &&
        runGit(checkout, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching",
            "--ignore-submodules=none", gitDirectory = admin) == ""


/** Verify an old-form submodule's in-place repository without absorbing its administration. */
private fun trustedEmbeddedSubmoduleHead(
    project: String, path: String, name: String, parentAdmin: String = "$project/.git",
): String? {
    val checkout = "$project/$path"
    val marker = "$checkout/.git"
    val managedAdmin = submoduleAdminPath(project, name, parentAdmin) ?: return null
    if (!isCanonical(marker) || !DirAccess.dirExistsAbsolute(marker) || !missingGitPath(managedAdmin)) return null
    val head = trustedSubmoduleHead(project, path, marker, parentAdmin) ?: return null
    if (projectGitRoot(checkout) != checkout) return null
    val worktree = runGitResult(checkout, "config", "--get-all", "core.worktree", gitDirectory = marker)
        ?: return null
    return head.takeIf { worktree.code == 1L && worktree.output.isEmpty() }
}

private data class SubmoduleUpdateTarget(
    val parent: String, val parentAdmin: String, val path: String, val name: String, val indexed: String,
)

private fun submoduleUpdateTarget(
    project: String, path: String, traverse: Boolean,
    verifyAncestor: ((String, String) -> Boolean)? = null,
): SubmoduleUpdateTarget? {
    var parent = project
    var parentAdmin = "$project/.git"
    var remaining = path
    while (hasTrackedSubmoduleDeclarations(parent, parentAdmin)) {
        if (verifyAncestor?.invoke(parent, parentAdmin) == false) return null
        val indexed = indexedGitlink(parent, remaining, parentAdmin)
        if (indexed != null) {
            val name = trackedSubmoduleName(parent, remaining, parentAdmin) ?: return null
            return SubmoduleUpdateTarget(parent, parentAdmin, remaining, name, indexed)
        }
        if (!traverse) return null
        // Every traversed ancestor must be exactly the checkout recorded by its parent's HEAD
        // and index. Only the leaf is intentionally updated; sibling repositories stay untouched.
        val prefix = remaining.indices.asSequence().filter { remaining[it] == '/' }
            .map { remaining.substring(0, it) }
            .firstNotNullOfOrNull { candidate ->
                indexedGitlink(parent, candidate, parentAdmin)?.let { candidate to it }
            } ?: return null
        val (childPath, expected) = prefix
        val committed = runGit(parent, "ls-tree", "--full-tree", "HEAD", "--", childPath,
            gitDirectory = parentAdmin)?.let { exactGitlinkOid(it, childPath, inIndex = false) }
        if (committed != expected) return null
        val childName = trackedSubmoduleName(parent, childPath, parentAdmin) ?: return null
        val childAdmin = verifiedSubmoduleWorktreeAdmin(parent, childPath, childName, parentAdmin) ?: return null
        val child = "$parent/$childPath"
        if (trustedSubmoduleHead(parent, childPath, childAdmin, parentAdmin) != expected ||
            !submoduleCheckoutIndex(child, childAdmin, allowAttached = true)) return null
        remaining = remaining.substring(childPath.length + 1)
        parent = child
        parentAdmin = childAdmin
    }
    return null
}

private fun localSubmoduleAdvanceReady(checkout: String, admin: String, current: String, indexed: String): Boolean =
    runGit(checkout, "merge-base", "--is-ancestor", current, indexed, gitDirectory = admin) != null &&
        worktreeChangesAllowed(checkout, current, indexed, admin) &&
        uniqueCheckoutPaths(checkout, indexed, admin)

private const val SUBMODULE_PREFLIGHT_LIMIT = 16

/** Delete only the private Git scratch directory. Never follow a generated symlink. */
private fun removeSubmoduleProbeDirectory(path: String): Boolean = memScoped {
    val descriptor = open(path, O_RDONLY or O_DIRECTORY or O_NOFOLLOW or O_NONBLOCK)
    if (descriptor < 0) return false
    val directory = fdopendir(descriptor) ?: run {
        close(descriptor)
        return false
    }
    var clean = true
    try {
        val info = alloc<stat>()
        while (true) {
            val name = readdir(directory)?.pointed?.d_name?.toKString() ?: break
            if (name == "." || name == "..") continue
            val child = "$path/$name"
            clean = if (lstat(child, info.ptr) != 0) false
                else if (info.st_mode.toInt() and S_IFMT == S_IFDIR) removeSubmoduleProbeDirectory(child) && clean
                else unlink(child) == 0 && clean
        }
    } finally {
        closedir(directory)
    }
    rmdir(path) == 0 && clean
}

private fun submoduleDaemonHost(url: String): String? {
    if (validateNetworkRemote(url, daemonUrl) == null) return null
    val authority = linkedGitDaemonAuthority.matchEntire(url.removePrefix("git://").substringBefore('/')) ?: return null
    val port = authority.groups["port"]?.value?.toIntOrNull() ?: return null
    return authority.groups["host"]?.value?.takeIf { port in 1..65535 }
}

private fun privateSubmoduleDaemon(url: String): Boolean {
    val host = submoduleDaemonHost(url) ?: return false
    if (!canonicalNonLoopbackIpv4(host)) return false
    val parts = host.split('.')
    return parts[0] == "10" || (parts[0] == "172" && parts[1].toInt() in 16..31) ||
        (parts[0] == "192" && parts[1] == "168")
}

// A launcher may only preserve the first line of an environment value. Keep
// presence checks on the original key. Invalid envelopes must never select a
// fallback profile, so return an invalid (empty) grant rather than null.
private fun transportGrant(key: String): String? {
    val value = getenv(key)?.toKString() ?: return null
    if (!value.startsWith("b64:")) return value
    val payload = value.substring(4)
    if (payload.length !in 1..49152) return ""
    return runCatching {
        val bytes = Base64.Default.decode(payload)
        require(Base64.Default.encode(bytes) == payload && 0.toByte() !in bytes)
        bytes.decodeToString(throwOnInvalidSequence = true)
    }.getOrDefault("")
}

private fun isPinnedSubmoduleDaemon(url: String): Boolean {
    val host = submoduleDaemonHost(url) ?: return false
    if (host == "127.0.0.1" || host == "[::1]") return true
    // Git daemons do not authenticate peers. Limit this separate opt-in to
    // canonical private IPv4 endpoints with an independently pinned branch/OID.
    if (getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES") == null) return false
    val grants = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_PRIVATE_GIT_REMOTE_URLS") ?: return false
    if (grants.length !in 1..8192) return false
    val endpoints = grants.removeSuffix("\n").split('\n')
    return endpoints.size in 1..SUBMODULE_PREFLIGHT_LIMIT && endpoints.toSet().size == endpoints.size &&
        url in endpoints && endpoints.all(::privateSubmoduleDaemon)
}

private data class HttpsProxyCredentials(val user: String?, val helper: String?, val method: String?)

private data class SubmoduleHttpsRoute(
    val helper: String?, val proxy: String?, val caFile: String?, val proxyCaFile: String?,
    val proxyCredentials: HttpsProxyCredentials?,
)

private fun pinnedSubmoduleHttpsOptions(url: String): List<String>? {
    if (getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY") != null) return null
    val grants = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_HTTPS_REMOTE_URLS")
    if (grants == null) {
        return if (allowedNetworkRemote("GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL", httpsUrl) == url) httpsOptions(url) else null
    }
    // Assign each helper, proxy and explicit trust file to its exact origin.
    // Reject ambient proxy credentials and trust configuration.
    if (grants.length !in 1..8192 || getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES") == null ||
        getenv("GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL") != null || getenv("GODOT_KOTLIN_VCS_HTTPS_HELPER") != null ||
        listOf("USER", "HELPER", "AUTH_METHOD", "CA_FILE").any { getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY_$it") != null }) return null
    val rows = grants.removeSuffix("\n").split('\n')
    if (rows.size !in 1..SUBMODULE_PREFLIGHT_LIMIT) return null
    val sharedCa = getenv("GODOT_KOTLIN_VCS_HTTPS_CA_FILE")?.toKString()
    val endpoints = mutableMapOf<String, SubmoduleHttpsRoute>()
    for (row in rows) {
        val fields = row.split('\t')
        if (fields.size !in 1..8) return null
        val endpoint = fields[0]
        if (validateNetworkRemote(endpoint, httpsUrl) != endpoint || endpoints.containsKey(endpoint)) return null
        val helper = fields.getOrNull(1)?.takeUnless { it.isEmpty() && fields.size >= 3 }
        if (helper != null && !validHttpsHelper(helper)) return null
        val proxy = fields.getOrNull(2)?.takeUnless { it.isEmpty() && fields.size >= 4 }
        val proxyCaFile = fields.getOrNull(4)?.takeUnless { it.isEmpty() && fields.size >= 6 }
        val tlsProxy = proxy?.let(httpsTlsProxy::matchEntire)
        val loopbackProxy = proxy?.let(httpsLoopbackProxy::matchEntire)
        val socket = proxy?.let(httpsUnixSocksProxy::matchEntire)?.groupValues?.get(1)
        if ((tlsProxy != null) != (proxyCaFile != null)) return null
        if (proxyCaFile != null && !validHttpsCaPath(proxyCaFile)) return null
        if (socket != null) {
            if (!trustedSocksSocket(socket)) return null
        } else if (proxy != null) {
            val networkProxy = tlsProxy ?: loopbackProxy ?: return null
            val port = networkProxy.groups["port"]?.value?.toIntOrNull() ?: return null
            if (port !in 1..65535) return null
        }
        if (tlsProxy != null) {
            val host = tlsProxy.groups["host"]?.value ?: return null
            if (host != "127.0.0.1" && host != "[::1]") return null
            val origin = endpoint.removePrefix("https://").substringBefore('/')
            val originPort = when {
                origin == host -> 443
                origin.startsWith("$host:") -> origin.removePrefix("$host:").toIntOrNull()
                else -> null
            }
            if (originPort == tlsProxy.groups["port"]?.value?.toIntOrNull()) return null
        }
        val caFile = fields.getOrNull(3)?.takeUnless { it.isEmpty() && fields.size >= 5 }
        if (caFile != null && (sharedCa != null || !validHttpsCaPath(caFile))) return null
        val proxyCredentials = fields.getOrNull(5)?.let { user ->
            val localSocks = socket != null || loopbackProxy?.groups?.get("socks") != null
            if ((tlsProxy == null && !localSocks) || !gitSshUser.matches(user)) return null
            val proxyHelper = fields.getOrNull(6)?.takeIf(::validHttpsHelper) ?: return null
            val method = fields.getOrNull(7)
            if (method != null && (tlsProxy == null || (method != "basic" && method != "digest"))) return null
            HttpsProxyCredentials(user, proxyHelper, method)
        }
        endpoints[endpoint] = SubmoduleHttpsRoute(helper, proxy, caFile, proxyCaFile, proxyCredentials)
    }
    val route = endpoints[url] ?: return null
    return httpsOptions(url, credentialHelper = route.helper, proxy = route.proxy,
        caFile = route.caFile ?: sharedCa, proxyCaFile = route.proxyCaFile, proxyCredentials = route.proxyCredentials)
}

private fun pinnedSubmoduleSshOptions(url: String): List<String>? {
    val grants = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_SSH_REMOTE_URLS") ?: return null
    // Do not let the linked-worktree SSH profile supply credentials to a group.
    if (grants.length !in 1..8192 || getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES") == null ||
        listOf("REMOTE_URL", "KNOWN_HOSTS", "IDENTITY").any { getenv("GODOT_KOTLIN_VCS_SSH_$it") != null }) return null
    val rows = grants.removeSuffix("\n").split('\n')
    if (rows.size !in 1..SUBMODULE_PREFLIGHT_LIMIT) return null
    val endpoints = mutableMapOf<String, List<String>>()
    for (row in rows) {
        val (endpoint, knownHosts, identity) = row.split('\t').takeIf { it.size == 3 } ?: return null
        if (validateNetworkRemote(endpoint, sshUrl) != endpoint || endpoints.containsKey(endpoint)) return null
        endpoints[endpoint] = sshOptions(knownHosts, identity) ?: return null
    }
    return endpoints[url]
}

private fun pinnedSubmoduleNetworkRoute(url: String): Pair<String, List<String>>? = when {
    isPinnedSubmoduleDaemon(url) -> "git" to emptyList()
    url.startsWith("https://") -> pinnedSubmoduleHttpsOptions(url)?.let { "https" to it }
    url.startsWith("ssh://") -> pinnedSubmoduleSshOptions(url)?.let { "ssh" to it }
    else -> null
}

private fun submoduleNetworkSourceBranch(sources: String, url: String, indexed: String): String? {
    if (sources.length !in 1..8192 || getenv("GODOT_KOTLIN_VCS_GIT_REMOTE_URL") != null ||
        getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_TARGETS") != null ||
        getenv("GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT") != null ||
        getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH") != null) return null
    val rows = sources.removeSuffix("\n").split('\n')
    if (rows.size !in 1..SUBMODULE_PREFLIGHT_LIMIT) return null
    val branches = mutableMapOf<Pair<String, String>, String>()
    val advertised = mutableSetOf<Pair<String, String>>()
    for (row in rows) {
        val (endpoint, branch, oid) = row.split('\t').takeIf { it.size == 3 } ?: return null
        if (pinnedSubmoduleNetworkRoute(endpoint) == null || !remoteName.matches(branch) ||
            !objectIdPattern.matches(oid) || oid.all { it == '0' } ||
            !advertised.add(endpoint to branch) || branches.put(endpoint to oid, branch) != null) return null
    }
    return branches[url to indexed]
}

/** Each distinct missing target can carry its own exact advertised branch pin. */
private fun submoduleNetworkBranch(url: String, indexed: String): String? {
    val sources = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES")
    if (sources != null) return submoduleNetworkSourceBranch(sources, url, indexed)
    if (allowedNetworkRemote("GODOT_KOTLIN_VCS_GIT_REMOTE_URL", daemonUrl) != url) return null
    val table = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_TARGETS")
    if (table == null) {
        if (linkedGitDaemonCommit(url, indexed.length) != indexed) return null
        return getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH")?.toKString()
    }
    if (table.length !in 1..4096 ||
        getenv("GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT") != null ||
        getenv("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH") != null) return null
    val rows = table.removeSuffix("\n").split('\n')
    if (rows.size !in 1..SUBMODULE_PREFLIGHT_LIMIT) return null
    val branches = mutableMapOf<String, String>()
    val names = mutableSetOf<String>()
    for (row in rows) {
        val (branch, oid) = row.split('\t').takeIf { it.size == 2 } ?: return null
        if (!remoteName.matches(branch) || oid.length != indexed.length || !objectIdPattern.matches(oid) ||
            oid.all { it == '0' } || !names.add(branch) || branches.put(oid, branch) != null) return null
    }
    return branches[indexed]
}

private fun preflightPinnedSubmoduleNetwork(
    target: SubmoduleUpdateTarget, checkout: String, admin: String, current: String,
): Boolean = memScoped {
    // Preserve the exact configured URL across the engine text pipe. Reject duplicate values.
    fun configuredUrl(): String? = runGitResult(target.parent, "config", "--local", "--get-all",
        "submodule.${target.name}.url", gitDirectory = target.parentAdmin, outputFormat = GitOutput.UTF8)
        ?.takeIf { it.code == 0L }?.output?.takeIf { it.endsWith('\n') && it.count { c -> c == '\n' } == 1 }
        ?.dropLast(1)
    fun refused(stage: String): Boolean {
        if (getenv("GODOT_KOTLIN_VCS_TRACE_PREFLIGHT")?.toKString() == "1")
            report("KotlinGitStatus submodule preflight stage=$stage ok=false")
        return false
    }
    val url = configuredUrl() ?: return refused("configuration")
    val (protocol, security) = pinnedSubmoduleNetworkRoute(url) ?: run {
        val listed = transportGrant("GODOT_KOTLIN_VCS_SUBMODULE_HTTPS_REMOTE_URLS")
            ?.lineSequence()?.any { it.substringBefore('\t') == url } == true
        return refused(if (listed) "route-options" else "route-unlisted")
    }
    val pinned = target.indexed
    val branch = submoduleNetworkBranch(url, pinned) ?: return refused("pin")
    if (!validBranch(checkout, branch, admin)) return refused("branch-format")

    val temp = getenv("TMPDIR")?.toKString()?.takeIf { it.startsWith('/') } ?: "/tmp"
    val canonicalTemp = realpath(temp, allocArray<ByteVar>(PATH_MAX))?.toKString() ?: return false
    val scratch = mkdtemp("$canonicalTemp/kotlin-submodule-probe-XXXXXX".cstr.getPointer(this))?.toKString() ?: return false
    var removed = false
    val transport = GitTransport(url, branch, current, "", protocol,
        security + listOf("-c", "fetch.writeCommitGraph=false", "-c", "fetch.fsckObjects=true", "-c", "transfer.fsckObjects=true", "-c", "fetch.unpackLimit=1"), pinned)
    val format = if (pinned.length == 40) "sha1" else "sha256"
    // Keep the empty work tree separate from Git's private object store. Never
    // check out the incoming tree or let a work-tree path alias the Git directory.
    val adminDir = "$scratch/.git"
    val trace = getenv("GODOT_KOTLIN_VCS_TRACE_PREFLIGHT")?.toKString() == "1"
    fun stage(name: String, ok: Boolean): Boolean {
        if (trace) report("KotlinGitStatus submodule preflight stage=$name ok=$ok")
        return ok
    }
    val ready = try {
        stage("init", runGit(scratch, "init", "--template=", "--object-format=$format", pinRepository = false) != null) &&
            stage("branch", exactRemoteBranch(scratch, transport, adminDir) == pinned) &&
            stage("fetch", importRemoteCommit(scratch, transport, pinned, adminDir)) &&
            stage("advance", localSubmoduleAdvanceReady(scratch, adminDir, current, pinned)) &&
            stage("objects", runGit(scratch, "rev-list", "--objects", "--quiet", "--missing=error",
                "$pinned^{tree}", gitDirectory = adminDir) != null) && stage("url", configuredUrl() == url)
    } finally {
        removed = stage("cleanup", removeSubmoduleProbeDirectory(scratch))
    }
    ready && removed
}

private fun submoduleTargetAvailable(
    target: SubmoduleUpdateTarget, checkout: String, admin: String, current: String, includeAuthorizedBare: Boolean,
): Boolean {
    val indexed = target.indexed
    return when (runGit(checkout, "cat-file", "-t", indexed, gitDirectory = admin)?.trim()) {
        "commit" -> (current == indexed || localSubmoduleAdvanceReady(checkout, admin, current, indexed)) &&
            runGit(checkout, "rev-list", "--objects", "--quiet", "--missing=error",
                "$indexed^{tree}", gitDirectory = admin) != null
        null -> {
            if (!includeAuthorizedBare) return false
            val remote = authorizedSubmoduleSource(target.parent, checkout, admin, target.name, target.parentAdmin)
                ?: return preflightPinnedSubmoduleNetwork(target, checkout, admin, current)
            listOf("shallow", "commondir", "objects/info/alternates", "objects/info/http-alternates")
                .all { missingGitPath("$remote/$it") } &&
                runGit(remote, "config", "--list", "--name-only", gitDirectory = remote)
                    ?.lineSequence()?.none { it == "uploadpack.hiderefs" || it == "transfer.hiderefs" } == true &&
                runGit(remote, "for-each-ref", "--format=%(objectname) %(symref)", "refs/heads", gitDirectory = remote)
                    ?.lineSequence()?.any { it == "$indexed " } == true &&
                runGit(remote, "cat-file", "-t", indexed, gitDirectory = remote)?.trim() == "commit" &&
                localSubmoduleAdvanceReady(remote, remote, current, indexed) &&
                runGit(remote, "rev-list", "--objects", "--quiet", "--missing=error",
                    indexed, gitDirectory = remote) != null
        }
        else -> false
    }
}

/** Read-only proof for an explicit group of already checked-out leaves using read-only object checks. */
private fun preflightLocalSubmoduleUpdates(
    instance: GDExtensionClassInstancePtr?, value: GDExtensionConstVariantPtr?, includeAuthorizedBare: Boolean,
    verifyAncestor: ((String, String) -> Boolean)? = null,
    capture: ((String, SubmoduleUpdateTarget, String, String, String) -> Boolean)? = null,
): Boolean {
    var count = 0
    val paths = walkIndexedWith(value) { item ->
        if (++count > SUBMODULE_PREFLIGHT_LIMIT) null else strictGitString(item)?.takeIf {
            it.length <= 1024 && it.count { char -> char == '/' } <= 32 && isProjectPath(it)
        }
    } ?: return false
    if (paths.isEmpty() || paths.toSet().size != paths.size ||
        paths.any { path -> paths.any { other -> other.startsWith("$path/") } }) return false
    val project = editorProject(instance) ?: return false
    return gitWrite(project, "preflight local submodule updates") { root ->
        if (getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != root ||
            !editorAllowsWorktreeRewrite() ||
            listOf("index.lock", "HEAD.lock", "config.lock").any { !missingGitPath("$root/.git/$it") }) return@gitWrite false
        val checkouts = mutableSetOf<String>()
        val admins = mutableSetOf<String>()
        val trace = getenv("GODOT_KOTLIN_VCS_TRACE_PREFLIGHT")?.toKString() == "1"
        paths.withIndex().all { (index, path) ->
            fun refused(stage: String): Boolean {
                if (trace) report("KotlinGitStatus submodule index=$index refused=$stage")
                return false
            }
            val target = submoduleUpdateTarget(root, path, traverse = true, verifyAncestor = verifyAncestor)
                ?: return@all refused("target")
            val (parent, parentAdmin, relative, name) = target
            val checkout = "$parent/$relative"
            val admin = verifiedSubmoduleWorktreeAdmin(parent, relative, name, parentAdmin) ?: return@all refused("admin")
            val current = trustedSubmoduleHead(parent, relative, admin, parentAdmin) ?: return@all refused("head")
            when {
                !checkouts.add(checkout) || !admins.add(admin) -> refused("duplicate")
                listOf("index.lock", "HEAD.lock", "config.lock").any { !missingGitPath("$admin/$it") } -> refused("lock")
                runGit(checkout, "ls-files", "--stage", gitDirectory = admin)
                    ?.lineSequence()?.none { it.startsWith("160000 ") } != true -> refused("index")
                !cleanSubmoduleWorktree(checkout, admin, allowAttached = true) -> refused("worktree")
                !submoduleTargetAvailable(target, checkout, admin, current, includeAuthorizedBare) -> refused("availability")
                capture?.invoke(path, target, checkout, admin, current) == false -> refused("capture")
                else -> true
            }
        }
    }
}

private fun gitPreflightSubmoduleUpdatesCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    result: GDExtensionVariantPtr?, error: CPointer<GDExtensionCallError>?,
) = preflightSubmoduleUpdatesCall(instance, args, count, result, error, includeAuthorizedBare = false)

private fun gitPreflightAuthorizedSubmoduleUpdatesCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    result: GDExtensionVariantPtr?, error: CPointer<GDExtensionCallError>?,
) = preflightSubmoduleUpdatesCall(instance, args, count, result, error, includeAuthorizedBare = true)

private fun gitPreflightSubmoduleUpdatesPtrCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?,
) = preflightSubmoduleUpdatesPtrCall(instance, args, result, includeAuthorizedBare = false)

private fun gitPreflightAuthorizedSubmoduleUpdatesPtrCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?,
) = preflightSubmoduleUpdatesPtrCall(instance, args, result, includeAuthorizedBare = true)

private fun submodulePathsArgument(
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    error: CPointer<GDExtensionCallError>?,
): GDExtensionConstVariantPtr? {
    val value = if (count == 1L) args?.get(0) else null
    if (count != 1L || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) {
        error?.pointed?.apply {
            this.error = when {
                count < 1L -> GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS
                count > 1L -> GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
                else -> GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            }
            argument = 0
            expected = GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toInt()
        }
        return null
    }
    return value
}

private fun preflightSubmoduleUpdatesCall(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
    includeAuthorizedBare: Boolean,
) {
    val value = submodulePathsArgument(args, count, error) ?: return
    variantWriteBool(result, preflightLocalSubmoduleUpdates(instance, value, includeAuthorizedBare))
}

private fun preflightSubmoduleUpdatesPtrCall(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
    includeAuthorizedBare: Boolean,
) {
    val value = args?.get(0) ?: return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) ?: return
    memScoped {
        val slot = VariantSlot.uninitialized(this)
        toVariant.invoke(slot.pointer, value)
        try {
            writeBoolSlot(result, preflightLocalSubmoduleUpdates(instance, slot.pointer, includeAuthorizedBare))
        } finally {
            slot.destroy()
        }
    }
}

private data class SubmodulePlanRepository(
    val checkout: String,
    val administration: String,
    val checkoutIdentity: String,
    val administrationIdentity: String,
    val commit: String,
    val snapshots: Map<String, String>,
) {
    fun dictionary(): CValue = CValue.Entries(
        listOf("checkout" to CValue.Text(checkout), "administration" to CValue.Text(administration),
            "checkout_identity" to CValue.Text(checkoutIdentity), "administration_identity" to CValue.Text(administrationIdentity),
            "commit" to CValue.Text(commit), "metadata" to CValue.Entries(snapshots.map { (name, digest) -> name to CValue.Text(digest) }))
    )
}

private fun submodulePlanDirectoryIdentity(path: String): String? = memScoped {
    val info = alloc<stat>()
    if (!isCanonical(path) || lstat(path, info.ptr) != 0 || (info.st_mode.toInt() and S_IFMT) != S_IFDIR) return null
    "${info.st_dev}:${info.st_ino}"
}

private fun submodulePlanRepository(checkout: String, admin: String): SubmodulePlanRepository? {
    val checkoutIdentity = submodulePlanDirectoryIdentity(checkout) ?: return null
    val adminIdentity = submodulePlanDirectoryIdentity(admin) ?: return null
    val commit = runGit(checkout, "rev-parse", "--verify", "HEAD^{commit}", gitDirectory = admin)
        ?.trim()?.takeIf(gitOid::matches) ?: return null
    val snapshots = mutableMapOf<String, String>()
    for (name in listOf("HEAD", "index", "config")) {
        val file = "$admin/$name"
        val ordinary = memScoped {
            val info = alloc<stat>()
            isCanonical(file) && lstat(file, info.ptr) == 0 && (info.st_mode.toInt() and S_IFMT) == S_IFREG &&
                info.st_size in 1..16_777_216
        }
        if (!ordinary) return null
        val digest = FileAccess.getSha256(file)
        if (digest.length != 64) return null
        snapshots[name] = digest
    }
    return SubmodulePlanRepository(checkout, admin, checkoutIdentity, adminIdentity, commit, snapshots)
}

/** Only captures a checkable plan. The report grants no authority to update a checkout. */
private fun inspectLocalSubmoduleUpdatePlan(
    instance: GDExtensionClassInstancePtr?, value: GDExtensionConstVariantPtr?,
): List<Pair<String, CValue>> {
    val refused = listOf("ok" to CValue.Flag(false))
    val root = editorProject(instance) ?: return refused
    val repositories = mutableMapOf<Pair<String, String>, SubmodulePlanRepository>()
    fun repository(checkout: String, admin: String): SubmodulePlanRepository? {
        val key = checkout to admin
        val captured = repositories[key] ?: submodulePlanRepository(checkout, admin) ?: return null
        repositories[key] = captured
        return captured
    }
    val rows = mutableListOf<CValue>()
    val ready = preflightLocalSubmoduleUpdates(instance, value, includeAuthorizedBare = false,
        verifyAncestor = { checkout, admin -> repository(checkout, admin) != null },
    ) { path, target, checkout, admin, current ->
        val leaf = repository(checkout, admin) ?: return@preflightLocalSubmoduleUpdates false
        if (leaf.commit != current) return@preflightLocalSubmoduleUpdates false
        val parent = repository(target.parent, target.parentAdmin) ?: return@preflightLocalSubmoduleUpdates false
        rows.add(CValue.Entries(listOf(
            "path" to CValue.Text(path), "current" to CValue.Text(current), "target" to CValue.Text(target.indexed),
            "checked_out" to CValue.Flag(current == target.indexed),
            "checkout" to leaf.dictionary(), "parent" to parent.dictionary(),
        )))
    }
    if (!ready || repositories.values.any { snapshot ->
            submodulePlanRepository(snapshot.checkout, snapshot.administration) != snapshot
        }) return refused
    val rootState = repositories[root to "$root/.git"] ?: return refused
    return listOf("ok" to CValue.Flag(true), "root" to rootState.dictionary(), "entries" to CValue.Items(rows),
        "repositories" to CValue.Items(repositories.values.map { it.dictionary() }))
}

private fun gitInspectLocalSubmoduleUpdatePlanCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    result: GDExtensionVariantPtr?, error: CPointer<GDExtensionCallError>?,
) {
    if (result == null) return
    val value = submodulePathsArgument(args, count, error) ?: return
    val copy = Gd.variantNewCopy ?: return
    memScoped {
        val dictionary = CValue.Entries(inspectLocalSubmoduleUpdatePlan(instance, value)).build(this) ?: return
        try {
            copy.invoke(result, dictionary.pointer)
        } finally {
            dictionary.destroy()
        }
    }
}

private fun gitInspectLocalSubmoduleUpdatePlanPtrCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?,
) {
    if (result == null) return
    val value = args?.get(0) ?: return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) ?: return
    memScoped {
        val slot = VariantSlot.uninitialized(this)
        toVariant.invoke(slot.pointer, value)
        try {
            fillDictionary(result, inspectLocalSubmoduleUpdatePlan(instance, slot.pointer))
        } finally {
            slot.destroy()
        }
    }
}

private data class PlannedSubmoduleStep(
    val path: String,
    val current: String,
    val target: String,
    val rootCommit: String,
    val parentIndex: String,
    val checkoutIdentity: String,
    val administrationIdentity: String,
    val leafMetadata: Map<String, String>,
) {
    fun matches(root: String, update: SubmoduleUpdateTarget, checkout: String, admin: String, actual: String): Boolean {
        if (actual != current || update.indexed != target ||
            runGit(root, "rev-parse", "--verify", "HEAD^{commit}")?.trim() != rootCommit ||
            listOf("$root/.git", update.parentAdmin, admin).any { directory ->
                listOf("index.lock", "HEAD.lock", "config.lock").any { !missingGitPath("$directory/$it") }
            }) return false
        val leaf = submodulePlanRepository(checkout, admin) ?: return false
        val parent = submodulePlanRepository(update.parent, update.parentAdmin) ?: return false
        return leaf.commit == current && leaf.checkoutIdentity == checkoutIdentity &&
            leaf.administrationIdentity == administrationIdentity && leaf.snapshots == leafMetadata &&
            parent.snapshots["index"] == parentIndex
    }
}

private fun readPlannedSubmoduleStep(value: GDExtensionConstVariantPtr?): PlannedSubmoduleStep? {
    var count = 0
    val fields = walkIndexedWith(value) { item -> if (++count <= 10) strictGitString(item) else null } ?: return null
    if (fields.size != 10 || !isProjectPath(fields[0]) || fields[0].length > 1024 ||
        fields[0].count { it == '/' } > 32 || fields[1] == fields[2] ||
        !fields.subList(1, 4).all(gitOid::matches)) return null
    val digest = Regex("[0-9a-f]{64}")
    if (!listOf(4, 7, 8, 9).all { digest.matches(fields[it]) }) return null
    val identity = Regex("-?[0-9]{1,20}:[0-9]{1,20}")
    if (!identity.matches(fields[5]) || !identity.matches(fields[6])) return null
    return PlannedSubmoduleStep(
        fields[0], fields[1], fields[2], fields[3], fields[4], fields[5], fields[6],
        mapOf("HEAD" to fields[7], "index" to fields[8], "config" to fields[9]),
    )
}

private fun applyPlannedLocalSubmoduleStep(
    instance: GDExtensionClassInstancePtr?, value: GDExtensionConstVariantPtr?,
): Boolean {
    val step = readPlannedSubmoduleStep(value) ?: return false
    return updateLocalSubmodule(instance, step.path, detachAttached = true, plan = step)
}

private fun gitApplyPlannedLocalSubmoduleStepCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    result: GDExtensionVariantPtr?, error: CPointer<GDExtensionCallError>?,
) {
    val value = submodulePathsArgument(args, count, error) ?: return
    variantWriteBool(result, applyPlannedLocalSubmoduleStep(instance, value))
}

private fun gitApplyPlannedLocalSubmoduleStepPtrCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?,
) {
    val value = args?.get(0) ?: return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) ?: return
    memScoped {
        val slot = VariantSlot.uninitialized(this)
        toVariant.invoke(slot.pointer, value)
        try {
            writeBoolSlot(result, applyPlannedLocalSubmoduleStep(instance, slot.pointer))
        } finally {
            slot.destroy()
        }
    }
}

private fun submoduleHeadDigest(text: String): String? = memScoped {
    val call = Gd.variantCall ?: return null
    val input = CValue.Text(text).build(this) ?: return null
    val result = VariantSlot.uninitialized(this)
    val error = alloc<GDExtensionCallError>()
    try {
        call.invoke(input.pointer, cachedStringName("sha256_text").address, null, 0, result.pointer, error.ptr)
        result.markConstructed()
        return if (error.error == GDEXTENSION_CALL_OK) variantText(result.pointer) else null
    } finally {
        result.destroy()
        input.destroy()
    }
}

private fun originalSubmoduleSwitch(checkout: String, admin: String, step: PlannedSubmoduleStep): List<String>? {
    val reflog = readCanonicalLocalText("$admin/logs/HEAD", 1_048_576) ?: return null
    if (!reflog.endsWith('\n')) return null
    val last = reflog.dropLast(1).substringAfterLast('\n')
    if (!last.startsWith("${step.current} ${step.target} ")) return null
    val message = last.substringAfter('\t', "")
    val prefix = "checkout: moving from "
    val suffix = " to ${step.target}"
    if (!message.startsWith(prefix) || !message.endsWith(suffix)) return null
    val previous = message.removePrefix(prefix).removeSuffix(suffix)
    if (previous == step.current && submoduleHeadDigest("${step.current}\n") == step.leafMetadata["HEAD"])
        return listOf("--detach", step.current)
    if (!validBranch(checkout, previous, admin)) return null
    val ref = "refs/heads/$previous"
    if (submoduleHeadDigest("ref: $ref\n") != step.leafMetadata["HEAD"] ||
        runGitResult(checkout, "symbolic-ref", "--quiet", "--no-recurse", ref, gitDirectory = admin)?.code != 1L ||
        runGit(checkout, "rev-parse", "--verify", "$ref^{commit}", gitDirectory = admin)?.trim() != step.current) return null
    return listOf("--no-guess", previous)
}

private fun rollbackRecordedLocalSubmoduleStep(
    instance: GDExtensionClassInstancePtr?, value: GDExtensionConstVariantPtr?,
): Boolean {
    val step = readPlannedSubmoduleStep(value) ?: return false
    val root = editorProject(instance) ?: return false
    val restored = gitWrite(root, "rollback recorded submodule step") {
        if (getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != root || !editorAllowsWorktreeRewrite())
            return@gitWrite false
        val target = submoduleUpdateTarget(root, step.path, traverse = true) ?: return@gitWrite false
        val (parent, parentAdmin, relative, name, indexed) = target
        if (indexed != step.target) return@gitWrite false
        val checkout = "$parent/$relative"
        val admin = verifiedSubmoduleWorktreeAdmin(parent, relative, name, parentAdmin) ?: return@gitWrite false
        val leaf = submodulePlanRepository(checkout, admin) ?: return@gitWrite false
        val targetDigest = submoduleHeadDigest("${step.target}\n") ?: return@gitWrite false
        if (leaf.commit != step.target || leaf.checkoutIdentity != step.checkoutIdentity ||
            leaf.administrationIdentity != step.administrationIdentity || leaf.snapshots["HEAD"] != targetDigest ||
            leaf.snapshots["config"] != step.leafMetadata["config"]) return@gitWrite false
        val destination = originalSubmoduleSwitch(checkout, admin, step) ?: return@gitWrite false
        fun stillReady(): Boolean =
            runGit(root, "rev-parse", "--verify", "HEAD^{commit}")?.trim() == step.rootCommit &&
            listOf("$root/.git", parentAdmin, admin).all { directory ->
                listOf("index.lock", "HEAD.lock", "config.lock").all { missingGitPath("$directory/$it") }
            } && submoduleUpdateTarget(root, step.path, traverse = true) == target &&
            verifiedSubmoduleWorktreeAdmin(parent, relative, name, parentAdmin) == admin &&
            submodulePlanRepository(parent, parentAdmin)?.snapshots?.get("index") == step.parentIndex &&
            submodulePlanRepository(checkout, admin) == leaf && cleanSubmoduleWorktree(checkout, admin) &&
            originalSubmoduleSwitch(checkout, admin, step) == destination && editorAllowsWorktreeRewrite()
        if (!stillReady() || !localSubmoduleAdvanceReady(checkout, admin, step.current, step.target) ||
            !worktreeChangesAllowed(checkout, step.target, step.current, admin) || !uniqueCheckoutPaths(checkout, step.current, admin) ||
            runGit(checkout, "rev-list", "--objects", "--quiet", "--missing=error",
                "${step.current}^{tree}", gitDirectory = admin) == null || !stillReady()) return@gitWrite false
        runGit(checkout, "switch", "--no-recurse-submodules", "--no-overwrite-ignore",
            *destination.toTypedArray(), gitDirectory = admin) != null &&
            trustedSubmoduleHead(parent, relative, admin, parentAdmin) == step.current &&
            FileAccess.getSha256("$admin/HEAD") == step.leafMetadata["HEAD"]
    }
    if (restored) EditorInterface.getResourceFilesystem()?.scan()
    return restored
}

private fun gitRollbackRecordedLocalSubmoduleStepCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?, count: GDExtensionInt,
    result: GDExtensionVariantPtr?, error: CPointer<GDExtensionCallError>?,
) {
    val value = submodulePathsArgument(args, count, error) ?: return
    variantWriteBool(result, rollbackRecordedLocalSubmoduleStep(instance, value))
}

private fun gitRollbackRecordedLocalSubmoduleStepPtrCall(
    methodUserdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?,
) {
    val value = args?.get(0) ?: return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) ?: return
    memScoped {
        val slot = VariantSlot.uninitialized(this)
        toVariant.invoke(slot.pointer, value)
        try {
            writeBoolSlot(result, rollbackRecordedLocalSubmoduleStep(instance, slot.pointer))
        } finally {
            slot.destroy()
        }
    }
}

/** Update a clean child to its indexed descendant. The explicit attached entry keeps the local branch. */
private fun updateLocalSubmodule(
    instance: GDExtensionClassInstancePtr?, path: String?, detachAttached: Boolean = false,
    plan: PlannedSubmoduleStep? = null,
): Boolean {
    val project = editorProject(instance) ?: return false
    if (path == null || !isProjectPath(path)) return false
    val completed = gitWrite(project, "update local submodule") {
        if (getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != it ||
            !editorAllowsWorktreeRewrite()) return@gitWrite false
        val target = submoduleUpdateTarget(it, path, traverse = detachAttached) ?: return@gitWrite false
        val (parent, parentAdmin, relative, name, indexed) = target
        val checkout = "$parent/$relative"
        val marker = "$checkout/.git"
        val embedded = DirAccess.dirExistsAbsolute(marker)
        val admin = if (embedded) marker else submoduleAdminPath(parent, name, parentAdmin) ?: return@gitWrite false
        fun verifiedHead(): String? = if (embedded) trustedEmbeddedSubmoduleHead(parent, relative, name, parentAdmin)
            else trustedSubmoduleHead(parent, relative, admin, parentAdmin)
        fun headReference() = runGitResult(checkout, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", gitDirectory = admin)
        val originalHead = if (detachAttached) {
            if (verifiedSubmoduleWorktreeAdmin(parent, relative, name, parentAdmin) != admin) return@gitWrite false
            headReference() ?: return@gitWrite false
        } else null
        val current = verifiedHead() ?: return@gitWrite false
        fun expectedStepMatches(): Boolean = plan == null || plan.matches(it, target, checkout, admin, current)
        if (!expectedStepMatches() || !cleanSubmoduleWorktree(checkout, admin, allowAttached = detachAttached))
            return@gitWrite false
        if (current == indexed) return@gitWrite true
        fun checkoutStillMatches(): Boolean =
            editorAllowsWorktreeRewrite() && submoduleUpdateTarget(it, path, detachAttached) == target &&
                (!detachAttached || (verifiedSubmoduleWorktreeAdmin(parent, relative, name, parentAdmin) == admin &&
                    headReference() == originalHead)) &&
                verifiedHead() == current && cleanSubmoduleWorktree(checkout, admin, allowAttached = detachAttached) &&
                expectedStepMatches()

        val indexedType = runGit(checkout, "cat-file", "-t", indexed, gitDirectory = admin)?.trim()
        if (indexedType == null) {
            if (plan != null || !fetchLocalSubmoduleRevision(parent, checkout, admin, name, current, indexed, parentAdmin) ||
                !checkoutStillMatches()) return@gitWrite false
        } else if (indexedType != "commit") return@gitWrite false
        if (!localSubmoduleAdvanceReady(checkout, admin, current, indexed)) return@gitWrite false
        if (detachAttached && !checkoutStillMatches()) return@gitWrite false
        runGit(checkout, "switch", "--detach", "--no-recurse-submodules", "--no-overwrite-ignore",
            indexed, gitDirectory = admin) != null && verifiedHead() == indexed
    }
    if (completed) EditorInterface.getResourceFilesystem()?.scan()
    return completed
}

private fun gitUpdateLocalSubmoduleCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val path = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, updateLocalSubmodule(instance, path))
}

private fun gitUpdateLocalSubmodulePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, updateLocalSubmodule(instance, stringFromSlot(args?.get(0))))
}

private fun gitUpdateAttachedLocalSubmoduleCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val path = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, updateLocalSubmodule(instance, path, detachAttached = true))
}

private fun gitUpdateAttachedLocalSubmodulePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, updateLocalSubmodule(instance, stringFromSlot(args?.get(0)), detachAttached = true))
}

/** The retained revision must still be reachable from a direct local branch or tag. */
private fun localRefRetainsSubmoduleHead(checkout: String, admin: String, current: String): Boolean {
    val refs = runGit(checkout, "for-each-ref", "--contains=$current", "--count=16",
        "--format=%(refname)%09%(symref)", "refs/heads", "refs/tags", gitDirectory = admin) ?: return false
    return refs.lineSequence().any { record -> record.endsWith('\t') }
}

/** Restore a clean detached child to an already-local ancestor without losing its previous revision. */
private fun restoreLocalSubmodule(instance: GDExtensionClassInstancePtr?, path: String?): Boolean {
    val project = editorProject(instance) ?: return false
    if (path == null || !isProjectPath(path)) return false
    val completed = gitWrite(project, "restore local submodule") {
        if (!hasDiscardGrant(it) || getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != it ||
            !editorAllowsWorktreeRewrite() || !hasTrackedSubmoduleDeclarations(it)) return@gitWrite false
        val indexed = indexedGitlink(it, path) ?: return@gitWrite false
        val name = trackedSubmoduleName(it, path) ?: return@gitWrite false
        val admin = verifiedSubmoduleWorktreeAdmin(it, path, name) ?: return@gitWrite false
        val checkout = "$it/$path"
        val unsafeAdminFiles = listOf("commondir", "worktrees", "objects/info/alternates", "objects/info/http-alternates",
            "index.lock", "HEAD.lock", "config.lock")
        fun childReady(): Boolean = listOf("HEAD", "index", "config", "objects").all { file -> isCanonical("$admin/$file") } &&
            unsafeAdminFiles.all { file -> missingGitPath("$admin/$file") } && cleanSubmoduleWorktree(checkout, admin)
        if (!childReady()) return@gitWrite false
        val current = trustedSubmoduleHead(it, path, admin) ?: return@gitWrite false
        if (current == indexed) return@gitWrite true
        if (runGit(checkout, "cat-file", "-t", indexed, gitDirectory = admin)?.trim() != "commit" ||
            runGit(checkout, "merge-base", "--is-ancestor", indexed, current, gitDirectory = admin) == null ||
            !worktreeChangesAllowed(checkout, current, indexed, admin) || !verifiedCachedTree(admin, indexed))
            return@gitWrite false
        // Match the declaration, index and child again after the tree/object checks. Git
        // switch then takes the index lock and refuses collisions with local files.
        if (!hasTrackedSubmoduleDeclarations(it) || indexedGitlink(it, path) != indexed ||
            trackedSubmoduleName(it, path) != name || verifiedSubmoduleWorktreeAdmin(it, path, name) != admin ||
            trustedSubmoduleHead(it, path, admin) != current || !childReady() ||
            !editorAllowsWorktreeRewrite() || !localRefRetainsSubmoduleHead(checkout, admin, current))
            return@gitWrite false
        runGit(checkout, "switch", "--detach", "--no-recurse-submodules", "--no-overwrite-ignore",
            indexed, gitDirectory = admin) != null && trustedSubmoduleHead(it, path, admin) == indexed
    }
    if (completed) EditorInterface.getResourceFilesystem()?.scan()
    return completed
}

private fun gitRestoreLocalSubmoduleCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val path = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, restoreLocalSubmodule(instance, path))
}

private fun gitRestoreLocalSubmodulePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, restoreLocalSubmodule(instance, stringFromSlot(args?.get(0))))
}

private fun publicWorktreePull(instance: GDExtensionClassInstancePtr?, remote: String?): Boolean {
    val project = editorProject(instance) ?: return false
    val updated = remote != null && gitWrite(project, "worktree pull") {
        pullBranch(it, remote, allowWorktree = true)
    }
    if (updated) EditorInterface.getResourceFilesystem()?.scan()
    return updated
}

private fun gitWorktreePullCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val remote = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, publicWorktreePull(instance, remote))
}

private fun gitWorktreePullPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, publicWorktreePull(instance, stringFromSlot(args?.get(0))))
}

private fun publicWorktreeMerge(instance: GDExtensionClassInstancePtr?, remote: String?): Boolean {
    val project = editorProject(instance) ?: return false
    val merged = remote != null && gitWrite(project, "worktree merge") {
        mergeDivergedBranch(it, remote)
    }
    if (merged) EditorInterface.getResourceFilesystem()?.scan()
    return merged
}

private fun gitWorktreeMergeCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val remote = worktreeMethodArgument(args, count, error) ?: return
    variantWriteBool(result, publicWorktreeMerge(instance, remote))
}

private fun gitWorktreeMergePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    writeBoolSlot(result, publicWorktreeMerge(instance, stringFromSlot(args?.get(0))))
}

/** Do not rewrite on-disk files while an editor buffer or a running scene still depends on them. */
private fun editorAllowsWorktreeRewrite(): Boolean =
    MainThread.isCurrent() &&
        !EditorInterface.isPlayingScene() &&
        EditorInterface.getUnsavedScenes().isEmpty() &&
        EditorInterface.getScriptEditor()?.getUnsavedFiles()?.isEmpty() == true

/** Checkout uses Git's normal non-forcing update and refuses shapes it cannot safely preflight. */
private fun maySwitchWorktree(
    project: String, head: String, target: String, branchCheckout: Boolean = false,
    gitDirectory: String = "$project/.git",
): Boolean {
    if (getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != project) {
        return checkoutPreflightRefused("worktree authorization is missing")
    }
    if (!editorAllowsWorktreeRewrite()) {
        return checkoutPreflightRefused("an editor buffer or running scene prevents switching")
    }
    if (listOf("HEAD.lock", "index.lock").any { FileAccess.fileExists("$gitDirectory/$it") }) {
        return checkoutPreflightRefused("Git already holds a checkout lock")
    }
    val configured = runGit(project, "config", "--list", "--name-only", gitDirectory = gitDirectory)
        ?: return checkoutPreflightRefused("cannot inspect Git configuration")
    // Even a sparse index with no existing skip-worktree entries can omit an incoming file.
    if (configured.lineSequence().any { it == "core.sparsecheckout" } &&
        runGit(project, "config", "--type=bool", "--get", "core.sparseCheckout", gitDirectory = gitDirectory)?.trim() != "false") {
        return checkoutPreflightRefused("sparse checkout is enabled")
    }
    val indexed = runGit(project, "ls-files", "-v", gitDirectory = gitDirectory) ?: return checkoutPreflightRefused("cannot inspect index flags")
    if (indexed.lineSequence().any { it.isNotEmpty() && it[0] != 'H' }) {
        return checkoutPreflightRefused("the index contains nonstandard entries")
    }
    val alignedGitlinks = mutableSetOf<String>()
    val acceptsGitlink: ((String, String, String) -> Boolean)? = if (branchCheckout) {
        val unchangedDeclarations by lazy {
            hasTrackedSubmoduleDeclarations(project) &&
                runGit(project, "rev-parse", "--verify", "$target:.gitmodules") ==
                runGit(project, "rev-parse", "--verify", ":0:.gitmodules")
        }
        val canRetarget: (String, String, String) -> Boolean = check@{ path, oldOid, targetOid ->
            if (!unchangedDeclarations || indexedGitlink(project, path) != oldOid) return@check false
            val name = trackedSubmoduleName(project, path) ?: return@check false
            if (freshSubmodulePath(project, path, name)) return@check true
            prealignedSubmoduleCheckout(project, path, name, targetOid) && alignedGitlinks.add(path)
        }
        canRetarget
    } else null
    if (!worktreeChangesAllowed(project, head, target, gitDirectory, acceptsGitlink = acceptsGitlink))
        return checkoutPreflightRefused("the branch changes a nonregular path")
    if (head != target && !uniqueCheckoutPaths(project, target, gitDirectory))
        return checkoutPreflightRefused("target tree aliases checkout paths or could not be read")
    if (branchCheckout && !checkoutStatusMatches(project, alignedGitlinks))
        return checkoutPreflightRefused("the worktree contains unrelated changes")
    // switch refreshes the index under its own lock before checking for untracked and ignored
    // collisions. read-tree -n uses stale index stat data and rejects unchanged touched files.
    return true
}

/**
 * The parent switch never updates the child, so an ordinary attached branch is also safe here.
 * The snapshot can become stale if a different process edits the child before the parent switch.
 */
private fun prealignedSubmoduleCheckout(project: String, path: String, name: String, targetOid: String): Boolean {
    val admin = verifiedSubmoduleWorktreeAdmin(project, path, name) ?: return false
    return trustedSubmoduleHead(project, path, admin) == targetOid &&
        cleanSubmoduleWorktree("$project/$path", admin, allowAttached = true)
}

private fun verifiedSubmoduleWorktreeAdmin(
    project: String, path: String, name: String, parentAdmin: String = "$project/.git",
): String? {
    val checkout = "$project/$path"
    val marker = "$checkout/.git"
    if (DirAccess.dirExistsAbsolute(marker)) {
        return marker.takeIf { trustedEmbeddedSubmoduleHead(project, path, name, parentAdmin) != null }
    }
    val managedAdmin = submoduleAdminPath(project, name, parentAdmin) ?: return null
    if (!isCanonical(marker) || trustedSubmoduleHead(project, path, managedAdmin, parentAdmin) == null) return null
    val gitdir = FileAccess.getFileAsString(marker).removeSuffix("\n")
    val relativeAdmin = relativeSubmodulePath(checkout, managedAdmin)
    if (gitdir != "gitdir: $relativeAdmin" && gitdir != "gitdir: $managedAdmin") return null
    val worktree = runGit(checkout, "config", "--get-all", "core.worktree", gitDirectory = managedAdmin)
        ?.removeSuffix("\n")
    val relativeCheckout = relativeSubmodulePath(managedAdmin, checkout)
    return managedAdmin.takeIf { worktree == relativeCheckout || worktree == checkout }
}

private fun relativeSubmodulePath(from: String, to: String): String {
    val source = from.split('/')
    val target = to.split('/')
    val shared = source.zip(target).takeWhile { (left, right) -> left == right }.size
    return "../".repeat(source.size - shared) + target.drop(shared).joinToString("/")
}

private fun checkoutStatusMatches(project: String, alignedGitlinks: Set<String>, gitDirectory: String = "$project/.git"): Boolean {
    val status = runGit(project, "status", "--porcelain=v1", "--untracked-files=no", "--ignore-submodules=none",
        gitDirectory = gitDirectory)
        ?: return false
    val changed = mutableSetOf<String>()
    for (row in status.lineSequence().filter { it.isNotEmpty() }) {
        if (!row.startsWith(" M ")) return false
        val path = decodeGitPath(row.substring(3)) ?: return false
        if (path !in alignedGitlinks || !changed.add(path)) return false
    }
    return changed == alignedGitlinks
}

private fun uniqueCheckoutPaths(project: String, target: String, gitDirectory: String): Boolean {
    // Include directories as well as leaves. Differently spelled directories
    // of the same folded name silently merge even if their files have distinct names.
    val paths = runGit(project, "ls-tree", "-r", "-t", "--full-tree", "--name-only", target, "--",
        gitDirectory = gitDirectory) ?: return false
    val seen = mutableSetOf<String>()
    for (row in paths.lineSequence().filter { it.isNotEmpty() }) {
        val path = decodeGitPath(row) ?: return false
        val spelling = gitCheckoutSpelling(path) ?: return false
        if (!seen.add(spelling)) return false
    }
    return true
}

private fun worktreeChangesAllowed(
    project: String, from: String, to: String, gitDirectory: String = "$project/.git",
    acceptsGitlink: ((String, String, String) -> Boolean)? = null,
): Boolean {
    val changes = runGit(project, "diff", "--raw", "--no-abbrev", "--no-ext-diff", "--no-textconv",
        "--no-renames", "--ignore-submodules=none", from, to, "--", gitDirectory = gitDirectory) ?: return false
    val regularModes = setOf("000000", "100644", "100755")
    return changes.lineSequence().filter { it.isNotEmpty() }.all { line ->
        val (header, path) = line.split('\t', limit = 2).takeIf { it.size == 2 } ?: return false
        val entry = header.split(' ')
        if (entry.size != 5 || !entry[0].startsWith(':')) return false
        val oldMode = entry[0].removePrefix(":")
        val newMode = entry[1]
        if (oldMode in regularModes && newMode in regularModes) return@all true
        // Only retarget the exact existing index entry. Additions, deletions and type
        // changes may create or remove worktree paths and stay outside this operation.
        acceptsGitlink != null && oldMode == "160000" && newMode == "160000" && entry[4] == "M" &&
            gitOid.matches(entry[2]) && gitOid.matches(entry[3]) &&
            decodeGitPath(path)?.takeIf(::isProjectPath)?.let { acceptsGitlink(it, entry[2], entry[3]) } == true
    }
}

private fun checkoutPreflightRefused(reason: String): Boolean {
    report("KotlinGitStatus checkout preflight refused: $reason")
    return false
}

private val remoteName = Regex("[A-Za-z0-9][A-Za-z0-9._-]{0,99}")

private fun requiresFileRemoteEncoding(character: Char): Boolean =
    (character != '\u0000' && character.isISOControl()) || character == '\u2028' || character == '\u2029' ||
        (character != ' ' && character.category == CharCategory.SPACE_SEPARATOR)

private fun allowedFileRemote(url: String, project: String? = null): String? {
    val path = transportGrant("GODOT_KOTLIN_VCS_FILE_REMOTE_ROOT") ?: return null
    if (!path.startsWith('/') ||
        path.any { !requiresFileRemoteEncoding(it) &&
            (it.isISOControl() || (it != ' ' && it.isWhitespace())) }) return null
    val canonicalUrl = fileRemoteUrl(path)
    val exactPath = path.none(::requiresFileRemoteEncoding) &&
        (url == path || (project != null && url == relativeFileRemotePath(project, path)))
    if (!exactPath && url != canonicalUrl) {
        // Control characters and non-ASCII spaces require the canonical byte spelling.
        if (path.any(::requiresFileRemoteEncoding)) return null
        val legacyUrl = buildString {
            append("file://")
            for (character in path) {
                when (character) {
                    ' ' -> append("%20")
                    '%' -> append("%25")
                    '#' -> append("%23")
                    '?' -> append("%3F")
                    else -> append(character)
                }
            }
        }
        if (url != legacyUrl && url != encodeFileRemoteBytes(legacyUrl)) return null
    }
    if (!isCanonical(path)) return null
    // Preserve line breaks inside the directory across the engine's text pipe.
    val location = runGitResult(path, "rev-parse", "--absolute-git-dir", "--is-bare-repository",
        pinRepository = false, outputFormat = GitOutput.UTF8)?.takeIf { it.code == 0L }?.output
    // Compare the entire answer, since the canonical directory itself may contain a line feed.
    return path.takeIf { location == "$path\ntrue\n" }
}

// Compare against the spelling derived from the granted real path, without following user-supplied
// path components. The base is always the authorized parent project, including submodule commands.
private fun relativeFileRemotePath(project: String, path: String): String {
    val source = project.removePrefix("/").split('/')
    val destination = path.removePrefix("/").split('/')
    val common = source.zip(destination).takeWhile { (left, right) -> left == right }.size
    val prefix = if (common == source.size) "./" else "../".repeat(source.size - common)
    return prefix + destination.drop(common).joinToString("/")
}

private fun fileRemoteUrl(path: String): String = "file://${encodeFileRemoteBytes(path, escapeAscii = true)}"

private fun encodeFileRemoteBytes(text: String, escapeAscii: Boolean = false): String = buildString {
    val hex = "0123456789ABCDEF"
    for (byte in text.encodeToByteArray()) {
        val value = byte.toInt() and 0xff
        val character = value.toChar()
        if (value < 0x80 && (!escapeAscii || character in 'a'..'z' || character in 'A'..'Z' ||
                character in '0'..'9' || character in "-._~/")) {
            append(character)
        } else {
            append('%').append(hex[value shr 4]).append(hex[value and 0xf])
        }
    }
}

internal actual fun canonicalLocalPath(path: String): String? =
    memScoped { realpath(path, allocArray<ByteVar>(PATH_MAX))?.toKString() }

private fun isCanonical(path: String): Boolean = canonicalLocalPath(path) == path

private const val gitHost = "[A-Za-z0-9][A-Za-z0-9.-]*"
private const val gitIpv6Host = "\\[[0-9A-Fa-f:.]{2,45}\\]"
private const val gitNetworkHost = "(?:$gitHost|$gitIpv6Host)"
private const val gitPortAndPath = "(?::[0-9]{1,5})?/[A-Za-z0-9._~/-]+"
private val scopedIpv6 = Regex("([fF][eE][89aAbB][0-9A-Fa-f]:[0-9A-Fa-f:]{1,39})%25([A-Za-z][A-Za-z0-9_.-]{0,14})")
private val gitScopedNetworkHost = "(?:$gitNetworkHost|\\[${scopedIpv6.pattern}\\])"
private val httpsUrl = Regex("https://$gitScopedNetworkHost$gitPortAndPath")
private const val gitUser = "[A-Za-z0-9_][A-Za-z0-9._-]*"
private val gitSshUser = Regex(gitUser)
private val sshUrl = Regex("ssh://$gitUser@$gitScopedNetworkHost$gitPortAndPath")
private val daemonUrl = Regex("git://$gitScopedNetworkHost$gitPortAndPath")
private val helperPath = Regex("/[A-Za-z0-9._/-]+")

private fun allowedNetworkRemote(variable: String, shape: Regex): String? =
    getenv(variable)?.toKString()?.let { validateNetworkRemote(it, shape) }

private fun validateNetworkRemote(url: String, shape: Regex): String? {
    if (!shape.matches(url)) return null
    val addressAndPath = url.substringAfter("://")
    val authority = addressAndPath.substringBefore('/').substringAfter('@')
    if (!validBracketedHost(authority)) return null
    return url.takeIf {
        addressAndPath.substringAfter('/').split('/').all { part ->
            part.isNotEmpty() && part != "." && part != ".."
        }
    }
}

private fun validBracketedHost(host: String): Boolean {
    if (!host.startsWith('[')) return true
    val literal = host.substring(1, host.indexOf(']'))
    val scoped = scopedIpv6.matchEntire(literal)
    val numeric = if (scoped == null) literal else "${scoped.groupValues[1]}%${scoped.groupValues[2]}"
    return isNumericIpv6(numeric)
}

private fun isNumericIpv6(literal: String): Boolean = withNumericIpv6(literal) { true }

private inline fun withNumericIpv6(literal: String, inspect: MemScope.(addrinfo) -> Boolean): Boolean = memScoped {
    val hints = alloc<addrinfo> {
        ai_family = AF_INET6
        ai_flags = AI_NUMERICHOST
        ai_socktype = 0
        ai_protocol = 0
        ai_addrlen = 0u
        ai_addr = null
        ai_canonname = null
        ai_next = null
    }
    val result = alloc<CPointerVar<addrinfo>>()
    if (getaddrinfo(literal, null, hints.ptr, result.ptr) != 0) return@memScoped false
    val address = result.value ?: return@memScoped false
    try {
        inspect(address.pointed)
    } finally {
        freeaddrinfo(address)
    }
}

private fun grantedProtocol(url: String, project: String): String? = when (url) {
    allowedNetworkRemote("GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL", httpsUrl) -> "https"
    allowedNetworkRemote("GODOT_KOTLIN_VCS_SSH_REMOTE_URL", sshUrl) -> "ssh"
    allowedNetworkRemote("GODOT_KOTLIN_VCS_GIT_REMOTE_URL", daemonUrl) -> "git"
    else -> if (allowedFileRemote(url, project) != null) "file" else null
}

private fun sshOptions(
    knownHosts: String? = getenv("GODOT_KOTLIN_VCS_SSH_KNOWN_HOSTS")?.toKString(),
    identity: String? = getenv("GODOT_KOTLIN_VCS_SSH_IDENTITY")?.toKString(),
): List<String>? {
    if (knownHosts == null || identity == null || !validSshGrantPath(knownHosts) || !validSshGrantPath(identity)) return null
    // Paths are restricted to literal shell words before constructing Git's SSH command.
    val command = listOf(
        "/usr/bin/ssh", "-F", "/dev/null", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
        "-oUserKnownHostsFile=$knownHosts", "-oGlobalKnownHostsFile=/dev/null", "-oUpdateHostKeys=no",
        "-oIdentitiesOnly=yes", "-oIdentityAgent=none", "-oPreferredAuthentications=publickey", "-i", identity,
        "-oClearAllForwardings=yes", "-oForwardAgent=no", "-oRequestTTY=no", "-oConnectTimeout=10",
        "-oServerAliveInterval=5", "-oServerAliveCountMax=2",
    ).joinToString(" ")
    return listOf("-c", "core.sshCommand=$command", "-c", "ssh.variant=ssh")
}

private fun validSshGrantPath(path: String): Boolean =
    helperPath.matches(path) && isCanonical(path) && FileAccess.fileExists(path)

private val httpsLoopbackProxy = Regex("(?:http|(?<socks>socks5h?))://(?:127\\.0\\.0\\.1|\\[::1\\]):(?<port>[0-9]{1,5})")

private val httpsTlsProxy = Regex("https://(?<host>$gitScopedNetworkHost):(?<port>[0-9]{1,5})")

private val httpsScopedSocksProxy = Regex("socks5h?://(?<host>\\[${scopedIpv6.pattern}\\]):(?<port>[0-9]{1,5})")

// Darwin routes this exact IPv4-mapped IPv6 address to the IPv4 loopback.
private val httpsMappedLoopbackSocksProxy = Regex("socks5h?://\\[::ffff:127\\.0\\.0\\.1\\]:(?<port>[0-9]{1,5})")

private val httpsAnonymousIpv4SocksProxy =
    Regex("socks5h?://(?<host>[0-9]{1,3}(?:\\.[0-9]{1,3}){3}):(?<port>[0-9]{1,5})")

private fun canonicalNonLoopbackIpv4(host: String): Boolean {
    val octets = host.split('.')
    if (octets.size != 4 || octets.any {
            (it.length > 1 && it.startsWith('0')) || (it.toIntOrNull() ?: -1) !in 0..255
        }) return false
    // Leave 127/8 to the exact existing loopback grant. Unspecified, multicast and reserved addresses are not peers.
    return octets[0].toInt() in 1..223 && octets[0] != "127"
}

private val httpsAnonymousIpv6SocksProxy =
    Regex("socks5h?://\\[(?<host>[0-9a-f:]{2,39})\\]:(?<port>[0-9]{1,5})")

private fun canonicalNonLoopbackIpv6(host: String): Boolean {
    // Accept globally scoped unicast and unique local unicast. Link-local
    // addresses keep the separate explicit interface check above.
    val first = host.substringBefore(':').toIntOrNull(16) ?: return false
    if (first !in 0x2000..0x3fff && first !in 0xfc00..0xfdff) return false
    return withNumericIpv6(host) { address ->
        val normalized = allocArray<ByteVar>(INET6_ADDRSTRLEN)
        getnameinfo(address.ai_addr, address.ai_addrlen, normalized, INET6_ADDRSTRLEN.convert(), null, 0u,
            NI_NUMERICHOST) == 0 && normalized.toKString() == host
    }
}

private val httpsUnixSocksProxy = Regex("socks5h?://localhost(/[A-Za-z0-9._/-]+)")

private fun trustedSocksSocket(path: String): Boolean = memScoped {
    if (!isCanonical(path)) return@memScoped false
    val info = alloc<stat>()
    val user = getuid()
    if (lstat(path, info.ptr) != 0 || info.st_uid != user || info.st_mode.toInt() and S_IFMT != S_IFSOCK)
        return@memScoped false

    // A private direct parent protects socket access. Higher writable directories must be
    // sticky and owned by root or this user so another user cannot swap a path component.
    var directory = path.substringBeforeLast('/').ifEmpty { "/" }
    var parent = true
    while (true) {
        if (lstat(directory, info.ptr) != 0) return@memScoped false
        val mode = info.st_mode.toInt()
        if (mode and S_IFMT != S_IFDIR || (info.st_uid != user && info.st_uid != 0u)) return@memScoped false
        if (parent && (info.st_uid != user || mode and (S_IRWXG or S_IRWXO) != 0)) return@memScoped false
        if (mode and (S_IWGRP or S_IWOTH) != 0 && mode and S_ISVTX == 0) return@memScoped false
        if (directory == "/") break
        directory = directory.substringBeforeLast('/').ifEmpty { "/" }
        parent = false
    }
    true
}


private fun validHttpsCaPath(path: String): Boolean =
    path.startsWith('/') && isCanonical(path) && FileAccess.fileExists(path)

private fun httpsOptions(
    url: String, credentialHelper: String? = getenv("GODOT_KOTLIN_VCS_HTTPS_HELPER")?.toKString(),
    proxy: String? = getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY")?.toKString(),
    caFile: String? = getenv("GODOT_KOTLIN_VCS_HTTPS_CA_FILE")?.toKString(),
    proxyCaFile: String? = getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY_CA_FILE")?.toKString(),
    proxyCredentials: HttpsProxyCredentials? = HttpsProxyCredentials(
        getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY_USER")?.toKString(),
        getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER")?.toKString(),
        getenv("GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD")?.toKString(),
    ),
): List<String>? {
    // A direct HTTPS connection can preserve the granted interface; a proxy may resolve its own zone.
    if (proxy != null && "%25" in url.substringAfter("https://").substringBefore('/')) return null
    val tlsProxy = proxy?.let(httpsTlsProxy::matchEntire)
    val scopedSocks = proxy?.let(httpsScopedSocksProxy::matchEntire)
    val loopbackProxy = proxy?.let(httpsLoopbackProxy::matchEntire)
    val mappedLoopbackSocks = proxy?.let(httpsMappedLoopbackSocksProxy::matchEntire)
    val anonymousIpv4Socks = proxy?.let(httpsAnonymousIpv4SocksProxy::matchEntire)
        ?.takeIf { it.groups["host"]?.value?.let(::canonicalNonLoopbackIpv4) == true }
    val anonymousIpv6Socks = proxy?.let(httpsAnonymousIpv6SocksProxy::matchEntire)
        ?.takeIf { it.groups["host"]?.value?.let(::canonicalNonLoopbackIpv6) == true }
    val socketPath = proxy?.let(httpsUnixSocksProxy::matchEntire)?.groupValues?.get(1)
    if (socketPath != null) {
        if (!trustedSocksSocket(socketPath)) return null
    } else if (proxy != null) {
        val networkProxy = tlsProxy ?: scopedSocks ?: loopbackProxy ?: mappedLoopbackSocks ?:
            anonymousIpv4Socks ?: anonymousIpv6Socks ?: return null
        val port = networkProxy.groups["port"]?.value?.toIntOrNull() ?: return null
        if (port !in 1..65535) return null
        val checkedHost = (tlsProxy ?: scopedSocks)?.groups?.get("host")?.value
        if (checkedHost != null && !validBracketedHost(checkedHost)) return null
    }
    val proxyUser = proxyCredentials?.user
    val proxyHelper = proxyCredentials?.helper
    val proxyMethod = proxyCredentials?.method
    // Plain HTTP may carry Digest responses, but never Basic credentials, on an exact loopback endpoint.
    val loopbackDigest = loopbackProxy != null && loopbackProxy.groups["socks"] == null && proxyMethod == "digest"
    // SOCKS username/password travels in cleartext. A TCP address may use credentials only on the approved loopbacks.
    val scopedLoopbackSocks = scopedSocks?.groups?.get("host")?.value?.endsWith("%25lo0]") == true
    val socksProxy = socketPath != null || loopbackProxy?.groups?.get("socks") != null || scopedLoopbackSocks ||
        mappedLoopbackSocks != null
    val authenticatedProxy = if (proxyUser == null && proxyHelper == null) null else {
        if ((tlsProxy == null && !socksProxy && !loopbackDigest) || proxy == null || proxyUser == null || proxyHelper == null ||
            !gitSshUser.matches(proxyUser) || !validHttpsHelper(proxyHelper)) return null
        val scheme = proxy.substringBefore("://")
        val authorityAndPath = proxy.substringAfter("://")
        val originAuthority = url.removePrefix("https://").substringBefore('/')
        if (tlsProxy != null &&
            authorityAndPath.removeSuffix(":443").equals(originAuthority.removeSuffix(":443"), ignoreCase = true)) return null
        "$scheme://$proxyUser@$authorityAndPath"
    }
    if (proxyMethod != null && ((tlsProxy == null && !loopbackDigest) || authenticatedProxy == null ||
            (proxyMethod != "basic" && proxyMethod != "digest"))) return null
    val config = mutableListOf(
        "-c", "http.followRedirects=false", "-c", "http.sslVerify=true",
        "-c", "http.proxy=${(authenticatedProxy ?: proxy).orEmpty()}",
        "-c", "http.lowSpeedLimit=1", "-c", "http.lowSpeedTime=15",
        "-c", "credential.helper=", "-c", "credential.useHttpPath=true", "-c", "credential.interactive=never",
    )
    if (tlsProxy != null) config += listOf("-c", "http.proxySSLVerify=true")
    proxyCaFile?.let { ca ->
        if (tlsProxy == null || !validHttpsCaPath(ca)) return null
        config += listOf("-c", "http.proxySSLCAInfo=$ca")
    }
    caFile?.let { ca ->
        if (!validHttpsCaPath(ca)) return null
        config += listOf("-c", "http.sslCAInfo=$ca")
    }
    if (authenticatedProxy != null) {
        if (tlsProxy != null || loopbackDigest) config += listOf("-c", "http.proxyAuthMethod=${proxyMethod ?: "basic"}")
        config += listOf("-c", "credential.$authenticatedProxy.helper=$proxyHelper")
    }
    credentialHelper?.let { helper ->
        if (!validHttpsHelper(helper)) return null
        config += listOf("-c", "credential.$url.helper=$helper")
    }
    return config
}

private fun validHttpsHelper(path: String): Boolean =
    helperPath.matches(path) && isCanonical(path) && FileAccess.fileExists(path) && access(path, X_OK) == 0

private fun gitCreateRemote(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val name = stringFromSlot(args?.get(0)) ?: return
    val url = stringFromSlot(args?.get(1)) ?: return
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val added = runCatching { addLinkedRemote(project, name, url) }.getOrDefault(false)
        if (added) report("KotlinGitStatus added authorized linked worktree remote")
        else report("KotlinGitStatus refused add remote metadata: linked worktree or local remote preconditions failed")
        return
    }
    gitWrite(project, "add remote metadata") { project ->
        validRemote(project, name) && grantedProtocol(url, project) != null &&
            runGit(project, "remote")?.lineSequence()?.none { it == name } == true &&
            runGit(project, "config", "--local", "--add", "remote.$name.url", url) != null
    }
}

/** Write only a previously enabled per-worktree config, under Git's standard config locks. */
private fun addLinkedRemote(project: String, name: String, url: String): Boolean {
    if (!MainThread.isCurrent() || !exactWriteGrant(project)) return false
    val admin = linkedGitAdmin(project) ?: return false
    if (!validRemote(project, name, admin)) return false
    val endpoint = allowedFileRemote(url, project) ?: return false
    val common = admin.substringBeforeLast('/').removeSuffix("/worktrees")
    val commonConfig = "$common/config"
    val worktreeConfig = "$admin/config.worktree"
    val commonLock = "$commonConfig.lock"
    val worktreeLock = "$worktreeConfig.lock"
    val commonDescriptor = open(commonLock, O_CREAT or O_EXCL or O_NOFOLLOW or O_WRONLY, S_IRUSR or S_IWUSR)
    if (commonDescriptor < 0) return false
    try {
        val descriptor = open(worktreeLock, O_CREAT or O_EXCL or O_NOFOLLOW or O_WRONLY, S_IRUSR or S_IWUSR)
        if (descriptor < 0) return false
        try {
            return installLinkedRemoteConfig(project, admin, commonConfig, worktreeConfig, commonDescriptor, descriptor, name, url, endpoint)
        } finally {
            if (ownsGitLock(worktreeLock, descriptor)) unlink(worktreeLock)
            close(descriptor)
        }
    } finally {
        if (ownsGitLock(commonLock, commonDescriptor)) unlink(commonLock)
        close(commonDescriptor)
    }
}

private data class WorktreeConfig(val device: Long, val inode: ULong, val mode: Int, val text: String)

private fun readWorktreeConfig(path: String): WorktreeConfig? = memScoped {
    val info = alloc<stat>()
    if (lstat(path, info.ptr) != 0) {
        return if (errno == ENOENT && missingGitPath(path)) WorktreeConfig(0L, 0uL, S_IRUSR or S_IWUSR, "") else null
    }
    val mode = info.st_mode.toInt()
    if (info.st_nlink.toInt() != 1 || info.st_uid != getuid() || mode and S_IFMT != S_IFREG ||
        mode and (0xE00 or S_IWGRP or S_IWOTH) != 0) return null
    val content = readCanonicalLocalText(path, 128_000)?.takeIf {
        '\u0000' !in it && (it.isEmpty() || (it.endsWith('\n') && !it.dropLast(1).removeSuffix("\r").endsWith('\\')))
    } ?: return null
    val current = alloc<stat>()
    if (lstat(path, current.ptr) != 0 || info.st_dev != current.st_dev || info.st_ino != current.st_ino ||
        info.st_uid != current.st_uid || info.st_nlink != current.st_nlink || info.st_mode != current.st_mode) return null
    WorktreeConfig(info.st_dev.toLong(), info.st_ino.toULong(), mode and 0x1ff, content)
}

private fun installLinkedRemoteConfig(
    project: String, admin: String, commonConfig: String, worktreeConfig: String,
    commonDescriptor: Int, descriptor: Int, name: String, url: String, endpoint: String,
): Boolean {
    val shared = readWorktreeConfig(commonConfig)?.takeIf { it.inode != 0uL } ?: return false
    if (!gitOperationIdle(project, admin) ||
        runGit(project, "config", "--local", "--no-includes", "--type=bool", "--get-all", "extensions.worktreeConfig",
            gitDirectory = admin) != "true\n") return false
    val original = readWorktreeConfig(worktreeConfig) ?: return false
    // Include files have independent locks. URL rewriting, existing sections and tracker
    // namespaces are outside this metadata-only operation.
    val configured = runGit(project, "config", "--no-includes", "--list", "--name-only", gitDirectory = admin)
        ?: return false
    if (configured.lineSequence().any {
            it.startsWith("url.") || it == "include.path" || it.startsWith("includeif.") ||
                it.startsWith("filter.") || it.startsWith("remote.$name.")
        } || runGit(project, "remote", gitDirectory = admin)?.lineSequence()?.none { it == name } != true ||
        runGit(project, "for-each-ref", "--format=%(refname)", "refs/remotes/$name", gitDirectory = admin) != "")
        return false
    // Both the subsection and normalized URL contain only literal Git config characters.
    val content = (original.text + "[remote \"$name\"]\n\turl = ${fileRemoteUrl(endpoint)}\n").encodeToByteArray()
    val written = content.usePinned { write(descriptor, it.addressOf(0), content.size.convert()).toLong() }
    if (written != content.size.toLong() || fchmod(descriptor, original.mode.convert()) != 0 || fsync(descriptor) != 0)
        return false
    return linkedGitAdmin(project) == admin && allowedFileRemote(url, project) == endpoint &&
        gitOperationIdle(project, admin) && readWorktreeConfig(commonConfig) == shared &&
        readWorktreeConfig(worktreeConfig) == original && ownsGitLock("$commonConfig.lock", commonDescriptor) && ownsGitLock("$worktreeConfig.lock", descriptor) &&
        rename("$worktreeConfig.lock", worktreeConfig) == 0
}

private fun gitRemoveRemote(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val name = stringFromSlot(args?.get(0)) ?: return
    gitWrite(instance, "remove remote metadata") { project ->
        if (!validRemote(project, name)) return@gitWrite false
        val url = runGit(project, "config", "--get-all", "remote.$name.url")?.removeSuffix("\n")
            ?.takeIf { grantedProtocol(it, project) != null } ?: return@gitWrite false
        val entries = runGit(project, "config", "--list") ?: return@gitWrite false
        val referenced = entries.lineSequence().any {
            val key = it.substringBefore('=')
            key.startsWith("branch.") && (key.endsWith(".remote") || key.endsWith(".pushremote")) &&
                it.substringAfter('=', "") == name
        }
        !referenced && runGit(project, "config", "--local", "--get-all", "remote.$name.url") == "$url\n" &&
            runGit(project, "for-each-ref", "--format=%(refname)", "refs/remotes/$name/") == "" &&
            runGit(project, "config", "--local", "--remove-section", "remote.$name") != null
    }
}

private fun validRemote(project: String, name: String, gitDirectory: String = "$project/.git"): Boolean =
    remoteName.matches(name) && runGit(project, "check-ref-format", "refs/remotes/$name/probe", gitDirectory = gitDirectory) != null

private data class GitTransport(
    val url: String,
    val branch: String,
    val commit: String,
    val tracking: String,
    val protocol: String,
    val gitOptions: List<String>,
    val expectedIncoming: String?,
) {
    val description get() = when (protocol) {
        "file" -> "local"
        "git" -> "Git daemon"
        else -> protocol.uppercase()
    }
    val branchRef get() = "refs/heads/$branch"
}

private val objectIdPattern = Regex("(?:[0-9a-f]{40}|[0-9a-f]{64})")

private enum class LinkedTransportScope {
    LOCAL_ONLY, AUTHORIZED_RECEIVE;

    fun permits(protocol: String): Boolean =
        protocol == "file" || (this == AUTHORIZED_RECEIVE && (protocol == "https" || protocol == "ssh" || protocol == "git"))
}

private val linkedGitDaemonAuthority = Regex("(?<host>$gitScopedNetworkHost):(?<port>[1-9][0-9]{0,4})")

/** A native Git daemon authenticates neither end. Linked reads require a separately authorized commit. */
private fun linkedGitDaemonCommit(url: String, objectIdLength: Int): String? {
    val authority = url.removePrefix("git://").substringBefore('/')
    val endpoint = linkedGitDaemonAuthority.matchEntire(authority) ?: return null
    val port = endpoint.groups["port"]?.value?.toIntOrNull() ?: return null
    val host = endpoint.groups["host"]?.value ?: return null
    if (port !in 1..65535) return null
    val approvedAddress = host == "127.0.0.1" || host == "[::1]" ||
        canonicalNonLoopbackIpv4(host) ||
        (host.startsWith('[') && host.substring(1, host.length - 1).let { literal ->
            canonicalNonLoopbackIpv6(literal) || (scopedIpv6.matches(literal) && validBracketedHost(host))
        })
    if (!approvedAddress) return null
    return getenv("GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT")?.toKString()?.takeIf {
        it.length == objectIdLength && objectIdPattern.matches(it) && it.any { digit -> digit != '0' }
    }
}

private fun gitTransport(
    project: String, remote: String, gitDirectory: String = "$project/.git", linked: LinkedTransportScope? = null,
): GitTransport? {
    if (!validRemote(project, remote, gitDirectory)) return null
    val url = runGit(project, "config", "--get-all", "remote.$remote.url", gitDirectory = gitDirectory)
        ?.removeSuffix("\n") ?: return null
    val protocol = grantedProtocol(url, project) ?: return null
    if (linked != null && !linked.permits(protocol)) return null
    val endpoint = if (protocol == "file" && !url.startsWith("file://"))
        fileRemoteUrl(allowedFileRemote(url, project) ?: return null) else url
    val config = runGit(project, "config", "--list", "--name-only", gitDirectory = gitDirectory) ?: return null
    // Keep destinations and credentials independent of project configuration.
    if (config.lineSequence().any {
        it.startsWith("url.") || (linked != null && it == "remote.$remote.pushurl") ||
            (protocol == "https" && (it.startsWith("http.") || it.startsWith("credential.") ||
                (it.startsWith("remote.") && (it.endsWith(".proxy") || it.endsWith(".proxyauthmethod"))))) ||
            (protocol == "git" && (it == "core.gitproxy" || (linked != null &&
                (it.startsWith("fetch.fsck.") || it.startsWith("transfer.fsck.") || it.startsWith("fsck.")))))
    }) return null
    if (runGit(project, "rev-parse", "--is-shallow-repository", gitDirectory = gitDirectory)?.trim() != "false") return null
    val branch = runGit(project, "branch", "--show-current", gitDirectory = gitDirectory)?.trim().orEmpty()
    if (!validBranch(project, branch, gitDirectory)) return null
    val branchRef = "refs/heads/$branch"
    val commit = runGit(project, "rev-parse", "--verify", "$branchRef^{commit}", gitDirectory = gitDirectory)?.trim() ?: return null
    if (!objectIdPattern.matches(commit)) return null
    val expected = if (linked != null && protocol == "git") linkedGitDaemonCommit(url, commit.length) ?: return null
        else null
    val options = when (protocol) {
        "https" -> httpsOptions(url) ?: return null
        "ssh" -> sshOptions() ?: return null
        "git" -> if (expected == null) emptyList() else listOf("-c", "fetch.fsckObjects=true", "-c", "transfer.fsckObjects=true")
        else -> emptyList()
    }
    val tracking = "refs/remotes/$remote/$branch"
    if (runGit(project, "check-ref-format", tracking, gitDirectory = gitDirectory) == null) return null
    return GitTransport(endpoint, branch, commit, tracking, protocol, options, expected)
}

private fun exactRemoteBranch(
    project: String, transport: GitTransport, gitDirectory: String = "$project/.git", uploadPack: List<String> = emptyList(),
): String? {
    val listing = runGit(project, "ls-remote", "--exit-code", "--refs", *uploadPack.toTypedArray(), "--", transport.url,
        transport.branchRef, transport = transport, gitDirectory = gitDirectory) ?: return null
    val fields = listing.removeSuffix("\n").split('\t')
    return fields.firstOrNull()?.takeIf {
        fields.size == 2 && objectIdPattern.matches(it) && fields[1] == transport.branchRef &&
            (transport.expectedIncoming == null || it == transport.expectedIncoming)
    }
}

private fun importRemoteCommit(
    project: String, transport: GitTransport, incoming: String, gitDirectory: String = "$project/.git",
    uploadPack: List<String> = emptyList(),
): Boolean {
    val linkedOptions = if (gitDirectory == "$project/.git") emptyArray() else arrayOf("-c", "fetch.writeCommitGraph=false")
    return runGit(project, *linkedOptions, "fetch", "--no-tags", "--no-prune", "--no-recurse-submodules", "--no-auto-maintenance",
        "--no-write-fetch-head", "--refmap=", *uploadPack.toTypedArray(), "--", transport.url, incoming,
        transport = transport, gitDirectory = gitDirectory) != null &&
        runGit(project, "cat-file", "-t", incoming, gitDirectory = gitDirectory)?.trim() == "commit"
}

private fun fetchAuthorizedBranch(project: String, transport: GitTransport): String? {
    val incoming = exactRemoteBranch(project, transport) ?: return null
    val previous = runGit(project, "show-ref", "--verify", "--hash", transport.tracking)?.trim()
    // Fetch by immutable object ID. Publish the tracking ref separately, using compare-and-swap.
    if (!importRemoteCommit(project, transport, incoming)) return null
    if (previous != null && (!objectIdPattern.matches(previous) ||
            runGit(project, "merge-base", "--is-ancestor", previous, incoming) == null)) return null
    val expected = previous ?: "0".repeat(incoming.length)
    return incoming.takeIf { runGit(project, "update-ref", "--no-deref", transport.tracking, incoming, expected) != null }
}

private fun gitFetch(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val remote = stringFromSlot(args?.get(0)) ?: return
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val fetched = runCatching { receiveLinkedBranch(project, remote, pull = false) }.getOrNull()
        if (fetched != null) report("KotlinGitStatus fetched authorized linked ${fetched.description} branch")
        else report("KotlinGitStatus refused fetch: linked worktree or remote preconditions failed")
        return
    }
    gitWrite(project, "fetch") {
        val transport = gitTransport(it, remote) ?: return@gitWrite false
        (fetchAuthorizedBranch(it, transport) != null).also { fetched ->
            if (fetched) report("KotlinGitStatus fetched authorized ${transport.description} branch")
        }
    }
}

private fun gitPush(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val remote = stringFromSlot(args?.get(0)) ?: return
    val ordinary = args?.get(1)?.reinterpret<UByteVar>()?.pointed?.value == 0.toUByte()
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val pushed = runCatching { ordinary && pushLinkedLocalBranch(project, remote) }.getOrDefault(false)
        if (pushed) report("KotlinGitStatus pushed authorized linked local branch")
        else report("KotlinGitStatus refused push: linked worktree or local remote preconditions failed")
        return
    }
    gitWrite(project, "push") {
        if (!ordinary) return@gitWrite false
        val transport = gitTransport(it, remote) ?: return@gitWrite false
        val pushed = pushAuthorizedBranch(it, transport)
        if (pushed) report("KotlinGitStatus pushed authorized ${transport.description} branch")
        pushed
    }
}

private fun pushLinkedLocalBranch(project: String, remote: String): Boolean =
    withLinkedTransport(project, remote, LinkedTransportScope.LOCAL_ONLY) { transport, admin, _, stillReady ->
        pushAuthorizedBranch(project, transport, admin, stillReady)
    } == true

/** Pin the linked branch, its registered owner and the existing authorization before a transport. */
private fun <T> withLinkedTransport(
    project: String, remote: String, scope: LinkedTransportScope,
    action: (GitTransport, String, String, () -> Boolean) -> T?,
): T? = memScoped {
    if (!MainThread.isCurrent() || !exactWriteGrant(project)) return null
    val admin = linkedGitAdmin(project) ?: return null
    if (!permitsStatus(project, admin) || !gitOperationIdle(project, admin)) return null
    val transport = gitTransport(project, remote, admin, linked = scope) ?: return null
    val directory = mkdtemp("$admin/kotlin-transport-XXXXXX".cstr.getPointer(this))?.toKString() ?: return null
    val registry = "$directory/registry"
    fun stillReady(): Boolean = permitsStatus(project, admin) && gitOperationIdle(project, admin) &&
        gitTransport(project, remote, admin, linked = scope) == transport &&
        ownsLinkedBranch(project, admin, registry, transport.branchRef, transport.commit) && linkedGitAdmin(project) == admin
    try {
        return if (stillReady()) action(transport, admin, directory, ::stillReady) else null
    } finally {
        unlink("$directory/ref-transaction")
        unlink("$directory/request")
        unlink("$directory/response")
        unlink("$directory/probe")
        unlink(registry)
        rmdir(directory)
    }
}

/** Linked Fetch publishes a single tracker. Linked Pull changes neither the index nor the worktree. */
private fun receiveLinkedBranch(project: String, remote: String, pull: Boolean): GitTransport? =
    withLinkedTransport(project, remote, LinkedTransportScope.AUTHORIZED_RECEIVE) { transport, admin, directory, stillReady ->
        fun directTracker(): Boolean = runGitResult(project, "symbolic-ref", "--quiet", "--no-recurse", transport.tracking,
            gitDirectory = admin)?.code == 1L
        fun cleanIndex(): Boolean {
            if (!missingGitPath("$admin/index.lock") || !linkedIndexNotSparse(project, admin) || !permitsStatus(project, admin))
                return false
            val flags = runGit(project, "ls-files", "-v", gitDirectory = admin) ?: return false
            if (flags.lineSequence().any { it.isNotEmpty() && !it.startsWith("H ") }) return false
            return runGit(project, "diff", "--cached", "--quiet", "--ignore-submodules=none", "--no-ext-diff", "--no-textconv",
                transport.commit, "--", gitDirectory = admin) != null &&
                runGit(project, "status", "--porcelain=v1", "--untracked-files=no", "--ignore-submodules=all",
                    gitDirectory = admin) == ""
        }
        if (!directTracker() || (pull && !cleanIndex())) return@withLinkedTransport null
        val upload = if (transport.protocol == "file") {
            val endpoint = allowedFileRemote(transport.url) ?: return@withLinkedTransport null
            val remoteConfig = runGit(endpoint, "config", "--local", "--includes", "--list", "--name-only", pinRepository = false)
                ?: return@withLinkedTransport null
            if (remoteConfig.lineSequence().any { it == "core.hookspath" || it == "uploadpack.packobjectshook" } ||
                runGit(endpoint, "rev-parse", "--is-shallow-repository", pinRepository = false)?.trim() != "false" ||
                runGitResult(endpoint, "symbolic-ref", "--quiet", "--no-recurse", transport.branchRef,
                    pinRepository = false)?.code != 1L) return@withLinkedTransport null
            listOf("--upload-pack=/usr/bin/git -c core.hooksPath=/dev/null upload-pack")
        } else emptyList()
        val incoming = exactRemoteBranch(project, transport, admin, upload) ?: return@withLinkedTransport null
        val previous = runGit(project, "show-ref", "--verify", "--hash", transport.tracking, gitDirectory = admin)?.trim()
        if (!importRemoteCommit(project, transport, incoming, admin, upload) ||
            (previous != null && (!objectIdPattern.matches(previous) ||
                runGit(project, "merge-base", "--is-ancestor", previous, incoming, gitDirectory = admin) == null)))
            return@withLinkedTransport null
        if (pull) {
            val previousTree = runGit(project, "rev-parse", "--verify", "${transport.commit}^{tree}", gitDirectory = admin)
                ?: return@withLinkedTransport null
            if (runGit(project, "rev-parse", "--verify", "$incoming^{tree}", gitDirectory = admin) != previousTree ||
                runGit(project, "merge-base", "--is-ancestor", transport.commit, incoming, gitDirectory = admin) == null)
                return@withLinkedTransport null
        }
        val expected = previous ?: "0".repeat(incoming.length)
        val branch = transport.branchRef
        val branchCommand = if (pull) "update $branch $incoming ${transport.commit}" else "verify $branch ${transport.commit}"
        val commands = "$directory/ref-transaction"
        val updates = "start\noption no-deref\nupdate ${transport.tracking} $incoming $expected\n" +
            "option no-deref\n$branchCommand\nprepare\n"
        // Fetch locks the branch and HEAD without changing them. Pull publishes
        // tracker and branch together, and never publishes a changed tree.
        transport.takeIf {
            updates.encodeToByteArray().size <= 4096 && writeTextFile(commands, updates) &&
                (!pull || cleanIndex()) && stillReady() &&
                runGitResult(project, preparedRefs = PreparedGitRefs(commands, transport.tracking, branch),
                    gitDirectory = admin)?.code == 0L
        }
    }

private fun pushAuthorizedBranch(
    project: String, transport: GitTransport, gitDirectory: String = "$project/.git", stillReady: () -> Boolean = { true },
): Boolean {
    // The unauthenticated native Git transport is read-only.
    if (transport.protocol == "git") return false
    val receiver = if (transport.protocol == "file") {
        // Use the granted filesystem path for hook inspection, including literal escape text.
        val remotePath = allowedFileRemote(transport.url) ?: return false
        val remoteConfig = runGit(remotePath, "config", "--local", "--includes", "--list", "--name-only", pinRepository = false)
            ?: return false
        if (remoteConfig.lineSequence().any { it == "core.hookspath" } ||
            DirAccess.getFilesAt("$remotePath/hooks").any { !it.endsWith(".sample") } ||
            // Git receive-pack follows symbolic branch refs, even for an explicit non-force refspec.
            runGitResult(remotePath, "symbolic-ref", "--quiet", "--no-recurse", transport.branchRef,
                pinRepository = false)?.code != 1L) return false
        // Local receive-pack drops client config overrides. Prevent a newly added hook from running.
        listOf("--receive-pack=/usr/bin/git -c core.hooksPath=/dev/null receive-pack")
    } else emptyList()
    return stillReady() && runGit(project, "-c", "push.followTags=false", "push", "--porcelain", "--no-verify", "--no-force",
        "--recurse-submodules=no", *receiver.toTypedArray(), "--", transport.url, "${transport.commit}:${transport.branchRef}",
        transport = transport, gitDirectory = gitDirectory) != null
}

private fun gitPull(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, result: GDExtensionTypePtr?) {
    val remote = stringFromSlot(args?.get(0)) ?: return
    val project = runCatching { instance.gitState()?.activeProject() }.getOrNull()
    if (project != null && !DirAccess.dirExistsAbsolute("$project/.git")) {
        val pulled = runCatching { receiveLinkedBranch(project, remote, pull = true) }.getOrNull()
        if (pulled != null) {
            val suffix = if (pulled.protocol == "file") "" else " via ${pulled.description}"
            report("KotlinGitStatus pulled authorized linked same-tree fast-forward$suffix")
        } else report("KotlinGitStatus refused pull: linked worktree or remote preconditions failed")
        return
    }
    gitWrite(project, "pull") { pullBranch(it, remote, allowWorktree = false) }
}

private fun pullBranch(project: String, remote: String, allowWorktree: Boolean): Boolean {
    if (allowWorktree && getenv("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")?.toKString() != project) return false
    val transport = gitTransport(project, remote) ?: return false
    if (!cleanPullBranch(project, transport)) return false
    val incoming = fetchAuthorizedBranch(project, transport) ?: return false
    val oldTree = runGit(project, "rev-parse", "--verify", "${transport.commit}^{tree}")?.trim() ?: return false
    val newTree = runGit(project, "rev-parse", "--verify", "$incoming^{tree}")?.trim() ?: return false
    if (runGit(project, "merge-base", "--is-ancestor", transport.commit, incoming) == null ||
        !cleanPullBranch(project, transport)) return false
    if (oldTree == newTree) {
        val updated = runGit(project, "update-ref", "--no-deref", transport.branchRef, incoming, transport.commit) != null
        if (updated) report("KotlinGitStatus pulled authorized same-tree fast-forward")
        return updated
    }
    // The public entry point avoids the stock dock's reload-on-failure behavior.
    if (!allowWorktree || !maySwitchWorktree(project, oldTree, newTree)) return false
    val updated = installFastForward(project, incoming)
    if (updated) report("KotlinGitStatus pulled authorized different-tree fast-forward")
    return updated
}

// Bound Git's virtual merge inputs separately from the distinct trees we inspect.
private const val defaultMaxMergeBases = 128
private const val wideMaxMergeBases = 256
private const val deepMaxMergeBases = 512
private const val maxMergeBaseTrees = 64

private data class WorktreeMerge(
    val transport: GitTransport, val incoming: String, val result: GitResult, val baseTrees: List<String>,
)

private fun prepareDivergedMerge(project: String, remote: String, resolution: MergeResolution? = null): WorktreeMerge? {
    if (getenv("GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT")?.toKString() != project ||
        !safeMergeConfig(project)) return null
    val transport = gitTransport(project, remote) ?: return null
    val local = transport.commit
    if ((resolution != null && local != resolution.local) ||
        !cleanPullBranch(project, transport) || !maySwitchWorktree(project, local, local)) return null
    val incoming = fetchAuthorizedBranch(project, transport) ?: return null
    if ((resolution != null && incoming != resolution.incoming) ||
        !cleanPullBranch(project, transport) || !permitsStatus(project) || !safeMergeConfig(project)) return null
    val bases = runGit(project, "merge-base", "--all", local, incoming)?.trimEnd('\n')?.lines() ?: return null
    val maxMergeBases = when {
        getenv("GODOT_KOTLIN_VCS_DEEP_MERGE_BASES_ROOT")?.toKString() == project -> deepMaxMergeBases
        getenv("GODOT_KOTLIN_VCS_WIDE_MERGE_BASES_ROOT")?.toKString() == project -> wideMaxMergeBases
        else -> defaultMaxMergeBases
    }
    if (bases.size !in 1..maxMergeBases || bases.distinct().size != bases.size ||
        bases.any { !objectIdPattern.matches(it) || it == local || it == incoming }) return null
    // Every real ancestor contributes its tree. Equal trees have identical paths, modes and
    // objects, so checking each distinct tree once also covers repeated ancestor snapshots.
    val treeSpecs = bases.map { "$it^{tree}" }.toTypedArray()
    val trees = runGit(project, "rev-parse", *treeSpecs)?.trimEnd('\n')?.lines() ?: return null
    if (trees.size != bases.size || trees.any { !objectIdPattern.matches(it) }) return null
    val baseTrees = trees.distinct()
    if (baseTrees.size > maxMergeBaseTrees ||
        baseTrees.any { !worktreeChangesAllowed(project, it, local) || !worktreeChangesAllowed(project, it, incoming) }) return null
    val computed = computeMergeTree(project, local, incoming) ?: return null
    return WorktreeMerge(transport, incoming, computed, baseTrees)
}

private fun computeMergeTree(project: String, local: String, incoming: String): GitResult? = memScoped {
    // Godot's OS.execute text pipe truncates at NUL, which separates the structured Git records.
    val directory = mkdtemp("$project/.git/kotlin-merge-XXXXXX".cstr.getPointer(this))?.toKString() ?: return null
    val output = "$directory/records"
    try {
        val result = runGitResult(project, "merge-tree", "--write-tree", "--messages", "-z", local, incoming,
            captureFile = output)?.takeIf { it.code in 0L..1L } ?: return null
        val file = fopen(output, "rb") ?: return null
        try {
            val bytes = ByteArray(1024 * 1024 + 1)
            val size = bytes.usePinned { fread(it.addressOf(0), 1u, bytes.size.convert(), file).toInt() }
            if (size == 0 || size == bytes.size || ferror(file) != 0 || feof(file) == 0) return null
            val records = bytes.decodeToString(endIndex = size, throwOnInvalidSequence = true)
            GitResult(result.code, records)
        } finally {
            fclose(file)
        }
    } finally {
        unlink(output)
        rmdir(directory)
    }
}

/** A conflicted merge may write loose objects, but never stages conflicts or touches the worktree. */
private fun mergeDivergedBranch(project: String, remote: String): Boolean {
    val merge = prepareDivergedMerge(project, remote) ?: return false
    if (merge.result.code != 0L) return false
    val tree = merge.result.output.substringBefore('\u0000').takeIf(objectIdPattern::matches) ?: return false
    val merged = installDivergedMerge(project, remote, merge, tree)
    if (merged) report("KotlinGitStatus merged authorized divergent branch")
    return merged
}

private fun installDivergedMerge(project: String, remote: String, merge: WorktreeMerge, tree: String): Boolean {
    val transport = merge.transport
    val local = transport.commit
    if (!maySwitchWorktree(project, local, tree)) return false
    val commit = runGit(project, "-c", "user.useConfigOnly=true", "commit-tree", tree,
        "-p", local, "-p", merge.incoming, "-m", "Merge authorized remote branch '$remote/${transport.branch}'")
        ?.trim()?.takeIf(objectIdPattern::matches) ?: return false
    if (!gitOperationIdle(project) || !permitsStatus(project) || !safeMergeConfig(project) ||
        !cleanPullBranch(project, transport)) return false
    return installFastForward(project, commit)
}

private const val maxMergeConflicts = 64
// Git's informational layout conflict has no per-file stage records.
private const val directorySplitConflict = "CONFLICT(directory rename unclear split)"
private const val maxMergeTextBytes = 256_000
private data class MergeBlob(val mode: String, val oid: String)
private data class MergeConflict(
    val path: String, val ours: MergeBlob?, val theirs: MergeBlob?, val structural: StructuralMerge? = null,
    val binary: Boolean = false,
) {
    val roots: List<String> get() = structural?.roots ?: listOf(path)
}
private sealed interface MergeChoice {
    data class Side(val ours: Boolean) : MergeChoice
    data class Text(val text: String, val preserveBytes: Boolean) : MergeChoice
}
private data class MergeResolution(val local: String, val incoming: String, val choices: Map<String, MergeChoice>)

private fun strictGitString(value: GDExtensionConstVariantPtr?): String? =
    if (variantTypeOf(value) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(value) else null

private fun parseMergeResolution(value: GDExtensionConstVariantPtr?): MergeResolution? {
    if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    var bytes = 0
    val fields = readDictionaryWith(value) { item ->
        if (variantTypeOf(item) == GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
            readDictionaryWith(item) choices@{ choice ->
                when (strictGitString(choice)) {
                    "ours" -> MergeChoice.Side(true)
                    "theirs" -> MergeChoice.Side(false)
                    else -> {
                        if (variantTypeOf(choice) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return@choices null
                        val fields = readDictionaryWith(choice, ::strictGitString) ?: return@choices null
                        val field = fields.keys.singleOrNull()?.takeIf { it == "text" || it == "exact_text" }
                            ?: return@choices null
                        val text = fields.getValue(field)
                        val size = text.encodeToByteArray().size
                        bytes += size
                        text.takeIf { size <= maxMergeTextBytes && bytes <= 2 * 1024 * 1024 && '\u0000' !in it }
                            ?.let { MergeChoice.Text(it, preserveBytes = field == "exact_text") }
                    }
                }
            }
        } else strictGitString(item)
    } ?: return null
    if (fields.isEmpty()) return MergeResolution("", "", emptyMap())
    if (fields.keys != setOf("local", "incoming", "choices")) return null
    val local = (fields["local"] as? String)?.takeIf(objectIdPattern::matches) ?: return null
    val incoming = (fields["incoming"] as? String)?.takeIf(objectIdPattern::matches) ?: return null
    val raw = fields["choices"] as? Map<*, *> ?: return null
    if (raw.isEmpty() || raw.size > maxMergeConflicts) return null
    val choices = buildMap {
        for ((key, item) in raw) {
            val path = (key as? String)?.takeIf(::isProjectPath) ?: return null
            val choice = item as? MergeChoice ?: return null
            put(path, choice)
        }
    }
    return MergeResolution(local, incoming, choices)
}

private fun conflictPaths(project: String, merge: WorktreeMerge): Pair<String, List<MergeConflict>>? {
    if (merge.result.code != 1L) return null
    val fields = merge.result.output.split('\u0000')
    val tree = fields.firstOrNull()?.takeIf(objectIdPattern::matches) ?: return null
    val stageEnd = fields.indexOf("")
    if (stageEnd !in 1..(1 + maxMergeConflicts * 4) || fields.last() != "") return null
    val stages = linkedMapOf<String, MutableMap<Int, MergeBlob>>()
    for (row in fields.subList(1, stageEnd)) {
        val header = row.substringBefore('\t').split(' ')
        if (header.size != 3 || '\t' !in row) return null
        val blob = regularBlob(header[0], header[1]) ?: return null
        val stage = header[2].toIntOrNull()?.takeIf { it in 1..3 } ?: return null
        val path = row.substringAfter('\t').takeIf(::isMergePath) ?: return null
        if (stages.getOrPut(path) { mutableMapOf() }.put(stage, blob) != null) return null
    }
    val conflicts = mutableListOf<MergeConflict>()
    val binaryPaths = mutableSetOf<String>()
    val displacedModifications = mutableSetOf<String>()
    val baseStagesAtDisplacedFiles = mutableSetOf<String>()
    val displacedFiles = mutableMapOf<String, Pair<String, Int>>()
    val displacedRenames = mutableMapOf<String, List<String>>()
    val competingAdditions = mutableMapOf<String, String>()
    val twoStageContents = mutableSetOf<String>()
    val remaining = stages.keys.toMutableSet()
    var index = stageEnd + 1
    var structuralPaths = 0
    while (index < fields.lastIndex) {
        val count = fields[index++].toIntOrNull()?.takeIf { it in 0..8 } ?: return null
        if (index + count + 2 > fields.lastIndex) return null
        val paths = fields.subList(index, index + count)
        index += count
        val kind = fields[index++]
        index++ // Human-readable message. Conflict decisions use Git's stable types and exact paths.
        if (kind == "Auto-merging") continue
        if (kind == "CONFLICT (binary)") {
            // Git follows this warning with a contents conflict for the same path.
            val path = paths.singleOrNull()?.takeIf { it in stages } ?: return null
            if (!binaryPaths.add(path)) return null
            continue
        }
        if (paths.isEmpty() || paths.any { !isMergePath(it) } || paths.distinct().size != paths.size) return null
        // A delete on the other side can have its own addition at the rename destination.
        // Git supplies both the structural message and an ordinary two-stage add/add.
        if (kind == "CONFLICT (rename/delete)" && paths.size == 2 && stages[paths[0]]?.keys == setOf(2, 3)) {
            if (competingAdditions.size == maxMergeConflicts || competingAdditions.put(paths[0], paths[1]) != null)
                return null
            continue
        }
        // A rename can describe the intended path while its stage lives at the temporary
        // file/directory path. Either message may arrive first, so reconcile after parsing.
        val displacedRoot = when {
            kind == "CONFLICT (rename/delete)" && paths.size == 2 && paths[0] !in stages -> paths[0]
            kind == "CONFLICT (rename/rename)" && paths.size == 3 ->
                paths.drop(1).singleOrNull { root ->
                    root !in stages && paths.drop(1).any { it != root && withinMergePath(it, root) }
                }
            else -> null
        }
        if (displacedRoot != null) {
            if (displacedRenames.size == maxMergeConflicts || displacedRenames.put(displacedRoot, paths) != null) return null
            continue
        }
        val conflict = when (kind) {
            "CONFLICT (contents)", "CONFLICT (add/add)", "CONFLICT (modify/delete)" -> {
                val path = paths.singleOrNull() ?: return null
                val pathStages = stages[path] ?: return null
                val ours = pathStages[2]
                val theirs = pathStages[3]
                if (ours == null && theirs == null) return null
                if (!matchesMergePath(project, merge.transport.commit, path, ours) ||
                    !matchesMergePath(project, merge.incoming, path, theirs)) {
                    // Git can report a second conflict at the temporary path chosen for a file/directory
                    // clash. Accept it only if the structural record independently proves both layouts.
                    if (kind != "CONFLICT (modify/delete)" || 1 !in pathStages ||
                        pathStages.size != 2 || !displacedModifications.add(path)) return null
                    continue
                }
                if (kind != "CONFLICT (modify/delete)" && pathStages.keys == setOf(2, 3))
                    twoStageContents.add(path)
                MergeConflict(path, ours, theirs)
            }
            directorySplitConflict -> directoryRenameSplit(project, merge, tree, paths.singleOrNull() ?: return null)
                ?: return null
            "CONFLICT (rename/rename)", "CONFLICT (rename/delete)",
            "CONFLICT (directory rename suggested)", "CONFLICT (file/directory)" -> {
                val structure = structuralConflict(project, merge, tree, kind, paths, stages) ?: return null
                if (kind == "CONFLICT (file/directory)") {
                    val (temporary, root) = paths
                    if (displacedFiles.put(root, temporary to conflicts.size) != null) return null
                    if (stages[temporary]?.containsKey(1) == true) baseStagesAtDisplacedFiles.add(temporary)
                }
                structure
            }
            else -> return null
        }
        val consumed = paths.filter { it in stages }
        if (kind == directorySplitConflict) {
            if (consumed.isNotEmpty()) return null
        } else if (consumed.isEmpty() || consumed.any { !remaining.remove(it) }) return null
        val structure = conflict.structural
        if (structure != null) {
            structuralPaths += (structure.remove + structure.ours.keys + structure.theirs.keys).size
            if (structuralPaths > 256) return null
        }
        conflicts.add(conflict)
        if (conflicts.size > maxMergeConflicts) return null
    }
    for ((root, paths) in displacedRenames) {
        val (temporary, conflictIndex) = displacedFiles[root] ?: return null
        val structure = conflicts[conflictIndex].structural ?: return null
        val rename = validateDisplacedRename(project, merge, tree, paths, temporary, structure, stages) ?: return null
        if (rename.consumed.any { !remaining.remove(it) }) return null
        if (paths.size == 2 && !baseStagesAtDisplacedFiles.remove(temporary)) return null
        conflicts[conflictIndex] = conflicts[conflictIndex].copy(structural = rename.layout)
    }
    for ((destination, original) in competingAdditions) {
        if (destination !in twoStageContents) return null
        val index = conflicts.indexOfFirst { it.path == destination && it.structural == null }
        if (index < 0) return null
        val resolved = competingRenameDelete(project, merge, tree, original, conflicts[index]) ?: return null
        structuralPaths += resolved.roots.size
        if (structuralPaths > 256) return null
        conflicts[index] = resolved
        // A binary warning describes the same verified two-side structural choice.
        binaryPaths.remove(destination)
    }
    if (conflicts.isEmpty() || remaining.isNotEmpty() || displacedModifications != baseStagesAtDisplacedFiles ||
        binaryPaths.any { path -> conflicts.none { it.path == path && it.structural == null } }) return null
    val classified = conflicts.map { conflict ->
        if (conflict.path in binaryPaths) conflict.copy(binary = true) else conflict
    }
    return tree to (groupOverlappingConflicts(project, merge, tree, classified) ?: return null)
}

// Git preserves these paths through NUL-delimited output and quoted tree lookups.
// Keep line breaks out of paths the official editor may scan after applying the merge.
private fun isMergePath(path: String): Boolean =
    isProjectPath(path) && '\n' !in path && '\r' !in path
private fun withinMergePath(path: String, root: String): Boolean = path == root || path.startsWith("$root/")
private fun regularBlob(mode: String, oid: String): MergeBlob? =
    if ((mode == "100644" || mode == "100755") && objectIdPattern.matches(oid)) MergeBlob(mode, oid) else null

private data class DirectorySuggestion(
    val original: String,
    val destination: String,
    val blob: MergeBlob,
    val authoredByOurs: Boolean,
)

private data class StructuralMerge(
    val label: String,
    val roots: List<String>,
    val remove: Set<String>,
    val ours: Map<String, MergeBlob>,
    val theirs: Map<String, MergeBlob>,
    val suggestion: DirectorySuggestion? = null,
    val unclaimedEntries: Map<String, MergeBlob> = emptyMap(),
)

private fun groupOverlappingConflicts(
    project: String, merge: WorktreeMerge, tree: String, conflicts: List<MergeConflict>,
): List<MergeConflict>? {
    val groups = mutableListOf<List<MergeConflict>>()
    for (conflict in conflicts) {
        val overlapping = groups.filter { group ->
            group.any { prior ->
                conflict.roots.any { root ->
                    prior.roots.any { withinMergePath(root, it) || withinMergePath(it, root) }
                }
            }
        }
        groups.removeAll(overlapping)
        groups.add(overlapping.flatten() + conflict)
    }
    val combined = groups.map { group ->
        if (group.size == 1) {
            group.single().takeIf { it.structural?.unclaimedEntries?.isNotEmpty() != true } ?: return null
        } else coherentOverlap(project, merge, tree, group) ?: return null
    }
    return combined.takeIf { rows -> rows.map { it.path }.distinct().size == rows.size }
}

private fun coherentOverlap(
    project: String, merge: WorktreeMerge, tree: String, group: List<MergeConflict>,
): MergeConflict? {
    val key = group.filter { it.structural != null }.minWithOrNull(compareBy(
        { it.path.count { character -> character == '/' } }, { it.path },
    ))?.path ?: return null
    val paths = group.flatMap { it.roots }.distinct()
    val roots = paths.filter { path -> paths.none { it != path && withinMergePath(path, it) } }
    val ours = mergeEntries(project, merge.transport.commit, roots) ?: return null
    val theirs = mergeEntries(project, merge.incoming, roots) ?: return null
    val candidate = mergeEntries(project, tree, roots) ?: return null
    if (group.any { it.structural?.suggestion != null || it.structural?.unclaimedEntries?.isNotEmpty() == true })
        return coherentDirectorySuggestionOverlap(project, merge, group, roots, ours, theirs, candidate)
    // Each component must agree with the same complete layout from both tips. In particular,
    // a synthesized directory-rename destination cannot silently replace a real entry.
    for (conflict in group) {
        val structure = conflict.structural
        val expectedOurs = structure?.ours ?: conflict.ours?.let { mapOf(conflict.path to it) }.orEmpty()
        val expectedTheirs = structure?.theirs ?: conflict.theirs?.let { mapOf(conflict.path to it) }.orEmpty()
        if (ours.filterKeys { path -> conflict.roots.any { withinMergePath(path, it) } } != expectedOurs ||
            theirs.filterKeys { path -> conflict.roots.any { withinMergePath(path, it) } } != expectedTheirs) return null
    }
    val layout = StructuralMerge("Overlapping structural conflicts", roots, candidate.keys, ours, theirs)
    return MergeConflict(key, null, null, layout)
}

/**
 * Every extra entry in Git's proposed directory must come from a verified suggestion.
 * Preserve the new blob at its original path when choosing the file, or move it into
 * the directory when choosing that layout. The group has one indivisible side choice.
 */
private fun coherentDirectorySuggestionOverlap(
    project: String,
    merge: WorktreeMerge,
    group: List<MergeConflict>,
    roots: List<String>,
    ours: Map<String, MergeBlob>,
    theirs: Map<String, MergeBlob>,
    candidate: Map<String, MergeBlob>,
): MergeConflict? {
    val fileConflict = group.singleOrNull { it.structural?.label == "File / directory" } ?: return null
    val fileDirectory = fileConflict.structural ?: return null
    val suggestions = group.filter { it !== fileConflict }.map { it.structural?.suggestion ?: return null }
    val extras = fileDirectory.unclaimedEntries
    if (suggestions.isEmpty() || suggestions.size != extras.size ||
        suggestions.associate { it.destination to it.blob } != extras ||
        candidate.keys != fileDirectory.remove) return null
    // A virtual crisscross base cannot prove that a suggested move is a new addition.
    // Check the original and destination directly in every distinct real ancestor tree.
    val additions = suggestions.flatMap { listOf(it.original, it.destination) }.distinct().toTypedArray()
    if (merge.baseTrees.any { runGit(project, "ls-tree", "--full-tree", it, "--", *additions) != "" }) return null

    val fileIsOurs = fileConflict.path in fileDirectory.ours
    val fileLayout = if (fileIsOurs) ours else theirs
    val directoryLayout = (if (fileIsOurs) theirs else ours).toMutableMap()
    val originalEntries = suggestions.associate { it.original to it.blob }
    if (originalEntries.size != suggestions.size ||
        suggestions.any { suggestion ->
            suggestion.authoredByOurs != fileIsOurs ||
                fileLayout[suggestion.original] != suggestion.blob || suggestion.original in directoryLayout ||
                suggestion.destination in fileLayout || suggestion.destination in directoryLayout ||
                candidate[suggestion.destination] != suggestion.blob
        }) return null
    if (fileLayout != (if (fileIsOurs) fileDirectory.ours else fileDirectory.theirs) + originalEntries ||
        directoryLayout != (if (fileIsOurs) fileDirectory.theirs else fileDirectory.ours)) return null
    directoryLayout.putAll(extras)
    val directoryEntries = directoryLayout.entries.sortedBy { it.key }.associate { it.toPair() }
    val layout = StructuralMerge("File / directory + directory rename", roots, candidate.keys,
        if (fileIsOurs) fileLayout else directoryEntries, if (fileIsOurs) directoryEntries else fileLayout)
    return MergeConflict(fileConflict.path, null, null, layout)
}

private fun mergeEntries(project: String, tree: String, roots: List<String>): Map<String, MergeBlob>? {
    val output = runGit(project, "ls-tree", "-r", "--full-tree", tree, "--", *roots.toTypedArray()) ?: return null
    val lines = output.lineSequence().filter { it.isNotEmpty() }.toList()
    if (lines.size > 128) return null
    val entries = linkedMapOf<String, MergeBlob>()
    for (row in lines) {
        val fields = row.substringBefore('\t').split(' ')
        if (fields.size != 3 || fields[1] != "blob" || '\t' !in row) return null
        val path = decodeGitPath(row.substringAfter('\t'))?.takeIf(::isMergePath) ?: return null
        if (roots.none { withinMergePath(path, it) }) return null
        val blob = regularBlob(fields[0], fields[2]) ?: return null
        if (entries.put(path, blob) != null) return null
    }
    return entries
}

/**
 * A directory split supplies only the original directory name. Recognize two exact
 * layouts only when every checked ancestor agrees on the affected paths and exact
 * moves. New files stay at their authored paths in both layouts.
 */
private fun directoryRenameSplit(project: String, merge: WorktreeMerge, tree: String, root: String): MergeConflict? {
    val bases = merge.baseTrees
    val base = bases.firstOrNull() ?: return null
    val original = mergeEntries(project, base, listOf(root)) ?: return null
    if (original.size !in 2..16 || root in original) return null
    val local = mergeEntries(project, merge.transport.commit, listOf(root)) ?: return null
    val incoming = mergeEntries(project, merge.incoming, listOf(root)) ?: return null
    val localMoved = local.isEmpty()
    val other = if (localMoved) incoming else local
    if ((local.isNotEmpty() && incoming.isNotEmpty()) || original.any { (path, blob) -> other[path] != blob }) return null
    val additions = other - original.keys
    if (additions.isEmpty()) return null
    val mover = if (localMoved) merge.transport.commit else merge.incoming
    val staying = if (localMoved) merge.incoming else merge.transport.commit
    val moved = exactDirectoryMoves(project, base, mover, root, original) ?: return null
    val destinations = moved.keys.toList()
    // A crisscross's synthetic ancestor can hide differing source blobs. Use only
    // real ancestor trees as witnesses for the source, destinations and rename map.
    for (ancestor in bases) {
        if (mergeEntries(project, ancestor, destinations)?.isEmpty() != true) return null
        if (ancestor == base) continue
        if (mergeEntries(project, ancestor, listOf(root)) != original ||
            exactDirectoryMoves(project, ancestor, mover, root, original) != moved) return null
    }
    if (mergeEntries(project, staying, destinations)?.isEmpty() != true ||
        mergeEntries(project, mover, destinations) != moved) return null
    val roots = listOf(root) + destinations
    val split = moved + additions
    val candidate = mergeEntries(project, tree, roots) ?: return null
    if (candidate != split) return null
    return MergeConflict(root, null, null, StructuralMerge("Directory rename split", roots, candidate.keys,
        if (localMoved) split else other, if (localMoved) other else split))
}

private fun exactDirectoryMoves(
    project: String, base: String, mover: String, root: String, original: Map<String, MergeBlob>,
): Map<String, MergeBlob>? {
    val renames = runGit(project, "diff-tree", "-r", "--no-commit-id", "--name-status", "-l128",
        "--find-renames=100%", "--diff-filter=R", base, mover, "--") ?: return null
    val records = renames.lineSequence().filter { it.isNotEmpty() }.take(129).toList()
    if (records.size > 128) return null
    val moved = linkedMapOf<String, MergeBlob>()
    val claimed = mutableSetOf<String>()
    for (record in records) {
        val cells = record.split('\t')
        if (cells.size != 3 || cells[0] != "R100") return null
        val from = decodeGitPath(cells[1])?.takeIf(::isMergePath) ?: return null
        val blob = original[from] ?: continue
        val to = decodeGitPath(cells[2])?.takeIf(::isMergePath) ?: return null
        if ('/' !in to || withinMergePath(to, root) || withinMergePath(root, to) ||
            !claimed.add(from) || moved.put(to, blob) != null) return null
    }
    if (claimed != original.keys || moved.keys.map { it.substringBeforeLast('/') }.distinct().size < 2) return null
    val repeated = original.values.groupingBy { it }.eachCount().filterValues { it > 1 }.keys
    if (repeated.isNotEmpty() && !exactRepeatedMoveSet(project, base, mover, original, moved, repeated)) return null
    return moved
}

private fun exactRepeatedMoveSet(
    project: String, base: String, mover: String, original: Map<String, MergeBlob>,
    moved: Map<String, MergeBlob>, repeated: Set<MergeBlob>,
): Boolean {
    // Git can pair interchangeable blobs arbitrarily. The choice of pairing
    // doesn't affect the layouts only if every matching removal and addition
    // belongs to the proven split. An unrelated copy invalidates that proof.
    val diff = runGit(project, "diff-tree", "-r", "--no-commit-id", "--raw", "--no-abbrev",
        "--no-renames", "--diff-filter=AD", base, mover, "--") ?: return false
    val removed = mutableMapOf<String, MergeBlob>()
    val added = mutableMapOf<String, MergeBlob>()
    val rows = diff.lineSequence().filter { it.isNotEmpty() }.take(129).toList()
    if (rows.size > 128) return false
    for (row in rows) {
        if ('\t' !in row) return false
        val fields = row.substringBefore('\t').split(' ')
        if (fields.size != 5 || !fields[0].startsWith(':')) return false
        val (target, blob) = when (fields[4]) {
            "A" -> added to regularBlob(fields[1], fields[3])
            "D" -> removed to regularBlob(fields[0].drop(1), fields[2])
            else -> return false
        }
        if (blob == null || blob !in repeated) continue
        val path = decodeGitPath(row.substringAfter('\t'))?.takeIf(::isMergePath) ?: return false
        if (target.put(path, blob) != null) return false
    }
    return removed == original.filterValues { it in repeated } && added == moved.filterValues { it in repeated }
}

private fun structuralConflict(
    project: String, merge: WorktreeMerge, tree: String, kind: String, paths: List<String>,
    stages: Map<String, Map<Int, MergeBlob>>,
): MergeConflict? {
    if (paths.any { a -> paths.any { b -> a != b && withinMergePath(a, b) } }) return null
    val local = mergeEntries(project, merge.transport.commit, paths) ?: return null
    val incoming = mergeEntries(project, merge.incoming, paths) ?: return null
    val candidate = mergeEntries(project, tree, paths) ?: return null
    val label: String
    val key: String
    val ours: Map<String, MergeBlob>
    val theirs: Map<String, MergeBlob>
    var suggestion: DirectorySuggestion? = null
    var unclaimedEntries = emptyMap<String, MergeBlob>()
    when (kind) {
        "CONFLICT (rename/rename)" -> {
            if (paths.size != 3) return null
            val (basePath, oursPath, theirsPath) = paths
            if (local.keys != setOf(oursPath) || incoming.keys != setOf(theirsPath) ||
                local[oursPath] != stages[oursPath]?.get(2) || incoming[theirsPath] != stages[theirsPath]?.get(3) ||
                stages[basePath]?.keys != setOf(1) || stages[oursPath]?.keys != setOf(2) ||
                stages[theirsPath]?.keys != setOf(3) || candidate.keys != setOf(oursPath, theirsPath)) return null
            label = "Rename / rename"
            key = basePath
            ours = local
            theirs = incoming
        }
        "CONFLICT (rename/delete)" -> {
            if (paths.size != 2) return null
            val (renamed, original) = paths
            val blob = candidate[renamed] ?: return null
            val renamedFile = mapOf(renamed to blob)
            if (candidate != renamedFile || stages[renamed]?.get(1) == null) return null
            if (!(local == renamedFile && incoming.isEmpty() &&
                    stages[renamed]?.keys == setOf(1, 2) && stages[renamed]?.get(2) == blob ||
                    incoming == renamedFile && local.isEmpty() &&
                    stages[renamed]?.keys == setOf(1, 3) && stages[renamed]?.get(3) == blob)) return null
            label = "Rename / delete"
            key = original
            ours = local
            theirs = incoming
        }
        "CONFLICT (directory rename suggested)" -> {
            if (paths.size != 2) return null
            val (destination, original) = paths
            val blob = candidate[destination] ?: return null
            if (candidate.keys != setOf(destination) || stages[destination]?.size != 1) return null
            val stayed = mapOf(original to blob)
            val moved = mapOf(destination to blob)
            when {
                local == stayed && incoming.isEmpty() && stages[destination]?.get(2) == blob -> {
                    ours = stayed
                    theirs = moved
                }
                incoming == stayed && local.isEmpty() && stages[destination]?.get(3) == blob -> {
                    ours = moved
                    theirs = stayed
                }
                else -> return null
            }
            label = "Directory rename"
            key = original
            suggestion = DirectorySuggestion(original, destination, blob, ours == stayed)
        }
        "CONFLICT (file/directory)" -> {
            if (paths.size != 2) return null
            val (temporary, root) = paths
            val blob = candidate[temporary] ?: return null
            val temporaryStages = stages[temporary] ?: return null
            if (!temporary.startsWith("$root~")) return null
            val directory = candidate - temporary
            if (directory.isEmpty() || directory.keys.any { !it.startsWith("$root/") }) return null
            val file = mapOf(root to blob)
            val fileStage = when {
                local == file -> 2
                incoming == file -> 3
                else -> return null
            }
            val directoryTip = if (fileStage == 2) incoming else local
            if (directoryTip.isEmpty() || directoryTip.any { (path, entry) -> directory[path] != entry }) return null
            unclaimedEntries = directory - directoryTip.keys
            if (temporaryStages[fileStage] != blob ||
                temporaryStages.keys.any { it != 1 && it != fileStage }) return null
            label = "File / directory"
            key = root
            ours = local
            theirs = incoming
        }
        else -> return null
    }
    return MergeConflict(key, null, null,
        StructuralMerge(label, paths, candidate.keys, ours, theirs, suggestion, unclaimedEntries))
}

/** Preserve either exact layout where the other side independently occupies a deleted rename source's destination. */
private fun competingRenameDelete(
    project: String, merge: WorktreeMerge, tree: String, original: String, content: MergeConflict,
): MergeConflict? {
    val destination = content.path
    if (withinMergePath(original, destination) || withinMergePath(destination, original)) return null
    val ours = content.ours ?: return null
    val theirs = content.theirs ?: return null
    val paths = listOf(original, destination)
    val local = mapOf(destination to ours)
    val incoming = mapOf(destination to theirs)
    if (mergeEntries(project, merge.transport.commit, paths) != local ||
        mergeEntries(project, merge.incoming, paths) != incoming ||
        mergeEntries(project, tree, paths)?.keys != setOf(destination)) return null

    val ancestor = mergeEntries(project, merge.baseTrees.first(), paths) ?: return null
    val source = ancestor[original] ?: return null
    // The original must identify one unchanged rename, even under a virtual crisscross base.
    if (ancestor.size != 1 || (source == ours) == (source == theirs) ||
        merge.baseTrees.drop(1).any { mergeEntries(project, it, paths) != ancestor }) return null
    val layout = StructuralMerge("Rename / delete with competing addition", paths, setOf(destination), local, incoming)
    return MergeConflict(original, ours, theirs, layout)
}

private data class DisplacedRename(val layout: StructuralMerge, val consumed: List<String>)

private fun validateDisplacedRename(
    project: String, merge: WorktreeMerge, tree: String, paths: List<String>, temporary: String,
    layout: StructuralMerge, stages: Map<String, Map<Int, MergeBlob>>,
): DisplacedRename? {
    val original = if (paths.size == 2) paths[1] else paths[0]
    if (layout.roots.any { withinMergePath(original, it) || withinMergePath(it, original) }) return null
    // No extra source path may be removed or introduced by choosing the file/directory layout.
    if (!matchesMergePath(project, merge.transport.commit, original, null) ||
        !matchesMergePath(project, merge.incoming, original, null) ||
        !matchesMergePath(project, tree, original, null)) return null
    // A virtual base may reconcile conflicting originals. Require the stage-one blob and mode
    // to agree with the original at every real merge base before using this displaced layout.
    val temporaryStages = stages[temporary] ?: return null
    val consumed: List<String>
    val label: String
    if (paths.size == 2) {
        val baseBlob = temporaryStages[1] ?: return null
        if (temporaryStages.size != 2 || original in stages ||
            merge.baseTrees.any { !matchesMergePath(project, it, original, baseBlob) }) return null
        consumed = emptyList()
        label = "File / directory + rename / delete"
    } else {
        val root = layout.roots[1]
        val child = paths.drop(1).singleOrNull { it != root } ?: return null
        if (!withinMergePath(child, root)) return null
        val baseStages = stages[original] ?: return null
        val baseBlob = baseStages[1] ?: return null
        val ours = layout.ours[paths[1]] ?: return null
        val theirs = layout.theirs[paths[2]] ?: return null
        val (oursPath, theirsPath) = paths.drop(1).map { if (it == root) temporary else it }
        if (baseStages.size != 1 || stages[oursPath] != mapOf(2 to ours) || stages[theirsPath] != mapOf(3 to theirs) ||
            merge.baseTrees.any { !matchesMergePath(project, it, original, baseBlob) }) return null
        consumed = listOf(original, child)
        label = "File / directory + rename / rename"
    }
    return DisplacedRename(layout.copy(label = label, roots = layout.roots + original), consumed)
}

private fun matchesMergePath(project: String, treeish: String, path: String, blob: MergeBlob?): Boolean {
    val row = runGit(project, "ls-tree", "--full-tree", treeish, "--", path)?.trimEnd('\n') ?: return false
    return if (blob == null) row.isEmpty() else '\t' in row &&
        row.substringBefore('\t') == "${blob.mode} blob ${blob.oid}" &&
        decodeGitPath(row.substringAfter('\t')) == path
}

private fun resolveMergeTree(
    project: String, tree: String, conflicts: List<MergeConflict>, choices: Map<String, MergeChoice>,
): String? = memScoped {
    if (choices.keys != conflicts.map { it.path }.toSet()) return null
    // mkdtemp creates a private directory. Neither Git nor the resolver ever uses the real index here.
    val directory = mkdtemp("$project/.git/kotlin-merge-XXXXXX".cstr.getPointer(this))?.toKString() ?: return null
    val index = "$directory/index"
    val text = "$directory/content"
    try {
        if (runGit(project, "read-tree", tree, temporaryIndex = index) == null) return null
        for (conflict in conflicts) {
            val choice = choices.getValue(conflict.path)
            val structure = conflict.structural
            if (structure != null) {
                val side = choice as? MergeChoice.Side ?: return null
                val selected = if (side.ours) structure.ours else structure.theirs
                for (path in structure.remove) {
                    if (runGit(project, "update-index", "--force-remove", "--", path, temporaryIndex = index) == null) return null
                }
                for ((path, blob) in selected) {
                    if (runGit(project, "update-index", "--add", "--cacheinfo", blob.mode, blob.oid, path,
                            temporaryIndex = index) == null) return null
                }
                continue
            }
            val selected = when (choice) {
                is MergeChoice.Side -> if (choice.ours) conflict.ours else conflict.theirs
                is MergeChoice.Text -> {
                    val original = editableMergeText(project, tree, conflict) ?: return null
                    if (original.requiresExactText != choice.preserveBytes) return null
                    if (!choice.preserveBytes) {
                        val ending = mergeLineEnding(choice.text) ?: return null
                        if (ending != MergeLineEnding.NONE && ending != original.ending) return null
                    }
                    if (!writeTextFile(text, choice.text)) return null
                    val oid = runGit(project, "hash-object", "-w", "--no-filters", "--", text)
                        ?.trim()?.takeIf(objectIdPattern::matches) ?: return null
                    if (runGit(project, "cat-file", "-s", oid)?.trim()?.toIntOrNull() !=
                        choice.text.encodeToByteArray().size) return null
                    MergeBlob(original.mode, oid)
                }
            }
            val query = if (selected == null) {
                listOf("update-index", "--force-remove", "--", conflict.path)
            } else listOf("update-index", "--add", "--cacheinfo", selected.mode, selected.oid, conflict.path)
            if (runGit(project, *query.toTypedArray(), temporaryIndex = index) == null) return null
        }
        runGit(project, "write-tree", temporaryIndex = index)?.trim()?.takeIf(objectIdPattern::matches)
    } finally {
        unlink(text)
        unlink("$index.lock")
        unlink(index)
        rmdir(directory)
    }
}

private fun publicMergeResolution(
    instance: GDExtensionClassInstancePtr?, remote: String?, value: GDExtensionConstVariantPtr?,
): List<Pair<String, CValue>> {
    val refused = listOf<Pair<String, CValue>>("ok" to CValue.Flag(false))
    val project = editorProject(instance) ?: return refused
    val resolution = parseMergeResolution(value) ?: return refused
    if (remote == null) return refused
    var result = refused
    val preview = resolution.local.isEmpty()
    val completed = gitWrite(project, "worktree conflict resolution") {
        val merge = prepareDivergedMerge(project, remote, resolution.takeUnless { preview }) ?: return@gitWrite false
        val (tree, conflicts) = conflictPaths(project, merge) ?: return@gitWrite false
        if (preview) {
            result = listOf("ok" to CValue.Flag(true), "applied" to CValue.Flag(false),
                "local" to CValue.Text(merge.transport.commit), "incoming" to CValue.Text(merge.incoming),
                "conflicts" to vcsRows(previewMergePaths(project, tree, conflicts)))
            true
        } else {
            val resolved = resolveMergeTree(project, tree, conflicts, resolution.choices) ?: return@gitWrite false
            installDivergedMerge(project, remote, merge, resolved)
        }
    }
    if (completed && !preview) {
        EditorInterface.getResourceFilesystem()?.scan()
        report("KotlinGitStatus resolved authorized divergent branch")
        return listOf("ok" to CValue.Flag(true), "applied" to CValue.Flag(true))
    }
    return result
}

private fun previewMergePaths(project: String, tree: String, conflicts: List<MergeConflict>): List<CValue> {
    var remaining = 256_000
    return conflicts.map { conflict ->
        val editable = editableMergeText(project, tree, conflict)
        val text = editable?.body?.takeIf { it.encodeToByteArray().size <= minOf(remaining, 64_000) }
        if (text != null) remaining -= text.encodeToByteArray().size
        CValue.Entries(buildList {
            add("path" to CValue.Text(conflict.path))
            add("ours" to CValue.Text(conflict.ours?.oid.orEmpty()))
            add("theirs" to CValue.Text(conflict.theirs?.oid.orEmpty()))
            add("can_edit" to CValue.Flag(editable != null))
            if (text != null) {
                add("merge_text" to CValue.Text(text))
                if (editable?.requiresExactText == true) add("exact_text_required" to CValue.Flag(true))
            }
            conflict.structural?.let { structure ->
                add("structure" to CValue.Text(structure.label))
                add("ours_paths" to CValue.Items(structure.ours.keys.map { CValue.Text(it) }))
                add("theirs_paths" to CValue.Items(structure.theirs.keys.map { CValue.Text(it) }))
            }
        })
    }
}

private enum class MergeLineEnding { NONE, LF, CRLF }

private fun mergeLineEnding(text: String): MergeLineEnding? {
    if ('\r' !in text) return if ('\n' in text) MergeLineEnding.LF else MergeLineEnding.NONE
    if (text.replace("\r\n", "").any { it == '\r' || it == '\n' }) return null
    return MergeLineEnding.CRLF
}

private data class EditableMergeText(val body: String, val ending: MergeLineEnding?, val mode: String) {
    val requiresExactText: Boolean get() = ending == null
}

// Read the template and both sides losslessly before offering either editing mode.
private fun editableMergeText(project: String, tree: String, conflict: MergeConflict): EditableMergeText? {
    if (conflict.structural != null) return null
    val ours = conflict.ours ?: return null
    val theirs = conflict.theirs ?: return null
    if (conflict.binary || ours.mode != theirs.mode) return null
    val oid = runGit(project, "rev-parse", "--verify", "$tree:${conflict.path}")?.trim()?.takeIf(objectIdPattern::matches)
        ?: return null
    val template = readMergeTextBlob(project, oid) ?: return null
    var ending = mergeLineEnding(template)
    // Git can append a newline around a conflict marker. Check the original blobs too
    // so a trailing bare CR cannot be mistaken for the first half of a CRLF pair.
    for (side in listOf(ours, theirs)) {
        val body = readMergeTextBlob(project, side.oid) ?: return null
        val originalEnding = mergeLineEnding(body)
        if (originalEnding != MergeLineEnding.NONE && originalEnding != ending) ending = null
    }
    return EditableMergeText(template, ending, ours.mode)
}

private fun readMergeTextBlob(project: String, oid: String): String? {
    val size = runGit(project, "cat-file", "-s", oid)?.trim()?.toIntOrNull()?.takeIf { it in 0..maxMergeTextBytes }
        ?: return null
    val text = runGit(project, "cat-file", "blob", oid) ?: return null
    return text.takeIf { it.encodeToByteArray().size == size && '\u0000' !in it && '\ufffd' !in it }
}

private fun gitMergeResolutionCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    count: GDExtensionInt,
    result: GDExtensionVariantPtr?,
    error: CPointer<GDExtensionCallError>?,
) {
    val remote = if (count == 2L) args?.get(0) else null
    val value = if (count == 2L) args?.get(1) else null
    if (result == null) return
    if (count != 2L || strictGitString(remote) == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
        error?.pointed?.apply {
            this.error = when {
                count < 2L -> GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS
                count > 2L -> GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS
                else -> GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT
            }
            argument = if (strictGitString(remote) == null) 0 else 1
            expected = when {
                count != 2L -> 2
                argument == 0 -> GDEXTENSION_VARIANT_TYPE_STRING.toInt()
                else -> GDEXTENSION_VARIANT_TYPE_DICTIONARY.toInt()
            }
        }
        return
    }
    val copy = Gd.variantNewCopy ?: return
    memScoped {
        val dictionary = CValue.Entries(publicMergeResolution(instance, strictGitString(remote), value)).build(this) ?: return
        try {
            copy.invoke(result, dictionary.pointer)
        } finally {
            dictionary.destroy()
        }
    }
}

private fun gitMergeResolutionPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    result: GDExtensionTypePtr?,
) {
    if (result == null) return
    val value = args?.get(1) ?: return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return
    memScoped {
        val slot = VariantSlot.uninitialized(this)
        toVariant.invoke(slot.pointer, value)
        try {
            fillDictionary(result, publicMergeResolution(instance, stringFromSlot(args?.get(0)), slot.pointer))
        } finally {
            slot.destroy()
        }
    }
}

private fun installFastForward(project: String, commit: String): Boolean =
    runGit(project, "-c", "submodule.recurse=false", "merge", "--ff-only", "--no-edit",
        "--no-autostash", "--no-overwrite-ignore", commit) != null

private fun safeMergeConfig(project: String): Boolean =
    runGit(project, "config", "--list", "--name-only")?.lineSequence()?.none {
        // The temporary tree must use Git's built-in drivers, with no configured merge commands.
        it.startsWith("merge.") || it.startsWith("branch.") && it.endsWith(".mergeoptions")
    } == true

private fun cleanPullBranch(project: String, transport: GitTransport): Boolean =
    runGit(project, "symbolic-ref", "-q", "HEAD")?.trim() == transport.branchRef &&
        runGit(project, "rev-parse", "--verify", "HEAD")?.trim() == transport.commit &&
        runGit(project, "status", "--porcelain=v1", "--untracked-files=no", "--ignore-submodules=none") == ""
