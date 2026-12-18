package godot.binding

internal data class CompletionTarget(
    val prefix: String,
    val receiver: List<String>?,
    val before: String,
    val safeCall: Boolean = false,
    val compilerSource: String? = null,
    val compilerLookup: CompilerLookup? = null,
    val compilerOnlyCompletion: Boolean = false,
    val editRange: CompletionEditRange? = null,
)
internal data class CompletionEditRange(val line: Int, val start: Int, val end: Int)
internal data class CompilerLookup(
    val start: Int,
    val end: Int,
    val symbol: String,
    val row: Int,
    val column: Int,
    val callableReference: Boolean = false,
    val inStringTemplate: Boolean = false,
)
internal data class CompletionLocation(val path: String, val line: Int)

private val engineSupportsCompletionEditRange by lazy {
    godot.api.ClassDB.classHasMethod(godot.scripting.StringName("CodeEdit"),
        godot.scripting.StringName("supports_single_line_completion_edits"))
}

private fun completionEditRange(code: String, start: Int, end: Int): CompletionEditRange {
    val lineStart = code.lastIndexOf('\n', start - 1) + 1
    val from = code.substring(lineStart, start).count { !it.isLowSurrogate() }
    val width = code.substring(start, end).count { it != '\uFFFF' && !it.isLowSurrogate() }
    return CompletionEditRange(code.take(lineStart).count { it == '\n' }, from, from + width)
}

/**
 * Identify a bare symbol or a single receiver followed by a dot. The lexer masks comments and literals while keeping
 * their offsets so text inside them cannot supply a receiver, declaration or lookup location.
 */
