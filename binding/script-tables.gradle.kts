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
// (clause ⑥). #50 changed *how* the file is read (a token scanner and a declaration parser, in place of the
// line-by-line text matcher), so the rules below are about **declarations and the mount contract**, not about
// where a character sits on a line. What a line rule used to refuse for the shape's sake — a declaration spanning
// lines, an inline lambda, `when` with braces, a quote inside interpolation, a character literal, a top-level
// helper — is now simply parsed. What remains refused is what the engine cannot be told:
//   * one script class per file: `class Name : GodotScript()` or `class Name : Node2D()`, with the body opening
//     wherever Kotlin allows. The file declares a package (the default package cannot be named from
//     `godot.binding`). A second script class in the file is refused because `res://scripts/<name>.kt` resolves
//     to exactly one table through the path registry, so a loader could not choose which class to mount.
//     A primary constructor carrying parameters, type parameters, a generic supertype and a `where` clause are
//     refused: the engine constructs through `ScriptClass.newState(name, instanceId)` and dispatches by name, so
//     it has nothing to supply for either.
//   * exported properties: `@Export var|val name: T = <literal>`, optionally `@Export(range = "min,max,step")`.
//     `val` ⇒ listed and readable, never writable. The initializer *is* the revert default, so it has to be
//     nameable before a scene runs: an integer literal for engine INT, a decimal for engine FLOAT, `true`/`false`,
//     a plain (non-interpolated) string. Interpolated text, `f`-suffixed floats, and any other expression are
//     refused *at the declaration*, with the property named, rather than as a compile error inside generated code
//     the author never wrote.
//     #48 adds the two shapes a scene actually needs: a **reference** export (`Node?`, `Node2D?`, `RefCounted?` —
//     nullable is required, `null` is the only value a script source can name for it, and a node export needs a
//     `: Node2D()` class because a reference to a node means nothing outside a tree) and a **container** export
//     (`List<…>` of Long/Double/Boolean/String/Node/Node2D/RefCounted, `Map<String, …>` of the same seven), whose
//     only legal default is the empty `listOf()`/`mapOf()`. Both publish GDScript's own Inspector metadata —
//     see [exportShape] for where every one of those numbers comes from.
//   * plain fields (`var bumps = 0L`, `private var readyCount = 0`, no `@Export`) are accepted and ignored: they
//     never cross the boundary, so only `@Export` properties are type-constrained. So are **private/internal/
//     protected methods**, a **top-level function or property**, and an `import … as …` alias: they compile with
//     the file, mount nothing, and their types are the compiler's business. A shared helper file with no script
//     class in it is skipped rather than refused.
//   * an annotation that is not `@Export` or `@Signal` is refused **by name**. `@Exportt var lives` compiles,
//     mounts nothing, and surfaces as a property the Inspector never lists; a refusal costs one build instead.
//     `@Suppress` and `@Deprecated` are the exemption — they say nothing the table would read. `@Tool`,
//     `@GlobalClass` and `@Rpc` each ask the engine for something it does not do yet, so they stay refused until
//     the feature exists rather than parsing as a no-op the author believes worked.
//   * signals: `@Signal fun name(...)` with Unit return; metadata comes from its signature.
//     The Kotlin body emits through `Node.emitSignal(::name, ...)`, a `KFunctionN` reference to the declaration
//     itself, so the arity and every parameter type are checked by the compiler before the engine is reached
//     (Godot's own `emit_signalp` never checks them — it forwards the emitter's argument array untouched).
//     Emission covers 0 through 4 arguments of Long / Double / Boolean / String / StringName / Node / Node2D /
//     RefCounted / GodotObject;
//     a wider signal or a container/Callable argument is refused at generation, see [signalArgumentTypes].
//   * methods: `fun name(a: T, b: U = 1): R` with a body — `{ … }` or `= expression`. The signature may span any
//     number of lines and the body may hold lambdas, `when`, nested blocks and interpolated text containing
//     quotes: the parser skips a body as a token group, so nothing inside it moves the declaration boundary.
//     A parameter may carry a **trailing** default, and only a literal of the four scalar families or a plain
//     string ([readParameterDefault]) — the engine forwards `p_argcount` unchanged for a script instance, so the
//     table is the only place that can substitute the value, and it is also the place that publishes it as
//     metadata, where a `Variant` has to be nameable without running anything.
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
//     The comma inside `<…>` and the whitespace around it are handled by reading the type from tokens
//     ([readType]), which is what makes `Map<String,Long>`, `Map<String, Long>` and a `List<List<Long>>` each read
//     as the type they are instead of as a cut fragment.
//   * **a script class deriving from another script class** (`open class Base : GodotScript()` then
//     `class Child : Base()`), resolved across the whole file set by [resolveChain] and merged by
//     [mergeInherited]. The engine base is whatever the *root* of the chain names (`Object` for `GodotScript`,
//     `Node2D` for `Node2D`), so a `Node`-typed export stays legal only where the chain roots at `Node2D`, and the
//     leaf's table carries every inherited member — which is a **declaration**-level answer, not a type-resolution
//     one, because Kotlin writes `open` and `override` in the source. Five shapes are refused rather than guessed:
//     a parent that is not in the file set; a parent not declared `open`; a cycle; a name whose **arity windows
//     overlap** across the chain or inside one class (two entries answering the same argument count — disjoint
//     windows are the legal inherited overload and both entries are kept; an exported property that differs in
//     type or in `val`-vs-`var` is refused the same way it always was); a leaf that re-declares an
//     inherited name without `override`, or uses `override` on a final base member; and an `override` that
//     **restates** an inherited default. The restatement is refused and the ancestor's literal is copied onto the
//     leaf's entry ([carryInheritedDefaults]) — Kotlin's own rule is that an override does not declare defaults, and
//     the leaf's table is the only one a call reads, so a caller that stops early has to be answered with the value
//     the chain declared. Two spellings of the same default would otherwise be two values to keep in sync. A base class is still mounted
//     on its own (it gets its own table from its own file), and a `private` ancestor helper never enters any table,
//     so it cannot be shadowed or reached through the engine.
//   * rejected at the boundary: `Int`/`Float` (engine INT is int64, engine FLOAT is double — accepting them would
//     truncate silently), a container of `StringName` (the scalar name type has a writer, an element does not),
//     nested containers (`List<List<Long>>` — an element would need its own element rule) and a container of
//     `Callable` (same reason: `GodotContainers` deliberately reads only scalars and object ids), an
//     `Object`-typed export in any shape (`GodotObject` promises no class for the Inspector to filter on, and
//     GDScript's parser refuses the identical export), `vararg`, a generic method, an extension function,
//     a function-typed parameter, an `init` block, a secondary constructor, `companion object` and any nested
//     declaration inside the script class.
//   * refused by name: a **default on a signal parameter** (emission has no omission to fill), a **required
//     parameter after a defaulted one** (a script call is positional and cannot name its arguments), a default
//     that is not a single scalar or text literal, and **two script files declaring one class name** — the second
//     half of #50's arity question is now honoured, and the engine's name for a script class carries no package,
//     so two same-named classes in two packages still collide in the class-name registry.
//
// What this analysis is *not* is a type checker: it answers declaration-level questions — the class, its supertype,
// which members carry `@Export`/`@Signal`, what each signature says, how many parameters it takes. Anything needing
// inference is refused rather than guessed, and a body is the compiler's responsibility because the same file is
// compiled into this binary: an unresolvable call inside a body fails the build instead of reaching the engine.
//
// Every table entry is emitted as a **named function**, because the M2-F probe measured an inline lambda
// to be a breakpoint dead zone: a `file:line` request inside one resolved to `$init_global` and stopped on
// a comment line (spec §4, M2-F conclusion 2 → clause ⑦). The *script author* is free to use lambdas inside
// bodies; the clause is about the generated table, which is the code the debugger steps through.
// ---------------------------------------------------------------------------

import java.io.File

val scriptSourceDir = file("src/scripts/kotlin")
val generatedScriptDir = layout.buildDirectory.dir("generated/godotScripts").get().asFile

/**
 * The **compiled** copy of [scriptSourceDir], which is what `nativeMain` points at instead of the author's
 * directory — see [rewriteSources] for what differs and why the difference is invisible to every line number.
 */
val rewrittenScriptDir = layout.buildDirectory.dir("generated/godotScriptSources").get().asFile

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
 * The canonical spelling [engineTypes] is keyed by is now produced by the parser itself (`readType`), which builds
 * `Map<String, Long>` from tokens: one `>` consumed per nesting level, a space after each comma, a qualified name
 * reduced to its last segment. The two text helpers this replaces — a whitespace-collapsing `canonicalType` and a
 * bracket-counting `splitParameters` — were both workarounds for reading a declaration without a scanner.
 */

val supportedBoundaryTypes =
    "Long, Double, Boolean, String, StringName, Node, Node2D, RefCounted, GodotObject, Callable, " +
        "List<Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>, " +
        "Map<String, Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>"

/**
 * One declared parameter: its name, its type, and the literal the table substitutes when the caller stops early.
 *
 * [default] is the parameter's own text, verbatim and already checked against [type] by
 * [readParameterDefault] — the table writes it back into the generated call site, so a value that needed a
 * computation to name it would have to be computed at dispatch time, which is a different promise.
 */
class ParsedArgument(val name: String, val type: String, val default: String? = null)

/**
 * One method as the table needs it, plus the four declaration facts an inheritance merge runs on.
 *
 * [open] and [overrides] are why merging a chain is still a **declaration** answer and not a type-resolution one:
 * Kotlin writes in the source which inherited member a declaration replaces (`override`) and which members may
 * be replaced at all (`open`), so "does this subclass entry shadow, replace, or collide with the base's?" is
 * answered by reading two modifiers, not by resolving types. [owner]/[fileName]/[line] say *where* an entry came
 * from, which is what a clash message needs to point at the base declaration rather than only at the subclass.
 */
class ParsedMethod(
    val name: String,
    val arguments: List<ParsedArgument>,
    val returnType: String?,
    val open: Boolean = false,
    val overrides: Boolean = false,
    val owner: String = "",
    val fileName: String = "",
    val line: Int = 0,
) {
    /**
     * How many parameters a caller has to supply.
     *
     * [readParameterDefault] refuses a defaulted parameter followed by a required one, so the defaulted ones are
     * always the trailing run and this is a subtraction rather than a search. The window this entry answers a call
     * over is `requiredCount..arguments.size`, and it is that window two same-name declarations have to keep
     * apart — see [describeArity].
     */
    val requiredCount: Int = arguments.size - arguments.count { it.default != null }

    /**
     * The arities a clash message can point at: the window, and the width it sits in.
     *
     * `1..2 args of 2` is the whole answer a call site needs — a call with 0 arguments misses this entry, one with
     * 1 or 2 reaches it, and the two defaults are the difference between the two.
     */
    fun describeArity(): String =
        if (requiredCount == arguments.size) "${arguments.size} args"
        else "$requiredCount..${arguments.size} args of ${arguments.size}"
}

/** Two same-name declarations are a legal overload set only when no call count reaches both. */
fun arityWindowsDisjoint(left: ParsedMethod, right: ParsedMethod): Boolean =
    left.requiredCount > right.arguments.size || right.requiredCount > left.arguments.size

/** A call count that reaches both — only asked when the windows are known to overlap. */
fun overlappingArity(left: ParsedMethod, right: ParsedMethod): Int =
    maxOf(left.requiredCount, right.requiredCount)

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

/** The same provenance for an exported property: `open`/`override` decide who wins a merged name. */
class ParsedProperty(
    val name: String,
    val type: String,
    val literal: String,
    val range: String?,
    val writable: Boolean,
    val open: Boolean = false,
    val overrides: Boolean = false,
    val owner: String = "",
    val fileName: String = "",
    val line: Int = 0,
    /**
     * The character offset just past this declaration's default literal — the point [rewriteSources] inserts the
     * ownership accessors at. `-1` for a property that came from a merge rather than from a file this build read.
     */
    val declarationEnd: Int = -1,
)

/**
 * Whether this declaration's *type* can hold a reference the property has to own.
 *
 * The answer drives the source rewrite, so it has to be complete rather than convenient, and it is: the spellings
 * an `@Export` may carry are a closed set ([objectExportTypes] plus the containers [exportShape] builds from it),
 * and only `RefCounted` has a reference count. A `Node`/`Node2D` export is an ownership question the scene file
 * answers, not a refcount one, so it is deliberately absent here. Read-only properties are absent too — a `val`
 * cannot be assigned, and the generator refuses any object or container default that is not empty, so there is
 * nothing for it to own.
 */
fun ParsedProperty.holdsReferences(): Boolean =
    writable && (type == "RefCounted" || containerElementType(type) == "RefCounted")

/**
 * The accessors appended to one reference-bearing export declaration, spelling out the ownership rule at the point
 * of the write: take the new credential, install the field, hand the old credential back.
 *
 * Emitted fully qualified and with no import, because the rewrite appends to a declaration and may not touch the
 * file's import block without moving every line under it.
 *
 * A **container** gets two things a scalar does not. A getter, because [godot.binding.ExportedRefs.settle] is the
 * defence line behind the container's own hooks. And [godot.binding.ExportedRefs.reattach] in the setter, which moves
 * this property's claim from the value the field used to name onto the one it is about to name, so that every later
 * mutation of it — including one through an alias the author kept, `packAlias.add(x)` — takes or gives back the
 * element's credential inside the mutating call rather than at the next read. It wraps nothing and copies nothing, so
 * `pack === packAlias` survives the write; what makes the value an owning container is the factory rewrite below.
 *
 * `take` runs **first** and its answer is checked: a null means the value names an already-freed `RefCounted`, and the
 * setter returns without touching the field, the claims or the tickets. That is the "refuse before the dangerous
 * binding happens" shape — nothing is installed and then patched up by a later read.
 *
 * The semicolons are not style. Kotlin's grammar puts the accessors after the initializer with no separator, which
 * only parses when a newline ends the initializer expression — and this rewrite may not add a line. Without them
 * `= null set(value) { … }` reads `set` as an infix call on `null`, which is the compiler error that decided the
 * spelling (`'infix' modifier is required`, then a cascade of unresolved `value`/`field`).
 */
fun ownershipAccessors(property: ParsedProperty): String {
    val name = property.name
    val refs = "godot.binding.ExportedRefs"
    if (!property.type.contains("<")) {
        return "; set(value) { val leases = $refs.take(this, \"$name\", value) ?: return; field = value; " +
            "$refs.install(this, \"$name\", leases) }"
    }
    return "; get() = $refs.settle(this, \"$name\", field)" +
        "; set(value) { val leases = $refs.take(this, \"$name\", value) ?: return; " +
        "$refs.reattach(this, \"$name\", field, value); field = value; " +
        "$refs.install(this, \"$name\", leases) }"
}

/**
 * The mutable-container factories the compiled copy builds an **owning** container from, so that the object a script
 * keeps an alias of is the same object an exported property names — `packAlias = mutableListOf(); pack = packAlias;
 * packAlias.add(x)` then takes x's reference inside `add`, which is the only place that can.
 *
 * Replacing the spelling rather than wrapping at the setter is what makes the alias shape work at all: a wrapper
 * installed *beside* the author's list cannot see a mutation made through it. Nothing is copied and no identity
 * changes — [godot.binding.OwnedContainers.listOf] answers a real `MutableList` over the same storage — and an
 * unattached container does no bookkeeping.
 *
 * **A name in this map is not a licence to rewrite every occurrence of it.** That was the first shape of this pass
 * and it was wrong twice over: it turned ordinary helper code (`ArrayList<String>(capacity)` in a formatting
 * function, `mutableListOf<Long>()` handed to a boundary call) into binding containers, and it broke the *type* of
 * a declaration the author had annotated — `val xs: ArrayList<Long> = arrayListOf()` does not compile against a
 * factory that answers `MutableList`. Standard Kotlin is the contract for every container that cannot hold a
 * `RefCounted`, so a call site is rewritten only when [holdsMutableReferences] can see one in its effective type,
 * and only when the declared head is an interface the owning factory's answer satisfies ([listHeads], [mapHeads]).
 */
