// ---------------------------------------------------------------------------
// #17 — the build-time script table generator.
//
// Why at build time and not at runtime: Kotlin/Native has **no reflective enumeration surface**
// (`kotlin.reflect.full`, `KClass.members/functions/properties`, `KCallable.call` are unresolved in the
// native stdlib — spec §4, spike 6, `logs/spike6-ktprobe-compile-errors.log`), and annotations are
// equally unreadable at runtime. A compiled class cannot describe itself to Godot, so the only remaining
// origin for the engine-facing method/property/signal table is the **source text**, read here. The
// dispatch layer and the 26 `ScriptInstanceInfo3` callbacks do not change.
//
// Input:  `src/scripts/kotlin/*.kt` — the only directory the generator reads, and the directory
// build.gradle.kts adds to `nativeMain` as a source set. Two consumers, in that order:
//          * the **compiler** builds it, because clause ③ below ("生成代码实际调用用户类") cannot be met by a class
//            that was never compiled. Before this batch the dylib's `Player` was a hand-written stand-in in
//            `KotlinScriptMethods.kt` and no script source was compiled at all.
//          * this **generator** reads the same bytes as the source of the engine-facing table, so the table and
//            the class it calls are the same declarations by construction.
//        `../test-project/scripts/` is **not** an input: it is `res://scripts/`, where `KotlinFormatLoader`
//        reads the script as text for the editor to show and breakpoint. `:deployScriptSources` copies the
//        compiled `.kt` there as part of the deploy step; it is a build output of the deploy, not a source.
// Output: `build/generated/godotScripts/*.kt`, added to the `nativeMain` source set by build.gradle.kts.
//         The directory is wiped before generation, so a deleted or renamed script cannot leave a stale
//         table behind (spec §8 6.8 clause ①).
//
// Supported subset — anything outside it fails the build with a file:line message, never silently
// (clause ⑥):
//   * one script class per file: `class Name : GodotScript()` or `: Node2D()`, body opens on that line,
//     file declares a package (the default package cannot be named from `godot.binding`).
//   * exported properties: `@Export var|val name: Long|Double = <numeric literal>`, optionally
//     `@Export(range = "min,max,step")`, either on one line or with the property on the next. `val` ⇒
//     listed and readable, never writable. The initializer *is* the revert default. Boolean/String
//     literal defaults are supported too; string interpolation in defaults is rejected.
//     #48 adds the two shapes a scene actually needs: a **reference** export (`Node?`, `Node2D?`, `RefCounted?` —
//     nullable is required, `null` is the only value a script source can name for it, and a node export needs a
//     `: Node2D()` class because a reference to a node means nothing outside a tree) and a **container** export
//     (`List<…>` of Long/Double/Boolean/String/Node/Node2D/RefCounted, `Map<String, …>` of the same seven), whose
//     only legal default is the empty `listOf()`/`mapOf()`. Both publish GDScript's own Inspector metadata —
//     see [exportShape] for where every one of those numbers comes from.
//   * plain fields (`var bumps = 0L`, `private var readyCount = 0`, no `@Export`) are accepted and
//     ignored: they never cross the boundary, so only `@Export` properties are type-constrained.
//   * signals: `@Signal fun name(...)` with Unit return; metadata comes from its signature.
//     The Kotlin body emits through `Node.emitSignal(::name, ...)`, a `KFunctionN` reference to the declaration
//     itself, so the arity and every parameter type are checked by the compiler before the engine is reached
//     (Godot's own `emit_signalp` never checks them — it forwards the emitter's argument array untouched).
//     Emission covers 0 through 4 arguments of Long / Double / Boolean / String / StringName / Node / Node2D /
//     RefCounted / GodotObject;
//     a wider signal or a container/Callable argument is refused at generation, see [signalArgumentTypes].
//   * methods: `fun name(a: T, b: U): R` with a single-line signature; body is either `{` on its own
//     line or on the signature line (skipped to the matching `}`), or `= expression` on one line.
//     T and R in Long / Double / Boolean / String / StringName / Node / Node2D / RefCounted / GodotObject /
//     Callable / List<Long or Double or Boolean or String or Node or Node2D or RefCounted or GodotObject> /
//     Map<String, one of those same eight element types>;
//     no annotation or `Unit` means void. A script names the
//     types the boundary can carry — never a cinterop type, so `String` is the only *loose* text type and the
//     reader for a declared `String` is the tolerant one (`frame.stringArg`). `StringName` is the strict one: it
//     reads both spellings too, but writes and publishes a real `TYPE_STRING_NAME`. Containers come in exactly
//     these sixteen
//     spellings — the four scalar element types plus `Node`/`Node2D`/`RefCounted`/`GodotObject`, as `List<…>` and as
//     `Map<String, …>` values — because the element rule is the scalar parameter rule applied elementwise: INT
//     widens into a Double list the way it widens into a Double parameter, nothing else converts, and an object
//     element is checked by the same class test the scalar parameter uses (`isNode`/`isNode2D`/`isRefCounted`, or
//     `ObjectDB` liveness alone for `GodotObject`, which promises no class).
//     The comma inside `<…>` is what the bracket-aware parameter split exists for, and whitespace is
//     normalised so `Map<String,Long>` is the same declared type as `Map<String, Long>`.
//   * rejected: `Int`/`Float` at the boundary (engine INT is int64, engine FLOAT is double — accepting them
//     would truncate silently), a container of `StringName` (the scalar name type has a writer, an element does
//     not), nested containers (`List<List<Long>>` — an element would need its own element rule) and a container
//     of `Callable` (same reason: `GodotContainers` deliberately reads only scalars and object ids), an
//     `Object`-typed export in any shape (`GodotObject` promises no class for the Inspector to filter on, and
//     GDScript's parser refuses the identical export), default
//     parameter values, varargs, method-level generics, secondary
//     constructors, `init` blocks, `companion object`, nested classes, top-level functions or properties,
//     two braces on one line, multi-line signatures, a quote inside string interpolation, character literals.
//
// Every table entry is emitted as a **named function**, because the M2-F probe measured an inline lambda
// to be a breakpoint dead zone: a `file:line` request inside one resolved to `$init_global` and stopped on
// a comment line (spec §4, M2-F conclusion 2 → clause ⑦).
// ---------------------------------------------------------------------------

import java.io.File

val scriptSourceDir = file("src/scripts/kotlin")
val generatedScriptDir = layout.buildDirectory.dir("generated/godotScripts").get().asFile

/**
 * The `res://` directory `:deployScriptSources` copies the script sources into, with the trailing slash.
 *
 * The path registry below is keyed on exactly this, because the path a `ResourceFormatLoader` is handed is
 * the *deployed* path, not the `binding/src/scripts/kotlin` directory the generator reads. The two are kept
 * in step by `deployScriptSources`, which copies every `.kt` in that directory to `../test-project/scripts/`;
 * a script that exists in the source directory but not under this root is unresolvable at load time, which
 * is a build/packaging bug and has to fail the load rather than mount some other class.
 *
 * (Rewriting this comment: a glob written out longhand. `kotlin/` followed by `*` closes and reopens a block
 * comment here, because Kotlin block comments nest, and the tail of this script then parses as comment —
 * which registers no tasks at all and fails the build only when something asks for one of them.)
 */
val scriptResRoot = "res://scripts/"

/**
 * What each supported Kotlin type maps to across the engine boundary, by generated accessor name.
 *
 * There is exactly one reader per type, and the generated code calls it by that name — no wrapper types, no
 * per-call-site choice of accessor. `stringArg` therefore has to be the tolerant text reader: the Inspector
 * hands `_get_property_warning` a `StringName`-valued Variant
 * ([editor/inspector/editor_inspector.cpp:309-315](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L309))
 * while a GDScript driver naturally writes a String
 * (`phase1j.gd:214`'s `callv(…, ["lives"])`), and a script has no `StringName` type to declare. Rendering
 * either to text is lossless, so the tolerance lives in the reader, not in the table.
 */
class EngineType(
    val variantEnum: String,
    val propValueClass: String?,
    val reader: String,
    val writer: String,
    val exportable: Boolean,
)

