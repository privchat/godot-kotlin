package godot.binding

internal data class CompletionTarget(val prefix: String, val receiver: String?, val before: String)
internal data class CompletionLocation(val path: String, val line: Int)

/**
 * Identify a bare symbol or a single receiver followed by a dot. The lexer masks comments and literals while keeping
 * their offsets so text inside them cannot supply a receiver, declaration or lookup location.
 */
internal fun completionTarget(code: String, symbol: String? = null): CompletionTarget? {
    val caret = code.indexOf('\uFFFF')
    if (caret < 0 || caret > 256_000) return null
    var start = caret
    var end = caret + 1
    while (start > 0 && code[start - 1].isIdentifierPart()) start--
    while (end < code.length && code[end].isIdentifierPart()) end++
    val identifier = code.substring(start, caret) + code.substring(caret + 1, end)
    if (identifier.isEmpty() || identifier.first().isDigit()) return null
    if (symbol == null) {
        if (end != caret + 1) return null
    } else if (symbol != identifier) return null

    val masked = KotlinEditorSource(code.substring(0, end)).mask() ?: return null
    if (masked[caret] != '\uFFFF') return null
    val before = masked.substring(0, start).trimEnd()
    if (before.endsWith("::") || before.endsWith('@')) return null
    if (!before.endsWith('.')) return CompletionTarget(identifier, null, before)
    val qualified = before.dropLast(1).trimEnd()
    val receiver = qualified.takeLastWhile { it.isIdentifierPart() }
    val separator = qualified.dropLast(receiver.length).trimEnd().lastOrNull()
    if (receiver.isEmpty() || receiver.first().isDigit() || (separator != null && separator in ".@?!:")) return null
    return CompletionTarget(identifier, receiver, qualified.dropLast(receiver.length).trimEnd())
}

private fun Char.isIdentifierPart(): Boolean = this == '_' || isLetterOrDigit()

/** Discard quoted content, including balanced Kotlin interpolations and nested block comments. */
private class KotlinEditorSource(private val source: String) {
    private val masked = source.toCharArray()
    private var index = 0

    fun mask(): String? = if (scan(false, 0)) masked.concatToString() else null

    private fun hide(count: Int = 1) {
        repeat(minOf(count, source.length - index)) {
            if (source[index] != '\n' && source[index] != '\r') masked[index] = ' '
            index++
        }
    }