internal fun completionTarget(code: String, symbol: String? = null, qualifiedLookup: Boolean = false,
                              helperRanges: Boolean = false): CompletionTarget? {
    val supportsCompletionEditRange = helperRanges || engineSupportsCompletionEditRange
    val caret = code.indexOf('\uFFFF')
    if (caret < 0 || caret > 256_000) return null
    val canCompile = code.length <= 256_000 && COMPILER_COMPLETION_MARKER !in code &&
        RECEIVER_ARGUMENT_MARKER !in code &&
        CALLABLE_REFERENCE_COMPLETION_MARKER !in code && BARE_EXPRESSION_COMPLETION_MARKER !in code &&
        ANNOTATION_COMPLETION_MARKER !in code && QUOTED_ARGUMENT_COMPLETION_MARKER !in code &&
        TEMPLATE_MEMBER_COMPLETION_MARKER !in code
    if (symbol != null || canCompile) {
        val lineStart = code.lastIndexOf('\n', caret - 1) + 1
        val lastBacktick = code.lastIndexOf('`', caret - 1)
        if (lastBacktick >= lineStart && code.length <= 256_000 && !code.contains(COMPILER_COMPLETION_MARKER)) {
            val closing = code.indexOf('`', caret + 1)
            if (closing > caret && code.substring(caret + 1, closing).none { it == '\n' || it == '\r' }) {
                val lexer = KotlinEditorSource(code.substring(0, closing + 1), caret)
                val masked = lexer.mask()
                val token = lastBacktick..closing
                // Truncating a braced string at the token leaves its interpolation open.
                // Require the whole buffer to prove that this token is in template code.
                val inTemplate = masked == null && lexer.escapedIdentifier == token &&
                    KotlinEditorSource(code, caret).lookupInEscapedTemplate(token)
                if (lexer.escapedIdentifier == token && (masked != null || inTemplate)) {
                    val name = code.substring(lastBacktick + 1, caret) + code.substring(caret + 1, closing)
                    if (name.isEmpty()) return null
                    if (symbol == null) {
                        if (masked == null || !isQuotedArgumentLabel(name)) return null
                        val before = masked.substring(0, lastBacktick).trimEnd()
                        val after = KotlinEditorSource(code.substring(closing + 1)).mask()?.trimStart()
                        if ((!before.endsWith('(') && !before.endsWith(',')) ||
                            after == null || !after.startsWith('=') || after.startsWith("==")) return null
                        val prefix = code.substring(lastBacktick + 1, caret).takeLastWhile(Char::isQuotedArgumentWordPart)
                        if (prefix.isEmpty()) return null
                        val start = caret - prefix.length
                        val end = if (supportsCompletionEditRange) {
                            caret + 1 + code.substring(caret + 1, closing).takeWhile(Char::isQuotedArgumentWordPart).length
                        } else caret + 1
                        // The compiler still proves the entire authored call. Remove just the replaceable word
                        // suffix when CodeEdit can replace it and keep both backticks and later words intact.
                        val source = code.substring(0, start) + QUOTED_ARGUMENT_COMPLETION_MARKER + code.substring(end)
                        val range = if (supportsCompletionEditRange) completionEditRange(code, start, end) else null
                        return CompletionTarget(prefix, null, before, compilerSource = source,
                            compilerOnlyCompletion = true, editRange = range)
                    }
                    // CodeEdit may report a word within the escaped identifier instead of its whole name.
                    val position = caret - lastBacktick - 1
                    var first = position
                    var last = position
                    while (first > 0 && name[first - 1].isIdentifierPart()) first--
                    while (last < name.length && name[last].isIdentifierPart()) last++
                    if (symbol != name && symbol != "`$name`" &&
                        (first == last || symbol != name.substring(first, last))) return null
                    val lookup = CompilerLookup(lastBacktick, closing, name,
                        code.take(lineStart).count { it == '\n' },
                        code.substring(lineStart, caret).count { !it.isLowSurrogate() },
                        callableReference = masked?.substring(0, lastBacktick)?.trimEnd()?.endsWith("::") == true,
                        inStringTemplate = inTemplate)
                    return CompletionTarget(name, null, "", compilerSource = code.removeRange(caret, caret + 1),
                        compilerLookup = lookup)
                }
            }
        }
    }
    var start = caret
    var end = caret + 1
    while (start > 0 && code[start - 1].isIdentifierPart()) start--
    while (end < code.length && code[end].isIdentifierPart()) end++
    val identifier = code.substring(start, caret) + code.substring(caret + 1, end)
    if (identifier.firstOrNull()?.isDigit() == true || (identifier.isEmpty() && symbol != null)) return null
    val interiorCompletion = symbol == null && end != caret + 1
    if (interiorCompletion && (!canCompile || start == caret || !supportsCompletionEditRange)) return null
    if (symbol != null && symbol != identifier) return null

    val masked = KotlinEditorSource(code.substring(0, end)).mask()
    if (masked?.get(caret) != '\uFFFF' && symbol == null && canCompile && start < caret && code.lastIndexOf('$', start - 1) >= 0 &&
        supportsCompletionEditRange) {
        val entry = KotlinEditorSource(code, caret).simpleCompletionEntry()
        if (entry != null && entry.start == start && entry.end == end) {
            val prefix = code.substring(start, caret)
            val after = if (entry.missingQuoteAt != null) {
                code.substring(end, entry.missingQuoteAt) + "\"" + code.substring(entry.missingQuoteAt)
            } else code.substring(end)
            val marker = if (entry.member) TEMPLATE_MEMBER_COMPLETION_MARKER else BARE_EXPRESSION_COMPLETION_MARKER
            val source = if (entry.braced) code.substring(0, start) + marker + after
            else code.substring(0, start) + "{" + marker + "}" + after
            return CompletionTarget(prefix, null, "", compilerSource = source, compilerOnlyCompletion = true,
                editRange = completionEditRange(code, start, end))
        }
    }

    if (masked?.get(caret) != '\uFFFF') {
        // Keep template text masked for completion and the generated-table lookup.
        // An explicit symbol can use its exact compiler offset in a Kotlin string entry.
        if (symbol == null || !canCompile || !KotlinEditorSource(code, caret).lookupInStringTemplate()) return null
        val lineStart = code.lastIndexOf('\n', caret - 1) + 1
        val lookup = CompilerLookup(start, end - 1, symbol, code.take(lineStart).count { it == '\n' },
            code.substring(lineStart, caret).count { !it.isLowSurrogate() }, inStringTemplate = true)
        return CompletionTarget(identifier, null, "", compilerSource = code.removeRange(caret, caret + 1),
            compilerLookup = lookup)
    }
    val prefix = if (interiorCompletion) code.substring(start, caret) else identifier
    val editRange = if (interiorCompletion) completionEditRange(code, start, end) else null
    val before = masked.substring(0, start).trimEnd()
    val emptyReceiver = identifier.isEmpty()
    if (emptyReceiver && (!before.endsWith('.') || before.endsWith("..") || !canCompile)) return null
    val callableReference = before.endsWith("::")
    val labelLookup = symbol != null && before.hasLookupLabel()
    val annotation = before.endsWith('@') && !labelLookup
    val marker = when {
        annotation -> before.lastIndex
        symbol == null && before.endsWith(':') -> before.lastIndexOf('@')
        else -> -1
    }
    val useSite = marker >= 0 && before.substring(marker + 1) in annotationUseSites
    val dottedAnnotation = symbol == null && before.endsWith('.') && before.hasQualifiedAnnotation()
    if (annotation || dottedAnnotation || (useSite && symbol == null)) {
        if (interiorCompletion) return null
        val previous = before.getOrNull(marker - 1)
        if (previous?.isIdentifierPart() == true || previous == '`') return null
        if (symbol == null) {
            if (!canCompile) return null
            val source = code.substring(0, start) + ANNOTATION_COMPLETION_MARKER + code.substring(end)
            return CompletionTarget(identifier, null, before, compilerSource = source, compilerOnlyCompletion = true)
        }
    }
    if (callableReference && symbol == null) {
        if (interiorCompletion) return null
        if (!canCompile) return null
        val source = code.substring(0, start) + CALLABLE_REFERENCE_COMPLETION_MARKER + code.substring(end)
        return CompletionTarget(identifier, null, before, compilerSource = source, compilerOnlyCompletion = true)
    }
    val suffix = code.substring(end)
    val next = suffix.trimStart()
    val trailingLambda = symbol == null && suffix.hasAuthoredTrailingLambda()
    if (emptyReceiver && (next.startsWith('.') || next.startsWith('(') || trailingLambda)) return null
    // Explicit symbol navigation also resolves bare imported properties. FIR still decides whether
    // this token is a visible callable read; lexical receiver syntax cannot establish that.
    val lookup = if (canCompile && symbol != null &&
        (qualifiedLookup || annotation || labelLookup || callableReference || next.startsWith('(') ||
            next.startsWith('{') || genericCallStart.containsMatchIn(next))) {
        val lineStart = code.lastIndexOf('\n', caret - 1) + 1
        CompilerLookup(start, end - 1, symbol, code.take(lineStart).count { it == '\n' },
            code.substring(lineStart, caret).count { !it.isLowSurrogate() }, callableReference)
    } else null
    if ((annotation || callableReference) && lookup == null) return null
    val exactSource = lookup?.let { code.removeRange(caret, caret + 1) }
    val argumentLabel = canCompile && symbol == null && (before.endsWith('(') || before.endsWith(',')) &&
        KotlinEditorSource(suffix).mask()?.trimStart()?.let { it.startsWith('=') && !it.startsWith("==") } == true
    if (interiorCompletion && (argumentLabel || trailingLambda)) return null
    if (!before.endsWith('.')) {
        val source = exactSource ?: if (canCompile && symbol == null) {
            code.substring(0, start) + BARE_EXPRESSION_COMPLETION_MARKER + code.substring(end)
        } else null
        return CompletionTarget(prefix, null, before, compilerSource = source, compilerLookup = lookup,
            compilerOnlyCompletion = argumentLabel || trailingLambda, editRange = editRange)
    }
    val safeCall = before.endsWith("?.")
    val qualified = before.dropLast(if (safeCall) 2 else 1).trimEnd()
    val receiver = completionReceiver(qualified)
    val compilerSource = exactSource ?: if (canCompile) {
        // Preserve whether the source already had parentheses without changing the receiver probe's call.
        val arguments = if (next.startsWith('(') || trailingLambda) RECEIVER_ARGUMENT_MARKER
        else "($RECEIVER_ARGUMENT_MARKER)"
        code.substring(0, start) + COMPILER_COMPLETION_MARKER + arguments + suffix
    } else null
    // The FIR checker does not need a receiver grammar. Keep qualified requests even when the fast
    // path cannot parse a trailing lambda, a generic function call, or another valid Kotlin receiver.
    return CompletionTarget(prefix, receiver?.second.orEmpty(), qualified.substring(0, receiver?.first ?: 0),
        safeCall, compilerSource, lookup, compilerOnlyCompletion = trailingLambda || emptyReceiver, editRange = editRange)
}