val engineTypes = mapOf(
    "Long" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", "IntValue", "longArg", "returnLong", true),
    "Double" to EngineType("GDEXTENSION_VARIANT_TYPE_FLOAT", "FloatValue", "doubleArg", "returnDouble", true),
    "Boolean" to EngineType("GDEXTENSION_VARIANT_TYPE_BOOL", "BoolValue", "boolArg", "returnBoolean", true),
    "String" to EngineType("GDEXTENSION_VARIANT_TYPE_STRING", "StringValue", "stringArg", "returnString", true),
    // The engine's interned name. It reads like `String` and is not the same Variant: the reader accepts either
    // spelling (a driver writes `"hero"`, the engine writes `&"hero"`), while the *writer* builds a real
    // `TYPE_STRING_NAME` through `variant_construct`, and the published metadata says STRING_NAME — which is what
    // lets GDScript assign the answer to a `StringName` variable without a conversion. `propValueClass` is null
    // because the Inspector's text widget hands over a String, not a name (task #21).
    "StringName" to EngineType("GDEXTENSION_VARIANT_TYPE_STRING_NAME", null, "stringNameArg", "returnStringName", false),
    // The object boundary. Both directions carry an OBJECT Variant; the *class* distinction is enforced
    // twice — statically at the generated call site (the readers and writers are typed per declared class)
    // and at run time by `object_cast` in `ScriptCallFrame.nodeArg/node2DArg`. `propValueClass` is null
    // because the export channel does not go through a per-type value class at all: the generated accessors
    // name `ObjectValue` and read the wrapper's `instanceId` (#48), which is the one representation that
    // survives a save/reload, where a pointer does not.
    "Node" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "nodeArg", "returnNode", true),
    "Node2D" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "node2DArg", "returnNode2D", true),
    // The reference-counted half of the object boundary. Same OBJECT Variant, a different runtime class test,
    // and a different ownership contract: the wrapper a script *receives* borrows, while one it gets from
    // `Godot.instantiateRef` owns a registered reference. See `godot.scripting.RefCounted`.
    // As an export it is held by `PropertyRefs`, never by the borrowed wrapper the generated writer builds.
    "RefCounted" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "refCountedArg", "returnRefCounted", true),
    // The *unclassed* object: any engine object `ObjectDB` answers for, with no class promised in either
    // direction. C# writes this as `Godot.GodotObject`; here it is the declared type a script uses for a mixed
    // inventory or a hit list from several queries, and the wrapper's `asNodeOrNull`/`asRefCountedOrNull` is where
    // the class question actually gets answered. See `godot.scripting.GodotObject`.
    // Exportable=false is not a gap in this binding: GDScript's own parser refuses an `Object`-typed `@export`
    // for the same reason (`export type can only be built-in, a resource, a node, or an enum`), because an
    // Inspector filter needs a class to filter on. Mirroring the refusal is what keeps the two languages'
    // metadata identical.
    "GodotObject" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "objectArg", "returnGodotObject", false),
    // The callable boundary, and the only type whose *wrapper* has three lifetimes rather than two: an argument is
    // a borrow of the caller's Variant that `siCall` expires at the end of the call, `retainFor` copies one into a
    // slot owned by the script instance, and `Godot.makeCallable` hands GDScript a callable built here. Both
    // directions cross as a CALLABLE Variant and neither is Inspector-visible, so `propValueClass` is null. See
    // `godot.scripting.Callable`.
    "Callable" to EngineType("GDEXTENSION_VARIANT_TYPE_CALLABLE", null, "callableArg", "returnCallable", false),
    // The container boundary. A parameter is a **snapshot** walked out of the caller's Variant
    // (`variant_get_indexed`/`variant_get_keyed` — the array itself is never retained, so a later mutation by
    // GDScript is invisible); a return value is built here and handed over by `variant_duplicate`. The element
    // set is the four scalars, so each list and map has four spellings: an element is read by the same rule as
    // the matching scalar parameter (`longArg` INT-only, `doubleArg` INT-or-FLOAT, `boolArg` BOOL-only,
    // `stringArg` STRING-or-STRING_NAME). `[Node2D]` and `{1: 2}` are refused rather than coerced, and
    // `propValueClass` is null for every container because the generated accessors name `ArrayValue`/
    // `DictionaryValue` directly, with the element rule taken from the property table (#48).
    "List<Long>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "longListArg", "returnLongList", true),
    "List<Double>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "doubleListArg", "returnDoubleList", true),
    "List<Boolean>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "booleanListArg", "returnBooleanList", true),
    "List<String>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "stringListArg", "returnStringList", true),
    "Map<String, Long>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "longMapArg", "returnLongMap", true),
    "Map<String, Double>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "doubleMapArg", "returnDoubleMap", true),
    "Map<String, Boolean>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "booleanMapArg", "returnBooleanMap", true),
    "Map<String, String>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "stringMapArg", "returnStringMap", true),
    // The container that holds objects — #44. Same ARRAY/DICTIONARY Variant as the scalar six, with one more rule:
    // an element crosses as its **instance id**, read without dereferencing anything
    // (`variant_get_object_instance_id`), so a freed object refuses the whole container instead of handing the
    // script — or GDScript, for a return value — a Variant whose pointer dangles. The declared element class is
    // checked per element (`is_node` / `is_node_2d` / `is_ref_counted`), and one mismatch refuses the whole array,
    // exactly as a wrong scalar element does. A *return* value takes the other half of the contract: each
    // RefCounted element is written through `Variant(Object *)`, which `init_ref()`s, so the array GDScript
    // receives owns one reference per element while the script's wrappers keep none.
    "List<Node>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nodeListArg", "returnNodeList", true),
    "List<Node2D>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "node2DListArg", "returnNode2DList", true),
    "List<RefCounted>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "refCountedListArg", "returnRefCountedList", true),
    "Map<String, Node>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nodeMapArg", "returnNodeMap", true),
    "Map<String, Node2D>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "node2DMapArg", "returnNode2DMap", true),
    "Map<String, RefCounted>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "refCountedMapArg", "returnRefCountedMap", true),
    // The object container with the class test *removed*: [ContainerRules.ids] requires an object element and
    // `ObjectDB` liveness, and asks nothing else, so a mixed array of resources and nodes reaches one script
    // method. A dead element still refuses the whole container.
    // Exportable, unlike the scalar `GodotObject`, only as far as the *method* channel: an `Array` of
    // unclassed objects has no element class for the Inspector to filter on, which is the same hole GDScript's
    // parser refuses to step into.
    "List<GodotObject>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "objectListArg", "returnObjectList", false),
    "Map<String, GodotObject>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "objectMapArg", "returnObjectMap", false),
)

/**
 * A declared type as written in the source, mapped to the canonical spelling [engineTypes] is keyed by.
 *
 * `Map<String,Long>` and `Map<String, Long>` are the same Kotlin type, and the key here is a *string*, so the
 * whitespace inside the angle brackets has to be normalised before the lookup — otherwise one of the two
 * spellings silently becomes "outside the subset".
 */
fun canonicalType(text: String): String {
    val collapsed = text.trim().replace(Regex("""\s+"""), " ")
    if (!collapsed.contains("<")) return collapsed
    return collapsed.split(",").joinToString(", ") { it.trim() }
}

/**
 * A parameter list split at the commas that separate parameters, ignoring commas inside `<…>` or `(…)`.
 *
 * `Map<String, Long>` contains the separator character, so the previous naive `split(",")` cut one parameter in
 * two; the depth counter is what makes the four container spellings parseable at all.
 */
fun splitParameters(text: String): List<String> {
    val out = ArrayList<String>()
    var depth = 0
    var start = 0
    for (index in text.indices) {
        when (text[index]) {
            '<', '(' -> depth++
            '>', ')' -> depth--
            ',' -> if (depth == 0) {
                out.add(text.substring(start, index))
                start = index + 1
            }
            else -> Unit
        }
    }
    out.add(text.substring(start))
    return out
}

val supportedBoundaryTypes =
    "Long, Double, Boolean, String, StringName, Node, Node2D, RefCounted, GodotObject, Callable, " +
        "List<Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>, " +
        "Map<String, Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>"

