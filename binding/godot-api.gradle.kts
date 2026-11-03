// ---------------------------------------------------------------------------
// B4 — the engine API is read from the pinned JSON dump, never mirrored by hand.
//
// Matrix 1.1 says one source of truth. The honest first step is not a generator that writes new bindings, it
// is a check that the bindings already in this repository describe the same engine the dump describes: every
// `("Class", "method", <hash>)` triple in `src/nativeMain` is a claim about the pinned 4.8-beta2 build, and
// `verifyEngineApi` fails the build on the first claim the dump cannot match. `generateEngineApi` then emits
// what the dump says about the classes a game script reaches, restricted to the signature shapes the call
// boundary already carries, and writes a coverage report naming what was left out and why — a report, not a
// silent subset.
//
// Why a compat hash belongs in a build check: `method_bind` answers null when the hash does not match the
// engine's own `MethodBind::get_hash()`, so a stale number is a runtime "Missing Godot method X.y" raised from
// inside a script frame — the symptom surfaces far from the edit that caused it. The hash covers the
// signature only, which is why `is_inside_tree` and `is_node_ready` legitimately share one number in
// `NodeAccess.kt`; it is also why an engine signature change can silently re-point a hand-written number at a
// different method of the same shape. Only the dump can tell the two apart, and this task reads it.
//
// Input:  `godot-api/4.8-beta2/extension_api.json` (7.1 MB, committed, pinned by `apiVersion`).
// Output: `build/generated/godotApi/*.kt`, added to `nativeMain` by build.gradle.kts, and
//         `logs/development/api-coverage.json` — the report `desktop:api_probe` cross-checks against the
//         numbers the generated table carries into the binary (`godot.api.EngineApiStats`, printed as
//         `API_STATS` and compared with that file by `dev.py`).
//
// Parsing uses Groovy's `JsonSlurper`, which Gradle itself ships. This build runs `--offline` on a machine
// with no repository access, so adding a JSON dependency is not an option, and hand-rolling a parser for a
// 7 MB file is a bug farm. If Gradle ever drops Groovy from its classpath, `parseEngineApi` fails loudly at the
// `Class.forName` below rather than quietly falling back to a weaker read.
//
// What a generated member is allowed to look like, and why each rule is where it is:
//   * **The Variant path only.** `EngineCall` states the reason: the engine substitutes the defaults it declares
//     for arguments this side leaves off, and every argument is a Variant, so no builtin struct layout has to be
//     assumed. A `ptrcall` generator would have to encode `Vector2()` and `Color()` in Kotlin, which is matrix
//     1.4's work, not this one.
//   * **Only types the boundary already marshals**: `bool`, `int`, `float`, `String`, `StringName`, and an object
//     whose engine class has a wrapper in `godot.scripting` or in the generated set. `int` becomes `Long` and
//     `float` becomes `Double` because that is what a Godot Variant holds — the dump's `precision` field says
//     `single`, which changes `Vector2`'s width, not a float Variant's. The `meta` field (`int32`, `double`) is
//     what the ptrcall path would need; the Variant path does not read it, and the report does not pretend
//     otherwise.
//   * **Enums and bitfields cross as the engine's own INT, but only through a property.** The dump types
//     `Label.horizontal_alignment` as `int` while its accessor pair says `enum::HorizontalAlignment`: the
//     property is generated as `Long` and the two methods are not (reason `argument alignment: enum::…`). That is
//     a deliberate half-step — a property is the shape a game writes, and a named Kotlin enum per ClassDB enum is
//     matrix 1.12's work. `desktop:api_probe` is what earns the claim about an INT/enum round trip.
//   * **Builtin structs, `Variant`, `Array`, `Dictionary`, `Callable`, `RID` are skipped by name**, each one in
//     the report, each traceable to the matrix row that owns it (1.4, 1.10/1.11, 1.13).
//   * **Object answers are nullable.** The dump states no nullability for a return value or a property, so a
//     generated member answers `Node?` rather than inventing a promise the engine never made. A bad index on
//     `get_child` is refused by the engine as a call error, which this side reports as a failed call, not as null.
//   * **Object arguments follow the dump's own optionality**: a parameter with no default is a non-null wrapper,
//     one whose default is `null` is a nullable wrapper defaulting to null, and passing null writes a NIL Variant,
//     which is what Godot's `ERR_FAIL_NULL` guards read.
//   * **A reference counted answer is not generated.** `callGenerated` reads the returned Variant as an id and
//     destroys it, so a member whose type is `Resource`/`RefCounted`/`Object` would hand the script an id whose only
//     reference just died — `Resource.duplicate()` is the case that looks harmless and is not. A `Node` answer is
//     fine because a Variant holds no reference on a node. The reason is in the report; the ownership-carrying call
//     path is matrix 1.10/1.11's work, not this one's.
//   * **A name the receiver's own wrapper chain already uses is skipped, not shadowed.** `Node.name`, `Node.path`,
//     `Node2D.visible`, `RefCounted.referenceCount` are members of the receiver or of a class it extends, and Kotlin
//     resolves a member ahead of an extension — emitting both would leave two spellings of one thing, only one of
//     them ever reached. The set is harvested from the real wrapper sources at build time and scoped to that chain,
//     so `StringName.text` does not delete `Label.text` from the surface while `Node2D.rotation` still keeps
//     `rotation` off `CanvasItem`.
//   * **Static, virtual, vararg, editor-only and deprecated methods are skipped** with those reasons: a static has
//     no receiver (matrix 1.14's singletons), a virtual is an override rather than a call (1.15).
//   * **Engine defaults are transcribed when they are expressible** (`true`, `42`, `1.5`, `"hero"`) and the Kotlin
//     parameter becomes required when they are not (`Vector2()`, `&""`, `NodePath()`). A generated call always
//     passes every argument it was given, so an inexpressible default costs ergonomics and nothing else.
//
// One pass decides both halves: `buildModel` emits a member *and* records the reason for each member it refused, so
// the report cannot describe a different build than the one the code came out of. Generation is deterministic — no
// timestamps, sorted decisions, and the output directory is wiped first, so a class dropped from `apiClasses`
// cannot leave a stale wrapper behind.
// ---------------------------------------------------------------------------