// Preserve an authored lambda before asking FIR for receiver candidates. The host
// recompiles the full selected call, including the original type arguments and lambda.
private fun String.hasAuthoredTrailingLambda(): Boolean {
    val first = firstOrNull { !it.isWhitespace() } ?: return false
    if (first !in "{<(/") return false
    val masked = KotlinEditorSource(this).maskedPrefix().trimStart()
    var cursor = 0
    if (masked.startsWith('<')) {
        var angles = 1
        var parens = 0
        cursor++
        while (cursor < masked.length && angles > 0) {
            when (masked[cursor++]) {
                '(' -> parens++
                ')' -> if (--parens < 0) return false
                '<' -> if (parens == 0) angles++
                '>' -> if (parens == 0 && masked[cursor - 2] != '-') angles--
            }
        }
        if (angles != 0) return false
    }
    while (masked.getOrNull(cursor)?.isWhitespace() == true) cursor++
    if (masked.getOrNull(cursor) == '(') {
        var parens = 1
        cursor++
        while (cursor < masked.length && parens > 0) {
            when (masked[cursor++]) {
                '(' -> parens++
                ')' -> parens--
            }
        }
        if (parens != 0) return false
    }
    while (masked.getOrNull(cursor)?.isWhitespace() == true) cursor++
    return masked.getOrNull(cursor) == '{'
}