class ParsedArgument(val name: String, val type: String)

class ParsedMethod(val name: String, val arguments: List<ParsedArgument>, val returnType: String?)

/**
 * What one `@Signal` argument may carry, and how wide a signal may be.
 *
 * Narrower than a method on purpose: a signal argument is *emitted*, so it has to be written into a Variant the
 * engine hands to every connection — see `godot.binding.SArg`, whose writers are exactly these types. A container
 * or a `Callable` is a legal method parameter with no signal writer yet. Four arguments is what
 * `Node.emitSignal` spells out (`KFunction0` through `KFunction4`); the arity is reported at the declaration
 * because a fifth parameter otherwise surfaces as a Kotlin overload error inside the body, which names the call
 * site but not the rule.
 *
 * `StringName` and `GodotObject` are the two the emission channel gained with the boundary types: `SArg.Name`
 * writes a real name Variant through `variant_construct` rather than interning Latin-1 text, and the unclassed
 * object emits the same id-carrying OBJECT Variant a `Node` does — the write never needed the class, only the
 * declared parameter type did.
 */
val signalArgumentTypes =
    setOf("Long", "Double", "Boolean", "String", "StringName", "Node", "Node2D", "RefCounted", "GodotObject")
val MAX_SIGNAL_ARGUMENTS = 4
val supportedSignalTypes = signalArgumentTypes.joinToString("/")

/**
 * The export-metadata table, assembled exactly the way GDScript assembles its own.
 *
 * An exported property is only useful if the Inspector, the scene file and the editor's UndoRedo all see the
 * same shape a GDScript `@export` would produce — criterion ⑤ says one contract, not two. So every number here
 * is GDScript's, read out of the parser that builds it rather than guessed from what looks plausible:
 *  * a `Resource`-typed export gets `PROPERTY_HINT_RESOURCE_TYPE` (17) with the class as `hint_string`, a `Node`
 *    gets `PROPERTY_HINT_NODE_TYPE` (34), and any *other* class is an error —
 *    [modules/gdscript/gdscript_parser.cpp:4796-4835](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_parser.cpp#L4796)
 *    ("Export type can only be built-in, a resource, a node, or an enum"), which is why `GodotObject`,
 *    `Callable` and `StringName` stay un-exportable here instead of inventing a hint;
 *  * a node export needs a `Node`-derived script class
 *    ([same file:4869-4872](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_parser.cpp#L4869));
 *  * a typed container collapses its element rule into `hint_string` as `type[:hint]class` for an `Array` and
 *    `key-prefix;value-prefix` for a `Dictionary`, then sets `hint = PROPERTY_HINT_TYPE_STRING` (23),
 *    `class_name = ""`, `usage = DEFAULT`
 *    ([same file:4945-4955](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_parser.cpp#L4945)).
 *
 * Measured against the running editor (`test-project/scene/export_probe.gd` re-asserts all of it on 4.8-beta2):
 * a `Node2D` export is `type=24 class_name=Node2D hint=34 hint_string=Node2D usage=4102`, `Array[Node2D]` is
 * `type=28 hint=23 hint_string="24/34:Node2D"`, and `Dictionary[String, LabelSettings]` is
 * `hint_string="4:;24/17:LabelSettings"`.
 *
 * Two deliberate deviations, both because this binding is a *script language* and not GDScript:
 *  * `usage` always carries `PROPERTY_USAGE_SCRIPT_VARIABLE` (4096) — GDScript sets it on every script variable,
 *    and the Inspector needs it to show a property that has no C++ owner;
 *  * `class_name` is set on the *scalar* object exports as well, because
 *    [core/object/property_info.h:150-161](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.h#L150)
 *    only re-derives it from `hint_string` for the RESOURCE_TYPE hint, while
 *    [same file:167-173](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.h#L167)
 *    (the GDExtension ctor) takes it as given — so a table entry has to write both fields itself.
 *
 * `RefCounted?` is the one export GDScript's parser could not express (a `RefCounted` is not a `Resource`), and
 * we publish `hint=17 class_name=RefCounted` anyway: the Inspector's filter is
 * `ClassDB::is_parent_class(answer, class_name)`, which is true for every resource, so the widget behaves — the
 * declared type just happens to be wider than GDScript allows.
 */
val scalarExportTypes = setOf("Long", "Double", "Boolean", "String")
val objectExportTypes = setOf("Node", "Node2D", "RefCounted")

/** The element's `Variant::Type` *number*, which is what goes into a `hint_string`. */
fun elementBuiltinNumber(type: String): Long = when (type) {
    "Boolean" -> 1L
    "Long" -> 2L
    "Double" -> 3L
    "String" -> 4L
    else -> if (type in objectExportTypes) 24L else 0L
}

/** The same number as the cinterop enum constant, which is what the generated Kotlin should read as. */
fun elementBuiltinConstant(type: String): String = when (type) {
    "Boolean" -> "GDEXTENSION_VARIANT_TYPE_BOOL"
    "Long" -> "GDEXTENSION_VARIANT_TYPE_INT"
    "Double" -> "GDEXTENSION_VARIANT_TYPE_FLOAT"
    "String" -> "GDEXTENSION_VARIANT_TYPE_STRING"
    else -> "GDEXTENSION_VARIANT_TYPE_OBJECT"
}

/** A node element is filtered by `PROPERTY_HINT_NODE_TYPE`, a resource element by `…_RESOURCE_TYPE`. */
fun elementHintNumber(type: String): Long = if (type == "Node" || type == "Node2D") 34L else 17L

fun elementHintConstant(type: String): String =
    if (type == "Node" || type == "Node2D") "PROPERTY_HINT_NODE_TYPE" else "PROPERTY_HINT_RESOURCE_TYPE"

/** The element type out of `List<X>` or `Map<String, X>` — the last angle-bracket argument, whitespace-free. */
fun containerElementType(type: String): String =
    if (type.startsWith("Map<")) type.substringAfterLast(",").trim().removeSuffix(">")
    else type.substringAfter("<").substringBeforeLast(">")

/** One container element rendered the way `gdscript_parser.cpp` renders it into `hint_string`. */
fun containerPrefix(type: String): String =
    if (type in objectExportTypes) "${elementBuiltinNumber(type)}/${elementHintNumber(type)}:$type"
    else "${elementBuiltinNumber(type)}:"

/**
 * What to write into one `ScriptProperty`, as *source text* to be emitted — hence Strings, not values.
 *
 * An empty field means "leave the `ScriptProperty` default alone", which is what keeps the four scalar exports
 * byte-identical to the tables that already shipped: their shape is five empty fields.
 */
class ExportShape(
    val hint: String,
    val hintString: String,
    val className: String,
    val elementBuiltin: String,
    val elementClass: String,
)

/** The shape for [type], or null when the type is outside the export subset. */
fun exportShape(type: String): ExportShape? = when {
    type in scalarExportTypes -> ExportShape("", "", "", "", "")
    type in objectExportTypes -> ExportShape(elementHintConstant(type), type, type, "", "")
    type.startsWith("List<") || type.startsWith("Map<") -> {
        val element = containerElementType(type)
        if (element !in scalarExportTypes && element !in objectExportTypes) null
        else ExportShape(
            "PROPERTY_HINT_TYPE_STRING",
            (if (type.startsWith("Map<")) "4:;" else "") + containerPrefix(element),
            "",
            "${elementBuiltinConstant(element)}.toLong()",
            if (element in objectExportTypes) element else "",
        )
    }
    else -> null
}

/** Why [type] is not exportable, in the message a script author sees. */
fun exportRefusal(type: String): String = when {
    type == "GodotObject" || type.startsWith("List<GodotObject>") || type.startsWith("Map<String, GodotObject>") ->
        "`@Export …: $type` promises no element class, and the Inspector filter needs one — GDScript's parser " +
            "refuses the same export (modules/gdscript/gdscript_parser.cpp:4820-4835), so this binding mirrors it"
    else -> "`@Export …: $type` has no Inspector widget on this boundary yet (task #21)"
}