import java.io.File
import java.lang.reflect.Method

val apiVersion = "4.8-beta2"

/**
 * The dump is addressed *by* the version the binding is pinned to, so bumping [apiVersion] moves the file too and
 * a stale snapshot cannot be read as the current one.
 */
val apiDump = file("../godot-api/$apiVersion/extension_api.json").canonicalFile
val generatedApiDir = layout.buildDirectory.dir("generated/godotApi").get().asFile
val coverageReport = rootProject.file("../logs/development/api-coverage.json")

/**
 * The classes this batch generates for, base-first: a generated wrapper's ancestor has to appear earlier in this
 * list, or in [handWrittenWrappers]. A later batch widens it; the report is per class either way.
 */
val apiClasses = listOf("Object", "RefCounted", "Resource", "Node", "Node2D", "CanvasItem", "Control", "Label", "Timer")

/**
 * Engine class → the Kotlin wrapper that already exists in `godot.scripting`.
 *
 * These are not regenerated: they carry script lifecycle (`Node._ready`), ownership (`RefCounted.retainFor`) and a
 * hand-measured surface a generated file must not replace. Their generated members are emitted as **extension**
 * functions and properties, which is what makes them reachable on every subclass receiver — a `Label` is a
 * `Control` is a `Node`, so a member declared on `Node` serves all three.
 */
val handWrittenWrappers = mapOf(
    "Object" to "GodotObject",
    "RefCounted" to "RefCounted",
    "Node" to "Node",
    "Node2D" to "Node2D",
)

/** The engine classes this task generates a wrapper class for, with their own members inside. */
val generatedWrappers = listOf("Resource", "CanvasItem", "Control", "Label", "Timer")

val apiScalarToKotlin = mapOf(
    "bool" to "Boolean",
    "int" to "Long",
    "float" to "Double",
    "String" to "String",
    "StringName" to "StringName",
)

/** Names Kotlin reserves, plus the `Any` members a generated member may not re-declare. */
val reservedKotlinNames = setOf(
    "as", "break", "continue", "do", "else", "false", "for", "fun", "if", "in", "interface", "is", "null",
    "object", "package", "return", "super", "this", "throw", "true", "try", "typealias", "val", "var",
    "when", "while", "field", "init", "constructor", "companion", "get", "set", "class", "toString",
    "hashCode", "equals",
)

/**
 * The engine classes that can occupy an argument or return position for the classes above — the closed set a
 * signature is tested against, so a `Texture2D` argument is a named gap in the report rather than a type error
 * in the generated file.
 */
val knownObjectTypes = setOf(
    "Object", "RefCounted", "Resource", "Node", "Node2D", "CanvasItem", "Control", "Label", "Timer",
    "Texture2D", "Font", "Material", "StyleBox", "AudioStream", "InputEvent", "Theme", "LabelSettings",
    "Tween", "SceneTree", "Viewport", "Window", "Mesh", "World2D", "CanvasLayer", "MultiplayerAPI",
)

// --- reading the dump ---------------------------------------------------------------------------------

/** One `(class, method, hash)` triple written into the binding by hand. */
class MirrorClaim(val site: String, val className: String, val methodName: String, val hash: Long)

class ApiArg(val name: String, val type: String, val default: String?)

class ApiMethod(
    val name: String,
    val hash: Long,
    val arguments: List<ApiArg>,
    val returnType: String?,
    val isVararg: Boolean,
    val isStatic: Boolean,
    val isVirtual: Boolean,
    val isEditor: Boolean,
    val isConst: Boolean,
    val deprecated: String,
)

class ApiProperty(val name: String, val type: String, val getter: String?, val setter: String?)

class ApiClass(
    val name: String,
    val inherits: String?,
    val methods: List<ApiMethod>,
    val properties: List<ApiProperty>,
    val isRefCounted: Boolean,
    val isInstantiable: Boolean,
)