    private fun scan(interpolation: Boolean, depth: Int): Boolean {
        if (depth > 32) return false
        var braces = 0
        while (index < source.length) {
            when {
                source.startsWith("//", index) -> while (index < source.length && source[index] != '\n') hide()
                source.startsWith("/*", index) -> blockComment()
                source.startsWith("\"\"\"", index) -> if (!quoted("\"\"\"", depth)) return false
                source[index] in "\"'`" -> if (!quoted(source[index].toString(), depth)) return false
                interpolation -> {
                    val character = source[index]
                    hide()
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

    private fun quoted(delimiter: String, depth: Int): Boolean {
        hide(delimiter.length)
        val interpolates = delimiter.startsWith('"')
        while (index < source.length) {
            when {
                source.startsWith(delimiter, index) -> { hide(delimiter.length); return true }
                delimiter.length == 1 && delimiter != "`" && source[index] == '\\' -> hide(2)
                interpolates && source[index] == '$' && source.getOrNull(index + 1) == '{' -> {
                    hide(2)
                    if (!scan(true, depth + 1)) return false
                }
                else -> hide()
            }
        }
        return true
    }
}

private const val identifierPattern = """[\p{L}_][\p{L}\p{N}_]*"""
private const val qualifiedPattern = """$identifierPattern(?:\.$identifierPattern)*"""
private val packageDirective = Regex("""(?m)^[ \t]*package[ \t]+($qualifiedPattern)[ \t]*;?[ \t]*$""")
private val importDirective = Regex("""(?m)^[ \t]*import[ \t]+($qualifiedPattern)(?:[ \t]+as[ \t]+($identifierPattern))?[ \t]*;?[ \t]*$""")
private val typeDeclaration = Regex("""\b(?:class|interface|object|typealias)\s+($identifierPattern)""")
private val classHeaderPattern = Regex("""^\s*(?:(?:open|final)\s+)?class\s+($identifierPattern)\s*[:(]""")
private val functionHeader = Regex(
    """\bfun\s+$identifierPattern\s*\(([^()]*)\)\s*(?::\s*$qualifiedPattern\??\s*)?$""",
)
private val simpleParameter = Regex("""\s*($identifierPattern)\s*:\s*($qualifiedPattern)(\?)?\s*""")
private val ambiguousLocalBinding = Regex("""\b(?:val|var|fun|class|object|typealias|for|catch)\b""")

private data class FunctionScope(val parameters: Map<String, String?>)

private fun CompletionTarget.functionScope(current: ScriptClass?): FunctionScope? {
    if (current == null) return null
    val braces = ArrayList<Int>()
    for ((index, character) in before.withIndex()) {
        if (character == '{') braces.add(index)
        if (character == '}' && braces.removeLastOrNull() == null) return null
    }
    // Limit analysis to an ordinary method of the compiled script. Lambdas, local functions and nested
    // classes can add receivers or type parameters outside the bounded signature grammar.
    if (braces.size != 2) return null
    val classHeader = before.substring(0, braces.first()).lineSequence().lastOrNull { it.isNotBlank() }.orEmpty()
    if (classHeaderPattern.find(classHeader)?.groupValues?.get(1) != current.name) return null
    val body = braces.last()
    val header = functionHeader.find(before.substring(0, body).trimEnd()) ?: return null
    // A flat body without local declarations has no parameter shadows. Other scopes and inferred locals can
    // still use explicit this/super completion, but they cannot establish a named receiver here.
    if (ambiguousLocalBinding.containsMatchIn(before.substring(body + 1))) return null
    val parameters = header.groupValues[1].trim()
    if (parameters.isEmpty()) return FunctionScope(emptyMap())
    val types = linkedMapOf<String, String?>()
    for (declaration in parameters.split(',')) {
        val groups = simpleParameter.matchEntire(declaration)?.groupValues ?: return null
        if (groups[1] in types) return null
        types[groups[1]] = groups[2].takeIf { groups[3].isEmpty() }
    }
    return FunctionScope(types)
}

private fun CompletionTarget.resolveType(spelling: String): ScriptClass? {
    val imports = importDirective.findAll(before).filter {
        it.groupValues[2].ifEmpty { it.groupValues[1].substringAfterLast('.') } == spelling
    }.map { it.groupValues[1] }.distinct().toList()
    if (imports.size > 1) return null
    val name = imports.singleOrNull() ?: if ('.' in spelling) spelling else {
        val packageName = packageDirective.find(before)?.groupValues?.get(1).orEmpty()
        if (packageName.isEmpty()) spelling else "$packageName.$spelling"
    }
    val match = generatedScriptPaths.values.filter { it.qualifiedName == name }.singleOrNull() ?: return null
    // A local or nested declaration of the same spelling can shadow a visible type. Refuse rather than guess.
    if (typeDeclaration.findAll(before).any { it.groupValues[1] == spelling }) return null
    return match
}

internal fun CompletionTarget.memberTable(current: ScriptClass?): ScriptClass? = when (receiver) {
    null, "this" -> current
    "super" -> if (functionScope(current) != null) current?.parentPath?.let { generatedScriptPaths[it] } else null
    else -> functionScope(current)?.parameters?.get(receiver)?.let { resolveType(it) }
}

internal fun CompletionTarget.lookup(current: ScriptClass?): CompletionLocation? {
    val scope = functionScope(current) ?: return null
    if (receiver == null && prefix in scope.parameters) return null
    return memberTable(current)?.completionLocation(prefix)
}