/**
 * [EngineType.exportable] and [exportShape] are two statements of one rule, and a rule stated twice drifts.
 * Checked at configuration time, so the drift is a build failure with the type's name in it.
 */
engineTypes.forEach { (type, engine) ->
    require(engine.exportable == (exportShape(type) != null)) {
        "script-tables.gradle.kts: `exportable` and export metadata disagree about `$type`"
    }
}

class ParsedProperty(
    val name: String,
    val type: String,
    val literal: String,
    val range: String?,
    val writable: Boolean,
)

class ParsedScript(
    val fileName: String,
    val packageName: String,
    val className: String,
    /** `Node2D` for a `: Node2D()` class, `Object` for `: GodotScript()` — the base the engine is told about. */
    val baseType: String,
    val methods: List<ParsedMethod>,
    val properties: List<ParsedProperty>,
    /** The `kotlin_state(): String` method if the script declares one — see the snapshot rule in render(). */
    val stateMethod: String?,
    val signals: List<ParsedMethod>,
)

tasks.register("generateScriptTables") {
    group = "godot-kotlin"
    description = "Generates the engine-facing script tables from src/scripts/kotlin/*.kt"
    inputs.files(fileTree(scriptSourceDir).matching { include("*.kt") })
    inputs.file(file("script-tables.gradle.kts")).withPropertyName("generator").optional()
    outputs.dir(generatedScriptDir)

    doLast {
        val report = GeneratorReport()
        val scripts = ArrayList<ParsedScript>()
        if (generatedScriptDir.exists()) generatedScriptDir.deleteRecursively()
        generatedScriptDir.mkdirs()
        val sources = scriptSourceDir.listFiles { file -> file.extension == "kt" }?.sortedBy { it.name } ?: emptyList()
        for (source in sources) {
            val stripped = stripComments(source.readText(), source.name, report)
            val script = parseFile(stripped, source.name, report)
            if (script != null) scripts.add(script)
        }
        report.raiseIfFailed()
        // Both registries are keyed by something a second file can collide with, and a `mapOf` with duplicate
        // keys is a runtime `IllegalArgumentException` at first access — inside the dylib, during a load.
        scripts.groupBy { it.className }.filterValues { it.size > 1 }.forEach { (name, group) ->
            throw org.gradle.api.GradleException(
                "two script files declare class $name (${group.map { it.fileName }.joinToString(", ")}); " +
                    "the class-name registry would hold one entry per name and silently drop the other"
            )
        }
        for (script in scripts) {
            File(generatedScriptDir, "${script.className.lowercase()}-script.generated.kt")
                .writeText(render(script, engineTypes))
        }
        File(generatedScriptDir, "generated-script-registry.kt").writeText(renderRegistry(scripts, scriptResRoot))
        logger.lifecycle(
            "generateScriptTables: " + sources.size + " source file(s) → " +
                scripts.joinToString { "${it.className}(${it.methods.size} methods, ${it.properties.size} properties)" }
        )
    }
}

/** Collected rule violations. One pass reports every problem in the file set rather than the first. */
class GeneratorReport {
    private val lines = StringBuilder()

    fun add(fileName: String, number: Int, message: String) {
        lines.append("$fileName:${number + 1}: $message\n")
    }

    fun addRaw(message: String) {
        lines.append(message)
    }

    fun hasProblems(): Boolean = lines.isNotEmpty()

    fun raiseIfFailed() {
        if (lines.isNotEmpty()) {
            throw org.gradle.api.GradleException(
                "script table generation failed — the supported subset is documented in binding/script-tables.gradle.kts:\n$lines"
            )
        }
    }
}

// --- text preparation ---------------------------------------------------------

/**
 * Comments become spaces and line/column structure is preserved, so the line number a rule reports is the
 * line number the user sees. String contents are copied through untouched — the declaration parser has to
 * read literals like `range = "0.0,20.0,0.1"` — and `'x'` is rejected outright because a single quote would
 * desynchronise the scanner.
 */
fun stripComments(text: String, fileName: String, report: GeneratorReport): String {
    val out = StringBuilder(text.length)
    val stack = ArrayDeque(listOf("code"))
    var index = 0
    var line = 1
    while (index < text.length) {
        val character = text[index]
        val next = if (index + 1 < text.length) text[index + 1] else ' '
        if (character == '\n') line++
        when (stack.last()) {
            "line" -> {
                if (character == '\n') {
                    stack.removeLast()
                    out.append('\n')
                } else {
                    out.append(if (character == '\t') '\t' else ' ')
                }
                index++
            }
            "block" -> {
                if (character == '*' && next == '/') {
                    stack.removeLast()
                    out.append("  ")
                    index += 2
                } else {
                    out.append(if (character == '\n') '\n' else ' ')
                    index++
                }
            }
            "string" -> {
                when {
                    character == '\\' -> {
                        out.append("  ")
                        index += 2
                    }
                    character == '$' && next == '{' -> {
                        stack.addLast("interp")
                        out.append("$")
                        out.append("{")
                        index += 2
                    }
                    character == '"' -> {
                        stack.removeLast()
                        out.append('"')
                        index++
                    }
                    character == '\n' -> {
                        report.add(fileName, line - 1, "unterminated string literal")
                        stack.removeLast()
                        out.append('\n')
                        index++
                    }
                    else -> {
                        out.append(character)
                        index++
                    }
                }
            }
            "interp" -> {
                when {
                    character == '"' -> {
                        report.add(
                            fileName,
                            line - 1,
                            "a quote inside string interpolation is outside the subset (the declaration scanner " +
                                "would lose track of braces)"
                        )
                        stack.addLast("string")
                        out.append('"')
                        index++
                    }
                    character == '{' -> {
                        stack.addLast("interp")
                        out.append('{')
                        index++
                    }
                    character == '}' -> {
                        if (stack.size > 1) stack.removeLast()
                        out.append('}')
                        index++
                    }
                    else -> {
                        out.append(character)
                        index++
                    }
                }
            }
            else -> {
                if (character == '/' && next == '/') {
                    stack.addLast("line")
                    out.append("  ")
                    index += 2
                } else if (character == '/' && next == '*') {
                    stack.addLast("block")
                    out.append("  ")
                    index += 2
                } else {
                    if (character == '"') stack.addLast("string")
                    if (character == '\'') report.add(fileName, line - 1, "character literals are outside the subset")
                    out.append(character)
                    index++
                }
            }
        }
    }
    if (stack.size > 1) report.addRaw("$fileName: unclosed comment or string at end of file\n")
    return out.toString()
}

/**
 * The line with string literal *contents* blanked and every other character kept in place, so a brace
 * inside text cannot move the depth and an index found here still addresses the same character of the
 * original line. Same length as the input, by construction.
 */
fun maskStrings(line: String): String {
    val out = StringBuilder(line.length)
    var inside = false
    for (character in line) {
        when {
            inside && character == '"' -> {
                inside = false
                out.append('"')
            }
            inside -> out.append(' ')
            character == '"' -> {
                inside = true
                out.append('"')
            }
            else -> out.append(character)
        }
    }
    return out.toString()
}

// --- parsing ------------------------------------------------------------------