@Suppress("UNCHECKED_CAST")
fun parseEngineApi(jsonFile: File): Map<String, ApiClass> {
    check(jsonFile.isFile) { "the pinned API dump is missing at $jsonFile" }
    val slurper = Class.forName("groovy.json.JsonSlurper").getDeclaredConstructor().newInstance()
    val parse: Method = slurper.javaClass.getMethod("parse", File::class.java)
    val root = parse.invoke(slurper, jsonFile) as Map<*, *>
    val header = root["header"] as Map<*, *>
    val version = "${header["version_major"]}.${header["version_minor"]}-${header["version_status"]}"
    check(version == apiVersion) {
        "extension_api.json describes ${header["version_full_name"]} ($version) but the binding is pinned to $apiVersion"
    }
    val byName = LinkedHashMap<String, ApiClass>()
    for (entry in root["classes"] as List<*>) {
        val json = entry as Map<*, *>
        val name = json["name"] as? String ?: continue
        val methods = ArrayList<ApiMethod>()
        for (raw in (json["methods"] ?: emptyList<Any>()) as List<*>) {
            val method = raw as Map<*, *>
            val methodName = method["name"] as? String ?: continue
            val arguments = ArrayList<ApiArg>()
            for (rawArg in (method["arguments"] ?: emptyList<Any>()) as List<*>) {
                val arg = rawArg as Map<*, *>
                arguments.add(
                    ApiArg(
                        arg["name"] as? String ?: "?",
                        arg["type"] as? String ?: error("$name.$methodName has an argument with no type"),
                        arg["default_value"] as? String,
                    ),
                )
            }
            val returnValue = method["return_value"] as? Map<*, *>
            methods.add(
                ApiMethod(
                    methodName,
                    (method["hash"] as? Number)?.toLong() ?: error("$name.$methodName has no compat hash"),
                    arguments,
                    (returnValue?.get("type") as? String)?.takeIf { it != "void" },
                    method["is_vararg"] == true,
                    method["is_static"] == true,
                    method["is_virtual"] == true,
                    method["is_editor"] == true,
                    method["is_const"] == true,
                    method["deprecated"] as? String ?: "",
                ),
            )
        }
        val properties = ArrayList<ApiProperty>()
        for (raw in (json["properties"] ?: emptyList<Any>()) as List<*>) {
            val property = raw as Map<*, *>
            val propertyName = property["name"] as? String ?: continue
            // A dotted name is a script-declared member of a registered GDScript class, not a ClassDB property.
            if (propertyName.contains('.')) continue
            properties.add(
                ApiProperty(
                    propertyName,
                    property["type"] as? String ?: error("$name has a property with no type"),
                    (property["getter"] as? String)?.takeIf { it.isNotEmpty() },
                    (property["setter"] as? String)?.takeIf { it.isNotEmpty() },
                ),
            )
        }
        byName[name] = ApiClass(
            name,
            json["inherits"] as? String,
            methods,
            properties,
            json["is_refcounted"] == true,
            json["is_instantiable"] == true,
        )
    }
    return byName
}

/**
 * Every `("Class", "method", <hash>)` triple in the binding, with the file:line it came from.
 *
 * The scan is textual and deliberately wider than one call shape — `method(…)`, `ptrcall(…)` and `callText(…)` all
 * spell the same claim. A triple inside a comment still has to be true: the cheaper mistake to allow is a stale
 * number that reads as documentation, not a real call site.
 */
fun mirroredHashes(sourceRoot: File): List<MirrorClaim> {
    val pattern = Regex(""""([A-Za-z][A-Za-z0-9_]*)",\s*"([a-zA-Z_][A-Za-z0-9_]*)",\s*(\d+)L""")
    val claims = ArrayList<MirrorClaim>()
    sourceRoot.walkTopDown().filter { it.isFile && it.extension == "kt" }.forEach { file ->
        file.readLines().forEachIndexed { index, line ->
            for (match in pattern.findAll(line)) {
                claims.add(
                    MirrorClaim(
                        "${file.name}:${index + 1}",
                        match.groupValues[1],
                        match.groupValues[2],
                        match.groupValues[3].toLong(),
                    ),
                )
            }
        }
    }
    return claims
}

/**
 * The member names the hand-written wrappers already own, keyed by the wrapper class that declares them.
 *
 * Harvested rather than listed, so the day someone writes `fun Node.get_child(…)` by hand the generator stops
 * emitting its own spelling of it. Two properties of the harvest matter:
 *  * **Declarations only.** The first version matched every `val` in these files, so a local named `text` inside
 *    some getter deleted `Label.text` from the generated surface — and the report blamed a wrapper that never had
 *    the member. A class-body member (this repository's four-space indent) counts; a body line does not.
 *  * **Per class, not global.** `StringName.text` and `Vector2.x` are real members but cannot shadow anything a
 *    `Label` wrapper declares, so [occupiedNames] collects only the classes on the receiver's own Kotlin
 *    supertype chain. `rotation` on `Node2D` still keeps `rotation` off `CanvasItem`, which is the case the rule
 *    exists for.
 */
fun handWrittenMemberNames(scriptingDir: File): Map<String, Set<String>> {
    val member = Regex(
        """^ {4}(?:(?:open|override|final|abstract|internal|private|protected|inline|operator|lateinit|suspend)\s+)*""" +
            """(?:fun|val|var)\s+(?:<[^>]*>\s+)?([A-Za-z_][A-Za-z0-9_]*)""",
    )
    val declaration = Regex("""^(?:@\w+\s+)*(?:open |abstract |sealed |data |private |internal |value )*class\s+(\w+)""")
    val names = LinkedHashMap<String, MutableSet<String>>()
    scriptingDir.listFiles { file -> file.extension == "kt" }?.forEach { file ->
        var owner: String? = null
        file.readLines().forEach { line ->
            if (!line.startsWith(" ")) {
                declaration.find(line)?.let { owner = it.groupValues[1] }
                // A primary-constructor property is a member of the class being declared, not of a body.
                if (owner != null) {
                    Regex("""(?:val|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*:""")
                        .findAll(line).forEach { names.getOrPut(owner) { HashSet() }.add(it.groupValues[1]) }
                }
            }
            if (owner != null) member.find(line)?.let { names.getOrPut(owner) { HashSet() }.add(it.groupValues[1]) }
        }
    }
    return names
}

/**
 * The names a generated member of [engineClass] may not re-declare: the members of every hand-written wrapper on
 * its Kotlin supertype chain, which is what a member actually shadows. `GodotScript` roots every wrapper, so its
 * own members ([godot.scripting.GodotScript.instanceId], `emitSignal`) are in the set for every class.
 */
fun occupiedNames(
    api: Map<String, ApiClass>,
    handWrittenMembers: Map<String, Set<String>>,
    engineClass: String,
): Set<String> {
    val names = HashSet<String>()
    handWrittenMembers["GodotScript"]?.let { names.addAll(it) }
    var current = api[engineClass]
    val seen = HashSet<String>()
    while (current != null && seen.add(current.name)) {
        val wrapper = handWrittenWrappers[current.name] ?: current.name
        if (wrapperName(current.name) != null) names.addAll(handWrittenMembers[wrapper] ?: emptySet())
        current = current.inherits?.let { api[it] }
    }
    return names
}