private const val RECEIVER_ARGUMENT_MARKER = "/*__godot_kotlin_editor_args_42__*/"

// In stock CodeEdit only ASCII punctuation, space and tab split a completion word.
// Admit printable Unicode punctuation, symbols and spacing characters after compiler proof.
private val quotedArgumentSeparator = Regex("""[\t !"'#%&*+,\-.=?@^|~]+""")
private val quotedArgumentWord = Regex("""(?:[\p{L}\p{N}_]|(?=[^\u0000-\u007f])[\p{P}\p{S}\p{Zs}])(?:[\p{L}\p{N}\p{M}_]|(?=[^\u0000-\u007f])[\p{P}\p{S}\p{Zs}])*""")

internal fun isQuotedArgumentLabel(name: String): Boolean {
    val words = quotedArgumentSeparator.split(name)
    return words.any(String::isNotEmpty) && words.all { it.isEmpty() || isQuotedArgumentWord(it) }
}

private fun isQuotedArgumentWord(word: String): Boolean {
    // Kotlin/Native's regex categories only classify BMP characters. The host classifies the
    // full scalar before returning the compiler-proved option. Reject unpaired surrogates here.
    if (word.none(Char::isSurrogate)) return quotedArgumentWord.matches(word)
    val shape = StringBuilder(word.length)
    var i = 0
    while (i < word.length) {
        val char = word[i++]
        if (char.isHighSurrogate() && i < word.length && word[i].isLowSurrogate()) {
            shape.append('_')
            i++
        } else if (char.isSurrogate()) return false
        else shape.append(char)
    }
    return quotedArgumentWord.matches(shape)
}