fun parseFile(stripped: String, fileName: String, report: GeneratorReport): ParsedScript? {
    var packageName: String? = null
    var className: String? = null
    // The engine class the script may attach to, which `_get_instance_base_type` answers and `_instance_create`
    // enforces. `Object` is the permissive one, so a `: GodotScript()` class — the shape a Resource-hosted
    // script needs — never blocks an owner, while `: Node2D()` refuses anything that is not a Node2D.
    var baseType = "Object"
    var depth = 0
    var inClassBody = false
    var bodySkipDepth: Int? = null
    // A bare `@Export` and an `@Export` with an empty range both mean "no range", so the annotation cannot be
    // carried as a nullable String: it needs its own flag for "an annotation is still waiting for its property".
    var pendingExport = false
    var pendingExportRange: String? = null
    val methods = ArrayList<ParsedMethod>()
    val properties = ArrayList<ParsedProperty>()
    val signals = ArrayList<ParsedMethod>()

    for ((number, raw) in stripped.split("\n").withIndex()) {
        val line = raw.trim()
        val body = maskStrings(line)
        val opens = body.count { it == '{' }
        val closes = body.count { it == '}' }

        if (opens > 1 || closes > 1) {
            report.add(fileName, number, "more than one brace on a line is outside the subset (one declaration per line)")
        }

        // Inside a method body: count braces, parse nothing.
        if (bodySkipDepth != null) {
            depth += opens - closes
            if (depth <= bodySkipDepth) bodySkipDepth = null
            continue
        }
        if (line.isEmpty()) {
            continue
        }

        val atClassMember = inClassBody && depth == 1
        when {
            line.startsWith("package ") -> {
                if (depth != 0) report.add(fileName, number, "a package declaration must be top level")
                packageName = line.removePrefix("package ").trim()
            }
            line.startsWith("import ") -> Unit
            line.startsWith("@Signal fun ") -> {
                val signal = parseMethod(line.removePrefix("@Signal "), fileName, number, report)
                if (signal != null) {
                    if (signal.returnType != null) report.add(fileName, number, "a signal declaration must return Unit")
                    if (signal.arguments.size > MAX_SIGNAL_ARGUMENTS) {
                        report.add(
                            fileName,
                            number,
                            "signal `${signal.name}` carries ${signal.arguments.size} arguments — `Node.emitSignal` is " +
                                "spelled out to $MAX_SIGNAL_ARGUMENTS (KFunction0 through KFunction4), so a wider signal " +
                                "is refused here rather than failing as a Kotlin overload error in the body",
                        )
                    }
                    for (argument in signal.arguments) {
                        if (argument.type !in signalArgumentTypes) {
                            report.add(
                                fileName,
                                number,
                                "signal argument `${argument.name}: ${argument.type}` of `${signal.name}` cannot be emitted — " +
                                    "a signal argument is snapshotted into a Variant of its own, and the writers are the " +
                                    "four scalars, the name and the object types ($supportedSignalTypes). A method parameter " +
                                    "may carry more than a signal can.",
                            )
                        }
                    }
                    signals.add(signal)
                    methods.add(signal)
                }
                if (opens - closes > 0) bodySkipDepth = 1
            }
            line.startsWith("@Signal") -> report.add(fileName, number, "use @Signal fun name(...) on one declaration line")
            line.startsWith("class ") -> {
                if (depth != 0) report.add(fileName, number, "a nested class is outside the subset")
                val header = line.substringAfter("class ").substringBefore("{").trim()
                val baseSuffix = listOf(" : GodotScript()", " : Node2D()").firstOrNull { header.endsWith(it) }
                if (baseSuffix == null) {
                    report.add(fileName, number, "a script class must derive from GodotScript or Node2D (got `$header`)")
                } else if (className != null) {
                    report.add(fileName, number, "a second script class in one file is outside the subset (one script per file)")
                } else {
                    className = header.removeSuffix(baseSuffix).trim()
                    baseType = if (baseSuffix == " : Node2D()") "Node2D" else "Object"
                    if (opens != 1 || closes != 0) {
                        report.add(fileName, number, "the script class body must open with `{` on the declaration line")
                    }
                }
            }
            depth == 0 -> report.add(fileName, number, "top-level `$line` is outside the subset (only a package declaration, imports and one script class)")
            !atClassMember && !line.startsWith("}") && !pendingExport ->
                report.add(fileName, number, "a nested declaration at brace depth $depth is outside the subset")
            pendingExport && (line.startsWith("var ") || line.startsWith("val ")) -> {
                parseProperty(line, fileName, number, pendingExportRange, baseType, report)?.let { properties.add(it) }
                pendingExport = false
                pendingExportRange = null
            }
            pendingExport -> {
                report.add(fileName, number, "@Export must be followed immediately by a `var` or `val` declaration")
                pendingExport = false
                pendingExportRange = null
            }
            line.startsWith("@Export") -> {
                val end = annotationArgumentEnd(body)
                if (end < 0) {
                    report.add(fileName, number, "@Export's argument list is not closed on this line")
                } else {
                    // `end` indexes the masked line, which is the same length as the raw one, so it slices the
                    // raw line and the range literal keeps its characters.
                    val range = if (end == 0) null else parseExportRange(line.substring(0, end), fileName, number, report)
                    val declaration = line.substring(if (end == 0) "@Export".length else end).trim()
                    when {
                        declaration.isEmpty() -> {
                            pendingExport = true
                            pendingExportRange = range
                        }
                        declaration.startsWith("var ") || declaration.startsWith("val ") ->
                            parseProperty(declaration, fileName, number, range, baseType, report)?.let { properties.add(it) }
                        else -> report.add(fileName, number, "@Export must annotate a `var` or `val` declaration")
                    }
                }
            }
            line.startsWith("fun ") || line.startsWith("override fun ") -> {
                parseMethod(line.removePrefix("override "), fileName, number, report)?.let { methods.add(it) }
                if (opens - closes > 0) bodySkipDepth = 1
            }
            isPlainField(line) -> Unit
            line.startsWith("}") -> Unit
            line.startsWith("//") -> Unit
            else -> report.add(fileName, number, "`$line` is outside the script-class subset (methods and @Export properties only)")
        }
        depth += opens - closes
        inClassBody = depth >= 1
    }

    if (className == null) {
        // A file with no script class is a plain shared-data file: nothing to generate, nothing to reject
        // beyond what the loop already reported.
        return null
    }
    if (report.hasProblems()) return null
    if (packageName == null) {
        report.addRaw("$fileName: a script file must declare a package, so the generated table can name the class\n")
        return null
    }
    val state = methods.firstOrNull { it.name == "kotlin_state" && it.arguments.isEmpty() && it.returnType == "String" }
    return ParsedScript(fileName, packageName!!, className!!, baseType, methods, properties, state?.name, signals)
}

/**
 * A field that is not exported. Such a declaration never crosses the boundary, so the generator accepts it
 * and reads nothing from it — but it has to be *recognised*, or every `private var` in a script would be
 * reported as outside the subset.
 */
fun isPlainField(line: String): Boolean =
    line.matches(Regex("""((private|internal|protected|open|lateinit|const)\s+)*(var|val)\s+\S.*"""))

/**
 * Index just past `@Export`'s own argument list in the *masked* line — 0 when the annotation is written bare,
 * -1 when the parenthesis never closes. Because `maskStrings` blanks string contents without changing the
 * length, the paren counted here is a real one and the index still slices the raw line.
 */
fun annotationArgumentEnd(masked: String): Int {
    if (!masked.startsWith("@Export(")) return 0
    var depth = 0
    for (index in "@Export".length until masked.length) {
        when (masked[index]) {
            '(' -> depth++
            ')' -> {
                depth--
                if (depth == 0) return index + 1
            }
            else -> Unit
        }
    }
    return -1
}

/** The `range` text of an `@Export(argument list)` slice; empty when the argument list itself was empty. */
fun parseExportRange(line: String, fileName: String, number: Int, report: GeneratorReport): String {
    val arguments = line.substringAfter("(", "").substringBeforeLast(")", "").trim()
    if (arguments.isEmpty()) return ""
    if (!arguments.startsWith("range")) {
        report.add(fileName, number, "@Export supports only `range = \"min,max,step\"` today")
        return ""
    }
    val value = arguments.substringAfter("=").trim()
    if (!value.startsWith("\"") || !value.endsWith("\"") || value.length < 2) {
        report.add(fileName, number, "@Export's range must be a string literal")
        return ""
    }
    val text = value.substring(1, value.length - 1)
    val parts = text.split(",")
    if (parts.size != 3 || parts.any { it.toDoubleOrNull() == null }) {
        report.add(fileName, number, "range \"$text\" is not three numbers \"min,max,step\"")
    }
    return text
}

