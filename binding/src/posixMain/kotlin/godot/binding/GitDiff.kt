package godot.binding

/** The nested TypedArray<Dictionary> shapes consumed by the pinned EditorVCSInterface. */
internal data class GitHunk(
    val oldStart: Int, val newStart: Int, val oldCount: Int, val newCount: Int, val lines: List<CValue>,
) {
    fun value() = CValue.Entries(listOf(
        "old_start" to CValue.Number(oldStart.toLong()), "new_start" to CValue.Number(newStart.toLong()),
        "old_lines" to CValue.Number(oldCount.toLong()), "new_lines" to CValue.Number(newCount.toLong()),
        "diff_lines" to vcsRows(lines),
    ))
}

private fun gitLine(old: Int, new: Int, text: String, status: Char) = CValue.Entries(listOf(
    "old_line_no" to CValue.Number(old.toLong()), "new_line_no" to CValue.Number(new.toLong()),
    "content" to CValue.Text(text), "status" to CValue.Text(status.toString()),
))

private const val noFinalNewline = "\\ No newline at end of file"

// The label after the second @@ is source text. Only the numeric header is structural.
private val header = Regex("^@@ -(\\d+)(?:,(\\d+))? \\+(\\d+)(?:,(\\d+))? @@(?: |$)")

private data class ParsedPatchLine(val old: Int, val new: Int, val content: String, val status: Char, val noNewline: Boolean)

private val trailingEditorWhitespace = setOf(' ', '\t', '\r')

// The native Git panel strips trailing whitespace from each row. Keep the affected
// hunk readable and distinguish an actual whitespace suffix from a literal escape.
private fun editorDiffText(text: String): String = buildString {
    val lastVisible = text.indexOfLast { it !in trailingEditorWhitespace }
    text.forEachIndexed { index, character ->
        when {
            character == '\\' -> append("\\\\")
            index <= lastVisible -> append(character)
            character == ' ' -> append("\\x20")
            character == '\t' -> append("\\t")
            character == '\r' -> append("\\r")
        }
    }
}

internal fun gitPatch(patch: String, commitHistory: Boolean, editorPresentation: Boolean = false): List<CValue>? {
    val retainMetadata = commitHistory || editorPresentation
    val files = ArrayList<CValue>()
    var oldFile: String? = null
    var newFile: String? = null
    var previousPath: String? = null
    var resultPath: String? = null
    var fileHeader = ""
    var added = false
    var deleted = false
    var metadataChanged = false
    val hunks = ArrayList<CValue>()
    fun finishFile(): Boolean {
        if ((previousPath == null) != (resultPath == null)) return false
        if (previousPath != null && oldFile != null && previousPath != oldFile) return false
        if (resultPath != null && newFile != null && resultPath != newFile) return false
        var from = oldFile ?: previousPath
        var to = newFile ?: resultPath
        if (retainMetadata && from == null && to == null && metadataChanged) {
            val path = samePatchPath(fileHeader) ?: return false
            from = if (added) "/dev/null" else path
            to = if (deleted) "/dev/null" else path
        }
        if (from != null && to != null) {
            // Godot titles displayed entries with new_file, including deletions.
            val title = if (retainMetadata && to == "/dev/null") from else to
            files.add(CValue.Entries(listOf(
                "old_file" to CValue.Text(from), "new_file" to CValue.Text(title),
                "diff_hunks" to vcsRows(hunks.toList()),
            )))
        }
        hunks.clear()
        oldFile = null
        newFile = null
        previousPath = null
        resultPath = null
        added = false
        deleted = false
        metadataChanged = false
        return true
    }

    val lines = patch.removeSuffix("\n").split('\n')
    var index = 0
    while (index < lines.size) {
        val line = lines[index++]
        when {
            line.startsWith("diff --git ") -> {
                if (!finishFile()) return null
                fileHeader = line.removePrefix("diff --git ")
            }
            line.startsWith("new file mode ") -> {
                added = true
                metadataChanged = true
            }
            line.startsWith("deleted file mode ") -> {
                deleted = true
                metadataChanged = true
            }
            line.startsWith("new mode ") ||
                (line.startsWith("Binary files ") && line.endsWith(" differ")) -> metadataChanged = true
            line.startsWith("rename from ") -> previousPath = decodeGitPath(line.removePrefix("rename from ")) ?: return null
            line.startsWith("rename to ") -> resultPath = decodeGitPath(line.removePrefix("rename to ")) ?: return null
            line.startsWith("copy from ") -> previousPath = decodeGitPath(line.removePrefix("copy from ")) ?: return null
            line.startsWith("copy to ") -> resultPath = decodeGitPath(line.removePrefix("copy to ")) ?: return null
            line.startsWith("--- ") -> oldFile = patchPath(line.substring(4), "a/") ?: return null
            line.startsWith("+++ ") -> newFile = patchPath(line.substring(4), "b/") ?: return null
            line.startsWith("@@ ") -> {
                val fields = header.find(line)?.groupValues ?: return null
                val from = fields[1].toIntOrNull() ?: return null
                val removed = fields[2].ifEmpty { "1" }.toIntOrNull() ?: return null
                val to = fields[3].toIntOrNull() ?: return null
                val added = fields[4].ifEmpty { "1" }.toIntOrNull() ?: return null
                if (oldFile == null || newFile == null) return null
                val rows = ArrayList<ParsedPatchLine>()
                var consumedOld = 0
                var consumedNew = 0
                while (consumedOld < removed || consumedNew < added) {
                    val raw = lines.getOrNull(index++) ?: return null
                    val status = raw.firstOrNull() ?: return null
                    val old = if (status == '+') -1 else from + consumedOld++
                    val new = if (status == '-') -1 else to + consumedNew++
                    if (status !in " +-" || consumedOld > removed || consumedNew > added) return null
                    val noNewline = lines.getOrNull(index) == noFinalNewline
                    if (noNewline) index++
                    rows.add(ParsedPatchLine(old, new, raw.substring(1), status, noNewline))
                }
                val escape = editorPresentation && rows.any { it.content.lastOrNull() in trailingEditorWhitespace }
                val changes = rows.map { row ->
                    val content = if (escape) editorDiffText(row.content) else row.content
                    // Godot displays only numbered rows. Keep the marker with the affected side.
                    val text = if (row.noNewline && retainMetadata) {
                        "$content\n$noFinalNewline\n"
                    } else content
                    gitLine(row.old, row.new, text, row.status)
                }
                hunks.add(GitHunk(from, to, removed, added, changes).value())
            }
        }
    }
    if (!finishFile()) return null
    return files
}