val coveredMutableFactories = linkedMapOf(
    "mutableListOf" to "godot.binding.OwnedContainers.listOf",
    "arrayListOf" to "godot.binding.OwnedContainers.listOf",
    "mutableMapOf" to "godot.binding.OwnedContainers.mapOf",
    "linkedMapOf" to "godot.binding.OwnedContainers.mapOf",
    "hashMapOf" to "godot.binding.OwnedContainers.mapOf",
)

/** The declared heads a list factory's answer can stand in for — the interfaces, never a concrete class. */
val listHeads = setOf("List", "MutableList", "Collection", "Iterable")

/** The same for a map factory. */
val mapHeads = setOf("Map", "MutableMap")

/** Which family a covered factory belongs to, so `arrayListOf` is not measured against [mapHeads]. */
fun factoryHeads(factory: String): Set<String> =
    if (coveredMutableFactories.getValue(factory).endsWith("listOf")) listHeads else mapHeads

/** The package every factory below lives in — what makes `kotlin.collections.mutableListOf` resolvable by name. */
val factoryPackage = "kotlin.collections"

/**
 * Mutable `List`/`Map` spellings the rewrite cannot turn into an owning container.
 *
 * A name here is refused **only where it can matter** — at a call site whose effective type is
 * [holdsMutableReferences], or as the initializer of a declaration that is. Everywhere else it is ordinary Kotlin
 * and this pass does not touch it, which is the whole difference from the by-name refusal it replaces: that one
 * refused `ArrayList<String>(4)` in a formatting helper, where no `RefCounted` can ever appear.
 *
 * Two families are deliberately absent from every list here. A `MutableSet` cannot back a reference-bearing export
 * at all — [objectExportTypes] closes the spellings at `List` and `Map`, so the type system is already the
 * guarantee. And the read-only builders ([readOnlyBuilders]) cannot be mutated by anyone, alias or not.
 */
val refusedMutableFactories = setOf(
    "toMutableList", "toMutableMap",
    "ArrayList", "LinkedList", "ArrayDeque", "HashMap", "LinkedHashMap",
    "MutableList", "MutableMap",
)

/**
 * The builders whose answer nobody else can hold a mutable alias of: either a fresh collection or a read-only one.
 *
 * This is the accepted right-hand side of a write to a reference-bearing container export, and the reason it is a
 * closed list rather than "anything that type-checks" is that the generator reads tokens, not types: an expression
 * it cannot classify it refuses, at the line, rather than installing a container whose mutations nothing owns.
 * Every name here answers a statically **read-only** `List`/`Map`, which is what makes it safe: Rule I already
 * refuses to let such a value be named as a mutable container of `RefCounted`, so no alias of it can mutate.
 * `toCollection` is *not* here — it answers its destination, which is whatever the caller passed in. Neither are
 * `subList` and `asReversed`: a view shares the parent's storage, so a view of a raw list is exactly the alias
 * [godot.binding.OwnedContainers] exists to prevent.
 */
val readOnlyBuilders = setOf(
    "listOf", "mapOf", "emptyList", "emptyMap", "buildList", "buildMap",
    "toList", "toMap", "mapValues", "mapKeys",
    "filter", "filterNot", "map", "mapNotNull", "flatMap", "flatten",
    "sorted", "sortedBy", "sortedByDescending", "sortedDescending", "reversed",
    "distinct", "distinctBy", "take", "takeWhile", "drop", "dropWhile", "plus", "associateWith",
)

/** The declared spellings that name a *mutable* container. */
val mutableContainerNames =
    setOf("MutableList", "MutableMap", "ArrayList", "LinkedList", "ArrayDeque", "HashMap", "LinkedHashMap")

/** The declared spellings that name a *map*, whose element type is the second type argument rather than the first. */
val mapContainerNames = setOf("Map", "MutableMap", "HashMap", "LinkedHashMap")

/** A declared type's first name segment, without a trailing `?`. */
fun declaredHead(type: String): String = type.substringBefore("<").removeSuffix("?")

/**
 * The element type a *declared* container spelling names.
 *
 * [containerElementType] is the export-table half and only ever sees `List<…>`/`Map<…>`, so it reads a
 * `MutableMap<String, RefCounted>` as an element type of `"String, RefCounted"` — which is neither spelling this pass
 * compares against, and would silently have exempted every map from both the rewrite and Rule I. A map's element is
 * its **last** type argument, the same rule [explicitElementType] applies to a call's own `<…>`.
 */
fun declaredElementType(type: String): String {
    val inner = type.substringAfter("<", "").substringBeforeLast(">", "").trim()
    if (inner.isEmpty()) return ""
    return if (declaredHead(type) in mapContainerNames) inner.substringAfterLast(",").trim() else inner
}

/**
 * Whether [type] names a **mutable** container whose elements are `RefCounted` — the one shape that can leak a
 * reference, and therefore the only shape this pass has any business with.
 *
 * The predicate is what bounds the blast radius. `MutableList<Long>` is false, `ArrayList<String>` is false, and
 * Kotlin's `MutableList` is invariant in its element type, so a container this answers false for cannot be assigned
 * to a reference-bearing export either — the type system and this predicate agree rather than one covering for the
 * other.
 */
fun holdsMutableReferences(type: String?): Boolean {
    if (type == null || !type.contains("<")) return false
    if (declaredHead(type) !in mutableContainerNames) return false
    return declaredElementType(type).removeSuffix("?") == "RefCounted"
}

/** One change to the compiled copy: the text from [start] to `start + remove` becomes [insert]. */
class SourceEdit(val start: Int, val remove: Int, val insert: String)

/**
 * Whether the identifier at [index] is a construction — a call, or a constructor with its type arguments — rather
 * than the same name in a type, cast or declaration position. `MutableList<RefCounted>` after a `:` is a type and
 * owes nothing; `MutableList<RefCounted>()` is the stdlib factory and is refused.
 */
fun isConstruction(tokens: List<Tok>, index: Int): Boolean {
    var next = index + 1
    if (next < tokens.size && tokens[next].text == "<") {
        var depth = 0
        while (next < tokens.size) {
            when (tokens[next].text) {
                "<" -> depth++
                ">" -> {
                    depth--
                    if (depth == 0) {
                        next++
                        break
                    }
                }
            }
            next++
        }
    }
    return next < tokens.size && tokens[next].text == "("
}

/** Just past the bracket group opening at [open], or the end of the token list when it never closes. */
fun pastGroup(tokens: List<Tok>, open: Int): Int {
    var depth = 0
    var at = open
    while (at < tokens.size) {
        if (tokens[at].kind == TokKind.PUNCT) {
            when (tokens[at].text) {
                "(", "[", "{" -> depth++
                ")", "]", "}" -> {
                    depth--
                    if (depth == 0) return at + 1
                }
            }
        }
        at++
    }
    return tokens.size
}

/** The same for a type-argument group. `>>` is lexed as two tokens, so one `>` closes exactly one level. */
fun pastAngleGroup(tokens: List<Tok>, open: Int): Int {
    var depth = 0
    var at = open
    while (at < tokens.size) {
        if (tokens[at].kind == TokKind.PUNCT) {
            when (tokens[at].text) {
                "<" -> depth++
                ">" -> {
                    depth--
                    if (depth == 0) return at + 1
                }
            }
        }
        at++
    }
    return tokens.size
}

/**
 * [readType] at a token index, with its own throwaway report: this pass *asks* about types in positions the
 * declaration parser never reads (a cast, a parameter, a function's return), and "that is not a type" is an answer
 * here rather than a build failure.
 */
fun readTypeAt(text: String, tokens: List<Tok>, fileName: String, index: Int): Pair<String, Int>? {
    if (index >= tokens.size) return null
    val probe = GeneratorReport()
    val cursor = Cursor(fileName, text, tokens, probe, tokens.size)
    cursor.pos = index
    val type = readType(cursor) ?: return null
    if (probe.hasProblems()) return null
    return type to cursor.pos
}

/** Every `import a.b.c as d` in a file: the alias and the fully-qualified name it stands for. */
fun importAliases(tokens: List<Tok>): Map<String, String> {
    val aliases = LinkedHashMap<String, String>()
    var index = 0
    while (index < tokens.size) {
        val token = tokens[index]
        if (token.kind != TokKind.ID || token.text != "import") {
            index++
            continue
        }
        var next = index + 1
        val parts = ArrayList<String>()
        while (next < tokens.size && tokens[next].kind == TokKind.ID) {
            parts.add(tokens[next].text)
            next++
            if (next < tokens.size && tokens[next].kind == TokKind.PUNCT && tokens[next].text == ".") next++ else break
        }
        if (next + 1 < tokens.size && tokens[next].kind == TokKind.ID && tokens[next].text == "as" &&
            tokens[next + 1].kind == TokKind.ID
        ) {
            aliases[tokens[next + 1].text] = parts.joinToString(".")
            next += 2
        }
        index = next
    }
    return aliases
}

/** One `val`/`var`, one parameter, or one `fun` return type the ownership pass read. */
class ValueDeclaration(
    val name: String,
    val type: String?,
    /** The token a message about this declaration points at: the name, or `fun` for a return type. */
    val token: Tok,
    /** The `=` token index, or -1 for a declaration with no initializer — a parameter, or a function's return. */
    val equalsIndex: Int,
    /** The first token of the initializer, or -1. */
    val initializerIndex: Int,
    /** What the declaration is, for the message: `variable`, `parameter` or `return type`. */
    val kind: String,
)

/** What one file's tokens say about the names declared in it. */
class NameIndex(
    val types: HashMap<String, String>,
    val declarations: List<ValueDeclaration>,
    /** `=` token index → the declared type, for every declaration and every assignment whose target's type is known. */
    val equalsType: HashMap<Int, String>,
    val aliases: Map<String, String>,
)

/**
 * The `val`/`var`/parameter/return declarations and the `as`/`is` type tests in one file.
 *
 * Everything here is a *declaration*, which is the only thing this generator reads (see [TokKind]'s note): the
 * effective type of an expression is answered from the annotation the author wrote, from an explicit type argument,
 * or not at all — never by inference the generator would have to guess at.
 */
fun scanNames(text: String, tokens: List<Tok>, fileName: String, report: GeneratorReport): NameIndex {
    val types = HashMap<String, String>()
    val declarations = ArrayList<ValueDeclaration>()
    val equalsType = HashMap<Int, String>()
    var index = 0
    while (index < tokens.size) {
        val token = tokens[index]
        if (token.kind != TokKind.ID) {
            index++
            continue
        }
        when (token.text) {
            "val", "var" -> {
                val name = tokens.getOrNull(index + 1)
                if (name == null || name.kind != TokKind.ID) {
                    index++
                    continue
                }
                var next = index + 2
                var type: String? = null
                if (next < tokens.size && tokens[next].text == ":") {
                    val read = readTypeAt(text, tokens, fileName, next + 1)
                    if (read != null) {
                        type = read.first
                        next = read.second
                    }
                }
                var equals = -1
                var initializer = -1
                if (next < tokens.size && tokens[next].text == "=") {
                    equals = next
                    initializer = next + 1
                }
                declarations.add(ValueDeclaration(name.text, type, name, equals, initializer, "variable"))
                if (type != null) {
                    types[name.text] = type
                    if (equals >= 0) equalsType[equals] = type
                }
                index++
            }
            "fun" -> index = scanFunctionHead(text, tokens, fileName, index, types, declarations, report)
            "as", "is" -> {
                var next = index + 1
                if (next < tokens.size && tokens[next].text == "?") next++
                val read = readTypeAt(text, tokens, fileName, next)
                if (read != null && holdsMutableReferences(read.first)) {
                    report.add(
                        fileName,
                        tokens[next].line - 1,
                        "`${tokens[next].text}` casts to or tests `${read.first}` — a mutable container of " +
                            "`RefCounted` this pass did not create, so its elements have nothing taking or giving " +
                            "back their references. Kotlin's read-only `List`/`Map` are a compile-time view over the " +
                            "same object (`listOf(1, 2)` *is* an `ArrayList` at runtime), which is why the cast " +
                            "cannot be answered at runtime either. Declare the variable as " +
                            "`MutableList<RefCounted>`/`MutableMap<String, RefCounted>` and build it with " +
                            coveredMutableFactories.keys.joinToString("/") + ", which the rewrite turns into an " +
                            "owning container.",
                    )
                }
                index++
            }
            else -> index++
        }
    }
    return NameIndex(types, declarations, equalsType, importAliases(tokens))
}

/**
 * One `fun` head: its parameter types, and its return type when one is declared.
 *
 * A return type of `MutableList<RefCounted>` is refused here rather than followed, because the body that produces it
 * is where the guarantee would have to come from and `return mutableListOf()` — no type argument, no annotation —
 * has nothing for [ownershipEdits] to read. Declaring the answer read-only costs nothing: the object behind it is
 * still the owning container the rewrite made, and a caller may still assign it to an export.
 *
 * Answers the token index to continue from.
 */
fun scanFunctionHead(
    text: String,
    tokens: List<Tok>,
    fileName: String,
    index: Int,
    types: HashMap<String, String>,
    declarations: MutableList<ValueDeclaration>,
    report: GeneratorReport,
): Int {
    val name = tokens.getOrNull(index + 1)
    if (name == null || name.kind != TokKind.ID) return index + 1
    var next = index + 2
    if (next < tokens.size && tokens[next].text == "<") next = pastAngleGroup(tokens, next)
    if (next >= tokens.size || tokens[next].text != "(") return index + 1
    val close = pastGroup(tokens, next)
    var at = next + 1
    while (at < close - 1) {
        val parameter = tokens[at]
        if (parameter.kind == TokKind.ID && tokens[at + 1].text == ":") {
            val read = readTypeAt(text, tokens, fileName, at + 2)
            if (read != null) {
                types[parameter.text] = read.first
                declarations.add(ValueDeclaration(parameter.text, read.first, parameter, -1, -1, "parameter"))
                at = read.second
                continue
            }
        }
        at++
    }
    if (close < tokens.size && tokens[close].text == ":") {
        val read = readTypeAt(text, tokens, fileName, close + 1)
        if (read != null) {
            declarations.add(ValueDeclaration(name.text, read.first, tokens[index], -1, -1, "return type"))
            return read.second
        }
    }
    return close
}

/**
 * What the ownership pass knows about the whole source set before it walks any one file.
 *
 * Both maps are keyed by a bare name, which is all a token-level pass can key by. That is sound in the direction
 * this pass needs: a name with several declarations keeps every return type, so [ownershipEdits] refuses a call it
 * cannot attribute rather than picking one overload, and a collision with a factory name is refused only where the
 * effective type says the collision could cost a reference.
 */
class OwnershipIndex(
    val returns: Map<String, List<String>>,
    val shadows: Set<String>,
)