fun parseProperty(
    line: String,
    fileName: String,
    number: Int,
    range: String?,
    baseType: String,
    report: GeneratorReport,
): ParsedProperty? {
    val writable = line.startsWith("var ")
    val declaration = line.removePrefix("var ").removePrefix("val ").trim()
    val name = declaration.substringBefore(":").trim()
    if (!declaration.contains(":")) {
        report.add(fileName, number, "exported property `$name` needs an explicit type (the engine table is typed)")
        return null
    }
    // Kotlin has no `@export var x: Node2D` that could ever hold "nothing", so an object export is written
    // `Node2D?` and read back through `?.instanceId ?: 0L`. Nothing else may be nullable: a `Long?` has no
    // NIL-shaped value the Inspector could answer with, and a `List<Long>?` would have to choose between an
    // empty array and a missing one.
    val declared = canonicalType(declaration.substringAfter(":").substringBefore("=").trim())
    val nullable = declared.endsWith("?")
    val type = declared.removeSuffix("?")
    val initializer = declaration.substringAfter("=", "").trim()
    if (nullable && type !in objectExportTypes) {
        report.add(
            fileName,
            number,
            "`@Export …: $declared` — only an object export (`Node?`, `Node2D?`, `RefCounted?`) may be nullable; " +
                "a nullable scalar or container has no engine value that means \"absent\"",
        )
        return null
    }
    val engine = engineTypes[type]
    if (engine == null) {
        report.add(
            fileName,
            number,
            "`@Export …: $type` is outside the property subset — supported boundary types are $supportedBoundaryTypes, " +
                "and engine INT is int64 while engine FLOAT is double, so Int/Float are rejected rather than widened"
        )
        return null
    }
    if (!engine.exportable) {
        report.add(fileName, number, exportRefusal(type))
        return null
    }
    // The refusal GDScript makes at the same point, for the same reason: a node reference is only meaningful on
    // a class the scene tree can hold (modules/gdscript/gdscript_parser.cpp:4869-4872, :4940-4943).
    val nodeElement = containerElementType(type).let { it == "Node" || it == "Node2D" }
    if ((type == "Node" || type == "Node2D" || nodeElement) && baseType != "Node2D") {
        report.add(
            fileName,
            number,
            "`@Export …: $declared` needs a `Node`-derived script class, and this one derives from GodotScript — " +
                "GDScript refuses the same export",
        )
        return null
    }
    if (type in objectExportTypes && !nullable) {
        report.add(
            fileName,
            number,
            "object export `$name` must be declared `$type?` with `null` as its default — there is no literal " +
                "node or resource an unrunning script could name",
        )
        return null
    }
    if (initializer.isEmpty()) {
        report.add(fileName, number, "exported property `$name` needs a literal initializer — that value is the revert default")
        return null
    }
    // The revert default for the shapes that hold a reference is the *absent* one, and only it: a non-empty
    // container default would have to name elements that do not exist yet at construction, and a node or
    // resource default would have to name an id the loader rewrites on every instantiation.
    val literalValid = when {
        type in objectExportTypes -> initializer == "null"
        type.startsWith("List<") -> initializer == "listOf()"
        type.startsWith("Map<") -> initializer == "mapOf()"
        type == "Boolean" -> initializer == "true" || initializer == "false"
        type == "String" -> initializer.startsWith("\"") && initializer.endsWith("\"") && '$' !in initializer
        else -> initializer.matches(Regex("""-?\d+(\.\d+)?"""))
    }
    if (!literalValid) {
        report.add(
            fileName,
            number,
            when {
                type in objectExportTypes ->
                    "exported default for `$name` must be `null`: a reference is set by the scene, never by the source"
                type.startsWith("List<") || type.startsWith("Map<") ->
                    "exported default for `$name` must be the empty `listOf()`/`mapOf()`: an element could not be named either"
                else -> "exported default `$initializer` must be a literal of type $type (no interpolation)"
            },
        )
        return null
    }
    if (range != null && type !in listOf("Long", "Double")) {
        report.add(fileName, number, "range hints require a numeric property")
        return null
    }
    return ParsedProperty(name, type, initializer, range?.takeIf { it.isNotEmpty() }, writable)
}

fun parseMethod(line: String, fileName: String, number: Int, report: GeneratorReport): ParsedMethod? {
    // The split has to be paren- and quote-aware. `substringBefore("{")` plus `removeSuffix("=")` — what an
    // earlier draft did — reads `fun kotlin_state(): String = "speed=$speed"` as a method returning
    // `String`, which is fine, but `fun ping(): String = "{"` and any expression body containing a brace or an
    // `=` inside text broke it. `maskStrings` keeps the structure characters and blanks the contents, so the
    // closing paren and the first structural `=` or `{` of the tail are found here and then used to slice the
    // raw line, where the parameter names and the return type still live.
    val masked = maskStrings(line)
    val open = masked.indexOf('(')
    if (open < 0) {
        report.add(fileName, number, "method `$line` needs a parameter list on the signature line")
        return null
    }
    var depth = 0
    var close = -1
    for (index in open until masked.length) {
        when (masked[index]) {
            '(' -> depth++
            ')' -> {
                depth--
                // The *first* time the list balances. Without the guard the scan keeps going and reports the last
                // balanced paren on the line, so an expression body like `= queue.size.toLong()` is cut inside its
                // own call and its `=` is read as a default argument value.
                if (depth == 0 && close < 0) {
                    close = index
                }
            }
            else -> Unit
        }
    }
    if (close < 0) {
        report.add(fileName, number, "a multi-line signature is outside the subset (one declaration per line)")
        return null
    }
    val name = line.substring("fun ".length, open).trim()
    val parametersMasked = masked.substring(open + 1, close)
    val parameters = line.substring(open + 1, close)
    val tailMasked = masked.substring(close + 1)
    val bodyStart = listOf(tailMasked.indexOf('='), tailMasked.indexOf('{')).filter { it >= 0 }.minOrNull()
        ?: tailMasked.length
    val tail = line.substring(close + 1, close + 1 + bodyStart).trim()
    val declaredReturn = if (tail.contains(":")) canonicalType(tail.substringAfter(":").trim()) else null
    if (parametersMasked.contains("=")) {
        report.add(fileName, number, "default argument values are outside the subset")
        return null
    }
    if (name.isEmpty() || !Regex("""[A-Za-z_][A-Za-z0-9_]*""").matches(name)) {
        report.add(fileName, number, "`$name` is not a plain method name (generics and receiver types are outside the subset)")
        return null
    }
    val arguments = ArrayList<ParsedArgument>()
    if (parameters.isNotBlank()) {
        for (part in splitParameters(parameters)) {
            val parameter = part.trim()
            if (parameter.startsWith("vararg")) {
                report.add(fileName, number, "varargs are outside the subset (the engine passes a fixed arity)")
                return null
            }
            val type = canonicalType(parameter.substringAfter(":", "").trim())
            val argumentName = parameter.substringBefore(":").trim()
            if (argumentName.isEmpty() || !engineTypes.containsKey(type)) {
                report.add(
                    fileName,
                    number,
                    "parameter `${parameter.ifBlank { argumentName }}` of `$name` needs a name and a supported type " +
                        "($supportedBoundaryTypes)" +
                        if (type.contains("<")) {
                            " — a container carries either the four scalars or one declared object class, so " +
                                "List<Callable>, List<List<Long>> and Map<String, List<Long>> are refused; a map's " +
                                "keys are always text"
                        } else ""
                )
                return null
            }
            arguments.add(ParsedArgument(argumentName, type))
        }
    }
    val returnType = when {
        declaredReturn == null || declaredReturn.isEmpty() -> null
        declaredReturn == "Unit" -> null
        declaredReturn == "Int" || declaredReturn == "Float" -> {
            report.add(
                fileName,
                number,
                "`$name` returns $declaredReturn — engine INT is int64 and engine FLOAT is double, so declare Long or Double"
            )
            return null
        }
        !engineTypes.containsKey(declaredReturn) -> {
            report.add(fileName, number, "`$name` returns `$declaredReturn`, which is outside the subset ($supportedBoundaryTypes)")
            return null
        }
        else -> declaredReturn
    }
    return ParsedMethod(name, arguments, returnType)
}

// --- rendering -----------------------------------------------------------------