// --- the generation model -----------------------------------------------------------------------------

/** A member the generator decided to emit: the triple to call with, and the Kotlin shape it wears. */
class GenMethod(
    val receiver: String,
    val declaring: String,
    val engineName: String,
    val hash: Long,
    val kotlinName: String,
    val parameters: List<String>,
    val writers: List<String>,
    val returnType: String?,
)

/** A property read and written through an accessor pair, which is what every ClassDB property is. */
class GenProperty(
    val receiver: String,
    val kotlinName: String,
    val engineType: String,
    val getter: Pair<String, ApiMethod>,
    val setter: Pair<String, ApiMethod>?,
)

class ClassReport(
    val name: String,
    val wrapper: String,
    val wrapperKind: String,
    val inherits: String?,
    val methodsTotal: Int,
    val methodsGenerated: Int,
    val methodsCoveredByProperty: Int,
    val methodsSkipped: Map<String, Int>,
    val propertiesTotal: Int,
    val propertiesGenerated: Int,
    val propertiesSkipped: Map<String, Int>,
)

class GenerationResult(
    val methods: List<GenMethod>,
    val properties: List<GenProperty>,
    val reports: List<ClassReport>,
)

fun camelCase(snake: String): String {
    val parts = snake.split('_').filter { it.isNotEmpty() }
    if (parts.isEmpty()) return snake
    return parts.first().lowercase() + parts.drop(1).joinToString("") { it.replaceFirstChar(Char::uppercase) }
}

fun isEnumLike(type: String): Boolean = type.startsWith("enum::") || type.startsWith("bitfield::")

/** The Kotlin wrapper name for an engine class, or null when this binding has no wrapper for it yet. */
fun wrapperName(type: String): String? = handWrittenWrappers[type] ?: type.takeIf { it in generatedWrappers }

/** Whether an engine class's instances are reference counted, walking `inherits` because the dump states the flag once. */
fun isRefCountedClass(api: Map<String, ApiClass>, type: String): Boolean {
    var current = api[type]
    val seen = HashSet<String>()
    while (current != null && seen.add(current.name)) {
        if (current.isRefCounted) return true
        current = current.inherits?.let { api[it] }
    }
    return false
}

/**
 * The engine methods that add or drop a reference on their own receiver.
 *
 * Not generated, on purpose: [godot.scripting.RefCounted] gives a Kotlin-held reference a declared owner
 * (`retainFor`, `release`) and `Godot.instantiateRef` registers the first one. `reference()`/`init_ref()` from a
 * game script take a reference with no owner behind it, which the engine then never drops, and `unreference()` can
 * free an object a Kotlin wrapper is still holding. The read `get_reference_count()` is refused with the same
 * reason because `RefCounted.referenceCount` already answers it — one spelling per question.
 */
val refCountingMethods = setOf("reference", "unreference", "init_ref", "dispose", "get_reference_count")

/** Whether a *method*'s whole signature crosses the boundary, answering the reason it does not. */
fun methodShapeBlocker(api: Map<String, ApiClass>, method: ApiMethod): String? {
    if (method.isVararg) return "vararg"
    if (method.isStatic) return "static (no receiver)"
    if (method.isVirtual) return "virtual (an override, not a call)"
    if (method.isEditor) return "editor-only"
    if (method.deprecated.isNotEmpty()) return "deprecated"
    if (method.name in refCountingMethods) return "manual reference counting belongs to the wrapper"
    val type = method.returnType
    when {
        type == null -> Unit
        type in apiScalarToKotlin.keys -> Unit
        type in knownObjectTypes -> {
            if (wrapperName(type) == null) return "return $type has no wrapper yet"
            // The ownership gap, stated rather than papered over: `callGenerated` reads the returned Variant as an id
            // and destroys it, so for a reference counted answer the id outlives the only reference the engine handed
            // this side. `Object` is refused for the same reason with the class unknown. Nodes are not: the Variant
            // holds no reference on one, so the id is all the engine ever gave.
            if (type == "Object" || isRefCountedClass(api, type)) {
                return "return $type is reference counted: the Variant path keeps no reference"
            }
        }
        else -> return "return type $type"
    }
    for (argument in method.arguments) {
        when {
            argument.type in apiScalarToKotlin.keys -> Unit
            argument.type in knownObjectTypes -> {
                if (wrapperName(argument.type) == null) {
                    return "argument ${argument.name}: ${argument.type} has no wrapper yet"
                }
            }
            else -> return "argument ${argument.name}: ${argument.type}"
        }
    }
    return null
}