private fun samePatchPath(header: String): String? {
    // With fixed a/ and b/ prefixes, the two encodings of a single path have equal
    // length, including quotes. Spaces inside either name cannot be the separator.
    val middle = header.length / 2
    if (header.length % 2 != 1 || header[middle] != ' ') return null
    val before = patchPath(header.substring(0, middle), "a/") ?: return null
    val after = patchPath(header.substring(middle + 1), "b/") ?: return null
    return before.takeIf { it == after && it != "/dev/null" }
}

private fun patchPath(raw: String, prefix: String): String? {
    // Git can suffix an unquoted header path with a tab when it contains spaces.
    val path = decodeGitPath(raw.substringBefore('\t')) ?: return null
    if (path == "/dev/null") return path
    return path.takeIf { it.startsWith(prefix) }?.removePrefix(prefix)
}

private const val maxDiffTextLength = 256_000
private const val maxDiffChangedRows = 8192

private fun diffTextLines(text: String): List<String> {
    if (text.isEmpty()) return emptyList()
    val lines = text.split('\n')
    return if (text.endsWith('\n')) lines.dropLast(1) else lines
}

/** Render a granted untracked text file in the native Git panel. */
internal fun gitUntrackedPreview(text: String): List<CValue>? {
    if (text.length > maxDiffTextLength || '\u0000' in text) return null
    val lines = diffTextLines(text)
    if (lines.isEmpty()) return emptyList()
    if (lines.size > maxDiffChangedRows) return null
    val escape = lines.any { it.lastOrNull() in trailingEditorWhitespace }
    val rows = lines.mapIndexed { index, line ->
        val content = if (escape) editorDiffText(line) else line
        val display = if (index == lines.lastIndex && !text.endsWith('\n')) {
            "$content\n$noFinalNewline\n"
        } else content
        gitLine(-1, index + 1, display, '+')
    }
    return listOf(GitHunk(0, 1, 0, rows.size, rows).value())
}