fun buildOwnershipIndex(sources: List<File>): OwnershipIndex {
    val returns = HashMap<String, MutableList<String>>()
    val shadows = HashSet<String>()
    val factoryNames = coveredMutableFactories.keys + refusedMutableFactories
    for (source in sources) {
        val text = source.readText()
        val tokens = tokenize(text, source.name, GeneratorReport()) ?: continue
        var index = 0
        while (index < tokens.size) {
            val token = tokens[index]
            if (token.kind != TokKind.ID || token.text != "fun") {
                index++
                continue
            }
            val name = tokens.getOrNull(index + 1)
            if (name == null || name.kind != TokKind.ID) {
                index++
                continue
            }
            if (name.text in factoryNames) shadows.add(name.text)
            var next = index + 2
            if (next < tokens.size && tokens[next].text == "<") next = pastAngleGroup(tokens, next)
            if (next < tokens.size && tokens[next].text == "(") next = pastGroup(tokens, next)
            if (next < tokens.size && tokens[next].text == ":") {
                val read = readTypeAt(text, tokens, source.name, next + 1)
                if (read != null) {
                    returns.getOrPut(name.text) { ArrayList() }.add(read.first)
                    next = read.second
                }
            }
            index = next
        }
    }
    return OwnershipIndex(returns, shadows)
}

/** The element type an explicit `<…>` at [at] names — the last type argument, qualified names reduced. */
fun explicitElementType(text: String, tokens: List<Tok>, at: Int): String? {
    if (at + 1 >= tokens.size || tokens[at + 1].text != "<") return null
    val close = pastAngleGroup(tokens, at + 1)
    if (close > tokens.size) return null
    val group = text.substring(tokens[at + 1].end, tokens[close - 1].start)
    val last = group.substringAfterLast(",").trim()
    return if (last.isEmpty()) null else last.substringAfterLast(".").removeSuffix("?")
}

/**
 * The ownership pass for one script source: the edits that make a `RefCounted`-bearing mutable container an owning
 * one, and the refusals that stop a build where one could exist without being owned.
 *
 * **What it reads, and why that is enough.** Three rules, each answered from a declaration rather than from
 * inference:
 *
 *  * *Creation.* A covered factory call whose effective type is [holdsMutableReferences] is rewritten to
 *    [godot.binding.OwnedContainers]; a spelling in [refusedMutableFactories] at the same effective type is refused.
 *    The effective type is the call's own `<…>` argument, else the annotation on the declaration or assignment the
 *    call initialises — so `mutableListOf<Long>()`, `ArrayList<String>(4)` and `val xs: ArrayList<Long> =
 *    arrayListOf()` are all left exactly as the author wrote them, with their types and their call binding.
 *  * *Declaration.* Every `val`/`var`, parameter or function return whose declared type is a mutable container of
 *    `RefCounted` has to be created by such a rewritten call ([scanNames] collects them, the loop below enforces
 *    them). This is what closes `import … as mk`, `::mutableListOf` and a helper returning a raw list: the value
 *    has no other way to come into existence in a script source.
 *  * *Assignment.* Every write to a reference-bearing container export — [guarded] — has to name something the two
 *    rules above already own, or a builder in [readOnlyBuilders] whose answer nobody else can hold. Anything else
 *    is refused at the line, which is the "accurately refuse before the dangerous binding" half: the field, its
 *    tickets and the previous container's claim are never touched, because the build stops.
 *
 * A qualified `kotlin.collections.mutableListOf<RefCounted>()` resolves to the stdlib factory and is rewritten; any
 * other qualifier (`something.mutableListOf(…)`) is a member of `something` and is left alone, because rewriting it
 * would change what the expression means. A name this source set declares a function under is ambiguous, and is
 * refused only where the effective type says the ambiguity could cost a reference.
 */
fun ownershipEdits(
    text: String,
    tokens: List<Tok>,
    fileName: String,
    guarded: Set<String>,
    index: OwnershipIndex,
    report: GeneratorReport,
): List<SourceEdit> {
    val names = scanNames(text, tokens, fileName, report)
    // Assignment targets: `pack = …` inherits `pack`'s declared type, which is how `pack = mutableListOf()` knows
    // what it is building. A named argument (`foo(x = …)`) is not one — its type is the callee's, not `x`'s.
    for (at in tokens.indices) {
        if (tokens[at].kind != TokKind.PUNCT || tokens[at].text != "=") continue
        val target = tokens.getOrNull(at - 1) ?: continue
        if (target.kind != TokKind.ID) continue
        val before = tokens.getOrNull(at - 2)
        if (before != null && (before.text == "(" || before.text == ",")) continue
        val type = names.types[target.text] ?: continue
        names.equalsType.putIfAbsent(at, type)
    }

    /**
     * The `=` a call at [at] initialises, or -1: the nearest one outward, stopping at any expression boundary.
     *
     * A newline at depth zero is one of those boundaries, because without it the scan walks straight through the
     * statement before: in `pack = mutableListOf<RefCounted>()` followed by `return mutableListOf()`, balancing the
     * first call's `)`/`(` pair leaves the second call looking at the first one's `=`, so a call with no type argument
     * of its own inherits a type it was never written against. The one continuation Kotlin allows and this has to
     * honour is the right-hand side wrapped onto the next line, where the last token before the newline is the `=`
     * itself.
     */
    fun enclosingEquals(at: Int): Int {
        var depth = 0
        var cursor = at - 1
        val floor = (at - 400).coerceAtLeast(0)
        while (cursor >= floor) {
            val token = tokens[cursor]
            if (depth == 0 && cursor + 1 <= at && token.line < tokens[cursor + 1].line && token.text != "=") return -1
            if (token.kind == TokKind.PUNCT) {
                when (token.text) {
                    ")", "]", "}" -> depth++
                    "(", "[", "{" -> {
                        if (depth == 0) return -1
                        depth--
                    }
                    ",", ";" -> if (depth == 0) return -1
                    "=" -> if (depth == 0) return cursor
                }
            }
            cursor--
        }
        return -1
    }

    /** The declared type a call at [at] is being used as: its own type argument, else its target's annotation. */
    fun effectiveType(at: Int): Pair<String?, String?> {
        val element = explicitElementType(text, tokens, at)
        val equals = enclosingEquals(at)
        val declared = if (equals >= 0) names.equalsType[equals] else null
        return (declared?.let { declaredHead(it) }) to (element ?: declared?.let {
            if (it.contains("<")) declaredElementType(it).removeSuffix("?") else null
        })
    }

    val edits = ArrayList<SourceEdit>()
    val ownedCalls = HashSet<Int>()
    val ownedEquals = HashSet<Int>()

    fun refuseRemedy(): String =
        "Declare the value as `MutableList<RefCounted>`/`MutableMap<String, RefCounted>` built with " +
            coveredMutableFactories.keys.joinToString("/") + ", which the rewrite turns into an owning container " +
            "whose every mutation takes and gives back the element's reference, or declare it read-only " +
            "(`List<RefCounted>`/`Map<String, RefCounted>`) if nothing needs to change it afterwards."

    for (at in tokens.indices) {
        val token = tokens[at]
        if (token.kind != TokKind.ID) continue
        val aliased = names.aliases[token.text]?.substringAfterLast(".")
        val factory = when {
            token.text in coveredMutableFactories -> token.text
            token.text in refusedMutableFactories -> token.text
            aliased != null && (aliased in coveredMutableFactories || aliased in refusedMutableFactories) -> aliased
            else -> null
        } ?: continue

        // `::mutableListOf` hands out a builder the rewrite cannot follow: whatever invokes it later produces a raw
        // container, and the invocation is not a spelling this pass can see.
        if (at > 0 && tokens[at - 1].text == "::") {
            report.add(
                fileName,
                token.line - 1,
                "`::${token.text}` is a reference to a mutable-container factory, so the container it builds is " +
                    "made at an invocation this pass cannot resolve. " + refuseRemedy(),
            )
            continue
        }
        if (at > 0 && tokens[at - 1].text == "fun") continue
        // A name in *type* position owes nothing: `private var xs: MutableList<RefCounted> = mutableListOf()` puts
        // `MutableList` in the annotation and the factory in the initializer, and only the second one builds a
        // container. Without this the annotation itself would read as a refused construction.
        if (!isConstruction(tokens, at)) continue

        var head = at
        val qualifier = ArrayList<String>()
        while (head - 2 >= 0 && tokens[head - 1].text == "." && tokens[head - 2].kind == TokKind.ID) {
            head -= 2
            qualifier.add(0, tokens[head].text)
        }
        val qualifiedBy = qualifier.joinToString(".")
        if (qualifiedBy.isNotEmpty() && qualifiedBy != factoryPackage) {
            // A member or extension of `qualifiedBy`, not the stdlib factory. Rewriting it would change what the
            // expression means, and refusing it would refuse ordinary Kotlin — the declaration and assignment rules
            // are what catch one of these if it can reach a reference-bearing export.
            continue
        }
        if (token.text in index.shadows && qualifiedBy.isEmpty()) {
            val (head0, element0) = effectiveType(at)
            if (element0 == "RefCounted") {
                report.add(
                    fileName,
                    token.line - 1,
                    "`${token.text}` is both the stdlib mutable-container factory and a function this source set " +
                        "declares, so a call site cannot be attributed to one of them" +
                        (if (head0 != null) " (and here it would build a `$head0<RefCounted>`)" else "") +
                        ". Rename your own function, or write `$factoryPackage.${token.text}` to mean the stdlib " +
                        "one — the qualified spelling is resolved and rewritten.",
                )
            }
            continue
        }

        val (declaredHeadName, element) = effectiveType(at)
        if (element != "RefCounted") continue
        val covered = coveredMutableFactories[factory]
        if (covered == null) {
            report.add(
                fileName,
                token.line - 1,
                "`${token.text}` here builds a mutable container of `RefCounted`, which the ownership rewrite cannot " +
                    "turn into an owning container — an alias of it could add or remove an element with nothing to " +
                    "take or give back that element's reference. " + refuseRemedy(),
            )
            continue
        }
        val heads = factoryHeads(factory)
        if (declaredHeadName != null && declaredHeadName !in heads) {
            // Two different refusals that read alike if the message does not tell them apart. A declared *container*
            // the replacement cannot stand in for (`val ys: ArrayList<RefCounted> = arrayListOf()`) is the standard-
            // Kotlin regression this pass must not cause. A declared type that is not a container at all
            // (`val source: Any = mutableListOf<RefCounted>()`) is a value the pass loses track of the moment it is
            // widened, so nothing downstream can be told whether the object it names owns its elements.
            val why = if (declaredHeadName in mutableContainerNames) {
                "builds a `$declaredHeadName<…RefCounted…>`, and the owning replacement answers " +
                    "${heads.joinToString("/")} — rewriting the call would break the declared type, which is " +
                    "exactly the standard-Kotlin regression this pass must not cause."
            } else {
                "builds a mutable container of `RefCounted` that is then widened to `$declaredHeadName`, which does " +
                    "not name a container at all, so nothing downstream can be told whether the object it holds owns " +
                    "its elements."
            }
            report.add(fileName, token.line - 1, "`${token.text}` here $why " + refuseRemedy())
            continue
        }
        edits.add(SourceEdit(tokens[head].start, tokens[at].end - tokens[head].start, covered))
        ownedCalls.add(head)
        val equals = enclosingEquals(at)
        if (equals >= 0) {
            ownedEquals.add(equals)
            // `private var alias = mutableListOf<RefCounted>()` carries its type in the call, not in an annotation, so
            // without this the declaration would be untyped as far as Rule II is concerned and `pack = alias` refused —
            // a false positive on the exact shape the rewrite owns. The family is the factory's, and the element is the
            // one this branch was taken for.
            val declared = names.declarations.firstOrNull { it.equalsIndex == equals }
            if (declared != null && declared.type == null) {
                val inferred = if (factoryHeads(factory) == listHeads) {
                    "MutableList<$element>"
                } else {
                    "MutableMap<String, $element>"
                }
                names.types.putIfAbsent(declared.name, inferred)
                names.equalsType.putIfAbsent(equals, inferred)
            }
        }
    }

    // Rule I — a mutable container of `RefCounted` may only come into existence as an owning one.
    for (declaration in names.declarations) {
        if (!holdsMutableReferences(declaration.type)) continue
        if (declaration.equalsIndex >= 0 && declaration.equalsIndex in ownedEquals) continue
        report.add(
            fileName,
            declaration.token.line - 1,
            "the ${declaration.kind} `${declaration.name}: ${declaration.type}` is a mutable container of " +
                "`RefCounted` that nothing owns: its elements would have no reference taken when it is added to and " +
                "none given back when it is removed from, which is the dangling window " +
                "`godot.binding.OwnedContainers` exists to close. " + refuseRemedy(),
        )
    }

    // Rule II — every write to a reference-bearing container export names something the two rules above already own.
    for (at in tokens.indices) {
        if (tokens[at].kind != TokKind.PUNCT || tokens[at].text != "=") continue
        val target = tokens.getOrNull(at - 1) ?: continue
        if (target.kind != TokKind.ID || target.text !in guarded) continue
        val verdict = classifyWrite(text, tokens, at + 1, fileName, names, index, ownedCalls)
        if (verdict == null) continue
        report.add(fileName, tokens[at].line - 1, verdict)
    }
    return edits
}

/** The exclusive end of the expression starting at [from]: a statement boundary at depth zero. */
fun expressionEnd(tokens: List<Tok>, from: Int): Int {
    if (from >= tokens.size) return from
    var depth = 0
    var at = from
    val line = tokens[from].line
    while (at < tokens.size) {
        val token = tokens[at]
        if (token.kind == TokKind.PUNCT) {
            when (token.text) {
                "(", "[", "{" -> depth++
                ")", "]", "}" -> {
                    if (depth == 0) return at
                    depth--
                }
                ",", ";" -> if (depth == 0) return at
            }
        }
        if (depth == 0 && token.line > line) return at
        at++
    }
    return tokens.size
}

/**
 * Why a write to a reference-bearing container export is refused, or null when the right-hand side is something the
 * creation and declaration rules already own.
 *
 * The accepted shapes are four: a call this pass rewrote, a [readOnlyBuilders] call, a bare name whose declared type
 * is known, and a call to a script function whose return type is never a mutable container of `RefCounted`. Anything
 * else is an expression this token-level pass cannot attribute — and an unattributed right-hand side is exactly the
 * hole the pass exists to close, so it is refused at the line rather than installed.
 */
fun classifyWrite(
    text: String,
    tokens: List<Tok>,
    from: Int,
    fileName: String,
    names: NameIndex,
    index: OwnershipIndex,
    ownedCalls: Set<Int>,
): String? {
    val end = expressionEnd(tokens, from)
    val first = tokens.getOrNull(from) ?: return null
    if (first.kind != TokKind.ID) {
        return "`${text.substring(first.start, tokens[end - 1].end)}` is not an expression this pass can attribute " +
            "to an owning container, so the property could end up naming a mutable list or map whose elements " +
            "nothing holds."
    }
    var head = from
    val qualifier = ArrayList<String>()
    while (head + 2 < end && tokens[head + 1].text == "." && tokens[head + 2].kind == TokKind.ID) {
        qualifier.add(tokens[head].text)
        head += 2
    }
    val lastName = tokens[head].text
    val qualifiedBy = qualifier.joinToString(".")
    if (head in ownedCalls) return null
    if (qualifiedBy == factoryPackage || qualifiedBy.isEmpty()) {
        val aliased = names.aliases[lastName]?.substringAfterLast(".")
        val resolved = if (lastName in coveredMutableFactories) lastName else aliased
        if (resolved != null && resolved in coveredMutableFactories && isConstruction(tokens, head)) return null
    }
    if ((qualifiedBy.isEmpty() || head != from) && lastName in readOnlyBuilders && isConstruction(tokens, head)) {
        return null
    }
    if (head == from && end - from == 1) {
        val type = names.types[lastName]
        if (type != null) return null
        return "`$lastName` has no declared type this pass can read, so it cannot tell whether the container it " +
            "names is an owning one. Annotate it — `val $lastName: MutableList<RefCounted> = " +
            coveredMutableFactories.keys.first() + "()` builds one — or assign a " +
            readOnlyBuilders.joinToString("/") + " call."
    }
    if (head == from && isConstruction(tokens, head)) {
        val returns = index.returns[lastName]
        if (returns != null) {
            if (returns.any { holdsMutableReferences(it) }) {
                return "`$lastName()` is declared to answer ${returns.joinToString("/")} — a mutable container of " +
                    "`RefCounted` this pass cannot own at the call site. Declare its return type read-only " +
                    "(`List<RefCounted>`/`Map<String, RefCounted>`); the object behind it stays the owning container " +
                    "the rewrite made."
            }
            return null
        }
    }
    return "`${text.substring(first.start, tokens[end - 1].end)}` is not one of the shapes this pass can prove " +
        "owns its elements: a rewritten " + coveredMutableFactories.keys.joinToString("/") + " call, a " +
        readOnlyBuilders.joinToString("/") + " call, a name with a declared type, or a call to a script function " +
        "that never answers a mutable container of `RefCounted`."
}

