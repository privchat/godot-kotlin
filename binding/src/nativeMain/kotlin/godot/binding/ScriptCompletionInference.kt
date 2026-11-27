package godot.binding

private const val name = """[\p{L}_][\p{L}\p{N}_]*"""
private const val qualified = """$name(?:\.$name)*"""
private val nameToken = Regex(name)
private val tokenPattern = Regex("""$name|\d+|\?\.|!!|!=|==|->|::|\S""")
private val packageDirective = Regex("""(?m)^[ \t]*package[ \t]+($qualified)[ \t]*;?[ \t]*$""")
private val importDirective = Regex("""(?m)^[ \t]*import[ \t]+($qualified)(?:[ \t]+as[ \t]+($name))?[ \t]*;?[ \t]*$""")
private val starImport = Regex("""(?m)^\s*import[ \t]+($qualified)\.\*""")
private val typeDeclaration = Regex("""\b(?:class|interface|object|typealias)\s+($name)""")
private val functionDeclaration = Regex("""\bfun\s+(?:<[^>]*>\s*)?($name)\s*\(""")
private val classHeader = Regex("""\bclass\s+($name)\s*[:(]""")
private val methodHeader = Regex("""\bfun\s+$name\s*\(([^()]*)\)\s*(?::[^{}=]+)?$""")
private val branchHeader = Regex("""\b(?:if|while)\s*\(([^()]*)\)\s*$""")
private val localDeclaration = Regex("""\b(?:val|var)\b""")
private val localBinding = Regex("""^\s*(val|var)\s+($name)\s*(.*)$""", RegexOption.DOT_MATCHES_ALL)
private val extensionDeclaration = Regex("""\bfun\s+(?:<[^>]*>\s*)?[^=\n(]+\.($name)\s*\(""")
private val elseHeader = Regex("""\belse\s*$""")
private val nonNullGuard = Regex("""^\s*($name)\s*!=\s*null\s*$""")
private val typeGuard = Regex("""^\s*($name)\s+is\s+($qualified)\s*$""")

private fun tokens(text: String): List<String> = tokenPattern.findAll(text).map { it.value }.toList()
private fun isName(text: String?): Boolean = text != null && nameToken.matches(text)

/** Scan backward over one receiver, excluding enclosing statements, then parse it forward during inference. */
internal fun completionReceiver(source: String): Pair<Int, List<String>>? {
    val matches = tokenPattern.findAll(source).toList()
    var cursor = matches.lastIndex
    fun peek(): String? = matches.getOrNull(cursor)?.value
    fun consumeGroup(open: String, close: String): Boolean {
        var depth = 0
        while (cursor >= 0) {
            val token = matches[cursor--].value
            if (token == close) depth++
            if (token == open && --depth == 0) return true
        }
        return false
    }
    do {
        if (peek() == "!!") cursor--
        while (peek() == "]") if (!consumeGroup("[", "]")) return null
        if (peek() == ")") {
            if (!consumeGroup("(", ")")) return null
            if (peek() == ">" && !consumeGroup("<", ">")) return null
            // Grouping is also valid at a statement boundary. A keyword belongs to the containing statement.
            if (isName(peek()) && peek() !in setOf("return", "throw", "if", "while", "when", "else")) cursor--
        } else if (isName(peek())) {
            cursor--
        } else return null
        val separator = peek()
        if (separator != "." && separator != "?.") break
        cursor--
    } while (cursor >= 0)
    val start = cursor + 1
    val offset = matches.getOrNull(start)?.range?.first ?: return null
    if (peek() in setOf("::", "@", ".", "?.", "?", "!")) return null
    return offset to matches.drop(start).map { it.value }
}

private data class CompletionType(
    val spelling: String,
    val arguments: List<CompletionType> = emptyList(),
    val nullable: Boolean = false,
) {
    fun script(): ScriptClass? = generatedScriptPaths.values.singleOrNull { it.qualifiedName == spelling }
}

private data class CompletionBinding(val type: CompletionType?, val stable: Boolean)

private class CompletionTokens(private val values: List<String>) {
    private var index = 0
    fun peek(): String? = values.getOrNull(index)
    fun take(): String? = values.getOrNull(index)?.also { index++ }
    fun eat(token: String): Boolean = if (peek() == token) { index++; true } else false
    fun identifier(): String? = peek()?.takeIf(::isName)?.also { index++ }

    fun type(resolve: (String) -> String?, depth: Int = 0): CompletionType? {
        if (depth == 16) return null
        var spelling = identifier() ?: return null
        while (eat(".")) spelling += "." + (identifier() ?: return null)
        val arguments = if (eat("<")) typeArguments(resolve, depth + 1) ?: return null else emptyList()
        return CompletionType(resolve(spelling) ?: return null, arguments, eat("?"))
    }