// The full label is validated first. Keep both UTF-16 units of supplementary characters in the same word.
internal fun Char.isQuotedArgumentWordPart(): Boolean = code > 0x7f || isIdentifierPart()

private val lookupLabelSuffixes = listOf("return@", "break@", "continue@", "this@")
private val identifierBoundaryCharacter = Regex("""[\p{L}\p{N}_`]""")
private val genericCallStart = Regex("""^<[^\n]*>\s*[({]""")
private val qualifiedAnnotationStart = Regex(
    """@(?:([\p{L}_][\p{L}\p{N}_]*):\s*)?(?:[\p{L}_][\p{L}\p{N}_]*\s*\.\s*)+\z""",
)
private val annotationUseSites = setOf("file:", "field:", "property:", "get:", "set:", "receiver:", "param:", "setparam:", "delegate:")

private fun String.hasLookupLabel(): Boolean = lookupLabelSuffixes.any { suffix ->
    endsWith(suffix) && isTokenBoundary(length - suffix.length)
}

private fun String.hasQualifiedAnnotation(): Boolean {
    // The grammar has no other '@' after the trigger. Searching all offsets with lookbehind
    // made Kotlin/Native re-scan a long masked document on the editor thread.
    val at = lastIndexOf('@')
    if (at < 0 || !isTokenBoundary(at)) return false
    val useSite = qualifiedAnnotationStart.matchAt(this, at)?.groupValues?.get(1) ?: return false
    return useSite.isEmpty() || "$useSite:" in annotationUseSites
}

private fun String.isTokenBoundary(offset: Int): Boolean {
    if (offset == 0) return true
    val previous = offset - 1
    val start = if (this[previous].isLowSurrogate() && getOrNull(previous - 1)?.isHighSurrogate() == true) {
        previous - 1
    } else previous
    return !identifierBoundaryCharacter.matches(substring(start, offset))
}

private fun Char.isIdentifierPart(): Boolean = this == '_' || isLetterOrDigit()

private data class SimpleStringEntry(
    val start: Int,
    val end: Int,
    val braced: Boolean = false,
    val member: Boolean = false,
    val missingQuoteAt: Int? = null,
)

/** Discard quoted content, including balanced Kotlin interpolations and nested block comments. */
private class KotlinEditorSource(private val source: String, private val lookupCaret: Int = -1) {
    var escapedIdentifier: IntRange? = null
        private set
    private val masked = source.toCharArray()
    private var index = 0
    private var templateLookup = false
    private var findingSimpleEntry = false
    private var bracedCaretDepth = -1
    private var simpleEntry: SimpleStringEntry? = null

    fun simpleCompletionEntry(): SimpleStringEntry? {
        findingSimpleEntry = true
        scan(false, 0)
        return simpleEntry
    }

    fun mask(): String? = if (scan(false, 0)) masked.concatToString() else null

    fun maskedPrefix(): String {
        if (!scan(false, 0)) hide(source.length - index)
        return masked.concatToString()
    }

    fun lookupInStringTemplate(): Boolean = scan(false, 0) && templateLookup

    fun lookupInEscapedTemplate(token: IntRange): Boolean =
        scan(false, 0) && templateLookup && escapedIdentifier == token

    private fun hide(count: Int = 1) {
        repeat(minOf(count, source.length - index)) {
            if (source[index] != '\n' && source[index] != '\r') masked[index] = ' '
            index++
        }
    }