/**
 * The compiled copy of one script source: [text] with [edits] applied.
 *
 * **No edit may add or remove a line.** That is the whole constraint this file is built around, and it is not
 * cosmetic: the deployed source under `res://scripts/` stays the author's bytes, so the copy that is compiled and the
 * copy the editor shows have to agree on every line number. Three consumers read those numbers and none of them would
 * survive a shift — `dev.py verify-symbolication` asserts `(fault_probe.kt:{call_site})` in `atos` output against a
 * call site it finds by text in the *deployed* file, `dev.py verify-failed-build` asserts `player\.kt:\d+:\d+` in a
 * compiler diagnostic, and the debugger's frame line comes from a table parsed off the original. An accessor is
 * appended to a declaration's last line and a factory is replaced by a longer spelling of itself, so the two copies
 * differ only in columns; the caller asserts the line count as a build failure rather than trusting this comment.
 */
fun rewriteSources(text: String, edits: List<SourceEdit>): String {
    val builder = StringBuilder(text)
    var shift = 0
    for (edit in edits.sortedBy { it.start }) {
        val from = edit.start + shift
        builder.replace(from, from + edit.remove, edit.insert)
        shift += edit.insert.length - edit.remove
    }
    return builder.toString()
}

/**
 * One script class as the merge leaves it, ready to render.
 *
 * [parent] is the script superclass this class derives from, or null when its chain starts at an engine base.
 * [chain] lists every script ancestor, nearest first, and is what [mergeInherited] walks; both come from
 * [resolveChain], the only place that reads more than one file.
 */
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
    val parent: String? = null,
    val chain: List<String> = emptyList(),
)