/** Compare the indexed file to the unsaved editor buffer, with bounded allocation and no worktree writes. */
internal fun gitBufferDiff(before: String, after: String): List<CValue>? {
    if (before == after) return emptyList()
    if (before.length > maxDiffTextLength || after.length > maxDiffTextLength || '\u0000' in before || '\u0000' in after) return null
    val indexed = diffTextLines(before)
    val buffer = diffTextLines(after)
    val changedFinalNewline = before.endsWith('\n') != after.endsWith('\n')
    val indexedUnterminated = if (before.endsWith('\n')) -1 else indexed.lastIndex
    val bufferUnterminated = if (after.endsWith('\n')) -1 else buffer.lastIndex
    fun terminatorDiffers(oldLine: Int, newLine: Int): Boolean =
        (oldLine == indexedUnterminated) != (newLine == bufferUnterminated)
    val maxCells = 1_000_000L
    var leading = 0
    var oldEnd = indexed.size
    var newEnd = buffer.size
    if ((oldEnd + 1L) * (newEnd + 1) > maxCells) {
        // Keep the existing alignment for small diffs. For larger ones, put only
        // the unmatched window in the matrix and carry its original line offset.
        while (leading < oldEnd && leading < newEnd && indexed[leading] == buffer[leading]) {
            if (terminatorDiffers(leading, leading)) break
            leading++
        }
        if (!changedFinalNewline) {
            while (oldEnd > leading && newEnd > leading && indexed[oldEnd - 1] == buffer[newEnd - 1]) {
                oldEnd--
                newEnd--
            }
        }
    }
    val old = indexed.subList(leading, oldEnd)
    val new = buffer.subList(leading, newEnd)
    // Each unmatched line on the longer side requires at least one changed row.
    if (kotlin.math.abs(old.size - new.size) > maxDiffChangedRows) return null
    val stride = new.size + 1
    val cells = (old.size + 1L) * stride
    val lengths = if (cells <= maxCells) IntArray(cells.toInt()) else null
    val matches = if (lengths == null) boundedBufferMatches(old, new, maxCells) else null
    if (lengths == null && matches == null) {
        // The editor can still display an exact replacement of the unmatched window. Cap its
        // number of rows independently of the text-size limit to bound Godot Variant allocations.
        val rowCount = old.size + new.size
        if (rowCount > maxDiffChangedRows) return null
        val replacement = ArrayList<CValue>(rowCount)
        old.forEachIndexed { index, line -> replacement.add(gitLine(leading + index + 1, -1, line, '-')) }
        new.forEachIndexed { index, line -> replacement.add(gitLine(-1, leading + index + 1, line, '+')) }
        return listOf(GitHunk(leading + if (old.isEmpty()) 0 else 1, leading + if (new.isEmpty()) 0 else 1,
            old.size, new.size, replacement).value())
    }
    if (lengths != null) {
        for (i in old.indices.reversed()) for (j in new.indices.reversed()) {
            val offset = i * stride + j
            lengths[offset] = if (old[i] == new[j]) 1 + lengths[offset + stride + 1]
                else maxOf(lengths[offset + stride], lengths[offset + 1])
        }
    }

    val hunks = ArrayList<CValue>()
    val changes = ArrayList<CValue>()
    var i = 0
    var j = 0
    var startI = 0
    var startJ = 0
    fun finishHunk() {
        if (changes.isEmpty()) return
        val removed = i - startI
        val added = j - startJ
        hunks.add(GitHunk(leading + startI + if (removed > 0) 1 else 0, leading + startJ + if (added > 0) 1 else 0,
            removed, added, changes.toList()).value())
        changes.clear()
    }
    var changedRows = 0
    while (i < old.size || j < new.size) {
        if (i < old.size && j < new.size && (matches?.let { it[i] == j } ?: (old[i] == new[j]))) {
            finishHunk()
            startI = i
            startJ = j
            // The same text can move between a final and interior line when other lines are added or removed.
            if (terminatorDiffers(leading + i, leading + j)) {
                changedRows += 2
                if (changedRows > maxDiffChangedRows) return null
                changes.add(gitLine(leading + i + 1, -1, old[i], '-'))
                changes.add(gitLine(-1, leading + j + 1, new[j], '+'))
            }
            i++
            j++
            finishHunk()
            startI = i
            startJ = j
        } else if (i < old.size && (j == new.size ||
                (matches?.let { it[i] < 0 } ?: (lengths!![(i + 1) * stride + j] >= lengths[i * stride + j + 1])))) {
            changedRows += 1
            if (changedRows > maxDiffChangedRows) return null
            changes.add(gitLine(leading + i + 1, -1, old[i], '-'))
            i++
        } else {
            changedRows += 1
            if (changedRows > maxDiffChangedRows) return null
            changes.add(gitLine(-1, leading + j + 1, new[j], '+'))
            j++
        }
    }
    finishHunk()
    return hunks
}

/**
 * A bounded Myers search for sparse edits outside the matrix budget.
 * Each frontier stores the furthest old position reached on each diagonal.
 */
private fun boundedBufferMatches(old: List<String>, new: List<String>, comparisonBudget: Long): IntArray? {
    val maxEdits = 128
    val offset = maxEdits + 1
    if (kotlin.math.abs(old.size - new.size) > maxEdits) return null
    val frontier = IntArray(offset * 2 + 1)
    val history = ArrayList<IntArray>()
    var remaining = comparisonBudget

    fun insert(previous: IntArray, diagonal: Int, distance: Int): Boolean =
        diagonal == -distance || (diagonal != distance && previous[offset + diagonal - 1] < previous[offset + diagonal + 1])

    for (distance in 0..maxEdits) {
        history.add(frontier.copyOf())
        for (diagonal in -distance..distance step 2) {
            val slot = offset + diagonal
            var x = if (insert(frontier, diagonal, distance)) frontier[slot + 1] else frontier[slot - 1] + 1
            var y = x - diagonal
            while (x < old.size && y < new.size) {
                if (remaining-- == 0L) return null
                if (old[x] != new[y]) break
                x++
                y++
            }
            frontier[slot] = x
            if (x != old.size || y != new.size) continue

            val matches = IntArray(old.size) { -1 }
            for (step in distance downTo 0) {
                val current = x - y
                val previous = history[step]
                val previousDiagonal = if (insert(previous, current, step)) current + 1 else current - 1
                val previousX = if (step == 0) 0 else previous[offset + previousDiagonal]
                val previousY = if (step == 0) 0 else previousX - previousDiagonal
                while (x > previousX && y > previousY) {
                    matches[--x] = --y
                }
                x = previousX
                y = previousY
            }
            return matches
        }
    }
    return null
}