/**
 * The element-wrapping names a generated accessor uses, per declared element type.
 *
 * The three object spellings differ in one place only: a `RefCounted` arrives through `wrap` (a borrowed
 * wrapper, because the *property* holds the reference through `PropertyRefs`, not the wrapper), while a node
 * is a bare `Node2D().also { … }` — `instanceId` is the only state a node wrapper has, and a node has no
 * reference count to take. `also` names its parameter so the outer `it` (the id) stays reachable; the
 * codebase already relies on that in `ScriptCallFrame.nodeArg`.
 */
fun referenceConstructor(type: String, idText: String): String = when (type) {
    "RefCounted" -> "godot.scripting.RefCounted.wrap($idText)"
    else -> "godot.scripting.$type().also { node -> node.instanceId = $idText }"
}

/** The element-value class for a container read, or the scalar value class for a scalar element. */
fun elementValueClass(type: String): String = if (type in objectExportTypes) "ObjectValue" else when (type) {
    "Long" -> "IntValue"
    "Double" -> "FloatValue"
    "Boolean" -> "BoolValue"
    else -> "StringValue"
}

/** `ArrayValue`'s element accessor name. */
fun arrayAccessor(type: String): String = when (type) {
    "Long" -> "longs()"
    "Double" -> "doubles()"
    "Boolean" -> "booleans()"
    "String" -> "texts()"
    else -> "objects()"
}

/** `DictionaryValue`'s value accessor name. */
fun dictionaryAccessor(type: String): String = when (type) {
    "Long" -> "longMap()"
    "Double" -> "doubleMap()"
    "Boolean" -> "booleanMap()"
    "String" -> "textMap()"
    else -> "objectMap()"
}

/**
 * The generated read expression for one exported property, as source text.
 *
 * Three shapes, and only one of them is new since #48:
 *  * a scalar forwards its own value class — byte-identical to the tables that already shipped;
 *  * a reference reads as its **instance id** (`?.instanceId ?: 0L`), because the id is what a `.tscn` stores,
 *    what a wrapper round-trips, and the only thing `ObjectValue.writeInto` can check for liveness before it
 *    dereferences. `0L` is `null`, and `writeInto` answers the engine's NIL for it;
 *  * a container maps that rule elementwise and hands back the declared element rule, because the scene loader
 *    only turns a stored `NodePath` back into a node when the container says its elements are typed objects.
 */
fun exportReadExpression(property: ParsedProperty, engine: EngineType, field: String): String {
    val element = containerElementType(property.type)
    return when {
        engine.propValueClass != null -> "${engine.propValueClass}($field)"
        property.type in objectExportTypes -> "ObjectValue($field?.instanceId ?: 0L)"
        property.type.startsWith("List<") -> {
            val reader = if (element in objectExportTypes) "ObjectValue(it.instanceId)" else "${elementValueClass(element)}(it)"
            "ArrayValue($field.map { $reader }, ${elementBuiltinConstant(element)}.toLong(), \"${if (element in objectExportTypes) element else ""}\")"
        }
        else -> {
            val reader = if (element in objectExportTypes) "ObjectValue(it.value.instanceId)" else "${elementValueClass(element)}(it.value)"
            "DictionaryValue($field.mapValues { $reader }, ${elementBuiltinConstant(element)}.toLong(), \"${if (element in objectExportTypes) element else ""}\")"
        }
    }
}

/**
 * The generated write body for one exported property, as source lines.
 *
 * A refusal must leave the field *and its reference* exactly as they were (criterion ②), which this shape gets
 * for free: every branch reads the incoming `PropValue` into a local first and only then assigns, so a wrong
 * type returns before touching the field. The `siSet` site that calls this does the same around the lease.
 *
 * For a reference, `id == 0L` is GDScript's `null` and it writes a `null` field rather than a wrapper around
 * nothing — that is how a cleared Inspector slot stops naming an object.
 */
fun exportWriteStatements(property: ParsedProperty, engine: EngineType, field: String): List<String> {
    val element = containerElementType(property.type)
    return when {
        engine.propValueClass != null -> listOf(
            "    return if (value is ${engine.propValueClass}) {",
            "        $field = value.value",
            "        true",
            "    } else {",
            "        false",
            "    }",
        )
        property.type in objectExportTypes -> listOf(
            "    val id = (value as? ObjectValue)?.instanceId ?: return false",
            "    $field = if (id == 0L) null else ${referenceConstructor(property.type, "id")}",
            "    return true",
        )
        property.type.startsWith("List<") ->
            if (element in objectExportTypes) listOf(
                "    val ids = (value as? ArrayValue)?.objects() ?: return false",
                "    $field = ids.map { ${referenceConstructor(element, "it")} }",
                "    return true",
            ) else listOf(
                "    val items = (value as? ArrayValue)?.${arrayAccessor(element)} ?: return false",
                "    $field = items",
                "    return true",
            )
        element in objectExportTypes -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    $field = values.mapValues { ${referenceConstructor(element, "it.value")} }",
            "    return true",
        )
        else -> listOf(
            "    val values = (value as? DictionaryValue)?.${dictionaryAccessor(element)} ?: return false",
            "    $field = values",
            "    return true",
        )
    }
}

/**
 * The revert value an export answers, i.e. what `property_get_revert` gives back and what the Inspector's
 * arrow restores.
 *
 * For the three reference shapes the declared Kotlin default *is* the absent value — `null`, `listOf()`,
 * `mapOf()` — because a script source cannot name an object that only exists once a scene runs. That is not a
 * compromise: it is the same reason GDScript's `@export var x: Node2D` reverts to `null`.
 */
fun exportDefaultExpression(property: ParsedProperty, engine: EngineType, shape: ExportShape): String = when {
    engine.propValueClass != null -> "${engine.propValueClass}(${property.literal})"
    property.type in objectExportTypes -> "ObjectValue(0L)"
    property.type.startsWith("List<") -> "ArrayValue(emptyList(), ${shape.elementBuiltin}, \"${shape.elementClass}\")"
    else -> "DictionaryValue(emptyMap(), ${shape.elementBuiltin}, \"${shape.elementClass}\")"
}
/**
 * The engine-facing table for one script class. Every entry calls the **user's** class — nothing here
 * re-implements script behaviour (clause ③: the hand-written mirror carried a second copy of
 * `bumps += amount`, and it drifted once).
 */