    fun typeArguments(resolve: (String) -> String?, depth: Int = 0): List<CompletionType>? {
        val result = ArrayList<CompletionType>()
        do { result.add(type(resolve, depth) ?: return null) } while (eat(","))
        return result.takeIf { eat(">") }
    }

    /** Call arguments need their separators, but a compiled member's declared return needs no evaluation. */
    fun arguments(close: String): List<List<String>>? {
        if (eat(close)) return emptyList()
        val result = ArrayList<List<String>>()
        var start = index
        val groups = ArrayList<String>()
        while (index < values.size) {
            val token = take()
            if (groups.isEmpty() && (token == "," || token == close)) {
                if (start == index - 1) return if (token == close && result.isNotEmpty()) result else null
                result.add(values.subList(start, index - 1))
                if (token == close) return result
                start = index
                continue
            }
            when (token) {
                "(" -> groups.add(")")
                "[" -> groups.add("]")
                "{" -> groups.add("}")
                "<" -> groups.add(">")
                ")", "]", "}", ">" -> if (groups.removeLastOrNull() != token) return null
            }
        }
        return null
    }
}

private class CompletionInference(private val before: String, private val current: ScriptClass) {
    private val imports = importDirective.findAll(before).groupBy { it.groupValues[2].ifEmpty { it.groupValues[1].substringAfterLast('.') } }
    private val packageName = packageDirective.find(before)?.groupValues?.get(1).orEmpty()
    private val starPackages = starImport.findAll(before).map { it.groupValues[1] }.toSet()
    private val types = typeDeclaration.findAll(before).map { it.groupValues[1] }.toSet()
    private val functions = functionDeclaration.findAll(before).map { it.groupValues[1] }.toSet()
    private val extensions = extensionDeclaration.findAll(before).map { it.groupValues[1] }.toSet()
    private val scopes = ArrayList<MutableMap<String, CompletionBinding>>()

    private fun binding(name: String): CompletionBinding? =
        scopes.asReversed().firstNotNullOfOrNull { it[name] }

    private fun resolve(spelling: String): String? {
        if ('.' !in spelling && spelling in types && spelling != current.name) return null
        val imported = imports[spelling]
        if (imported != null) return imported.map { it.groupValues[1] }.distinct().singleOrNull()
        if ('.' in spelling) return spelling
        val local = if (packageName.isEmpty()) spelling else "$packageName.$spelling"
        if (generatedScriptPaths.values.any { it.qualifiedName == local }) return local
        val wildcard = generatedScriptPaths.values.filter {
            it.name == spelling && it.qualifiedName.substringBeforeLast('.', "") in starPackages
        }
        if (wildcard.isNotEmpty()) return wildcard.singleOrNull()?.qualifiedName
        return when (spelling) {
            "List", "MutableList", "Set", "MutableSet", "Map", "MutableMap" -> "kotlin.collections.$spelling"
            "Array", "Any" -> "kotlin.$spelling"
            else -> local
        }
    }

    private fun parseType(text: String): CompletionType? =
        CompletionTokens(tokens(text)).let { input -> input.type(::resolve)?.takeIf { input.peek() == null } }

    private fun compiledType(text: String): CompletionType? =
        CompletionTokens(tokens(text)).let { input -> input.type({ it })?.takeIf { input.peek() == null } }

    private fun parameter(text: List<String>): Pair<String, CompletionBinding>? {
        val input = CompletionTokens(text)
        val name = input.identifier() ?: return null
        if (!input.eat(":")) return null
        val type = input.type(::resolve) ?: return null
        if (input.peek() != null && !input.eat("=")) return null
        return name to CompletionBinding(type, true)
    }

    private fun declaringBlock(source: String, open: Int): Int {
        var offset = source.substring(0, open).trimEnd().lastIndex
        var depth = 0
        while (offset >= 0) {
            when (source[offset]) {
                ')' -> depth++
                '(' -> depth--
                '{', '}', ';', '\n' -> if (depth == 0) return offset + 1
            }
            offset--
        }
        return 0
    }