    private fun scan(interpolation: Boolean, depth: Int): Boolean {
        if (depth > 32) return false
        // Completion needs the outer interpolation's tokens, with comments
        // blanked and nested literals opaque. Normal masking still hides them.
        val retainTokens = findingSimpleEntry && interpolation && depth == 1
        var braces = 0
        while (index < source.length) {
            when {
                source.startsWith("//", index) -> while (index < source.length && source[index] != '\n') hide()
                source.startsWith("/*", index) -> blockComment()
                source.startsWith("\"\"\"", index) -> if (!quoted("\"\"\"", depth)) return false
                source[index] in "\"'`" -> if (!quoted(source[index].toString(), depth)) return false
                interpolation -> {
                    if (index == lookupCaret) {
                        templateLookup = true
                        if (findingSimpleEntry) bracedCaretDepth = depth
                    }
                    val character = source[index]
                    if (retainTokens) index++ else hide()
                    if (character == '{') braces++
                    if (character == '}' && braces-- == 0) return true
                }
                else -> index++
            }
        }
        return !interpolation
    }

    private fun blockComment() {
        var depth = 1
        hide(2)
        while (index < source.length && depth > 0) {
            when {
                source.startsWith("/*", index) -> { depth++; hide(2) }
                source.startsWith("*/", index) -> { depth--; hide(2) }
                else -> hide()
            }
        }
    }

    private fun bracedCompletionEntry(opening: Int, closing: Int): SimpleStringEntry? {
        if (lookupCaret !in (opening + 1) until closing) return null
        var start = lookupCaret
        while (start > opening + 1 && source[start - 1].isIdentifierPart()) start--
        if (start == lookupCaret) return null
        var end = lookupCaret + 1
        while (end < closing && source[end].isIdentifierPart()) end++
        var before = start - 1
        // A template expression can span lines. The edit range still covers
        // only the identifier on the caret line.
        while (before > opening && masked[before].isWhitespace()) before--
        if (masked[before] == '.') return SimpleStringEntry(start, end, braced = true, member = true)
        if (before != opening || (end until closing).any { !masked[it].isWhitespace() }) return null
        return SimpleStringEntry(start, end, braced = true)
    }

    private fun quoted(delimiter: String, depth: Int): Boolean {
        val start = index
        hide(delimiter.length)
        // Keep the literal as one opaque token so `val name = "text"` still shadows that name.
        masked[start] = '\uFFFC'
        val interpolates = delimiter.startsWith('"')
        var prefix = start
        while (source.getOrNull(prefix - 1) == '$') prefix--
        val threshold = (start - prefix).coerceAtLeast(1)
        val supportsEntry = findingSimpleEntry && interpolates && depth == 0
        val plainString = supportsEntry && delimiter.length == 1
        var entry: SimpleStringEntry? = null
        while (index < source.length) {
            when {
                plainString && source[index] in "\r\n" -> {
                    simpleEntry = entry?.copy(missingQuoteAt = index)
                    return false
                }
                source.startsWith(delimiter, index) -> {
                    if (entry != null) {
                        simpleEntry = entry
                        return false
                    }
                    if (delimiter == "`" && lookupCaret in (start + 1) until index) {
                        escapedIdentifier = start..index
                        if (depth > 0) templateLookup = true
                    }
                    hide(delimiter.length)
                    return true
                }
                delimiter.length == 1 && delimiter != "`" && source[index] == '\\' -> hide(2)
                interpolates && source[index] == '$' -> {
                    val runStart = index
                    while (source.getOrNull(index) == '$') hide()
                    if (index - runStart >= threshold) {
                        if (source.getOrNull(index) == '{') {
                            val opening = index
                            hide()
                            if (!scan(true, depth + 1)) return false
                            if (supportsEntry && bracedCaretDepth == depth + 1) {
                                entry = bracedCompletionEntry(opening, index - 1) ?: entry
                            }
                        } else {
                            val nameStart = index
                            while (index < source.length &&
                                (index == lookupCaret || source[index].isIdentifierPart())) hide()
                            if (lookupCaret in nameStart until index && index - nameStart > 1) {
                                templateLookup = true
                                if (supportsEntry && lookupCaret > nameStart) {
                                    entry = SimpleStringEntry(nameStart, index)
                                }
                            }
                        }
                    }
                }
                else -> hide()
            }
        }
        if (plainString && entry != null) simpleEntry = entry.copy(missingQuoteAt = index)
        return true
    }
}