fun render(script: ParsedScript, types: Map<String, EngineType>): String {
    val holder = "${script.className}State"
    val instance = script.className.lowercase()
    val out = StringBuilder()
    fun line(text: String) = out.append(text).append('\n')
    fun blank() = out.append('\n')

    line("// GENERATED by :generateScriptTables — do not edit; edit src/scripts/kotlin/${script.fileName} instead.")
    line("// That file is compiled into this binary *and* read here, so the table and the class it calls are the")
    line("// same declarations. `:deployScriptSources` copies it to res://scripts/ for the loader, which is a")
    line("// deploy step, not a second source. Regenerated on every build; the output directory is wiped first,")
    line("// so a deleted or renamed script cannot leave a stale table behind (spec §8 6.8 clause ①).")
    line("@file:OptIn(ExperimentalForeignApi::class)")
    blank()
    line("package godot.binding")
    blank()
    line("import godot.gdext.*")
    line("import kotlinx.cinterop.ExperimentalForeignApi")
    blank()
    line("/**")
    line(" * Per-instance state: one instance of the user's class, plus the last snapshot the engine read.")
    line(" *")
    line(" * `snapshot()` recomputes rather than returning a cached string, because the drivers read it between")
    line(" * calls (`script.instance_state(id)` right after the ready notification, phase1e S3-b), and both read")
    line(" * channels have to see the live field values — phase1e S3-c asserts they agree byte for byte.")
    line(" */")
    line("internal class $holder(scriptName: String, instanceId: Long) : ScriptObject(scriptName, instanceId) {")
    line("    val user = ${script.packageName}.${script.className}()")
    line("    override val scriptUser: godot.scripting.GodotScript get() = user")
    line("    var counters = \"\"")
    blank()
    line("    init {")
    line("        user.scriptName = scriptName")
    line("        user.instanceId = instanceId")
    for (property in script.properties) {
        line("        user.${property.name} = ${property.literal}")
    }
    line("    }")
    if (script.stateMethod != null) {
        blank()
        line("    override fun snapshot(): String {")
        line("        counters = user.${script.stateMethod}()")
        line("        return counters")
        line("    }")
    }
    line("}")
    blank()
    line("/** The state factory `instanceCreate` reaches through `ScriptClass.newState`. */")
    line("private fun ${instance}State(scriptName: String, instanceId: Long): $holder = $holder(scriptName, instanceId)")
    blank()
    line("/** Borrow the typed Kotlin script attached to this live node; wrong script types return null. */")
    line("fun godot.scripting.Node.as${script.className}(): ${script.packageName}.${script.className}? {")
    line("    if (!NodeAccess.isAlive(instanceId)) return null")
    line("    return (KotlinScriptType.instanceState(instanceId) as? $holder)?.user")
    line("}")

    for (method in script.methods) {
        blank()
        line("/** Table entry `${method.name}` — a named function, so a `file:line` breakpoint sits on it (M2-F). */")
        line("private fun ${instance}_${method.name}(self: ScriptObject, frame: ScriptCallFrame) {")
        line("    val state = self as $holder")
        for ((index, argument) in method.arguments.withIndex()) {
            val engine = types.getValue(argument.type)
            line("    val ${argument.name} = frame.${engine.reader}($index)")
            line("    if (${argument.name} == null) {")
            line("        frame.invalidArgument($index, ${engine.variantEnum})")
            line("        return")
            line("    }")
        }
        val argList = method.arguments.joinToString(", ") { it.name }
        val call = "state.user.${method.name}($argList)"
        val writer = method.returnType?.let { types.getValue(it).writer }
        if (writer == null) {
            line("    $call")
            line("    frame.returnVoid()")
        } else if (method.name == script.stateMethod) {
            // The read-back channel: the registry path and the dispatched path call this one method, so the
            // driver's equality assertion measures instance lookup rather than two string builders.
            line("    frame.returnString(state.snapshot())")
        } else {
            line("    frame.$writer($call)")
        }
        line("}")
    }

    for (property in script.properties) {
        val engine = types.getValue(property.type)
        val shape = requireNotNull(exportShape(property.type)) { "no export metadata for ${property.type}" }
        val accessor = property.name.replaceFirstChar { it.uppercase() }
        val field = "(state as $holder).user.${property.name}"
        blank()
        // Clause ⑦ covers the accessors too, not only the methods: the property channel runs on every Inspector
        // redraw, and a breakpoint inside a lambda the table holds as a value was the dead zone M2-F measured.
        line("/** Table entry `${property.name}` — the read and write halves, each a named function (M2-F, clause ⑦). */")
        line("private fun ${instance}Prop${accessor}Read(state: ScriptObject): PropValue? =")
        line("    ${exportReadExpression(property, engine, field)}")
        blank()
        if (property.writable) {
            line("private fun ${instance}Prop${accessor}Write(state: ScriptObject, value: PropValue): Boolean {")
            for (text in exportWriteStatements(property, engine, field)) line(text)
            line("}")
        } else {
            // Declared `val` in the source: listed and readable, never writable.
            line("private fun ${instance}Prop${accessor}Write(state: ScriptObject, value: PropValue): Boolean = false")
        }
    }

    blank()
    line("/**")
    line(" * The table the engine sees, generated from `${script.fileName}` — every method and every exported")
    line(" * property is the source's, including their metadata and defaults.")
    line(" *")
    line(" * Signal metadata is generated from @Signal method signatures in the same user source.")
    line(" */")
    line("internal val ${instance}ScriptClass = ScriptClass(")
    line("    name = \"${script.className}\",")
    line("    baseType = \"${script.baseType}\",")
    line("    newState = ::${instance}State,")
    line("    methods = listOf(")
    for (method in script.methods) {
        line("        ScriptMethod(")
        line("            name = \"${method.name}\",")
        if (method.arguments.isEmpty()) {
            line("            arguments = emptyList(),")
        } else {
            line("            arguments = listOf(")
            for (argument in method.arguments) {
                line("                ScriptArg(\"${argument.name}\", ${types.getValue(argument.type).variantEnum}),")
            }
            line("            ),")
        }
        line("            returnType = ${method.returnType?.let { types.getValue(it).variantEnum } ?: "null"},")
        line("            invoke = ::${instance}_${method.name},")
        line("        ),")
    }
    line("    ),")
    line("    properties = listOf(")
    for (property in script.properties) {
        val engine = types.getValue(property.type)
        val shape = requireNotNull(exportShape(property.type)) { "no export metadata for ${property.type}" }
        val accessor = property.name.replaceFirstChar { it.uppercase() }
        line("        ScriptProperty(")
        line("            name = \"${property.name}\",")
        line("            type = ${engine.variantEnum},")
        if (property.range != null) {
            line("            hint = PROPERTY_HINT_RANGE,")
            line("            hintString = \"${property.range}\",")
        } else if (shape.hint.isNotEmpty()) {
            line("            hint = ${shape.hint},")
            line("            hintString = \"${shape.hintString}\",")
        }
        // A script variable is not a C++ property, and `PROPERTY_USAGE_SCRIPT_VARIABLE` is what tells the
        // Inspector it still belongs to a real, saveable declaration — GDScript sets it on every `@export`,
        // which is where the measured `usage=4102` comes from.
        line("            usage = PROPERTY_USAGE_DEFAULT or PROPERTY_USAGE_SCRIPT_VARIABLE,")
        line("            read = ::${instance}Prop${accessor}Read,")
        line("            write = ::${instance}Prop${accessor}Write,")
        line("            default = ${exportDefaultExpression(property, engine, shape)},")
        if (shape.className.isNotEmpty()) {
            line("            className = \"${shape.className}\",")
        }
        if (shape.elementBuiltin.isNotEmpty()) {
            line("            elementBuiltin = ${shape.elementBuiltin},")
        }
        if (shape.elementClass.isNotEmpty()) {
            line("            elementClass = \"${shape.elementClass}\",")
        }
        line("        ),")
    }
    line("    ),")
    line("    signals = listOf(")
    for (signal in script.signals) {
        val args = signal.arguments.joinToString(", ") { "ScriptArg(\"${it.name}\", ${types.getValue(it.type).variantEnum})" }
        line("        ScriptSignal(\"${signal.name}\", listOf($args)),")
    }
    line("    ),")
    line(")")
    return out.toString()
}

fun renderRegistry(scripts: List<ParsedScript>, scriptResRoot: String): String {
    val out = StringBuilder()
    fun line(text: String) = out.append(text).append('\n')

    line("// GENERATED by :generateScriptTables — do not edit.")
    line("package godot.binding")
    line("")
    line("/**")
    line(" * Every script class this build generated a table for, by the name the language registers — the same")
    line(" * directory the compiler read, so a class in one list cannot be missing from the other.")
    line(" */")
    line("internal val generatedScriptClasses: Map<String, ScriptClass> = mapOf(")
    for (script in scripts) {
        line("    \"${script.className}\" to ${script.className.lowercase()}ScriptClass,")
    }
    line(")")
    line("")
    line("/**")
    line(" * The path registry `KotlinFormatLoader` resolves a load through — `scriptResRoot` + the source file")
    line(" * name, which is the path `:deployScriptSources` puts the same bytes at. This is the only mapping from")
    line(" * \"a `.kt` on disk\" to \"a compiled table\", and it is **exact**: a path absent here fails the load.")
    line(" *")
    line(" * It is not derived from the file name, because a name is not a path. `player_controller.kt` declaring")
    line(" * `class Player`, or two directories each holding a `player.kt`, are both resolvable here and both")
    line(" * ambiguous for a capitalised-file-name guess. The stale-dylib failure mode the spec's build section")
    line(" * warns about — `res://scripts/…` present on disk with no table behind it — is a *miss* on this map, so")
    line(" * the loader can report it instead of silently mounting the first registry entry.")
    line(" */")
    line("internal val generatedScriptPaths: Map<String, ScriptClass> = mapOf(")
    for (script in scripts) {
        line("    \"$scriptResRoot${script.fileName}\" to ${script.className.lowercase()}ScriptClass,")
    }
    line(")")
    return out.toString()
}