tasks.register("generateScriptTables") {
    group = "godot-kotlin"
    description = "Generates the engine-facing script tables from src/scripts/kotlin/*.kt"
    inputs.files(fileTree(scriptSourceDir).matching { include("*.kt") })
    inputs.file(file("script-tables.gradle.kts")).withPropertyName("generator").optional()
    outputs.dir(generatedScriptDir)
    outputs.dir(rewrittenScriptDir)

    doLast {
        val report = GeneratorReport()
        if (generatedScriptDir.exists()) generatedScriptDir.deleteRecursively()
        generatedScriptDir.mkdirs()
        if (rewrittenScriptDir.exists()) rewrittenScriptDir.deleteRecursively()
        rewrittenScriptDir.mkdirs()
        val sources = scriptSourceDir.listFiles { file -> file.extension == "kt" }?.sortedBy { it.name } ?: emptyList()

        // Pass 1 — headers only. A chain cannot be answered file by file: `class Child : Base()` says nothing
        // about `Base` until Base's own file has been read, so every file is parsed before any member is.
        val files = ArrayList<FileShape>()
        for (source in sources) {
            parseScriptFile(source.readText(), source.name, report)?.let { files.add(it) }
        }
        report.raiseIfFailed()
        // Both registries are keyed by something a second file can collide with, and a `mapOf` with duplicate
        // keys is a runtime `IllegalArgumentException` at first access — inside the dylib, during a load. It is also
        // what the chain index is keyed by, so this check runs before any chain resolves.
        files.groupBy { it.shape.className }.filterValues { it.size > 1 }.forEach { (name, group) ->
            for (duplicate in group) {
                report.add(
                    duplicate.fileName,
                    duplicate.shape.headerToken.line - 1,
                    "class `$name` is declared here and in " +
                        group.filter { it !== duplicate }
                            .joinToString(" and ") { "`${it.fileName}:${it.shape.headerToken.line}`" } +
                        " — the class-name registry and the inheritance index are both keyed by this name, so one " +
                        "of the two classes would be unreachable through `kotlin_bind_class` and a `: $name` in a " +
                        "third file would resolve to whichever the map kept. Kotlin only refuses this when the two " +
                        "files share a package (matrix 2.3: `package` is not in the engine's name for a script " +
                        "class, so a different package does not make two same-named script classes mountable)",
                )
            }
        }
        report.raiseIfFailed()
        val index = files.associateBy { it.shape.className }

        // Pass 2 — each class's own members, with its chain resolved. Failures are collected, not raised per file,
        // so one build reports every class that needs a fix.
        val chains = HashMap<String, Chain>()
        val declared = LinkedHashMap<String, ParsedScript>()
        for (file in files) {
            val chain = resolveChain(file, index, report) ?: continue
            val script = buildScript(file, chain, report) ?: continue
            chains[file.shape.className] = chain
            declared[file.shape.className] = script
        }
        report.raiseIfFailed()

        // Pass 3 — flatten each chain into the table its own class presents to the engine.
        val scripts = ArrayList<ParsedScript>()
        for ((name, script) in declared) {
            val ancestors = (chains.getValue(name).ancestors).mapNotNull { declared[it.shape.className] }
            mergeInherited(script, ancestors, report)?.let { scripts.add(it) }
        }
        report.raiseIfFailed()

        for (script in scripts) {
            File(generatedScriptDir, "${script.className.lowercase()}-script.generated.kt")
                .writeText(render(script, engineTypes, scriptResRoot))
        }
        File(generatedScriptDir, "generated-script-registry.kt").writeText(renderRegistry(scripts, scriptResRoot))

        // The compiled copy of every source, so `nativeMain` never points at the author's directory. Only the
        // reference-bearing exports a *file itself* declares are rewritten — `declared`, not the merged tables in
        // `scripts`, because an inherited member's declaration lives in the ancestor's file and is rewritten there.
        val ownership = HashMap<String, MutableList<ParsedProperty>>()
        for ((_, script) in declared) {
            for (property in script.properties) {
                if (property.holdsReferences() && property.declarationEnd >= 0) {
                    ownership.getOrPut(script.fileName) { ArrayList() }.add(property)
                }
            }
        }
        // The names a write is *guarded* for: every reference-bearing container export in scope for the class this
        // file declares, inherited ones included, because `pack = x` in a subclass writes the ancestor's property.
        val guarded = HashMap<String, MutableSet<String>>()
        for (script in scripts) {
            for (property in script.properties) {
                if (property.holdsReferences() && property.type.contains("<")) {
                    guarded.getOrPut(script.fileName) { HashSet() }.add(property.name)
                }
            }
        }
        val ownershipIndex = buildOwnershipIndex(sources)
        var accessorFiles = 0
        var ownedProperties = 0
        var factoryFiles = 0
        var ownedFactories = 0
        val compiled = LinkedHashMap<File, String>()
        for (source in sources) {
            val text = source.readText()
            val edits = ArrayList<SourceEdit>()
            val factories = ownershipEdits(
                text,
                tokenize(text, source.name, report) ?: emptyList(),
                source.name,
                guarded[source.name] ?: emptySet(),
                ownershipIndex,
                report,
            )
            edits.addAll(factories)
            val owned = ownership[source.name]
            if (owned != null) {
                ownedProperties += owned.size
                for (property in owned) {
                    edits.add(SourceEdit(property.declarationEnd, 0, ownershipAccessors(property)))
                }
            }
            val rewritten = rewriteSources(text, edits)
            if (owned != null) accessorFiles++
            if (factories.isNotEmpty()) factoryFiles++
            ownedFactories += factories.size
            if (rewritten != text) {
                // The invariant the whole rewrite rests on, asserted where a violation would be a build failure
                // rather than a debugger whose line numbers quietly moved.
                check(rewritten.count { it == '\n' } == text.count { it == '\n' }) {
                    "rewriting ${source.name} changed its line count"
                }
            }
            compiled[source] = rewritten
        }
        // Raised before anything is written, so a refused spelling cannot leave a half-rewritten tree behind.
        report.raiseIfFailed()
        for ((source, rewritten) in compiled) File(rewrittenScriptDir, source.name).writeText(rewritten)
        logger.lifecycle(
            "generateScriptTables: " + sources.size + " source file(s) → " +
                scripts.joinToString {
                    "${it.className}(${it.methods.size} methods, ${it.properties.size} properties" +
                        (if (it.parent == null) ")" else ", inherits ${it.chain.joinToString(" → ")})")
                }
        )
        logger.lifecycle(
            "generateScriptTables: $accessorFiles source file(s) carry $ownedProperties ownership accessor(s) and " +
                "$factoryFiles carry $ownedFactories owning-container factory call(s) in ${rewrittenScriptDir.name}/"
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

// --- source scanning ---------------------------------------------------------

/**
 * The script source is **scanned into tokens and then parsed**, the way a compiler reads it, instead of being
 * matched line by line. That is what lets a declaration span any number of lines, and a method body hold inline
 * lambdas, `when`, nested blocks and interpolated text containing quotes, without any of it moving the parser's
 * idea of where a member ends. It also retires the three helpers the line rules needed (`stripComments`,
 * `maskStrings`, `splitParameters`): bracket-aware splitting and whitespace-normalised type spellings are now
 * things the parser produces, not things a regex hopes for.
 *
 * What this analysis deliberately does **not** do is resolve types. It answers the questions the engine-facing
 * table is built from — which class is declared, what it derives from, which members carry `@Export`/`@Signal`,
 * what each signature says — and every one of those is a fact about a *declaration*. Anything that would need
 * type inference to answer is refused by name, never guessed. Bodies are the compiler's business: the same file
 * is compiled into this binary, so a call inside a body that does not resolve fails the build instead of quietly
 * reaching the engine. That is why the refusal list below is about declarations, not about syntax.
 */
enum class TokKind { ID, NUM, STR, PUNCT }

/**
 * One token: its text, the offset range it came from, and the 1-based line it sits on.
 *
 * The range is kept because the generator copies some tokens *verbatim* into the emitted table — a string default
 * keeps its quotes and escapes that way — and the line is kept because a rule violation is reported at the line
 * of the offending declaration, even when the declaration spans five of them.
 *
 * [plain] is a string-literal flag, false when the literal interpolates (`"bumps=$bumps"`). A default value has
 * to be something the generated table can name at construction time, and an interpolated string is not.
 */
class Tok(val kind: TokKind, val text: String, val start: Int, val end: Int, val line: Int, val plain: Boolean = true)

/** Two-character spellings lexed as one token, so `::name`, `->` and `..` do not read as two. */
val operatorWords = setOf("::", "->", "?:", "!!", "==", "!=", "<=", ">=", "&&", "||", "+=", "-=", "*=", "/=", "%=", "..")

/** Words that begin a member — the stop condition for skipping a body or an initializer. */
val memberStartWords = setOf("fun", "val", "var", "class", "interface", "object", "typealias", "init", "constructor")

/**
 * Kotlin's modifier keywords.
 *
 * None of them is a hard keyword, so `val open = 1` is legal Kotlin and a naive reader would take `open` for a
 * modifier. That is why a modifier is only consumed when a declaration word follows it, and why the cost of
 * getting it wrong is a reported refusal rather than a table entry nobody declared.
 */
val modifierWords = setOf(
    "public", "private", "protected", "internal", "open", "override", "final", "abstract", "sealed", "inner",
    "data", "value", "inline", "noinline", "crossinline", "lateinit", "const", "suspend", "external", "expect",
    "actual", "operator", "infix", "tailrec", "vararg", "reified", "enum", "annotation", "companion",
)

/**
 * The annotations this generator reads. Anything else is refused rather than ignored — see [readAnnotations].
 *
 * [inertAnnotations] is the exception, and it is a narrow one: `@Suppress` and `@Deprecated` change nothing about
 * a declaration's *shape*, so a table built without reading them is the same table built with. `@Tool`,
 * `@GlobalClass` and `@Rpc` are not inert — each asks the engine for something — so they stay refused until the
 * feature exists rather than parsing as a no-op the author believes worked.
 */
val knownAnnotations = setOf("Export", "Signal")
val inertAnnotations = setOf("Suppress", "Deprecated")

/** Just past the block comment starting at [from]; -1 when it never closes. Kotlin block comments nest. */
fun skipBlockComment(text: String, from: Int): Int {
    var index = from + 2
    var depth = 1
    while (index < text.length) {
        if (text.startsWith("/*", index)) {
            depth++
            index += 2
        } else if (text.startsWith("*/", index)) {
            depth--
            index += 2
            if (depth == 0) return index
        } else {
            index++
        }
    }
    return -1
}

/**
 * Just past the `}` closing the interpolation whose `${` opened just before [open].
 *
 * The nested context can itself hold strings, character literals, comments and further interpolations, and any of
 * them can contain a `}` or a quote. Skipping it properly is what lets `"${if (ready) "a" else "b"}"` sit in a
 * body without the scanner mistaking its quotes for the end of the literal — the case the line scanner refused.
 */
fun skipInterpolation(text: String, open: Int): Int {
    var index = open
    var depth = 1
    while (index < text.length) {
        val character = text[index]
        when {
            text.startsWith("//", index) -> {
                val newline = text.indexOf('\n', index)
                index = if (newline < 0) text.length else newline
            }
            text.startsWith("/*", index) -> {
                val closed = skipBlockComment(text, index)
                if (closed < 0) return -1
                index = closed
            }
            text.startsWith("\"\"\"", index) -> {
                val closed = scanStringLiteral(text, index, true)
                if (closed.first < 0) return -1
                index = closed.first
            }
            character == '"' -> {
                val closed = scanStringLiteral(text, index, false)
                if (closed.first < 0) return -1
                index = closed.first
            }
            character == '\'' -> {
                val closed = scanCharLiteral(text, index)
                if (closed < 0) return -1
                index = closed
            }
            character == '{' -> {
                depth++
                index++
            }
            character == '}' -> {
                depth--
                if (depth == 0) return index + 1
                index++
            }
            else -> index++
        }
    }
    return -1
}

/**
 * Just past the string literal starting at [from], with the second half `false` when the literal interpolates.
 *
 * A single-quoted literal may not cross a newline. A triple-quoted one ends at the first `"""`, and a quote at
 * the very end of its text is spelled with a fourth one (`"""a""""` is the text `a"`).
 */
fun scanStringLiteral(text: String, from: Int, triple: Boolean): Pair<Int, Boolean> {
    var index = if (triple) from + 3 else from + 1
    var plain = true
    while (index < text.length) {
        val character = text[index]
        when {
            character == '\\' -> index += 2
            !triple && character == '\n' -> return Pair(-1, plain)
            !triple && character == '"' -> return Pair(index + 1, plain)
            triple && text.startsWith("\"\"\"", index) -> {
                var close = index + 3
                if (close < text.length && text[close] == '"') close++
                return Pair(close, plain)
            }
            character == '$' -> {
                val next = if (index + 1 < text.length) text[index + 1] else ' '
                when {
                    next == '{' -> {
                        plain = false
                        val closed = skipInterpolation(text, index + 2)
                        if (closed < 0) return Pair(-1, plain)
                        index = closed
                    }
                    next.isLetter() || next == '_' -> {
                        plain = false
                        index++
                        while (index < text.length && (text[index].isLetterOrDigit() || text[index] == '_')) index++
                    }
                    else -> index++
                }
            }
            else -> index++
        }
    }
    return Pair(-1, plain)
}

/** Just past the character literal at [from]; -1 unless the shape is `'x'`, `'\n'` or `'\u0000'`. */
fun scanCharLiteral(text: String, from: Int): Int {
    var index = from + 1
    if (index >= text.length) return -1
    if (text[index] == '\\') {
        index++
        if (index >= text.length) return -1
        if (text[index] == 'u') {
            index += 5
            return if (index < text.length && text[index] == '\'') index + 1 else -1
        }
        index++
    } else {
        index++
    }
    return if (index < text.length && text[index] == '\'') index + 1 else -1
}

/**
 * Just past the numeric literal starting at [from].
 *
 * The two shapes a greedy scanner gets wrong are both handled: `1..5` must not take the range operator's first
 * dot for a decimal point, and `1.toString()` must not read `.toString` as a fraction. A suffix belongs to the
 * literal, so `3L` is one token.
 */
fun scanNumber(text: String, from: Int): Int {
    var index = from
    if (text[index] == '0' && index + 1 < text.length &&
        (text[index + 1] == 'x' || text[index + 1] == 'X' || text[index + 1] == 'b' || text[index + 1] == 'B')) {
        index += 2
        while (index < text.length && (text[index].isLetterOrDigit() || text[index] == '_')) index++
        return index
    }
    while (index < text.length && (text[index].isDigit() || text[index] == '_')) index++
    if (index + 1 < text.length && text[index] == '.' && text[index + 1].isDigit()) {
        index++
        while (index < text.length && (text[index].isDigit() || text[index] == '_')) index++
    }
    if (index < text.length && (text[index] == 'e' || text[index] == 'E')) {
        val signed = index + 2 < text.length && (text[index + 1] == '+' || text[index + 1] == '-') && text[index + 2].isDigit()
        when {
            signed -> index += 3
            index + 1 < text.length && text[index + 1].isDigit() -> index += 2
            else -> return index
        }
        while (index < text.length && (text[index].isDigit() || text[index] == '_')) index++
    }
    if (index < text.length && (text[index] == 'L' || text[index] == 'l' || text[index] == 'f' || text[index] == 'F')) index++
    return index
}

/**
 * The file as tokens. Comments and whitespace are gone, so no parser step has to skip them, and a line number is
 * recovered from the offset — which is what lets a rule name the line the author sees for a declaration that
 * spans several.
 *
 * A lexical failure abandons the file instead of carrying on: continuing with a desynchronised stream is how the
 * line scanner once turned one unclosed comment into "no tasks registered at all".
 */
fun tokenize(text: String, fileName: String, report: GeneratorReport): List<Tok>? {
    val lineStarts = ArrayList<Int>()
    lineStarts.add(0)
    for (index in text.indices) if (text[index] == '\n') lineStarts.add(index + 1)
    fun lineOf(index: Int): Int {
        var low = 0
        var high = lineStarts.size - 1
        while (low < high) {
            val middle = (low + high + 1) / 2
            if (lineStarts[middle] <= index) low = middle else high = middle - 1
        }
        return low + 1
    }

    val out = ArrayList<Tok>()
    var index = 0
    while (index < text.length) {
        val character = text[index]
        val line = lineOf(index)
        fun emit(kind: TokKind, end: Int, tokenText: String = text.substring(index, end), plain: Boolean = true) {
            out.add(Tok(kind, tokenText, index, end, line, plain))
            index = end
        }
        when {
            character.isWhitespace() -> index++
            text.startsWith("//", index) -> {
                val newline = text.indexOf('\n', index)
                index = if (newline < 0) text.length else newline
            }
            text.startsWith("/*", index) -> {
                val closed = skipBlockComment(text, index)
                if (closed < 0) {
                    report.add(fileName, line - 1, "a block comment is never closed")
                    return null
                }
                index = closed
            }
            text.startsWith("\"\"\"", index) -> {
                val closed = scanStringLiteral(text, index, true)
                if (closed.first < 0) {
                    report.add(fileName, line - 1, "a triple-quoted string is never closed")
                    return null
                }
                emit(TokKind.STR, closed.first, plain = closed.second)
            }
            character == '"' -> {
                val closed = scanStringLiteral(text, index, false)
                if (closed.first < 0) {
                    report.add(
                        fileName,
                        line - 1,
                        "a string literal is never closed (text spanning lines needs a triple-quoted literal)",
                    )
                    return null
                }
                emit(TokKind.STR, closed.first, plain = closed.second)
            }
            character == '\'' -> {
                val closed = scanCharLiteral(text, index)
                if (closed < 0) {
                    report.add(fileName, line - 1, "not a character literal")
                    return null
                }
                emit(TokKind.STR, closed)
            }
            character.isDigit() -> {
                val end = scanNumber(text, index)
                emit(TokKind.NUM, end)
            }
            character == '`' -> {
                val close = text.indexOf('`', index + 1)
                if (close < 0) {
                    report.add(fileName, line - 1, "a back-quoted name is never closed")
                    return null
                }
                emit(TokKind.ID, close + 1, text.substring(index + 1, close))
            }
            character.isLetter() || character == '_' -> {
                var end = index
                while (end < text.length && (text[end].isLetterOrDigit() || text[end] == '_')) end++
                emit(TokKind.ID, end)
            }
            else -> {
                val two = if (index + 1 < text.length) text.substring(index, index + 2) else ""
                if (two in operatorWords) emit(TokKind.PUNCT, index + 2) else emit(TokKind.PUNCT, index + 1)
            }
        }
    }
    return out
}

/** One `@Name(arguments)` in declaration position. The argument range is in token indices, empty when written bare. */
class Annotation(val name: String, val argsStart: Int, val argsEnd: Int, val line: Int)

/**
 * The token cursor both the file pass and the member pass share. [end] bounds it so the member pass cannot
 * wander out of the class body it was handed — a member list parsed past its braces would invent table entries
 * for whatever came next.
 */
class Cursor(
    val fileName: String,
    val text: String,
    val toks: List<Tok>,
    val report: GeneratorReport,
    var end: Int,
) {
    var pos = 0

    /**
     * Set by the first refusal this cursor records. It is per file rather than read back off
     * [GeneratorReport.hasProblems], because that report spans the whole file set: a failure in `player.kt` would
     * otherwise make the next file bail out of its own loop at its first annotation and report nothing about it.
     */
    var failed = false

    val atEnd: Boolean get() = pos >= end

    fun cur(): Tok = toks[pos]

    fun at(offset: Int): Tok? = if (pos + offset in 0 until end) toks[pos + offset] else null

    fun isWord(word: String): Boolean = pos < end && toks[pos].kind == TokKind.ID && toks[pos].text == word

    fun isPunct(symbol: String): Boolean = pos < end && toks[pos].kind == TokKind.PUNCT && toks[pos].text == symbol

    fun word(): String? = if (pos < end && toks[pos].kind == TokKind.ID) toks[pos].text else null

    fun eatWord(word: String): Boolean {
        if (!isWord(word)) return false
        pos++
        return true
    }

    fun eatPunct(symbol: String): Boolean {
        if (!isPunct(symbol)) return false
        pos++
        return true
    }

    /**
     * Refuse at the cursor. The line is the one the author sees for the declaration that triggered it, even when
     * that declaration spans ten lines; a cursor already past its bound reports the last token rather than
     * nothing, because a silent refusal is how a rule stops being a rule.
     */
    fun fail(message: String) {
        failed = true
        val token = toks[(pos.coerceAtMost(toks.size - 1)).coerceAtLeast(0)]
        report.add(fileName, token.line - 1, message)
    }

    fun failAt(token: Tok, message: String) {
        failed = true
        report.add(fileName, token.line - 1, message)
    }

    /** The source a token came from, quotes and escapes included. */
    fun slice(token: Tok): String = text.substring(token.start, token.end)

    /** The source strictly between a pair of brackets — the group's own text, not the tokens inside it. */
    fun between(open: Tok, close: Tok): String = text.substring(open.end, close.start)

    /**
     * True where a new member begins, or at the bound. A `;` is the caller's case; everything else that can end a
     * member is either a declaration start or the closing brace of the body.
     */
    fun startsDeclaration(): Boolean {
        if (atEnd) return true
        val token = toks[pos]
        if (token.kind == TokKind.PUNCT && token.text == "@") return true
        if (token.kind != TokKind.ID) return false
        if (token.text in memberStartWords) return true
        if (token.text !in modifierWords) return false
        // A modifier counts only when a declaration word follows it, so `val open = 1` is not read as
        // `open` + a property named `= 1`.
        var offset = 1
        while (at(offset) != null && at(offset)!!.kind == TokKind.ID && at(offset)!!.text in modifierWords) offset++
        val target = at(offset)
        return target != null && target.kind == TokKind.ID && target.text in memberStartWords
    }

    /** Consumes the bracket group at the cursor. Angle brackets are not counted: `a < b` has no matching partner. */
    fun skipGroup() {
        var depth = 0
        while (pos < end) {
            val token = toks[pos]
            if (token.kind == TokKind.PUNCT) {
                when (token.text) {
                    "{", "(", "[" -> depth++
                    "}", ")", "]" -> depth--
                    ";" -> if (depth == 0) {
                        pos++
                        return
                    }
                    else -> Unit
                }
            }
            pos++
            if (depth == 0) return
        }
    }

    /** To the end of the current member: a `;`, the body's closing brace, or the next declaration. */
    fun skipToMemberEnd() {
        while (pos < end) {
            val token = toks[pos]
            if (token.kind == TokKind.PUNCT) {
                when (token.text) {
                    ";" -> {
                        pos++
                        return
                    }
                    "}" -> return
                    "{", "(", "[" -> {
                        skipGroup()
                        continue
                    }
                    else -> Unit
                }
            }
            if (startsDeclaration()) return
            pos++
        }
    }

    /** Skips a whole declaration the parser decided not to read: a helper, a nested type, a refused member. */
    fun skipMember() {
        while (!atEnd) {
            val token = toks[pos]
            if (token.kind == TokKind.PUNCT && (token.text == "{" || token.text == "(" || token.text == "[")) {
                skipGroup()
                continue
            }
            if (startsDeclaration()) return
            pos++
        }
    }

    /** Reads the group text of an annotation's argument list, bounded by the token indices it recorded. */
    fun annotationArguments(annotation: Annotation): List<Tok> =
        (annotation.argsStart until annotation.argsEnd).map { toks[it] }
}

/**
 * Annotations in declaration position, including the use-site form (`@file:OptIn(…)`).
 *
 * An unknown annotation is refused rather than ignored, and the reason is its failure mode: `@Exportt var lives`
 * compiles, mounts nothing, and surfaces as a property the Inspector never lists. A refusal names the annotation,
 * so a typo costs one build instead of one debugging session. [inertAnnotations] is the one exemption: `@Suppress`
 * and `@Deprecated` say nothing the table would read, so ignoring them is the correct answer, not a missing one.
 */
fun readAnnotations(c: Cursor): List<Annotation> {
    val out = ArrayList<Annotation>()
    while (c.isPunct("@")) {
        val at = c.cur()
        c.pos++
        var targeted = false
        if (c.word() != null && c.isPunct(":")) {
            c.pos += 2
            targeted = true
        }
        val name = c.word()
        if (name == null) {
            c.fail("a '@'${if (targeted) " use-site target" else ""} must be followed by an annotation name")
            return out
        }
        c.pos++
        var argsStart = c.pos
        var argsEnd = c.pos
        if (c.isPunct("(")) {
            argsStart = c.pos + 1
            c.skipGroup()
            argsEnd = c.pos - 1
        }
        if (name !in knownAnnotations && name !in inertAnnotations) {
            c.failAt(
                at,
                "`@$name` is not one of the annotations this generator reads (${knownAnnotations.joinToString()}) — " +
                    "an unrecognised annotation is refused instead of ignored, because the likely cause is a typo " +
                    "in `@Export` or `@Signal`, and the silent version is a member the engine never lists",
            )
        }
        out.add(Annotation(name, argsStart, argsEnd, at.line))
    }
    return out
}

/** The modifier words in front of a member. Only consumed when a declaration word actually follows. */
fun readModifiers(c: Cursor): List<String> {
    val out = ArrayList<String>()
    while (true) {
        val token = c.at(0) ?: break
        if (token.kind != TokKind.ID || token.text !in modifierWords) break
        val next = c.at(1)
        val declarationFollows = next != null && next.kind == TokKind.ID &&
            (next.text in memberStartWords || next.text in modifierWords)
        if (!declarationFollows) break
        c.pos++
        out.add(token.text)
    }
    return out
}

/** `a.b.c` as written; the empty string when the cursor is not on a name. */
fun readQualifiedName(c: Cursor): String {
    val parts = ArrayList<String>()
    c.word()?.let {
        parts.add(it)
        c.pos++
    }
    while (c.isPunct(".") && c.at(1)?.kind == TokKind.ID) {
        c.pos += 2
        parts.add(c.toks[c.pos - 1].text)
    }
    return parts.joinToString(".")
}

/**
 * A declared type as the canonical spelling the boundary table is keyed by.
 *
 * Built from tokens, so `Map<String,Long>`, `Map<String, Long>` and `Map< String , Long >` are one type and
 * `List<List<Long>>` reads as the nested spelling it is instead of a comma-cut fragment. Each level consumes
 * exactly one `>`, which is why `>>` is lexed as two tokens. A qualified spelling reduces to its last segment,
 * because `kotlin.collections.List<Long>` is the same declared type.
 */
fun readType(c: Cursor): String? {
    if (c.isPunct("(")) {
        c.fail("a function type is outside the script subset — the boundary carries values, and a `(Long) -> Unit` " +
            "parameter has no engine representation")
        return null
    }
    val name = readQualifiedName(c)
    if (name.isEmpty()) {
        c.fail("a type name is expected here")
        return null
    }
    var spelling = name.substringAfterLast(".")
    if (c.isPunct("<")) {
        c.pos++
        val arguments = ArrayList<String>()
        while (true) {
            val argument = readType(c) ?: return null
            arguments.add(argument)
            if (c.eatPunct(",")) continue
            break
        }
        if (!c.eatPunct(">")) {
            c.fail("the type arguments of `$spelling` are not closed")
            return null
        }
        spelling = "$spelling<${arguments.joinToString(", ")}>"
    }
    if (c.isPunct("?")) {
        c.pos++
        spelling = "$spelling?"
    }
    return spelling
}

/** One top-level `class` as the file pass saw it: the name, the declared supertypes, and where the body is. */
class ClassShape(
    val className: String,
    /** The `class` keyword itself — the anchor every header-level message points at. */
    val headerToken: Tok,
    /** In declaration order. The empty list is `class Helper`, which is not a script class. */
    val supertypes: List<SuperShape>,
    val bodyStart: Int,
    val bodyEnd: Int,
    /** `open` decides whether another script class may derive from this one — see [resolveChain]. */
    val modifiers: List<String> = emptyList(),
)

/** One entry of a `: A(), B()` list — the last name segment, plus the text it was invoked with. */
class SuperShape(val name: String, val arguments: String, val line: Int)

/**
 * The class header: `Name(ctor) : Base(args), Other { body }`.
 *
 * A primary constructor is read and refused when it carries anything: the engine constructs a script instance
 * through `ScriptClass.newState(name, instanceId)`, so a parameter nobody can fill is a class that compiles and
 * never mounts.
 */
fun parseClassShape(c: Cursor, modifiers: List<String>): ClassShape? {
    val classToken = c.cur()
    if (!c.eatWord("class")) return null
    val nameToken = c.cur()
    val name = c.word()
    if (name == null) {
        c.fail("a class name is expected after `class`")
        return null
    }
    c.pos++
    if (c.isPunct("<")) {
        c.failAt(nameToken, "`$name` has type parameters — the engine instantiates a script class and has no way " +
            "to name a type argument")
        return null
    }
    if (c.isPunct("(")) {
        val open = c.cur()
        c.skipGroup()
        val arguments = c.between(open, c.toks[(c.pos - 1).coerceAtLeast(0)]).trim()
        if (arguments.isNotEmpty()) {
            c.failAt(nameToken, "`$name($arguments)` — a script class takes no constructor parameters; the engine " +
                "constructs it through `newState(name, instanceId)` and per-instance state is assigned after")
            return null
        }
    }
    val supertypes = ArrayList<SuperShape>()
    if (c.eatPunct(":")) {
        while (true) {
            val superName = readQualifiedName(c)
            if (superName.isEmpty()) {
                c.fail("a supertype name is expected after `:`")
                return null
            }
            if (c.isPunct("<")) {
                c.fail("a generic supertype is outside the script subset — `$superName` would need a type argument " +
                    "the engine cannot supply")
                return null
            }
            val open = if (c.isPunct("(")) c.cur() else null
            var arguments = ""
            if (open != null) {
                c.skipGroup()
                arguments = c.between(open, c.toks[(c.pos - 1).coerceAtLeast(0)]).trim()
                if (arguments.isNotEmpty()) {
                    c.failAt(open, "`$superName($arguments)` — a script base class is constructed by the engine " +
                        "with no arguments")
                    return null
                }
            }
            supertypes.add(SuperShape(superName.substringAfterLast("."), arguments, (open ?: classToken).line))
            if (c.eatPunct(",")) continue
            break
        }
    }
    if (c.isWord("where")) {
        c.fail("a `where` clause is outside the script subset")
        return null
    }
    var bodyStart = c.pos
    var bodyEnd = c.pos
    if (c.isPunct("{")) {
        c.pos++
        bodyStart = c.pos
        var depth = 1
        while (!c.atEnd && depth > 0) {
            val token = c.cur()
            if (token.kind == TokKind.PUNCT) {
                when (token.text) {
                    "{" -> depth++
                    "}" -> depth--
                    else -> Unit
                }
            }
            if (depth > 0) c.pos++
        }
        if (depth != 0) {
            c.failAt(classToken, "the body of `$name` is never closed")
            return null
        }
        bodyEnd = c.pos
        c.pos++
    }
    return ClassShape(name, classToken, supertypes, bodyStart, bodyEnd, modifiers)
}

/**
 * One script file as the **header pass** read it: the package, the single script class, and the tokens its body
 * is cut from.
 *
 * Members are not parsed here. The whole-file-set pass needs every file's header (which class, which supertype)
 * before it can answer a chain, and only then reads the bodies — so the chain question never depends on the order
 * two files happen to be listed in.
 */
class FileShape(
    val fileName: String,
    val packageName: String,
    val shape: ClassShape,
    val text: String,
    val tokens: List<Tok>,
)

/**
 * One script file: scanned, class header read, no members parsed yet.
 *
 * Returns null for a file that declares no script class (shared data or helpers) and reports every rule it had to
 * refuse at the line of the declaration that triggered it.
 */
fun parseScriptFile(text: String, fileName: String, report: GeneratorReport): FileShape? {
    val tokens = tokenize(text, fileName, report) ?: return null
    val file = Cursor(fileName, text, tokens, report, tokens.size)
    var packageName: String? = null
    val scriptClasses = ArrayList<ClassShape>()

    while (!file.atEnd && !file.failed) {
        val annotations = readAnnotations(file)
        if (file.failed) return null
        val modifiers = readModifiers(file)
        if (file.atEnd) break
        val keyword = file.word()
        val token = file.cur()
        when {
            keyword == "package" -> {
                file.pos++
                packageName = readQualifiedName(file)
            }
            keyword == "import" -> {
                file.pos++
                while (!file.atEnd && !file.startsDeclaration() && !file.isPunct(";")) file.pos++
                file.eatPunct(";")
            }
            keyword == "class" -> {
                if ("annotation" in modifiers || "enum" in modifiers) {
                    file.skipMember()
                } else {
                    scriptClasses.add(parseClassShape(file, modifiers) ?: return null)
                }
            }
            keyword == "interface" || keyword == "object" || keyword == "typealias" ||
                keyword == "fun" || keyword == "val" || keyword == "var" -> {
                // A top-level helper: compiled with the file, never mounted, so nothing reads it beyond
                // recognising the declaration and stepping over it.
                file.pos++
                file.skipMember()
            }
            token.kind == TokKind.PUNCT -> {
                file.fail("unexpected `${file.slice(token)}` at the top level of a script file")
                return null
            }
            else -> {
                file.fail("top-level `$keyword` is outside the subset (a package declaration, imports, helper " +
                    "declarations and script classes)")
                return null
            }
        }
    }

    if (scriptClasses.isEmpty()) return null
    if (scriptClasses.size > 1) {
        val extra = scriptClasses[1]
        report.add(
            fileName,
            extra.headerToken.line - 1,
            "a second script class in one file is outside the subset: `res://scripts/$fileName` resolves to " +
                "exactly one table through the path registry, so a loader could not choose which class to mount " +
                "(this file declares ${scriptClasses.joinToString(", ") { it.className }})",
        )
        return null
    }
    val shape = scriptClasses[0]
    if (packageName == null) {
        report.addRaw("$fileName: a script file must declare a package, so the generated table can name the class\n")
        return null
    }
    return FileShape(fileName, packageName, shape, text, tokens)
}

/**
 * Where one script class sits relative to the engine: the base the engine is told about, the script superclass,
 * and every script ancestor between them, nearest first.
 *
 * [ancestors] is the list [mergeInherited] walks, and the file set it came from is why this is a *whole-set*
 * question: `class Child : Base()` says nothing about `Base` until `base.kt` is in hand.
 */
class Chain(val baseType: String, val parent: String?, val ancestors: List<FileShape>)

/**
 * The chain above one class, walked file by file until it reaches an engine base.
 *
 * `GodotScript` answers `Object` — the permissive base, so a script can mount on a `Resource` too; `Node2D`
 * answers `Node2D`, and `_instance_create` then refuses an owner that is not one. A script ancestor has to be a
 * file in this set, has to be `open`, and has to lead somewhere; each of those is refused at the *deriving*
 * declaration, because that is the line the author can change.
 */
fun resolveChain(file: FileShape, index: Map<String, FileShape>, report: GeneratorReport): Chain? {
    val ancestors = ArrayList<FileShape>()
    val seen = HashSet<String>()
    seen.add(file.shape.className)
    var headFile = file
    while (true) {
        val head = headFile.shape
        if (head.supertypes.isEmpty()) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`class ${head.className}` has no supertype — a script class derives from GodotScript or Node2D, " +
                    "directly or through another script class",
            )
            return null
        }
        if (head.supertypes.size > 1) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` declares ${head.supertypes.size} supertypes " +
                    "(${head.supertypes.joinToString { it.name }}) — one of them is the engine base, and this parser " +
                    "cannot tell an interface from a second class without type resolution, so it refuses rather than " +
                    "picking one",
            )
            return null
        }
        val name = head.supertypes[0].name
        val engineBase = when (name) {
            "GodotScript" -> "Object"
            "Node2D" -> "Node2D"
            else -> null
        }
        if (engineBase != null) {
            return Chain(engineBase, ancestors.firstOrNull()?.shape?.className, ancestors)
        }
        val parent = index[name]
        if (parent == null) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` derives from `$name`, which is neither an engine base (GodotScript, Node2D) " +
                    "nor a script class in `binding/src/scripts/kotlin` — a chain has to reach an engine base " +
                    "through files this build can read",
            )
            return null
        }
        if (!seen.add(name)) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` derives from `$name`, which leads back to a class already in this chain " +
                    "(${ancestors.joinToString(" → ") { it.shape.className }}) — a script class cannot inherit " +
                    "itself, and the table would have no base type to answer",
            )
            return null
        }
        if ("open" !in parent.shape.modifiers) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` derives from `$name`, which is not `open` (`${parent.fileName}:${parent.shape.headerToken.line} " +
                    "declares it final) — Kotlin refuses the inheritance and this generator would be left guessing " +
                    "which members the subclass has",
            )
            return null
        }
        ancestors.add(parent)
        headFile = parent
    }
}


/** A method as the member pass read it, with the token the rules point at when they fire. */
class MethodShape(val method: ParsedMethod, val nameToken: Tok)

/**
 * `fun name(a: T, b: U): R { … }` or `fun name(): R = expression`.
 *
 * The signature is read as tokens, so it may span any number of lines, and the body is skipped as a group — which
 * is what lets an inline lambda, a `when` with braces, or interpolated text with quotes sit inside it without
 * moving the parser.
 */
fun parseFunction(c: Cursor): MethodShape? {
    val funToken = c.cur()
    c.pos++
    if (c.isPunct("<")) {
        c.failAt(funToken, "a generic method is outside the script subset — the engine dispatches by name and has " +
            "no way to name a type argument at the call")
        return null
    }
    val nameToken = c.cur()
    val name = c.word()
    if (name == null) {
        c.fail("a method name is expected after `fun`")
        return null
    }
    c.pos++
    if (c.isPunct(".")) {
        c.failAt(nameToken, "`$name.` reads as an extension function — the engine dispatches on the instance, and " +
            "a receiver would be a parameter the caller has no way to pass")
        return null
    }
    if (!c.isPunct("(")) {
        c.failAt(nameToken, "method `$name` needs a parameter list")
        return null
    }
    c.pos++
    val arguments = ArrayList<ParsedArgument>()
    if (!c.isPunct(")")) {
        while (true) {
            // A trailing comma is legal Kotlin and the natural way to write a parameter list one-per-line, so the
            // list ends here rather than expecting one more parameter.
            if (c.isPunct(")")) break
            if (c.isPunct("@")) {
                c.fail("annotations on a parameter are outside the script subset")
                return null
            }
            if (c.isWord("vararg")) {
                c.fail("varargs are outside the subset (the engine passes a fixed arity)")
                return null
            }
            val parameterName = c.word()
            if (parameterName == null) {
                c.fail("every parameter of `$name` needs a name and an explicit type")
                return null
            }
            c.pos++
            if (!c.eatPunct(":")) {
                c.fail("parameter `$parameterName` of `$name` needs an explicit type (the engine table is typed)")
                return null
            }
            val type = readType(c) ?: return null
            if (!engineTypes.containsKey(type)) {
                c.fail(
                    "parameter `$parameterName: $type` of `$name` needs a supported type ($supportedBoundaryTypes)" +
                        if (type.contains("<")) {
                            " — a container carries either the four scalars or one declared object class, so " +
                                "List<Callable>, List<List<Long>> and Map<String, List<Long>> are refused; a map's " +
                                "keys are always text"
                        } else "",
                )
                return null
            }
            var defaultText: String? = null
            if (c.isPunct("=")) {
                defaultText = readParameterDefault(c, type, parameterName, name) ?: return null
            } else if (arguments.any { it.default != null }) {
                c.fail(
                    "parameter `$parameterName` of `$name` is required after a defaulted one — the engine calls " +
                        "positionally and this table substitutes defaults by index, so a caller could only reach " +
                        "it by naming the parameters, which a script call cannot do",
                )
                return null
            }
            arguments.add(ParsedArgument(parameterName, type, defaultText))
            if (c.eatPunct(",")) continue
            break
        }
    }
    if (!c.eatPunct(")")) {
        c.fail("the parameter list of `$name` is not closed")
        return null
    }
    var declaredReturn: String? = null
    if (c.eatPunct(":")) {
        declaredReturn = readType(c) ?: return null
    }
    var rejected = false
    val returnType = when {
        declaredReturn == null || declaredReturn.isEmpty() || declaredReturn == "Unit" -> null
        declaredReturn == "Int" || declaredReturn == "Float" -> {
            c.fail("`$name` returns $declaredReturn — engine INT is int64 and engine FLOAT is double, so declare " +
                "Long or Double")
            rejected = true
            null
        }
        !engineTypes.containsKey(declaredReturn) -> {
            c.fail("`$name` returns `$declaredReturn`, which is outside the subset ($supportedBoundaryTypes)")
            rejected = true
            null
        }
        else -> declaredReturn
    }
    if (rejected) return null
    if (c.isPunct("{")) {
        c.skipGroup()
    } else if (c.isPunct("=")) {
        c.pos++
        c.skipToMemberEnd()
    } else {
        c.failAt(nameToken, "a script method needs a body — the engine calls it, so a member with nothing to run " +
            "has no answer to give")
        return null
    }
    return MethodShape(ParsedMethod(name, arguments, returnType), nameToken)
}

/**
 * The default one parameter declares, returned as the source text the generated call site writes back.
 *
 * Two facts set the boundary, and neither is a Kotlin rule:
 *  * the engine never applies a default for a script instance. `ScriptInstanceExtension::callp`
 *    (core/object/script_language_extension.h:950-958) forwards `p_args/p_argcount` to us unchanged, so the value
 *    has to be substituted **here**, at the call site the table emits — which is why the table stores text a
 *    Kotlin expression can be built from rather than a runtime thunk;
 *  * the same value is published as metadata, in the engine's own `Variant` array
 *    (`MethodInfo(const GDExtensionMethodInfo &)`, core/object/method_info.h:77-89). A `Variant` this binding
 *    builds there lives in permanent storage with no destructor pass, so it is limited to what the four scalar
 *    and text writers already write into a property slot — and an object or container default would be a
 *    lifetime claim the table has no way to hand back.
 *
 * So: literal only, and only for `Long`, `Double`, `Boolean`, `String`. An interpolated string is refused for the
 * same reason an exported revert default is — the value would have to be computed when the table is built, not
 * when the scene runs.
 */
fun readParameterDefault(c: Cursor, type: String, parameterName: String, methodName: String): String? {
    val equals = c.cur()
    c.pos++
    if (c.atEnd) {
        c.failAt(equals, "parameter `$parameterName` of `$methodName` has an `=` with no value after it")
        return null
    }
    val negative = c.isPunct("-")
    if (negative) c.pos++
    if (c.atEnd) {
        c.failAt(equals, "parameter `$parameterName` of `$methodName` has a `-` with nothing after it")
        return null
    }
    val token = c.cur()
    val spelled = if (negative) "-${c.slice(token)}" else c.slice(token)
    fun refuse(message: String): String? {
        c.failAt(token, "default `$spelled` for `$parameterName` of `$methodName` $message")
        return null
    }
    val literal: String = when {
        type in setOf("Node", "Node2D", "RefCounted", "GodotObject") -> refuse(
            "names an object — a published default lives in the class's permanent method table, so an object one " +
                "would be an id the table keeps after the object is gone, and a script call cannot be handed a " +
                "reference the declaration does not own",
        )
        type.startsWith("List<") || type.startsWith("Map<") -> refuse(
            "names a container — the metadata array this value is published into holds plain Variants, and an " +
                "element would have to be built when the table is built",
        )
        type in setOf("StringName", "Callable") -> refuse(
            "has no literal form at all — `&\"x\"` and a callable are expressions, and this table publishes a " +
                "value, not code to run" +
                if (type == "StringName") " (`\"x\"` is a String, a different Variant type)" else "",
        )
        type == "Boolean" -> {
            if (negative || token.kind != TokKind.ID || (token.text != "true" && token.text != "false")) {
                refuse("must be `true` or `false`")
            } else c.slice(token)
        }
        type == "String" -> {
            if (negative || token.kind != TokKind.STR) refuse("must be a string literal")
            else if (!token.plain) refuse(
                "is interpolated text — the value has to be nameable when the table is built, not when a call " +
                    "omits the argument",
            )
            else c.slice(token)
        }
        type == "Long" -> {
            if (token.kind != TokKind.NUM || !isIntegerLiteral(spelled)) refuse(
                "must be an integer literal (engine INT is int64; a decimal belongs to a Double and anything else " +
                    "is an expression, which the table cannot publish)",
            )
            else if (spelled.endsWith("L") || spelled.endsWith("l")) spelled else "${spelled}L"
        }
        else -> {
            if (token.kind != TokKind.NUM || !isDoubleLiteral(spelled) || spelled.endsWith("L") ||
                spelled.endsWith("l")
            ) refuse(
                "must be a decimal literal (engine FLOAT is double; a bare integer is an Int literal where a " +
                    "Double is expected)"
            )
            else spelled
        }
    } ?: return null
    c.pos++
    // One literal, nothing more: `= 1 + 2`, `= size(1)` and `= -x` all reach this line with the value read, and
    // the token after it is the proof that the default was a computation.
    if (!c.isPunct(",") && !c.isPunct(")")) {
        c.failAt(
            token,
            "default `$spelled` for `$parameterName` of `$methodName` is only part of an expression — the table " +
                "publishes a value it can name without running anything",
        )
        return null
    }
    return literal
}

