package godot.binding

internal data class CompletionTarget(val prefix: String, val member: Boolean)

/** Limit suggestions to bare identifiers and explicit this-receivers outside comments and literals. */
internal fun completionTarget(code: String): CompletionTarget? {
    // CodeEdit inserts a noncharacter at the caret before asking ScriptLanguage.
    val caret = code.indexOf('\uFFFF')
    if (caret <= 0 || code.getOrNull(caret + 1)?.isIdentifierPart() == true) return null
    var start = caret
    while (start > 0 && code[start - 1].isIdentifierPart()) start--
    if (start == caret || code[start].isDigit()) return null

    var index = 0
    var blocks = 0
    var lineComment = false
    var literal = ""
    while (index < start) {
        val char = code[index]
        when {
            lineComment -> {
                if (char == '\n') lineComment = false
                index++
            }
            blocks > 0 -> when {
                code.startsWith("/*", index) -> { blocks++; index += 2 }
                code.startsWith("*/", index) -> { blocks--; index += 2 }
                else -> index++
            }
            literal.isNotEmpty() -> when {
                code.startsWith(literal, index) -> { index += literal.length; literal = "" }
                char == '\\' && literal.length == 1 && literal != "`" -> index += 2
                else -> index++
            }
            code.startsWith("//", index) -> { lineComment = true; index += 2 }
            code.startsWith("/*", index) -> { blocks++; index += 2 }
            code.startsWith("\"\"\"", index) -> { literal = "\"\"\""; index += 3 }
            char == '"' || char == '\'' || char == '`' -> { literal = char.toString(); index++ }
            else -> index++
        }
    }
    if (lineComment || blocks != 0 || literal.isNotEmpty()) return null

    val before = code.substring(0, start).trimEnd()
    if (before.endsWith("::") || before.endsWith('@')) return null
    if (!before.endsWith('.')) return CompletionTarget(code.substring(start, caret), false)
    val receiver = before.dropLast(1).trimEnd()
    if (!receiver.endsWith("this") || receiver.getOrNull(receiver.length - 5)?.isIdentifierPart() == true ||
        receiver.endsWith(".this") || receiver.endsWith("@this")) return null
    return CompletionTarget(code.substring(start, caret), true)
}

private fun Char.isIdentifierPart(): Boolean = this == '_' || isLetterOrDigit()