    private fun expression(text: List<String>, depth: Int = 0): CompletionType? {
        if (text.isEmpty() || text.size > 512 || depth == 16) return null
        val input = CompletionTokens(text)
        val start = input.take() ?: return null
        var type = when (start) {
            "(" -> input.arguments(")")?.singleOrNull()?.let { expression(it, depth + 1) }
            "this" -> CompletionType(current.qualifiedName)
            "super" -> generatedScriptPaths[current.parentPath]?.let { CompletionType(it.qualifiedName) }
            else -> {
                if (!isName(start)) return null
                val found = binding(start)
                if (found != null) found.type
                else if (input.peek() in setOf("<", "(")) {
                    val generics = if (input.eat("<")) input.typeArguments(::resolve) ?: return null else emptyList()
                    if (!input.eat("(")) return null
                    val arguments = input.arguments(")") ?: return null
                    call(start, generics, arguments, depth)
                } else current.completionPropertyType(start)?.let(::compiledType)
            }
        } ?: return null
        while (input.peek() != null) {
            when {
                input.eat("!!") -> type = type.copy(nullable = false)
                input.eat("[") -> {
                    if (type.nullable || input.arguments("]")?.size != 1) return null
                    type = element(type, indexed = true) ?: return null
                }
                input.peek() in setOf(".", "?.") -> {
                    val safe = input.take() == "?."
                    if (type.nullable && !safe) return null
                    val member = input.identifier() ?: return null
                    val table = type.script()
                    val memberType = if (input.eat("(")) {
                        val arguments = input.arguments(")") ?: return null
                        table?.completionReturnType(member, arguments.size)?.let(::compiledType)
                            ?: collectionMember(type, member, arguments.size)
                    } else table?.completionPropertyType(member)?.let(::compiledType)
                    type = memberType ?: return null
                    if (safe) type = type.copy(nullable = true)
                }
                else -> return null
            }
        }
        return type
    }

    private fun call(
        name: String, generics: List<CompletionType>, arguments: List<List<String>>, depth: Int,
    ): CompletionType? {
        if (name in current.completionMethods) {
            return current.completionReturnType(name, arguments.size)?.let(::compiledType)
        }
        if (name in functions) return null
        val constructed = resolve(name)?.let { CompletionType(it) }
        if (generics.isEmpty() && constructed?.script() != null) return constructed
        if (imports[name] != null || starPackages.any { it != "kotlin.collections" }) return null
        val container = when (name) {
            "listOf" -> "kotlin.collections.List"
            "mutableListOf" -> "kotlin.collections.MutableList"
            "setOf" -> "kotlin.collections.Set"
            "mutableSetOf" -> "kotlin.collections.MutableSet"
            "arrayOf" -> "kotlin.Array"
            else -> return null
        }
        val type = if (generics.isNotEmpty()) generics.singleOrNull() ?: return null else {
            if (arguments.isEmpty()) return null
            val inferred = arguments.map { expression(it, depth + 1) ?: return null }
            inferred.distinct().singleOrNull() ?: return null
        }
        return CompletionType(container, listOf(type))
    }

    private fun element(type: CompletionType, indexed: Boolean = false): CompletionType? = when (type.spelling) {
        "kotlin.Array", "kotlin.collections.List", "kotlin.collections.MutableList" -> type.arguments.singleOrNull()
        "kotlin.collections.Set", "kotlin.collections.MutableSet" ->
            if (indexed) null else type.arguments.singleOrNull()
        "kotlin.collections.Map", "kotlin.collections.MutableMap" ->
            if (indexed) type.arguments.getOrNull(1)?.copy(nullable = true) else null
        else -> null
    }

    private fun collectionMember(type: CompletionType, member: String, arity: Int): CompletionType? {
        if (member == "get" && arity == 1) return element(type, indexed = true)
        // These calls are Kotlin collection extensions. Unknown imports and local declarations can replace them.
        if (member in extensions || imports[member] != null || starPackages.any { it != "kotlin.collections" }) return null
        return when {
            member in setOf("first", "last", "single") && arity == 0 -> element(type)
            member in setOf("firstOrNull", "lastOrNull", "singleOrNull") && arity == 0 ->
                element(type)?.copy(nullable = true)
            member == "getOrNull" && arity == 1 && !type.spelling.endsWith("Map") ->
                element(type, indexed = true)?.copy(nullable = true)
            else -> null
        }
    }

    private fun declare(statement: String): Boolean {
        val local = localBinding.matchEntire(statement) ?: return !localDeclaration.containsMatchIn(statement)
        val (kind, name, rest) = local.destructured
        val input = CompletionTokens(tokens(rest))
        val type = if (input.eat(":")) input.type(::resolve)?.takeIf { input.peek() == null || input.peek() == "=" }
            else if (input.eat("=")) {
                val value = buildList { while (input.peek() != null) add(input.take()!!) }
                expression(value)
            } else null
        scopes.last()[name] = CompletionBinding(type, kind == "val")
        return true
    }