/**
 * `@Export var name: T = literal`, with only the defaults the boundary can honour.
 *
 * A default is the revert value the Inspector's arrow restores, so it has to be nameable before any scene runs.
 * Each shape is checked against the declared type *here* rather than left for the compiler: `@Export var lives:
 * Long = 1.5` used to reach generated code as `IntValue(1.5)` and fail there, blaming a file the author never
 * wrote.
 */
fun parseExportProperty(c: Cursor, writable: Boolean, baseType: String, export: Annotation): ParsedProperty? {
    val keywordToken = c.cur()
    c.pos++
    val nameToken = c.cur()
    val name = c.word()
    if (name == null) {
        c.fail("an exported property needs a name")
        return null
    }
    c.pos++
    if (!c.eatPunct(":")) {
        c.failAt(nameToken, "exported property `$name` needs an explicit type (the engine table is typed)")
        return null
    }
    val declared = readType(c) ?: return null
    // An empty string means "no range"; the refusal case sets `c.failed`. Returning null for "no range" — which an
    // earlier draft did — makes a bare `@Export` look like a failed parse, and the file then drops out of the
    // registry without a message.
    val range = readExportRange(c, export)
    if (c.failed) return null
    val nullable = declared.endsWith("?")
    val type = declared.removeSuffix("?")
    if (nullable && type !in objectExportTypes) {
        c.failAt(
            nameToken,
            "`@Export …: $declared` — only an object export (`Node?`, `Node2D?`, `RefCounted?`) may be nullable; " +
                "a nullable scalar or container has no engine value that means \"absent\"",
        )
        return null
    }
    val engine = engineTypes[type]
    if (engine == null) {
        c.failAt(
            nameToken,
            "`@Export …: $type` is outside the property subset — supported boundary types are " +
                "$supportedBoundaryTypes, and engine INT is int64 while engine FLOAT is double, so Int/Float are " +
                "rejected rather than widened",
        )
        return null
    }
    if (!engine.exportable) {
        c.failAt(nameToken, exportRefusal(type))
        return null
    }
    val nodeElement = containerElementType(type).let { it == "Node" || it == "Node2D" }
    if ((type == "Node" || type == "Node2D" || nodeElement) && baseType != "Node2D") {
        c.failAt(
            nameToken,
            "`@Export …: $declared` needs a `Node`-derived script class, and this one derives from GodotScript — " +
                "GDScript refuses the same export",
        )
        return null
    }
    if (type in objectExportTypes && !nullable) {
        c.failAt(
            nameToken,
            "object export `$name` must be declared `$type?` with `null` as its default — there is no literal node " +
                "or resource an unrunning script could name",
        )
        return null
    }
    val literal = readExportLiteral(c, type, name) ?: return null
    // The offset the ownership accessors get inserted at: just past the default literal, before the `;`/`}`/newline
    // that ends the declaration. Inserting rather than replacing is what keeps every line number in the file — see
    // [rewriteSources].
    val declarationEnd = c.toks[c.pos - 1].end
    if (range.isNotEmpty() && type !in listOf("Long", "Double")) {
        c.failAt(keywordToken, "range hints require a numeric property")
        return null
    }
    // The declaration has to be over: a `;`, the body's closing brace, or the author moving to the next line.
    if (!c.eatPunct(";") && !c.atEnd && !c.isPunct("}") && c.cur().line == nameToken.line) {
        c.fail("after the default of `$name` the declaration has to end (a `;`, the closing brace, or a new line)")
        return null
    }
    return ParsedProperty(name, type, literal, range.takeIf { it.isNotEmpty() }, writable, declarationEnd = declarationEnd)
}