/** An engine default literal in Kotlin form, or null when there is none or it cannot be spelled here. */
fun kotlinDefault(type: String, literal: String?): String? = when {
    literal == null -> null
    type == "bool" && (literal == "true" || literal == "false") -> literal
    type == "int" && literal.matches(Regex("-?\\d+")) -> "${literal}L"
    // The dump writes a whole-number real as `0`, which in Kotlin is an Int; a Double parameter needs the point.
    type == "float" && literal.matches(Regex("-?\\d+")) -> "${literal}.0"
    type == "float" && literal.matches(Regex("-?\\d+\\.\\d+")) -> literal
    // A `$` inside an engine default would read as a Kotlin string template, and a backslash as an escape; the
    // dump has neither today, and a parameter without a default is cheaper than a mis-transcribed one.
    type == "String" && literal.matches(Regex(""""[^"\\$]*"""")) -> literal
    type == "StringName" && literal.matches(Regex(""""[^"\\$]*"""")) -> "StringName(${literal})"
    type in knownObjectTypes && literal == "null" -> "null"
    else -> null
}

fun sArgFor(type: String, expression: String, nullable: Boolean): String = when {
    type == "bool" -> "SArg.Flag($expression)"
    type == "int" -> "SArg.Number($expression)"
    type == "float" -> "SArg.Decimal($expression)"
    type == "String" -> "SArg.Text($expression)"
    type == "StringName" -> "SArg.Name($expression.text)"
    // A parameter the dump defaults to `null` is the one shape that may be handed nothing, and a NIL Variant is
    // what the engine's own `ERR_FAIL_NULL` guards read. Anything else is a live wrapper or a refusal.
    nullable -> "if ($expression == null) SArg.Nil else SArg.Object($expression.instanceId)"
    else -> "SArg.Object($expression.instanceId)"
}

/** The Kotlin type an argument is declared with; an object the dump defaults to `null` is nullable. */
fun kotlinParameterType(type: String, defaultLiteral: String?): String = apiScalarToKotlin[type]
    ?: if (defaultLiteral == "null") "${wrapperName(type)}?" else "${wrapperName(type)}"

/** The Kotlin type a return value or property is declared with. Objects are nullable; the dump promises less. */
fun kotlinResultType(type: String): String? = apiScalarToKotlin[type] ?: wrapperName(type)?.plus("?")

fun resolveMethod(api: Map<String, ApiClass>, from: String, name: String): Pair<String, ApiMethod>? {
    var current: String? = from
    while (current != null) {
        val found = api[current]?.methods?.firstOrNull { it.name == name }
        if (found != null) return current to found
        current = api[current]?.inherits
    }
    return null
}

/** A property's getter: no arguments, and an answer of the property's own type — or an enum, which is INT. */
fun getterFits(propertyType: String, accessor: ApiMethod): Boolean =
    !accessor.isVararg && !accessor.isStatic && !accessor.isVirtual && accessor.deprecated.isEmpty() &&
        accessor.arguments.isEmpty() &&
        (accessor.returnType == propertyType || isEnumLike(accessor.returnType ?: ""))

/** A property's setter: exactly one argument of the property's own type, or an enum-shaped one. */
fun setterFits(propertyType: String, accessor: ApiMethod): Boolean =
    !accessor.isVararg && !accessor.isStatic && !accessor.isVirtual && accessor.deprecated.isEmpty() &&
        accessor.arguments.size == 1 &&
        (accessor.arguments[0].type == propertyType || isEnumLike(accessor.arguments[0].type))

fun generatedMethod(receiver: String, declaring: String, method: ApiMethod, kotlinName: String): GenMethod {
    val parameters = ArrayList<String>()
    val writers = ArrayList<String>()
    method.arguments.forEachIndexed { index, argument ->
        val literal = kotlinDefault(argument.type, argument.default)
        val candidate = camelCase(argument.name).ifEmpty { "arg$index" }
        val name = if (candidate in reservedKotlinNames || parameters.any { it.startsWith("$candidate:") }) "arg$index" else candidate
        val kotlinType = kotlinParameterType(argument.type, argument.default)
        parameters.add(if (literal != null) "$name: $kotlinType = $literal" else "$name: $kotlinType")
        writers.add(sArgFor(argument.type, name, argument.default == "null"))
    }
    return GenMethod(receiver, declaring, method.name, method.hash, kotlinName, parameters, writers, method.returnType)
}

/**
 * Decide every class once: what to emit, and the reason for everything refused.
 *
 * Properties are decided first, and the accessor pair a generated property covers is then *not* emitted as a
 * method — `set_text`/`get_text` become `Label.text` and nothing else. When the property itself is refused (a
 * hand-written name, an unsupported type) both methods stay candidates, so a refusal here never takes the last
 * route to the engine's value away.
 */
fun buildModel(api: Map<String, ApiClass>, handWrittenMembers: Map<String, Set<String>>): GenerationResult {
    val methods = ArrayList<GenMethod>()
    val properties = ArrayList<GenProperty>()
    val reports = ArrayList<ClassReport>()

    for (className in apiClasses) {
        val engine = api[className] ?: error("the pinned dump has no class $className")
        val receiver = handWrittenWrappers[className] ?: className
        val occupied = occupiedNames(api, handWrittenMembers, className)
        val coveredAccessors = HashSet<String>()
        val propertySkips = LinkedHashMap<String, Int>()
        var propertiesGenerated = 0

        for (property in engine.properties.sortedBy { it.name }) {
            val kotlinName = camelCase(property.name)
            val blocker = when {
                property.getter == null -> "no getter"
                kotlinName in reservedKotlinNames -> "reserved Kotlin name"
                kotlinName in occupied -> "already on the hand-written wrapper"
                property.type in apiScalarToKotlin.keys -> null
                property.type in knownObjectTypes && wrapperName(property.type) == null ->
                    "type ${property.type} has no wrapper yet"
                // The same ownership gap [methodShapeBlocker] states for a return value — and a property read *is* a
                // return value: the getter's Variant is the only reference the engine hands this side.
                property.type in knownObjectTypes && isRefCountedClass(api, property.type) ->
                    "type ${property.type} is reference counted: the Variant path keeps no reference"
                property.type in knownObjectTypes -> null
                else -> "type ${property.type}"
            }
            if (blocker != null) {
                propertySkips[blocker] = (propertySkips[blocker] ?: 0) + 1
                continue
            }
            val getter = resolveMethod(api, className, property.getter!!)
            if (getter == null) {
                propertySkips.merge("getter ${property.getter} not found", 1, Int::plus)
                continue
            }
            if (!getterFits(property.type, getter.second)) {
                propertySkips.merge("getter ${property.getter} returns ${getter.second.returnType}", 1, Int::plus)
                continue
            }
            var setter: Pair<String, ApiMethod>? = null
            if (property.setter != null) {
                val found = resolveMethod(api, className, property.setter)
                if (found == null) {
                    propertySkips.merge("setter ${property.setter} not found", 1, Int::plus)
                    continue
                }
                if (!setterFits(property.type, found.second)) {
                    propertySkips.merge(
                        "setter ${property.setter} takes ${found.second.arguments.firstOrNull()?.type ?: "nothing"}",
                        1, Int::plus,
                    )
                    continue
                }
                setter = found
                coveredAccessors.add(property.setter)
            }
            properties.add(GenProperty(receiver, kotlinName, property.type, getter, setter))
            coveredAccessors.add(property.getter)
            propertiesGenerated++
        }

        val methodSkips = LinkedHashMap<String, Int>()
        var methodsGenerated = 0
        var coveredByProperty = 0
        for (method in engine.methods.sortedBy { it.name }) {
            if (method.name in coveredAccessors) {
                coveredByProperty++
                continue
            }
            val blocker = methodShapeBlocker(api, method)
            val kotlinName = camelCase(method.name)
            val reason = when {
                blocker != null -> blocker
                kotlinName in reservedKotlinNames -> "reserved Kotlin name"
                kotlinName in occupied -> "already on the hand-written wrapper"
                methods.any { it.receiver == receiver && it.kotlinName == kotlinName && it.parameters.size == method.arguments.size } ->
                    "duplicate Kotlin name $kotlinName"
                else -> null
            }
            if (reason != null) {
                methodSkips[reason] = (methodSkips[reason] ?: 0) + 1
                continue
            }
            methods.add(generatedMethod(receiver, className, method, kotlinName))
            methodsGenerated++
        }

        reports.add(
            ClassReport(
                className, receiver,
                if (className in handWrittenWrappers) "extension" else "class",
                engine.inherits, engine.methods.size, methodsGenerated, coveredByProperty, methodSkips,
                engine.properties.size, propertiesGenerated, propertySkips,
            ),
        )
    }
    return GenerationResult(methods, properties, reports)
}

// --- emission -----------------------------------------------------------------------------------------

val generationHeader = "// Generated by :generateEngineApi from godot-api/$apiVersion/extension_api.json. Do not edit.\n" +
    "// Each (class, name, hash) triple is the dump's own; :verifyEngineApi fails the build when the hand-written\n" +
    "// triples in src/nativeMain stop agreeing with it.\n"

fun triple(receiver: String, declaring: String, name: String, hash: Long): String =
    "$receiver, \"$declaring\", \"$name\", ${hash}L"

/** The reader for one declared return type, refusing anything else the engine might answer. */
fun callExpression(triple: String, writers: List<String>, returnType: String?): String {
    val arguments = if (writers.isEmpty()) triple else "$triple, " + writers.joinToString(", ")
    return when (returnType) {
        null -> "EngineCall.void($arguments)"
        "bool" -> "EngineCall.boolean($arguments)"
        "int" -> "EngineCall.long($arguments)"
        "float" -> "EngineCall.double($arguments)"
        "String" -> "EngineCall.string($arguments)"
        "StringName" -> "EngineCall.stringName($arguments)"
        else -> {
            val wrapper = wrapperName(returnType)
            "EngineCall.objectIdOrNull($arguments)?.let { $wrapper().also { value -> value.instanceId = it } }"
        }
    }
}

fun renderMethod(member: GenMethod, extension: Boolean): String {
    val indent = if (extension) "" else "    "
    val target = if (extension) "${member.receiver}." else ""
    val returnType = kotlinResultType(member.returnType ?: "")
    val signature = "fun $target${member.kotlinName}(${member.parameters.joinToString(", ")})" +
        (if (returnType == null) "" else ": $returnType")
    val body = callExpression(triple("instanceId", member.declaring, member.engineName, member.hash), member.writers, member.returnType)
    return buildString {
        append(indent).append("/** `").append(member.declaring).append('.').append(member.engineName).append('`')
        if (returnType != null) append(" answers ").append(returnType)
        append(" — generated from the pinned ").append(apiVersion).append(" dump. */\n")
        append(indent).append(signature).append(" =\n")
        append(indent).append("    ").append(body).append("\n")
    }
}

fun renderProperty(property: GenProperty, extension: Boolean): String {
    val indent = if (extension) "" else "    "
    val target = if (extension) "${property.receiver}." else ""
    val type = kotlinResultType(property.engineType)!!
    val getter = property.getter
    val read = callExpression(triple("instanceId", getter.first, getter.second.name, getter.second.hash), emptyList(), property.engineType)
    val written = property.setter?.let { accessor ->
        // Every object property is declared nullable here, so its setter writes the NIL form the engine's own
        // `set_owner(null)` spelling reaches.
        val writer = sArgFor(property.engineType, "value", property.engineType !in apiScalarToKotlin.keys)
        val arguments = triple("instanceId", accessor.first, accessor.second.name, accessor.second.hash) + ", $writer"
        "\n$indent    set(value) { EngineCall.void($arguments) }"
    } ?: ""
    return buildString {
        append(indent).append("/** `").append(property.engineType)
        append("`, read by `").append(getter.second.name).append('`')
        append(property.setter?.let { ", written by `${it.second.name}`" } ?: ", with no setter in the dump")
        append(" — generated from the pinned ").append(apiVersion).append(" dump. */\n")
        append(indent).append(if (property.setter == null) "val " else "var ")
        append(target).append(property.kotlinName).append(": ").append(type).append('\n')
        append(indent).append("    get() = ").append(read).append(written).append('\n')
    }
}

fun emit(result: GenerationResult, api: Map<String, ApiClass>, outDir: File) {
    outDir.deleteRecursively()
    outDir.mkdirs()
    val imports = "package godot.api\n\n" +
        "import godot.binding.EngineCall\nimport godot.binding.NodeAccess\nimport godot.binding.SArg\n" +
        "import godot.scripting.Callable\nimport godot.scripting.GodotObject\nimport godot.scripting.Node\n" +
        "import godot.scripting.Node2D\nimport godot.scripting.RefCounted\nimport godot.scripting.StringName\n\n"
    for (className in apiClasses) {
        val receiver = handWrittenWrappers[className] ?: className
        val extension = className in handWrittenWrappers
        val classMethods = result.methods.filter { it.receiver == receiver }
            .sortedWith(compareBy({ it.kotlinName }, { it.parameters.size }, { it.engineName }))
        val classProperties = result.properties.filter { it.receiver == receiver }.sortedBy { it.kotlinName }
        val text = buildString {
            append(generationHeader)
            append(imports)
            if (!extension) {
                append("/**\n")
                append(" * The generated wrapper for the engine's `$className`, from the pinned $apiVersion dump.\n")
                append(" *\n")
                append(" * Like every wrapper in this binding it is a **borrow**: it holds an id, re-validates it at the call\n")
                append(" * boundary, and owns nothing. `wrap(id)` and the `as").append(receiver).append("OrNull()` downcast are how one is\n")
                append(" * obtained, and a member the dump answers with a `$className` gives back a wrapper for the object the engine\n")
                append(" * really returned.\n")
                append(" */\n")
                append("open class $receiver : ${nearestWrappedAncestor(api, className)}() {\n")
                append("    companion object {\n")
                append("        /** A borrowed wrapper for [id]. No class test: the caller says what it holds. */\n")
                append("        fun wrap(id: Long): $receiver = $receiver().also { it.instanceId = id }\n")
                append("    }\n\n")
            }
            for (property in classProperties) append(renderProperty(property, extension)).append('\n')
            for (member in classMethods) append(renderMethod(member, extension)).append('\n')
            if (!extension) append("}\n")
        }
        File(outDir, "engine-${className.lowercase()}.kt").writeText(text)
    }
    File(outDir, "engine-api-stats.kt").writeText(renderStats(result.reports))
}

fun nearestWrappedAncestor(api: Map<String, ApiClass>, engineClass: String): String {
    var current = api[engineClass]?.inherits
    while (current != null) {
        handWrittenWrappers[current]?.let { return it }
        if (current in generatedWrappers) return current
        current = api[current]?.inherits
    }
    error("$engineClass has no wrapped ancestor to inherit from")
}

fun renderStats(reports: List<ClassReport>): String {
    val totals = reports.fold(intArrayOf(0, 0, 0, 0)) { sum, report ->
        intArrayOf(
            sum[0] + report.methodsGenerated, sum[1] + report.methodsSkipped.values.sum(),
            sum[2] + report.propertiesGenerated, sum[3] + report.propertiesSkipped.values.sum(),
        )
    }
    return buildString {
        append(generationHeader)
        append("package godot.api\n\n")
        append("import godot.binding.NodeAccess\nimport godot.scripting.GodotObject\n\n")
        append("/**\n")
        append(" * What this build generated, as the running binary states it.\n")
        append(" *\n")
        append(" * `logs/development/api-coverage.json` is the long form, written by the same pass that emitted these numbers.\n")
        append(" * `desktop:api_probe` prints [engineApiStatsLine] and `dev.py` compares it with that report, so a binary that\n")
        append(" * claims a different surface than the build recorded is caught by the regression rather than by reading.\n")
        append(" */\n")
        append("object EngineApiStats {\n")
        append("    const val API_VERSION: String = \"").append(apiVersion).append("\"\n")
        append("    const val CLASSES: Int = ").append(reports.size).append('\n')
        append("    const val METHODS_GENERATED: Int = ").append(totals[0]).append('\n')
        append("    const val METHODS_SKIPPED: Int = ").append(totals[1]).append('\n')
        append("    const val PROPERTIES_GENERATED: Int = ").append(totals[2]).append('\n')
        append("    const val PROPERTIES_SKIPPED: Int = ").append(totals[3]).append('\n')
        append("}\n\n")
        append("/** The one line `desktop:api_probe` prints, and `dev.py` compares with the coverage report. */\n")
        append("fun engineApiStatsLine(): String =\n")
        append("    \"classes=\" + EngineApiStats.CLASSES +\n")
        append("    \" methods=\" + EngineApiStats.METHODS_GENERATED +\n")
        append("    \" properties=\" + EngineApiStats.PROPERTIES_GENERATED +\n")
        append("    \" skipped=\" + (EngineApiStats.METHODS_SKIPPED + EngineApiStats.PROPERTIES_SKIPPED)\n\n")
        for (name in generatedWrappers) {
            append("/** The runtime downcast for a generated wrapper: the engine's own class test, not a declared type. */\n")
            append("fun GodotObject.as").append(name).append("OrNull(): ").append(name).append("? =\n")
            append("    if (NodeAccess.isClassOf(instanceId, \"").append(name).append("\")) ").append(name).append(".wrap(instanceId) else null\n\n")
            append("fun GodotObject.as").append(name).append("(): ").append(name).append(" =\n")
            append("    as").append(name).append("OrNull() ?: error(\"Godot object \$instanceId is not a ").append(name).append("\")\n\n")
        }
    }
}

// --- the report ---------------------------------------------------------------------------------------

fun renderCoverageJson(reports: List<ClassReport>, claims: Int): String = buildString {
    append("{\n")
    append("  \"dump\": \"godot-api/$apiVersion/extension_api.json\",\n")
    append("  \"apiVersion\": \"$apiVersion\",\n")
    append("  \"handWrittenHashesChecked\": $claims,\n")
    append("  \"classes\": [\n")
    reports.forEachIndexed { index, report ->
        append("    {\n")
        append("      \"name\": \"").append(report.name).append("\",\n")
        append("      \"wrapper\": \"").append(report.wrapper).append("\",\n")
        append("      \"wrapperKind\": \"").append(report.wrapperKind).append("\",\n")
        append("      \"inherits\": ").append(report.inherits?.let { "\"$it\"" } ?: "null").append(",\n")
        append("      \"methods\": { \"total\": ").append(report.methodsTotal)
        append(", \"generated\": ").append(report.methodsGenerated)
        append(", \"coveredByProperty\": ").append(report.methodsCoveredByProperty)
        append(", \"skipped\": ").append(jsonCounts(report.methodsSkipped)).append(" },\n")
        append("      \"properties\": { \"total\": ").append(report.propertiesTotal)
        append(", \"generated\": ").append(report.propertiesGenerated)
        append(", \"skipped\": ").append(jsonCounts(report.propertiesSkipped)).append(" }\n")
        append("    }").append(if (index == reports.lastIndex) "" else ",").append('\n')
    }
    append("  ],\n")
    val totals = reports.fold(intArrayOf(0, 0, 0, 0, 0, 0, 0)) { sum, report ->
        intArrayOf(
            sum[0] + report.methodsTotal, sum[1] + report.methodsGenerated,
            sum[2] + report.methodsCoveredByProperty, sum[3] + report.methodsSkipped.values.sum(),
            sum[4] + report.propertiesTotal, sum[5] + report.propertiesGenerated,
            sum[6] + report.propertiesSkipped.values.sum(),
        )
    }
    append("  \"totals\": {\n")
    append("    \"classes\": ").append(reports.size).append(",\n")
    append("    \"methodsTotal\": ").append(totals[0]).append(", \"methodsGenerated\": ").append(totals[1])
    append(", \"methodsCoveredByProperty\": ").append(totals[2]).append(", \"methodsSkipped\": ").append(totals[3]).append(",\n")
    append("    \"propertiesTotal\": ").append(totals[4]).append(", \"propertiesGenerated\": ").append(totals[5])
    append(", \"propertiesSkipped\": ").append(totals[6]).append('\n')
    append("  }\n")
    append("}\n")
}

/**
 * Reason → count. A reason names the offending engine type, so it is escaped here rather than pulled from a
 * library: this build has no JSON writer, and the only characters that can reach this are those of a type name.
 */
fun jsonCounts(counts: Map<String, Int>): String =
    if (counts.isEmpty()) "{}" else counts.entries.sortedBy { it.key }.joinToString(", ", "{ ", " }") {
        "\"" + it.key.replace("\\", "\\\\").replace("\"", "\\\"") + "\": " + it.value
    }

// --- the tasks ----------------------------------------------------------------------------------------

tasks.register("verifyEngineApi") {
    group = "godot-kotlin"
    description = "Fails the build when a hand-written method hash in the binding disagrees with the pinned extension_api.json"
    val sourceRoot = file("src/nativeMain/kotlin")
    inputs.file(apiDump)
    inputs.dir(sourceRoot)
    doLast {
        val api = parseEngineApi(apiDump)
        val claims = mirroredHashes(sourceRoot)
        val problems = ArrayList<String>()
        for (claim in claims) {
            val engine = api[claim.className]?.methods?.firstOrNull { it.name == claim.methodName }
            when {
                engine == null -> problems += "${claim.site}: ${claim.className}.${claim.methodName} is not a method of $apiVersion"
                engine.hash != claim.hash -> problems +=
                    "${claim.site}: ${claim.className}.${claim.methodName} says ${claim.hash}, the dump says ${engine.hash}"
            }
        }
        if (problems.isNotEmpty()) {
            throw org.gradle.api.GradleException(
                "extension_api.json and the binding disagree:\n" +
                    problems.joinToString("\n") { "  - $it" } +
                    "\n${claims.size} hand-written hashes checked against ${api.size} classes.",
            )
        }
        logger.lifecycle("verifyEngineApi: ${claims.size} hand-written method hashes match the pinned $apiVersion dump")
    }
}

tasks.register("generateEngineApi") {
    group = "godot-kotlin"
    description = "Generates godot.api from the pinned extension_api.json and writes logs/development/api-coverage.json"
    dependsOn("verifyEngineApi")
    val scriptingDir = file("src/nativeMain/kotlin/godot/scripting")
    inputs.file(apiDump)
    inputs.dir(scriptingDir)
    outputs.dir(generatedApiDir)
    outputs.file(coverageReport)
    doLast {
        val api = parseEngineApi(apiDump)
        val result = buildModel(api, handWrittenMemberNames(scriptingDir))
        emit(result, api, generatedApiDir)
        val claims = mirroredHashes(file("src/nativeMain/kotlin"))
        coverageReport.parentFile.mkdirs()
        coverageReport.writeText(renderCoverageJson(result.reports, claims.size))
        val totals = result.reports.fold(intArrayOf(0, 0, 0, 0)) { sum, report ->
            intArrayOf(
                sum[0] + report.methodsGenerated, sum[1] + report.methodsSkipped.values.sum(),
                sum[2] + report.propertiesGenerated, sum[3] + report.propertiesSkipped.values.sum(),
            )
        }
        logger.lifecycle(
            "generateEngineApi: ${result.reports.size} classes, ${result.methods.size} methods and " +
                "${result.properties.size} properties emitted; ${totals[1]} methods and ${totals[3]} properties " +
                "skipped with reasons in ${coverageReport.name}",
        )
    }
}