    private fun refine(guard: String) {
        val nonNull = nonNullGuard.matchEntire(guard)
        val isType = typeGuard.matchEntire(guard)
        val name = (nonNull ?: isType)?.groupValues?.get(1) ?: return
        val previous = binding(name)?.takeIf { it.stable } ?: return
        val type = if (isType == null) previous.type?.copy(nullable = false)
            else parseType(isType.groupValues[2])
        scopes.last()[name] = CompletionBinding(type, true)
    }

    fun prepare(): Boolean {
        val braces = ArrayList<Int>()
        for ((offset, token) in before.withIndex()) {
            if (token == '{') braces.add(offset)
            if (token == '}' && braces.removeLastOrNull() == null) return false
        }
        if (braces.size < 2) return false
        val cls = braces.first()
        val body = braces[1]
        val declaration = before.substring(declaringBlock(before, cls), cls)
        if (classHeader.find(declaration)?.groupValues?.get(1) != current.name) return false
        val signature = before.substring(declaringBlock(before, body), body)
        val header = methodHeader.find(signature.trimEnd()) ?: return false
        val rawParameters = CompletionTokens(tokens(header.groupValues[1]) + ")")
        val parameters = rawParameters.arguments(")") ?: return false
        val initial = linkedMapOf<String, CompletionBinding>()
        for (declaration in parameters) {
            val (name, type) = parameter(declaration) ?: return false
            initial[name] = type
        }
        scopes.add(initial)
        var statement = body + 1
        var offset = statement
        var nesting = 0
        var activeBlock = 2
        var lastSignificant = -1
        var nextSignificant = statement
        var guardEnd = -1
        var guardContinues = false
        while (offset < before.length) {
            val character = before[offset]
            when {
                character in "([" -> nesting++
                character in ")]" -> nesting--
                nesting == 0 && character == '{' -> {
                    if (braces.getOrNull(activeBlock) == offset) {
                        activeBlock++
                        val block = before.substring(statement, offset).trim()
                        val guard = branchHeader.find(block)
                        if (guard == null && !elseHeader.containsMatchIn(block)) return false
                        scopes.add(linkedMapOf())
                        guard?.let { refine(it.groupValues[1]) }
                    } else {
                        if (!declare(before.substring(statement, offset))) return false
                        // Skip closed blocks as units. Their names and smart casts do not reach this scope.
                        var depth = 1
                        while (++offset < before.length) {
                            if (before[offset] == '{') depth++
                            if (before[offset] == '}' && --depth == 0) break
                        }
                    }
                    statement = offset + 1
                }
                nesting == 0 && (character == '\n' || character == ';') -> {
                    val hasStatement = lastSignificant >= statement
                    val end = if (hasStatement) before[lastSignificant] else null
                    if (character == '\n' && nextSignificant <= offset) {
                        nextSignificant = offset + 1
                        while (nextSignificant < before.length && before[nextSignificant].isWhitespace()) nextSignificant++
                    }
                    val startsBlock = character == '\n' && hasStatement && before.startsWith("{", nextSignificant)
                    if (startsBlock && guardEnd != lastSignificant) {
                        val headerText = before.substring(statement, lastSignificant + 1)
                        guardContinues = branchHeader.containsMatchIn(headerText) || elseHeader.containsMatchIn(headerText)
                        guardEnd = lastSignificant
                    }
                    val continuation = character == '\n' && (end == '=' || end == '.' ||
                        before.startsWith(".", nextSignificant) || before.startsWith("?.", nextSignificant) ||
                        before.startsWith("!!", nextSignificant) || (startsBlock && guardContinues))
                    if (!continuation) {
                        if (hasStatement && !declare(before.substring(statement, lastSignificant + 1))) return false
                        statement = offset + 1
                    }
                }
            }
            if (offset >= statement && !character.isWhitespace()) lastSignificant = offset
            offset++
        }
        return nesting == 0
    }

    fun table(receiver: List<String>, safeCall: Boolean): ScriptClass? =
        expression(receiver)?.takeIf { !it.nullable || safeCall }?.script()

    fun shadows(name: String): Boolean = binding(name) != null
}

internal fun CompletionTarget.memberTable(current: ScriptClass?): ScriptClass? {
    if (receiver == null || receiver == listOf("this")) return current
    if (current == null) return null
    return CompletionInference(before, current).takeIf { it.prepare() }?.table(receiver, safeCall)
}

internal fun CompletionTarget.lookup(current: ScriptClass?): CompletionLocation? {
    // An expected callable-reference type can select an overload different from an apparent name match.
    if (current == null || compilerLookup?.let { it.callableReference || it.inStringTemplate } == true) return null
    val scope = CompletionInference(before, current).takeIf { it.prepare() } ?: return null
    val table = if (receiver == null) current.takeUnless { scope.shadows(prefix) } else scope.table(receiver, safeCall)
    return table?.completionLocation(prefix)
}