/**
 * The `range = "min,max,step"` of one `@Export`, read from the annotation's own token range.
 *
 * Empty text means "no range" — a bare `@Export` and `@Export()` both do. Anything else in that argument list is
 * refused rather than dropped: an ignored hint is a slider the author thinks exists.
 */
fun readExportRange(c: Cursor, export: Annotation): String {
    val arguments = c.annotationArguments(export)
    if (arguments.isEmpty()) return ""
    if (arguments.size != 3 || arguments[0].kind != TokKind.ID || arguments[0].text != "range" ||
        !(arguments[1].kind == TokKind.PUNCT && arguments[1].text == "=") || arguments[2].kind != TokKind.STR
    ) {
        c.failAt(
            c.toks[export.argsStart],
            "@Export supports only `range = \"min,max,step\"` today (a hint the generator dropped would be an " +
                "Inspector slider the author believes exists)",
        )
        return ""
    }
    val value = c.slice(arguments[2])
    val text = value.substring(1, value.length - 1)
    val parts = text.split(",")
    if (parts.size != 3 || parts.any { it.toDoubleOrNull() == null }) {
        c.failAt(arguments[2], "range \"$text\" is not three numbers \"min,max,step\"")
    }
    return text
}

/**
 * The default value one exported property may carry, returned as the source text to emit.
 *
 * The closed set is what the table can name before a scene runs: an integer literal for engine INT, a decimal for
 * engine FLOAT, `true`/`false`, a plain (non-interpolated) string, `null` for a reference, and the empty
 * `listOf()`/`mapOf()` for a container.
 */
fun readExportLiteral(c: Cursor, type: String, name: String): String? {
    if (!c.eatPunct("=")) {
        c.fail("exported property `$name` needs a literal initializer — that value is the revert default")
        return null
    }
    val negative = c.isPunct("-")
    if (negative) c.pos++
    if (c.atEnd) {
        c.fail("exported property `$name` needs a literal initializer")
        return null
    }
    val token = c.cur()
    val spelled = if (negative) "-${c.slice(token)}" else c.slice(token)
    val result: String = when {
        type in objectExportTypes -> {
            if (negative || token.kind != TokKind.ID || token.text != "null") {
                c.fail("exported default for `$name` must be `null`: a reference is set by the scene, never by the " +
                    "source")
                return null
            }
            c.pos++
            spelled
        }
        type.startsWith("List<") || type.startsWith("Map<") -> {
            val constructor = if (type.startsWith("List<")) "listOf" else "mapOf"
            val open = c.at(1)
            val close = c.at(2)
            val empty = negative.not() && token.kind == TokKind.ID && token.text == constructor &&
                open != null && open.kind == TokKind.PUNCT && open.text == "(" &&
                close != null && close.kind == TokKind.PUNCT && close.text == ")"
            if (!empty) {
                c.fail("exported default for `$name` must be the empty `$constructor()`: an element could not be " +
                    "named either — a reference is set by the scene, and a value does not exist yet at " +
                    "construction")
                return null
            }
            c.pos += 3
            // The whole initializer is the emitted text, not the constructor's name: the generated table writes
            // `user.slots = listOf()`, and a bare `listOf` is a function reference.
            "$constructor()"
        }
        type == "Boolean" -> {
            if (negative || token.kind != TokKind.ID || (token.text != "true" && token.text != "false")) {
                c.fail("exported default `$spelled` for `$name` must be a literal of type Boolean")
                return null
            }
            c.pos++
            spelled
        }
        type == "String" -> {
            if (negative || token.kind != TokKind.STR) {
                c.fail("exported default `$spelled` for `$name` must be a literal of type String")
                return null
            }
            if (!token.plain) {
                c.fail("exported default for `$name` must be a plain string literal, not interpolated text — the " +
                    "revert value is built when the table is, not when the scene runs")
                return null
            }
            c.pos++
            spelled
        }
        type == "Long" -> {
            if (token.kind != TokKind.NUM || !isIntegerLiteral(spelled)) {
                c.fail("exported default `$spelled` for `$name` must be an integer literal (engine INT is int64; a " +
                    "decimal or an `f` suffix belongs to a Double)")
                return null
            }
            c.pos++
            spelled
        }
        else -> {
            if (token.kind != TokKind.NUM || !isDoubleLiteral(spelled)) {
                c.fail("exported default `$spelled` for `$name` must be a decimal literal (engine FLOAT is double; " +
                    "a bare integer is an Int literal where a Double is expected)")
                return null
            }
            c.pos++
            spelled
        }
    }
    return result
}

/** `42`, `-7`, `1_000`, `0x1f`, with an optional `L` — the shapes engine INT can be handed at construction. */
fun isIntegerLiteral(text: String): Boolean {
    val body = text.removePrefix("-").removeSuffix("L").removeSuffix("l")
    if (body.isEmpty() || body.contains('.') || body.contains('e') || body.contains('E')) return false
    if (body.startsWith("0x") || body.startsWith("0X") || body.startsWith("0b") || body.startsWith("0B")) {
        return body.length > 2 && body.drop(2).all { it.isLetterOrDigit() || it == '_' }
    }
    return body.all { it.isDigit() || it == '_' }
}

/** A decimal with a fraction or an exponent — what a Kotlin `Double` parameter accepts. */
fun isDoubleLiteral(text: String): Boolean {
    val body = text.removePrefix("-")
    if (body.endsWith("f") || body.endsWith("F")) return false
    if (body.startsWith("0x") || body.startsWith("0X") || body.startsWith("0b") || body.startsWith("0B")) return false
    if (body.contains('e') || body.contains('E')) return true
    return body.contains('.') && body.all { it.isDigit() || it == '.' || it == '_' }
}

/**
 * The members one script class **declares**: every method, every `@Signal`, every exported property — and the
 * refusal, by name, for the declaration shapes the mount contract cannot express.
 *
 * Inherited members are not here; [mergeInherited] adds those once the whole file set has been read. Each entry
 * carries the class, file and line that declared it, plus `open`/`override`, because the merge's clash messages
 * have to point at the base declaration and not only at the subclass.
 */
fun buildScript(file: FileShape, chain: Chain, report: GeneratorReport): ParsedScript? {
    val fileName = file.fileName
    val packageName = file.packageName
    val shape = file.shape
    val baseType = chain.baseType
    val body = Cursor(fileName, file.text, file.tokens, report, shape.bodyEnd)
    body.pos = shape.bodyStart
    val methods = ArrayList<ParsedMethod>()
    val signals = ArrayList<ParsedMethod>()
    val properties = ArrayList<ParsedProperty>()
    // Name → every declaration under it, each with the token that made it. The engine dispatches by name and the
    // call carries an argument count, so a name may hold several entries only while no count reaches two of them.
    val declarations = HashMap<String, MutableList<Pair<Tok, ParsedMethod>>>()

    val classModifier = shape.modifiers.firstOrNull { it == "abstract" || it == "sealed" }
    if (classModifier != null) {
        report.add(
            fileName,
            shape.headerToken.line - 1,
            "`$classModifier class ${shape.className}` cannot be mounted: the generated state does `pkg.${shape.className}()`, " +
                "which is exactly the instantiation the modifier forbids — a base with members to inherit is written " +
                "`open class` with real bodies",
        )
        return null
    }

    while (!body.atEnd && !body.failed) {
        val annotations = readAnnotations(body)
        if (body.failed) return null
        val modifiers = readModifiers(body)
        if (body.atEnd) {
            body.failAt(file.tokens.last(), "a declaration keyword is expected after `${modifiers.joinToString(" ")}`")
            return null
        }
        val keyword = body.word()
        val visibility = modifiers.firstOrNull { it == "private" || it == "internal" || it == "protected" }
        val export = annotations.firstOrNull { it.name == "Export" }
        val signaled = annotations.any { it.name == "Signal" }
        when {
            keyword == "fun" -> {
                if (export != null) {
                    body.fail("@Export annotates a property, not a method")
                    return null
                }
                if (visibility != null) {
                    // A visibility-hidden helper: compiled with the class, never mounted, so its types are the
                    // compiler's business and the parser only steps over it.
                    body.pos++
                    body.skipMember()
                    continue
                }
                val parsed = parseFunction(body) ?: return null
                val method = parsed.method.ownedBy(
                    shape.className,
                    fileName,
                    parsed.nameToken.line,
                    open = "open" in modifiers,
                    overrides = "override" in modifiers,
                )
                if (signaled) {
                    if (method.returnType != null) {
                        body.failAt(parsed.nameToken, "a signal declaration must return Unit")
                        return null
                    }
                    if (method.arguments.any { it.default != null }) {
                        body.failAt(
                            parsed.nameToken,
                            "signal `${method.name}` declares a default argument — `Object::emit_signalp` " +
                                "(core/object/object.cpp:1256-1340) hands the emitter's own `p_args/p_argcount` to " +
                                "the connection list and never consults the declaration, so there is no caller " +
                                "that could omit the argument and no engine step that would fill it in",
                        )
                        return null
                    }
                    if (method.arguments.size > MAX_SIGNAL_ARGUMENTS) {
                        body.failAt(
                            parsed.nameToken,
                            "signal `${method.name}` carries ${method.arguments.size} arguments — " +
                                "`Node.emitSignal` is spelled out to $MAX_SIGNAL_ARGUMENTS (KFunction0 through " +
                                "KFunction4), so a wider signal is refused here rather than failing as a Kotlin " +
                                "overload error in the body",
                        )
                        return null
                    }
                    for (argument in method.arguments) {
                        if (argument.type !in signalArgumentTypes) {
                            body.failAt(
                                parsed.nameToken,
                                "signal argument `${argument.name}: ${argument.type}` of `${method.name}` cannot be " +
                                    "emitted — a signal argument is snapshotted into a Variant of its own, and the " +
                                    "writers are the four scalars, the name and the object types " +
                                    "($supportedSignalTypes). A method parameter may carry more than a signal can.",
                            )
                            return null
                        }
                    }
                    signals.add(method)
                }
                // A name already in the table is only a second, reachable declaration when the two arity windows
                // are disjoint: the call carries a name and a count, and nothing else to choose with.
                val sameName = declarations.getOrPut(method.name) { mutableListOf() }
                val clash = sameName.firstOrNull { !arityWindowsDisjoint(it.second, method) }
                if (clash != null) {
                    body.failAt(
                        parsed.nameToken,
                        "`${method.name}` is declared twice in `${shape.className}` (first on line " +
                            "${clash.first.line}, `${describeSignature(clash.second)}` answering " +
                            "${clash.second.describeArity()}) and this one answers ${method.describeArity()} — " +
                            (if (signaturesAgree(clash.second, method)) "the two signatures are the same, which " +
                                "Kotlin itself refuses"
                            else "a call with ${overlappingArity(clash.second, method)} argument(s) reaches both, " +
                                "and the table can only run one body for it"),
                    )
                    return null
                }
                sameName += parsed.nameToken to method
                methods.add(method)
            }
            keyword == "val" || keyword == "var" -> {
                if (signaled) {
                    body.fail("@Signal annotates a function, not a property")
                    return null
                }
                if (export == null) {
                    // A plain field never crosses the boundary, so only `@Export` properties are type-constrained.
                    body.pos++
                    body.skipMember()
                    continue
                }
                if (visibility != null) {
                    body.fail("an @Export property has to be public — the generated table writes it from outside " +
                        "the class, which `$visibility` does not allow")
                    return null
                }
                val keywordToken = body.cur()
                val property = parseExportProperty(body, keyword == "var", baseType, export) ?: return null
                properties.add(
                    property.ownedBy(
                        shape.className,
                        fileName,
                        keywordToken.line,
                        open = "open" in modifiers,
                        overrides = "override" in modifiers,
                    )
                )
            }
            keyword == "init" -> {
                body.fail("an `init` block is outside the script subset: the engine constructs the instance and " +
                    "then assigns every exported default, so code here would run before the scene has said " +
                    "anything — put it in `_ready()`")
                return null
            }
            keyword == "constructor" -> {
                body.fail("a secondary constructor is outside the script subset — the engine constructs one " +
                    "instance through `newState(name, instanceId)`")
                return null
            }
            keyword != null && keyword in setOf("class", "interface", "object", "typealias", "enum") -> {
                body.fail("a nested `$keyword` inside a script class is outside the subset: only the class's own " +
                    "members are mounted, so anything exported inside it would be invisible and anything the " +
                    "engine called would have no owner")
                return null
            }
            else -> {
                body.fail("`$keyword` is outside the script-class subset (methods and @Export properties only)")
                return null
            }
        }
    }

    val state = methods.firstOrNull { it.name == "kotlin_state" && it.arguments.isEmpty() && it.returnType == "String" }
    return ParsedScript(
        fileName, packageName, shape.className, baseType, methods, properties, state?.name, signals,
        chain.parent, chain.ancestors.map { it.shape.className },
    )
}

/** The declaring class, file and line written onto a member, so a clash message can point at the base too. */
fun ParsedMethod.ownedBy(
    owner: String, fileName: String, line: Int, open: Boolean, overrides: Boolean,
): ParsedMethod =
    ParsedMethod(name, arguments, returnType, open, overrides, owner, fileName, line)

/** The same for an exported property. */
fun ParsedProperty.ownedBy(
    owner: String, fileName: String, line: Int, open: Boolean, overrides: Boolean,
): ParsedProperty =
    ParsedProperty(name, type, literal, range, writable, open, overrides, owner, fileName, line, declarationEnd)

/**
 * One script class as the engine sees it: its own declarations plus everything its chain makes reachable.
 *
 * Walk nearest ancestor first and add only names the nearer class did not declare, which is exactly the shadowing
 * order Kotlin itself uses — so the **leaf** wins a name, and the generated table can emit `state.user.name(args)`
 * once per name and let the JVM-less binary's own virtual dispatch pick the body. Nothing at runtime changes for
 * this: the table is what the engine reads, and an inherited member that the leaf does not re-declare has the same
 * body either way.
 *
 * A name two classes both declare is not merged silently. Four shapes need a decision, and each is refused rather
 * than guessed, because the difference is visible in the engine's behaviour, not only in Kotlin's:
 *  * the same signature in both, where the subclass did not write `override`, or wrote it over a base member that
 *    is not `open` — the base cannot be replaced at all, and a table that silently took the leaf's body would be
 *    answering a question the compiler refused to ask;
 *  * a re-declaration (with or without `override`) of a **final** base member — a `var` replaced by a `val`, or a
 *    signal whose parameter types moved, is the same class of mistake;
 *  * two same-name members whose **arity windows overlap** — `f(a)` in the base and `f(a, b = 1)` in the subclass
 *    both answer a one-argument call, and the call carries only a name and a count. Disjoint windows are the legal
 *    overload set, and both entries are kept.
 *
 * An ancestor's `@Signal` arrives in **both** lists: its metadata belongs to the subclass's table, because that is
 * the table the engine reads when the node with the subclass script mounted connects to it. A `private` ancestor
 * helper is in no table at all, so it can neither be shadowed nor reached.
 */
fun mergeInherited(script: ParsedScript, ancestors: List<ParsedScript>, report: GeneratorReport): ParsedScript? {
    if (ancestors.isEmpty()) return script

    val methods = ArrayList(script.methods)
    val properties = ArrayList(script.properties)
    val signals = ArrayList(script.signals)
    // Every name the nearer classes answer, with *all* the entries behind it: an inherited overload is a second
    // window under the same name, so a candidate has to be compared against each of them.
    val methodByName = HashMap<String, MutableList<ParsedMethod>>()
    val propertyByName = HashMap<String, ParsedProperty>()
    val signalNames = HashSet<String>()
    script.methods.forEach { methodByName.getOrPut(it.name) { mutableListOf() }.add(it) }
    script.properties.forEach { propertyByName[it.name] = it }
    script.signals.forEach { signalNames.add(it.name) }
    var failed = false

    for (ancestor in ancestors) {
        val ancestorSignals = ancestor.signals.map { it.name }.toSet()
        for (candidate in ancestor.methods) {
            val nearer = methodByName.getOrPut(candidate.name) { mutableListOf() }
            val existing = nearer.firstOrNull { signaturesAgree(it, candidate) }
            if (existing == null) {
                val overlap = nearer.firstOrNull { !arityWindowsDisjoint(it, candidate) }
                if (overlap != null) {
                    report.add(
                        script.fileName,
                        overlap.line - 1,
                        "`${script.className}.${overlap.name}` (${overlap.fileName}:${overlap.line}) answers " +
                            "${overlap.describeArity()} and `${ancestor.className}.${candidate.name}` " +
                            "(${candidate.fileName}:${candidate.line}) answers ${candidate.describeArity()} — " +
                            "a call with ${overlappingArity(overlap, candidate)} argument(s) reaches both, and " +
                            "this dispatch has only a name and an argument count to choose with " +
                            "(${describeSignature(overlap)} vs ${describeSignature(candidate)})",
                    )
                    failed = true
                    continue
                }
                // Disjoint windows: both bodies are reachable, by different call sites. This is the inherited
                // half of an overload set, and the table lists both.
                nearer.add(candidate)
                methods.add(candidate)
                if (candidate.name in ancestorSignals && signalNames.add(candidate.name)) signals.add(candidate)
                continue
            }
            if (existing.overrides && !candidate.open) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` is marked `override` but " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "is not `open`, so there is nothing to override",
                )
                failed = true
                continue
            }
            if (!existing.overrides) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` re-declares " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "without `override` — " +
                        (if (candidate.open) "the base member is `open`, so say `override` to replace it"
                        else "the base member is final, so it cannot be replaced; rename one of them"),
                )
                failed = true
                continue
            }
            // Leaf wins: the nearer declaration is already in the table, and its body is what virtual dispatch
            // gives. A *default* is not part of the body though — it belongs to the parameter list the caller sees,
            // and Kotlin gives an override the base's values rather than its own, so the ancestor's trailing
            // defaults travel onto the leaf entry and the leaf answers the same window the base did.
            val carried = carryInheritedDefaults(existing, candidate)
            if (carried == null) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` declares a default argument on top of " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}), " +
                        "which declares one too — Kotlin refuses a default on an `override`, and the table publishes " +
                        "the inherited value, so write the subclass's parameters without `=`",
                )
                failed = true
                continue
            }
            if (carried !== existing) {
                methods[methods.indexOf(existing)] = carried
                nearer[nearer.indexOf(existing)] = carried
            }
        }
        for (candidate in ancestor.properties) {
            val existing = propertyByName[candidate.name]
            if (existing == null) {
                propertyByName[candidate.name] = candidate
                properties.add(candidate)
                continue
            }
            val differs = existing.type != candidate.type || existing.writable != candidate.writable
            if (differs) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}: ${existing.type}" +
                        (if (existing.writable) "" else " (val)") + "` and " +
                        "`${ancestor.className}.${candidate.name}: ${candidate.type}" +
                        (if (candidate.writable) "" else " (val)") + "` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "share a name with different shapes — the exported property list is keyed by name, and one " +
                        "entry can neither be a `val` and a `var` nor carry two types",
                )
                failed = true
                continue
            }
            if (existing.overrides && !candidate.open) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` is marked `override` but " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "is not `open`",
                )
                failed = true
                continue
            }
            if (!existing.overrides) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` re-declares the exported property " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "without `override` — an inherited export is already in the subclass's table; declare it once",
                )
                failed = true
                continue
            }
        }
    }
    if (failed) return null

    // Declaration order first, inherited entries after — the table's order is what the Connections panel lists.
    val state = methods.firstOrNull { it.name == "kotlin_state" && it.arguments.isEmpty() && it.returnType == "String" }
    return ParsedScript(
        script.fileName, script.packageName, script.className, script.baseType, methods, properties,
        state?.name, signals, script.parent, script.chain,
    )
}

/** Two signatures the table cannot serve under one name. Parameter *names* are not compared: Kotlin lets an `override` rename them, and the winner's spelling is the one the table publishes. */
fun signaturesAgree(left: ParsedMethod, right: ParsedMethod): Boolean =
    left.arguments.map { it.type } == right.arguments.map { it.type } &&
        left.returnType == right.returnType

/**
 * The override entry with the ancestor's trailing defaults moved onto it, or null for a restated default.
 *
 * Why the defaults have to move: the engine's dispatch reads *one* table — the leaf's — and `MethodBind`'s model of
 * a default is the trailing run of the parameter list it publishes (core/object/method_bind.h:71). An `override`
 * that dropped `b = 7` would narrow the window the leaf answers, so `obj.base_sum(1)` would report too-few on a
 * call the base accepted and the Kotlin compiler would still compile (Kotlin inherits the base's defaults;
 * restating them on an override is what it refuses). The subclass's parameter *names* win — the leaf's spelling is
 * what the table publishes — and only the values come from the base.
 */
fun carryInheritedDefaults(leaf: ParsedMethod, ancestor: ParsedMethod): ParsedMethod? {
    val ancestorDefaults = ancestor.arguments.count { it.default != null }
    if (ancestorDefaults == 0) return leaf
    if (leaf.arguments.any { it.default != null }) return null
    val arguments = leaf.arguments.mapIndexed { index, argument ->
        val inherited = ancestor.arguments.getOrNull(index)?.default
        if (inherited == null) argument else ParsedArgument(argument.name, argument.type, inherited)
    }
    return ParsedMethod(
        leaf.name, arguments, leaf.returnType, leaf.open, leaf.overrides, leaf.owner, leaf.fileName, leaf.line,
    )
}

fun describeSignature(method: ParsedMethod): String =
    "(${method.arguments.joinToString(", ") { "${it.name}: ${it.type}" }})" +
        (method.returnType?.let { ": $it" } ?: "")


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
                "    $field = ${owningList(element, "ids.map { ${referenceConstructor(element, "it")} }")}",
                "    return true",
            ) else listOf(
                "    val items = (value as? ArrayValue)?.${arrayAccessor(element)} ?: return false",
                "    $field = items",
                "    return true",
            )
        element in objectExportTypes -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    $field = ${owningList(element, "values.mapValues { ${referenceConstructor(element, "it.value")} }", map = true)}",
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
 * The engine channel's container build, so that it produces an **owning** container exactly where the script channel
 * does.
 *
 * `ids.map { … }` answers a plain `ArrayList`, which was harmless while the setter wrapped whatever reached it and is
 * not harmless now that the setter installs the value it is given: the engine's own `set` would be the one route left
 * that puts a raw mutable container behind a `RefCounted` export, and the property's accessor never runs again until
 * the next read. Only `RefCounted` gets this — [holdsReferences] is the set of exports that carry an accessor, and a
 * `Node`/`Node2D` container is an ownership question the scene file answers, not a refcount one.
 */
fun owningList(element: String, expression: String, map: Boolean = false): String =
    if (element != "RefCounted") {
        expression
    } else if (map) {
        "godot.binding.OwnedContainers.mapOfEntries($expression)"
    } else {
        "godot.binding.OwnedContainers.listOfElements($expression)"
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
fun render(script: ParsedScript, types: Map<String, EngineType>, scriptResRoot: String): String {
    val holder = "${script.className}State"
    val instance = script.className.lowercase()
    val out = StringBuilder()
    fun line(text: String) = out.append(text).append('\n')
    fun blank() = out.append('\n')

    // A name with more than one entry needs one generated function per entry, because `::x_add` names one body.
    // Only those names carry the arity in their symbol: leaving the single-entry ones alone is what keeps every
    // table this generator already produced byte-identical when the rule is added.
    val overloadedNames = script.methods.groupBy { it.name }.filterValues { it.size > 1 }.keys
    fun entryName(method: ParsedMethod): String =
        if (method.name in overloadedNames) "${instance}_${method.name}${method.arguments.size}" else "${instance}_${method.name}"

    line("// GENERATED by :generateScriptTables — do not edit; edit src/scripts/kotlin/${script.fileName} instead.")
    if (script.parent != null) {
        line("//   It presents `${script.className}`'s own declarations plus everything it inherits from " +
            "${script.chain.joinToString(" → ")};")
        line("//   an inherited entry calls the same member on the leaf instance, so the subclass's override answers.")
    }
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
        // A `val` already holds its default in the source, and the line below could not write it; the table only
        // re-assigns what the engine may assign.
        if (property.writable) line("        user.${property.name} = ${property.literal}")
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
        line("private fun ${entryName(method)}(self: ScriptObject, frame: ScriptCallFrame) {")
        line("    val state = self as $holder")
        for ((index, argument) in method.arguments.withIndex()) {
            val engine = types.getValue(argument.type)
            if (argument.default == null) {
                line("    val ${argument.name} = frame.${engine.reader}($index)")
                line("    if (${argument.name} == null) {")
                line("        frame.invalidArgument($index, ${engine.variantEnum})")
                line("        return")
                line("    }")
            } else {
                // The default is substituted *here*. `ScriptInstanceExtension::callp` forwards the caller's
                // `p_args/p_argcount` unchanged (core/object/script_language_extension.h:950-958), so nothing on
                // the engine side knows this parameter was omitted — the same arithmetic `MethodBind` uses for a
                // native method (`method_bind.h:71`, trailing-only) is this branch.
                line("    val ${argument.name} = if (frame.hasArgument($index)) {")
                line("        val given = frame.${engine.reader}($index)")
                line("        if (given == null) {")
                line("            frame.invalidArgument($index, ${engine.variantEnum})")
                line("            return")
                line("        }")
                line("        given")
                line("    } else ${argument.default}")
            }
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
        // B7b — the declaration site, which is the only `file:line` a debugger can report for a Kotlin frame.
        // The binary's own debug info names the *generated table entry* (`callablestore_kotlin_fire` in
        // build/generated/…), not the author's declaration, so a frame read from the stack unwinder would point
        // at a file the author never wrote. An inherited entry keeps the ancestor's file and line, because that
        // is where the body the call actually runs is declared.
        line("            sourcePath = \"$scriptResRoot${method.fileName}\",")
        line("            line = ${method.line},")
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
        if (method.requiredCount != method.arguments.size) {
            // Only an entry with a default carries these two, so every table written before #52 is unchanged.
            // `defaults` is the metadata half — the same values the call site above substitutes, published so the
            // Inspector, the docs and `Object.get_method_list()` see one declaration and not two.
            val defaulted = method.arguments.filter { it.default != null }
            line("            requiredCount = ${method.requiredCount},")
            line("            defaults = listOf(")
            for (argument in defaulted) {
                val valueClass = requireNotNull(types.getValue(argument.type).propValueClass) {
                    "${argument.type} has no PropValue writer, so its default cannot be published"
                }
                line("                $valueClass(${argument.default}),")
            }
            line("            ),")
        }
        line("            invoke = ::${entryName(method)},")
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
