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
//     inherited name without `override`, or uses `override` on a base member that cannot be replaced — which is
//     **not** the same as "is not marked `open`": Kotlin leaves an `override` open implicitly, so a three-layer
//     chain carries one `open` at the root and `override` on both layers below it, and only `final override`
//     closes the chain again ([overridable]); and an `override` that
//     **restates** an inherited default. The restatement is refused and the ancestor's literal is copied onto the
//     leaf's entry ([carryInheritedDefaults]) — Kotlin's own rule is that an override does not declare defaults, and
//     the leaf's table is the only one a call reads, so a caller that stops early has to be answered with the value
//     the chain declared. Two spellings of the same default would otherwise be two values to keep in sync. A base class is still mounted
//     on its own (it gets its own table from its own file), and a `private` ancestor helper never enters any table,
//     so it cannot be shadowed or reached through the engine.
//   * rejected at the boundary: `Int`/`Float` (engine INT is int64, engine FLOAT is double — accepting them would
//     truncate silently), a container of `StringName` (the scalar name type has a writer, an element does not),
//     nested containers outside the explicit method-channel row shapes and a container of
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
import java.security.MessageDigest

val scriptSourceDir = file(project.extra["godotScriptsPath"] as String)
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

val signedNarrowTypes = setOf("Int", "Short", "Byte")
val nullableNarrowTypes = signedNarrowTypes + setOf("UByte", "UShort", "UInt", "ULong")

val engineTypes = mapOf(
    // P2-1 — the engine's small value structs. Each is a plain Kotlin value that crosses as a copy through the one
    // codec in MathMarshalling.kt; the property channel names a typed value class per kind, so the field stays typed.
    "Vector2" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR2", "Vector2Value", "vector2Arg", "returnVector2", true),
    "Vector2i" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR2I", "Vector2iValue", "vector2iArg", "returnVector2i", true),
    "Vector3" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR3", "Vector3Value", "vector3Arg", "returnVector3", true),
    "Rect2" to EngineType("GDEXTENSION_VARIANT_TYPE_RECT2", "Rect2Value", "rect2Arg", "returnRect2", true),
    "Color" to EngineType("GDEXTENSION_VARIANT_TYPE_COLOR", "ColorValue", "colorArg", "returnColor", true),
    // P2-2 — the second batch, same codec.
    "Vector3i" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR3I", "Vector3iValue", "vector3iArg", "returnVector3i", true),
    "Vector4" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR4", "Vector4Value", "vector4Arg", "returnVector4", true),
    "Vector4i" to EngineType("GDEXTENSION_VARIANT_TYPE_VECTOR4I", "Vector4iValue", "vector4iArg", "returnVector4i", true),
    "Rect2i" to EngineType("GDEXTENSION_VARIANT_TYPE_RECT2I", "Rect2iValue", "rect2iArg", "returnRect2i", true),
    "Quaternion" to EngineType("GDEXTENSION_VARIANT_TYPE_QUATERNION", "QuaternionValue", "quaternionArg", "returnQuaternion", true),
    "Plane" to EngineType("GDEXTENSION_VARIANT_TYPE_PLANE", "PlaneValue", "planeArg", "returnPlane", true),
    "AABB" to EngineType("GDEXTENSION_VARIANT_TYPE_AABB", "AABBValue", "aabbArg", "returnAABB", true),
    "Transform2D" to EngineType("GDEXTENSION_VARIANT_TYPE_TRANSFORM2D", "Transform2DValue", "transform2DArg", "returnTransform2D", true),
    "Basis" to EngineType("GDEXTENSION_VARIANT_TYPE_BASIS", "BasisValue", "basisArg", "returnBasis", true),
    "Transform3D" to EngineType("GDEXTENSION_VARIANT_TYPE_TRANSFORM3D", "Transform3DValue", "transform3DArg", "returnTransform3D", true),
    "Projection" to EngineType("GDEXTENSION_VARIANT_TYPE_PROJECTION", "ProjectionValue", "projectionArg", "returnProjection", true),
    // P2-10 — NodePath (an Inspector node-path field when exported) and the math-element lists.
    "NodePath" to EngineType("GDEXTENSION_VARIANT_TYPE_NODE_PATH", "NodePathValue", "nodePathArg", "returnNodePath", true),
    // P2-15 — an opaque server handle; not exportable (GDScript refuses an RID export as well).
    "RID" to EngineType("GDEXTENSION_VARIANT_TYPE_RID", null, "ridArg", "returnRid", false),
    "List<Vector2>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "vector2ListArg", "returnVector2List", true),
    "List<Vector3>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "vector3ListArg", "returnVector3List", true),
    "List<Color>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "colorListArg", "returnColorList", true),
    // Matrix 1.4 (P5-85) — every math struct as a `Map<String, T>` value (method channel and `@Export`).
    "Map<String, Vector2>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector2>(%i, MathKind.VECTOR2)", "returnMathMap", true),
    "Map<String, Vector2i>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector2i>(%i, MathKind.VECTOR2I)", "returnMathMap", true),
    "Map<String, Vector3>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector3>(%i, MathKind.VECTOR3)", "returnMathMap", true),
    "Map<String, Rect2>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Rect2>(%i, MathKind.RECT2)", "returnMathMap", true),
    "Map<String, Color>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Color>(%i, MathKind.COLOR)", "returnMathMap", true),
    "Map<String, Vector3i>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector3i>(%i, MathKind.VECTOR3I)", "returnMathMap", true),
    "Map<String, Vector4>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector4>(%i, MathKind.VECTOR4)", "returnMathMap", true),
    "Map<String, Vector4i>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Vector4i>(%i, MathKind.VECTOR4I)", "returnMathMap", true),
    "Map<String, Rect2i>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Rect2i>(%i, MathKind.RECT2I)", "returnMathMap", true),
    "Map<String, Quaternion>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Quaternion>(%i, MathKind.QUATERNION)", "returnMathMap", true),
    "Map<String, Plane>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Plane>(%i, MathKind.PLANE)", "returnMathMap", true),
    "Map<String, AABB>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.AABB>(%i, MathKind.AABB)", "returnMathMap", true),
    "Map<String, Transform2D>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Transform2D>(%i, MathKind.TRANSFORM2D)", "returnMathMap", true),
    "Map<String, Basis>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Basis>(%i, MathKind.BASIS)", "returnMathMap", true),
    "Map<String, Transform3D>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Transform3D>(%i, MathKind.TRANSFORM3D)", "returnMathMap", true),
    "Map<String, Projection>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "mathMapArgOf<godot.scripting.Projection>(%i, MathKind.PROJECTION)", "returnMathMap", true),
    // Matrix 1.4 (P5-80) — every other math struct as a list element too (method channel and `@Export`), through
    // one generic reader/writer keyed by the struct's kind.
    "List<Vector2i>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Vector2i>(%i, MathKind.VECTOR2I)", "returnMathList", true),
    "List<Rect2>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Rect2>(%i, MathKind.RECT2)", "returnMathList", true),
    "List<Rect2i>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Rect2i>(%i, MathKind.RECT2I)", "returnMathList", true),
    "List<Vector3i>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Vector3i>(%i, MathKind.VECTOR3I)", "returnMathList", true),
    "List<Transform2D>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Transform2D>(%i, MathKind.TRANSFORM2D)", "returnMathList", true),
    "List<Vector4>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Vector4>(%i, MathKind.VECTOR4)", "returnMathList", true),
    "List<Vector4i>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Vector4i>(%i, MathKind.VECTOR4I)", "returnMathList", true),
    "List<Plane>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Plane>(%i, MathKind.PLANE)", "returnMathList", true),
    "List<Quaternion>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Quaternion>(%i, MathKind.QUATERNION)", "returnMathList", true),
    "List<AABB>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.AABB>(%i, MathKind.AABB)", "returnMathList", true),
    "List<Basis>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Basis>(%i, MathKind.BASIS)", "returnMathList", true),
    "List<Transform3D>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Transform3D>(%i, MathKind.TRANSFORM3D)", "returnMathList", true),
    "List<Projection>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "mathListArgOf<godot.scripting.Projection>(%i, MathKind.PROJECTION)", "returnMathList", true),
    "Long" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", "IntValue", "longArg", "returnLong", true),
    // P5-30 — Kotlin's 32-bit `Int` and `Float`, as C#'s `int`/`float` cross: the engine still carries INT (int64)
    // and FLOAT (double); an INT argument outside Int's range is *refused*, never truncated, and a Float is the
    // double narrowed to single precision. `propValueClass` is null because the field is not the value class's type;
    // the export read/write/default are spelled per type below ([narrowScalar]).
    "Int" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "intArg", "returnInt", true),
    "Float" to EngineType("GDEXTENSION_VARIANT_TYPE_FLOAT", null, "floatArg", "returnFloat", true),
    // Matrix 2.6 — `Short`/`Byte`, as C#'s `short`/`sbyte`: P5-30's `Int` rule at a narrower width (an INT outside
    // the type's range is refused, never truncated).
    "Short" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "shortArg", "returnShort", true),
    "Byte" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "byteArg", "returnByte", true),
    // Matrix 2.6 (P5-86) — the unsigned integers (C#'s `uint`/`ushort`/`byte`/`ulong`): engine INT, range-checked;
    // `ULong` holds only what a signed 64-bit INT can carry (0…Long.MAX), never a wrapped negative.
    "UInt" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "uintArg", "returnUInt", true),
    "UShort" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "ushortArg", "returnUShort", true),
    "UByte" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "ubyteArg", "returnUByte", true),
    "ULong" to EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "ulongArg", "returnULong", true),
    "Double" to EngineType("GDEXTENSION_VARIANT_TYPE_FLOAT", "FloatValue", "doubleArg", "returnDouble", true),
    "Boolean" to EngineType("GDEXTENSION_VARIANT_TYPE_BOOL", "BoolValue", "boolArg", "returnBoolean", true),
    "String" to EngineType("GDEXTENSION_VARIANT_TYPE_STRING", "StringValue", "stringArg", "returnString", true),
    // The engine's interned name. It reads like `String` and is not the same Variant: the reader accepts either
    // spelling (a driver writes `"hero"`, the engine writes `&"hero"`), while the *writer* builds a real
    // `TYPE_STRING_NAME` through `variant_construct`, and the published metadata says STRING_NAME — which is what
    // lets GDScript assign the answer to a `StringName` variable without a conversion. P5-27 — exportable, as
    // GDScript's `@export var n: StringName` is: the property is STRING_NAME, a write may arrive as either spelling
    // (the Inspector's text field hands over a String), and the read answers a real StringName.
    "StringName" to EngineType("GDEXTENSION_VARIANT_TYPE_STRING_NAME", "StringNameValue", "stringNameArg", "returnStringName", true),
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
    // directions cross as a CALLABLE Variant, so `propValueClass` is null. See `godot.scripting.Callable`.
    // P5-92 — exportable as `Callable?` = null, the way GDScript's `@export var c: Callable` is (BUILTIN export,
    // gdscript_parser.cpp:4810-4814: type CALLABLE, no hint); the property owns a retained copy of what is set.
    "Callable" to EngineType("GDEXTENSION_VARIANT_TYPE_CALLABLE", null, "callableArg", "returnCallable", true),
    // Matrix 2.14 (P5-70) — `Any?`, C#'s `Variant`: any Variant this boundary can carry, read as its Kotlin value
    // (the signal-argument mapping) and written back the same way; published as Variant (NIL). Not exportable.
    "Any" to EngineType("GDEXTENSION_VARIANT_TYPE_NIL", null, "variantArg", "returnVariant", false),
    // Matrix 1.13 — Godot's `Signal` value (object + name); `@Signal` keeps the declaration spelling, so the value
    // type is `GodotSignal`. A plain value with no lifetime, so no borrow rule. P5-92 — exportable as
    // `GodotSignal?` = null: GDScript accepts `@export var s: Signal` as a BUILTIN export (type SIGNAL, no hint),
    // which corrects the earlier note here that it refuses one.
    "GodotSignal" to EngineType("GDEXTENSION_VARIANT_TYPE_SIGNAL", null, "signalArg", "returnSignal", true),
    // Matrix 1.13 (P5-95) — Callable and Signal as container elements of a method parameter or return. A Callable
    // element arrives as a borrowed wrapper over a copy its frame owns (`CallableBridge.borrowCopy`), expiring with the
    // call like a scalar Callable argument; a Signal element is a plain value. P5-96 — exportable, as GDScript's
    // `@export var a: Array[Callable]` / `Array[Signal]` (`25:` / `26:`): the property retains each Callable element.
    "List<Callable>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "callableListArg", "returnCallableList", true),
    "Map<String, Callable>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "callableMapArg", "returnCallableMap", true),
    "List<GodotSignal>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "signalListArg", "returnSignalList", true),
    "Map<String, GodotSignal>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "signalMapArg", "returnSignalMap", true),
    // The container boundary. A parameter is a **snapshot** walked out of the caller's Variant
    // (`variant_get_indexed`/`variant_get_keyed` — the array itself is never retained, so a later mutation by
    // GDScript is invisible); a return value is built here and handed over by `variant_duplicate`. The element
    // set is the four scalars, so each list and map has four spellings: an element is read by the same rule as
    // the matching scalar parameter (`longArg` INT-only, `doubleArg` INT-or-FLOAT, `boolArg` BOOL-only,
    // `stringArg` STRING-or-STRING_NAME). `[Node2D]` and `{1: 2}` are refused rather than coerced, and
    // `propValueClass` is null for every container because the generated accessors name `ArrayValue`/
    // `DictionaryValue` directly, with the element rule taken from the property table (#48).
    "List<Long>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "longListArg", "returnLongList", true),
    "List<Long?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableLongListArg", "returnNullableLongList", true),
    "List<Double>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "doubleListArg", "returnDoubleList", true),
    "List<Double?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableDoubleListArg", "returnNullableDoubleList", true),
    "List<Boolean?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableBooleanListArg", "returnNullableBooleanList", true),
    "List<String?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableStringListArg", "returnNullableStringList", true),
    "List<Boolean>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "booleanListArg", "returnBooleanList", true),
    "List<String>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "stringListArg", "returnStringList", true),
    // A packed string snapshot uses the engine type required by custom export platform virtuals.
    "PackedStringArray" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY", null,
        "packedStringArrayArg", "returnPackedStringArray", false),
    "PackedByteArray" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY", null,
        "packedByteArrayArg", "returnPackedByteArray", false),
    "PackedInt32Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY", null,
        "packedInt32ArrayArg", "returnPackedInt32Array", false),
    "PackedVector2Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY", null,
        "packedVector2ArrayArg", "returnPackedVector2Array", false),
    "PackedInt64Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY", null,
        "packedInt64ArrayArg", "returnPackedInt64Array", false),
    "PackedFloat32Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY", null,
        "packedFloat32ArrayArg", "returnPackedFloat32Array", false),
    "PackedFloat64Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY", null,
        "packedFloat64ArrayArg", "returnPackedFloat64Array", false),
    "PackedVector3Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY", null,
        "packedVector3ArrayArg", "returnPackedVector3Array", false),
    "PackedVector4Array" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY", null,
        "packedVector4ArrayArg", "returnPackedVector4Array", false),
    "PackedColorArray" to EngineType("GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY", null,
        "packedColorArrayArg", "returnPackedColorArray", false),
    // Method-channel snapshots for bounded integer rows and the engine translation parser’s packed text rows.
    "List<List<Vector2>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "PackedVector2RowsValue",
        "packedVector2RowsArg", "returnPackedVector2Rows", true),
    "Map<String, PackedVector2Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector2MapValue",
        "packedVector2MapArg", "returnPackedVector2Map", true),
    "Map<String, PackedVector3Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector3MapValue",
        "packedVector3MapArg", "returnPackedVector3Map", true),
    "Map<String, List<PackedVector2Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector2GroupsValue",
        "packedVector2GroupsArg", "returnPackedVector2Groups", true),
    "Map<String, List<PackedVector4Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector4GroupsValue",
        "packedVector4GroupsArg", "returnPackedVector4Groups", true),
    "Map<String, List<PackedColorArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedColorGroupsValue",
        "packedColorGroupsArg", "returnPackedColorGroups", true),
    "Map<String, List<PackedFloat32Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedFloat32GroupsValue",
        "packedFloat32GroupsArg", "returnPackedFloat32Groups", true),
    "Map<String, List<PackedFloat64Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedFloat64GroupsValue",
        "packedFloat64GroupsArg", "returnPackedFloat64Groups", true),
    "Map<String, List<PackedInt32Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedInt32GroupsValue",
        "packedInt32GroupsArg", "returnPackedInt32Groups", true),
    "Map<String, List<PackedInt64Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedInt64GroupsValue",
        "packedInt64GroupsArg", "returnPackedInt64Groups", true),
    "Map<String, List<PackedStringArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedStringGroupsValue",
        "packedStringGroupsArg", "returnPackedStringGroups", true),
    "Map<String, List<PackedByteArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedByteGroupsValue",
        "packedByteGroupsArg", "returnPackedByteGroups", true),
    "Map<StringName, List<PackedByteArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedByteGroupsValue", "namedPackedByteGroupsArg", "returnNamedPackedByteGroups", true),
    "Map<StringName, List<PackedInt32Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedInt32GroupsValue", "namedPackedInt32GroupsArg", "returnNamedPackedInt32Groups", true),
    "Map<StringName, List<PackedInt64Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedInt64GroupsValue", "namedPackedInt64GroupsArg", "returnNamedPackedInt64Groups", true),
    "Map<StringName, List<PackedFloat32Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedFloat32GroupsValue", "namedPackedFloat32GroupsArg", "returnNamedPackedFloat32Groups", true),
    "Map<StringName, List<PackedFloat64Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedFloat64GroupsValue", "namedPackedFloat64GroupsArg", "returnNamedPackedFloat64Groups", true),
    "Map<StringName, List<PackedVector2Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector2GroupsValue", "namedPackedVector2GroupsArg", "returnNamedPackedVector2Groups", true),
    "Map<StringName, List<PackedVector4Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector4GroupsValue", "namedPackedVector4GroupsArg", "returnNamedPackedVector4Groups", true),
    "Map<StringName, List<PackedColorArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedColorGroupsValue", "namedPackedColorGroupsArg", "returnNamedPackedColorGroups", true),
    "Map<StringName, List<PackedStringArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedStringGroupsValue", "namedPackedStringGroupsArg", "returnNamedPackedStringGroups", true),
    "Map<StringName, List<PackedVector3Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector3GroupsValue", "namedPackedVector3GroupsArg", "returnNamedPackedVector3Groups", true),
    "Map<String, List<PackedVector3Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector3GroupsValue",
        "packedVector3GroupsArg", "returnPackedVector3Groups", true),
    "Map<StringName, PackedByteArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedByteMapValue", "namedPackedByteMapArg", "returnNamedPackedByteMap", true),
    "Map<StringName, PackedInt32Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedInt32MapValue", "namedPackedInt32MapArg", "returnNamedPackedInt32Map", true),
    "Map<StringName, PackedInt64Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedInt64MapValue", "namedPackedInt64MapArg", "returnNamedPackedInt64Map", true),
    "Map<StringName, PackedFloat32Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedFloat32MapValue", "namedPackedFloat32MapArg", "returnNamedPackedFloat32Map", true),
    "Map<StringName, PackedFloat64Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedFloat64MapValue", "namedPackedFloat64MapArg", "returnNamedPackedFloat64Map", true),
    "Map<StringName, PackedStringArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedStringMapValue", "namedPackedStringMapArg", "returnNamedPackedStringMap", true),
    "Map<NodePath, PackedVector3Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "PathPackedVector3MapValue", "pathPackedVector3MapArg", "returnPathPackedVector3Map", true),
    "Map<NodePath, List<PackedInt32Array>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "PathPackedInt32GroupsValue", "pathPackedInt32GroupsArg", "returnPathPackedInt32Groups", true),
    "Map<NodePath, PackedVector2Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "PathPackedVector2MapValue", "pathPackedVector2MapArg", "returnPathPackedVector2Map", true),
    "Map<NodePath, PackedColorArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "PathPackedColorMapValue", "pathPackedColorMapArg", "returnPathPackedColorMap", true),
    "Map<StringName, PackedVector2Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector2MapValue", "namedPackedVector2MapArg", "returnNamedPackedVector2Map", true),
    "Map<StringName, PackedVector3Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector3MapValue", "namedPackedVector3MapArg", "returnNamedPackedVector3Map", true),
    "Map<StringName, PackedVector4Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedVector4MapValue", "namedPackedVector4MapArg", "returnNamedPackedVector4Map", true),
    "Map<StringName, PackedColorArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY",
        "NamedPackedColorMapValue", "namedPackedColorMapArg", "returnNamedPackedColorMap", true),
    "Map<String, PackedVector4Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedVector4MapValue",
        "packedVector4MapArg", "returnPackedVector4Map", true),
    "Map<String, PackedColorArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedColorMapValue",
        "packedColorMapArg", "returnPackedColorMap", true),
    "Map<String, PackedInt32Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedInt32MapValue",
        "packedInt32MapArg", "returnPackedInt32Map", true),
    "Map<String, PackedInt64Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedInt64MapValue",
        "packedInt64MapArg", "returnPackedInt64Map", true),
    "Map<String, PackedStringArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedStringMapValue",
        "packedStringMapArg", "returnPackedStringMap", true),
    "Map<String, PackedFloat32Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedFloat32MapValue",
        "packedFloat32MapArg", "returnPackedFloat32Map", true),
    "Map<String, PackedFloat64Array>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedFloat64MapValue",
        "packedFloat64MapArg", "returnPackedFloat64Map", true),
    "Map<String, PackedByteArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "PackedByteMapValue",
        "packedByteMapArg", "returnPackedByteMap", true),
    "List<List<PackedByteArray>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "PackedBytePagesValue",
        "packedBytePagesArg", "returnPackedBytePages", true),
    "List<PackedByteArray>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "PackedByteRowsValue",
        "packedByteRowsArg", "returnPackedByteRows", true),
    "List<List<String>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "PackedStringRowsValue", "packedStringRowsArg", "returnPackedStringRows", true),
    "List<List<Int>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "IntRowsValue", "intRowsArg", "returnIntRows", true),
    "List<List<Int?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "NullableIntRowsValue",
        "nullableIntRowsArg", "returnNullableIntRows", true),
    "List<List<Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "DoubleRowsValue", "doubleRowsArg", "returnDoubleRows", true),
    "List<List<Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "NullableDoubleRowsValue",
        "nullableDoubleRowsArg", "returnNullableDoubleRows", true),
    "List<List<Boolean>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "BooleanRowsValue", "booleanRowsArg", "returnBooleanRows", true),
    "List<List<Long>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "LongRowsValue", "longRowsArg", "returnLongRows", true),
    "List<List<Long?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "NullableLongRowsValue", "nullableLongRowsArg", "returnNullableLongRows", true),
    "List<List<String?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "NullableStringRowsValue",
        "nullableStringRowsArg", "returnNullableStringRows", true),
    "List<List<Boolean?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", "NullableBooleanRowsValue",
        "nullableBooleanRowsArg", "returnNullableBooleanRows", true),
    "Map<String, List<Short>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "ShortRowMapValue",
        "shortRowMapArg", "returnShortRowMap", true),
    "Map<String, List<Short?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableShortRowMapValue",
        "nullableShortRowMapArg", "returnNullableShortRowMap", true),
    "Map<Long, List<Short>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyShortRowMapValue",
        "intKeyShortRowMapArg", "returnIntKeyShortRowMap", true),
    "Map<Long, List<Short?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableShortRowMapValue",
        "intKeyNullableShortRowMapArg", "returnIntKeyNullableShortRowMap", true),
    "Map<String, List<UShort>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "UShortRowMapValue",
        "ushortRowMapArg", "returnUShortRowMap", true),
    "Map<String, List<UShort?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableUShortRowMapValue",
        "nullableUShortRowMapArg", "returnNullableUShortRowMap", true),
    "Map<Long, List<UShort>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyUShortRowMapValue",
        "intKeyUShortRowMapArg", "returnIntKeyUShortRowMap", true),
    "Map<Long, List<UShort?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableUShortRowMapValue",
        "intKeyNullableUShortRowMapArg", "returnIntKeyNullableUShortRowMap", true),
    "Map<String, List<Byte>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "ByteRowMapValue",
        "byteRowMapArg", "returnByteRowMap", true),
    "Map<String, List<Byte?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableByteRowMapValue",
        "nullableByteRowMapArg", "returnNullableByteRowMap", true),
    "Map<Long, List<Byte>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyByteRowMapValue",
        "intKeyByteRowMapArg", "returnIntKeyByteRowMap", true),
    "Map<Long, List<Byte?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableByteRowMapValue",
        "intKeyNullableByteRowMapArg", "returnIntKeyNullableByteRowMap", true),
    "Map<String, List<UByte>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "UByteRowMapValue",
        "ubyteRowMapArg", "returnUByteRowMap", true),
    "Map<String, List<UByte?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableUByteRowMapValue",
        "nullableUByteRowMapArg", "returnNullableUByteRowMap", true),
    "Map<Long, List<UByte>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyUByteRowMapValue",
        "intKeyUByteRowMapArg", "returnIntKeyUByteRowMap", true),
    "Map<Long, List<UByte?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableUByteRowMapValue",
        "intKeyNullableUByteRowMapArg", "returnIntKeyNullableUByteRowMap", true),
    "Map<String, List<UInt>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "UIntRowMapValue",
        "uintRowMapArg", "returnUIntRowMap", true),
    "Map<String, List<UInt?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableUIntRowMapValue",
        "nullableUIntRowMapArg", "returnNullableUIntRowMap", true),
    "Map<Long, List<UInt>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyUIntRowMapValue",
        "intKeyUIntRowMapArg", "returnIntKeyUIntRowMap", true),
    "Map<Long, List<UInt?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableUIntRowMapValue",
        "intKeyNullableUIntRowMapArg", "returnIntKeyNullableUIntRowMap", true),
    "Map<String, List<Int>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntRowMapValue",
        "intRowMapArg", "returnIntRowMap", true),
    "Map<String, List<Int?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableIntRowMapValue",
        "nullableIntRowMapArg", "returnNullableIntRowMap", true),
    "Map<Long, List<Int>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyIntRowMapValue",
        "intKeyIntRowMapArg", "returnIntKeyIntRowMap", true),
    "Map<Long, List<Int?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableIntRowMapValue",
        "intKeyNullableIntRowMapArg", "returnIntKeyNullableIntRowMap", true),
    "Map<String, List<Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "DoubleRowMapValue",
        "doubleRowMapArg", "returnDoubleRowMap", true),
    "Map<String, List<Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableDoubleRowMapValue",
        "nullableDoubleRowMapArg", "returnNullableDoubleRowMap", true),
    "Map<Long, List<Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyDoubleRowMapValue",
        "intKeyDoubleRowMapArg", "returnIntKeyDoubleRowMap", true),
    "Map<Long, List<Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableDoubleRowMapValue",
        "intKeyNullableDoubleRowMapArg", "returnIntKeyNullableDoubleRowMap", true),
    "Map<String, List<String>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "StringRowMapValue",
        "stringRowMapArg", "returnStringRowMap", true),
    "Map<String, List<String?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableStringRowMapValue",
        "nullableStringRowMapArg", "returnNullableStringRowMap", true),
    "Map<Long, List<String>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyStringRowMapValue",
        "intKeyStringRowMapArg", "returnIntKeyStringRowMap", true),
    "Map<Long, List<String?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableStringRowMapValue",
        "intKeyNullableStringRowMapArg", "returnIntKeyNullableStringRowMap", true),
    "Map<String, List<Boolean>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "BooleanRowMapValue",
        "booleanRowMapArg", "returnBooleanRowMap", true),
    "Map<String, List<Boolean?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableBooleanRowMapValue",
        "nullableBooleanRowMapArg", "returnNullableBooleanRowMap", true),
    "Map<Long, List<Boolean>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyBooleanRowMapValue",
        "intKeyBooleanRowMapArg", "returnIntKeyBooleanRowMap", true),
    "Map<Long, List<Boolean?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableBooleanRowMapValue",
        "intKeyNullableBooleanRowMapArg", "returnIntKeyNullableBooleanRowMap", true),
    "Map<String, Map<Long, Long>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NestedInt64MapValue",
        "nestedInt64MapArg", "returnNestedInt64Map", true),
    "Map<Long, Map<Long, Long?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedNullableInt64MapValue",
        "intKeyNestedNullableInt64MapArg", "returnIntKeyNestedNullableInt64Map", true),
    "Map<Long, Map<Long, Long>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedInt64MapValue",
        "intKeyNestedInt64MapArg", "returnIntKeyNestedInt64Map", true),
    "Map<Long, Map<Long, Int>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedInt64MapValue",
        "intKeyNestedInt64MapArg(%i)?.let(::narrowInt32GroupMap)", "returnIntKeyNestedInt64Map", true),
    "Map<Long, Map<Long, Int?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedNullableInt64MapValue",
        "intKeyNestedNullableInt64MapArg(%i)?.let(::narrowNullableInt32GroupMap)", "returnIntKeyNestedNullableInt64Map", true),
    "Map<String, Map<Long, Long?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NestedNullableInt64MapValue",
        "nestedNullableInt64MapArg", "returnNestedNullableInt64Map", true),
    "Map<StringName, Map<Long, Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NameKeyNestedDoubleMapValue",
        "nameKeyNestedDoubleMapArg", "returnNameKeyNestedDoubleMap", true),
    "Map<StringName, Map<Long, Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NameKeyNestedNullableDoubleMapValue",
        "nameKeyNestedNullableDoubleMapArg", "returnNameKeyNestedNullableDoubleMap", true),
    "Map<String, Map<Long, Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NestedDoubleMapValue",
        "nestedDoubleMapArg", "returnNestedDoubleMap", true),
    "Map<String, Map<Long, Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NestedNullableDoubleMapValue",
        "nestedNullableDoubleMapArg", "returnNestedNullableDoubleMap", true),
    "Map<Long, Map<Long, Double>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedDoubleMapValue",
        "intKeyNestedDoubleMapArg", "returnIntKeyNestedDoubleMap", true),
    "Map<Long, Map<Long, Double?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNestedNullableDoubleMapValue",
        "intKeyNestedNullableDoubleMapArg", "returnIntKeyNestedNullableDoubleMap", true),
    "Map<String, List<Long>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "LongRowMapValue", "longRowMapArg", "returnLongRowMap", true),
    "Map<String, List<Long?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "NullableLongRowMapValue", "nullableLongRowMapArg", "returnNullableLongRowMap", true),
    "Map<Long, List<Long>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyLongRowMapValue", "intKeyLongRowMapArg", "returnIntKeyLongRowMap", true),
    "Map<Long, List<Long?>>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", "IntKeyNullableLongRowMapValue",
        "intKeyNullableLongRowMapArg", "returnIntKeyNullableLongRowMap", true),
    // PrimitiveMesh geometry uses the engine's packed array surface slots. Return only.
    "MeshBlendShapeArrays" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnMeshBlendShapeArrays", false),
    "PrimitiveMeshArrays" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnPrimitiveMeshArrays", false),
    "FontGlyphContours" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnFontGlyphContours", false),
    "ShapedTextObjectKeys" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnShapedTextObjectKeys", false),
    "XrSystemInfo" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnXrSystemInfo", false),
    "FontSupportedFeatures" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnFontSupportedFeatures", false),
    "FontOpenTypeNames" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnFontOpenTypeNames", false),
    "FontVariationAxes" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnFontVariationAxes", false),
    "FontVariationCoordinates" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "fontVariationCoordinatesArg", "returnFontVariationCoordinates", false),
    "FontFeatureOverrides" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "fontFeatureOverridesArg", "returnFontFeatureOverrides", false),
    "FontSizeCacheInfo" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnFontSizeCacheInfo", false),
    "CameraFeedFormats" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnCameraFeedFormats", false),
    "CameraFeedFormatParameters" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "cameraFeedFormatParametersArg", "", false),
    "AudioStreamParameters" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnAudioStreamParameters", false),
    "ExportPresetOptions" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnExportPresetOptions", false),
    "ExportPresetOverrides" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnExportPresetOverrides", false),
    // An editor highlighter returns the engine's integer-column Dictionary of color records. Return only.
    "SyntaxHighlighting" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnSyntaxHighlighting", false),
    // P5-193 — `EditorSceneFormatImporter._import_scene`'s option Dictionary, as a read-only deep copy
    // (godot.scripting.SceneImportOptions). A parameter type only: it is a copy of an engine argument, not a value a
    // script hands back, so a return or an @Export of it is refused below.
    "SceneImportOptions" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "sceneImportOptionsArg", "returnSceneImportOptions", false),
    // P5-346b — `CodeEdit._filter_code_completion_candidates`'s candidate list, in **both** directions: the engine
    // hands an `Array[Dictionary]` of seven-key records and assigns the answer Variant back into one
    // (scene/gui/code_edit.cpp:3882-3892 builds the argument, :3909-3915 reads the answer), so unlike the snapshot
    // parameter types above this one needs a return writer too, and that writer builds a *typed* array
    // (`godot.binding.codeCompletionCandidateItems`). Not exportable: an Inspector has nothing to filter a
    // candidate record on, and GDScript's own `Array[Dictionary]` export is not a value an editor would set.
    "CodeCompletionOptions" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "codeCompletionOptionsArg", "returnCodeCompletionOptions", false),
    // P5-347a — `AnimationNode._get_parameter_list`'s property records, which the engine reads with
    // `PropertyInfo::from_dict` (six keys, core/object/property_info.cpp:47-74) and then turns into the AnimationTree
    // hub's own parameter paths (scene/animation/animation_tree.cpp:839-853). Return only, like `AudioStreamParameters`
    // above: nothing in this family hands a script an array of records — the other three parameter virtuals take a
    // `StringName` and answer a bool or a Variant — so there is no argument reader to mount, and an Inspector has
    // nothing to edit on a record whose default comes from a *different* virtual.
    "GltfExportProperties" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnGltfExportProperties", false),
    "AnimationNodeParameters" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnAnimationNodeParameters", false),
    // P5-347b — `AnimationNode._get_child_nodes`'s child table: the pairs `AnimationNode::get_child_nodes` walks out of
    // a `Dictionary` (scene/animation/animation_tree.cpp:96-105) and the hub then recurses through, one path segment
    // per pair (:865-867). Return only, for the same reason as the record above and a stronger one: the C++ virtual is
    // not `bind_method`-ed at all — the only `_get_child_nodes` name in `_bind_methods` is the `GDVIRTUAL_BIND` at :578
    // — so nothing in this family could hand a script an array of these pairs to read, and the one child-list that *is*
    // exposed to scripts, `AnimationNodeBlendTree.get_node_list` (scene/animation/animation_blend_tree.cpp:1958),
    // answers `Array[StringName]`: the names without the nodes, which is a different question. Not exportable: an
    // Inspector cannot edit a tree through a record of instance ids, and the value an editor would set is the node
    // itself, which the blend tree's own `node` property already is.
    "AnimationNodeChildren" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "", "returnAnimationNodeChildren", false),
    "PreviewMetadata" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "previewMetadataArg", "", false),
    "MultiplayerRpcPayload" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "multiplayerRpcPayloadArg", "", false),
    "EditorDebuggerPayload" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "editorDebuggerPayloadArg", "", false),
    "GltfNodeJson" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "gltfNodeJsonArg", "", false),
    "GltfObjectModelMapping" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnGltfObjectModelMapping", false),
    "TextureVolumeImages" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnTextureVolumeImages", false),
    "EditorHighlighterFactoryResult" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnEditorHighlighterFactoryResult", false),
    "EditorIconResult" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnEditorIconResult", false),
    "EditorResourceConversionResult" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnEditorResourceConversionResult", false),
    "EditorGizmoFactoryResult" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnEditorGizmoFactoryResult", false),
    "AudioPlaybackHandoff" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnAudioPlaybackHandoff", false),
    "TextureImageHandoff" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnTextureImageHandoff", false),
    "ExportResourceCopy" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnExportResourceCopy", false),
    "ExportSceneCopy" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnExportSceneCopy", false),
    "PostImportSceneCopy" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "", "returnPostImportSceneCopy", false),
    "EditorDockLayoutDraft" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "editorDockLayoutDraftArg", "", false),
    "EditorDockLayoutSnapshot" to EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "editorDockLayoutSnapshotArg", "", false),
    "EditorWorkspaceState" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "editorWorkspaceStateArg", "returnEditorWorkspaceState", false),
    "EditorImportSchema" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "", "returnEditorImportSchema", false),
    "EditorImportValues" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "editorImportValuesArg", "", false),
    "EditorImportOutput" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "editorImportOutputArg", "", false),
    "GltfNodeExport" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "gltfNodeExportArg", "", false),
    "GltfImageExport" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "gltfImageExportArg", "", false),
    "GltfTextureExport" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "gltfTextureExportArg", "", false),
    "FileSystemMenuContext" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "fileSystemMenuContextArg", "", false),
    "SceneTreeMenuContext" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "sceneTreeMenuContextArg", "", false),
    "ScriptCodeMenuContext" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "scriptCodeMenuContextArg", "", false),
    "EditorPathMenuContext" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "editorPathMenuContextArg", "", false),
    "EditorObjectMenuContext" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "editorObjectMenuContextArg", "", false),
    "Map<String, Long>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "longMapArg", "returnLongMap", true),
    "Map<String, Long?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableLongMapArg", "returnNullableLongMap", true),
    "Map<Long, Long>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyLongMapArg", "returnIntKeyLongMap", true),
    "Map<Long, Long?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableLongMapArg", "returnIntKeyNullableLongMap", true),
    "Map<String, Double>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "doubleMapArg", "returnDoubleMap", true),
    "Map<String, Double?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableDoubleMapArg", "returnNullableDoubleMap", true),
    "Map<Long, Double?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableDoubleMapArg", "returnIntKeyNullableDoubleMap", true),
    "Map<String, Boolean?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableBooleanMapArg", "returnNullableBooleanMap", true),
    "Map<Long, Boolean?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableBooleanMapArg", "returnIntKeyNullableBooleanMap", true),
    "Map<String, String?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableStringMapArg", "returnNullableStringMap", true),
    "Map<Long, String?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableStringMapArg", "returnIntKeyNullableStringMap", true),
    "Map<String, Boolean>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "booleanMapArg", "returnBooleanMap", true),
    "Map<String, String>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "stringMapArg", "returnStringMap", true),
    // Matrix 2.6 — narrow numeric elements on the method channel: INT/FLOAT elements, each checked against the
    // declared width (one out-of-range element refuses the container). Exportable as typed `Array[int]`/`Array[float]`
    // (and the Dictionary forms), the write checking every element's width the same way.
    "List<Int>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "intListArg", "returnIntList", true),
    // Matrix 2.6 (P5-97) — unsigned elements: range-checked INT elements (`2:`), as the scalar unsigned types are.
    "List<UInt>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "uintListArg", "returnUIntList", true),
    "Map<String, UInt>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "uintMapArg", "returnUIntMap", true),
    "List<UShort>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "ushortListArg", "returnUShortList", true),
    "Map<String, UShort>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "ushortMapArg", "returnUShortMap", true),
    "List<UByte>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "ubyteListArg", "returnUByteList", true),
    "Map<String, UByte>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "ubyteMapArg", "returnUByteMap", true),
    "List<ULong>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "ulongListArg", "returnULongList", true),
    "Map<String, ULong>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "ulongMapArg", "returnULongMap", true),
    "Map<String, Int>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intMapArg", "returnIntMap", true),
    "List<Short>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "shortListArg", "returnShortList", true),
    "Map<String, Short>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "shortMapArg", "returnShortMap", true),
    "List<Byte>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "byteListArg", "returnByteList", true),
    "Map<String, Byte>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "byteMapArg", "returnByteMap", true),
    "List<Float>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "floatListArg", "returnFloatList", true),
    "Map<String, Float>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "floatMapArg", "returnFloatMap", true),
    // P5-28 — StringName elements: either text spelling read, a real STRING_NAME written (typed `Array[StringName]`).
    "List<StringName>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "stringNameListArg", "returnStringNameList", true),
    "List<StringName?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableStringNameListArg", "returnNullableStringNameList", true),
    "Map<String, StringName>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "stringNameMapArg", "returnStringNameMap", true),
    "Map<String, StringName?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableStringNameMapArg", "returnNullableStringNameMap", true),
    "Map<Long, StringName?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableStringNameMapArg", "returnIntKeyNullableStringNameMap", true),
    "List<NodePath>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "gltfPointerPathsArg", "", false),
    "List<NodePath?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableNodePathListArg", "returnNullableNodePathList", true),
    "Map<String, NodePath?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableNodePathMapArg", "returnNullableNodePathMap", true),
    "Map<Long, NodePath?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableNodePathMapArg", "returnIntKeyNullableNodePathMap", true),
    "List<Vector2?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableVector2ListArg", "returnNullableVector2List", true),
    "Map<String, Vector2?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableVector2MapArg", "returnNullableVector2Map", true),
    "Map<Long, Vector2?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableVector2MapArg", "returnIntKeyNullableVector2Map", true),
    "List<Vector2i?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "nullableVector2iListArg", "returnNullableVector2iList", true),
    "Map<String, Vector2i?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "nullableVector2iMapArg", "returnNullableVector2iMap", true),
    "Map<Long, Vector2i?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "intKeyNullableVector2iMapArg", "returnIntKeyNullableVector2iMap", true),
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
) + UnsignedGroupMap.byType.mapValues { (_, shape) -> shape.boundaryType() } + nullableNarrowTypes.flatMap { type ->
    val list = narrowNullableIntegerValues("values", type, dictionary = false)
    val map = narrowNullableIntegerValues("values", type, dictionary = true)
    listOf(
        "List<$type?>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null,
            "nullableLongListArg(%i)?.let { values -> $list }", if (type == "ULong") "returnNullableULongList" else "returnNullableLongList", true),
        "Map<String, $type?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
            "nullableLongMapArg(%i)?.let { values -> $map }", if (type == "ULong") "returnNullableULongMap" else "returnNullableLongMap", true),
        "Map<Long, $type?>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
            "intKeyNullableLongMapArg(%i)?.let { values -> $map }", if (type == "ULong") "returnIntKeyNullableULongMap" else "returnIntKeyNullableLongMap", true),
    )
}

/**
 * The canonical spelling [engineTypes] is keyed by is now produced by the parser itself (`readType`), which builds
 * `Map<String, Long>` from tokens: one `>` consumed per nesting level, a space after each comma, a qualified name
 * reduced to its last segment. The two text helpers this replaces — a whitespace-collapsing `canonicalType` and a
 * bracket-counting `splitParameters` — were both workarounds for reading a declaration without a scanner.
 */

val supportedBoundaryTypes =
    "Long, Double, Boolean, String, StringName, Node, Node2D, RefCounted, GodotObject, Callable, " +
        "a top-level plain `enum class` of the script sources or a generated Godot enum/bitfield (as INT), " +
        "a generated engine wrapper class (InputEvent, CharacterBody2D, Texture2D, …; method parameters and returns), " +
        "List<Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>, " +
        "Map<String, Long|Double|Boolean|String|Node|Node2D|RefCounted|GodotObject>"

/**
 * One declared parameter: its name, its type, and the literal the table substitutes when the caller stops early.
 *
 * [default] is the parameter's own text, verbatim and already checked against [type] by
 * [readParameterDefault] — the table writes it back into the generated call site, so a value that needed a
 * computation to name it would have to be computed at dispatch time, which is a different promise.
 *
 * [vararg] marks the one parameter that collects every argument past the declared ones. It stays *in* the list —
 * the author wrote it, so a signature or a clash message that dropped it would describe a different declaration —
 * while [ParsedMethod.publishedArguments] is what the engine's method list gets, because that list follows
 * GDScript's shape and leaves the rest parameter out. See [ParsedMethod.varargArgument].
 */
class ParsedArgument(val name: String, val type: String, val default: String? = null, val vararg: Boolean = false)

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
    /** The `final` modifier, which only matters on an `override` — see [overridable]. */
    val final: Boolean = false,
    val owner: String = "",
    val fileName: String = "",
    val line: Int = 0,
) {
    /**
     * P1-10 — the `@Rpc` configuration, or null. A property rather than a constructor parameter so the copies this
     * file makes ([ownedBy], [carryInheritedDefaults]) carry it explicitly; an inherited entry keeps its ancestor's
     * configuration, the way GDScript's `get_rpc_config` merges the base script's.
     */
    var rpc: RpcSpec? = null

    /** P5-36 — `@ExportToolButton("text"[, "icon"])`: the Inspector button's hint string, or null. */
    var toolButton: String? = null

    /**
     * The `vararg` parameter, which [parseFunction] only ever accepts as the last one, or null.
     *
     * Kotlin itself allows a parameter *after* a `vararg`, but only when the caller names it — and a script call
     * arrives as a name plus a positional array (`ScriptInstanceExtension::callp` forwards `p_args/p_argcount`
     * unchanged, core/object/script_language_extension.h:950-958), so there is no spelling that could reach such a
     * parameter. Trailing-only is therefore a boundary fact, not a Kotlin rule, and it is the same reason
     * [readParameterDefault] only accepts a trailing run of defaults.
     */
    val varargArgument: ParsedArgument? = arguments.lastOrNull()?.takeIf { it.vararg }

    /** Whether the last declared parameter collects every argument past it. */
    val isVararg: Boolean = varargArgument != null

    /**
     * The parameters the engine's method list publishes — all of them, minus the `vararg` one.
     *
     * That is GDScript's own shape rather than a simplification: its compiler pushes `p_func->parameters` into
     * `method_info.arguments` and never the `rest_parameter`, which is stored apart
     * (modules/gdscript/gdscript_parser.h:880-882) and only reaches `method_info.flags |= METHOD_FLAG_VARARG`
     * (modules/gdscript/gdscript_compiler.cpp:2361-2376). Publishing the rest parameter as one more argument
     * would make the published width a *minimum* that reads as a maximum, which is what the flag is for.
     */
    val publishedArguments: List<ParsedArgument> = if (isVararg) arguments.dropLast(1) else arguments

    /**
     * How many parameters a caller has to supply.
     *
     * [readParameterDefault] refuses a defaulted parameter followed by a required one, so the defaulted ones are
     * always the trailing run and this is a subtraction rather than a search. The window this entry answers a call
     * over is `requiredCount..publishedArguments.size` — or `requiredCount..` with no upper end when [isVararg],
     * because a `vararg` collects zero or more and a call may therefore be arbitrarily long. It is that window two
     * same-name declarations have to keep apart — see [describeArity] and [arityWindowsDisjoint].
     */
    val requiredCount: Int = publishedArguments.size - publishedArguments.count { it.default != null }

    /**
     * The arities a clash message can point at: the window, and the width it sits in.
     *
     * `1..2 args of 2` is the whole answer a call site needs — a call with 0 arguments misses this entry, one with
     * 1 or 2 reaches it, and the two defaults are the difference between the two. A vararg entry has no width to
     * name, so it says where its window starts and that it does not end.
     */
    fun describeArity(): String = when {
        isVararg -> "$requiredCount..any args"
        requiredCount == publishedArguments.size -> "${publishedArguments.size} args"
        else -> "$requiredCount..${publishedArguments.size} args of ${publishedArguments.size}"
    }
}

/**
 * One `@Rpc(...)` as `SceneRPCInterface::_parse_rpc_config` reads it (modules/multiplayer/scene_rpc_interface.cpp:75-103):
 * `rpc_mode` (MultiplayerAPI.RPCMode: ANY_PEER=1, AUTHORITY=2), `transfer_mode` (MultiplayerPeer.TransferMode:
 * UNRELIABLE=0, UNRELIABLE_ORDERED=1, RELIABLE=2), `call_local`, `channel`. The defaults are the engine's own — the
 * ones that parser falls back to and GDScript's `@rpc` matches (modules/gdscript/gdscript_parser.cpp:5259-5261):
 * authority, reliable, call_remote, channel 0.
 */
class RpcSpec(val mode: Int = 2, val transfer: Int = 2, val callLocal: Boolean = false, val channel: Int = 0)

val rpcModes = mapOf("ANY_PEER" to 1, "AUTHORITY" to 2)
val rpcTransferModes = mapOf("UNRELIABLE" to 0, "UNRELIABLE_ORDERED" to 1, "RELIABLE" to 2)

/**
 * The arguments of one `@Rpc`, read as named `name = value` pairs and refused by name otherwise. A positional
 * argument is refused too: a misread `true` in the wrong slot would be a network contract the author did not write.
 */
fun readRpc(c: Cursor, annotation: Annotation, methodName: String): RpcSpec? {
    val tokens = c.annotationArguments(annotation)
    val anchor = if (annotation.at >= 0) c.toks[annotation.at] else c.cur()
    var mode = 2
    var transfer = 2
    var callLocal = false
    var channel = 0
    val seen = HashSet<String>()
    var index = 0
    fun refuse(message: String): RpcSpec? {
        c.failAt(anchor, "@Rpc on `$methodName`: $message")
        return null
    }
    while (index < tokens.size) {
        val name = tokens[index]
        if (name.kind != TokKind.ID || index + 1 >= tokens.size ||
            tokens[index + 1].kind != TokKind.PUNCT || tokens[index + 1].text != "="
        ) return refuse("arguments are named — `mode = RpcMode.ANY_PEER`, `callLocal = true`, " +
            "`transferMode = TransferMode.UNRELIABLE`, `channel = 1`")
        if (!seen.add(name.text)) return refuse("`${name.text}` is given twice")
        index += 2
        val value = ArrayList<Tok>()
        while (index < tokens.size && !(tokens[index].kind == TokKind.PUNCT && tokens[index].text == ",")) {
            value.add(tokens[index])
            index++
        }
        index++
        val last = value.lastOrNull()?.text
        val qualifier = if (value.size == 3 && value[1].text == ".") value[0].text else null
        when (name.text) {
            "mode" -> {
                if ((value.size != 1 && qualifier != "RpcMode") || last !in rpcModes) {
                    return refuse("`mode` is `RpcMode.ANY_PEER` or `RpcMode.AUTHORITY`")
                }
                mode = rpcModes.getValue(last!!)
            }
            "transferMode" -> {
                if ((value.size != 1 && qualifier != "TransferMode") || last !in rpcTransferModes) {
                    return refuse("`transferMode` is `TransferMode.UNRELIABLE`, `UNRELIABLE_ORDERED` or `RELIABLE`")
                }
                transfer = rpcTransferModes.getValue(last!!)
            }
            "callLocal" -> {
                if (value.size != 1 || (last != "true" && last != "false")) return refuse("`callLocal` is `true` or `false`")
                callLocal = last == "true"
            }
            "channel" -> {
                val number = if (value.size == 1 && value[0].kind == TokKind.NUM) value[0].text.toIntOrNull() else null
                if (number == null || number < 0) return refuse("`channel` is a non-negative integer literal")
                channel = number
            }
            else -> return refuse("`${name.text}` is not one of mode/callLocal/transferMode/channel")
        }
    }
    return RpcSpec(mode, transfer, callLocal, channel)
}

/**
 * Two same-name declarations are a legal overload set only when no call count reaches both.
 *
 * A vararg entry's window has no upper end, so the comparison against it is one-sided: the other entry is disjoint
 * only when its *whole* window sits below the vararg's [ParsedMethod.requiredCount]. Two vararg entries under one
 * name are never disjoint.
 */
fun arityWindowsDisjoint(left: ParsedMethod, right: ParsedMethod): Boolean = when {
    left.isVararg && right.isVararg -> false
    left.isVararg -> right.publishedArguments.size < left.requiredCount
    right.isVararg -> left.publishedArguments.size < right.requiredCount
    else -> left.requiredCount > right.publishedArguments.size ||
        right.requiredCount > left.publishedArguments.size
}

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
    setOf("Long", "Double", "Boolean", "String", "StringName", "Node", "Node2D", "RefCounted", "GodotObject",
        "NodePath", "RID", "GodotSignal", "Vector2", "Vector2i", "Vector3", "Rect2", "Color", "Vector3i", "Vector4", "Vector4i", "Rect2i", "Quaternion", "Plane", "AABB", "Transform2D", "Basis", "Transform3D", "Projection")
val MAX_SIGNAL_ARGUMENTS = 4
val supportedSignalTypes = signalArgumentTypes.joinToString("/")

/**
 * What one `vararg` parameter may collect: the Kotlin *primitive* arrays a numeric or boolean spelling arrives as
 * (`vararg xs: Long` is a `LongArray`, and a spread `*xs` only accepts that array type), plus — P5-11 objects, P5-98
 * everything else — any non-null boundary type, collected into an `Array<T>` ([varargElementSpelling]).
 *
 * Each element is read by exactly the reader a single parameter of that type uses, so N of them carry no rule one
 * does not: an object element is a borrowed wrapper for the call, a `Callable` element a borrow `siCall` expires when
 * the call ends — the vararg array is the body's local and the body runs inside the call, so every element is live
 * for as long as the body can read it (a body that keeps one past the call uses `retainFor`, as for any Callable
 * argument) — a container element a snapshot, a math or StringName element a plain value. The first element of the
 * wrong shape refuses the call by its own index. Refused: a nullable element (a NIL has no index-stable meaning in a
 * rest parameter) and the unsigned integers, whose arrays (`UIntArray`, …) are experimental Kotlin API.
 */
val varargElementTypes = mapOf(
    "Long" to "LongArray",
    "Double" to "DoubleArray",
    "Boolean" to "BooleanArray",
    "String" to "Array<String>",
    // P5-98 — the narrow numerics, each in its own primitive array.
    "Int" to "IntArray",
    "Short" to "ShortArray",
    "Byte" to "ByteArray",
    "Float" to "FloatArray",
)

/** P5-98 — the element type of a `vararg` collected into `Array<T>`, spelled so the generated table needs no import. */
fun varargElementSpelling(type: String): String = when {
    type.startsWith("List<") -> "List<${varargElementSpelling(containerElementType(type))}>"
    type.startsWith("Map<") -> "Map<String, ${varargElementSpelling(containerElementType(type))}>"
    type.removeSuffix("?") in setOf("Long", "Double", "Boolean", "String", "Int", "Short", "Byte", "Float", "UInt", "UShort", "UByte", "ULong") -> type
    isScriptEnum(type) -> scriptEnumIndex.getValue(type).qualified
    type in scriptEngineEnums -> type
    else -> qualifiedObjectType(type)
}

/** A detached value with a bounded debugger representation and no live engine-object ownership. */
fun hasDebugRestValue(type: String): Boolean =
    type in varargElementTypes || type in mathTypes || type == "StringName" || type == "NodePath"

fun hasDetachedDebugCollection(type: String, allowUnsigned: Boolean = false): Boolean =
    (type.startsWith("List<") || type.startsWith("Map<String, ")) &&
        containerElementType(type).removeSuffix("?").let { element ->
            hasDebugRestValue(element) || allowUnsigned && isUnsignedInteger(element)
        }

fun debugValueRowsReader(type: String): String? = when (type.removeSuffix("?")) {
    "List<List<ULong>>", "List<List<ULong?>>",
    "Map<String, List<ULong>>", "Map<String, List<ULong?>>" -> "readDebugUnsignedRows"
    "Map<ULong, List<ULong>>", "Map<ULong, List<ULong?>>" -> "readDebugUnsignedKeyRows"
    "List<List<Float>>", "List<List<Float?>>",
    "Map<String, List<Float>>", "Map<String, List<Float?>>" -> "readDebugFloat32Rows"
    else -> null
}

fun hasDebugFixedCollection(baseType: String, method: String, index: Int, type: String): Boolean =
    (hasDetachedDebugCollection(type.removeSuffix("?"), allowUnsigned = true) || debugValueRowsReader(type) != null) &&
        !(index < 2 && isVisualShaderCodeVirtual(baseType, method))

/** P5-98 — whether [type] may be a `vararg` element: a primitive spelling, an object type, or any other non-null boundary type. */
fun isVarargElement(type: String): Boolean =
    type in varargElementTypes || isObjectVarargElement(type) ||
        (!type.endsWith("?") && type != "Any" && type != "SceneTreeMenuContext" && type != "ScriptCodeMenuContext" && type != "EditorPathMenuContext" && type != "EditorObjectMenuContext" && type != "FontSizeCacheInfo" && type != "FontGlyphContours" && type != "ShapedTextObjectKeys" && type != "XrSystemInfo" && type != "FontSupportedFeatures" && type != "FontOpenTypeNames" && type != "FontVariationAxes" && type != "FontVariationCoordinates" && type != "FontFeatureOverrides" && type != "CameraFeedFormats" && type != "CameraFeedFormatParameters" && type != "AudioStreamParameters" && type != "AnimationNodeParameters" && type != "GltfExportProperties" &&
            type != "AnimationNodeChildren" && type != "MeshBlendShapeArrays" && type != "PrimitiveMeshArrays" && type != "ExportPresetOptions" && type != "ExportPresetOverrides" &&
            type != "List<NodePath>" &&
            !isNumericGroupMap(type) &&
            type != "EditorImportOutput" && type != "EditorWorkspaceState" && type != "EditorHighlighterFactoryResult" && type != "EditorGizmoFactoryResult" && type != "EditorIconResult" && type != "AudioPlaybackHandoff" && type != "TextureImageHandoff" && type != "EditorResourceConversionResult" && type != "PostImportSceneCopy" && type != "EditorDockLayoutDraft" && type != "EditorDockLayoutSnapshot" && type != "EditorImportSchema" && type != "EditorImportValues" && type != "MultiplayerRpcPayload" && type != "EditorDebuggerPayload" && type != "GltfObjectModelMapping" && type != "TextureVolumeImages" && type != "GltfNodeJson" && type != "GltfNodeExport" && type != "GltfImageExport" && type != "GltfTextureExport" && type != "PreviewMetadata" && type != "FileSystemMenuContext" && type !in scriptEngineEnums &&
            !isUnsignedInteger(type) && boundaryType(type) != null)

val supportedVarargTypes = "any non-null boundary type except unsigned integers, generated enum value classes, and `Any`"

/**
 * P5-11 — an object vararg element: `Node`/`Node2D`/`RefCounted`/`GodotObject`, a wrapped engine class or a script
 * class. Each element is read exactly as a single parameter of that type is (a borrow for the length of the call, the
 * same runtime class test), so N of them need no ledger a single one does not already have; the first element that
 * fails the test refuses the call by its own index.
 */
fun isObjectVarargElement(type: String): Boolean =
    type in setOf("Node", "Node2D", "RefCounted", "GodotObject") || type in wrappedClassTypes || type in scriptClassIndex

/**
 * The parameter and return types that may be declared nullable — the four object types, and only those (P1-6).
 *
 * A Kotlin `Node?` and the engine's OBJECT slot agree on what "absent" means: GDScript's `null` *is* a NIL Variant
 * handed to an object-typed slot, `Variant::can_convert_strict(NIL, OBJECT)` accepts it for a typed GDScript
 * parameter (core/variant/variant.cpp, the `OBJECT` row allows `NIL`), and the published metadata stays the same
 * OBJECT type with the same class name. So a nullable object needs no new representation, only a reader that tells
 * "the caller passed null" apart from "the caller passed something that is not this class" — the second is still
 * refused. A dead object is refused too, never quietly turned into `null`: the caller named an object, and a
 * script that receives `null` for it would act on an answer nobody gave.
 *
 * A nullable scalar, container, `Callable` or `StringName` is a different claim — the engine slot for INT, ARRAY,
 * … has no "absent" value, so publishing one honestly means a Variant-typed (NIL + `PROPERTY_USAGE_NIL_IS_VARIANT`)
 * slot and a reader with a third answer. That is refused at its own line until it is built, not narrowed.
 */
val nullableObjectTypes = setOf("Node", "Node2D", "RefCounted", "GodotObject")
val supportedNullableTypes = nullableObjectTypes.joinToString("/") { "$it?" }

/** Whether [type] is one of the nullable object spellings this table accepts. */
/**
 * P5-10 — a nullable *value* parameter or return: a scalar, `StringName`, a math struct, `NodePath`, or a scalar
 * container. NIL is Kotlin's `null`; anything else is read or written exactly as the non-null type, and the published
 * type is Variant (NIL), so a statically typed GDScript caller may pass `null`.
 */
val nullableValueBases: Set<String> by lazy {
    setOf("Long", "Double", "Boolean", "String", "StringName", "NodePath") + mathTypes.keys +
        // Matrix 2.6 — the narrow numerics (P5-30/P5-45) and their method-channel containers (P5-46) as well.
        setOf("Int", "Float", "Short", "Byte", "Any") +
        listOf("Long", "Double", "Boolean", "String", "Int", "Float", "Short", "Byte").flatMap { listOf("List<$it>", "Map<String, $it>") }
}

fun isNullableEngineEnumValue(type: String): Boolean {
    if (!type.endsWith("?")) return false
    val base = type.removeSuffix("?")
    return base in engineEnumTypes ||
        (engineEnumRowShape(base)?.cellType != "ULong" && generatedKeyDictionaryBoundary(base) != null)
}

data class TextServerEnumReturn(
    val enumType: String,
    val maxMode: String,
    val fallback: Long = 0L,
    val arguments: List<String> = listOf("RID"),
)

// Both font and shaping callbacks enter the native enum channel. Pixel limits
// for automatic subpixel positioning and unknown integers are not modes.
val textServerEnumReturns = mapOf(
    "_font_get_antialiasing" to TextServerEnumReturn("godot.api.TextServer.FontAntialiasing", "LCD"),
    "_font_get_hinting" to TextServerEnumReturn("godot.api.TextServer.Hinting", "NORMAL"),
    "_font_get_subpixel_positioning" to TextServerEnumReturn("godot.api.TextServer.SubpixelPositioning", "ONE_QUARTER"),
    "_font_get_fixed_size_scale_mode" to TextServerEnumReturn("godot.api.TextServer.FixedSizeScaleMode", "ENABLED"),
    "_shaped_text_get_direction" to TextServerEnumReturn("godot.api.TextServer.Direction", "INHERITED"),
    "_shaped_text_get_inferred_direction" to TextServerEnumReturn("godot.api.TextServer.Direction", "INHERITED", 1L),
    "_shaped_get_run_direction" to TextServerEnumReturn(
        "godot.api.TextServer.Direction", "INHERITED", 1L, listOf("RID", "Long"),
    ),
    "_shaped_text_get_orientation" to TextServerEnumReturn("godot.api.TextServer.Orientation", "VERTICAL"),
    "_shaped_text_get_dominant_direction_in_range" to TextServerEnumReturn(
        "godot.api.TextServer.Direction", "INHERITED", arguments = listOf("RID", "Long", "Long"),
    ),
)

fun isNullableValue(type: String): Boolean =
    (type.endsWith("?") && type.removeSuffix("?") in nullableValueBases) || isNullableEngineEnumValue(type)

/** The Kotlin spelling of a nullable value type in generated code (the math structs and NodePath are qualified). */
fun qualifiedValueType(type: String): String {
    val bare = type.removeSuffix("?")
    return if (bare in mathTypes || bare == "NodePath") "godot.scripting.$type" else type
}

fun isNullableObject(type: String): Boolean = type.endsWith("?") &&
    (type.removeSuffix("?") in nullableObjectTypes || type.removeSuffix("?") in wrappedClassTypes ||
        type.removeSuffix("?") in scriptClassIndex)

/**
 * P3-2c — the generated wrapper classes as method parameters and returns: `fun _gui_input(event: InputEvent)`,
 * `fun kotlin_hit(body: CharacterBody2D?)`, `fun kotlin_texture(): Texture2D?`. Every one crosses as the OBJECT
 * Variant the hand-written Node/RefCounted types already use: a parameter is a **borrowed** wrapper built after a
 * runtime class test (`ClassDB::is_parent_class` on the live object), so a wrong class or a freed object is the same
 * `INVALID_ARGUMENT` as for `Node2D`; a return is written through `Variant(Object *)`, which takes the engine's own
 * reference for a counted object. Exports of these classes are not in this set yet (their property channel needs the
 * per-class lease rules the RefCounted export has).
 */
val wrappedClassTypes: Set<String> by lazy { scriptBaseClasses - setOf("Node", "Node2D", "RefCounted") }

val wrappedEngineTypes: Map<String, EngineType> by lazy {
    wrappedClassTypes.associateWith {
        EngineType("GDEXTENSION_VARIANT_TYPE_OBJECT", null, "classArg(%i, \"$it\") { godot.api.$it() }",
            "returnGodotObject", engineDerives(it, "RefCounted") || engineDerives(it, "Node"))
    } + wrappedClassTypes.flatMap {
        // P5-9 — containers of a wrapper class, for method parameters and returns. P5-13 — exportable when the
        // element is a Node class (typed node array, `24/34:W`). P5-93 — and when it is a Resource-like class
        // (`24/17:W`), under the RefCounted ownership rule ([isReferenceElement]).
        listOf(
            "List<$it>" to EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null,
                "classListArg(%i, \"$it\") { godot.api.$it() }", "returnScriptObjectList",
                engineDerives(it, "Node") || engineDerives(it, "RefCounted")),
            "Map<String, $it>" to EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
                "classMapArg(%i, \"$it\") { godot.api.$it() }", "returnScriptObjectMap",
                engineDerives(it, "Node") || engineDerives(it, "RefCounted")),
        )
    }
}

/**
 * P3-2e — a script class used as a *type* by another script (`fun equip(item: KotlinItem)`,
 * `@Export var item: KotlinItem?`). Filled once per generator run, after every chain has resolved and before any
 * member is parsed, because a member of one file names a class declared in another.
 */
class ScriptClassRef(val name: String, val packageName: String, val baseType: String, val globalName: String?)

val scriptClassIndex = HashMap<String, ScriptClassRef>()

/** P5-41 — each script class's own file, so a child's table can name its parent script's `res://` path. */
val scriptFileByClass = HashMap<String, String>()

/**
 * A script class crosses as the OBJECT its instance is attached to. Reading one is "this object, if the script on it
 * is that class" — the instance table answers, so another class (or a plain engine object) is a refused argument;
 * the value the Kotlin side receives is the *script object itself*, the same one the engine dispatches to.
 */
fun scriptEngineType(type: String): EngineType? = scriptClassIndex[type]?.let { ref ->
    EngineType(
        "GDEXTENSION_VARIANT_TYPE_OBJECT", null,
        "scriptArg(%i) { id -> (KotlinScriptType.instanceState(id) as? ${ref.name}State)?.user }",
        "returnScript",
        ref.globalName != null && (engineDerives(ref.baseType, "RefCounted") || engineDerives(ref.baseType, "Node")),
    )
}

/** P5-9 — `List<S>` / `Map<String, S>` of a script class, for method parameters and returns. */
fun scriptContainerType(type: String): EngineType? {
    val element = when {
        type.startsWith("List<") && type.endsWith(">") -> type.removePrefix("List<").removeSuffix(">")
        type.startsWith("Map<String, ") && type.endsWith(">") -> type.removePrefix("Map<String, ").removeSuffix(">")
        else -> return null
    }
    val ref = scriptClassIndex[element] ?: return null
    val find = "{ id -> (KotlinScriptType.instanceState(id) as? ${ref.name}State)?.user }"
    // P5-94 — exportable when the element is an exportable script class ([isScriptElement]).
    val exportable = isScriptExport(element)
    return if (type.startsWith("List<")) {
        EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null, "scriptListArg(%i) $find", "returnScriptObjectList", exportable)
    } else {
        EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, "scriptMapArg(%i) $find", "returnScriptObjectMap", exportable)
    }
}

/** The boundary type for [type] — a fixed entry, a wrapped engine class (P3-2c), or a script class (P3-2e). */
fun boundaryType(type: String): EngineType? =
    engineTypes[type] ?: wrappedEngineTypes[type] ?: scriptEngineType(type) ?: scriptContainerType(type) ?:
        scriptEnumType(type) ?: engineEnumTypes[type] ?: resourceMapShape(type, forMethodBoundary = true)?.boundaryType() ?: resourceGroupShape(type)?.boundaryType() ?: generatedKeyDictionaryBoundary(type)

/**
 * P5-14 — a top-level `enum class` declared in a script source file, used as a method parameter, a return or an
 * `@Export` type. It crosses as the engine's INT, the value being the entry's **ordinal** — the same numbering a
 * GDScript `enum { A, B, C }` gets and the one `PROPERTY_HINT_ENUM` "A:0,B:1,C:2" draws in the Inspector. An
 * integer outside `0 until entries.size` is a refused argument (or a refused write), never a clamped one.
 *
 * Only the plain form is indexed: entries without constructor arguments or bodies, declared at the top level of a
 * file and not `private`. Anything else is ordinary Kotlin to this generator and therefore not a boundary type.
 */
class ScriptEnumRef(val name: String, val packageName: String, val entries: List<String>, val fileName: String) {
    val qualified: String get() = if (packageName.isEmpty()) name else "$packageName.$name"
}

val scriptEnumIndex = LinkedHashMap<String, ScriptEnumRef>()

fun scriptEnumType(type: String): EngineType? = scriptEnumIndex[type]?.let { ref ->
    EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "enumArg(%i, ${ref.qualified}.entries)", "returnEnum", true)
}

fun isScriptEnum(type: String): Boolean = type in scriptEnumIndex

@Suppress("UNCHECKED_CAST")
val scriptEngineEnums: Map<String, Triple<String, Boolean, Map<String, Long>>> by lazy {
    (project.extra["scriptEngineEnums"] as Provider<Map<String, Triple<String, Boolean, Map<String, Long>>>>).get()
}

val engineEnumTypes: Map<String, EngineType> by lazy {
    buildMap {
        for (type in scriptEngineEnums.keys) {
            put(type, EngineType("GDEXTENSION_VARIANT_TYPE_INT", null, "longArg(%i)?.let { $type(it) }", "returnLong", true))
            put("List<$type>", EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null,
                "longListArg(%i)?.map { $type(it) }", "returnLongList", true))
            put("Map<String, $type>", EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
                "longMapArg(%i)?.mapValues { $type(it.value) }", "returnLongMap", true))
            put("Map<Long, $type>", EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
                "intKeyLongMapArg(%i)?.mapValues { $type(it.value) }", "returnIntKeyLongMap", true))
            put("List<$type?>", EngineType("GDEXTENSION_VARIANT_TYPE_ARRAY", null,
                "nullableLongListArg(%i)?.map { it?.let { value -> $type(value) } }", "returnNullableLongList", true))
            put("Map<String, $type?>", EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
                "nullableLongMapArg(%i)?.mapValues { it.value?.let { value -> $type(value) } }", "returnNullableLongMap", true))
            put("Map<Long, $type?>", EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
                "intKeyNullableLongMapArg(%i)?.mapValues { it.value?.let { value -> $type(value) } }",
                "returnIntKeyNullableLongMap", true))
            for (keys in listOf(null, "String", "Long")) {
                for (nullableCells in listOf(false, true)) {
                    val shape = EngineEnumRowShape(type, nullableCells, keys)
                    put(shape.typeName(type), shape.boundaryType())
                }
            }
        }
    }
}

// The fixed export shape audit runs before the API script has supplied its descriptor table.
fun engineEnumDescriptor(type: String): Triple<String, Boolean, Map<String, Long>>? =
    if (type.startsWith("godot.api.")) scriptEngineEnums[type] else null

fun engineEnumHint(constants: Map<String, Long>): String =
    constants.entries.joinToString(",") { (name, value) -> "$name:$value" }

fun typedFontListArgumentTypes(baseType: String, methodName: String): List<String>? {
    if (baseType != "TextServerExtension") return null
    return when (methodName) {
        "_font_get_kerning_list" -> listOf("RID", "Long")
        "_font_get_size_cache_list" -> listOf("RID")
        else -> null
    }
}

fun isVisualShaderCodeVirtual(baseType: String, methodName: String): Boolean =
    methodName == "_get_code" && engineDerives(baseType, "VisualShaderNodeCustom")

fun isTextServerStructuredParser(baseType: String, methodName: String): Boolean =
    methodName == "_parse_structured_text" && engineDerives(baseType, "TextServerExtension")

/** Engine enum and narrow nullable integer values use INT Variants. */
fun methodBoundaryWriteValue(type: String?, value: String): String {
    if (type == null) return value
    unsignedGroupMap(type)?.let { return it.encode(value) }
    int32GroupMapValue(type, value)?.let { return it }
    engineEnumRowShape(type)?.let { return it.encode(value) }
    engineEnumKeyedMap(type)?.let { return it.encode(value) }
    resourceMapShape(type, forMethodBoundary = true)?.let { return "$value, \"${it.className}\", nullable = ${it.nullable}" }
    resourceGroupShape(type)?.let { return "$value, ${it.nativeShape()}" }
    return when {
        containerElementType(type) == "ULong?" -> value
        type.startsWith("List<") && nullableNarrowIntegerElement(containerElementType(type)) != null -> "$value.map { it?.toLong() }"
        type.startsWith("Map<") && nullableNarrowIntegerElement(containerElementType(type)) != null -> "$value.mapValues { it.value?.toLong() }"
        type in scriptEngineEnums -> "$value.value"
        type.startsWith("List<") && containerElementType(type) in scriptEngineEnums -> "$value.map { it.value }"
        type.startsWith("Map<") && containerElementType(type) in scriptEngineEnums -> "$value.mapValues { it.value.value }"
        type.startsWith("List<") && containerElementType(type).removeSuffix("?") in scriptEngineEnums -> "$value.map { it?.value }"
        type.startsWith("Map<") && containerElementType(type).removeSuffix("?") in scriptEngineEnums -> "$value.mapValues { it.value?.value }"
        else -> value
    }
}

/**
 * Matrix 1.12 (P5-99) — the `class_name` GDScript would publish for an enum-typed member: `Owner.Enum`, the owner being
 * the script class declared in the enum's file (its global name when it has one), as `enum Stance` inside
 * `class_name Loadout` publishes `Loadout.Stance` (gdscript_parser.cpp:4931-4932).
 */
fun enumClassName(type: String): String {
    val ref = scriptEnumIndex.getValue(type)
    val owner = scriptFileByClass.entries.firstOrNull { it.value == ref.fileName }?.key ?: return ref.name
    return "${scriptClassIndex[owner]?.globalName ?: owner}.${ref.name}"
}

/** Metadata arguments for a script or generated engine enum, with the engine's bitfield usage where applicable. */
fun enumClassArgument(type: String): String {
    val engine = scriptEngineEnums[type]
    return when {
        isNullableEngineEnumValue(type) -> ", isVariant = true"
        engine != null -> ", enumClass = \"${engine.first}\"" + if (engine.second) ", enumIsBitfield = true" else ""
        isScriptEnum(type) -> ", enumClass = \"${enumClassName(type)}\""
        else -> ""
    }
}

/** P5-30 — `Int`/`Float` (and matrix 2.6 `Short`/`Byte`): carried as the engine's INT/FLOAT, narrowed in Kotlin. */
fun narrowScalar(type: String): Boolean = type == "Float" || narrowInteger(type)

/** `Int`/`Short`/`Byte` — an engine INT checked against the type's range on the way in. */
fun narrowInteger(type: String): Boolean = type in signedNarrowTypes || isUnsignedInteger(type)

fun nullableNarrowIntegerElement(type: String): String? =
    if (type.endsWith("?")) type.dropLast(1).takeIf { it in nullableNarrowTypes } else null

/** Matrix 2.6 (P5-86) — Kotlin's unsigned integers. */
fun isUnsignedInteger(type: String): Boolean = type == "UInt" || type == "UShort" || type == "UByte" || type == "ULong"

/** The bounds a narrow integer write checks, as Kotlin source (`ULong` stops at Long.MAX: an engine INT is signed). */
fun narrowBounds(type: String): Pair<String, String> =
    if (type == "ULong") "0L" to "Long.MAX_VALUE" else "$type.MIN_VALUE.toLong()" to "$type.MAX_VALUE.toLong()"

/** Check every present value before narrowing, preserving NIL without treating a refusal as NIL. */
fun narrowNullableIntegerValues(values: String, type: String, dictionary: Boolean): String {
    val elements = if (dictionary) "source.values" else "source"
    val read = if (dictionary) "mapValues { it.value?.to$type() }" else "map { it?.to$type() }"
    val (minimum, maximum) = narrowBounds(type)
    return "$values.takeIf { source -> $elements.all { it == null || it in $minimum..$maximum } }?.$read"
}

/** The inclusive range a narrow integer type holds. */
fun narrowIntegerRange(type: String): LongRange = when (type) {
    "Short" -> Short.MIN_VALUE.toLong()..Short.MAX_VALUE.toLong()
    "Byte" -> Byte.MIN_VALUE.toLong()..Byte.MAX_VALUE.toLong()
    "UInt" -> 0L..UInt.MAX_VALUE.toLong()
    "UShort" -> 0L..UShort.MAX_VALUE.toLong()
    "UByte" -> 0L..UByte.MAX_VALUE.toLong()
    "ULong" -> 0L..Long.MAX_VALUE
    else -> Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()
}

/** A narrow integer literal: an `Int` literal whose value fits [type] (Kotlin itself refuses `val b: Byte = 300`). */
fun fitsNarrowInteger(spelled: String, type: String): Boolean =
    if (isUnsignedInteger(type)) {
        // Kotlin needs the suffix for an unsigned literal (`b: UInt = 100u`), so the table does too.
        (type == "ULong" || !spelled.endsWith("L", ignoreCase = true)) &&
            Regex("(0|[1-9][0-9_]*)[uU][lL]?").matches(spelled) &&
            spelled.replace("_", "").trimEnd('l', 'L').dropLast(1).toLongOrNull()?.let { it in narrowIntegerRange(type) } == true
    } else isIntLiteral(spelled) && spelled.replace("_", "").toLongOrNull()?.let { it in narrowIntegerRange(type) } == true

/** Kotlin's `Int` literal: an integer without the `L` suffix. */
fun isIntLiteral(spelled: String): Boolean = Regex("-?(0|[1-9][0-9_]*)").matches(spelled)

/** Kotlin's `Float` literal: a number with the `f`/`F` suffix. */
fun isFloatLiteral(spelled: String): Boolean = Regex("-?[0-9][0-9_]*(\\.[0-9_]+)?([eE][+-]?[0-9]+)?[fF]").matches(spelled)

private val enumHeader =
    Regex("""^[ \t]*(?:public\s+|internal\s+)?enum\s+class\s+([A-Za-z_][A-Za-z0-9_]*)""", RegexOption.MULTILINE)

/** One `enum class` found by [scanEnums]: its name, the text of its entry list, and where the declaration starts. */
class EnumScan(val name: String, val entryText: String, val start: Int)

/** The index just past the bracket that closes the one at [open] (`(`/`{`), or -1 when it never closes. */
fun closingBracket(text: String, open: Int): Int {
    val opener = text[open]
    val closer = if (opener == '(') ')' else '}'
    var depth = 0
    var i = open
    var inString = false
    while (i < text.length) {
        val c = text[i]
        if (c == '"' && (i == 0 || text[i - 1] != '\\')) inString = !inString
        if (!inString) {
            if (c == opener) depth++
            if (c == closer && --depth == 0) return i + 1
        }
        i++
    }
    return -1
}

/**
 * Matrix 1.12 (P5-100) — every `enum class` of a source file, with or without a constructor and member bodies:
 * `enum class Tier(val cost: Long) { BRONZE(1), SILVER(5); fun next() = … }`. The entry list is the body up to the
 * first top-level `;` (or the whole body); each entry is the identifier before its arguments or class body.
 */
fun scanEnums(clean: String): List<EnumScan> = enumHeader.findAll(clean).mapNotNull { header ->
    var at = header.range.last + 1
    while (at < clean.length && clean[at].isWhitespace()) at++
    if (at < clean.length && clean[at] == '(') {
        at = closingBracket(clean, at).takeIf { it > 0 } ?: return@mapNotNull null
        while (at < clean.length && clean[at].isWhitespace()) at++
    }
    if (at < clean.length && clean[at] == ':') {
        // A supertype list (`: Labelled`) — skip to the body.
        at = clean.indexOf('{', at).takeIf { it > 0 } ?: return@mapNotNull null
    }
    if (at >= clean.length || clean[at] != '{') return@mapNotNull null
    val end = closingBracket(clean, at).takeIf { it > 0 } ?: return@mapNotNull null
    val body = clean.substring(at + 1, end - 1)
    // The entry list ends at the first `;` outside any bracket.
    var depth = 0
    var stop = body.length
    for ((index, c) in body.withIndex()) {
        if (c == '(' || c == '{') depth++
        if (c == ')' || c == '}') depth--
        if (c == ';' && depth == 0) { stop = index; break }
    }
    EnumScan(header.groupValues[1], body.substring(0, stop), header.range.first)
}.toList()

/** The entry names of an enum's entry list: split at top-level commas, each the identifier before `(` or `{`. */
fun enumEntryNames(entryText: String): List<String> {
    val names = ArrayList<String>()
    var depth = 0
    val current = StringBuilder()
    for (c in entryText + ",") {
        if (c == '(' || c == '{') depth++
        if (c == ')' || c == '}') depth--
        if (c == ',' && depth == 0) {
            names += current.toString().trim().takeWhile { it.isLetterOrDigit() || it == '_' }
            current.clear()
        } else if (depth == 0 && c != ')' && c != '}') current.append(c)
    }
    return names.filter { it.isNotEmpty() }
}
private val topLevelClass = Regex("""^(?:public\s+|internal\s+|open\s+|abstract\s+)*class\s+([A-Za-z_][A-Za-z0-9_]*)""", RegexOption.MULTILINE)
private val enumPackage = Regex("""^package\s+([A-Za-z_][A-Za-z0-9_.]*)""", RegexOption.MULTILINE)

/** Comments out of the way, line breaks kept, so the index never reads an enum from commented-out code. */
fun stripComments(text: String): String = text
    .replace(Regex("""/\*[\s\S]*?\*/""")) { match -> match.value.replace(Regex("[^\n]"), " ") }
    .replace(Regex("""//[^\n]*"""), "")

/** Reads the plain enum classes of one source file into [scriptEnumIndex], reporting a name that collides. */
fun indexScriptEnums(text: String, fileName: String, report: GeneratorReport) {
    val clean = stripComments(text)
    val packageName = enumPackage.find(clean)?.groupValues?.get(1) ?: ""
    for (match in scanEnums(clean)) {
        val name = match.name
        val line = clean.substring(0, match.start).count { it == '\n' }
        // Matrix 1.12 (P5-100) — an enum declared directly in the file's top-level class body (one level down) is a
        // boundary type too, as C#'s nested enum and GDScript's class-scoped `enum` are: qualified `pkg.Owner.Enum`,
        // keyed by its simple name (how the class body spells it) and by `Owner.Enum` (how another file does).
        // Deeper nesting (inside a method, a companion, a nested class) is ordinary Kotlin to this generator.
        val before = clean.substring(0, match.start)
        val depth = before.count { it == '{' } - before.count { it == '}' }
        if (depth > 1) continue
        val owner = if (depth == 1) topLevelClass.findAll(before).lastOrNull()?.groupValues?.get(1) ?: continue else null
        val entries = enumEntryNames(match.entryText)
        if (entries.isEmpty() || entries.any { !Regex("[A-Za-z_][A-Za-z0-9_]*").matches(it) }) continue
        val clash = when {
            name in engineTypes || name in wrappedClassTypes || name in setOf("Node", "Node2D", "RefCounted", "GodotObject") ->
                "an engine type the boundary already knows"
            name in scriptEnumIndex -> "an enum class in `${scriptEnumIndex.getValue(name).fileName}`"
            else -> null
        }
        if (clash != null) {
            report.add(fileName, line, "enum class `$name` has the same name as $clash — the generated tables name " +
                "boundary types by their simple name, so one of the two would be unreachable")
            continue
        }
        val qualifier = if (owner == null) packageName else if (packageName.isEmpty()) owner else "$packageName.$owner"
        val ref = ScriptEnumRef(name, qualifier, entries, fileName)
        scriptEnumIndex[name] = ref
        if (owner != null) scriptEnumIndex["$owner.$name"] = ref
    }
}

/** The Kotlin spelling of a declared object type in generated code. */
fun qualifiedObjectType(type: String): String {
    val bare = type.removeSuffix("?")
    val suffix = if (type.endsWith("?")) "?" else ""
    return when {
        bare in wrappedClassTypes -> "godot.api.$type"
        bare in scriptClassIndex -> "${scriptClassIndex.getValue(bare).packageName}.$bare$suffix"
        else -> "godot.scripting.$type"
    }
}

/** Preserve the Kotlin type behind an erased engine OBJECT/ARRAY tag for editor completion. */
fun completionType(type: String): String = Regex("""(?<![.\w])[A-Za-z_][A-Za-z0-9_]*""").replace(type) { token ->
    val name = token.value
    val script = scriptClassIndex[name]
    when {
        script != null -> listOf(script.packageName, name).filter { it.isNotEmpty() }.joinToString(".")
        name in setOf("List", "Map", "Set", "MutableList", "MutableMap", "MutableSet") -> "kotlin.collections.$name"
        name in setOf("Array", "Any") -> "kotlin.$name"
        else -> name
    }
}

/** `frame.<reader>(index)`, or the reader's own `%i` placeholder for a reader that takes more than the index. */
fun readerCall(engine: EngineType, index: String): String =
    if (engine.reader.contains("%i")) engine.reader.replace("%i", index) else "${engine.reader}($index)"

/**
 * The export-metadata table, assembled exactly the way GDScript assembles its own.
 *
 * An exported property is only useful if the Inspector, the scene file and the editor's UndoRedo all see the
 * same shape a GDScript `@export` would produce — criterion ⑤ says one contract, not two. So every number here
 * is GDScript's, read out of the parser that builds it rather than guessed from what looks plausible:
 *  * a `Resource`-typed export gets `PROPERTY_HINT_RESOURCE_TYPE` (17) with the class as `hint_string`, a `Node`
 *    gets `PROPERTY_HINT_NODE_TYPE` (34), and any *other* class is an error —
 *    [modules/gdscript/gdscript_parser.cpp:4796-4835](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_parser.cpp#L4796)
 *    ("Export type can only be built-in, a resource, a node, or an enum"), which is why `GodotObject` stays
 *    un-exportable here instead of inventing a hint (every *builtin* type is accepted, `Callable` and `Signal`
 *    included — P5-92);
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

/**
 * P2-1 — the math structs a default may name with their constructor: how many components it takes (a range, for
 * `Color`'s optional alpha) and whether each is an integer literal (`Vector2i`) or a decimal one (every real_t and
 * Color channel is a Kotlin `Double`, and Kotlin does not widen `1` to `1.0`). The emitted text is fully qualified,
 * because the generated table imports nothing from `godot.scripting`.
 */
class MathLiteral(val minArgs: Int, val maxArgs: Int, val integer: Boolean)

val mathTypes = mapOf(
    "Vector2" to MathLiteral(2, 2, false),
    "Vector2i" to MathLiteral(2, 2, true),
    "Vector3" to MathLiteral(3, 3, false),
    "Rect2" to MathLiteral(4, 4, false),
    "Color" to MathLiteral(3, 4, false),
    "Vector3i" to MathLiteral(3, 3, true),
    "Vector4" to MathLiteral(4, 4, false),
    "Vector4i" to MathLiteral(4, 4, true),
    "Rect2i" to MathLiteral(4, 4, true),
    "Quaternion" to MathLiteral(4, 4, false),
    "Plane" to MathLiteral(4, 4, false),
    "AABB" to MathLiteral(6, 6, false),
    "Transform2D" to MathLiteral(6, 6, false),
    "Basis" to MathLiteral(9, 9, false),
    "Transform3D" to MathLiteral(12, 12, false),
    "Projection" to MathLiteral(16, 16, false),
)
val objectExportTypes = setOf("Node", "Node2D", "RefCounted")

/**
 * P3-2d — the wrapper classes an `@Export` may be typed as: a Resource-like class (derives from RefCounted — the
 * Inspector's resource picker filtered to that class, e.g. `Texture2D?`, `PackedScene?`, `LabelSettings?`) or a
 * Node class (the node picker filtered to it, e.g. `CharacterBody2D?`). An Object that is neither has no Inspector
 * widget, which is why GDScript's parser refuses it too.
 */
val exportableWrapped: Set<String> by lazy {
    wrappedClassTypes.filter { engineDerives(it, "RefCounted") || engineDerives(it, "Node") }.toSet()
}

/** A scalar object export: one of the three hand-written types or an exportable wrapper class. */
fun isObjectExport(type: String): Boolean =
    type in objectExportTypes || (type !in engineTypes && type in exportableWrapped) || isScriptExport(type)

/**
 * P3-2e — a script class an `@Export` may be typed as: a `@GlobalClass` (the Inspector and GDScript filter by the
 * global name, as GDScript needs `class_name` for the same export) whose engine base is Resource-like or a Node.
 */
fun isScriptExport(type: String): Boolean = type !in engineTypes && scriptEngineType(type)?.exportable == true

/** The engine class an object export's script or wrapper type ultimately is. */
fun exportEngineBase(type: String): String = scriptClassIndex[type]?.baseType ?: type

/** Whether an object export is filtered by the node picker rather than the resource picker. */
fun isNodeExport(type: String): Boolean =
    type == "Node" || type == "Node2D" || (type in exportableWrapped && engineDerives(type, "Node")) ||
        (isScriptExport(type) && engineDerives(exportEngineBase(type), "Node"))

/**
 * P5-13 — a Node-derived wrapper class as the element of a container export (`List<CharacterBody2D>`). Checked
 * against the fixed tables first, so the configuration-time drift check never reaches the lazily read wrapper list.
 */
fun isNodeWrapperElement(type: String): Boolean =
    type !in engineTypes && type !in objectExportTypes && type in exportableWrapped && engineDerives(type, "Node")

/**
 * P5-93 — a container element whose objects carry a reference the property owns: `RefCounted` itself or a
 * Resource-like wrapper class (`Texture2D`, `LabelSettings`, …). The same ownership rule (owning containers, a lease per
 * element, the source rewrite of mutable factories) covers all of them, because a lease is per object, not per class.
 * Checked against the fixed tables first, so the configuration-time drift check never reaches the lazily read wrapper list.
 */
fun isReferenceElement(type: String): Boolean {
    val bare = type.removePrefix("godot.api.").removePrefix("godot.scripting.")
    return bare == "RefCounted" || isResourceWrapperElement(bare) ||
        (isScriptElement(bare) && engineDerives(exportEngineBase(bare), "RefCounted"))
}

/**
 * P5-94 — an exportable script class (a `@GlobalClass` on a Resource-like or Node base) as a container element:
 * `List<KotlinItem>`. Its `hint_string` names the global class (the Inspector picker filters by it, as for the scalar
 * export), while the typed array and the per-element class test use the engine base ([exportElementClass]); the write
 * then checks every element's *script* is this class.
 */
fun isScriptElement(type: String): Boolean = type !in engineTypes && type in scriptClassIndex && isScriptExport(type)

/** The class a container element is typed and class-checked by: the engine base for a script element, else itself. */
fun exportElementClass(type: String): String = if (isScriptElement(type)) exportEngineBase(type) else type

/** P5-93 — a Resource-like wrapper class as a container element (`List<Texture2D>`), i.e. a reference element that is not `RefCounted`. */
fun isResourceWrapperElement(type: String): Boolean =
    type !in engineTypes && type !in objectExportTypes && type in exportableWrapped && engineDerives(type, "RefCounted")

/** A container export element that crosses as an object id. */
fun isObjectElement(type: String): Boolean =
    type in objectExportTypes || isNodeWrapperElement(type) || isResourceWrapperElement(type) || isScriptElement(type)

/** The element's `Variant::Type` *number*, which is what goes into a `hint_string`. */
fun elementBuiltinNumber(type: String): Long = when (type) {
    "Boolean" -> 1L
    "Long", "Int", "Short", "Byte", "UInt", "UShort", "UByte", "ULong" -> 2L
    "Double", "Float" -> 3L
    "String" -> 4L
    "StringName" -> 21L
    // Matrix 1.4 — math elements of an exported list.
    "Vector2" -> 5L
    "Vector3" -> 9L
    "Color" -> 20L
    "Vector2i" -> 6L
    "Rect2" -> 7L
    "Rect2i" -> 8L
    "Vector3i" -> 10L
    "Transform2D" -> 11L
    "Vector4" -> 12L
    "Vector4i" -> 13L
    "Plane" -> 14L
    "Quaternion" -> 15L
    "AABB" -> 16L
    "Basis" -> 17L
    "Transform3D" -> 18L
    "Projection" -> 19L
    // P5-96 — Callable/Signal elements of an exported container.
    "Callable" -> 25L
    "GodotSignal" -> 26L
    else -> if (isObjectElement(type)) 24L else 0L
}

/** The same number as the cinterop enum constant, which is what the generated Kotlin should read as. */
fun elementBuiltinConstant(type: String): String = when (type) {
    "Boolean" -> "GDEXTENSION_VARIANT_TYPE_BOOL"
    "Long", "Int", "Short", "Byte", "UInt", "UShort", "UByte", "ULong" -> "GDEXTENSION_VARIANT_TYPE_INT"
    "Double", "Float" -> "GDEXTENSION_VARIANT_TYPE_FLOAT"
    "String" -> "GDEXTENSION_VARIANT_TYPE_STRING"
    "StringName" -> "GDEXTENSION_VARIANT_TYPE_STRING_NAME"
    "Vector2" -> "GDEXTENSION_VARIANT_TYPE_VECTOR2"
    "Vector3" -> "GDEXTENSION_VARIANT_TYPE_VECTOR3"
    "Color" -> "GDEXTENSION_VARIANT_TYPE_COLOR"
    "Vector2i" -> "GDEXTENSION_VARIANT_TYPE_VECTOR2I"
    "Rect2" -> "GDEXTENSION_VARIANT_TYPE_RECT2"
    "Rect2i" -> "GDEXTENSION_VARIANT_TYPE_RECT2I"
    "Vector3i" -> "GDEXTENSION_VARIANT_TYPE_VECTOR3I"
    "Transform2D" -> "GDEXTENSION_VARIANT_TYPE_TRANSFORM2D"
    "Vector4" -> "GDEXTENSION_VARIANT_TYPE_VECTOR4"
    "Vector4i" -> "GDEXTENSION_VARIANT_TYPE_VECTOR4I"
    "Plane" -> "GDEXTENSION_VARIANT_TYPE_PLANE"
    "Quaternion" -> "GDEXTENSION_VARIANT_TYPE_QUATERNION"
    "AABB" -> "GDEXTENSION_VARIANT_TYPE_AABB"
    "Basis" -> "GDEXTENSION_VARIANT_TYPE_BASIS"
    "Transform3D" -> "GDEXTENSION_VARIANT_TYPE_TRANSFORM3D"
    "Projection" -> "GDEXTENSION_VARIANT_TYPE_PROJECTION"
    "Callable" -> "GDEXTENSION_VARIANT_TYPE_CALLABLE"
    "GodotSignal" -> "GDEXTENSION_VARIANT_TYPE_SIGNAL"
    else -> if (engineEnumDescriptor(type) != null) "GDEXTENSION_VARIANT_TYPE_INT" else "GDEXTENSION_VARIANT_TYPE_OBJECT"
}

/** A node element is filtered by `PROPERTY_HINT_NODE_TYPE`, a resource element by `…_RESOURCE_TYPE`. */
fun elementHintNumber(type: String): Long = if (isNodeElement(type)) 34L else 17L

fun elementHintConstant(type: String): String =
    if (isNodeElement(type)) "PROPERTY_HINT_NODE_TYPE" else "PROPERTY_HINT_RESOURCE_TYPE"

/** A container element filtered by the node picker: Node, Node2D, a Node wrapper class or a Node-based script class. */
fun isNodeElement(type: String): Boolean =
    type == "Node" || type == "Node2D" || isNodeWrapperElement(type) || (isScriptElement(type) && isNodeExport(type))

/** The element type out of `List<X>` or `Map<String, X>` — the last angle-bracket argument, whitespace-free. */
fun containerElementType(type: String): String =
    if (type.startsWith("Map<")) type.substringAfterLast(",").trim().removeSuffix(">")
    else type.substringAfter("<").substringBeforeLast(">")

/** Generated enums use raw INT values, including values introduced by a newer engine. */
data class EngineEnumKeyedMap(val keyType: String, val elementType: String) {
    val nullable: Boolean get() = elementType.endsWith("?")
    private val element: String get() = elementType.removeSuffix("?")

    val primitiveKey: Boolean get() = keyType == "Long" || integerWidth(keyType) != null
    val keyWidth: String? get() = integerWidth(keyType)
    val cellWidth: String? get() = integerWidth(element)

    fun encode(value: String): String {
        val cell = when {
            element == "Long" -> "it.value"
            primitiveKey -> if (nullable) "it.value?.toLong()" else "it.value.toLong()"
            nullable -> "it.value?.value"
            else -> "it.value.value"
        }
        val key = if (primitiveKey) "it.key.toLong()" else "it.key.value"
        return "$value.entries.associate { $key to $cell }"
    }

    fun decode(value: String, methodArgument: Boolean = false): String {
        val access = if (methodArgument) "?." else "."
        val raw = if (!nullable && !methodArgument) "(it.value ?: return false)" else "it.value"
        val cell = when {
            element == "Long" -> raw
            primitiveKey -> if (nullable) "$raw?.to$element()" else "$raw.to$element()"
            nullable -> "$raw?.let { rawValue -> $element(rawValue) }"
            else -> "$element($raw)"
        }
        if (!primitiveKey) return "$value${access}entries${access}associate { $keyType(it.key) to $cell }"
        val keyGuard = integerRangeGuard("it.key", keyType)
        val cellGuard = integerRangeGuard("n", element)?.let { guard ->
            if (nullable) "it.value.let { n -> n == null || $guard }"
            else if (methodArgument) "it.value.let { n -> $guard }"
            else "it.value.let { n -> n != null && $guard }"
        }
        val guards = listOfNotNull(keyGuard, cellGuard).joinToString(" && ")
        val checked = if (guards.isEmpty()) value
            else "$value${access}takeIf { entries -> entries.all { $guards } }"
        val nullableRead = methodArgument || guards.isNotEmpty()
        val op = if (nullableRead) "?." else "."
        val decoded = "$checked${op}entries${op}associate { it.key.to$keyType() to $cell }"
        return if (!methodArgument && nullableRead) "($decoded ?: return false)" else decoded
    }

    private fun integerRangeGuard(value: String, type: String): String? {
        if (exactRowKeyWidth(type) == null) return null
        val (minimum, maximum) = narrowBounds(type)
        return "$value in $minimum..$maximum"
    }

    fun boundaryType(): EngineType {
        val codec = engineTypes.getValue("Map<Long, ${if (nullable) "Long?" else "Long"}>")
        return EngineType(codec.variantEnum, null, decode("${codec.reader}(%i)", methodArgument = true), codec.writer, true)
    }
}

fun integerWidth(type: String): String? = if (type == "ULong") "UInt64" else exactRowKeyWidth(type)

fun engineEnumKeyedMap(type: String): EngineEnumKeyedMap? {
    if (!type.startsWith("Map<") || !type.endsWith(">")) return null
    val element = containerElementType(type)
    val bare = element.removeSuffix("?")
    val key = type.substringAfter('<').substringBefore(',')
    if (key == "Long") {
        if (element.endsWith("?") || integerWidth(bare) == null) return null
    } else if (integerWidth(key) != null) {
        if (bare != "Long" && integerWidth(bare) == null) return null
    } else if (engineEnumDescriptor(key) == null || (bare != "Long" && engineEnumDescriptor(bare) == null)) return null
    return EngineEnumKeyedMap(key, element).takeIf { "Map<$key, $element>" == type }
}

fun generatedKeyDictionaryBoundary(type: String): EngineType? =
    engineEnumKeyedMap(type)?.boundaryType() ?: engineEnumRowShape(type)
        ?.takeIf { it.usesInt64KeyCodec || it.narrowArrayCells || it.cellType == "Float" || it.cellType == "ULong" }?.boundaryType()

fun hasIntegerDictionaryKeys(type: String): Boolean =
    type.startsWith("Map<Long, ") || unsignedGroupMap(type)?.outerKey == "ULong" ||
        engineEnumKeyedMap(type) != null || engineEnumRowShape(type)?.usesInt64KeyCodec == true

fun isNullableIntegerDictionary(type: String): Boolean {
    if (!hasIntegerDictionaryKeys(type) && !type.startsWith("Map<String, ")) return false
    val element = containerElementType(type)
    return element == "Long?" || nullableNarrowIntegerElement(element) != null ||
        (element.endsWith("?") && engineEnumDescriptor(element.removeSuffix("?")) != null)
}

fun isNullableIntegerList(type: String): Boolean {
    if (!type.startsWith("List<")) return false
    val element = containerElementType(type)
    return element == "Long?" || nullableNarrowIntegerElement(element) != null ||
        (element.endsWith("?") && engineEnumDescriptor(element.removeSuffix("?")) != null)
}

fun exactRowKeyWidth(type: String?): String? = when (type) {
    "Byte" -> "Int8"
    "UByte" -> "UInt8"
    "Int" -> "Int32"
    "UInt" -> "UInt32"
    "Short" -> "Int16"
    "UShort" -> "UInt16"
    else -> null
}

/** Integral key, enum and Float32 shapes reuse the detached Variant row codecs. */
data class EngineEnumRowShape(val cellType: String, val nullableCells: Boolean, val keyType: String?) {
    val narrowKey: Boolean get() = exactRowKeyWidth(keyType) != null
    val unsignedKey: Boolean get() = keyType == "ULong"
    val generatedKey: Boolean get() = keyType != null && keyType != "String" && keyType != "Long" && !narrowKey && !unsignedKey
    val usesInt64KeyCodec: Boolean get() = generatedKey || narrowKey || unsignedKey
    val narrowArrayCells: Boolean get() = keyType == null && cellType in narrowArrayCellTypes
    val validatesDecodedRows: Boolean get() = narrowKey || narrowArrayCells || cellType == "Float"

    fun withInspectorKeyWidth(hint: String): String =
        if (unsignedKey) "uint64_keys:$hint" else exactRowKeyWidth(keyType)?.let { "${it.lowercase()}_keys:$hint" } ?: hint

    fun typeName(cell: String, key: String? = keyType): String {
        val row = "List<$cell${if (nullableCells) "?" else ""}>"
        return if (key == null) "List<$row>" else "Map<$key, $row>"
    }

    private val cellCodec: String get() = if (narrowArrayCells) "Long" else when (cellType) {
        "Float" -> "Double"
        "Boolean", "String", "Double", "Int", "UInt", "Short", "UShort", "Byte", "UByte" -> cellType
        else -> "Long"
    }
    val codec: EngineType get() = engineTypes.getValue(typeName(cellCodec, if (usesInt64KeyCodec) "Long" else keyType))
    val valueClass: String get() = requireNotNull(codec.propValueClass)

    val inspectorHint: String
        get() {
            if (cellType == "Boolean") return withInspectorKeyWidth(requireNotNull(valueRowsInspectorKind(typeName("Boolean", "Long"))))
            val prefix = if (nullableCells) "nullable" else "nonnull"
            val kind = when (keyType) {
                null -> "rows"
                "String" -> "string_row_map"
                else -> "key_row_map"
            }
            return withInspectorKeyWidth("${prefix}_int64_$kind")
        }

    fun boundaryType(): EngineType =
        EngineType(codec.variantEnum, null, decode("${codec.reader}(%i)", safe = true), codec.writer, true)

    fun encode(value: String): String {
        val cell = when {
            cellType == cellCodec -> null
            cellType == "Float" -> if (nullableCells) "it?.toDouble()" else "it.toDouble()"
            // C# ulong rows use the signed Variant INT slot as two's complement bits.
            narrowArrayCells || cellType == "ULong" -> if (nullableCells) "it?.toLong()" else "it.toLong()"
            nullableCells -> "it?.value"
            else -> "it.value"
        }
        val key = if (narrowKey || unsignedKey) "entry.key.toLong()" else "entry.key.value"
        return transform(value, cell, key, safe = false)
    }

    fun decode(value: String, safe: Boolean = false): String {
        if (narrowArrayCells) {
            val (minimum, maximum) = narrowBounds(cellType)
            val check = (if (nullableCells) "it == null || " else "") + "it in $minimum..$maximum"
            val convert = if (nullableCells) "it?.to$cellType()" else "it.to$cellType()"
            val access = if (safe) "?." else "."
            return "$value${access}takeIf { rows -> rows.all { row -> row.all { $check } } }" +
                "?.map { row -> row.map { $convert } }"
        }
        if (cellType == "Float") {
            val access = if (safe) "?." else "."
            val helper = "narrow${if (nullableCells) "Nullable" else ""}Float${if (keyType == null) "Rows" else "RowMap"}"
            val narrowed = "$value${access}let(::$helper)"
            val width = exactRowKeyWidth(keyType)
            return when {
                width != null -> "$narrowed?.let(::narrow${width}RowKeys)"
                unsignedKey -> "$narrowed?.entries?.associate { (key, row) -> key.toULong() to row }"
                generatedKey -> "$narrowed?.entries?.associate { (key, row) -> $keyType(key) to row }"
                else -> narrowed
            }
        }
        val cell = when {
            cellType == cellCodec -> null
            cellType == "ULong" -> if (nullableCells) "it?.toULong()" else "it.toULong()"
            nullableCells -> "it?.let { raw -> $cellType(raw) }"
            else -> "$cellType(it)"
        }
        val width = exactRowKeyWidth(keyType)
        if (width != null) {
            val access = if (safe) "?." else "."
            val keys = "$value${access}let(::narrow${width}RowKeys)"
            return if (cell == null) keys else "$keys?.mapValues { (_, row) -> row.map { $cell } }"
        }
        val key = if (unsignedKey) "entry.key.toULong()" else "$keyType(entry.key)"
        return transform(value, cell, key, safe)
    }

    private fun transform(value: String, cell: String?, key: String, safe: Boolean): String {
        val access = if (safe) "?." else "."
        if (usesInt64KeyCodec) {
            val row = if (cell == null) "entry.value" else "entry.value.map { $cell }"
            return "$value${access}entries${access}associate { entry -> $key to $row }"
        }
        return if (keyType == null) "$value${access}map { row -> row.map { $cell } }"
        else "$value${access}mapValues { (_, row) -> row.map { $cell } }"
    }
}

val narrowArrayCellTypes = setOf("Byte", "UByte", "Short", "UShort", "UInt")

fun engineEnumRowShape(type: String): EngineEnumRowShape? {
    val key = when {
        type.startsWith("List<") -> null
        type.startsWith("Map<") -> type.substringAfter('<').substringBefore(',')
        else -> return null
    }
    val unsignedKey = key == "ULong"
    val narrowKey = exactRowKeyWidth(key) != null
    val generatedKey = key != null && key != "Long" && key != "String" && !narrowKey && !unsignedKey
    if (generatedKey && engineEnumDescriptor(requireNotNull(key)) == null) return null
    val row = containerElementType(type)
    if (!row.startsWith("List<") || !row.endsWith(">")) return null
    val cell = containerElementType(row)
    val cellType = cell.removeSuffix("?")
    if (cellType == "ULong") {
        val shape = EngineEnumRowShape(cellType, nullableCells = cell.endsWith("?"), keyType = key)
        return shape.takeIf { it.typeName(cellType) == type }
    }
    if (cellType != "Float" && !(key == null && cellType in narrowArrayCellTypes) && !((generatedKey || narrowKey || unsignedKey) &&
            cellType in setOf("Long", "Boolean", "String", "Double", "Int", "UInt", "Short", "UShort", "Byte", "UByte")) &&
        engineEnumDescriptor(cellType) == null) return null
    val shape = EngineEnumRowShape(cellType, cell.endsWith("?"), key)
    return shape.takeIf { it.typeName(cellType) == type }
}

fun isValueRowMap(type: String): Boolean = when (type) {
    "Map<String, List<Short>>", "Map<String, List<Short?>>",
    "Map<Long, List<Short>>", "Map<Long, List<Short?>>",
    "Map<String, List<UShort>>", "Map<String, List<UShort?>>",
    "Map<Long, List<UShort>>", "Map<Long, List<UShort?>>",
    "Map<String, List<Byte>>", "Map<String, List<Byte?>>",
    "Map<Long, List<Byte>>", "Map<Long, List<Byte?>>",
    "Map<String, List<UByte>>", "Map<String, List<UByte?>>",
    "Map<Long, List<UByte>>", "Map<Long, List<UByte?>>",
    "Map<String, List<UInt>>", "Map<String, List<UInt?>>",
    "Map<Long, List<UInt>>", "Map<Long, List<UInt?>>",
    "Map<String, List<Int>>", "Map<String, List<Int?>>",
    "Map<Long, List<Int>>", "Map<Long, List<Int?>>",
    "Map<String, List<Double>>", "Map<String, List<Double?>>",
    "Map<Long, List<Double>>", "Map<Long, List<Double?>>",
    "Map<String, List<String>>", "Map<String, List<String?>>",
    "Map<Long, List<String>>", "Map<Long, List<String?>>",
    "Map<String, List<Boolean>>", "Map<String, List<Boolean?>>",
    "Map<Long, List<Boolean>>", "Map<Long, List<Boolean?>>" -> true
    else -> false
}

fun valueRowsInspectorKind(type: String): String? = when (type) {
    "List<List<Float>>" -> "nonnull_float_rows"
    "List<List<Float?>>" -> "nullable_float_rows"
    "Map<String, List<Float>>" -> "nonnull_float_string_row_map"
    "Map<String, List<Float?>>" -> "nullable_float_string_row_map"
    "Map<Long, List<Float>>" -> "nonnull_float_key_row_map"
    "Map<Long, List<Float?>>" -> "nullable_float_key_row_map"
    "List<List<Int>>" -> "nonnull_int32_rows"
    "List<List<Int?>>" -> "nullable_int32_rows"
    "List<List<Double>>" -> "nonnull_double_rows"
    "List<List<Double?>>" -> "nullable_double_rows"
    "List<List<Boolean?>>" -> "nullable_boolean_rows"
    "List<List<String?>>" -> "nullable_string_rows"
    "List<List<Boolean>>" -> "nonnull_boolean_rows"
    "List<List<String>>" -> "packed_string_rows"
    "Map<String, List<Short>>" -> "nonnull_int16_string_row_map"
    "Map<String, List<Short?>>" -> "nullable_int16_string_row_map"
    "Map<Long, List<Short>>" -> "nonnull_int16_key_row_map"
    "Map<Long, List<Short?>>" -> "nullable_int16_key_row_map"
    "Map<String, List<UShort>>" -> "nonnull_uint16_string_row_map"
    "Map<String, List<UShort?>>" -> "nullable_uint16_string_row_map"
    "Map<Long, List<UShort>>" -> "nonnull_uint16_key_row_map"
    "Map<Long, List<UShort?>>" -> "nullable_uint16_key_row_map"
    "Map<String, List<Byte>>" -> "nonnull_int8_string_row_map"
    "Map<String, List<Byte?>>" -> "nullable_int8_string_row_map"
    "Map<Long, List<Byte>>" -> "nonnull_int8_key_row_map"
    "Map<Long, List<Byte?>>" -> "nullable_int8_key_row_map"
    "Map<String, List<UByte>>" -> "nonnull_uint8_string_row_map"
    "Map<String, List<UByte?>>" -> "nullable_uint8_string_row_map"
    "Map<Long, List<UByte>>" -> "nonnull_uint8_key_row_map"
    "Map<Long, List<UByte?>>" -> "nullable_uint8_key_row_map"
    "Map<String, List<UInt>>" -> "nonnull_uint32_string_row_map"
    "Map<String, List<UInt?>>" -> "nullable_uint32_string_row_map"
    "Map<Long, List<UInt>>" -> "nonnull_uint32_key_row_map"
    "Map<Long, List<UInt?>>" -> "nullable_uint32_key_row_map"
    "Map<String, List<Int>>" -> "nonnull_int32_string_row_map"
    "Map<String, List<Int?>>" -> "nullable_int32_string_row_map"
    "Map<Long, List<Int>>" -> "nonnull_int32_key_row_map"
    "Map<Long, List<Int?>>" -> "nullable_int32_key_row_map"
    "Map<String, List<Double>>" -> "nonnull_double_string_row_map"
    "Map<String, List<Double?>>" -> "nullable_double_string_row_map"
    "Map<Long, List<Double>>" -> "nonnull_double_key_row_map"
    "Map<Long, List<Double?>>" -> "nullable_double_key_row_map"
    "Map<String, List<String>>" -> "nonnull_string_string_row_map"
    "Map<String, List<String?>>" -> "nullable_string_string_row_map"
    "Map<Long, List<String>>" -> "nonnull_string_key_row_map"
    "Map<Long, List<String?>>" -> "nullable_string_key_row_map"
    "Map<String, List<Boolean?>>" -> "nullable_boolean_string_row_map"
    "Map<String, List<Boolean>>" -> "nonnull_boolean_string_row_map"
    "Map<Long, List<Boolean?>>" -> "nullable_boolean_key_row_map"
    "Map<Long, List<Boolean>>" -> "nonnull_boolean_key_row_map"
    else -> engineEnumRowShape(type)?.takeIf { it.narrowArrayCells }?.let { shape ->
        val width = requireNotNull(exactRowKeyWidth(shape.cellType)).lowercase()
        "${if (shape.nullableCells) "nullable" else "nonnull"}_${width}_rows"
    } ?: engineEnumRowShape(type)?.takeIf {
        it.usesInt64KeyCodec && (it.cellType in setOf("String", "Double", "Float", "Int", "UInt", "Short", "UShort", "Byte", "UByte") ||
            ((it.narrowKey || it.unsignedKey) && it.cellType == "Boolean"))
    }?.let { shape ->
        valueRowsInspectorKind(shape.typeName(shape.cellType, "Long"))?.let(shape::withInspectorKeyWidth)
    }
}

fun isInt32Rows(type: String): Boolean = type == "List<List<Int>>" || type == "List<List<Int?>>"

fun isDoubleRows(type: String): Boolean = type == "List<List<Double>>" || type == "List<List<Double?>>"

/** Preserve every unsigned bit through the existing signed INT dictionary wire format. */
class UnsignedGroupMap(val outerKey: String, val innerKey: String, val cellType: String, val nullable: Boolean) {
    companion object {
        val byType = buildMap {
            for (outer in listOf("String", "StringName", "Long", "ULong")) {
                for (inner in listOf("Long", "ULong")) {
                    for (cell in listOf("Long", "ULong")) {
                        if (outer in setOf("String", "Long") && inner == "Long" && cell == "Long") continue
                        for (nullable in listOf(false, true)) {
                            val suffix = if (nullable) "?" else ""
                            put("Map<$outer, Map<$inner, $cell$suffix>>", UnsignedGroupMap(outer, inner, cell, nullable))
                        }
                    }
                }
            }
        }
    }

    private val wireShape = when (outerKey) {
        "String" -> ""
        "StringName" -> "NameKey"
        else -> "IntKey"
    } +
        (if (nullable) "NestedNullableInt64Map" else "NestedInt64Map")
    val valueClass: String get() = "${wireShape}Value"

    fun boundaryType(): EngineType = EngineType(
        "GDEXTENSION_VARIANT_TYPE_DICTIONARY", valueClass,
        transform("${wireShape.replaceFirstChar { it.lowercase() }}Arg(%i)", "toULong", safe = true),
        "return$wireShape", true,
    )

    fun encode(value: String): String = transform(value, "toLong")

    fun decode(value: String): String = transform(value, "toULong")

    private fun transform(value: String, conversion: String, safe: Boolean = false): String {
        if (outerKey != "ULong" && innerKey == "Long" && cellType == "Long") return value
        val access = if (safe) "?." else "."
        val cellAccess = if (nullable) "?." else "."
        val key = if (innerKey == "ULong") "key.$conversion()" else "key"
        val cell = if (cellType == "ULong") "cell$cellAccess$conversion()" else "cell"
        val inner = if (innerKey == "Long" && cellType == "Long") "group"
            else "group.entries.associate { (key, cell) -> $key to $cell }"
        return if (outerKey == "ULong")
            "$value${access}entries${access}associate { (outer, group) -> outer.$conversion() to $inner }"
        else
            "$value${access}mapValues { (_, group) -> $inner }"
    }
}

fun unsignedGroupMap(type: String): UnsignedGroupMap? = UnsignedGroupMap.byType[type]

fun isNamedDoubleGroupMap(type: String): Boolean =
    type == "Map<StringName, Map<Long, Double>>" || type == "Map<StringName, Map<Long, Double?>>"

fun int32GroupMapValue(type: String, value: String): String? = when (type) {
    "Map<Long, Map<Long, Int>>" -> "$value.mapValues { (_, group) -> group.mapValues { it.value.toLong() } }"
    "Map<Long, Map<Long, Int?>>" -> "$value.mapValues { (_, group) -> group.mapValues { it.value?.toLong() } }"
    else -> null
}

fun isInt32GroupMap(type: String): Boolean =
    type == "Map<Long, Map<Long, Int>>" || type == "Map<Long, Map<Long, Int?>>"

fun isNumericGroupMap(type: String): Boolean = when (type) {
    "Map<String, Map<Long, Long?>>", "Map<String, Map<Long, Long>>",
    "Map<Long, Map<Long, Long?>>", "Map<Long, Map<Long, Long>>",
    "Map<String, Map<Long, Double>>", "Map<String, Map<Long, Double?>>",
    "Map<Long, Map<Long, Double>>", "Map<Long, Map<Long, Double?>>" -> true
    else -> unsignedGroupMap(type) != null || isNamedDoubleGroupMap(type) || isInt32GroupMap(type)
}

fun exactInt64InspectorHint(type: String): String? = when (type) {
    "Map<Long, Map<Long, Int>>" -> "group_long_long_int32_nonnull"
    "Map<Long, Map<Long, Int?>>" -> "group_long_long_int32_nullable"
    "Map<StringName, Map<Long, Double>>" -> "group_stringname_long_double_nonnull"
    "Map<StringName, Map<Long, Double?>>" -> "group_stringname_long_double_nullable"
    "Map<String, Map<Long, Double>>" -> "group_string_long_double_nonnull"
    "Map<String, Map<Long, Double?>>" -> "group_string_long_double_nullable"
    "Map<Long, Map<Long, Double>>" -> "group_long_long_double_nonnull"
    "Map<Long, Map<Long, Double?>>" -> "group_long_long_double_nullable"
    "Map<String, Map<ULong, ULong>>" -> "nonnull_ulong_group_map"
    "Map<String, Map<ULong, ULong?>>" -> "nullable_ulong_group_map"
    "Map<Long, Map<ULong, ULong>>" -> "nonnull_ulong_signed_key_group_map"
    "Map<Long, Map<ULong, ULong?>>" -> "nullable_ulong_signed_key_group_map"
    "Map<ULong, Map<ULong, ULong>>" -> "nonnull_ulong_key_group_map"
    "Map<ULong, Map<ULong, ULong?>>" -> "nullable_ulong_key_group_map"
    "Map<String, Map<Long, Long>>" -> "nonnull_int64_group_map"
    "Map<Long, Map<Long, Long?>>" -> "nullable_int64_key_group_map"
    "Map<Long, Map<Long, Long>>" -> "nonnull_int64_key_group_map"
    "Map<String, Map<Long, Long?>>" -> "nullable_int64_group_map"
    "List<ULong?>" -> "nullable_ulong_list"
    "Map<String, ULong?>" -> "nullable_ulong_string_map"
    "Map<Long, ULong?>" -> "nullable_ulong_key_map"
    "List<List<ULong>>" -> "nonnull_ulong_rows"
    "Map<String, List<ULong>>" -> "nonnull_ulong_string_row_map"
    "Map<Long, List<ULong>>" -> "nonnull_ulong_signed_key_row_map"
    "Map<ULong, List<ULong>>" -> "nonnull_ulong_key_row_map"
    "List<List<ULong?>>" -> "nullable_ulong_rows"
    "Map<String, List<ULong?>>" -> "nullable_ulong_string_row_map"
    "Map<Long, List<ULong?>>" -> "nullable_ulong_signed_key_row_map"
    "Map<ULong, List<ULong?>>" -> "nullable_ulong_key_row_map"
    "List<Long>" -> "nonnull_int64_list"
    "List<Long?>" -> "nullable_int64_list"
    "List<List<Long?>>" -> "nullable_int64_rows"
    "Map<String, Long>" -> "nonnull_int64_string_map"
    "Map<String, Long?>" -> "nullable_int64_string_map"
    "Map<Long, Long>" -> "nonnull_int64_key_map"
    "Map<Long, Long?>" -> "nullable_int64_key_map"
    "Map<String, List<Long?>>" -> "nullable_int64_string_row_map"
    "Map<Long, List<Long?>>" -> "nullable_int64_key_row_map"
    "List<List<Long>>" -> "nonnull_int64_rows"
    "Map<String, List<Long>>" -> "nonnull_int64_string_row_map"
    "Map<Long, List<Long>>" -> "nonnull_int64_key_row_map"
    else -> engineEnumDescriptor(type)?.takeIf { it.second }?.let { (_, _, constants) ->
        "flags64:" + engineEnumHint(constants)
    } ?: unsignedGroupMap(type)?.let {
        val mode = if (it.nullable) "nullable" else "nonnull"
        "group_${it.outerKey.lowercase()}_${it.innerKey.lowercase()}_${it.cellType.lowercase()}_$mode"
    } ?: engineEnumRowShape(type)?.let { rows ->
        when (rows.cellType) {
            "ULong" -> exactInt64InspectorHint(rows.typeName("ULong", "Long"))?.let(rows::withInspectorKeyWidth)
            "String", "Double", "Float", "Int", "UInt", "Short", "UShort", "Byte", "UByte" -> null
            else -> rows.inspectorHint
        }
    } ?: run {
        engineEnumKeyedMap(type)?.let {
            val width = it.cellWidth?.lowercase() ?: "int64"
            val hint = "${if (it.nullable) "nullable" else "nonnull"}_${width}_key_map"
            return@run it.keyWidth?.let { width -> "${width.lowercase()}_keys:$hint" } ?: hint
        }
        val element = containerElementType(type)
        if (engineEnumDescriptor(element.removeSuffix("?")) == null) null
        else if (!element.endsWith("?")) {
            when {
                type.startsWith("List<") -> "nonnull_int64_list"
                type.startsWith("Map<String, ") -> "nonnull_int64_string_map"
                hasIntegerDictionaryKeys(type) -> "nonnull_int64_key_map"
                else -> null
            }
        } else when {
            type.startsWith("List<") -> "nullable_int64_list"
            type.startsWith("Map<String, ") -> "nullable_int64_string_map"
            type.startsWith("Map<Long, ") -> "nullable_int64_key_map"
            else -> null
        }
    }
}

fun nullableScalarElement(type: String): String? {
    if (!type.startsWith("List<") && !type.startsWith("Map<String, ") && !hasIntegerDictionaryKeys(type)) return null
    return when (containerElementType(type)) {
        "Double?" -> "Double"
        "Boolean?" -> "Boolean"
        "String?" -> "String"
        "StringName?" -> "StringName"
        "NodePath?" -> "NodePath"
        "Vector2?" -> "Vector2"
        "Vector2i?" -> "Vector2i"
        else -> null
    }
}

/** One container element rendered the way `gdscript_parser.cpp` renders it into `hint_string`. */
fun containerPrefix(type: String): String {
    val engineEnum = engineEnumDescriptor(type)
    return when {
        engineEnum?.second == true -> "2:"
        engineEnum != null -> "2/2:${engineEnumHint(engineEnum.third)}"
        isObjectElement(type) -> "${elementBuiltinNumber(type)}/${elementHintNumber(type)}:" +
            (if (isScriptElement(type)) scriptClassIndex.getValue(type).globalName!! else type)
        else -> "${elementBuiltinNumber(type)}:"
    }
}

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
/** P5-92 — the two builtin exports with no literal value: declared nullable, `null` is the empty Callable/Signal. */
val emptyValueExports = setOf("Callable", "GodotSignal")

data class ResourceMapShape(val key: String, val className: String, val nullable: Boolean) {
    private val keyPrefix: String get() = when (key) {
        "String" -> "Text"
        "StringName" -> "Named"
        "NodePath" -> "Path"
        else -> error("Unsupported resource key: $key")
    }
    val valueClass: String get() = "${keyPrefix}ResourceMapValue"
    val keyHint: Int get() = when (key) {
        "String" -> 4
        "StringName" -> 21
        "NodePath" -> 22
        else -> error("Unsupported resource key: $key")
    }

    fun boundaryType(): EngineType {
        val reader = if (nullable) "nullable${keyPrefix}ResourceMapArg"
            else "${keyPrefix.replaceFirstChar(Char::lowercaseChar)}ResourceMapArg"
        val argument = "$reader(%i, \"$className\") { id -> godot.api.$className.wrap(id) }"
        return EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null, argument, "return${keyPrefix}ResourceMap", true)
    }
}

// Use the pinned Godot inheritance graph and the wrapper generator's supported classes.
// Nodes, standalone RefCounted classes and Kotlin scripts have different engine metadata.
val resourceMapPattern = Regex("""Map<(String|NodePath|StringName), ([A-Za-z_][A-Za-z0-9_]*)(\?)?>""")

fun isWrappedResourceClass(className: String): Boolean =
    className in wrappedClassTypes && engineDerives(className, "Resource")

fun resourceMapShape(type: String, forMethodBoundary: Boolean = false): ResourceMapShape? {
    val (key, className, nullable) = resourceMapPattern.matchEntire(type)?.destructured ?: return null
    // Existing String-keyed exports and non-null methods retain their generic dictionary ABI.
    if (key == "String" && (!forMethodBoundary || nullable.isEmpty())) return null
    if (type in engineTypes || !isWrappedResourceClass(className)) return null
    return ResourceMapShape(key, className, nullable.isNotEmpty())
}

/** Two bounded native resource collections share the same property transaction and generator dispatch. */
data class ResourceGroupShape(val outer: String, val inner: String?, val className: String, val nullable: Boolean) {
    val isRow: Boolean get() = inner == null
    val collectionName: String get() = if (isRow) "ResourceRows" else "ResourceGroups"
    val valueClass: String get() = "${collectionName}Value"
    val reader: String get() = (if (nullable) "nullable" else "required") + collectionName
    val keyTypes: String get() = listOfNotNull(outer, inner).joinToString(", ") { key ->
        if (key in setOf("String", "Int", "Long")) key else "godot.scripting.$key"
    }

    private fun keyConstant(key: String): String = "godot.binding." + when (key) {
        "String" -> "RESOURCE_TEXT_KEY"
        "NodePath" -> "RESOURCE_PATH_KEY"
        "StringName" -> "RESOURCE_NAME_KEY"
        "Int" -> "RESOURCE_INT_KEY"
        "Long" -> "RESOURCE_LONG_KEY"
        else -> error("Unsupported resource key: $key")
    }

    private fun keyHint(key: String): Int = when (key) {
        "String" -> 4
        "NodePath" -> 22
        "StringName" -> 21
        "Int", "Long" -> 2
        else -> error("Unsupported resource key: $key")
    }

    val hintString: String
        get() = if (inner == null) "${keyHint(outer)}:;28/23:24/17:$className"
        else "${keyHint(outer)}:;27/23:${keyHint(inner)}:;24/17:$className"

    fun nativeShape(): String {
        val type = if (isRow) "ResourceRowShape" else "ResourceGroupShape"
        val keys = if (inner == null) keyConstant(outer) else "${keyConstant(outer)}, ${keyConstant(inner)}"
        return "godot.binding.$type($keys, \"$className\", nullable = $nullable)"
    }

    fun boundaryType(): EngineType = EngineType("GDEXTENSION_VARIANT_TYPE_DICTIONARY", null,
        "${reader}Arg(%i, ${nativeShape()}) { id -> godot.api.$className.wrap(id) }", "return$collectionName", true)
}

val resourceGroupPattern = Regex("""Map<(String|NodePath|StringName), Map<(String|NodePath|StringName), ([A-Za-z_][A-Za-z0-9_]*)(\?)?>>""")
val resourceRowPattern = Regex("""Map<(String|NodePath|StringName|Int|Long), List<([A-Za-z_][A-Za-z0-9_]*)(\?)?>>""")

fun resourceGroupShape(type: String): ResourceGroupShape? {
    resourceRowPattern.matchEntire(type)?.destructured?.let { (outer, className, nullable) ->
        if (type in engineTypes || !isWrappedResourceClass(className)) return null
        return ResourceGroupShape(outer, null, className, nullable.isNotEmpty())
    }
    val (outer, inner, className, nullable) = resourceGroupPattern.matchEntire(type)?.destructured ?: return null
    if (!isWrappedResourceClass(className)) return null
    return ResourceGroupShape(outer, inner, className, nullable.isNotEmpty())
}

fun exportShape(type: String): ExportShape? = when {
    isNumericGroupMap(type) -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "${when {
            hasIntegerDictionaryKeys(type) -> "int"
            unsignedGroupMap(type)?.outerKey == "StringName" || isNamedDoubleGroupMap(type) -> "StringName"
            else -> "String"
        }};Dictionary",
        "", "GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()", "",
    )
    type == "List<List<Vector2>>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "35:", "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedByteArray>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedByteArray",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedInt32Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedInt32Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedInt64Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedInt64Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedFloat32Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedFloat32Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedFloat64Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedFloat64Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedStringArray>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedStringArray",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()", "",
    )
    resourceGroupShape(type) != null -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", requireNotNull(resourceGroupShape(type)).hintString,
        "", if (requireNotNull(resourceGroupShape(type)).isRow) "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()"
        else "GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()", "",
    )
    resourceMapShape(type) != null -> {
        val shape = requireNotNull(resourceMapShape(type))
        ExportShape("PROPERTY_HINT_TYPE_STRING", "${shape.keyHint}:;24/17:${shape.className}",
            "", "GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()", shape.className)
    }
    type == "Map<NodePath, PackedVector3Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "NodePath;PackedVector3Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY.toLong()", "",
    )
    type == "Map<NodePath, List<PackedInt32Array>>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "NodePath;Array",
        "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "",
    )
    type == "Map<NodePath, PackedVector2Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "NodePath;PackedVector2Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY.toLong()", "",
    )
    type == "Map<NodePath, PackedColorArray>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "NodePath;PackedColorArray",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedVector2Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedVector2Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedVector3Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedVector3Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedVector4Array>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedVector4Array",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY.toLong()", "",
    )
    type == "Map<StringName, PackedColorArray>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;PackedColorArray",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedVector2Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;35:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedVector3Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;36:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY.toLong()", "",
    )
    type in setOf("Map<StringName, List<PackedVector3Array>>", "Map<StringName, List<PackedByteArray>>",
        "Map<StringName, List<PackedInt32Array>>", "Map<StringName, List<PackedInt64Array>>",
        "Map<StringName, List<PackedFloat32Array>>", "Map<StringName, List<PackedFloat64Array>>",
        "Map<StringName, List<PackedVector2Array>>", "Map<StringName, List<PackedVector4Array>>",
        "Map<StringName, List<PackedColorArray>>", "Map<StringName, List<PackedStringArray>>") -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "StringName;Array",
        "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "",
    )
    type in setOf("Map<String, List<PackedVector2Array>>", "Map<String, List<PackedVector3Array>>",
        "Map<String, List<PackedVector4Array>>", "Map<String, List<PackedColorArray>>",
        "Map<String, List<PackedFloat32Array>>", "Map<String, List<PackedFloat64Array>>",
        "Map<String, List<PackedInt32Array>>", "Map<String, List<PackedInt64Array>>",
        "Map<String, List<PackedStringArray>>", "Map<String, List<PackedByteArray>>") -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE", "String;Array",
        "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedVector4Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;38:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedColorArray>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;37:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedInt32Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;30:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedInt64Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;31:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedStringArray>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;34:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedFloat32Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;32:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedFloat64Array>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;33:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY.toLong()", "",
    )
    type == "Map<String, PackedByteArray>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "4:;29:",
        "", "GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong()", "",
    )
    type == "List<List<PackedByteArray>>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "28/23:29:", "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "",
    )
    type == "List<PackedByteArray>" -> ExportShape(
        "PROPERTY_HINT_TYPE_STRING", "29:", "", "GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong()", "",
    )
    type == "List<List<String>>" -> ExportShape("", "", "", "GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()", "")
    type in scalarExportTypes || type in mathTypes || type == "NodePath" || type == "StringName" || narrowScalar(type) ||
        type in emptyValueExports ->
        ExportShape("", "", "", "", "")
    type in objectExportTypes -> ExportShape(elementHintConstant(type), type, type, "", "")
    // Evaluated only for a name the fixed table does not know, so the configuration-time drift check below never
    // reaches the lazily read wrapper list.
    type !in engineTypes && type in exportableWrapped -> ExportShape(
        if (isNodeExport(type)) "PROPERTY_HINT_NODE_TYPE" else "PROPERTY_HINT_RESOURCE_TYPE", type, type, "", "")
    type !in engineTypes && isScriptExport(type) -> scriptClassIndex.getValue(type).globalName!!.let { global ->
        ExportShape(if (isNodeExport(type)) "PROPERTY_HINT_NODE_TYPE" else "PROPERTY_HINT_RESOURCE_TYPE", global, global, "", "")
    }
    // P5-99 — with GDScript's `CLASS_IS_ENUM` + `Owner.Enum` (the usage bit is added where the usage is emitted).
    isScriptEnum(type) -> ExportShape("PROPERTY_HINT_ENUM",
        scriptEnumIndex.getValue(type).entries.withIndex().joinToString(",") { (index, entry) -> "$entry:$index" },
        enumClassName(type), "", "")
    engineEnumDescriptor(type) != null -> {
        val (engineName, bitfield, constants) = scriptEngineEnums.getValue(type)
        if (bitfield) ExportShape("", "", engineName, "", "")
        else ExportShape("PROPERTY_HINT_ENUM", engineEnumHint(constants), engineName, "", "")
    }
    isNullableIntegerDictionary(type) -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE",
        "${if (hasIntegerDictionaryKeys(type)) "int" else "String"};Variant", "",
        if (hasIntegerDictionaryKeys(type)) "" else "GDEXTENSION_VARIANT_TYPE_INT.toLong()", "")
    isInt32Rows(type) || isDoubleRows(type) || engineEnumRowShape(type)?.let { it.keyType == null } == true || type == "List<List<Boolean>>" || type == "List<List<Long>>" || type == "List<List<Long?>>" || type == "List<List<String?>>" ||
        type == "List<List<Boolean?>>" -> ExportShape("", "", "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "")
    engineEnumRowShape(type)?.keyType != null || isValueRowMap(type) || type == "Map<String, List<Long>>" || type == "Map<String, List<Long?>>" ||
        type == "Map<Long, List<Long>>" || type == "Map<Long, List<Long?>>" -> ExportShape(
        "PROPERTY_HINT_DICTIONARY_TYPE",
        "${if (hasIntegerDictionaryKeys(type)) "int" else "String"};Array", "", "GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()", "",
    )
    isNullableIntegerList(type) -> ExportShape("", "", "", "GDEXTENSION_VARIANT_TYPE_INT.toLong()", "")
    nullableScalarElement(type) != null -> {
        val builtin = when (containerElementType(type)) {
            "Double?" -> "FLOAT"
            "Boolean?" -> "BOOL"
            "StringName?" -> "STRING_NAME"
            "NodePath?" -> "NODE_PATH"
            "Vector2?" -> "VECTOR2"
            "Vector2i?" -> "VECTOR2I"
            else -> "STRING"
        }
        if (type.startsWith("List<")) ExportShape("", "", "", "GDEXTENSION_VARIANT_TYPE_$builtin.toLong()", "")
        else ExportShape(
            "PROPERTY_HINT_DICTIONARY_TYPE",
            "${if (hasIntegerDictionaryKeys(type)) "int" else "String"};Variant", "", "GDEXTENSION_VARIANT_TYPE_$builtin.toLong()", "")
    }
    type.startsWith("List<") || type.startsWith("Map<") -> {
        val element = containerElementType(type)
        if (element !in scalarExportTypes && element != "StringName" && !narrowScalar(element) && !isObjectElement(element) &&
            !isMathListElement(element) && element !in emptyValueExports && engineEnumDescriptor(element) == null) null
        else ExportShape(
            "PROPERTY_HINT_TYPE_STRING",
            (if (hasIntegerDictionaryKeys(type)) "2:;" else if (type.startsWith("Map<")) "4:;" else "") + containerPrefix(element),
            "",
            "${elementBuiltinConstant(element)}.toLong()",
            if (isObjectElement(element)) exportElementClass(element) else "",
        )
    }
    else -> null
}

/** Why [type] is not exportable, in the message a script author sees. */
fun exportRefusal(type: String): String = when {
    (type.startsWith("List<") || type.startsWith("Map<")) && containerElementType(type) in scriptClassIndex ->
        "`@Export …: $type` — a container of the script class `${containerElementType(type)}` is exportable only when " +
            "that class is a `@GlobalClass` on a Resource-like or Node base: the Inspector filters each element by " +
            "its global name, which is why GDScript needs `class_name` for the same `Array[…]` export"
    (type.startsWith("List<") || type.startsWith("Map<")) && containerElementType(type) in wrappedClassTypes ->
        "`@Export …: $type` — a container of a wrapper class is exportable only when the class is a Node or a " +
            "Resource-like class (the Inspector filters each element by one of the two pickers)"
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
    /** The `final` modifier, which only matters on an `override` — see [overridable]. */
    val final: Boolean = false,
    val owner: String = "",
    val fileName: String = "",
    val line: Int = 0,
    /**
     * The character offset just past this declaration's default literal — the point [rewriteSources] inserts the
     * ownership accessors at. `-1` for a property that came from a merge rather than from a file this build read.
     */
    val declarationEnd: Int = -1,
    /**
     * P1-7 — the author wrote a `get()` and/or `set(…)` on this export. The generated read and write already go
     * through the Kotlin property (`user.x`), so the accessors run on every Inspector read and every engine write
     * with no extra plumbing; what the flag changes is the seeding at construction ([seedLiteral]'s caller skips
     * it), because the initializer already put the literal in the field and a second assignment would run the
     * author's setter once more than Kotlin — or GDScript, whose member initializer does not call the setter —
     * ever would.
     */
    val customAccessors: Boolean = false,
    /**
     * P5-23 — a node container declared with nullable elements (`List<CharacterBody2D?>`, `Map<String, Node?>`):
     * an empty slot — the null the Inspector puts in a newly added row — is a Kotlin `null` element instead of a
     * refused write. [type] holds the container with the element's `?` removed, so every existing check applies.
     */
    val elementNullable: Boolean = false,
    /**
     * Matrix 2.9 (P5-103) — the author's `set(value) { … }` block on a reference-bearing scalar export: the offset
     * just past its `{` and the offset of its `}`. The ownership rule is then *wrapped around* the author's body
     * ([setterOwnershipEdits]) instead of appended as a second setter.
     */
    val setterBody: IntRange? = null,
    val exactInt64Inspector: Boolean = false,
    val valueRowsInspector: Boolean = false,
    val customGetter: Boolean = false,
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
    writable && (type == "RefCounted" || isReferenceElement(containerElementType(type)) || resourceGroupShape(type) != null ||
        (isObjectExport(type) && type !in objectExportTypes && engineDerives(exportEngineBase(type), "RefCounted")))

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
/**
 * Matrix 2.9 (P5-103) — the ownership rule wrapped around an author's own setter on a reference-bearing scalar export,
 * as two same-line insertions: the field's value is noted before the author's body runs, and afterwards — whatever
 * the body decided to store — a changed field takes its new credential and gives the old one back. A field naming an
 * object that is already freed is put back (the take answers null), so no write leaves an unowned reference behind.
 * The author's body runs first, as a GDScript setter runs before anything observes the new value; a `return` inside
 * it is refused at parse time, since it would skip the second half.
 */
fun setterOwnershipEdits(property: ParsedProperty): List<SourceEdit> {
    val body = requireNotNull(property.setterBody)
    val refs = "godot.binding.ExportedRefs"
    val name = property.name
    return listOf(
        SourceEdit(body.first, 0, " val kotlinOwnedPrevious = field;"),
        SourceEdit(body.last, 0, "; if (field !== kotlinOwnedPrevious) { val kotlinOwnedLeases = $refs.take(this, \"$name\", field); " +
            "if (kotlinOwnedLeases == null) field = kotlinOwnedPrevious else $refs.install(this, \"$name\", kotlinOwnedLeases) } "),
    )
}

fun ownershipAccessors(property: ParsedProperty): String {
    val name = property.name
    val refs = "godot.binding.ExportedRefs"
    resourceGroupShape(property.type)?.let { shape ->
        return "; set(value) { val candidate = godot.binding.prepare${shape.collectionName}(this, value, ${shape.nativeShape()}) ?: return; " +
            "field = candidate.groups; $refs.install(this, \"$name\", candidate.tickets) }"
    }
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
    if ((ownedReplacement(factory) ?: "").endsWith("listOf")) listHeads else mapHeads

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
 * guarantee. And the four read-only factories ([ownedReadOnlyFactories]) are not refused because they are rewritten:
 * the object behind them becomes an owning container at the call site.
 */
val refusedMutableFactories = setOf(
    "toMutableList", "toMutableMap",
    "ArrayList", "LinkedList", "ArrayDeque", "HashMap", "LinkedHashMap",
    "MutableList", "MutableMap",
)

/**
 * The read-only builders whose answer this pass **makes** an owning container, by rewriting the call exactly the way
 * it rewrites [coveredMutableFactories].
 *
 * A statically read-only type is not evidence that the object is immutable. `listOf(1, 2)` *is* an `ArrayList` at
 * runtime — Kotlin's `List` is a compile-time view over the same object — so `fun <T> append(xs: List<T>, v: T) =
 * (xs as MutableList<T>).add(v)` succeeds on it and nothing owns that add. Accepting these four on their *type* was
 * the hole: a container installed behind a `RefCounted` export has to be an owning one whatever anybody later casts
 * it to, so the rewrite makes it one at the point it is created.
 *
 * Each replacement answers `MutableList`/`MutableMap` with the same elements, which stands in for every read-only
 * head these four can be used as (`List`, `Collection`, `Iterable`, `Map`) and for the vararg arity: `listOf()` and
 * `listOf(a, b)` are both `OwnedContainers.listOf(…)`, and `emptyMap<String, RefCounted>()` keeps its type
 * arguments. **Which of the four a call site means is a binding question, not a spelling question** — see
 * [resolveCall]: `Fake.listOf()` in a source set that declares `object Fake { fun listOf() … }` is that member, and
 * only the stdlib binding is rewritten.
 *
 * Every other read-only builder (`toList`, `filter`, `map`, `sorted`, `plus`, `buildList`, …) answers a **fresh raw
 * container this pass did not create**, so nothing can say whether the object it hands back owns its elements. Those
 * are not refused everywhere — ordinary non-export Kotlin is untouched — but a write of one to a reference-bearing
 * container export is refused at the line, with the remedy that keeps it standard Kotlin.
 */
val ownedReadOnlyFactories = linkedMapOf(
    "listOf" to "godot.binding.OwnedContainers.listOf",
    "emptyList" to "godot.binding.OwnedContainers.listOf",
    "mapOf" to "godot.binding.OwnedContainers.mapOf",
    "emptyMap" to "godot.binding.OwnedContainers.mapOf",
)

/**
 * The suffixes an owning expression may carry and stay the same object: `also` and `apply` each answer their receiver.
 *
 * Everything else that can follow a container answers a **different** one — `plus`/`minus` copy element by element into
 * a fresh raw list, `filter`/`map`/`sorted`/`toMutableList` build one, `subList`/`entries` answer a view — so an
 * expression that carries one of those is not the container this pass made owning, whatever its first call was. These
 * two are read through because they are the only spellings whose answer *is* the receiver, which is what lets the
 * remedy Rule II prints (`mutableListOf<RefCounted>().also { it.addAll(source) }`) be a remedy rather than a refusal.
 *
 * A spelling is not a binding: [Provenance.receiverReturningTail] refuses to read through either name when this source
 * set declares a function of its own under it, because then the answer is that body's.
 */
val receiverReturningSuffixes = setOf("also", "apply")

/**
 * The owning construction a factory spelling is rewritten into, or null when there is none — which is the whole of
 * [refusedMutableFactories], and every builder outside the two tables above.
 */
fun ownedReplacement(factory: String): String? =
    coveredMutableFactories[factory] ?: ownedReadOnlyFactories[factory]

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
    return isReferenceElement(declaredElementType(type).removeSuffix("?"))
}

/** Collect callable names needed to protect authored infix syntax before IR resolution. */
fun authoredInfixNames(toks: List<Tok>): Set<String> = buildSet {
    for ((index, tok) in toks.withIndex()) {
        if (tok.kind != TokKind.ID || tok.text != "fun" || tok.end - tok.start != tok.text.length) continue
        val modifiers = toks.subList(0, index).asReversed().takeWhile {
            it.kind == TokKind.ID && it.text in modifierWords && it.end - it.start == it.text.length
        }
        if (modifiers.none { it.text == "infix" }) continue
        var cursor = index + 1
        while (cursor < toks.size) {
            val part = toks[cursor]
            if (part.text == "<") {
                cursor = pastAngleGroup(toks, cursor)
                continue
            }
            if (part.text == "(") {
                toks.getOrNull(cursor - 1)?.takeIf { it.kind == TokKind.ID && cursor > index + 1 }
                    ?.let { add(it.text) }
                break
            }
            if (part.kind != TokKind.ID && part.text !in setOf(".", "?")) break
            cursor++
        }
    }
}

/**
 * Matrix 5.1/5.2 (P5-111) — the statement-line hooks of one source file, as same-line insertions in the compiled copy:
 * `godot.binding.ScriptBreaks.line(N, "res://…"); ` at the first token of every line that starts a statement inside a
 * function or accessor body (and the blocks and lambdas nested in one). The debugger then stops on body lines, the
 * frame shows the executing line, and step/next count lines as GDScript does.
 *
 * Statement hooks only run at a proven statement boundary:
 *  * the innermost open bracket is a statement block (not a class body, not a `when` block whose lines are branch
 *    conditions, not a parenthesised argument list or index);
 *  * the previous line ended a statement: its last token is `{`, `}`, `;`, `)`, `]`, `!!`, a literal or a plain
 *    identifier — not an operator, `,`, `.`, `->`, `=`, an infix word (`to`, `and`, `until`, …) or `else`/`do`/`try`;
 *  * that `)` does not close an `if`/`for`/`while`/`catch` header (the line would be a brace-less body);
 *  * the line itself does not start with a continuation (`.`, `?.`, `?:`, an operator, `)`, `]`, `}`, `{`, `else`,
 *    `catch`, `finally`, `as`/`is`/`in`).
 * Bounded control-flow continuations instead hook a typed literal at its evaluation site.
 */
fun lineHookEdits(toks: List<Tok>, resPath: String, infixNames: Set<String>,
                  lambdaArrows: Map<Int, Int>): List<SourceEdit> {
    val edits = ArrayList<SourceEdit>()
    val tokenIndices = toks.withIndex().associate { (index, token) -> token.start to index }
    // Matching parentheses, for "does this `)` close an if/for/while header".
    val openOf = HashMap<Int, Int>()
    val parenCloseOf = HashMap<Int, Int>()
    run {
        val parens = ArrayList<Int>()
        for ((index, tok) in toks.withIndex()) {
            if (tok.kind != TokKind.PUNCT) continue
            if (tok.text == "(") parens.add(index)
            if (tok.text == ")" && parens.isNotEmpty()) {
                val open = parens.removeAt(parens.size - 1)
                openOf[index] = open
                parenCloseOf[open] = index
            }
        }
    }
    // P5-125 — matching braces, and which `{` opens a lambda (not a control-flow block or a declaration body), so the
    // implicit `it` can be named exactly where it certainly exists.
    val closeOf = HashMap<Int, Int>()
    val braceOpenOf = HashMap<Int, Int>()
    run {
        val braces = ArrayList<Int>()
        for ((index, tok) in toks.withIndex()) {
            if (tok.kind != TokKind.PUNCT) continue
            if (tok.text == "{") braces.add(index)
            if (tok.text == "}" && braces.isNotEmpty()) {
                val open = braces.removeAt(braces.size - 1)
                closeOf[open] = index
                braceOpenOf[index] = open
            }
        }
    }
    fun simpleDoTrailer(index: Int): Boolean {
        if (toks.getOrNull(index)?.text != "while") return false
        val block = braceOpenOf[index - 1]
        if (block != null) return toks.getOrNull(block - 1)?.text == "do"
        val open = openOf[index - 1] ?: return false
        if (toks.getOrNull(open - 1)?.text == "do") return true
        // A parenthesized call, optionally with one unary sign, can be the entire unbraced body.
        // Do not inject a statement between that body and its mandatory post-condition.
        val callee = toks.getOrNull(open - 1) ?: return false
        if (callee.kind != TokKind.ID || callee.text in setOf("if", "for", "while", "when", "catch")) return false
        val before = toks.getOrNull(open - 2) ?: return false
        val head = if (before.kind == TokKind.PUNCT && before.text in setOf("+", "-", "!")) open - 3 else open - 2
        return toks.getOrNull(head)?.text == "do"
    }

    fun bareId(index: Int): Tok? = toks.getOrNull(index)?.takeIf {
        it.kind == TokKind.ID && it.end - it.start == it.text.length
    }

    // An unbraced assignment with one numeric token has no nested if that could capture the next else.
    fun ifBranchEnd(start: Int, allowCall: Boolean): Int? {
        closeOf[start]?.let { return it }
        val target = bareId(start) ?: return null
        if (allowCall && target.text !in setOf("if", "for", "while", "when", "catch"))
            parenCloseOf[start + 1]?.let { return it }
        val assignment = toks.getOrNull(start + 1) ?: return null
        val value = toks.getOrNull(start + 2) ?: return null
        return (start + 2).takeIf {
            assignment.kind == TokKind.PUNCT && assignment.text in setOf("=", "+=", "-=", "*=", "/=", "%=") &&
                value.kind == TokKind.NUM && value.line == target.line
        }
    }

    // Find the end of a compound body only when its own delimiters identify it. A nested if can be wrapped
    // after matching its explicit else to a braced arm or a complete single-line assignment.
    fun structuredBodyEnd(index: Int, findDoTail: Boolean = false): Int? {
        fun headerBlockEnd(head: Int): Int? = parenCloseOf[head + 1]?.let { closeOf[it + 1] }
        when (toks[index].text) {
            "if" -> {
                var branch = index
                while (true) {
                    val headerEnd = parenCloseOf[branch + 1] ?: return null
                    val end = ifBranchEnd(headerEnd + 1, findDoTail) ?: return null
                    val otherwise = bareId(end + 1) ?: return null
                    if (otherwise.text != "else") return end.takeIf { findDoTail && otherwise.text == "while" }
                    // The existing leaf hook can wrap the whole line only when the else starts on its own line.
                    if (!findDoTail && toks[headerEnd + 1].line != toks[headerEnd].line &&
                        otherwise.line == toks[end].line) return null
                    val body = end + 2
                    if (bareId(body)?.text != "if") return ifBranchEnd(body, findDoTail)
                    branch = body
                }
            }
            "when" -> {
                val subjectEnd = parenCloseOf[index + 1]
                return closeOf[if (subjectEnd == null) index + 1 else subjectEnd + 1]
            }
            "try" -> {
                val bodyEnd = closeOf[index + 1] ?: return null
                var end = bodyEnd
                while (toks.getOrNull(end + 1)?.text == "catch") {
                    end = headerBlockEnd(end + 1) ?: return null
                }
                if (toks.getOrNull(end + 1)?.text == "finally") return closeOf[end + 2]
                return end.takeIf { it != bodyEnd }
            }
            "do" -> {
                val bodyEnd = closeOf[index + 1] ?: return null
                return if (simpleDoTrailer(bodyEnd + 1)) parenCloseOf[bodyEnd + 2] else null
            }
            else -> return null
        }
    }
    // Conditional do bodies can end in a call or a when brace. In that case the
    // preceding token alone cannot distinguish the mandatory while from a new loop.
    val conditionalDoTrailers = toks.indices.mapNotNull { index ->
        if (bareId(index)?.text != "do") return@mapNotNull null
        val body = index + 1
        if (bareId(body)?.text !in setOf("if", "when")) return@mapNotNull null
        val tail = (structuredBodyEnd(body, findDoTail = true) ?: return@mapNotNull null) + 1
        tail.takeIf { bareId(it)?.text == "while" && parenCloseOf[it + 1] != null }
    }.toSet()
    fun isDoTrailer(index: Int): Boolean = index in conditionalDoTrailers || simpleDoTrailer(index)
    fun opensLambda(index: Int): Boolean {
        val before = toks.getOrNull(index - 1) ?: return false
        if (before.kind == TokKind.ID && before.text in setOf("else", "try", "finally", "do", "init", "get", "set", "object")) return false
        if (before.text == "->" || before.text == "=" && toks.getOrNull(index - 2)?.text == ")") return false
        if (before.text == ")") {
            val openAt = openOf[index - 1] ?: return false
            val head = toks.getOrNull(openAt - 1)
            if (head != null && head.kind == TokKind.ID && head.text in setOf("if", "for", "while", "catch", "when", "fun", "get", "set", "constructor", "init")) return false
            // `fun name(...)` and an annotated/typed declaration header are not calls: look for `fun` before the name.
            if (toks.getOrNull(openAt - 2)?.text == "fun") return false
        }
        if (before.kind == TokKind.ID && toks.getOrNull(index - 2)?.text == ":") return false  // `fun f(): T {`
        return true
    }
    /** Whether the lambda opened at [index] (no explicit parameters) refers to `it` outside any nested lambda. */
    fun usesImplicitIt(index: Int): Boolean {
        val close = closeOf[index] ?: return false
        var k = index + 1
        while (k < close) {
            val t2 = toks[k]
            if (t2.text == "{" && opensLambda(k)) { k = (closeOf[k] ?: close) + 1; continue }
            if (t2.kind == TokKind.ID && t2.text == "it" && toks.getOrNull(k - 1)?.text != ".") return true
            k++
        }
        return false
    }
    // Open brackets: '(' / '[' / 'F' function body / 'B' statement block / 'W' when block / 'C' class body / 'X' other.
    val open = ArrayList<Char>()
    val openingTokens = ArrayList<Int>()
    // Matrix 5.4 (P5-112) — per open bracket, the locals declared in it so far, and the one whose declaration
    // statement is still running (committed when the next statement of the same block starts, so a hook inside
    // its own initializer never names it before it exists).
    data class DebugLocal(val name: String, val delegated: Boolean = false)
    val locals = ArrayList<MutableList<DebugLocal>>()
    val pending = ArrayList<List<DebugLocal>?>()
    // P5-140 — per open bracket, locals declared without an initializer (`val x: T`) and not yet assigned in it. The
    // first plain `x = …` statement of the *same* block makes `x` definitely assigned from the next statement on, so
    // it joins [locals] then; an assignment only inside a nested branch leaves it unlisted (the compiler's
    // definite-assignment rule is what makes the read in the hook legal, and it is checked when the copy compiles).
    val unassigned = ArrayList<MutableSet<String>>()
    // P5-119 — per open bracket, the index of a lambda's parameter arrow (`{ a, b ->`), or -1.
    val arrows = ArrayList<Int>()
    /** P5-119 — the names a `(a, b)` / `(a: T, _)` destructuring list at [open] binds (`_` binds nothing). */
    fun destructured(open: Int): List<String> {
        val names = ArrayList<String>()
        var k = open + 1
        var expectName = true
        while (k < toks.size && toks[k].text != ")") {
            val t2 = toks[k]
            if (expectName && t2.kind == TokKind.ID && t2.text != "_") names.add(t2.text)
            expectName = t2.text == ","
            k++
        }
        return names
    }
    fun localsInScope(): List<DebugLocal> {
        val names = ArrayList<DebugLocal>()
        val hidden = HashSet<String>()
        for (level in open.indices.reversed()) {
            val kind = open[level]
            if (kind == 'C' || kind == 'X') break
            // A declaration already shadows outer bindings even before it is readable.
            hidden.addAll(unassigned[level])
            names.addAll(0, locals[level].filterNot { it.name in hidden })
            if (kind == 'F') break
        }
        return names.asReversed().distinctBy { it.name }.asReversed()
    }
    fun hookArguments(): String {
        val inScope = localsInScope()
        if (inScope.isEmpty()) return ""
        return ", arrayOf<Any?>(" + inScope.joinToString(", ") { local ->
            val label = local.name.replace("\\", "\\\\").replace("\"", "\\\"").replace("\$", "\\\$")
            val value = if (local.delegated) "\"<delegated value>\"" else "`${local.name}`"
            "\"$label\", $value"
        } + ")"
    }
    fun statementContext(): Boolean = open.lastOrNull() == 'F' || open.lastOrNull() == 'B'
    fun enclosingBrace(): Char? = open.lastOrNull { it != '(' && it != '[' }
    fun classify(index: Int, lambdaArrow: Int): Char {
        // The subject can contain its own blocks. Match the actual header instead
        // of scanning backwards through those braces into a different scope.
        val header = openOf[index - 1]?.minus(1) ?: index - 1
        if (bareId(header)?.text == "when") return 'W'
        val enclosing = enclosingBrace()
        val inStatementScope = enclosing == 'F' || enclosing == 'B' || enclosing == 'W'
        // A trailing lambda owns its parameter arrow. In particular a preceding
        // expression-bodied local function has no braces to stop the header scan.
        if (lambdaArrow >= 0) return if (inStatementScope) 'B' else 'X'
        var k = index - 1
        while (k >= 0) {
            val tok = toks[k]
            if (tok.kind == TokKind.PUNCT && (tok.text == "{" || tok.text == "}" || tok.text == ";")) break
            if (tok.kind == TokKind.ID) {
                when (tok.text) {
                    "fun", "init" -> return 'F'
                    "get", "set" -> if (toks.getOrNull(k + 1)?.text == "(") return 'F'
                    "class", "interface", "object" -> return 'C'
                }
            }
            k--
        }
        return if (inStatementScope) 'B' else 'X'
    }
    // The shared lexer keeps a nullable suffix as a lone '?', so it also splits the '?.' selector.
    val continuationStarts = setOf(".", "?", "?.", "?:", ")", "]", "}", "{", "->", "&&", "||", "+", "-", "*", "/", "%", "=",
        "==", "!=", "<", ">", "<=", ">=", ",", ":", "::", "..", "+=", "-=", "*=", "/=", "%=", "|", "&")
    val continuationWords = setOf("else", "catch", "finally", "as", "is", "in", "get", "set", "where", "by")
    val endingPunct = setOf("{", "}", ";", ")", "]", "!!", "++", "--")
    val nonEndingWords = setOf("else", "do", "try", "return", "throw", "to", "and", "or", "xor", "shl", "shr", "ushr",
        "until", "downTo", "step", "in", "is", "as", "fun", "val", "var", "if", "when", "while", "for", "by", "where",
        "private", "public", "internal", "protected", "override", "open", "inline", "suspend", "operator", "infix")
    fun endsWithInfixOperator(index: Int): Boolean {
        val operator = toks[index]
        if (operator.kind != TokKind.ID || operator.text !in infixNames) return false
        val left = toks.getOrNull(index - 1) ?: return false
        if (left.line != operator.line || left.end >= operator.start) return false
        return when (left.kind) {
            TokKind.ID -> left.text !in nonEndingWords && left.text !in memberStartWords && left.text !in modifierWords
            TokKind.PUNCT -> left.text in setOf(")", "]", "!!") &&
                !(left.text == ")" && openOf[index - 1]?.let { open -> toks.getOrNull(open - 1)?.text } in
                    setOf("if", "for", "while", "when", "catch"))
            else -> true
        }
    }
    val explicitLong = Regex("[0-9][0-9_]*L")
    val comparisons = setOf("<", "<=", ">", ">=")
    val booleanOperators = setOf("&&", "||")

    // Hook only the typed literal. The surrounding test, short circuit and smart cast retain their original syntax.
    fun isConditionLiteral(index: Int): Boolean {
        val literal = toks[index]
        if (literal.kind != TokKind.NUM || !explicitLong.matches(literal.text)) return false
        // Long.MIN_VALUE is legal with its unary minus. Its magnitude alone cannot be the value of a run block.
        if (literal.text.dropLast(1).replace("_", "").toLongOrNull() == null) return false
        val enclosing = openingTokens.lastOrNull() ?: return false
        if (open.asReversed().firstOrNull { it in setOf('F', 'C', 'X') } != 'F') return false
        val following = toks.getOrNull(index + 1) ?: return false
        if (following.kind != TokKind.PUNCT) return false
        return when (open.last()) {
            '(' -> {
                val head = bareId(enclosing - 1)?.text
                val previous = toks[index - 1]
                val operand = bareId(index + 2)
                val after = toks.getOrNull(index + 3)
                head in setOf("if", "while") && following.text in comparisons &&
                    operand?.line == literal.line && after != null && after.kind == TokKind.PUNCT &&
                    (index == enclosing + 1 || previous.kind == TokKind.PUNCT && previous.text in booleanOperators) &&
                    (index + 3 == parenCloseOf[enclosing] || after.text in booleanOperators)
            }
            'W' -> {
                val subject = openOf[enclosing - 1]
                subject != null && bareId(subject - 1)?.text == "when" && following.text in setOf(",", "->")
            }
            else -> false
        }
    }
    // P5-127 — the lexer has no `++`/`--` token: two touching `+`/`-` at a line's end are a postfix increment, which
    // ends a statement (`k++`), not a binary operator continuing onto the next line.
    fun postfixStep(at: Int): Boolean = at > 0 && toks[at].kind == TokKind.PUNCT && toks[at].text in setOf("+", "-") &&
        toks[at - 1].text == toks[at].text && toks[at - 1].end == toks[at].start
    var lambdaParametersEnd = -1
    for ((index, tok) in toks.withIndex()) {
        val firstOnLine = index > 0 && index > lambdaParametersEnd && toks[index - 1].line < tok.line
        if (firstOnLine && isConditionLiteral(index)) {
            val pairs = hookArguments()
            edits.add(SourceEdit(tok.start, 0,
                "kotlin.run { if (godot.binding.ScriptBreaks.on) godot.binding.ScriptBreaks.line(${tok.line}, \"$resPath\"$pairs); "))
            edits.add(SourceEdit(tok.end, 0, " }"))
        }
        if (firstOnLine && (statementContext() || open.lastOrNull() == 'W')) {
            val previous = toks[index - 1]
            // P5-119 — the `->` that closes the innermost lambda's parameter list ends a "statement" too: the next line
            // is the lambda body's first statement (a `when` branch's `->` is never a lambda arrow, so it stays out).
            val lambdaArrow = previous.text == "->" && arrows.lastOrNull() == index - 1
            val previousEnds = lambdaArrow || postfixStep(index - 1) || when (previous.kind) {
                TokKind.PUNCT -> previous.text in endingPunct &&
                    !(previous.text == ")" && openOf[index - 1]?.let { openAt ->
                        toks.getOrNull(openAt - 1)?.let {
                            it.kind == TokKind.ID && it.text in setOf("if", "for", "while", "catch") &&
                                !isDoTrailer(openAt - 1)
                        }
                    } == true)
                TokKind.ID -> previous.text !in nonEndingWords && !endsWithInfixOperator(index - 1)
                else -> true
            }
            val startsStatement = when (tok.kind) {
                TokKind.PUNCT -> tok.text !in continuationStarts && tok.text != "("
                TokKind.ID -> tok.text !in continuationWords && !isDoTrailer(index)
                else -> true
            }
            // Matrix 5.1/5.2 (P5-127) — a brace-less body on a line of its own: the body of `if (…)`/`for (…)`/
            // `while (…)`/`else`/`do`, or a `when` branch's body after its `->`. Inserting a statement there would
            // change which statement the construct governs, so the body line is *wrapped* instead:
            // `kotlin.run { <hook>; <statement> }`. `run` is inline, so the body keeps its value (an `if`/`when` used as
            // an expression), `return` stays non-local and `break`/`continue` still reach the loop (Kotlin 2.2+). Only a
            // body whose end is known from its delimiters can be wrapped.
            val controlHead = if (previous.text == ")") openOf[index - 1]?.let { openAt ->
                toks.getOrNull(openAt - 1)?.takeIf {
                    it.kind == TokKind.ID && it.text in setOf("if", "for", "while") && !isDoTrailer(openAt - 1)
                }?.text
            } else null
            val controlHeader = controlHead != null
            val bracelessBody = !lambdaArrow && (controlHeader || (previous.kind == TokKind.ID && previous.text in setOf("else", "do")) ||
                (previous.text == "->" && open.lastOrNull() == 'W'))
            // The compiler pass owns these exact conditional loop bodies. A synthetic
            // source block here would hide the body shape and its real lexical scope.
            val compilerLoopBody = bareId(index)?.text in setOf("if", "when") &&
                (controlHead in setOf("for", "while") || previous.kind == TokKind.ID && previous.text == "do")
            if (bracelessBody && !compilerLoopBody && startsStatement && tok.text !in setOf("val", "var", "fun", "class")) {
                val structured = tok.kind == TokKind.ID && tok.text in setOf("if", "when", "try", "do")
                val structuredEnd = if (structured) structuredBodyEnd(index) else null
                var e = structuredEnd ?: index
                if (!structured) {
                    while (e + 1 < toks.size && toks[e + 1].line == tok.line) e++
                }
                var depth = 0
                var balanced = true
                for (k in index..e) {
                    val text = toks[k].text
                    if (toks[k].kind != TokKind.PUNCT) continue
                    if (text == "(" || text == "[" || text == "{") depth++
                    if (text == ")" || text == "]" || text == "}") { depth--; if (depth < 0) balanced = false }
                }
                // P5-147 — a body whose brackets open on its first line and close on a later one
                // (`foo(a,\n    b)`): the wrap extends to the line where they balance, so the closing ` }` lands after
                // the whole statement. Only brackets the body itself opened are followed; it still has to end there.
                while (balanced && depth > 0 && e + 1 < toks.size) {
                    val nextLine = toks[e + 1].line
                    while (e + 1 < toks.size && toks[e + 1].line == nextLine) {
                        e++
                        val text = toks[e].text
                        if (toks[e].kind != TokKind.PUNCT) continue
                        if (text == "(" || text == "[" || text == "{") depth++
                        if (text == ")" || text == "]" || text == "}") { depth--; if (depth < 0) balanced = false }
                    }
                }
                val last = toks[e]
                val lastEnds = structuredEnd != null || postfixStep(e) || when (last.kind) {
                    TokKind.PUNCT -> last.text in endingPunct && last.text != "{" &&
                        !(last.text == ")" && openOf[e]?.let { o -> toks.getOrNull(o - 1)?.text in setOf("if", "for", "while", "catch") } == true)
                    TokKind.ID -> last.text !in nonEndingWords && !endsWithInfixOperator(e)
                    else -> true
                }
                val next = toks.getOrNull(e + 1)
                val nextContinues = next != null && next.kind == TokKind.PUNCT && next.text in continuationStarts && next.text != "}"
                val structuredContinues = structured && next != null &&
                    (next.text in setOf("(", "[", "?", "!!", "as", "is", "in") ||
                        (next.line == last.line && next.text !in setOf("else", ";", "}")))
                if ((!structured || structuredEnd != null) && balanced && depth == 0 && lastEnds &&
                    !nextContinues && !structuredContinues) {
                    val pairs = hookArguments()
                    // Keep the enclosing construct's statement/expression context. An inferred run lambda could
                    // require an else from a when that was originally used as a statement.
                    val prefix = if (structured) "{ " else "kotlin.run { "
                    edits.add(SourceEdit(tok.start, 0,
                        "${prefix}if (godot.binding.ScriptBreaks.on) godot.binding.ScriptBreaks.line(${tok.line}, \"$resPath\"$pairs); "))
                    edits.add(SourceEdit(last.end, 0, " }"))
                }
            }
            if (statementContext() && !compilerLoopBody && previousEnds && startsStatement) {
                // The statement that ended here completes a pending declaration of this block.
                val level = open.size - 1
                pending[level]?.let { completed ->
                    locals[level].addAll(completed)
                    completed.forEach { unassigned[level].remove(it.name) }
                }
                pending[level] = null
                val pairs = hookArguments()
                edits.add(SourceEdit(tok.start, 0,
                    "if (godot.binding.ScriptBreaks.on) godot.binding.ScriptBreaks.line(${tok.line}, \"$resPath\"$pairs); "))
                // P5-140 — `name = …` as a statement of the block that declared `name` without an initializer.
                if (tok.kind == TokKind.ID && tok.text in unassigned[level] && toks.getOrNull(index + 1)?.text == "=") {
                    pending[level] = listOf(DebugLocal(tok.text))
                }
                // P5-148 — an `if … else if … else` chain every branch of which assigns `name` as one of its own
                // statements: after it `name` is definitely assigned (Kotlin's rule for if/else), so it joins from the
                // next statement. A chain without a final `else`, or a branch that assigns only deeper, leaves it out.
                if (tok.kind == TokKind.ID && (tok.text == "if" || tok.text == "when") && unassigned[level].isNotEmpty()) {
                    // P5-152 — the same for a `when` with an explicit `else` branch, every branch assigning `name`.
                    val assigned = unassigned[level].filter { name ->
                        if (tok.text == "if") ifChainAssigns(toks, index, name) else whenAssigns(toks, index, name)
                    }
                    if (assigned.isNotEmpty()) {
                        pending[level] = assigned.map { DebugLocal(it) }
                    }
                }
                // Show completed declarations. Delegates get a marker without calling their getter.
                if (tok.kind == TokKind.ID && (tok.text == "val" || tok.text == "var")) {
                    val name = toks.getOrNull(index + 1)
                    // P5-119 — `val (a, b) = …`: every named component, once the declaration statement has ended.
                    if (name != null && name.text == "(") {
                        val close = (index + 1 until toks.size).firstOrNull { toks[it].text == ")" }
                        if (close != null && toks.getOrNull(close + 1)?.text == "=") pending[level] = destructured(index + 1).map { DebugLocal(it) }
                    }
                    if (name != null && name.kind == TokKind.ID) {
                        var k = index + 2
                        var depth = 0
                        var initialized = false
                        var delegated = false
                        while (k < toks.size && toks[k].line == tok.line) {
                            val t2 = toks[k]
                            if (t2.text == "<" || t2.text == "(") depth++
                            if (t2.text == ">" || t2.text == ")") depth--
                            if (depth == 0 && t2.text == "by") { delegated = true; break }
                            if (depth == 0 && t2.text == "=") { initialized = true; break }
                            k++
                        }
                        if (initialized || delegated) pending[level] = listOf(DebugLocal(name.text, delegated))
                        else unassigned[level].add(name.text)
                    }
                }
            }
        }
        if (tok.kind == TokKind.PUNCT) {
            fun push(kind: Char, bound: List<String> = emptyList(), arrow: Int = -1) {
                open.add(kind); openingTokens.add(index); locals.add(bound.map { DebugLocal(it) }.toMutableList())
                pending.add(null); arrows.add(arrow); unassigned.add(HashSet())
            }
            fun pop() {
                open.removeAt(open.size - 1); openingTokens.removeAt(openingTokens.size - 1)
                locals.removeAt(locals.size - 1); pending.removeAt(pending.size - 1)
                arrows.removeAt(arrows.size - 1); unassigned.removeAt(unassigned.size - 1)
            }
            when (tok.text) {
                "(", "[" -> push(tok.text[0])
                ")", "]" -> if (open.isNotEmpty() && (open.last() == '(' || open.last() == '[')) pop()
                "{" -> {
                    var arrow = index + 1
                    while (arrow < toks.size && toks[arrow].line == tok.line && toks[arrow].text != "->" &&
                        (toks[arrow].kind == TokKind.ID || toks[arrow].text in setOf(",", "(", ")", ":"))) arrow++
                    val lambdaArrowAt = lambdaArrows[tok.start]?.let { offset -> tokenIndices[offset] }
                        ?.takeIf { toks[it].text == "->" && it > index } ?: -1
                    val singleLineArrow = arrow.takeIf { it == lambdaArrowAt && it > index + 1 } ?: -1
                    val kind = classify(index, lambdaArrowAt)
                    if (lambdaArrowAt >= 0) lambdaParametersEnd = lambdaArrowAt
                    // P5-119 — names the block binds before its first statement: a `for` loop's variable(s) and a
                    // lambda's explicit parameters (`{ a, (k, v) -> …`); the implicit `it` is not named (whether it
                    // exists depends on the expected function type, which this pass cannot see).
                    val bound = ArrayList<String>()
                    val headerClose = index - 1
                    val headerOpen = openOf[headerClose]
                    if (kind == 'W' && headerOpen != null && bareId(headerOpen + 1)?.text == "val") {
                        // The subject initializer has ended. Its binding is readable in every arm,
                        // and the matching when brace will remove it from the snapshot scope.
                        val subject = bareId(headerOpen + 2)
                        val delimiter = toks.getOrNull(headerOpen + 3)
                        if (subject != null && subject.text != "_" &&
                            delimiter?.kind == TokKind.PUNCT && delimiter.text in setOf("=", ":"))
                            bound.add(subject.text)
                    }
                    if (toks.getOrNull(headerClose)?.text == ")" && headerOpen != null &&
                        toks.getOrNull(headerOpen - 1)?.text == "for") {
                        val first = toks.getOrNull(headerOpen + 1)
                        if (first?.text == "(") bound.addAll(destructured(headerOpen + 1))
                        else if (first != null && first.kind == TokKind.ID && toks.getOrNull(headerOpen + 2)?.text in setOf("in", ":")) bound.add(first.text)
                    }
                    if (headerOpen != null && toks.getOrNull(headerOpen - 1)?.text == "catch") {
                        val name = toks.getOrNull(headerOpen + 1)
                        // An anonymous catch parameter does not bind a readable identifier.
                        if (name?.kind == TokKind.ID && name.text != "_" && toks.getOrNull(headerOpen + 2)?.text == ":")
                            bound.add(name.text)
                    }
                    // P5-125 — a lambda with no parameter list whose own body uses `it`: `it` exists there (the source
                    // would not compile otherwise), so it is a local of that block.
                    if (lambdaArrowAt < 0 && (kind == 'B') && opensLambda(index) && usesImplicitIt(index)) bound.add("it")
                    if (singleLineArrow >= 0) {
                        var k = index + 1
                        var expectName = true
                        var depth = 0
                        while (k < singleLineArrow) {
                            val t2 = toks[k]
                            if (t2.text == "(") depth++
                            if (t2.text == ")") depth--
                            if (expectName && t2.kind == TokKind.ID && t2.text != "_") bound.add(t2.text)
                            expectName = t2.text == "," || t2.text == "("
                            k++
                        }
                    }
                    push(kind, bound, lambdaArrowAt)
                }
                "}" -> {
                    while (open.isNotEmpty() && (open.last() == '(' || open.last() == '[')) pop()
                    if (open.isNotEmpty()) pop()
                }
            }
        }
    }
    return edits
}

/** P5-148 — the index of the bracket closing the one at [open], or null. */
fun closingBracket(toks: List<Tok>, open: Int): Int? {
    var depth = 0
    for (k in open until toks.size) {
        val t = toks[k]
        if (t.kind != TokKind.PUNCT) continue
        if (t.text == "(" || t.text == "[" || t.text == "{") depth++
        if (t.text == ")" || t.text == "]" || t.text == "}") {
            depth--
            if (depth == 0) return k
        }
    }
    return null
}

/**
 * P5-148 — one branch of an if/else starting at [start] assigns [name] as one of its own statements: a `{ … }` block
 * with `name = …` at its own level (not inside a nested block, lambda or call), or a brace-less branch that *is*
 * `name = …`. Answers the index just after the branch, or null when it does not assign.
 */
fun branchAssigns(toks: List<Tok>, start: Int, name: String): Int? {
    val first = toks.getOrNull(start) ?: return null
    if (first.kind == TokKind.PUNCT && first.text == "{") {
        val close = closingBracket(toks, start) ?: return null
        var depth = 0
        var found = false
        for (k in start + 1 until close) {
            val t = toks[k]
            if (t.kind == TokKind.PUNCT && (t.text == "(" || t.text == "[" || t.text == "{")) depth++
            if (t.kind == TokKind.PUNCT && (t.text == ")" || t.text == "]" || t.text == "}")) depth--
            val previous = toks[k - 1]
            val statementStart = previous.text == "{" && k - 1 == start || previous.text == ";" || previous.line < t.line
            if (depth == 0 && t.kind == TokKind.ID && t.text == name && toks.getOrNull(k + 1)?.text == "=" && statementStart) found = true
        }
        return if (found) close + 1 else null
    }
    if (first.kind != TokKind.ID || first.text != name || toks.getOrNull(start + 1)?.text != "=") return null
    var k = start
    var depth = 0
    while (k + 1 < toks.size) {
        val next = toks[k + 1]
        if (depth == 0 && (next.line != toks[k].line || (next.kind == TokKind.ID && next.text == "else") || next.text == ";")) break
        k++
        if (next.kind == TokKind.PUNCT && (next.text == "(" || next.text == "[" || next.text == "{")) depth++
        if (next.kind == TokKind.PUNCT && (next.text == ")" || next.text == "]" || next.text == "}")) depth--
    }
    return k + 1
}

/**
 * P5-152 — whether the `when` at [at] (with or without a subject) has an explicit `else` branch and every branch's body
 * assigns [name] as one of its own statements ([branchAssigns]). Exhaustiveness without `else` (an enum or sealed
 * subject) is not visible to a token pass, so such a `when` does not count.
 */
fun whenAssigns(toks: List<Tok>, at: Int, name: String): Boolean {
    var i = at + 1
    if (toks.getOrNull(i)?.text == "(") i = (closingBracket(toks, i) ?: return false) + 1
    if (toks.getOrNull(i)?.text != "{") return false
    val close = closingBracket(toks, i) ?: return false
    var k = i + 1
    var sawElse = false
    while (k < close) {
        while (k < close && toks[k].text == ";") k++
        if (k >= close) break
        val conditionStart = k
        var depth = 0
        while (k < close && !(depth == 0 && toks[k].text == "->")) {
            val t = toks[k]
            if (t.kind == TokKind.PUNCT && (t.text == "(" || t.text == "[" || t.text == "{")) depth++
            if (t.kind == TokKind.PUNCT && (t.text == ")" || t.text == "]" || t.text == "}")) depth--
            k++
        }
        if (k >= close) return false
        if (toks[conditionStart].text == "else" && conditionStart + 1 == k) sawElse = true
        val after = branchAssigns(toks, k + 1, name) ?: return false
        if (after > close) return false
        k = after
    }
    return sawElse
}

/** P5-148 — whether the `if` at [at] starts an `if … else if … else` chain whose every branch assigns [name]. */
fun ifChainAssigns(toks: List<Tok>, at: Int, name: String): Boolean {
    var i = at
    while (true) {
        if (toks.getOrNull(i)?.text != "if" || toks.getOrNull(i + 1)?.text != "(") return false
        val header = closingBracket(toks, i + 1) ?: return false
        val after = branchAssigns(toks, header + 1, name) ?: return false
        if (toks.getOrNull(after)?.text != "else") return false
        i = after + 1
        if (toks.getOrNull(i)?.text == "if") continue
        return branchAssigns(toks, i, name) != null
    }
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
 * One `fun` the ownership pass can read a **body** for.
 *
 * The body is the point. Whether a call answers an owning container is a question about the values the callee
 * actually produces, not about the type it declares: `fun wrapper(): List<RefCounted> = rawFactory<RefCounted>()`
 * declares a read-only answer and hands back a raw `ArrayList`, and the declared type is the only thing a
 * signature-level rule had to go on. [bodyStart]/[bodyEnd] are what let [Provenance] read the answer instead.
 */
class FunctionSymbol(
    val fileName: String,
    val name: String,
    /** The `class`/`object` this function is a member of, or "" when no classifier encloses it. */
    val scope: String,
    val parameterNames: List<String>,
    val parameterTypes: List<String>,
    /** The declared answer, or null when the head carries no `: Type`. */
    val returns: String?,
    /** The first token of the body, or -1 for a bodyless declaration. */
    val bodyStart: Int,
    /** The exclusive end of the body, or -1. */
    val bodyEnd: Int,
    /** True when the body is `= <expression>`, so [bodyStart] *is* the single value the function answers. */
    val expressionBody: Boolean,
)

/** One file's function symbols, plus the innermost `class`/`object` each token sits in ("" for none). */
class FunctionScan(val functions: List<FunctionSymbol>, val scopeAt: List<String>)

/**
 * The `class`/`object`/`interface` and `fun` declarations in one file, with a brace-depth scope stack.
 *
 * The scope stack is what separates a **member** from a **top-level** declaration, and the two are not
 * interchangeable: `object Fake { fun listOf(): List<RefCounted> = rawFactory<RefCounted>() }` makes `Fake.listOf()`
 * a call the pass cannot own, and makes an unqualified `listOf()` *inside `Fake`* that same call — but it says
 * nothing about the unqualified `listOf()` two declarations above it, which is still the stdlib one. A shadow rule
 * that cannot tell those apart has to refuse both, and refusing `@Export var pack: List<RefCounted> = listOf()`
 * because somebody else declared a member of the same name is the over-refusal this scan exists to avoid.
 *
 * A `fun` declared inside a *block* (a local function) is recorded against its nearest enclosing classifier, which
 * over-refuses within that classifier and nowhere else — sound, and local functions are rare enough that the
 * precision is not worth a second index.
 */
fun scanFunctions(text: String, tokens: List<Tok>, fileName: String): FunctionScan {
    val functions = ArrayList<FunctionSymbol>()
    val scopeAt = ArrayList<String>(tokens.size)
    val scopes = ArrayList<String>()
    var pending: String? = null
    var index = 0
    while (index < tokens.size) {
        val token = tokens[index]
        val scope = scopes.lastOrNull { it.isNotEmpty() } ?: ""
        if (token.kind == TokKind.ID && token.text == "fun") {
            readFunctionSymbol(text, tokens, fileName, index, scope)?.let { functions.add(it) }
        }
        scopeAt.add(scope)
        when {
            token.kind == TokKind.ID &&
                (token.text == "class" || token.text == "object" || token.text == "interface") -> {
                val name = tokens.getOrNull(index + 1)
                if (name != null && name.kind == TokKind.ID) pending = name.text
            }

            token.kind == TokKind.PUNCT && token.text == "{" -> {
                scopes.add(pending ?: "")
                pending = null
            }

            token.kind == TokKind.PUNCT && token.text == "}" ->
                if (scopes.isNotEmpty()) scopes.removeAt(scopes.size - 1)
        }
        index++
    }
    return FunctionScan(functions, scopeAt)
}

/** The `fun` head at [index]: its parameters, its declared answer, and the token range of its body. */
fun readFunctionSymbol(
    text: String,
    tokens: List<Tok>,
    fileName: String,
    index: Int,
    scope: String,
): FunctionSymbol? {
    // `fun <T> rawFactory(): MutableList<T>` puts its type parameters between the keyword and the name, and a generic
    // helper is exactly the shape the ownership pass has to read a body for — skipping it would leave the pass unable
    // to say what `rawFactory<RefCounted>()` answers, and unable to resolve a call to it at all.
    var nameAt = index + 1
    if (nameAt < tokens.size && tokens[nameAt].text == "<") nameAt = pastAngleGroup(tokens, nameAt)
    val name = tokens.getOrNull(nameAt)
    if (name == null || name.kind != TokKind.ID) return null
    var next = nameAt + 1
    if (next < tokens.size && tokens[next].text == "<") next = pastAngleGroup(tokens, next)
    if (next >= tokens.size || tokens[next].text != "(") return null
    val close = pastGroup(tokens, next)
    val parameterNames = ArrayList<String>()
    val parameterTypes = ArrayList<String>()
    var at = next + 1
    while (at < close - 1) {
        val parameter = tokens[at]
        if (parameter.kind == TokKind.ID && tokens[at + 1].text == ":") {
            val read = readTypeAt(text, tokens, fileName, at + 2)
            if (read != null) {
                parameterNames.add(parameter.text)
                parameterTypes.add(read.first)
                at = read.second
                continue
            }
        }
        at++
    }
    var returns: String? = null
    if (close < tokens.size && tokens[close].text == ":") {
        val read = readTypeAt(text, tokens, fileName, close + 1)
        if (read != null) returns = read.first
        next = read?.second ?: close
    } else {
        next = close
    }
    var bodyStart = -1
    var bodyEnd = -1
    var expressionBody = false
    if (next < tokens.size && tokens[next].text == "{") {
        bodyStart = next + 1
        bodyEnd = (pastGroup(tokens, next) - 1).coerceAtLeast(bodyStart)
    } else if (next < tokens.size && tokens[next].text == "=") {
        bodyStart = next + 1
        bodyEnd = expressionEnd(tokens, bodyStart)
        expressionBody = true
    }
    return FunctionSymbol(
        fileName, name.text, scope, parameterNames, parameterTypes, returns, bodyStart, bodyEnd, expressionBody,
    )
}

/**
 * What the ownership pass knows about the whole source set before it walks any one file.
 *
 * [functions] keeps **every** declaration under a name, so [Provenance] requires all of them to answer an owning
 * container rather than picking one overload. Attribution, though, is by **scope**: a name in [topLevelFunctions] is
 * declared by a top-level `fun`, which is in scope at every unqualified call site in the package, and `members[C]`
 * lists what `C` and its ancestors declare, which is all a qualified `C.f()` or an unqualified `f()` inside `C` can
 * mean. Keying attribution by the bare name instead is the bug this index exists to prevent: `object Fake { fun
 * listOf(): List<RefCounted> = rawFactory<RefCounted>() }` would then decide every `listOf()` in the source set, in
 * both directions — refusing the stdlib call in another file, and *accepting* one of its own as though the rewrite had
 * covered it.
 *
 * The two shadow sets are the factory-name half of the same scope rule, kept apart because they answer a different
 * question: not "what does this call mean" but "could this call mean a function the author wrote, under a name the
 * rewrite otherwise owns".
 */
class OwnershipIndex(
    val returns: Map<String, List<String>>,
    val topLevelShadows: Set<String>,
    val memberShadows: Map<String, Set<String>>,
    /** Names declared by a top-level `fun` — in scope at every unqualified call site in the package. */
    val topLevelFunctions: Set<String>,
    /** Classifier → the names its own `fun`s declare. */
    val members: Map<String, Set<String>>,
    /** Classifier → its ancestors, nearest first, so an inherited member is in scope too. */
    val ancestors: Map<String, List<String>>,
    /** Every `fun` in the source set, keyed by bare name. */
    val functions: Map<String, List<FunctionSymbol>>,
    /** The same, keyed by file, so a body's token range can be read against its own file's tokens. */
    val functionsByFile: Map<String, List<FunctionSymbol>>,
    /** The innermost `class`/`object` each token of each file sits in, keyed by file name. */
    val scopeAt: Map<String, List<String>>,
    /** Every `class`/`object`/`interface` name the source set declares — what makes a qualifier resolvable. */
    val classifiers: Set<String>,
) {
    /** Whether an unqualified call to [name] at [at] in [fileName] could bind to a function this source set declares. */
    fun shadowed(fileName: String, name: String, at: Int): Boolean {
        if (name in topLevelShadows) return true
        return declares(scopeAt[fileName]?.getOrNull(at) ?: "", name, memberShadows)
    }

    /** Whether [scope] or one of its ancestors declares a member [name], against one of the two member maps. */
    private fun declares(scope: String, name: String, table: Map<String, Set<String>>): Boolean {
        if (scope.isEmpty()) return false
        if (name in table[scope].orEmpty()) return true
        return ancestors[scope].orEmpty().any { name in table[it].orEmpty() }
    }

    /** Whether a qualified `C.name(…)`, or a `this.name(…)` inside [scope], binds to a member this pass can read. */
    fun declaresMember(scope: String, name: String): Boolean = declares(scope, name, members)
}

fun buildOwnershipIndex(sources: List<File>, ancestors: Map<String, List<String>>): OwnershipIndex {
    val returns = HashMap<String, MutableList<String>>()
    val topLevelShadows = HashSet<String>()
    val memberShadows = HashMap<String, MutableSet<String>>()
    val topLevelFunctions = HashSet<String>()
    val members = HashMap<String, MutableSet<String>>()
    val functions = HashMap<String, MutableList<FunctionSymbol>>()
    val functionsByFile = LinkedHashMap<String, List<FunctionSymbol>>()
    val scopeAt = HashMap<String, List<String>>()
    val classifiers = HashSet<String>()
    val factoryNames = coveredMutableFactories.keys + refusedMutableFactories + ownedReadOnlyFactories.keys
    for (source in sources) {
        val text = source.readText()
        val tokens = tokenize(text, source.name, GeneratorReport()) ?: continue
        val scan = scanFunctions(text, tokens, source.name)
        scopeAt[source.name] = scan.scopeAt
        functionsByFile[source.name] = scan.functions
        var index = 0
        while (index < tokens.size) {
            val token = tokens[index]
            if (token.kind != TokKind.ID ||
                (token.text != "class" && token.text != "object" && token.text != "interface")
            ) {
                index++
                continue
            }
            val name = tokens.getOrNull(index + 1)
            if (name != null && name.kind == TokKind.ID) classifiers.add(name.text)
            index++
        }
        for (symbol in scan.functions) {
            functions.getOrPut(symbol.name) { ArrayList() }.add(symbol)
            if (symbol.returns != null) returns.getOrPut(symbol.name) { ArrayList() }.add(symbol.returns)
            if (symbol.scope.isEmpty()) {
                topLevelFunctions.add(symbol.name)
            } else {
                members.getOrPut(symbol.scope) { HashSet() }.add(symbol.name)
            }
            if (symbol.name in factoryNames) {
                if (symbol.scope.isEmpty()) {
                    topLevelShadows.add(symbol.name)
                } else {
                    memberShadows.getOrPut(symbol.scope) { HashSet() }.add(symbol.name)
                }
            }
        }
    }
    return OwnershipIndex(
        returns, topLevelShadows, memberShadows, topLevelFunctions, members, ancestors, functions, functionsByFile,
        scopeAt, classifiers,
    )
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

/** What one file gives the ownership pass: its text, tokens, declarations and functions. */
class FileAnalysis(
    val text: String,
    val tokens: List<Tok>,
    val names: NameIndex,
    val functions: List<FunctionSymbol>,
)

/** What the creation pass decided about one file: the edits, and the sites it made owning. */
class CreationPass(
    val edits: List<SourceEdit>,
    /** Token index of the *head* of every call this pass rewrote into an owning construction. */
    val ownedCalls: Set<Int>,
    /** `=` token index of every declaration or assignment whose right-hand side it rewrote. */
    val ownedEquals: Set<Int>,
    /** Token index of an argument's first token → the callee's declared parameter type. */
    val argumentTypes: Map<Int, String>,
    /**
     * Zero-based lines this pass already refused.
     *
     * [writeRefusals] reads it so one line is not reported twice: `pack = Fake.listOf()` is refused here because the
     * call cannot be attributed to a binding, and Rule II would refuse the same line again because the value is not
     * proven. The first message is the one that names what to change.
     */
    val refusedLines: Set<Int>,
)

/**
 * Where a call spelling actually binds.
 *
 * This is the question the pass used to skip. `listOf` is a *name*, not a function: `object Fake { fun listOf():
 * List<RefCounted> = rawFactory<RefCounted>() }` puts a second `listOf` in the same file, and `pack = Fake.listOf()`
 * binds to that one — a raw `ArrayList` behind a read-only type. Reading the spelling and not the binding is what let
 * it through, so every acceptance below goes through [resolveCall] first.
 */
enum class CallBinding {
    /** `kotlin.collections` — a name this pass can rewrite, because it knows what the answer is. */
    STDLIB,

    /** A `fun` this source set declares, whose *body* is what has to be read. */
    SOURCE,

    /** Both a stdlib builder and a declaration of this source set could be meant, so neither can be assumed. */
    AMBIGUOUS,

    /** Something outside this source set: a member of an unknown receiver, an import of another package. */
    UNRESOLVED,
}

/** The head token and the dotted qualifier of the call whose name token is at [at], or null when it is not a call. */
fun callHead(tokens: List<Tok>, at: Int): Pair<Int, String>? {
    if (!isConstruction(tokens, at)) return null
    var head = at
    val qualifier = ArrayList<String>()
    while (head - 2 >= 0 && tokens[head - 1].text == "." && tokens[head - 2].kind == TokKind.ID) {
        head -= 2
        qualifier.add(0, tokens[head].text)
    }
    return head to qualifier.joinToString(".")
}

/** The `(` of the call whose name token is at [at], or -1. */
fun callParen(tokens: List<Tok>, at: Int): Int {
    var next = at + 1
    if (next < tokens.size && tokens[next].text == "<") next = pastAngleGroup(tokens, next)
    return if (next < tokens.size && tokens[next].text == "(") next else -1
}

/**
 * The token index of the **name** of the call an expression starting at [from] is, or null when it is not a call.
 *
 * [callHead] reads a call from its name backwards, so an expression that starts at its qualifier —
 * `TmpFakeQualified.listOf()` — has to have its name found first: a run of `ID (. ID)*` followed by an optional
 * `<…>` and a `(`. Without this the pass cannot resolve a qualified call at all, which is how `Fake.listOf()` came to
 * be accepted on its spelling instead of on its binding.
 */
fun calleeNameAt(tokens: List<Tok>, from: Int): Int? {
    if (from < 0 || from >= tokens.size || tokens[from].kind != TokKind.ID) return null
    var at = from
    while (at + 2 < tokens.size && tokens[at + 1].text == "." && tokens[at + 2].kind == TokKind.ID) at += 2
    return if (callParen(tokens, at) >= 0) at else null
}

/**
 * Which of the four [CallBinding]s a call site means.
 *
 * Kotlin's own order, as far as a token pass can read it: an `import … as x` decides `x(…)`; a qualifier decides a
 * member call, and only `kotlin.collections` (or an alias of it) is the stdlib; an unqualified name that this source
 * set declares a **top-level** `fun` under is ambiguous, because a same-package declaration and a default import are
 * both in scope; and an unqualified name declared only as a *member* of some classifier is ambiguous exactly inside
 * that classifier, which is what keeps `object Fake { fun listOf() … }` from poisoning the `listOf()` two
 * declarations above it.
 */
fun resolveCall(
    fileName: String,
    names: NameIndex,
    index: OwnershipIndex,
    name: String,
    qualifier: String,
    at: Int,
): CallBinding {
    val builders = coveredMutableFactories.keys + refusedMutableFactories + ownedReadOnlyFactories.keys
    val aliased = names.aliases[name]
    if (qualifier.isEmpty()) {
        if (aliased != null) {
            val target = aliased.substringAfterLast(".")
            return if (aliased == "$factoryPackage.$target" && target in builders) {
                CallBinding.STDLIB
            } else {
                CallBinding.UNRESOLVED
            }
        }
        if (index.shadowed(fileName, name, at)) return CallBinding.AMBIGUOUS
        // Only a **top-level** `fun` is in scope at an unqualified call site. A member of some other classifier is
        // not, and counting it anyway is what let one file's `object Fake { fun listOf() }` decide the `listOf()` in
        // every other file.
        return if (name in index.topLevelFunctions) CallBinding.SOURCE else CallBinding.STDLIB
    }
    if (qualifier == factoryPackage) return CallBinding.STDLIB
    val first = qualifier.substringBefore(".")
    names.aliases[first]?.let { return if (it == factoryPackage) CallBinding.STDLIB else CallBinding.UNRESOLVED }
    // A qualified call binds to a member this pass can read a body for, or it does not bind to anything it can
    // attribute: `Child.f()` where `f` is inherited from a base outside the source set is the second case, and
    // guessing is how a raw container gets installed behind an export.
    val scope = if (first == "this" || first == "super") {
        index.scopeAt[fileName]?.getOrNull(at) ?: ""
    } else {
        first
    }
    if (first == "this" || first == "super" || first in index.classifiers) {
        return if (index.declaresMember(scope, name)) CallBinding.SOURCE else CallBinding.UNRESOLVED
    }
    return CallBinding.UNRESOLVED
}

/** The first token index of each argument of the call whose `(` is at [open]. */
fun argumentSpans(tokens: List<Tok>, open: Int): List<Int> {
    val close = pastGroup(tokens, open)
    val args = ArrayList<Int>()
    if (open + 1 >= close || tokens[open + 1].text == ")") return args
    args.add(open + 1)
    var depth = 0
    var angles = 0
    var at = open + 1
    while (at < close - 1) {
        val token = tokens[at]
        if (token.kind == TokKind.PUNCT) {
            when (token.text) {
                "(", "[", "{" -> depth++
                ")", "]", "}" -> depth--
                // A comma inside a type-argument list separates type arguments, not call arguments.
                "<" -> if (tokens[at - 1].kind == TokKind.ID) angles++
                ">" -> if (angles > 0) angles--
                "," -> if (depth == 0 && angles == 0) args.add(at + 1)
            }
        }
        at++
    }
    return args
}

/**
 * The creation pass for one script source: every edit that makes a `RefCounted`-bearing container an **owning** one
 * at the point it comes into existence, and every refusal that stops a build where one could exist without being
 * owned.
 *
 * **What it reads, and why that is enough.** Three rules, each answered from a declaration or a resolved binding
 * rather than from inference:
 *
 *  * *Creation.* A covered factory call, or a stdlib read-only factory call, whose effective type names a
 *    `RefCounted` element is rewritten to [godot.binding.OwnedContainers]; a spelling in [refusedMutableFactories] at
 *    the same effective type is refused. The effective type is the call's own `<…>` argument, else the annotation on
 *    the declaration or assignment the call initialises, else the declared parameter type at a call site that passes
 *    it, else the declared answer of the function whose body it is — so `mutableListOf<Long>()`,
 *    `ArrayList<String>(4)` and `val xs: ArrayList<Long> = arrayListOf()` are all left exactly as the author wrote
 *    them, with their types and their call binding.
 *  * *Binding.* Only a call [resolveCall] answers [CallBinding.STDLIB] for is rewritten. `Fake.listOf()` in a source
 *    set that declares `object Fake { fun listOf() … }` is that member and is left alone — rewriting it would change
 *    what the expression means, and accepting it would be the hole this pass exists to close.
 *  * *Declaration.* Every `val`/`var`, parameter or function return whose declared type is a mutable container of
 *    `RefCounted` has to be created by such a rewritten call ([scanNames] collects them, Rule I below enforces them).
 *
 * Writes to a reference-bearing container export are **not** decided here: whether a value is owning is a question
 * about more than one file, so [Provenance] answers it for the whole source set and [writeRefusals] reports it.
 */
fun creationEdits(
    file: FileAnalysis,
    fileName: String,
    index: OwnershipIndex,
    report: GeneratorReport,
): CreationPass {
    val text = file.text
    val tokens = file.tokens
    val names = file.names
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
    val argumentTypes = argumentTypesOf(file, fileName, index)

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

    /** The innermost function whose body contains [at], or null. */
    fun enclosingFunction(at: Int): FunctionSymbol? =
        file.functions.filter { it.bodyStart in 0..at && at < it.bodyEnd }.minByOrNull { it.bodyEnd - it.bodyStart }

    /**
     * The declared type a call at [at] is being used as.
     *
     * Four sources, nearest first: the call's own `<…>` argument; the annotation on the declaration or assignment it
     * initialises; the callee's declared parameter type when the call *is* an argument (`kotlin_set_pack(listOf(x))`
     * has no annotation of its own, and without this the argument would be unattributable and the call site refused);
     * and the declared answer of the function whose body it is, when the call is that body or a `return` operand —
     * `fun wrapper(): List<RefCounted> = listOf()` carries its type on the head, not on the call.
     */
    fun effectiveType(at: Int): Pair<String?, String?> {
        val element = explicitElementType(text, tokens, at)
        val equals = enclosingEquals(at)
        var declared = if (equals >= 0) names.equalsType[equals] else null
        if (declared == null) declared = argumentTypes[at]
        if (declared == null) {
            val enclosing = enclosingFunction(at)
            if (enclosing != null && enclosing.returns != null) {
                val answers = (enclosing.expressionBody && at == enclosing.bodyStart) ||
                    (tokens.getOrNull(at - 1)?.text == "return")
                if (answers) declared = enclosing.returns
            }
        }
        return (declared?.let { declaredHead(it) }) to (element ?: declared?.let {
            if (it.contains("<")) declaredElementType(it).removeSuffix("?") else null
        })
    }

    val edits = ArrayList<SourceEdit>()
    val ownedCalls = HashSet<Int>()
    val ownedEquals = HashSet<Int>()
    val refusedLines = HashSet<Int>()

    /** Report a refusal and remember its line, so Rule II does not report the same line a second time. */
    fun refuse(line: Int, message: String) {
        refusedLines.add(line)
        report.add(fileName, line, message)
    }

    fun refuseRemedy(): String =
        "Declare the value as `MutableList<RefCounted>`/`MutableMap<String, RefCounted>` built with " +
            coveredMutableFactories.keys.joinToString("/") + ", or as `List<RefCounted>`/`Map<String, RefCounted>` " +
            "built with " + ownedReadOnlyFactories.keys.joinToString("/") + " — both are rewritten into an owning " +
            "container whose every mutation takes and gives back the element's reference."

    for (at in tokens.indices) {
        val token = tokens[at]
        if (token.kind != TokKind.ID) continue
        val aliased = names.aliases[token.text]?.substringAfterLast(".")
        val factory = when {
            token.text in coveredMutableFactories -> token.text
            token.text in refusedMutableFactories -> token.text
            token.text in ownedReadOnlyFactories -> token.text
            aliased != null && (aliased in coveredMutableFactories || aliased in refusedMutableFactories ||
                aliased in ownedReadOnlyFactories) -> aliased
            else -> null
        } ?: continue

        // `::mutableListOf` hands out a builder the rewrite cannot follow: whatever invokes it later produces a raw
        // container, and the invocation is not a spelling this pass can see.
        if (at > 0 && tokens[at - 1].text == "::") {
            refuse(
                token.line - 1,
                "`::${token.text}` is a reference to a container factory, so the container it builds is made at an " +
                    "invocation this pass cannot resolve. " + refuseRemedy(),
            )
            continue
        }
        if (at > 0 && tokens[at - 1].text == "fun") continue
        // A name in *type* position owes nothing: `private var xs: MutableList<RefCounted> = mutableListOf()` puts
        // `MutableList` in the annotation and the factory in the initializer, and only the second one builds a
        // container. Without this the annotation itself would read as a refused construction.
        if (!isConstruction(tokens, at)) continue

        val head = callHead(tokens, at) ?: continue
        val qualifiedBy = head.second
        if (qualifiedBy.isNotEmpty() && qualifiedBy != factoryPackage) {
            // A member or extension of `qualifiedBy`, not the stdlib factory. Rewriting it would change what the
            // expression means, and refusing it here would refuse ordinary Kotlin — [Provenance] is what catches one
            // of these if it can reach a reference-bearing export.
            continue
        }
        val binding = resolveCall(fileName, names, index, token.text, qualifiedBy, at)
        if (binding == CallBinding.AMBIGUOUS) {
            val (head0, element0) = effectiveType(at)
            if (element0 != null && isReferenceElement(element0)) {
                refuse(
                    token.line - 1,
                    "`${token.text}` is both a stdlib container builder and a function this source set declares" +
                        (if (head0 != null) " (and here it would build a `$head0<RefCounted>`)" else "") +
                        ", so a call site cannot be attributed to one of them. Rename your own function, or write " +
                        "`$factoryPackage.${factory}` to mean the stdlib one — the qualified spelling is resolved " +
                        "and rewritten.",
                )
            }
            continue
        }
        if (binding != CallBinding.STDLIB) continue

        val (declaredHeadName, element) = effectiveType(at)
        if (element == null || !isReferenceElement(element)) continue
        val covered = ownedReplacement(factory)
        if (covered == null) {
            refuse(
                token.line - 1,
                "`${token.text}` here builds a mutable container of `$element`, which the ownership rewrite cannot " +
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
            // widened, so nothing downstream can be told whether the object it holds owns its elements.
            val why = if (declaredHeadName in mutableContainerNames) {
                "builds a `$declaredHeadName<…RefCounted…>`, and the owning replacement answers " +
                    "${heads.joinToString("/")} — rewriting the call would break the declared type, which is " +
                    "exactly the standard-Kotlin regression this pass must not cause."
            } else {
                "builds a container of `RefCounted` that is then widened to `$declaredHeadName`, which does " +
                    "not name a container at all, so nothing downstream can be told whether the object it holds owns " +
                    "its elements."
            }
            refuse(token.line - 1, "`${token.text}` here $why " + refuseRemedy())
            continue
        }
        edits.add(SourceEdit(tokens[head.first].start, tokens[at].end - tokens[head.first].start, covered))
        ownedCalls.add(head.first)
        val equals = enclosingEquals(at)
        if (equals >= 0) {
            ownedEquals.add(equals)
            // `private var alias = mutableListOf<RefCounted>()` carries its type in the call, not in an annotation, so
            // without this the declaration would be untyped as far as [Provenance] is concerned and `pack = alias`
            // refused — a false positive on the exact shape the rewrite owns. The family is the factory's, and the
            // element is the one this branch was taken for.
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
        refuse(
            declaration.token.line - 1,
            "the ${declaration.kind} `${declaration.name}: ${declaration.type}` is a mutable container of " +
                "`RefCounted` that nothing owns: its elements would have no reference taken when it is added to and " +
                "none given back when it is removed from, which is the dangling window " +
                "`godot.binding.OwnedContainers` exists to close. " + refuseRemedy(),
        )
    }
    return CreationPass(edits, ownedCalls, ownedEquals, argumentTypes, refusedLines)
}

/**
 * The declared parameter type behind each argument position of each call to a function this source set declares.
 *
 * An argument has no annotation of its own, so without this `kotlin_set_pack(listOf(gradient))` would be
 * unattributable: the pass could neither rewrite the `listOf` nor prove the value owning, and a legal call would be
 * refused. Where several declarations share the name they have to agree on the type at that position, because a
 * token pass cannot pick an overload.
 */
fun argumentTypesOf(file: FileAnalysis, fileName: String, index: OwnershipIndex): Map<Int, String> {
    val found = HashMap<Int, String>()
    val tokens = file.tokens
    for (at in tokens.indices) {
        val token = tokens[at]
        if (token.kind != TokKind.ID) continue
        val head = callHead(tokens, at) ?: continue
        if (resolveCall(fileName, file.names, index, token.text, head.second, at) != CallBinding.SOURCE) continue
        val symbols = index.functions[token.text] ?: continue
        val open = callParen(tokens, at)
        if (open < 0) continue
        for ((position, argument) in argumentSpans(tokens, open).withIndex()) {
            val types = symbols.mapNotNull { it.parameterTypes.getOrNull(position) }.distinct()
            if (types.size == 1) found[argument] = types[0]
        }
    }
    return found
}

/**
 * The source text of an expression with its whitespace runs collapsed, for quoting inside a refusal.
 *
 * A refusal is printed as `file:line: message` and read back one line at a time, so an expression Kotlin continues
 * onto a following line — `mutableListOf<RefCounted>()\n    .also { … }` — has to be quoted without the newline it was
 * written with.
 */
fun oneLine(text: String): String = text.trim().split(Regex("\\s+")).joinToString(" ")

/** The exclusive end of the expression starting at [from]: a statement boundary at depth zero. */
fun expressionEnd(tokens: List<Tok>, from: Int): Int {
    if (from >= tokens.size) return from
    var depth = 0
    var at = from
    while (at < tokens.size) {
        val token = tokens[at]
        // A newline ends a statement unless what follows cannot start one. Kotlin reads a `.` at the head of a line as
        // a continuation — `pack = mutableListOf<RefCounted>()\n    .toMutableList()` is one expression whose value is
        // the suffix's answer — so stopping there would prove the first line and install the second one's.
        //
        // This is read *before* the bracket below is counted, so the depth is the one the token sits **in**: a group
        // written across lines — `.also {\n    it.addAll(source)\n}` — closes with a `}` that is on a line of its own,
        // and after the decrement the depth would read zero and end the expression one token early, inside the lambda.
        // Every multiline braced write would then look like a tail nothing can account for and be refused, which is a
        // rule against ordinary formatting rather than against an unproven value.
        if (depth == 0 && at > from && token.line > tokens[at - 1].line && token.text != "." && token.text != "?.") {
            return at
        }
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
        at++
    }
    return tokens.size
}

/**
 * Which expressions in the source set this pass can **prove** answer an owning container of `RefCounted`.
 *
 * The proof is a fixpoint over two mutually recursive facts, and it is the answer to "resolve the real value source
 * rather than the declared type":
 *
 *  * a *name* is owning when every write to it — its declaration initializer, every assignment, and every caller's
 *    argument where it is a parameter — is an owning expression;
 *  * a *function* is owning when every value its body answers is an owning expression.
 *
 * `fun <T> rawFactory(): MutableList<T> = mutableListOf<T>()` is not owning: its element type is `T`, not
 * `RefCounted`, so the creation pass never rewrites it and the object it answers is a raw `ArrayList`. Therefore
 * `object Fake { fun listOf(): List<RefCounted> = rawFactory<RefCounted>() }` is not owning either — its declared
 * `List<RefCounted>` answer says nothing about the object behind it — and therefore `pack = Fake.listOf()` is refused
 * at the line rather than installed. A **generic helper stays legal**: it is ordinary Kotlin the pass does not touch,
 * and `pack = mutableListOf<RefCounted>()` handed to `fun <T> append(xs: List<T>, v: T)` still goes through
 * [godot.binding.OwnedContainers]' hooks, because the object is an `OwnedList` and `as MutableList` reaches them.
 *
 * Both facts only ever grow, so the iteration is monotone and stops. A name written `x = x` needs the cycle broken:
 * [owningNames] requires at least one write proven *without* assuming the name, and every write proven *with* it.
 *
 * A name is keyed by the **scope that declares it** ([scopeChain]), never by its spelling: `items` is the
 * `List<RefCounted>` parameter of `kotlin_set_pack` in `export_holder.kt` and a `List<Long>` parameter of eighteen
 * unrelated functions in `array_store.kt`, and joining those two into one fact refuses a real export write for a
 * reason that has nothing to do with it. Where no enclosing scope declares the name — a property inherited from a base
 * class in another file, a top-level `val` read from a second file — [everyKeyOwning] requires every declaration of
 * that spelling to be proven, which is the conservative answer.
 */
class Provenance(
    private val files: Map<String, FileAnalysis>,
    private val creation: Map<String, CreationPass>,
    private val index: OwnershipIndex,
    /** Method names the engine can dispatch, whose container parameters the binding itself marshals. */
    private val engineMethods: Set<String>,
) {
    /** One route by which a bare name gets a value. */
    private class Write(
        val fileName: String,
        /** The token the value starts at, or -1 for a declaration with no initializer. */
        val from: Int,
        /** `+=`/`-=`: the value is `plus`/`minus`'s answer, a fresh raw container nobody created here. */
        val compound: Boolean,
        /** The function this write is a parameter of, or null for a variable. */
        val parameter: FunctionSymbol?,
        val position: Int,
    )

    /** `owner|name` → the declarations of that function. An owner is the classifier, or "" for a top-level `fun`. */
    private val functionGroups = HashMap<String, MutableList<FunctionSymbol>>()
    private val owningFunctions = HashSet<String>()
    private val owningNames = HashSet<String>()
    private val visiting = HashSet<String>()
    /** Scope key → every route into that name. The key is the scope, not the spelling; see [scopeChain]. */
    private val writes = HashMap<String, MutableList<Write>>()
    private val callSites = HashMap<String, MutableList<Pair<String, Int>>>()
    private val tokenPositions = HashMap<String, HashMap<Tok, Int>>()
    /** The `=` tokens that belong to a declaration in a file, so an assignment scan does not count them twice. */
    private val declarationEquals = HashMap<String, HashSet<Int>>()

    init {
        for (symbols in index.functions.values) {
            for (symbol in symbols) {
                functionGroups.getOrPut("${symbol.scope}|${symbol.name}") { ArrayList() }.add(symbol)
            }
        }
        collect()
        var changed = true
        var rounds = 0
        while (changed && rounds <= writes.size + functionGroups.size) {
            changed = false
            rounds++
            for ((name, routes) in writes) {
                if (name in owningNames) continue
                // A name with no route this pass can read has no proof; a name whose only route is itself has none
                // either, which is what `basis` separates from `closed`.
                val basis = routes.any { routeOwning(it, null) }
                val closed = routes.isNotEmpty() && routes.all { routeOwning(it, name) }
                if (basis && closed) {
                    owningNames.add(name)
                    changed = true
                }
            }
            for ((key, symbols) in functionGroups) {
                if (key in owningFunctions) continue
                if (symbols.all { answersOwning(it) }) {
                    owningFunctions.add(key)
                    changed = true
                }
            }
        }
    }

    /** The token index [token] sits at, so a declaration's scope is read where it is declared. */
    private fun positionOf(fileName: String, token: Tok): Int =
        tokenPositions.getOrPut(fileName) {
            val positions = HashMap<Tok, Int>()
            files[fileName]?.tokens?.forEachIndexed { at, it -> positions[it] = at }
            positions
        }[token] ?: -1

    /**
     * The scopes enclosing token [at], innermost first: every function body it sits in, then its classifier.
     *
     * A name is keyed by the scope that declares it rather than by its spelling, because `items` is a
     * `List<RefCounted>` parameter of `kotlin_set_pack` in `export_holder.kt` and a `List<Long>` parameter of
     * eighteen unrelated functions in `array_store.kt`. Keyed by spelling, those eighteen decide what the first one
     * may be assigned, and a real export write is refused for a reason that has nothing to do with it.
     */
    private fun scopeChain(fileName: String, at: Int): List<String> {
        if (at < 0) return emptyList()
        val file = files[fileName] ?: return emptyList()
        val enclosing = ArrayList<Pair<Int, String>>()
        file.functions.forEachIndexed { position, symbol ->
            if (symbol.bodyStart >= 0 && at >= symbol.bodyStart && at < symbol.bodyEnd) {
                enclosing.add(symbol.bodyStart to "$fileName#$position")
            }
        }
        // A nested function's body starts inside its enclosing one's, so the largest start is the innermost body.
        enclosing.sortByDescending { it.first }
        val chain = ArrayList<String>(enclosing.size + 1)
        enclosing.forEach { chain.add(it.second) }
        chain.add("$fileName#${index.scopeAt[fileName]?.getOrNull(at) ?: ""}")
        return chain
    }

    /** The key a declaration at [at] is registered under: the innermost scope the declaration sits in. */
    private fun declaringKey(fileName: String, at: Int, name: String): String =
        "${scopeChain(fileName, at).firstOrNull() ?: ""}|$name"

    /**
     * The key a *use* of [name] at token [at] resolves to, or null when no enclosing scope declares it.
     *
     * Null does not mean unowned: a property inherited from a base class in another file is written here and declared
     * there, and [everyKeyOwning] answers for that case instead.
     */
    private fun resolvedKey(fileName: String, at: Int, name: String): String? =
        scopeChain(fileName, at).firstOrNull { "$it|$name" in writes }?.let { "$it|$name" }

    /** Whether every scope in the source set that declares [name] is proven — the answer for a name declared elsewhere. */
    private fun everyKeyOwning(name: String): Boolean {
        val keys = writes.keys.filter { it.substringAfterLast('|') == name }
        return keys.isNotEmpty() && keys.all { it in owningNames }
    }

    /**
     * Every route by which a name gets a value, and every call site of every function this source set declares.
     *
     * Declarations and parameters are registered first so an assignment anywhere in the source set resolves to the
     * key of the name it writes — `pack = listOf()` inside a member function is a route into the *property* `pack`,
     * not into a separate name that happens to share its spelling and its file.
     */
    private fun collect() {
        for ((fileName, file) in files) {
            for (declaration in file.names.declarations) {
                if (declaration.kind != "variable") continue
                val at = positionOf(fileName, declaration.token)
                val key = declaringKey(fileName, at, declaration.name)
                if (declaration.equalsIndex < 0) {
                    writes.getOrPut(key) { ArrayList() }.add(Write(fileName, -1, false, null, 0))
                    continue
                }
                writes.getOrPut(key) { ArrayList() }.add(Write(fileName, declaration.initializerIndex, false, null, 0))
            }
            file.functions.forEachIndexed { position, symbol ->
                val key = "$fileName#$position"
                symbol.parameterNames.forEachIndexed { index, name ->
                    writes.getOrPut("$key|$name") { ArrayList() }.add(Write(fileName, -1, false, symbol, index))
                }
            }
        }
        for ((fileName, file) in files) {
            val tokens = file.tokens
            for (at in tokens.indices) {
                val token = tokens[at]
                if (token.kind != TokKind.PUNCT) continue
                val target = tokens.getOrNull(at - 1)
                if (target == null || target.kind != TokKind.ID) continue
                val before = tokens.getOrNull(at - 2)
                val namedArgument = before != null && (before.text == "(" || before.text == ",")
                when (token.text) {
                    "=" -> {
                        if (namedArgument || at in declarationEqualsOf(fileName)) continue
                        val key = resolvedKey(fileName, at - 1, target.text) ?: declaringKey(fileName, at - 1, target.text)
                        writes.getOrPut(key) { ArrayList() }.add(Write(fileName, at + 1, false, null, 0))
                    }

                    "+=", "-=" ->
                        if (!namedArgument) {
                            val key = resolvedKey(fileName, at - 1, target.text)
                                ?: declaringKey(fileName, at - 1, target.text)
                            writes.getOrPut(key) { ArrayList() }.add(Write(fileName, -1, true, null, 0))
                        }
                }
            }
            for (at in tokens.indices) {
                val token = tokens[at]
                if (token.kind != TokKind.ID) continue
                // A declaration's own head is not a call: `fun kotlin_set_pack(items: List<RefCounted>)` has a paren
                // group that would otherwise read as an argument list this function is called with.
                if (tokens.getOrNull(at - 1)?.text == "fun") continue
                // Only the *start* of the expression: `Fake.listOf()` would otherwise also record at `listOf`.
                if (tokens.getOrNull(at - 1)?.text == ".") continue
                val call = resolveAt(fileName, at) ?: continue
                if (call.binding != CallBinding.SOURCE) continue
                callSites.getOrPut("${call.owner}|${call.name}") { ArrayList() }.add(fileName to call.open)
            }
        }
    }

    private fun declarationEqualsOf(fileName: String): HashSet<Int> = declarationEquals.getOrPut(fileName) {
        val equals = HashSet<Int>()
        files[fileName]?.names?.declarations?.forEach { if (it.equalsIndex >= 0) equals.add(it.equalsIndex) }
        equals
    }

    private fun routeOwning(write: Write, assume: String?): Boolean = when {
        write.compound -> false
        write.parameter != null -> parameterOwning(write.parameter, write.position, assume)
        assume != null && write.from >= 0 && isSelfReference(write.fileName, write.from, assume) -> true
        else -> owning(write.fileName, write.from, assume)
    }

    /** Whether the expression at [from] is exactly the name [assume] — the `x = x` route a fixpoint has to break. */
    private fun isSelfReference(fileName: String, from: Int, assume: String): Boolean {
        val tokens = files[fileName]?.tokens ?: return false
        if (from < 0 || from >= tokens.size || tokens[from].kind != TokKind.ID) return false
        if (expressionEnd(tokens, from) - from != 1) return false
        return resolvedKey(fileName, from, tokens[from].text) == assume
    }

    /** Whether the expression starting at [from] in [fileName] is one this pass can prove answers an owning container. */
    fun owning(fileName: String, from: Int, assume: String? = null): Boolean {
        val key = "$fileName#$from"
        if (key in visiting) return false
        val file = files[fileName] ?: return false
        val tokens = file.tokens
        if (from < 0 || from >= tokens.size) return false
        visiting.add(key)
        try {
            val primary = primaryEnd(fileName, from)
            if (primary <= from) return false
            val end = effectiveEnd(fileName, expressionEnd(tokens, from), primary)
            if (primary > end) return false
            val first = tokens[from]
            if (first.kind != TokKind.ID) return false
            // What gets installed is the value of the **whole** expression, and an expression answers its last
            // operation. `mutableListOf<RefCounted>() + rawFactory<RefCounted>()` starts with a container this pass
            // made owning and answers `plus`'s fresh raw copy, so proving the call it starts with proves nothing about
            // the value behind the export. Either the primary is the whole expression, or everything after it answers
            // the primary itself.
            if (primary != end && !receiverReturningTail(fileName, primary, end)) return false
            if (primary - from == 1) {
                val key = resolvedKey(fileName, from, first.text)
                if (key != null) return key == assume || key in owningNames
                // No enclosing scope declares it: a property inherited from a base class in another file, or a
                // top-level name used from a second file. Only every declaration of that spelling can answer for it.
                if (assume != null && assume.substringAfterLast('|') == first.text) return true
                return everyKeyOwning(first.text)
            }
            val call = resolveAt(fileName, from) ?: return false
            if (call.head in (creation[fileName]?.ownedCalls ?: emptySet())) return true
            return call.binding == CallBinding.SOURCE && "${call.owner}|${call.name}" in owningFunctions
        } finally {
            visiting.remove(key)
        }
    }

    /**
     * Just past the *primary* the expression at [from] starts with — the whole of its first call, or the single name it
     * is — or -1 when [from] does not start a primary this pass can read.
     *
     * The primary is what [resolveAt] attributes, so the two have to agree on the extent: `TmpFake.listOf()` is one
     * primary whose head is the qualifier, and `xs.filter { … }` is the primary `xs` followed by a suffix this pass
     * cannot attribute at all.
     */
    private fun primaryEnd(fileName: String, from: Int): Int {
        val tokens = files[fileName]?.tokens ?: return -1
        if (from >= tokens.size || tokens[from].kind != TokKind.ID) return -1
        // Not a call: a bare name, or the head of a dotted access. Either way the primary is the one token, and what
        // follows it is a tail [receiverReturningTail] has to account for.
        val name = calleeNameAt(tokens, from) ?: return from + 1
        val open = callParen(tokens, name)
        if (open < 0) return -1
        val close = pastGroup(tokens, open)
        return if (close <= open + 1) -1 else close
    }

    /**
     * [end] extended past a boundary that fell inside the primary's own type arguments.
     *
     * `styles = kotlin.collections.mutableMapOf<String, RefCounted>()` carries a comma at bracket depth zero, which is
     * where [expressionEnd] reads a statement boundary — except that this one is between `<` and `>`, so the boundary
     * lands in the middle of the call and the primary does not fit inside it. The primary is authoritative about its own
     * extent, and what follows it is re-read from there: the same shape with `+ tmpRawTail<…>()` after the call still
     * has a tail, and is still refused.
     */
    private fun effectiveEnd(fileName: String, end: Int, primary: Int): Int {
        val tokens = files[fileName]?.tokens ?: return end
        var limit = end
        while (limit < primary && limit + 1 < tokens.size) {
            val next = expressionEnd(tokens, limit + 1)
            if (next <= limit) break
            limit = next
        }
        return limit
    }

    /**
     * Whether every token from [at] to [end] is a suffix that answers its receiver, so the primary is still the value.
     *
     * Only [receiverReturningSuffixes] qualify, and only while this source set declares no function of its own under
     * either name — a member or extension `also` here would shadow the stdlib one, and then the answer is that body's,
     * which is exactly the by-spelling assumption [resolveCall] exists to avoid. A suffix whose lambda can *leave*
     * early does not answer its receiver either, which is [tailEscape]'s business.
     */
    private fun receiverReturningTail(fileName: String, at: Int, end: Int): Boolean {
        if (tailEscape(fileName, at, end) != null) return false
        val tokens = files[fileName]?.tokens ?: return false
        var cursor = at
        while (cursor < end) {
            if (tokens[cursor].text != ".") return false
            val name = cursor + 1
            if (name >= end || tokens[name].kind != TokKind.ID) return false
            if (tokens[name].text !in receiverReturningSuffixes) return false
            if (index.functions[tokens[name].text] != null) return false
            val open = name + 1
            if (open >= end || (tokens[open].text != "(" && tokens[open].text != "{")) return false
            val close = pastGroup(tokens, open)
            if (close <= open + 1 || close > end) return false
            cursor = close
        }
        return true
    }

    /**
     * The first `return` in the tail from [at] to [end] that does **not** answer the receiver-returning suffix whose
     * lambda holds it, as that token's index and the suffix it escapes — or null when the tail has no such `return`
     * (which includes a tail this pass cannot read as suffixes at all; [receiverReturningTail] answers that separately).
     *
     * `also`/`apply` answer their receiver only when their lambda runs to the end. A **bare** `return` inside it is a
     * *non-local* return out of the enclosing `fun` in standard Kotlin — that is why it compiles at all, since only an
     * `inline` parameter accepts one — so
     *
     * ```
     * fun escapedFactory(): List<RefCounted> {
     *     return mutableListOf<RefCounted>().also { return rawFactory<RefCounted>() }
     * }
     * ```
     *
     * never hands out the container the creation pass made owning: the value that leaves is the lambda's raw one.
     * Reading the receiver through such a suffix is a wrong accept, and it is one no amount of type reading catches,
     * because the declared return type `List<RefCounted>` is satisfied by both values.
     *
     * A `return@also`/`return@apply`, or one labeled with a label the author wrote on *this* suffix's own lambda,
     * answers the suffix and is let through. A label belonging to some outer lambda escapes exactly as a bare `return`
     * does, and is refused rather than resolved: which function it leaves is a scope question this pass does not have
     * to answer in order to know the receiver is not the value.
     */
    private fun tailEscape(fileName: String, at: Int, end: Int): Pair<Int, String>? {
        val tokens = files[fileName]?.tokens ?: return null
        var cursor = at
        while (cursor < end) {
            if (tokens[cursor].text != ".") return null
            val name = cursor + 1
            if (name >= end || tokens[name].kind != TokKind.ID) return null
            val suffix = tokens[name].text
            if (suffix !in receiverReturningSuffixes) return null
            val open = name + 1
            if (open >= end || (tokens[open].text != "(" && tokens[open].text != "{")) return null
            val close = pastGroup(tokens, open)
            if (close <= open + 1 || close > end) return null
            // The suffix's own lambda: the trailing `{ … }`, or the one inside `also({ … })`. A suffix handed a
            // callable reference instead — `also(::dump)` — has no lambda body here to escape from.
            val brace = when {
                tokens[open].text == "{" -> open
                else -> (open + 1 until close).firstOrNull { tokens[it].text == "{" } ?: return null
            }
            val own =
                if (brace >= 2 && tokens[brace - 1].text == "@" && tokens[brace - 2].kind == TokKind.ID) {
                    tokens[brace - 2].text
                } else {
                    null
                }
            val allowed = if (own == null) setOf(suffix) else setOf(suffix, own)
            val escaped = escapingReturn(fileName, tokens, brace, pastGroup(tokens, brace), allowed)
            if (escaped >= 0) return escaped to suffix
            cursor = close
        }
        return null
    }

    /**
     * The index of a `return` inside the group `open…close` that leaves the lambda it sits in, or -1 when every
     * `return` in there is one [allowed] names — the labels this lambda and the ones enclosing it answer to.
     *
     * A nested lambda widens [allowed] by its own label, so `also { xs.forEach { return@forEach } }` is still a lambda
     * that runs to its end and still answers its receiver, while `also { return@someOuterLabel }` is not: which
     * function that label belongs to is a scope question this pass does not have to answer in order to know the
     * receiver is not the value. A lambda whose label this pass cannot read ([lambdaLabel] answers null) widens
     * nothing, so a `return@…` in it is refused rather than assumed local.
     */
    private fun escapingReturn(fileName: String, tokens: List<Tok>, open: Int, close: Int, allowed: Set<String>): Int {
        val last = close - 1
        var at = open + 1
        while (at < last) {
            val token = tokens[at]
            if (token.kind == TokKind.ID && token.text == "fun") {
                // A nested function's `return`s answer *it*; the lambda still runs to its end.
                val past = pastNestedFunction(fileName, tokens, at, last)
                at = if (past > at) past else at + 1
                continue
            }
            if (token.kind == TokKind.ID && token.text == "return" && at + 1 < last) {
                if (tokens[at + 1].text != "@") return at
                val label = if (at + 2 < tokens.size && tokens[at + 2].kind == TokKind.ID) tokens[at + 2].text else ""
                if (label !in allowed) return at
                at += 3
                continue
            }
            if (token.text == "{") {
                val inner = pastGroup(tokens, at)
                val label = lambdaLabel(tokens, at)
                val escaped = escapingReturn(fileName, tokens, at, inner, if (label == null) allowed else allowed + label)
                if (escaped >= 0) return escaped
                at = if (inner > at) inner else at + 1
                continue
            }
            at++
        }
        return -1
    }

    /** The label the lambda whose `{` sits at [at] answers to, or null when this pass cannot read one. */
    private fun lambdaLabel(tokens: List<Tok>, at: Int): String? = when {
        at >= 2 && tokens[at - 1].text == "@" && tokens[at - 2].kind == TokKind.ID -> tokens[at - 2].text
        at >= 1 && tokens[at - 1].kind == TokKind.ID -> tokens[at - 1].text
        else -> null
    }

    /**
     * Just past the nested function whose `fun` sits at [at], or [at] + 1 when what follows is not a shape this pass
     * can read as one.
     *
     * A nested function's `return`s answer *it*, not whatever encloses it, so both [answersOf] and [escapingReturn]
     * step over the whole of one — name, type arguments, parameters, return type and body — instead of reading its
     * tokens as part of the enclosing scope.
     */
    private fun pastNestedFunction(fileName: String, tokens: List<Tok>, at: Int, limit: Int): Int {
        val text = files[fileName]?.text ?: return at + 1
        var next = at + 1
        if (next < limit && tokens[next].kind == TokKind.ID) next++
        if (next < limit && tokens[next].text == "<") next = pastAngleGroup(tokens, next)
        if (next < limit && tokens[next].text == "(") next = pastGroup(tokens, next)
        if (next < limit && tokens[next].text == ":") {
            val read = readTypeAt(text, tokens, fileName, next + 1)
            if (read != null) next = read.second
        }
        return when {
            next >= limit -> next
            tokens[next].text == "=" -> expressionEnd(tokens, next + 1)
            tokens[next].text == "{" -> pastGroup(tokens, next)
            else -> next
        }
    }

    /**
     * A call this pass can attribute: where its head starts, the name it calls, whose member it is, the binding that
     * name has, and the `(` its arguments start after.
     */
    private class ResolvedCall(
        val head: Int,
        val name: String,
        /** The classifier the callee is a member of, or "" for a top-level `fun`. */
        val owner: String,
        val binding: CallBinding,
        val open: Int,
    )

    /**
     * The call an expression starting at [from] is, or null when it is not one this pass can attribute.
     *
     * The expression may start at its qualifier, so the name is found first ([calleeNameAt]) and read backwards from
     * there ([callHead]). A call whose receiver is a *value* — `alias.subList(0, alias.size)` — is left null on
     * purpose: what it answers is the receiver's business, and no binding of the name says anything about it. That is
     * kept apart from a qualified call on a classifier, `Fake.listOf()`, whose callee this source set declares and
     * whose body the fixpoint can read.
     */
    private fun resolveAt(fileName: String, from: Int): ResolvedCall? {
        val file = files[fileName] ?: return null
        val tokens = file.tokens
        val name = calleeNameAt(tokens, from) ?: return null
        val head = callHead(tokens, name) ?: return null
        val qualifier = head.second
        val first = qualifier.substringBefore(".")
        val attributable = qualifier.isEmpty() || qualifier == factoryPackage || first == "this" || first == "super" ||
            first in index.classifiers || file.names.aliases.containsKey(first)
        if (!attributable) return null
        val open = callParen(tokens, name)
        // An unqualified SOURCE call is a top-level `fun`; a member of the enclosing classifier would have been
        // ambiguous, and [resolveCall] answers that before this point.
        val owner = when {
            qualifier.isEmpty() || qualifier == factoryPackage -> ""
            first == "this" || first == "super" -> index.scopeAt[fileName]?.getOrNull(name) ?: ""
            else -> first
        }
        return ResolvedCall(
            head.first,
            tokens[name].text,
            owner,
            resolveCall(fileName, file.names, index, tokens[name].text, qualifier, name),
            open,
        )
    }

    /**
     * Every value [symbol]'s body answers: its expression body, or each `return` operand in it — **including the ones
     * inside a lambda**, which is where the control flow this pass has to read lives.
     *
     * A bare `return` inside a lambda is a *non-local* return out of the nearest enclosing `fun` in standard Kotlin
     * (it only compiles because the lambda goes to an `inline` parameter), so it is one of this body's answers exactly
     * like a top-level one: `return mutableListOf<RefCounted>().also { return rawFactory<RefCounted>() }` hands out the
     * lambda's raw list, never the receiver. Reading only the outermost `return` and then skipping its whole operand
     * expression — the shape this function used to have — is what let that through. `return@label` answers the lambda
     * it is labeled with and is not recorded; [escapingReturn] is the pass that has to prove such a lambda still
     * finishes, and a nested `fun`'s returns answer *it*, so [pastNestedFunction] steps over the whole of one.
     */
    private fun answersOf(symbol: FunctionSymbol): List<Int> {
        val file = files[symbol.fileName] ?: return emptyList()
        val tokens = file.tokens
        if (symbol.bodyStart < 0 || symbol.bodyEnd <= symbol.bodyStart) return emptyList()
        if (symbol.expressionBody) return listOf(symbol.bodyStart)
        val found = ArrayList<Int>()
        var at = symbol.bodyStart
        while (at < symbol.bodyEnd) {
            val token = tokens[at]
            if (token.kind == TokKind.ID && token.text == "fun") {
                val past = pastNestedFunction(symbol.fileName, tokens, at, symbol.bodyEnd)
                at = if (past > at) past else at + 1
                continue
            }
            if (token.kind == TokKind.ID && token.text == "return" && at + 1 < symbol.bodyEnd) {
                if (tokens[at + 1].text != "@") found.add(at + 1)
            }
            at++
        }
        return found
    }

    private fun answersOwning(symbol: FunctionSymbol): Boolean {
        val answers = answersOf(symbol)
        return answers.isNotEmpty() && answers.all { owning(symbol.fileName, it) }
    }

    /**
     * Whether a parameter can only ever be handed an owning container.
     *
     * Two sources, and both have to be closed. The engine marshals a declared `List<RefCounted>`/`Map<String,
     * RefCounted>` argument itself — `KotlinScriptMethods.refCountedListArg` builds an owning container rather than
     * the `ArrayList` `map { … }` used to answer — so a method the engine can dispatch has one source already proven.
     * Every call site inside the source set is the other, and each argument is an expression [owning] has to accept.
     * A **mutable** declared head is not this rule's business: Rule I already refuses the declaration.
     */
    private fun parameterOwning(symbol: FunctionSymbol, position: Int, assume: String?): Boolean {
        val type = symbol.parameterTypes.getOrNull(position) ?: return false
        if (!type.contains("<")) return false
        if (declaredHead(type) in mutableContainerNames) return false
        if (!isReferenceElement(declaredElementType(type).removeSuffix("?"))) return false
        val sites = callSites["${symbol.scope}|${symbol.name}"] ?: emptyList()
        val fromEngine = symbol.name in engineMethods
        if (!fromEngine && sites.isEmpty()) return false
        return sites.all { (fileName, open) ->
            val tokens = files[fileName]?.tokens ?: return@all false
            val argument = argumentSpans(tokens, open).getOrNull(position) ?: return@all false
            owning(fileName, argument, assume)
        }
    }

    /**
     * Why the expression starting at [from] is not proven, for the message that refuses a write of it.
     *
     * The reason is read rather than guessed: which of the four bindings the spelling has, and — for a function this
     * source set declares — what its body answers.
     */
    fun explain(fileName: String, from: Int): String {
        val file = files[fileName] ?: return "this pass cannot read the file it is in"
        val tokens = file.tokens
        if (from < 0 || from >= tokens.size) return "this pass cannot read the expression"
        val rawEnd = expressionEnd(tokens, from)
        val primary = primaryEnd(fileName, from)
        val end = if (primary > from) effectiveEnd(fileName, rawEnd, primary) else rawEnd
        val spelled = oneLine(file.text.substring(tokens[from].start, tokens[(end - 1).coerceAtLeast(from)].end))
        val first = tokens[from]
        if (first.kind != TokKind.ID) {
            return "`$spelled` is not an expression this pass can attribute to a container it made owning"
        }
        if (end - from == 1) {
            return "`$spelled` is a name whose value this pass cannot trace to a container it made owning — a name is " +
                "owning only when every route into it (its initializer, every assignment, and every caller's argument " +
                "where it is a parameter) is"
        }
        if (primary > from && primary < end) {
            val escape = tailEscape(fileName, primary, end)
            if (escape != null) {
                val (at, suffix) = escape
                val head = oneLine(file.text.substring(tokens[from].start, tokens[primary - 1].end))
                // `return@someLabel` is three tokens and carries no operand; a bare one's operand follows it.
                val last =
                    if (tokens[at + 1].text == "@") at + 2 else (expressionEnd(tokens, at + 1) - 1).coerceAtLeast(at)
                val escaped = oneLine(file.text.substring(tokens[at].start, tokens[last.coerceAtMost(end - 1)].end))
                return "`$spelled` is read through `.$suffix { … }`, but that suffix answers its receiver only when its " +
                    "lambda runs to the end and `$escaped` inside it leaves the enclosing function — in standard " +
                    "Kotlin a bare `return` in a lambda is a **non-local** return out of the nearest `fun`, and a " +
                    "`return@label` naming a lambda outside this one escapes the same way. The value installed would " +
                    "be that return's, not `$head`, so nothing here can prove it is a container this pass made owning"
            }
            if (!receiverReturningTail(fileName, primary, end)) {
                val head = oneLine(file.text.substring(tokens[from].start, tokens[primary - 1].end))
                val tail = oneLine(file.text.substring(tokens[primary].start, tokens[end - 1].end))
                return "`$spelled` is not the expression it starts with: `$head` is followed by `$tail`, and an " +
                    "expression answers its **last** operation — `plus`/`minus` copy element by element into a fresh " +
                    "raw container and `filter`/`map`/`toMutableList` build one, so a container this pass made owning " +
                    "to the left of it is not the value that would be installed. Only " +
                    receiverReturningSuffixes.joinToString("/") + ", which answer their receiver, are read through"
            }
        }
        val call = resolveAt(fileName, from)
        if (call == null) {
            // A call on a *value* — `alias.subList(0, alias.size)` — has no binding this pass can read: what it answers
            // is the receiver's business. A view shares the parent's storage and a copy answers a fresh one, and
            // neither is a container this pass created.
            val calls = (from until end).any { tokens[it].kind == TokKind.PUNCT && tokens[it].text == "(" }
            return if (calls) {
                "`$spelled` is a call on a receiver this pass did not create, so the container it answers came into " +
                    "existence somewhere else — a view such as `subList`/`filter`/`map` shares the receiver's storage " +
                    "and a copy answers a fresh raw one, and nothing here can say which of the two it is"
            } else {
                "`$spelled` is not a construction this pass can attribute to a container it made owning"
            }
        }
        return when (call.binding) {
            CallBinding.AMBIGUOUS ->
                "`$spelled` is both a stdlib container builder and a function this source set declares, so the call " +
                    "cannot be attributed to one of them"

            CallBinding.UNRESOLVED ->
                "`$spelled` binds outside this source set, so the container it answers was not made here and nothing " +
                    "can say whether it owns its elements"

            CallBinding.SOURCE -> {
                val symbols = functionGroups["${call.owner}|${call.name}"].orEmpty()
                val answers = symbols.mapNotNull { it.returns }.distinct()
                // Which of the body's answers is the unproven one, read rather than guessed: a body that answers a raw
                // container through a **non-local return** looks exactly like one that answers it directly, and the
                // author has to be pointed at the value, not at the declared type.
                val failed = symbols.flatMap { symbol ->
                    answersOf(symbol).filterNot { owning(symbol.fileName, it) }.map { symbol.fileName to it }
                }
                val detail = failed.mapNotNull { (file, at) ->
                    val toks = files[file]?.tokens ?: return@mapNotNull null
                    if (at < 0 || at >= toks.size) return@mapNotNull null
                    val last = (expressionEnd(toks, at) - 1).coerceAtLeast(at)
                    "`" + oneLine(files[file]?.text?.substring(toks[at].start, toks[last].end).orEmpty()) +
                        "` at $file:${toks[at].line}"
                }.distinct()
                "`${call.name}(…)` is a function this source set declares, and this pass could not prove every value " +
                    "its body answers is an owning container" +
                    (if (answers.isEmpty()) "" else " — its declared answer " +
                        "`" + answers.joinToString("/") + "` says nothing " +
                        "about the object behind it, because `fun wrapper(): List<RefCounted> = " +
                        "rawFactory<RefCounted>()` declares a read-only answer and hands back a raw `ArrayList`") +
                    (if (detail.isEmpty()) "" else ". The value it could not prove is " + detail.joinToString("; ") +
                        " — a `return` inside a lambda is a **non-local** return out of the enclosing function in " +
                        "standard Kotlin, so a body answers every one of them, not just its outermost")
            }

            CallBinding.STDLIB -> {
                val builders = coveredMutableFactories.keys + refusedMutableFactories + ownedReadOnlyFactories.keys
                if (call.name !in builders) {
                    "`${call.name}(…)` binds to a function whose body this pass cannot read at that call site — a " +
                        "local `fun`, or a member of a classifier that is not in scope there — so the container it " +
                        "answers was not made here and nothing can say whether it owns its elements"
                } else {
                    "`$spelled` answers a container this pass did not create: a stdlib builder other than " +
                        ownedReadOnlyFactories.keys.joinToString("/") + " hands back a fresh raw one, and Kotlin's " +
                        "read-only `List`/`Map` are a compile-time view over the same object, so `(it as " +
                        "MutableList<T>).add(…)` succeeds on it with nothing owning that add"
                }
            }
        }
    }
}

/**
 * Rule II — every write to a reference-bearing container export names something [Provenance] can prove is an owning
 * container.
 *
 * A refusal is reported at the line of the write, i.e. **before** the dangerous binding: the field, its tickets and
 * the previous container's claim are never touched, because [GeneratorReport.raiseIfFailed] stops the build before
 * anything is written. A compound assignment is refused outright — `pack += x` rebinds the export to `plus`'s answer,
 * a fresh raw container, and the value it is built from is not a token this pass can read.
 */
fun writeRefusals(
    file: FileAnalysis,
    fileName: String,
    guarded: Set<String>,
    provenance: Provenance,
    refusedLines: Set<Int>,
    report: GeneratorReport,
) {
    val tokens = file.tokens
    val remedy = "Build the value with " + coveredMutableFactories.keys.joinToString("/") + " or " +
        ownedReadOnlyFactories.keys.joinToString("/") + ", which the rewrite turns into an owning container, or copy " +
        "into one — `mutableListOf<RefCounted>().also { it.addAll(source) }` is standard Kotlin and is owning."
    for (at in tokens.indices) {
        val token = tokens[at]
        if (token.kind != TokKind.PUNCT) continue
        val target = tokens.getOrNull(at - 1) ?: continue
        if (target.kind != TokKind.ID || target.text !in guarded) continue
        val before = tokens.getOrNull(at - 2)
        if (before != null && (before.text == "(" || before.text == ",")) continue
        // The creation pass already refused this line — an ambiguous spelling, a factory reference, a construction it
        // cannot rewrite. Its message names the binding to change; a second line for the same `=` would only repeat it.
        if (token.line - 1 in refusedLines) continue
        when (token.text) {
            "=" -> {
                if (provenance.owning(fileName, at + 1)) continue
                report.add(
                    fileName,
                    token.line - 1,
                    "${provenance.explain(fileName, at + 1)}, so installing it behind `${target.text}` would leave a " +
                        "container whose elements nothing takes or gives back a reference for. $remedy",
                )
            }

            "+=", "-=" -> report.add(
                fileName,
                token.line - 1,
                "`${target.text} ${token.text} …` rebinds a reference-bearing container export to the answer of " +
                    "`plus`/`minus` — a fresh raw container this pass did not create, whose elements nothing owns. " +
                    remedy,
            )
        }
    }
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

/** Bind original PSI locations to the rewritten bytes, ignoring a delimiter replaced by a source edit. */
fun rewrittenLambdaSignatures(rows: List<List<String>>, edits: List<SourceEdit>, rewritten: String): String {
    val ordered = edits.sortedBy { it.start }
    val lineStarts = ArrayList<Int>()
    lineStarts.add(0)
    rewritten.forEachIndexed { index, c -> if (c == '\n') lineStarts.add(index + 1) }

    fun position(original: Int): Pair<Int, Int>? {
        var offset = original
        for (edit in ordered) {
            if (edit.start > original) break
            if (original < edit.start + edit.remove) return null
            offset += edit.insert.length - edit.remove
        }
        if (offset !in rewritten.indices) return null
        val index = lineStarts.binarySearch(offset)
        val line = if (index >= 0) index else -index - 2
        return line to (offset - lineStarts[line])
    }

    val digest = MessageDigest.getInstance("SHA-256").digest(rewritten.toByteArray())
        .joinToString("") { "%02x".format(it) }
    return buildString {
        appendLine(digest)
        for (row in rows) {
            val (line, column) = position(row[0].toInt()) ?: continue
            val arrow = row[1].toInt()
            val arrowLine = if (arrow < 0) -1 else position(arrow)?.first ?: continue
            append(line).append('\t').append(column).append('\t').append(arrowLine)
            for (field in row.drop(2)) append('\t').append(field)
            append('\n')
        }
    }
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
    /** P1-8 — the published global name (`@GlobalClass`), or null. Not inherited: GDScript's `class_name` is not. */
    val globalName: String? = null,
    /** P1-8 — the `@Icon` path, or empty. */
    val iconPath: String = "",
    /** P1-9 — `@Tool`. Not inherited, as GDScript's `@tool` is not: each script that runs in the editor says so. */
    val isTool: Boolean = false,
    /** Matrix 5.5 — plain public fields the debugger lists as members after the exports (see [readDebugField]). */
    val debugFields: List<DebugField> = emptyList(),
)

/**
 * A plain (non-`@Export`) field with a scalar type the debugger's member list can show. Never written.
 * [accessor] is set for a `private`/`protected` field: generated code cannot name it from outside the class, so the
 * rewrite pass inserts `internal fun <accessor>() = <name>` into the class (see [privateDebugEdits]) and reads that.
 */
class DebugField(val name: String, val type: String, val line: Int, val accessor: String? = null,
                 val computed: Boolean = false, val engineReadable: Boolean = false)

/**
 * Matrix 5.5 (P5-114) — the type a debug field is given when the table cannot name its type: the generated reader
 * hands the value to `DynamicDebugValue`, which writes it by the signal-argument mapping at run time (or its
 * `toString()`), so a field with an inferred or unconvertible type still gets a member row.
 */
val DYNAMIC_DEBUG_TYPE = "<dynamic>"
val COMPUTED_DEBUG_TYPE = "<computed>"

/** Matrix 5.5 (P5-115) — a `by lazy` field, read through `godot.binding.DebugLazy.peek` (never initialized by reading). */
val LAZY_DEBUG_TYPE = "<lazy>"

/**
 * Matrix 5.5 (P5-338) — a field delegated to anything but `lazy`. The row exists so the debugger lists the field, and
 * the value is a marker: `getValue` is the author's own code, and running it from inside a breakpoint is a side effect.
 */
val DELEGATED_DEBUG_TYPE = "<delegated>"

/**
 * Matrix 5.5 — per source file, the accessor insertions private debug fields need: each is placed just before the
 * class's closing brace **on the same line**, so the rewrite keeps every line number (the invariant
 * `generateScriptTables` checks). Filled while the classes are parsed, applied with the other source edits.
 */
val privateDebugEdits = HashMap<String, MutableList<SourceEdit>>()

/** The Kotlin scalars a debug field may be (with or without `?`), and how each becomes a [PropValue] expression. */
val debugFieldConversions = mapOf(
    "Long" to "IntValue(%s)",
    "Int" to "IntValue(%s.toLong())",
    "Short" to "IntValue(%s.toLong())",
    "Byte" to "IntValue(%s.toLong())",
    "Double" to "FloatValue(%s)",
    "Float" to "FloatValue(%s.toDouble())",
    "UInt" to "IntValue(%s.toLong())",
    "UShort" to "IntValue(%s.toLong())",
    "UByte" to "IntValue(%s.toLong())",
    "ULong" to "IntValue(%s.toLong())",
    "Boolean" to "BoolValue(%s)",
    "String" to "StringValue(%s)",
)

/**
 * Matrix 5.5 — the debugger member row for `var|val name[: T] [= literal] [by delegate]`, read without moving [c].
 *
 * C#'s debugger lists every field, and so does this one since P5-43/P5-66/P5-114/P5-338: the type is the declared one
 * or, with no declaration, that of a lone literal initializer (`0L`, `0`, `0.5`, `1f`, `true`, a plain string); a
 * `private`/`protected` field is read through the accessor the rewrite inserts on the class's closing line (the caller
 * asks, see [privateDebugEdits]); a type this reading cannot name is read at run time instead ([DYNAMIC_DEBUG_TYPE]);
 * and a delegated property gets a row but never a value — `by lazy` is peeked through [DebugLazy] without being
 * initialized, and any other delegate would have to run its own `getValue` from inside a breakpoint
 * ([DELEGATED_DEBUG_TYPE]). Nothing here refuses — a plain field stays outside the subset's rules — it only decides
 * which row the field gets.
 */
fun readDebugField(c: Cursor, computed: Boolean): DebugField? {
    val keyword = c.toks[c.pos]
    var index = c.pos + 1
    if (index >= c.end || c.toks[index].kind != TokKind.ID) return null
    val name = c.toks[index].text
    index++
    var type: String? = null
    if (index < c.end && c.toks[index].kind == TokKind.PUNCT && c.toks[index].text == ":") {
        val read = readTypeAt(c.text, c.toks.subList(0, c.end), c.fileName, index + 1) ?: return null
        type = read.first
        index = read.second
    }
    if (index < c.end && c.toks[index].kind == TokKind.ID && c.toks[index].text == "by") {
        // P5-338 — anything after `by` that this reading cannot recognise is still a listed field; only its value is
        // withheld. The wrap below is the single case where the delegate can be read safely.
        val delegated = DebugField(name, DELEGATED_DEBUG_TYPE, keyword.line)
        // Matrix 5.5 (P5-115) — `by lazy { … }`: the delegate is wrapped so the debugger can peek at it without
        // initializing it; any other delegate stays out (reading it could run arbitrary code).
        var callStart = index + 1
        val qualified = c.toks.getOrNull(callStart)?.text == "kotlin" &&
            c.toks.getOrNull(callStart + 1)?.text == "."
        if (qualified) callStart += 2
        if (callStart >= c.end || c.toks[callStart].kind != TokKind.ID ||
            c.toks[callStart].text != "lazy") return delegated
        val expressionStart = c.toks[index + 1].start
        var k = callStart + 1
        var close = -1
        var trailingLambda = false
        // Match standard qualified lazy calls, or the existing unqualified trailing-lambda spelling.
        for ((open, finish) in listOf("(" to ")", "{" to "}")) {
            if (k >= c.end || c.toks[k].text != open) continue
            var depth = 0
            while (k < c.end) {
                if (c.toks[k].text == open) depth++
                if (c.toks[k].text == finish && --depth == 0) {
                    close = k++
                    break
                }
                k++
            }
            if (depth != 0) return delegated
            trailingLambda = open == "{"
        }
        if (close < 0 || (!qualified && !trailingLambda)) return delegated
        privateDebugEdits.getOrPut(c.fileName) { mutableListOf() }.apply {
            add(SourceEdit(expressionStart, 0, "godot.binding.DebugLazy.track(this, \"$name\", "))
            add(SourceEdit(c.toks[close].end, 0, ")"))
        }
        return DebugField(name, LAZY_DEBUG_TYPE, keyword.line)
    }
    // A computed getter can mutate game state while the debugger enumerates members.
    if (computed && (type != null || c.at(2)?.text in setOf("=", "get", "@")))
        return if (type != null && type in debugFieldConversions) DebugField(name, type, keyword.line, computed = true)
        else DebugField(name, COMPUTED_DEBUG_TYPE, keyword.line)
    if (type == null) {
        if (index >= c.end || c.toks[index].kind != TokKind.PUNCT || c.toks[index].text != "=") return null
        val literal = c.toks.getOrNull(index + 1)?.takeIf { index + 1 < c.end } ?: return null
        // Matrix 5.5 (P5-114) — a non-literal initializer (`mutableListOf<Long>()`, `Pair(1, 2)`): read dynamically.
        val dynamic = DebugField(name, DYNAMIC_DEBUG_TYPE, keyword.line)
        type = when {
            literal.kind == TokKind.NUM -> {
                val text = literal.text.lowercase()
                when {
                    text.startsWith("0x") || text.startsWith("0b") -> if (text.endsWith("l")) "Long" else "Int"
                    text.endsWith("ul") -> "ULong"
                    text.endsWith("u") -> "UInt"
                    text.endsWith("l") -> "Long"
                    text.endsWith("f") -> "Float"
                    text.contains('.') || text.contains('e') -> "Double"
                    else -> "Int"
                }
            }
            literal.kind == TokKind.ID && (literal.text == "true" || literal.text == "false") -> "Boolean"
            literal.kind == TokKind.STR && !c.slice(literal).contains('$') -> "String"
            else -> return dynamic
        }
        // Only a lone literal: `0 + 1L` or `0.also { … }` has a type this reading cannot name — read dynamically.
        val after = c.pos
        c.pos = index + 2
        val alone = c.atEnd || c.startsDeclaration() || c.isPunct(";") || c.isPunct("}")
        c.pos = after
        if (!alone) return dynamic
    }
    // P5-114 — a declared type outside the scalar and export sets (`MutableList<Long>`, a data class) is read
    // dynamically too, instead of being left out.
    if (type.removeSuffix("?") !in debugFieldConversions && debugExportShape(type) == null) return DebugField(name, DYNAMIC_DEBUG_TYPE, keyword.line)
    return DebugField(name, type, keyword.line)
}

/**
 * Matrix 5.5 (P5-67) — a debug field of any type an `@Export` could be (an object, a container, a math struct, a
 * StringName, a script enum): read by the very expression the export channel uses, so the debugger and the Inspector
 * cannot disagree on a value. Answers the export type to read with (an object's `?` dropped, as exports do), or null.
 */
fun debugExportShape(declared: String): String? {
    val raw = declared.removeSuffix("?")
    if (declared.endsWith("?") && !isObjectExport(raw)) return null
    if (raw in debugFieldConversions) return null
    return raw.takeIf { (engineTypes[it] != null || isObjectExport(it) || isScriptEnum(it) || resourceMapShape(it) != null) && exportShape(it) != null }
}

tasks.register("generateScriptTables") {
    group = "godot-kotlin"
    description = "Generates the engine-facing script tables from src/scripts/kotlin/*.kt"
    inputs.files(fileTree(scriptSourceDir).matching { include("*.kt") })
    inputs.file(file("script-tables.gradle.kts")).withPropertyName("generator").optional()
    // P3-2a — the base-class set is the API generator's wrapper list; a widened wrapper set re-runs this task.
    inputs.property("scriptBaseClasses", provider { project.extra["scriptBaseClasses"].toString() })
    inputs.property("scriptEngineEnums", provider { scriptEngineEnums.toString() })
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
        val rawFiles = ArrayList<RawFile>()
        val authorSources = sources.associate { it.name to it.readText() }
        // P5-14 — the enum classes first: a member of any file may name one as its type.
        scriptEnumIndex.clear()
        for (source in sources) {
            indexScriptEnums(authorSources.getValue(source.name), source.name, report)
        }
        for (source in sources) {
            parseScriptFile(authorSources.getValue(source.name), source.name, report)?.let { rawFiles.add(it) }
        }
        report.raiseIfFailed()
        val files = selectScriptFiles(rawFiles, report)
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
        // P3-2e — every chain first, so a member of one file can name another file's script class as its type.
        scriptClassIndex.clear()
        scriptFileByClass.clear()
        for (file in files) scriptFileByClass[file.shape.className] = file.fileName
        val resolved = LinkedHashMap<FileShape, Chain>()
        for (file in files) {
            val chain = resolveChain(file, index, report) ?: continue
            resolved[file] = chain
            scriptClassIndex[file.shape.className] = ScriptClassRef(
                file.shape.className, file.packageName, chain.baseType,
                file.shape.className.takeIf { file.shape.globalClass },
            )
        }
        for ((file, chain) in resolved) {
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
            val authorSource = authorSources.getValue(script.fileName)
            val sourceDigest = MessageDigest.getInstance("SHA-256")
                .digest(authorSource.replace("\r\n", "\n").toByteArray(Charsets.UTF_8))
                .joinToString("") { "%02x".format(it) }
            File(generatedScriptDir, "${script.className.lowercase()}-script.generated.kt")
                .writeText(render(script, engineTypes + wrappedEngineTypes + engineEnumTypes +
                    scriptEnumIndex.keys.associateWith { scriptEnumType(it)!! } +
                    scriptClassIndex.keys.associateWith { scriptEngineType(it)!! } +
                    scriptClassIndex.keys.flatMap { listOf("List<$it>", "Map<String, $it>") }
                        .associateWith { scriptContainerType(it)!! }, scriptResRoot, sourceDigest))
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
                if (property.holdsReferences() && property.type.contains("<") && resourceGroupShape(property.type) == null) {
                    guarded.getOrPut(script.fileName) { HashSet() }.add(property.name)
                }
            }
        }
        val ownershipIndex = buildOwnershipIndex(
            sources,
            scripts.associate { script -> script.className to script.chain },
        )
        // Phase one reads every file, because whether a value owns its elements is a question about the function that
        // produced it and the caller that handed it over — not about the line it is written on.
        val analysed = LinkedHashMap<String, FileAnalysis>()
        for (source in sources) {
            val text = source.readText()
            val tokens = tokenize(text, source.name, report) ?: emptyList()
            analysed[source.name] = FileAnalysis(
                text,
                tokens,
                scanNames(text, tokens, source.name, report),
                scanFunctions(text, tokens, source.name).functions,
            )
        }
        // Phase two creates the owning containers and refuses the spellings that cannot become one.
        val creation = LinkedHashMap<String, CreationPass>()
        for ((fileName, file) in analysed) {
            creation[fileName] = creationEdits(file, fileName, ownershipIndex, report)
        }
        // Phase three proves the rest: every method the engine can dispatch marshals its own arguments, so a
        // `List<RefCounted>` parameter of one of them arrives as an owning container rather than as the `ArrayList`
        // `map { … }` used to answer.
        val engineMethods = scripts.flatMap { script ->
            script.methods.map { it.name } + script.signals.map { it.name }
        }.toSet()
        val provenance = Provenance(analysed, creation, ownershipIndex, engineMethods)
        var accessorFiles = 0
        var ownedProperties = 0
        var factoryFiles = 0
        var ownedFactories = 0
        val infixNames = analysed.values.flatMap { authoredInfixNames(it.tokens) }.toSet()
        val compiled = LinkedHashMap<File, String>()
        val lambdaSignatures = LinkedHashMap<File, String>()
        for (source in sources) {
            val text = analysed.getValue(source.name).text
            val edits = ArrayList<SourceEdit>()
            val factories = creation.getValue(source.name).edits
            writeRefusals(
                analysed.getValue(source.name),
                source.name,
                guarded[source.name] ?: emptySet(),
                provenance,
                creation.getValue(source.name).refusedLines,
                report,
            )
            edits.addAll(factories)
            // Matrix 5.5 — the private debug fields' accessors (same-line insertions before each class's `}`).
            edits.addAll(privateDebugEdits[source.name].orEmpty())
            // Matrix 5.1/5.2 (P5-111) — the statement-line hooks the debugger stops at.
            val hookTokens = tokenize(text, source.name, report)
            var lambdaRows: List<List<String>> = emptyList()
            if (hookTokens != null) {
                val headerFile = layout.buildDirectory.file("generated/godotLambdaHeaders/${source.name}.offsets").get().asFile
                val header = headerFile.readLines()
                val sourceHash = MessageDigest.getInstance("SHA-256").digest(text.toByteArray())
                    .joinToString("") { "%02x".format(it) }
                check(header.first() == sourceHash) { "Kotlin source changed after debugger header analysis: ${source.name}" }
                lambdaRows = header.drop(1).map { it.split('\t') }
                val arrowOffsets = lambdaRows.mapNotNull { row ->
                    val arrow = row[1].toInt()
                    if (arrow < 0) null else row[0].toInt() to arrow
                }.toMap()
                edits.addAll(lineHookEdits(hookTokens, "$scriptResRoot${source.name}", infixNames, arrowOffsets))
            }
            val owned = ownership[source.name]
            if (owned != null) {
                ownedProperties += owned.size
                for (property in owned) {
                    if (property.setterBody != null) edits.addAll(setterOwnershipEdits(property))
                    else edits.add(SourceEdit(property.declarationEnd, 0, ownershipAccessors(property)))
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
            lambdaSignatures[source] = rewrittenLambdaSignatures(lambdaRows, edits, rewritten)
        }
        // Raised before anything is written, so a refused spelling cannot leave a half-rewritten tree behind.
        report.raiseIfFailed()
        for ((source, rewritten) in compiled) {
            File(rewrittenScriptDir, source.name).writeText(rewritten)
            File(rewrittenScriptDir, source.name + ".lambda-signatures").writeText(lambdaSignatures.getValue(source))
        }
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
val knownAnnotations = setOf("Export", "Signal", "GlobalClass", "Icon", "Tool", "Rpc", "ExportToolButton", "GodotRead")

/**
 * The two annotations that describe a whole script class rather than one of its members (P1-8): `@GlobalClass`
 * publishes the class under its own name through `ScriptLanguage::get_global_class_name` — the one route the
 * editor's filesystem scan registers a global class through (editor/file_system/editor_file_system.cpp:2098-2099) —
 * and `@Icon("res://…")` is the icon path that same answer and `Script::get_class_icon_path` carry.
 */
val classAnnotations = setOf("GlobalClass", "Icon", "Tool")

/**
 * Every engine class name in the pinned API dump — a `@GlobalClass` may not reuse one. The engine refuses the same
 * thing for GDScript (`Class "X" hides a native class`), because `ScriptServer`'s global names and `ClassDB`'s share
 * one namespace in every place a script names a type. Read lazily: only a build with a `@GlobalClass` pays for it.
 */
val engineClassNames: Set<String> by lazy {
    val dump = file("../godot-api/${project.extra["godotApiVersion"]}/extension_api.json")
    val text = dump.readText()
    val start = text.indexOf("\"classes\"")
    Regex("""\{\s*"name":\s*"([A-Za-z0-9_]+)",\s*"is_refcounted"""").findAll(text, maxOf(start, 0))
        .map { it.groupValues[1] }.toSet()
}
/**
 * P3-2a — each engine class's parent, from the pinned dump. A script's engine base is any class answered by
 * [scriptBaseClasses]; whether it is a `Node` (which decides the node-export rule) is a walk up this map rather than a
 * comparison with one name.
 */
val engineInherits: Map<String, String?> by lazy {
    val dump = file("../godot-api/${project.extra["godotApiVersion"]}/extension_api.json")
    val text = dump.readText()
    val start = text.indexOf("\"classes\"")
    Regex("""\{\s*"name":\s*"([A-Za-z0-9_]+)",\s*"is_refcounted":\s*(?:true|false),\s*"is_instantiable":\s*(?:true|false),(?:\s*"inherits":\s*"([A-Za-z0-9_]+)")?""")
        .findAll(text, maxOf(start, 0))
        .associate { it.groupValues[1] to it.groupValues[2].ifEmpty { null } }
}

/** Whether [type] is [ancestor] or derives from it, by the dump's `inherits` chain. */
fun engineDerives(type: String, ancestor: String): Boolean {
    var current: String? = type
    val seen = HashSet<String>()
    while (current != null && seen.add(current)) {
        if (current == ancestor) return true
        current = engineInherits[current]
    }
    return false
}

fun usesPackedVirtualStringResult(script: ParsedScript, method: ParsedMethod): Boolean {
    if (method.returnType !in setOf("List<String>", "List<StringName>")) return false
    val baseType = script.baseType
    return when {
        // Object-backed @Tool scripts can mount on scene nodes and supply this editor callback.
        method.name == "_get_configuration_warnings" &&
            (engineDerives(baseType, "Node") || (baseType == "Object" && script.isTool)) ->
            method.arguments.isEmpty()
        engineDerives(baseType, "EditorSyntaxHighlighter") ->
            method.name == "_get_supported_languages" && method.arguments.isEmpty()
        engineDerives(baseType, "EditorTranslationParserPlugin") ->
            method.name == "_get_recognized_extensions" && method.arguments.isEmpty()
        engineDerives(baseType, "EditorImportPlugin") ->
            method.name == "_get_recognized_extensions" && method.arguments.isEmpty()
        engineDerives(baseType, "EditorSceneFormatImporter") ->
            method.name == "_get_extensions" && method.arguments.isEmpty()
        engineDerives(baseType, "XRInterfaceExtension") -> when (method.name) {
            "_get_suggested_tracker_names" -> method.arguments.isEmpty()
            "_get_suggested_pose_names" -> method.arguments.singleOrNull()?.type == "StringName"
            else -> false
        }
        engineDerives(baseType, "ResourceFormatSaver") ->
            method.name == "_get_recognized_extensions" && method.arguments.singleOrNull()?.type == "Resource"
        engineDerives(baseType, "TextServerExtension") ->
            method.name in setOf("_font_get_language_support_overrides", "_font_get_script_support_overrides") &&
                method.arguments.singleOrNull()?.type == "RID"
        engineDerives(baseType, "ResourceFormatLoader") -> when (method.name) {
            "_get_recognized_extensions" -> method.arguments.isEmpty()
            "_get_dependencies" -> method.arguments.map { it.type } == listOf("String", "Boolean")
            "_get_classes_used" -> method.arguments.singleOrNull()?.type == "String"
            else -> false
        }
        else -> false
    }
}

/**
 * P3-2a — the engine classes a script class may derive from directly: every class the binding has a Kotlin wrapper
 * class for (the hand-written `Node`/`Node2D`/`RefCounted` and every generated one), except the singletons, which are
 * Kotlin `object`s. `godot-api.gradle.kts` publishes the list it generates (applied after this file, read at task
 * time). `GodotScript` stays the spelling of an `Object` script. C# allows any engine class; a class without a wrapper
 * here is a named refusal, and widening the wrapper set widens this one with it.
 */
val scriptBaseClasses: Set<String> by lazy {
    @Suppress("UNCHECKED_CAST")
    (project.extra["scriptBaseClasses"] as List<String>).toSet()
}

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
    // Matrix 2.6 (P5-86) — the unsigned suffix (`3u`, `3uL`) is part of the literal, as Kotlin lexes it.
    if (index < text.length && (text[index] == 'u' || text[index] == 'U')) {
        index++
        if (index < text.length && (text[index] == 'L' || text[index] == 'l')) index++
        return index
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
class Annotation(val name: String, val argsStart: Int, val argsEnd: Int, val line: Int, val at: Int = -1)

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
    /**
     * Steps over one `<…>` type-argument or type-parameter list, nesting included. `->`, `>=` and `?:` are single
     * tokens in this lexer, so every `<`/`>` seen here is an angle; a `(…)` inside (a function type) is skipped whole.
     */
    fun skipAngles() {
        var depth = 0
        while (pos < end) {
            val token = toks[pos]
            if (token.kind == TokKind.PUNCT) {
                when (token.text) {
                    "<" -> depth++
                    ">" -> depth--
                    "(", "[" -> {
                        skipGroup()
                        continue
                    }
                    else -> Unit
                }
            }
            pos++
            if (depth == 0) return
        }
    }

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
    fun skipMember(plainProperty: Boolean = false): Boolean {
        var computed = false
        while (!atEnd) {
            if (isPunct("{") || isPunct("(") || isPunct("[")) {
                skipGroup()
                continue
            }
            if (plainProperty && isPunct("@")) {
                // Only consume annotations belonging to an accessor, never the next field's @Export.
                val start = pos
                readAnnotations(this, strict = false)
                while (word() in modifierWords) pos++
                if (word() !in setOf("get", "set") || at(1)?.text != "(") {
                    pos = start
                    break
                }
            }
            if (startsDeclaration()) break
            // get(): T may introduce a block or expression body. Do not try to
            // evaluate it to discover T, even if T is a primitive or inferred.
            if (plainProperty && word() == "get" && at(-1)?.text !in setOf(".", "?.", "=") &&
                at(1)?.text == "(" && at(2)?.text == ")" && at(3)?.text in setOf("{", "=", ":")) {
                computed = true
            }
            pos++
        }
        return computed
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
fun readAnnotations(c: Cursor, strict: Boolean = true): List<Annotation> {
    val out = ArrayList<Annotation>()
    while (c.isPunct("@")) {
        val at = c.cur()
        c.pos++
        var targeted = false
        val separator = c.at(1)
        if (c.word() != null && separator?.kind == TokKind.PUNCT && separator.text == ":") {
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
        if (strict && name !in knownAnnotations && name !in inertAnnotations) {
            c.failAt(
                at,
                "`@$name` is not one of the annotations this generator reads (${knownAnnotations.joinToString()}) — " +
                    "an unrecognised annotation is refused instead of ignored, because the likely cause is a typo " +
                    "in `@Export` or `@Signal`, and the silent version is a member the engine never lists",
            )
        }
        out.add(Annotation(name, argsStart, argsEnd, at.line, c.toks.indexOf(at)))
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
 * because `kotlin.collections.List<Long>` is the same declared type. A generated Godot enum keeps its owner
 * qualifier so identically named enums of distinct engine classes cannot share a converter.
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
    val enumType = if (name.startsWith("godot.api.")) name else "godot.api.$name"
    var spelling = if (enumType in scriptEngineEnums && name !in scriptEnumIndex && name !in scriptClassIndex) {
        enumType
    } else {
        name.substringAfterLast(".")
    }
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
    /** P1-8 — `@GlobalClass` on the header: the class is published under [className] as a global name. */
    val globalClass: Boolean = false,
    /** P1-8 — the `@Icon("res://…")` path, or empty. */
    val iconPath: String = "",
    /** P1-9 — `@Tool`: the script runs in the editor (a real instance instead of a placeholder). */
    val tool: Boolean = false,
    /**
     * P1-11 — the first header shape a *script* class may not have (type parameters, constructor parameters, a generic
     * supertype, a `where` clause), with the token to point at. Recorded rather than raised, because the header is read
     * before anyone knows whether this class is a script class at all: `class ArrayPool<T>(make: () -> T) : Pool<T>` is
     * ordinary Kotlin business code, and only a class whose chain reaches GodotScript/Node2D is held to these rules.
     */
    val deferredRefusal: Pair<Tok, String>? = null,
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
fun parseClassShape(c: Cursor, modifiers: List<String>, annotations: List<Annotation> = emptyList()): ClassShape? {
    val classToken = c.cur()
    // P1-8 — the class-level annotations, read before anything else so a refusal points at the annotation.
    var globalClass = false
    var iconPath = ""
    var tool = false
    for (annotation in annotations) {
        val anchor = if (annotation.at >= 0) c.toks[annotation.at] else classToken
        when (annotation.name) {
            "GlobalClass" -> {
                if (annotation.argsEnd > annotation.argsStart) {
                    c.failAt(anchor, "@GlobalClass takes no arguments — the global name is the class's own name, " +
                        "exactly as GDScript's `class_name` is the one identifier it names")
                    return null
                }
                globalClass = true
            }
            "Icon" -> {
                val arguments = c.annotationArguments(annotation)
                val literal = arguments.singleOrNull()
                if (literal == null || literal.kind != TokKind.STR || !literal.plain) {
                    c.failAt(anchor, "@Icon takes exactly one plain string literal, the icon's `res://` path — " +
                        "the path is published when the table is built, so it cannot be computed")
                    return null
                }
                val text = c.slice(literal).removeSurrounding("\"")
                if (!text.startsWith("res://")) {
                    c.failAt(literal, "@Icon(\"$text\") must be a `res://` path — the editor resolves the icon " +
                        "through the project's own resource tree, and any other path is a file the export leaves behind")
                    return null
                }
                iconPath = text
            }
            "Tool" -> {
                if (annotation.argsEnd > annotation.argsStart) {
                    c.failAt(anchor, "@Tool takes no arguments — it only says the script runs in the editor")
                    return null
                }
                tool = true
            }
            "Export", "Signal" -> {
                c.failAt(anchor, "@${annotation.name} annotates a member, not a class")
                return null
            }
        }
    }
    if (!c.eatWord("class")) return null
    val nameToken = c.cur()
    val name = c.word()
    if (name == null) {
        c.fail("a class name is expected after `class`")
        return null
    }
    c.pos++
    var deferred: Pair<Tok, String>? = null
    fun defer(at: Tok, message: String) {
        if (deferred == null) deferred = at to message
    }
    // P5-31 — an unknown annotation on a *script* class is still the `@Exportt` typo case; on a helper class it is
    // that class's own Kotlin business (a user annotation, `@Serializable`), so it is only recorded here.
    annotations.firstOrNull { it.name !in knownAnnotations && it.name !in inertAnnotations }?.let { unknown ->
        defer(
            if (unknown.at >= 0) c.toks[unknown.at] else classToken,
            "`@${unknown.name}` is not one of the annotations this generator reads (${knownAnnotations.joinToString()}) " +
                "on a script class — an unrecognised annotation is refused instead of ignored, because the likely " +
                "cause is a typo in `@Export` or `@Signal`; on a helper class it would be accepted",
        )
    }
    if (c.isPunct("<")) {
        defer(nameToken, "`$name` has type parameters — the engine instantiates a script class and has no way " +
            "to name a type argument")
        c.skipAngles()
    }
    // `private constructor(...)`, `@Inject constructor(...)` and plain `constructor(...)` all put a primary
    // constructor here; the modifiers are stepped over so the parameter list is still found.
    while (!c.atEnd && c.cur().kind == TokKind.ID && c.cur().text in setOf("private", "protected", "internal", "public")) c.pos++
    if (c.isWord("constructor")) c.pos++
    if (c.isPunct("(")) {
        val open = c.cur()
        c.skipGroup()
        val arguments = c.between(open, c.toks[(c.pos - 1).coerceAtLeast(0)]).trim()
        if (arguments.isNotEmpty()) {
            defer(nameToken, "`$name($arguments)` — a script class takes no constructor parameters; the engine " +
                "constructs it through `newState(name, instanceId)` and per-instance state is assigned after")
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
                defer(c.cur(), "a generic supertype is outside the script subset — `$superName` would need a type " +
                    "argument the engine cannot supply")
                c.skipAngles()
            }
            val open = if (c.isPunct("(")) c.cur() else null
            var arguments = ""
            if (open != null) {
                c.skipGroup()
                arguments = c.between(open, c.toks[(c.pos - 1).coerceAtLeast(0)]).trim()
                if (arguments.isNotEmpty()) {
                    defer(open, "`$superName($arguments)` — a script base class is constructed by the engine " +
                        "with no arguments")
                }
            }
            // `by delegate` after an interface supertype is ordinary Kotlin delegation.
            if (c.isWord("by")) {
                c.pos++
                while (!c.atEnd && !c.isPunct(",") && !c.isPunct("{") && !c.isWord("where") && !c.startsDeclaration()) {
                    if (c.isPunct("(") || c.isPunct("[")) c.skipGroup() else c.pos++
                }
            }
            supertypes.add(SuperShape(superName.substringAfterLast("."), arguments, (open ?: classToken).line))
            if (c.eatPunct(",")) continue
            break
        }
    }
    if (c.isWord("where")) {
        defer(c.cur(), "a `where` clause is outside the script subset")
        while (!c.atEnd && !c.isPunct("{") && !c.startsDeclaration()) c.pos++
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
    return ClassShape(
        name, classToken, supertypes, bodyStart, bodyEnd, modifiers, globalClass, iconPath, tool, deferred,
    )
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
fun parseScriptFile(text: String, fileName: String, report: GeneratorReport): RawFile? {
    val tokens = tokenize(text, fileName, report) ?: return null
    val file = Cursor(fileName, text, tokens, report, tokens.size)
    var packageName: String? = null
    val scriptClasses = ArrayList<ClassShape>()

    while (!file.atEnd && !file.failed) {
        // P5-31 — read, not judged: at the top level an annotation belongs either to a script class (judged in
        // [parseClassShape], once the file set says the class *is* one) or to ordinary Kotlin (a user-annotated `value
        // class`, `@file:OptIn`, `@Serializable` on a helper), which this generator has no business refusing.
        val annotations = readAnnotations(file, strict = false)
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
                    scriptClasses.add(parseClassShape(file, modifiers, annotations) ?: return null)
                }
            }
            keyword == "interface" || keyword == "object" || keyword == "typealias" ||
                keyword == "fun" || keyword == "val" || keyword == "var" -> {
                annotations.firstOrNull { it.name in classAnnotations }?.let { misplaced ->
                    file.failAt(if (misplaced.at >= 0) file.toks[misplaced.at] else token,
                        "@${misplaced.name} annotates a script class, not a top-level `$keyword`")
                    return null
                }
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

    return RawFile(fileName, packageName, scriptClasses, text, tokens)
}

/** P1-11 — one file after the header pass: every top-level class in it, script or not. */
class RawFile(
    val fileName: String,
    val packageName: String?,
    val classes: List<ClassShape>,
    val text: String,
    val tokens: List<Tok>,
)

/**
 * P1-11 — which top-level classes are script classes, decided across the whole file set.
 *
 * A script class is one whose supertype chain reaches `GodotScript` or `Node2D` through classes this build reads —
 * the only classes the engine can mount. Everything else (`class ArrayPool<T>(make: () -> T) : Pool<T>`, a data
 * class, an exception type) is ordinary Kotlin that the compiler checks and nothing mounts, so the script-header
 * rules ([ClassShape.deferredRefusal]) are not applied to it and it does not count towards "one script class per
 * file". The one exception keeps a misused base from turning silently into a helper: a class that derives directly
 * from an engine class name the binding cannot mount a script on (`: Node()`, `: Node3D()`) is still treated as an
 * attempted script, so [resolveChain] refuses it at its own line.
 */
fun selectScriptFiles(raw: List<RawFile>, report: GeneratorReport): List<FileShape> {
    val byName = raw.flatMap { it.classes }.groupBy { it.className }
    val bases = setOf("GodotScript") + scriptBaseClasses
    fun reaches(shape: ClassShape, seen: Set<String>): Boolean = shape.supertypes.any { superType ->
        superType.name in bases || superType.name in engineClassNames ||
            (superType.name !in seen && byName[superType.name].orEmpty().any { reaches(it, seen + superType.name) })
    }
    // A class that uses an annotation only a script can mean is an attempted script whatever its base says — so an
    // unresolved base on it stays this generator's refusal (resolveChain names it) instead of a silent helper.
    fun claimsScript(file: RawFile, shape: ClassShape): Boolean {
        if (shape.globalClass || shape.iconPath.isNotEmpty() || shape.tool) return true
        var index = shape.bodyStart
        while (index + 1 < shape.bodyEnd) {
            val at = file.tokens[index]
            val name = file.tokens[index + 1]
            if (at.kind == TokKind.PUNCT && at.text == "@" && name.kind == TokKind.ID &&
                name.text in setOf("Export", "Signal", "Rpc")
            ) return true
            index++
        }
        return false
    }
    // Script-ness also propagates *upward*: a class another (attempted) script derives from is held to the script
    // rules too, so a broken chain is reported as the chain it is (a cycle, a missing `open`) rather than as "not a
    // script class".
    val claimed = HashSet<ClassShape>()
    for (file in raw) for (shape in file.classes) {
        if (reaches(shape, setOf(shape.className)) || claimsScript(file, shape)) claimed.add(shape)
    }
    var grew = true
    while (grew) {
        grew = false
        for (shape in claimed.toList()) for (superType in shape.supertypes) {
            for (parent in byName[superType.name].orEmpty()) if (claimed.add(parent)) grew = true
        }
    }
    val out = ArrayList<FileShape>()
    for (file in raw) {
        val scripts = file.classes.filter { it in claimed }
        if (scripts.isEmpty()) continue
        if (scripts.size > 1) {
            val extra = scripts[1]
            report.add(
                file.fileName,
                extra.headerToken.line - 1,
                "a second script class in one file is outside the subset: `res://scripts/${file.fileName}` resolves " +
                    "to exactly one table through the path registry, so a loader could not choose which class to " +
                    "mount (this file declares ${scripts.joinToString(", ") { it.className }})",
            )
            continue
        }
        val shape = scripts[0]
        val refusal = shape.deferredRefusal
        if (refusal != null) {
            report.add(file.fileName, refusal.first.line - 1, refusal.second)
            continue
        }
        if (file.packageName == null) {
            report.addRaw("${file.fileName}: a script file must declare a package, so the generated table can name the class\n")
            continue
        }
        out.add(FileShape(file.fileName, file.packageName, shape, file.text, file.tokens))
    }
    return out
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
            in scriptBaseClasses -> name
            else -> null
        }
        if (engineBase != null) {
            return Chain(engineBase, ancestors.firstOrNull()?.shape?.className, ancestors)
        }
        val parent = index[name]
        if (parent == null && name in engineInherits) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` derives from the engine class `$name`, which has no Kotlin wrapper class in this " +
                    "binding (a singleton, or a class `godot-api.gradle.kts` does not generate yet) — a script's base " +
                    "has to be a class the binding can construct a wrapper for",
            )
            return null
        }
        if (parent == null) {
            report.add(
                headFile.fileName,
                head.headerToken.line - 1,
                "`${head.className}` derives from `$name`, which is neither an engine base (GodotScript or a wrapped engine class) " +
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
            if (arguments.lastOrNull()?.vararg == true) {
                // Kotlin accepts a parameter after a `vararg` only when the caller *names* it; a script call is a
                // name plus a positional array, so nothing could ever reach this one. See [ParsedMethod.varargArgument].
                c.fail(
                    "parameter after `vararg ${arguments.last().name}` in `$name` — Kotlin only reaches a parameter " +
                        "after a vararg by name, and a script call arrives as a positional array " +
                        "(ScriptInstanceExtension::callp forwards p_args/p_argcount unchanged), so the vararg has " +
                        "to be the last parameter",
                )
                return null
            }
            val isVararg = c.isWord("vararg")
            if (isVararg) c.pos++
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
            if (isVararg) {
                if (!isVarargElement(type)) {
                    c.fail(
                        "`vararg $parameterName: $type` of `$name` collects an element type the boundary cannot " +
                            "hand over per element — a vararg element is $supportedVarargTypes (a nullable element " +
                            "has no index-stable meaning in a rest parameter, and `UIntArray` and its siblings are " +
                            "experimental Kotlin API)",
                    )
                    return null
                }
                if (c.isPunct("=")) {
                    c.fail("`vararg $parameterName` of `$name` declares a default — an omitted vararg is already " +
                        "the empty array, so there is nothing for a default to fill")
                    return null
                }
                arguments.add(ParsedArgument(parameterName, type, null, vararg = true))
                if (c.eatPunct(",")) continue
                break
            }
            if (type.endsWith("?") && !isNullableObject(type) && !isNullableValue(type)) {
                c.fail(
                    "parameter `$parameterName: $type` of `$name` is a nullable type the boundary has no absent " +
                        "value for — an object parameter ($supportedNullableTypes or a wrapped/script class) or a " +
                        "value (scalars, StringName, math structs, NodePath, scalar containers; published as " +
                        "Variant) may be nullable, but a nullable object container or Callable has no absent value " +
                        "this table can publish",
                )
                return null
            }
            if (!isNullableObject(type) && !isNullableValue(type) && boundaryType(type) == null) {
                c.fail(
                    "parameter `$parameterName: $type` of `$name` needs a supported type ($supportedBoundaryTypes)" +
                        if (type.contains("<")) {
                            " — a container carries either the four scalars or one declared object class, so " +
                                "nested integer and Boolean rows support lists and String- or Long-keyed maps; text rows use List<List<String>>. " +
                                "other maps use text keys or Long keys with supported nullable scalars or generated Godot enum values"
                        } else "",
                )
                return null
            }
            if (type.removeSuffix("?") == "SyntaxHighlighting") {
                // The name is this binding's own — the dump spells the virtual's payload `Dictionary` and never mentions
                // this type, so there is no engine member that could take it as an input. A script that puts it in a
                // parameter list has mistaken the answer of `GDVIRTUAL1RC(Dictionary, _get_line_syntax_highlighting, int)`
                // (scene/resources/syntax_highlighter.h:52) for something the engine hands over. An `@Export` of it is
                // refused a step earlier, by this type's `exportable = false` in the EngineType table above.
                c.fail("SyntaxHighlighting is a return-only value: it answers _get_line_syntax_highlighting on " +
                    "SyntaxHighlighter or on a @Tool EditorSyntaxHighlighter, and is never a parameter")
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
        declaredReturn in setOf("EditorHighlighterFactoryResult?", "EditorGizmoFactoryResult?", "EditorIconResult?", "EditorResourceConversionResult?", "AudioPlaybackHandoff?", "TextureImageHandoff?", "ExportResourceCopy?", "ExportSceneCopy?", "PostImportSceneCopy?", "GltfObjectModelMapping?", "TextureVolumeImages?") -> declaredReturn
        declaredReturn.endsWith("?") && !isNullableObject(declaredReturn) && !isNullableValue(declaredReturn) -> {
            c.fail("`$name` returns `$declaredReturn` — only an object or value return may be nullable " +
                "(objects keep their type and answer NIL; values are published as Variant); a nullable object " +
                "container or Callable has no absent value this table can publish")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") in setOf("GltfNodeJson", "GltfNodeExport", "GltfImageExport", "GltfTextureExport") -> {
            c.fail("`$name` returns `$declaredReturn` — ${declaredReturn.removeSuffix("?")} is a glTF callback argument only")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") == "EditorDebuggerPayload" -> {
            c.fail("EditorDebuggerPayload is an EditorDebuggerPlugin._capture argument only")
            return null
        }
        declaredReturn.removeSuffix("?") == "MultiplayerRpcPayload" -> {
            c.fail("`$name` returns `$declaredReturn` — MultiplayerRpcPayload is a MultiplayerAPIExtension callback argument only")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") in setOf("EditorDockLayoutDraft", "EditorDockLayoutSnapshot") -> {
            c.fail("EditorDockLayoutDraft and EditorDockLayoutSnapshot are EditorDock callback arguments only")
            return null
        }
        declaredReturn.removeSuffix("?") == "CameraFeedFormatParameters" -> {
            c.fail("CameraFeedFormatParameters is a CameraFeed._set_format argument only")
            return null
        }
        declaredReturn.removeSuffix("?") == "EditorImportValues" -> {
            c.fail("EditorImportValues is an EditorImportPlugin callback argument only")
            return null
        }
        declaredReturn.removeSuffix("?") == "EditorImportOutput" -> {
            c.fail("EditorImportOutput is an EditorImportPlugin._import callback argument only")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") == "PreviewMetadata" -> {
            c.fail("`$name` returns `$declaredReturn` — PreviewMetadata is an editor preview callback argument only")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") in setOf("FileSystemMenuContext", "SceneTreeMenuContext", "ScriptCodeMenuContext", "EditorPathMenuContext", "EditorObjectMenuContext") -> {
            c.fail("`$name` returns `$declaredReturn` — this menu context is an editor callback argument only")
            rejected = true
            null
        }
        declaredReturn.removeSuffix("?") == "SceneImportOptions" -> {
            c.fail("`$name` returns `$declaredReturn` — SceneImportOptions is a read-only copy of the scene importer's " +
                "options argument, a parameter type only")
            rejected = true
            null
        }
        !isNullableObject(declaredReturn) && !isNullableValue(declaredReturn) && boundaryType(declaredReturn) == null -> {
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
    // P5-39 — a math struct default, `Vector2(1.5, -2.0)`: the same literal an export may default to, substituted at
    // the call site and published through the struct's own value class.
    if (type in mathTypes) {
        if (negative) c.pos--
        val literal = readMathLiteral(c, type, "default for `$parameterName` of `$methodName`") ?: return null
        if (!c.isPunct(",") && !c.isPunct(")")) {
            c.failAt(token, "default for `$parameterName` of `$methodName` is only part of an expression — the table " +
                "publishes a value it can name without running anything")
            return null
        }
        return literal
    }
    if (isScriptEnum(type)) {
        if (negative) {
            c.failAt(equals, "default for `$parameterName` of `$methodName` negates an enum entry")
            return null
        }
        val entry = readEnumLiteral(c, type, "default for `$parameterName` of `$methodName`") ?: return null
        if (!c.isPunct(",") && !c.isPunct(")")) {
            c.failAt(token, "default for `$parameterName` of `$methodName` is only part of an expression — the table " +
                "publishes a value it can name without running anything")
            return null
        }
        return entry
    }
    val nonNullType = type.removeSuffix("?")
    val bitfield = engineEnumDescriptor(nonNullType)?.second == true
    if (type in scriptEngineEnums || (bitfield && !c.isWord("null"))) {
        if (negative) return refuse("cannot negate a Godot enum or bitfield constant")
        val what = "default for `$parameterName` of `$methodName`"
        val constant = if (bitfield) readBitfieldExportValue(c, nonNullType, what, inMapPair = false)
            else readEngineEnumConstant(c, type, what)
        if (constant == null) return null
        if (!c.isPunct(",") && !c.isPunct(")")) {
            return refuse(if (bitfield) "supports only named bitfield constants joined by `or`"
                else "must be one named Godot enum constant")
        }
        return constant
    }
    val literal: String = when {
        // `= null` on a nullable object is the one object default that names no object: it publishes NIL, which
        // keeps no id in the permanent table, and the call site substitutes Kotlin's own `null`.
        isNullableObject(type) -> {
            if (negative || token.kind != TokKind.ID || token.text != "null") refuse(
                "names an object — only `null` may default a nullable object parameter; any other object default " +
                    "would be an id the class's permanent method table keeps after the object is gone",
            )
            else "null"
        }
        // Matrix 2.6 — `= null` on a nullable value (`Int?`, `Float?`, `List<Byte>?` …): published as NIL, and an
        // omitted argument is already Kotlin's `null` at the call site. Any other default would make the published
        // value and the substituted one disagree, so it is refused rather than read by the non-null rule.
        isNullableValue(type) -> {
            if (negative || token.kind != TokKind.ID || token.text != "null") refuse(
                "on a nullable value parameter must be `null` — an omitted argument arrives as Kotlin's `null`, " +
                    "so any other default would be published but never used",
            )
            else "null"
        }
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
        narrowInteger(type) -> {
            if (token.kind != TokKind.NUM || !fitsNarrowInteger(spelled, type)) refuse("must be $type literal in range (no `L` suffix)")
            else spelled
        }
        type == "Float" -> {
            if (token.kind != TokKind.NUM || !isFloatLiteral(spelled)) refuse("must be a Float literal (an `f` suffix)")
            else spelled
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
    val arguments = c.annotationArguments(export)
    val exactInt64Option = arguments.map { it.text }.let {
        it == listOf("exactInt64Inspector", "=", "true") || it == listOf("exactInt64Inspector", "=", "false")
    }
    val exactInt64Inspector = exactInt64Option && arguments[2].text == "true"
    val valueRowsOption = arguments.map { it.text }.let {
        it == listOf("valueRowsInspector", "=", "true") || it == listOf("valueRowsInspector", "=", "false")
    }
    val valueRowsInspector = valueRowsOption && arguments[2].text == "true"
    if (valueRowsInspector && (!writable || valueRowsInspectorKind(declared) == null)) {
        c.failAt(nameToken, "valueRowsInspector requires a writable List<List<Boolean?>> or List<List<String?>> or their nonnullable counterparts, " +
            "or supported Boolean, String, or narrow integer row maps, Int32 row arrays, or finite Float and Double rows")
        return null
    }
    if (exactInt64Inspector && (!writable || exactInt64InspectorHint(declared) == null)) {
        c.failAt(nameToken, "exactInt64Inspector requires a writable nullable Int64 list, nullable scalar map, " +
            "Int64 row list or row map, or a supported generated enum shape")
        return null
    }
    val range = if (exactInt64Option || valueRowsOption) "" else readExportRange(c, export)
    if (c.failed) return null
    val nullable = declared.endsWith("?")
    val rawType = declared.removeSuffix("?")
    // P5-23 — `List<W?>` / `Map<String, W?>` for a Node element: the element's `?` becomes a flag and the container
    // is checked from here on exactly as its non-null spelling.
    val elementNullable = (rawType.startsWith("List<") || rawType.startsWith("Map<")) &&
        containerElementType(rawType).endsWith("?")
    val nullableValueCollection = isNullableIntegerDictionary(rawType) || isNullableIntegerList(rawType) ||
        nullableScalarElement(rawType) != null
    val type = if (elementNullable && !nullableValueCollection) rawType.replace("?>", ">") else rawType
    if (elementNullable && !nullableValueCollection) {
        val element = containerElementType(type)
        if (element != "Node" && element != "Node2D" && !isNodeWrapperElement(element) && !isReferenceElement(element) &&
            !isScriptElement(element)) {
            c.failAt(
                nameToken,
                "`@Export …: $declared` — only a container of a Node or Resource class may declare nullable elements " +
                    "as empty Inspector slots; supported scalar and engine enum collections can store nullable values",
            )
            return null
        }
    }
    if (type in scriptClassIndex && !isScriptExport(type)) {
        val ref = scriptClassIndex.getValue(type)
        c.failAt(
            nameToken,
            "`@Export …: $declared` names the script class `$type`, which " +
                (if (ref.globalName == null) "is not a `@GlobalClass` — the Inspector filters an object export by a " +
                    "global class name, which is why GDScript needs `class_name` for the same export"
                else "derives from ${ref.baseType}, which has no Inspector picker (a script-typed export has to be a " +
                    "Resource-like or a Node class)"),
        )
        return null
    }
    if (type in emptyValueExports && !nullable) {
        c.failAt(
            nameToken,
            "`@Export …: $declared` must be declared `$type?` with `null` as its default — a ${if (type == "Callable") "Callable" else "Signal"} " +
                "has no literal form, and the empty `${if (type == "Callable") "Callable()" else "Signal()"}` an unset GDScript export holds is `null` here",
        )
        return null
    }
    if (nullable && !isObjectExport(type) && type !in emptyValueExports) {
        c.failAt(
            nameToken,
            "`@Export …: $declared` — only an object export (`Node?`, `Node2D?`, `RefCounted?`, or a wrapped " +
                "Resource/Node class such as `Texture2D?`) may be nullable; " +
                "a nullable scalar or container has no engine value that means \"absent\"",
        )
        return null
    }
    val engine = if (isObjectExport(type)) boundaryType(type)
        else engineTypes[type] ?: wrappedEngineTypes[type] ?: scriptEnumType(type) ?: scriptContainerType(type)
            ?: engineEnumTypes[type] ?: resourceMapShape(type)?.boundaryType() ?: resourceGroupShape(type)?.boundaryType() ?: generatedKeyDictionaryBoundary(type)
    if (engine == null) {
        c.failAt(
            nameToken,
            "`@Export …: $type` is outside the property subset — supported boundary types are " +
                "$supportedBoundaryTypes (Int/Float cross as INT/FLOAT, range-checked and narrowed)",
        )
        return null
    }
    if (!engine.exportable && !isObjectExport(type)) {
        c.failAt(nameToken, exportRefusal(type))
        return null
    }
    val nodeElement = isNodeElement(containerElementType(type))
    if ((isNodeExport(type) || nodeElement) && !engineDerives(baseType, "Node")) {
        c.failAt(
            nameToken,
            "`@Export …: $declared` needs a `Node`-derived script class, and this one derives from $baseType — " +
                "GDScript refuses the same export",
        )
        return null
    }
    if (isObjectExport(type) && !nullable) {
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
    if (range.isNotEmpty() && type !in listOf("Long", "Double", "Int", "Float", "Short", "Byte")) {
        c.failAt(keywordToken, "range hints require a numeric property")
        return null
    }
    // The declaration has to be over: a `;`, the body's closing brace, or the author moving to the next line.
    if (!c.eatPunct(";") && !c.atEnd && !c.isPunct("}") && c.cur().line == nameToken.line) {
        c.fail("after the default of `$name` the declaration has to end (a `;`, the closing brace, or a new line)")
        return null
    }
    val accessorInfo = readExportAccessors(c, name, type, writable, declared) ?: return null
    val accessors = accessorInfo.any
    if (accessors && ParsedProperty(name, type, literal, null, writable).holdsReferences()) {
        // Matrix 2.9 (P5-103) — a scalar reference export composes with the author's accessors: a getter alone keeps
        // the appended ownership setter, a block setter is wrapped ([setterOwnershipEdits]). A container keeps its
        // refusal (its accessor also reattaches the owning container), as does a setter the wrap cannot cover.
        val refusal = when {
            type.contains("<") -> "is a container of references — its generated accessor also moves the property's " +
                "claim between owning containers (ExportedRefs.reattach), which an author's accessor cannot be composed with"
            accessorInfo.setterExpression -> "has an expression-bodied setter — the ownership rule is wrapped around a " +
                "block body; write `set(value) { … }`"
            accessorInfo.setterReturns -> "has a `return` inside its setter — the ownership rule runs after the body, " +
                "and a return would skip it, leaving the field naming a reference nothing owns"
            else -> null
        }
        if (refusal != null) {
            c.failAt(nameToken, "exported property `$name: $declared` holds a RefCounted reference and $refusal")
            return null
        }
    }
    return ParsedProperty(
        name, type, literal, range.takeIf { it.isNotEmpty() }, writable, declarationEnd = declarationEnd,
        customGetter = accessorInfo.getter, customAccessors = accessors, elementNullable = elementNullable, setterBody = accessorInfo.setterBody,
        exactInt64Inspector = exactInt64Inspector, valueRowsInspector = valueRowsInspector,
    )
}

/**
 * The `get()` / `set(value)` an export may carry after its default (P1-7), answering whether there were any — or
 * null after a refusal.
 *
 * Kotlin puts the accessors on the lines after the initializer, so an accessor is recognised as `get`/`set` followed
 * by `(` at the start of a line; the body is a `{ … }` group or an `= expression` that runs to the next accessor,
 * declaration or closing brace. The boundary facts this reads for:
 *  * a **non-public setter** (`private set`) cannot be reached by the generated write, which lives outside the class
 *    — refused rather than silently demoted to read-only, because the Inspector would still offer the field;
 *  * a `set` on a `val` is Kotlin's own error, named here at the line rather than as a compiler cascade.
 * What the accessor *does* is the author's: it runs on the Inspector's read, the engine's write and the revert,
 * exactly as it does for a Kotlin caller.
 */
/** P5-103 — what [readExportAccessors] found: any accessor, and the shape of a setter's body. */
class ExportAccessors(
    val any: Boolean,
    val getter: Boolean,
    val setterBody: IntRange? = null,
    val setterExpression: Boolean = false,
    val setterReturns: Boolean = false,
)

fun readExportAccessors(c: Cursor, name: String, type: String, writable: Boolean, declared: String): ExportAccessors? {
    val visibility = setOf("private", "protected", "internal", "public")
    fun tok(index: Int): Tok? = if (index < c.end) c.toks[index] else null
    fun isWordAt(index: Int, vararg words: String): Boolean =
        tok(index)?.let { it.kind == TokKind.ID && it.text in words } ?: false
    fun isPunctAt(index: Int, text: String): Boolean =
        tok(index)?.let { it.kind == TokKind.PUNCT && it.text == text } ?: false
    /** Whether an accessor begins at [index]: `get(`/`set(`, or a visibility word followed by `get`/`set`. */
    fun accessorAt(index: Int): Boolean =
        (isWordAt(index, "get", "set") && isPunctAt(index + 1, "(")) ||
            (isWordAt(index, *visibility.toTypedArray()) && isWordAt(index + 1, "get", "set"))
    var found = false
    var getter = false
    var setterBody: IntRange? = null
    var setterExpression = false
    var setterReturns = false
    while (!c.atEnd) {
        // Kotlin only parses an accessor that starts its own line after the initializer.
        if (c.pos > 0 && c.cur().line == c.toks[c.pos - 1].line) break
        // An annotation can belong to the following declaration. Commit the
        // lookahead only after seeing the accessor and keep binding annotations
        // on the normal declaration path (where invalid targets are rejected).
        val start = c.pos
        val annotations = if (c.isPunct("@")) readAnnotations(c, strict = false) else emptyList()
        if (!accessorAt(c.pos)) {
            c.pos = start
            break
        }
        for (annotation in annotations) {
            if (annotation.name !in inertAnnotations) {
                c.failAt(c.toks[annotation.at], "only ${inertAnnotations.joinToString()} are supported on export accessors")
                return null
            }
        }
        var probe = c.pos
        val modifier = if (isWordAt(probe, *visibility.toTypedArray())) c.toks[probe++].text else null
        val word = c.toks[probe]
        if (word.text == "get") getter = true
        if (word.text == "set" && !writable) {
            c.failAt(word, "`$name` is a `val`, so it has no setter to declare — make it `var` or drop the `set`")
            return null
        }
        if (word.text == "set" && modifier != null && modifier != "public") {
            c.failAt(
                word,
                "exported property `$name: $declared` has a `$modifier set` — the generated table writes the property " +
                    "from outside the class, so an Inspector edit could not reach this setter; an export the engine " +
                    "may not write is a `val`",
            )
            return null
        }
        c.pos = probe + 1
        if (c.isPunct("(")) {
            c.skipGroup()
            if (c.eatPunct(":")) readType(c) ?: return null
            if (c.isPunct("{")) {
                val open = c.pos
                c.skipGroup()
                if (word.text == "set") {
                    val close = c.pos - 1
                    setterBody = c.toks[open].end..c.toks[close].start
                    // A plain `return` (not `return@label`, which leaves only a lambda) would skip the ownership step.
                    setterReturns = (open + 1 until close).any { index ->
                        c.toks[index].kind == TokKind.ID && c.toks[index].text == "return" &&
                            !(index + 1 < close && c.toks[index + 1].text == "@")
                    }
                }
            } else if (c.eatPunct("=")) {
                if (word.text == "set") setterExpression = true
                // An expression body runs to the next accessor line, the next declaration, or the closing brace.
                while (!c.atEnd) {
                    if (c.isPunct("}") || c.isPunct(";")) break
                    if (c.isPunct("{") || c.isPunct("(") || c.isPunct("[")) {
                        c.skipGroup()
                        continue
                    }
                    if (c.startsDeclaration()) break
                    if (c.cur().line != c.toks[c.pos - 1].line && accessorAt(c.pos)) break
                    c.pos++
                }
            }
        }
        c.eatPunct(";")
        found = true
    }
    return ExportAccessors(found, getter, setterBody, setterExpression, setterReturns)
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
            "@Export supports `range = \"min,max,step\"` or `exactInt64Inspector = true` or `valueRowsInspector = true` as a single named option",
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
 * Defaults must be values the table can name before a scene runs. References use `null`, and reference-bearing
 * containers use empty factories. Supported value containers use the same literal rules as their scalar elements.
 */
/**
 * P5-14 — `Mode.FAST` (or the bare `FAST` after an import of the entries is *not* read: the table names the entry
 * qualified, so the source has to as well). Answers the qualified spelling and leaves the cursor past the entry.
 */
fun readEnumLiteral(c: Cursor, type: String, what: String): String? {
    val ref = scriptEnumIndex.getValue(type)
    val head = c.cur()
    val dot = c.at(1)
    val entry = c.at(2)
    if (head.kind != TokKind.ID || head.text != type || dot?.text != "." || entry == null || entry.kind != TokKind.ID ||
        entry.text !in ref.entries
    ) {
        c.fail("$what must name one entry of `$type` as `$type.<ENTRY>` (one of ${ref.entries.joinToString(", ")})")
        return null
    }
    c.pos += 3
    return "${ref.qualified}.${entry.text}"
}

fun readEngineEnumConstant(c: Cursor, type: String, what: String): String? {
    val head = c.cur()
    val qualified = readQualifiedName(c)
    val owner = qualified.substringBeforeLast('.', "")
    val constant = qualified.substringAfterLast('.')
    if ((owner != type && "godot.api.$owner" != type) || constant !in scriptEngineEnums.getValue(type).third) {
        c.failAt(head, "$what must name a constant as `${type.removePrefix("godot.api.")}.<CONSTANT>`")
        return null
    }
    return "$type.$constant"
}

/** Kotlin's infix Pair factory does not contextually narrow the key, so preserve an exact literal conversion. */
fun readNarrowRowKeyLiteral(c: Cursor, type: String, name: String): String? {
    val grouped = c.eatPunct("(")
    val literal = readExportValue(c, type, name) ?: return null
    if ((if (grouped) c.eatPunct(")") else !literal.startsWith("-")) && c.eatPunct(".") && c.eatWord("to$type") &&
        c.eatPunct("(") && c.eatPunct(")")
    ) {
        return "($literal).to$type()"
    }
    c.fail("exported default for `$name` requires a $type key literal converted with `($literal).to$type()`")
    return null
}

/** Read the same literals accepted for scalar exports, with literal text keys for a map. */
fun readExportCollectionLiteral(
    c: Cursor, element: String, name: String, list: Boolean, intKeys: Boolean, maxEntries: Int? = null,
    enumKey: String? = null, intKeyType: String = "Long", unsignedRowCells: Boolean = false, nameKeys: Boolean = false,
): String? {
    val factory = if (list) "listOf" else "mapOf"
    val what = "exported default for `$name`"
    if (!c.isWord(factory)) {
        c.fail("$what must use `$factory` with literal values")
        return null
    }
    c.pos++
    if (!c.eatPunct("(")) {
        c.fail("$what must open the `$factory` argument list")
        return null
    }
    val entries = mutableListOf<String>()
    while (!c.eatPunct(")")) {
        val key = if (list) null else if (intKeys) {
            val literal = when {
                enumKey == null && intKeyType == "ULong" -> readUnsignedRowLiteral(c, what, "key")
                enumKey == null && intKeyType in setOf("Byte", "UByte", "Short", "UShort") ->
                    readNarrowRowKeyLiteral(c, intKeyType, name)
                enumKey == null -> readExportValue(c, intKeyType, name)
                engineEnumDescriptor(enumKey)?.second == true ->
                    readBitfieldExportValue(c, enumKey, "$what key", inMapPair = false)
                else -> readEngineEnumConstant(c, enumKey, "$what key")
            } ?: return null
            if (!c.eatWord("to")) {
                c.fail("$what needs an ${if (enumKey == null) "integer literal" else "enum constant"} key followed by `to`")
                return null
            }
            literal
        } else if (nameKeys) {
            val literal = readExportValue(c, "StringName", name) ?: return null
            if (!c.eatWord("to")) {
                c.fail("$what needs its StringName literal key followed by `to`")
                return null
            }
            literal
        } else {
            val token = c.at(0)
            val separator = c.at(1)
            if (token?.kind != TokKind.STR || !token.plain || separator?.kind != TokKind.ID || separator.text != "to") {
                c.fail("$what needs a plain string key followed by `to`")
                return null
            }
            c.pos += 2
            c.slice(token)
        }
        val value = when {
            maxEntries != null && (element.startsWith("Map<Long, ") || element.startsWith("Map<ULong, ")) &&
                containerElementType(element).removeSuffix("?") in setOf("Int", "Long", "ULong", "Double") -> {
                val innerKey = element.substringAfter("<").substringBefore(",")
                val cell = containerElementType(element)
                readExportCollectionLiteral(c, cell, name, list = false, intKeys = true,
                    maxEntries = maxEntries, intKeyType = innerKey, unsignedRowCells = cell.removeSuffix("?") == "ULong")
                    ?: return null
            }
            (engineEnumRowShape("List<$element>") != null || element == "List<Boolean>" || element == "List<String>" || element == "List<Long>" || element == "List<Long?>" || element == "List<Int>" || element == "List<Int?>" || element == "List<UInt>" || element == "List<UInt?>" || element == "List<Short>" || element == "List<Short?>" || element == "List<UShort>" || element == "List<UShort?>" || element == "List<Byte>" || element == "List<Byte?>" || element == "List<UByte>" || element == "List<UByte?>" || element == "List<String?>" || element == "List<Boolean?>" || element == "List<Double>" || element == "List<Double?>") &&
                maxEntries != null ->
                readExportCollectionLiteral(
                    c, containerElementType(element), name, list = true, intKeys = false, maxEntries = maxEntries,
                    unsignedRowCells = element == "List<ULong>" || element == "List<ULong?>",
                ) ?: return null
            element.endsWith("?") && c.eatWord("null") -> "null"
            unsignedRowCells -> readUnsignedRowLiteral(c, what, "cell") ?: return null
            else -> readExportValue(c, element.removeSuffix("?"), name, inMapPair = key != null) ?: return null
        }
        if (maxEntries != null && element.removeSuffix("?") == "Double" && value != "null" &&
            value.replace("_", "").toDoubleOrNull()?.isFinite() != true
        ) {
            c.fail("$what requires finite Double row cells")
            return null
        }
        if (list && maxEntries != null && element.removeSuffix("?") == "Float" && value != "null") {
            val literal = value.dropLast(1).replace("_", "")
            val narrowed = literal.toFloatOrNull()
            val nonzero = literal.lowercase().substringBefore('e').any { it in '1'..'9' }
            if (narrowed == null || !narrowed.isFinite() || (narrowed == 0.0f && nonzero)) {
                c.fail("$what requires finite Float row cells that do not underflow to zero")
                return null
            }
        }
        entries.add(if (key == null) value else "$key to $value")
        if (maxEntries != null && entries.size > maxEntries) {
            c.fail("$what exceeds $maxEntries entries in the outer collection or a row")
            return null
        }
        if (!c.eatPunct(",") && !c.isPunct(")")) {
            c.fail("$what must separate literal values with commas")
            return null
        }
    }
    if (entries.isEmpty()) return "$factory()"
    val valueType = if (element.removeSuffix("?") == "StringName") "godot.scripting.$element" else qualifiedValueType(element)
    val keyType = enumKey ?: when {
        intKeys -> intKeyType
        nameKeys -> "godot.scripting.StringName"
        else -> "String"
    }
    val factoryTypes = if (list) valueType else "$keyType, $valueType"
    return "kotlin.collections.$factory<$factoryTypes>(${entries.joinToString(", ")})"
}

/** A full-width ULong literal is permitted only inside the signed-bit wire row shapes. */
fun readUnsignedRowLiteral(c: Cursor, what: String, part: String): String? {
    val token = c.at(0)
    val literal = token?.let(c::slice).orEmpty()
    if (token?.kind != TokKind.NUM || !Regex("(0|[1-9](?:[0-9_]*[0-9])?)[uU]L?").matches(literal) ||
        literal.replace("_", "").trimEnd('L').dropLast(1).toULongOrNull() == null
    ) {
        c.fail("$what requires a decimal ULong row $part with a u or uL suffix")
        return null
    }
    c.pos++
    return literal
}

fun readExportLiteral(c: Cursor, type: String, name: String): String? {
    if (!c.eatPunct("=")) {
        c.fail("exported property `$name` needs a literal initializer — that value is the revert default")
        return null
    }
    val literal = readExportValue(c, type, name) ?: return null
    if (engineEnumDescriptor(type)?.second != true || !literal.startsWith("(")) return literal

    val what = "exported default for `$name`"
    val onNewLine = !c.atEnd && c.cur().line > c.toks[c.pos - 1].line
    val accessor = onNewLine && (c.isWord("get") || c.isWord("set") ||
        (c.word() in setOf("private", "protected", "internal", "public") && c.at(1)?.text in setOf("get", "set")))
    if (!c.startsDeclaration() && !c.isPunct(";") && !c.isPunct("}") && !accessor) {
        c.fail("$what supports only named bitfield constants joined by `or`")
        return null
    }
    return literal
}

fun readBitfieldExportValue(c: Cursor, type: String, what: String, inMapPair: Boolean): String? {
    val grouped = c.eatPunct("(")
    if (c.atEnd) {
        c.fail("$what must name a bitfield constant")
        return null
    }
    val first = readEngineEnumConstant(c, type, what) ?: return null
    // Kotlin parses ungrouped `key to first or second` as `(key to first) or second`.
    if (inMapPair && !grouped && c.isWord("or")) {
        c.fail("$what must parenthesize a bitfield combination after `to`")
        return null
    }
    val constants = mutableListOf(first)
    while (c.eatWord("or")) {
        if (c.atEnd) {
            c.fail("$what must end with a named bitfield constant")
            return null
        }
        constants.add(readEngineEnumConstant(c, type, what) ?: return null)
    }
    if (grouped && !c.eatPunct(")")) {
        c.fail("$what must close the named bitfield value with `)`")
        return null
    }
    return if (grouped || constants.size > 1) constants.joinToString(" or ", prefix = "(", postfix = ")") else first
}

fun readExportValue(c: Cursor, type: String, name: String, inMapPair: Boolean = false): String? {
    val negative = c.eatPunct("-")
    if (c.atEnd) {
        c.fail("exported property `$name` needs a literal initializer")
        return null
    }
    val token = c.cur()
    val spelled = if (negative) "-${c.slice(token)}" else c.slice(token)
    val result: String = when {
        isScriptEnum(type) -> readEnumLiteral(c, type, "exported default for `$name`") ?: return null
        type in scriptEngineEnums -> {
            if (negative) {
                c.fail("exported default for `$name` cannot negate a Godot enum or bitfield constant")
                return null
            }
            val what = "exported default for `$name`"
            if (engineEnumDescriptor(type)?.second == true) readBitfieldExportValue(c, type, what, inMapPair) ?: return null
            else readEngineEnumConstant(c, type, what) ?: return null
        }
        type in mathTypes -> {
            if (negative) c.pos--
            readMathLiteral(c, type, "exported default for `$name`") ?: return null
        }
        // P5-27 — `StringName("…")` with a plain string literal.
        type == "StringName" -> {
            val open = c.at(1)
            val text = c.at(2)
            val close = c.at(3)
            if (negative || token.kind != TokKind.ID || token.text != "StringName" || open?.text != "(" ||
                text == null || text.kind != TokKind.STR || !text.plain || close?.text != ")"
            ) {
                c.fail("exported default for `$name` must be `StringName(\"…\")` with a plain string literal")
                return null
            }
            c.pos += 4
            "godot.scripting.StringName(${c.slice(text)})"
        }
        // P2-10 — `NodePath("…")` with a plain string literal.
        type == "NodePath" -> {
            val open = c.at(1)
            val text = c.at(2)
            val close = c.at(3)
            if (negative || token.kind != TokKind.ID || token.text != "NodePath" || open?.text != "(" ||
                text == null || text.kind != TokKind.STR || !text.plain || close?.text != ")"
            ) {
                c.fail("exported default for `$name` must be `NodePath(\"…\")` with a plain string literal")
                return null
            }
            c.pos += 4
            "godot.scripting.NodePath(${c.slice(text)})"
        }
        isObjectExport(type) || type in emptyValueExports -> {
            if (negative || token.kind != TokKind.ID || token.text != "null") {
                c.fail("exported default for `$name` must be `null`: a reference is set by the scene, never by the " +
                    "source")
                return null
            }
            c.pos++
            spelled
        }
        !negative && isNumericGroupMap(type) -> return readExportCollectionLiteral(
            c, type.substringAfter(", ").removeSuffix(">"), name,
            list = false, intKeys = hasIntegerDictionaryKeys(type), maxEntries = 256,
            intKeyType = unsignedGroupMap(type)?.outerKey ?: "Long",
            nameKeys = unsignedGroupMap(type)?.outerKey == "StringName" || isNamedDoubleGroupMap(type),
        )
        !negative && (isInt32Rows(type) || isDoubleRows(type) || isValueRowMap(type) || type == "List<List<Boolean>>" || type == "List<List<String>>" || engineEnumRowShape(type) != null || type == "List<List<Long>>" || type == "List<List<Long?>>" || type == "List<List<String?>>" ||
            type == "List<List<Boolean?>>" || type == "Map<String, List<Long>>" || type == "Map<String, List<Long?>>" ||
            type == "Map<Long, List<Long>>" || type == "Map<Long, List<Long?>>") -> {
            // Match MAX_VALUE_ROW_SIZE in the runtime bridge for nested method and storage snapshots.
            return readExportCollectionLiteral(
                c, containerElementType(type), name, list = type.startsWith("List<"), intKeys = hasIntegerDictionaryKeys(type),
                maxEntries = 256, enumKey = engineEnumRowShape(type)?.takeIf { it.generatedKey }?.keyType,
                intKeyType = engineEnumRowShape(type)?.takeIf { it.narrowKey || it.unsignedKey }?.keyType ?: "Long",
            )
        }
        type.startsWith("List<") || type.startsWith("Map<") -> {
            val list = type.startsWith("List<")
            val element = containerElementType(type)
            if (!negative && (element in scalarExportTypes || narrowScalar(element) || element in mathTypes ||
                    element == "StringName" || engineEnumDescriptor(element) != null ||
                    isNullableIntegerDictionary(type) || isNullableIntegerList(type) || nullableScalarElement(type) != null)) {
                return readExportCollectionLiteral(c, element, name, list, hasIntegerDictionaryKeys(type),
                    unsignedRowCells = engineEnumKeyedMap(type)?.let { it.primitiveKey && it.cellWidth == "UInt64" } == true,
                    enumKey = engineEnumKeyedMap(type)?.takeUnless { it.primitiveKey }?.keyType,
                    intKeyType = engineEnumKeyedMap(type)?.takeIf { it.primitiveKey }?.keyType ?: "Long")
            }
            val constructor = if (list) "listOf" else "mapOf"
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
        narrowInteger(type) -> {
            if (token.kind != TokKind.NUM || !fitsNarrowInteger(spelled, type)) {
                val suffix = when (type) {
                    "ULong" -> "`u` or `uL` suffix, at most Long.MAX_VALUE"
                    "UInt", "UShort", "UByte" -> "`u` suffix"
                    else -> "no `L` suffix"
                }
                c.fail("exported default `$spelled` for `$name` must be $type literal in range ($suffix)")
                return null
            }
            c.pos++
            spelled
        }
        type == "Float" -> {
            if (token.kind != TokKind.NUM || !isFloatLiteral(spelled)) {
                c.fail("exported default `$spelled` for `$name` must be a Float literal (an `f` suffix)")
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

/**
 * P2-1 — `Vector2(1.0, -2.5)` and friends as an exported default: the type's own constructor, its component count,
 * and one numeric literal per component (decimal for real_t/Color, integer for `Vector2i`). Answers the
 * fully-qualified text the table emits, with the cursor left after the closing parenthesis, or null after a refusal.
 */
fun readMathLiteral(c: Cursor, type: String, what: String): String? {
    val spec = mathTypes.getValue(type)
    val start = c.cur()
    fun refuse(detail: String): String? {
        c.failAt(start, "$what must be `$type(…)` with ${if (spec.minArgs == spec.maxArgs) "${spec.minArgs}" else "${spec.minArgs} or ${spec.maxArgs}"} " +
            "${if (spec.integer) "integer" else "decimal"} literal(s) — $detail")
        return null
    }
    var name = c.word() ?: return refuse("found `${c.slice(start)}`")
    c.pos++
    // `godot.scripting.Vector2(...)` is the same constructor, spelled qualified.
    while (c.isPunct(".")) {
        c.pos++
        name = c.word() ?: return refuse("the qualified name does not end in a type")
        c.pos++
    }
    if (name != type) return refuse("`$name(…)` is not the declared type")
    if (!c.eatPunct("(")) return refuse("the constructor needs its arguments")
    val parts = ArrayList<String>()
    while (!c.isPunct(")")) {
        val negative = c.eatPunct("-")
        val token = c.cur()
        val text = (if (negative) "-" else "") + c.slice(token)
        val valid = token.kind == TokKind.NUM &&
            (if (spec.integer) isIntegerLiteral(text) && !text.endsWith("L") else isDoubleLiteral(text) && !text.endsWith("f") && !text.endsWith("F"))
        if (!valid) return refuse("`$text` is not a ${if (spec.integer) "plain integer" else "decimal"} literal")
        parts.add(text)
        c.pos++
        if (!c.eatPunct(",") && !c.isPunct(")")) return refuse("the arguments are literals separated by commas")
    }
    c.pos++
    if (parts.size !in spec.minArgs..spec.maxArgs) return refuse("${parts.size} given")
    return "godot.scripting.$type(${parts.joinToString(", ")})"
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
    val debugFields = ArrayList<DebugField>()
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
        annotations.firstOrNull { it.name in classAnnotations }?.let { misplaced ->
            body.failAt(if (misplaced.at >= 0) body.toks[misplaced.at] else body.cur(),
                "@${misplaced.name} annotates a script class, not one of its members")
            return null
        }
        val export = annotations.firstOrNull { it.name == "Export" }
        val engineRead = annotations.any { it.name == "GodotRead" }
        if (engineRead && (keyword != "val" || visibility != null || export != null)) {
            body.fail("@GodotRead requires a public non-exported val")
            return null
        }
        val signaled = annotations.any { it.name == "Signal" }
        when {
            keyword == "fun" -> {
                if (export != null) {
                    body.fail("@Export annotates a property, not a method")
                    return null
                }
                val rpcAnnotation = annotations.firstOrNull { it.name == "Rpc" }
                if (rpcAnnotation != null && (visibility != null || signaled)) {
                    body.failAt(
                        if (rpcAnnotation.at >= 0) body.toks[rpcAnnotation.at] else body.cur(),
                        if (signaled) "@Rpc and @Signal on one declaration — a signal is emitted, not called remotely"
                        else "@Rpc on a `$visibility` method — the method is not mounted, so no peer could reach it",
                    )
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
                    final = "final" in modifiers,
                )
                if (method.arguments.any { it.type == "MeshBlendShapeArrays" } ||
                    (method.returnType == "MeshBlendShapeArrays" &&
                        (!engineDerives(chain.baseType, "Mesh") || method.name != "_surface_get_blend_shape_arrays" ||
                            method.arguments.map { it.type } != listOf("Long") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "MeshBlendShapeArrays requires Mesh._surface_get_blend_shape_arrays(surface: Long): MeshBlendShapeArrays")
                    return null
                }
                if (method.arguments.any { it.type == "PrimitiveMeshArrays" } ||
                    (method.returnType == "PrimitiveMeshArrays" &&
                        (!engineDerives(baseType, "PrimitiveMesh") || method.name != "_create_mesh_array" ||
                            method.arguments.isNotEmpty() || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "PrimitiveMeshArrays is only a return type for PrimitiveMesh._create_mesh_array()")
                    return null
                }
                val typedFontListArgs = typedFontListArgumentTypes(chain.baseType, method.name)
                if (typedFontListArgs != null &&
                    (method.returnType != "List<Vector2i>" || method.arguments.map { it.type } != typedFontListArgs ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "TextServerExtension.${method.name} requires " +
                        "${typedFontListArgs.joinToString(prefix = "(", postfix = ")")}: List<Vector2i>")
                    return null
                }
                if (isTextServerStructuredParser(chain.baseType, method.name) &&
                    (method.returnType != "List<Vector3i>" ||
                        method.arguments.map { it.type } != listOf("godot.api.TextServer.StructuredTextParser", "Any?", "String") ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "TextServerExtension._parse_structured_text requires " +
                        "(parser: TextServer.StructuredTextParser, args: Any?, text: String): List<Vector3i>")
                    return null
                }
                if (isVisualShaderCodeVirtual(chain.baseType, method.name) &&
                    (method.returnType != "String" ||
                        method.arguments.map { it.type } != listOf(
                            "List<String>", "List<String>", "godot.api.Shader.Mode", "godot.api.VisualShader.Type",
                        ) ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken,
                        "VisualShaderNodeCustom._get_code requires (List<String>, List<String>, Shader.Mode, VisualShader.Type): String")
                    return null
                }
                if (engineDerives(chain.baseType, "VisualShaderNodeCustom")) {
                    val signature = when (method.name) {
                        "_get_property_options" -> Triple("PackedStringArray", listOf("Long"),
                            "(index: Long): PackedStringArray")
                        "_get_global_code" -> Triple("String", listOf("godot.api.Shader.Mode"),
                            "(mode: Shader.Mode): String")
                        "_get_func_code" -> Triple("String", listOf("godot.api.Shader.Mode", "godot.api.VisualShader.Type"),
                            "(mode: Shader.Mode, stage: VisualShader.Type): String")
                        else -> null
                    }
                    if (signature != null && (method.returnType != signature.first ||
                            method.arguments.map { it.type } != signature.second ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                    ) {
                        body.failAt(parsed.nameToken, "VisualShaderNodeCustom." + method.name + " requires " + signature.third)
                        return null
                    }
                }
                if (engineDerives(chain.baseType, "GLTFDocumentExtension") && method.name == "_import_post_parse" &&
                    (method.returnType != "godot.api.GodotError" || method.arguments.map { it.type } != listOf("GLTFState") ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken,
                        "GLTFDocumentExtension._import_post_parse requires (state: GLTFState): GodotError")
                    return null
                }
                if (engineDerives(chain.baseType, "GLTFDocumentExtension")) {
                    val signature = when (method.name) {
                        "_convert_scene_node" -> Triple(null, listOf("GLTFState", "GLTFNode", "Node"),
                            "(state: GLTFState, gltfNode: GLTFNode, sceneNode: Node): Unit")
                        "_export_post_convert" -> Triple("godot.api.GodotError", listOf("GLTFState", "Node"),
                            "(state: GLTFState, root: Node): GodotError")
                        "_export_preserialize" -> Triple("godot.api.GodotError", listOf("GLTFState"),
                            "(state: GLTFState): GodotError")
                        else -> null
                    }
                    if (signature != null && (method.returnType != signature.first ||
                            method.arguments.map { it.type } != signature.second ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                    ) {
                        body.failAt(parsed.nameToken, "GLTFDocumentExtension." + method.name + " requires " + signature.third)
                        return null
                    }
                }
                val glyphContoursVirtual = engineDerives(chain.baseType, "TextServerExtension") &&
                    method.name == "_font_get_glyph_contours"
                if (method.arguments.any { it.type == "FontGlyphContours" } ||
                    ((glyphContoursVirtual || method.returnType == "FontGlyphContours") &&
                        (!glyphContoursVirtual || method.returnType != "FontGlyphContours" ||
                            method.arguments.map { it.type } != listOf("RID", "Long", "Long") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "FontGlyphContours requires TextServerExtension._font_get_glyph_contours(font: RID, size: Long, index: Long): FontGlyphContours")
                    return null
                }
                if (method.arguments.any { it.type == "FontVariationAxes" } ||
                    (method.returnType == "FontVariationAxes" &&
                        (!engineDerives(chain.baseType, "TextServerExtension") ||
                            method.name != "_font_supported_variation_list" ||
                            method.arguments.map { it.type } != listOf("RID") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "FontVariationAxes requires TextServerExtension._font_supported_variation_list(font: RID): FontVariationAxes")
                    return null
                }
                if (method.arguments.any { it.type == "ShapedTextObjectKeys" } ||
                    (method.returnType == "ShapedTextObjectKeys" &&
                        (!engineDerives(chain.baseType, "TextServerExtension") || method.name != "_shaped_text_get_objects" ||
                            method.arguments.map { it.type } != listOf("RID") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "ShapedTextObjectKeys requires TextServerExtension._shaped_text_get_objects(shaped: RID): ShapedTextObjectKeys")
                    return null
                }
                if (method.arguments.any { it.type == "XrSystemInfo" } ||
                    (method.returnType == "XrSystemInfo" &&
                        (!engineDerives(chain.baseType, "XRInterfaceExtension") || method.name != "_get_system_info" ||
                            method.arguments.isNotEmpty() || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "XrSystemInfo requires XRInterfaceExtension._get_system_info(): XrSystemInfo")
                    return null
                }
                val supportedFeaturesVirtual = engineDerives(chain.baseType, "TextServerExtension") &&
                    method.name == "_font_supported_feature_list"
                if (method.arguments.any { it.type == "FontSupportedFeatures" } ||
                    ((supportedFeaturesVirtual || method.returnType == "FontSupportedFeatures") &&
                        (!supportedFeaturesVirtual || method.returnType != "FontSupportedFeatures" ||
                            method.arguments.map { it.type } != listOf("RID") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "FontSupportedFeatures requires TextServerExtension._font_supported_feature_list(font: RID): FontSupportedFeatures")
                    return null
                }
                val openTypeNamesVirtual = engineDerives(chain.baseType, "TextServerExtension") &&
                    method.name == "_font_get_ot_name_strings"
                if (method.arguments.any { it.type == "FontOpenTypeNames" } ||
                    ((openTypeNamesVirtual || method.returnType == "FontOpenTypeNames") &&
                        (!openTypeNamesVirtual || method.returnType != "FontOpenTypeNames" ||
                            method.arguments.map { it.type } != listOf("RID") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "FontOpenTypeNames requires TextServerExtension._font_get_ot_name_strings(font: RID): FontOpenTypeNames")
                    return null
                }
                val coordinatesVirtual = engineDerives(chain.baseType, "TextServerExtension") &&
                    method.name in setOf("_font_get_variation_coordinates", "_font_set_variation_coordinates")
                if (method.returnType == "FontVariationCoordinates" ||
                    method.arguments.any { it.type == "FontVariationCoordinates" }
                ) {
                    val parameters = method.arguments.map { it.type }
                    val getter = method.name == "_font_get_variation_coordinates" &&
                        parameters == listOf("RID") && method.returnType == "FontVariationCoordinates"
                    val setter = method.name == "_font_set_variation_coordinates" &&
                        parameters == listOf("RID", "FontVariationCoordinates") && method.returnType == null
                    if (!coordinatesVirtual || (!getter && !setter) ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken,
                            "FontVariationCoordinates requires TextServerExtension's variation coordinate callbacks")
                        return null
                    }
                }
                val featureArgument = method.arguments.any { it.type == "FontFeatureOverrides" }
                if (featureArgument || method.returnType == "FontFeatureOverrides") {
                    val parameters = method.arguments.map { it.type }
                    val getter = method.name == "_font_get_opentype_feature_overrides" &&
                        parameters == listOf("RID") && method.returnType == "FontFeatureOverrides"
                    val setter = method.name == "_font_set_opentype_feature_overrides" &&
                        parameters == listOf("RID", "FontFeatureOverrides") && method.returnType == null
                    if (!engineDerives(chain.baseType, "TextServerExtension") || (!getter && !setter) ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken,
                            "FontFeatureOverrides requires TextServerExtension's OpenType feature override callbacks")
                        return null
                    }
                }
                val sizeCacheInfoVirtual = engineDerives(chain.baseType, "TextServerExtension") &&
                    method.name == "_font_get_size_cache_info"
                if (method.arguments.any { it.type == "FontSizeCacheInfo" } ||
                    ((sizeCacheInfoVirtual || method.returnType == "FontSizeCacheInfo") &&
                        (!sizeCacheInfoVirtual || method.returnType != "FontSizeCacheInfo" ||
                            method.arguments.map { it.type } != listOf("RID") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "FontSizeCacheInfo requires TextServerExtension._font_get_size_cache_info(font: RID): FontSizeCacheInfo")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "CameraFeedFormatParameters" } &&
                    (!engineDerives(chain.baseType, "CameraFeed") || method.name != "_set_format" ||
                        method.arguments.map { it.type } != listOf("Long", "CameraFeedFormatParameters") ||
                        method.returnType != "Boolean" || method.arguments.any { it.vararg || it.default != null } ||
                        signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken,
                        "CameraFeedFormatParameters requires CameraFeed._set_format(Long, CameraFeedFormatParameters): Boolean")
                    return null
                }
                if (method.arguments.any { it.type == "CameraFeedFormats" }) {
                    body.failAt(parsed.nameToken, "CameraFeedFormats is a return type only")
                    return null
                }
                if (method.returnType == "CameraFeedFormats" &&
                    (chain.baseType != "CameraFeed" || method.name != "_get_formats" ||
                        method.arguments.isNotEmpty() || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "CameraFeedFormats requires CameraFeed._get_formats()")
                    return null
                }
                if (method.returnType == "List<NodePath>" ||
                    (method.arguments.any { it.type == "List<NodePath>" } &&
                        (chain.baseType != "GLTFDocumentExtension" || method.name != "_import_object_model_property" ||
                            method.arguments.map { it.type } != listOf("GLTFState", "PackedStringArray", "List<NodePath>") ||
                            method.arguments.any { it.vararg || it.default != null } ||
                            method.returnType !in setOf("GLTFObjectModelProperty?", "GltfObjectModelMapping?") || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "List<NodePath> is the exact typed partial-path argument of " +
                        "GLTFDocumentExtension._import_object_model_property() only")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "GltfObjectModelMapping" } ||
                    (method.returnType?.removeSuffix("?") == "GltfObjectModelMapping" &&
                        (!engineDerives(chain.baseType, "GLTFDocumentExtension") || signaled || rpcAnnotation != null ||
                            method.arguments.any { it.vararg || it.default != null } || when (method.name) {
                                "_import_object_model_property" ->
                                    method.arguments.map { it.type } != listOf("GLTFState", "PackedStringArray", "List<NodePath>")
                                "_export_object_model_property" -> method.arguments.map { it.type }.let { args ->
                                    args.size != 6 || args.take(3) != listOf("GLTFState", "NodePath", "Node") ||
                                        args[3] !in setOf("Long", "Int") || args[4] != "GodotObject" || args[5] !in setOf("Long", "Int")
                                }
                                else -> true
                            }))
                ) {
                    body.failAt(parsed.nameToken, "GltfObjectModelMapping is the return of GLTFDocumentExtension " +
                        "object-model import or export callbacks")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "TextureVolumeImages" } ||
                    (method.returnType?.removeSuffix("?") == "TextureVolumeImages" &&
                        (!engineDerives(chain.baseType, "Texture3D") || method.name != "_get_data" ||
                            method.arguments.isNotEmpty() || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "TextureVolumeImages is the return of Texture3D._get_data()")
                    return null
                }
                val exportOptionsArguments = when (chain.baseType) {
                    "EditorExportPlatformExtension" -> emptyList()
                    "EditorExportPlugin" -> listOf("EditorExportPlatform")
                    else -> null
                }
                if (method.arguments.any { it.type == "ExportPresetOptions" } ||
                    (method.returnType == "ExportPresetOptions" &&
                        (!shape.tool || method.name != "_get_export_options" ||
                            method.arguments.map { it.type } != exportOptionsArguments ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "ExportPresetOptions requires @Tool " +
                        "EditorExportPlatformExtension._get_export_options() or " +
                        "EditorExportPlugin._get_export_options(EditorExportPlatform)")
                    return null
                }
                if (method.arguments.any { it.type == "ExportPresetOverrides" } ||
                    (method.returnType == "ExportPresetOverrides" &&
                        (chain.baseType != "EditorExportPlugin" || !shape.tool || method.name != "_get_export_options_overrides" ||
                            method.arguments.map { it.type } != listOf("EditorExportPlatform") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "ExportPresetOverrides requires @Tool " +
                        "EditorExportPlugin._get_export_options_overrides(EditorExportPlatform)")
                    return null
                }
                if (method.arguments.any { it.type == "AudioStreamParameters" }) {
                    body.failAt(parsed.nameToken, "AudioStreamParameters is a return type only")
                    return null
                }
                if (method.returnType == "AudioStreamParameters" &&
                    (chain.baseType != "AudioStream" || method.name != "_get_parameter_list" ||
                        method.arguments.isNotEmpty() || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "AudioStreamParameters requires AudioStream._get_parameter_list()")
                    return null
                }
                // P5-345 — the value is the engine's integer-column Dictionary of color records, and the two classes
                // that ask for it ask the same way: `EditorSyntaxHighlighter` from an editor `@Tool` script, and the
                // runtime `SyntaxHighlighter`, whose `get_line_syntax_highlighting` answers `GDVIRTUAL_CALL(_get_line_syntax_highlighting)`
                // behind its cache and detach guards (scene/resources/syntax_highlighter.cpp:37-53). The `@Tool` is the
                // editor class's own requirement, not a property of the value, so it stays with that base only.
                if (method.returnType == "SyntaxHighlighting" &&
                    ((baseType != "EditorSyntaxHighlighter" && baseType != "SyntaxHighlighter") ||
                        (baseType == "EditorSyntaxHighlighter" && !shape.tool) ||
                        signaled || rpcAnnotation != null ||
                        method.name != "_get_line_syntax_highlighting" ||
                        method.arguments.size != 1 || method.arguments.single().type != "Long" ||
                        method.arguments.single().vararg || method.arguments.single().default != null)
                ) {
                    body.failAt(parsed.nameToken, "SyntaxHighlighting requires " +
                        "_get_line_syntax_highlighting(line: Long) on SyntaxHighlighter, or on a @Tool " +
                        "EditorSyntaxHighlighter")
                    return null
                }
                if (method.arguments.any { it.type == "PreviewMetadata" }) {
                    val expected = when (method.name) {
                        "_generate" -> listOf("GodotObject?", "Vector2i", "PreviewMetadata")
                        "_generate_from_path" -> listOf("String", "Vector2i", "PreviewMetadata")
                        else -> emptyList()
                    }
                    if (chain.baseType != "EditorResourcePreviewGenerator" || !shape.tool || signaled ||
                        rpcAnnotation != null || method.returnType != "GodotObject?" ||
                        method.arguments.map { it.type } != expected ||
                        method.arguments.any { it.vararg || it.default != null }
                    ) {
                        body.failAt(parsed.nameToken, "PreviewMetadata requires @Tool EditorResourcePreviewGenerator." +
                            "_generate(resource: GodotObject?, size: Vector2i, metadata: PreviewMetadata) or " +
                            "_generate_from_path(path: String, size: Vector2i, metadata: PreviewMetadata), returning GodotObject?")
                        return null
                    }
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorHighlighterFactoryResult" } ||
                    (method.returnType?.removeSuffix("?") == "EditorHighlighterFactoryResult" &&
                        (!engineDerives(chain.baseType, "EditorSyntaxHighlighter") || !shape.tool ||
                            method.name != "_create" || method.arguments.isNotEmpty() || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "EditorHighlighterFactoryResult is the return of @Tool EditorSyntaxHighlighter._create")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorGizmoFactoryResult" } ||
                    (method.returnType?.removeSuffix("?") == "EditorGizmoFactoryResult" &&
                        (!engineDerives(chain.baseType, "EditorNode3DGizmoPlugin") || !shape.tool ||
                            method.name != "_create_gizmo" || method.arguments.map { it.type } != listOf("Node3D") ||
                            method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken,
                        "EditorGizmoFactoryResult is the return of @Tool EditorNode3DGizmoPlugin._create_gizmo(node: Node3D)")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorIconResult" } ||
                    method.returnType?.removeSuffix("?") == "EditorIconResult"
                ) {
                    val iconCallback = when {
                        engineDerives(chain.baseType, "EditorPlugin") ->
                            method.name == "_get_plugin_icon" && method.arguments.isEmpty()
                        engineDerives(chain.baseType, "EditorExportPlatformExtension") ->
                            when (method.name) {
                                "_get_logo", "_get_run_icon" -> method.arguments.isEmpty()
                                "_get_option_icon" -> method.arguments.singleOrNull()?.let {
                                    it.type in setOf("Int", "Long") && it.default == null && !it.vararg
                                } == true
                                else -> false
                            }
                        else -> false
                    }
                    if (method.arguments.any { it.type.removeSuffix("?") == "EditorIconResult" } ||
                        !iconCallback || !shape.tool || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken,
                            "EditorIconResult is the return of @Tool EditorPlugin._get_plugin_icon or " +
                                "@Tool EditorExportPlatformExtension._get_logo / _get_run_icon / _get_option_icon")
                        return null
                    }
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorResourceConversionResult" } ||
                    (method.returnType?.removeSuffix("?") == "EditorResourceConversionResult" &&
                        (!engineDerives(chain.baseType, "EditorResourceConversionPlugin") || !shape.tool ||
                            method.name != "_convert" || method.arguments.map { it.type } != listOf("Resource") ||
                            method.arguments.any { it.default != null || it.vararg } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "EditorResourceConversionResult is the return of @Tool " +
                        "EditorResourceConversionPlugin._convert(resource: Resource)")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "PostImportSceneCopy" } ||
                    (method.returnType?.removeSuffix("?") == "PostImportSceneCopy" &&
                        (!engineDerives(chain.baseType, "EditorScenePostImport") || !shape.tool ||
                            method.name != "_post_import" || method.arguments.map { it.type } != listOf("Node") ||
                            method.arguments.any { it.default != null || it.vararg } || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "PostImportSceneCopy is the return of @Tool " +
                        "EditorScenePostImport._post_import(scene: Node)")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "AudioPlaybackHandoff" } ||
                    (method.returnType?.removeSuffix("?") == "AudioPlaybackHandoff" &&
                        (!engineDerives(chain.baseType, "AudioStream") || method.name != "_instantiate_playback" ||
                            method.arguments.isNotEmpty() || signaled || rpcAnnotation != null))
                ) {
                    body.failAt(parsed.nameToken, "AudioPlaybackHandoff is the return of AudioStream._instantiate_playback()")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "TextureImageHandoff" } ||
                    method.returnType?.removeSuffix("?") == "TextureImageHandoff"
                ) {
                    val image = engineDerives(chain.baseType, "Texture2D") && method.name == "_get_image" &&
                        method.arguments.isEmpty()
                    val layer = engineDerives(chain.baseType, "TextureLayered") && method.name == "_get_layer_data" &&
                        method.arguments.singleOrNull()?.let { it.type in setOf("Long", "Int") && it.default == null && !it.vararg } == true
                    if (!(image || layer) || method.arguments.any { it.type.removeSuffix("?") == "TextureImageHandoff" } ||
                        signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "TextureImageHandoff is the return of Texture2D._get_image() or TextureLayered._get_layer_data(layer)")
                        return null
                    }
                }
                val exportCopy = method.returnType?.removeSuffix("?")
                val copyTypes = setOf("ExportResourceCopy", "ExportSceneCopy")
                if (exportCopy in copyTypes || method.arguments.any { it.type.removeSuffix("?") in copyTypes }) {
                    val resource = exportCopy == "ExportResourceCopy" && method.name == "_customize_resource" &&
                        method.arguments.map { it.type } == listOf("Resource", "String")
                    val scene = exportCopy == "ExportSceneCopy" && method.name == "_customize_scene" &&
                        method.arguments.map { it.type } == listOf("Node", "String")
                    if ((!resource && !scene) || !shape.tool || !engineDerives(chain.baseType, "EditorExportPlugin") ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "Export copy results require the @Tool EditorExportPlugin customization callbacks")
                        return null
                    }
                }
                if (method.arguments.any { it.type.removeSuffix("?") in setOf("EditorDockLayoutDraft", "EditorDockLayoutSnapshot") }) {
                    val expected = when (method.name) {
                        "_save_layout_to_config" -> "EditorDockLayoutDraft"
                        "_load_layout_from_config" -> "EditorDockLayoutSnapshot"
                        else -> null
                    }
                    if (!engineDerives(chain.baseType, "EditorDock") || !shape.tool || expected == null ||
                        method.arguments.map { it.type } != listOf(expected, "String") || method.returnType != null ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "Typed dock layout arguments require @Tool EditorDock._save_layout_to_config or _load_layout_from_config")
                        return null
                    }
                }
                if (method.returnType?.removeSuffix("?") == "EditorWorkspaceState" ||
                    method.arguments.any { it.type.removeSuffix("?") == "EditorWorkspaceState" }
                ) {
                    val read = method.name == "_set_state" && method.returnType == null &&
                        method.arguments.singleOrNull()?.type == "EditorWorkspaceState"
                    val write = method.name == "_get_state" && method.returnType == "EditorWorkspaceState" &&
                        method.arguments.isEmpty()
                    if ((!read && !write) || !engineDerives(chain.baseType, "EditorPlugin") || !shape.tool ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "EditorWorkspaceState requires @Tool EditorPlugin._get_state or _set_state")
                        return null
                    }
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorImportSchema" } ||
                    method.returnType?.removeSuffix("?") == "EditorImportSchema"
                ) {
                    val parameters = method.arguments.map { it.type }
                    val regularImport = method.name == "_get_import_options" && engineDerives(chain.baseType, "EditorImportPlugin") &&
                        parameters in listOf(listOf("String", "Long"), listOf("String", "Int"))
                    val postImport = engineDerives(chain.baseType, "EditorScenePostImportPlugin")
                    val sceneImport = when (method.name) {
                        "_get_import_options" -> parameters == listOf("String") &&
                            (postImport || engineDerives(chain.baseType, "EditorSceneFormatImporter"))
                        "_get_internal_import_options" -> postImport && parameters.singleOrNull() in setOf(
                            "Int", "Long", "godot.api.EditorScenePostImportPlugin.InternalImportCategory",
                        )
                        else -> false
                    }
                    if ((!regularImport && !sceneImport) || !shape.tool ||
                        method.returnType != "EditorImportSchema" || method.arguments.any { it.vararg || it.default != null } ||
                        signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken,
                            "EditorImportSchema requires a supported @Tool import-options callback")
                        return null
                    }
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorImportValues" }) {
                    val expected = when (method.name) {
                        "_get_option_visibility" -> listOf("String", "StringName", "EditorImportValues") to "Boolean"
                        "_import" -> listOf("String", "String", "EditorImportValues", "EditorImportOutput", "EditorImportOutput") to "godot.api.GodotError"
                        else -> null
                    }
                    if (!engineDerives(chain.baseType, "EditorImportPlugin") || !shape.tool || expected == null ||
                        method.arguments.map { it.type } != expected.first || method.returnType != expected.second ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "EditorImportValues requires a typed @Tool EditorImportPlugin._get_option_visibility or _import")
                        return null
                    }
                }
                if (method.arguments.any { it.type == "EditorImportOutput" } &&
                    (!engineDerives(chain.baseType, "EditorImportPlugin") || method.name != "_import" ||
                        method.returnType != "godot.api.GodotError" ||
                        method.arguments.map { it.type } !in listOf(
                            listOf("String", "String", "Any?", "EditorImportOutput", "EditorImportOutput"),
                            listOf("String", "String", "EditorImportValues", "EditorImportOutput", "EditorImportOutput"),
                        ) ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "EditorImportOutput requires EditorImportPlugin._import with both output arrays and a GodotError return")
                    return null
                }
                if (method.arguments.any { it.type == "GltfImageExport" || it.type == "GltfTextureExport" }) {
                    val signature = when (method.name) {
                        "_serialize_image_to_bytes" -> listOf("GLTFState", "Image", "GltfImageExport", "String", "Float") to "PackedByteArray"
                        "_serialize_texture_json" -> listOf("GLTFState", "GltfTextureExport", "GLTFTexture", "String") to "godot.api.GodotError"
                        else -> null
                    }
                    if (chain.baseType != "GLTFDocumentExtension" || signature == null || signaled ||
                        rpcAnnotation != null || method.arguments.any { it.vararg || it.default != null } ||
                        method.arguments.map { it.type } != signature.first || method.returnType != signature.second
                    ) {
                        body.failAt(parsed.nameToken, "GltfImageExport and GltfTextureExport require the exact " +
                            "GLTFDocumentExtension image and texture serialization virtuals")
                        return null
                    }
                }
                if (method.arguments.any { it.type == "GltfNodeExport" } &&
                    (chain.baseType != "GLTFDocumentExtension" || signaled || rpcAnnotation != null ||
                        method.returnType != "godot.api.GodotError" || method.name != "_export_node" ||
                        method.arguments.map { it.type } != listOf("GLTFState", "GLTFNode", "GltfNodeExport", "Node?") ||
                        method.arguments.any { it.vararg || it.default != null })
                ) {
                    body.failAt(parsed.nameToken, "GltfNodeExport requires GLTFDocumentExtension._export_node(" +
                        "state: GLTFState, gltfNode: GLTFNode, json: GltfNodeExport, node: Node?) returning GodotError")
                    return null
                }
                if (method.arguments.any { it.type.removeSuffix("?") == "EditorDebuggerPayload" } &&
                    (!engineDerives(chain.baseType, "EditorDebuggerPlugin") || !shape.tool || method.name != "_capture" ||
                        method.arguments.map { it.type } != listOf("String", "EditorDebuggerPayload", "Int") ||
                        method.returnType != "Boolean" || method.arguments.any { it.vararg || it.default != null } ||
                        signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "EditorDebuggerPayload requires @Tool EditorDebuggerPlugin._capture(" +
                        "message: String, data: EditorDebuggerPayload, sessionId: Int): Boolean")
                    return null
                }
                if (method.arguments.any { it.type == "MultiplayerRpcPayload" } &&
                    (!engineDerives(chain.baseType, "MultiplayerAPIExtension") || method.name != "_rpc" ||
                        method.arguments.map { it.type } != listOf("Long", "GodotObject?", "StringName", "MultiplayerRpcPayload") ||
                        method.returnType != "godot.api.GodotError" ||
                        method.arguments.any { it.vararg || it.default != null } || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "MultiplayerRpcPayload requires MultiplayerAPIExtension._rpc(" +
                        "peer: Long, target: GodotObject?, method: StringName, arguments: MultiplayerRpcPayload): GodotError")
                    return null
                }
                if (method.arguments.any { it.type == "GltfNodeJson" }) {
                    val expected = when (method.name) {
                        "_import_node" -> listOf("GLTFState", "GLTFNode", "GltfNodeJson", "Node")
                        "_parse_node_extensions" -> listOf("GLTFState", "GLTFNode", "GltfNodeJson")
                        "_parse_texture_json" -> listOf("GLTFState", "GltfNodeJson", "GLTFTexture")
                        else -> emptyList()
                    }
                    if (chain.baseType != "GLTFDocumentExtension" || signaled || rpcAnnotation != null ||
                        method.returnType != "godot.api.GodotError" || method.arguments.map { it.type } != expected ||
                        method.arguments.any { it.vararg || it.default != null }
                    ) {
                        body.failAt(parsed.nameToken, "GltfNodeJson requires GLTFDocumentExtension._import_node" +
                            "(state: GLTFState, gltfNode: GLTFNode, json: GltfNodeJson, node: Node) or " +
                            "_parse_node_extensions(state: GLTFState, gltfNode: GLTFNode, extensions: GltfNodeJson) or " +
                            "_parse_texture_json(state: GLTFState, json: GltfNodeJson, texture: GLTFTexture), " +
                            "each returning GodotError")
                        return null
                    }
                }
                val editorMenu = method.arguments.firstOrNull { it.type in setOf("FileSystemMenuContext", "SceneTreeMenuContext", "ScriptCodeMenuContext", "EditorPathMenuContext", "EditorObjectMenuContext") }
                if (editorMenu != null &&
                    (chain.baseType != "EditorContextMenuPlugin" || method.name != "_get_menu_options" ||
                        method.arguments.size != 1 || method.returnType != null)
                ) {
                    body.failAt(parsed.nameToken, "${editorMenu.type} is only supported as the sole parameter of " +
                        "`EditorContextMenuPlugin._get_menu_options`")
                    return null
                }
                // P5-346b — the candidate list is this binding's own name for the engine's
                // `GDVIRTUAL1RC(TypedArray<Dictionary>, _filter_code_completion_candidates, TypedArray<Dictionary>)`
                // (scene/gui/code_edit.h:377, bound at scene/gui/code_edit.cpp:3223 and asked at :3897), and it is the
                // **only** engine member that both receives and answers that shape: no other CodeEdit virtual takes a
                // `TypedArray<Dictionary>`, and the two engine getters that do return one (`get_code_completion_options`
                // :2545, `get_code_completion_option` :2566) are generated calls, already spelled
                // `List<Map<String, Any?>>` since P5-332. Two things therefore have to hold, in each direction:
                //  * a method *named* the virtual has to carry the shape the engine will hand it, because
                //    `GDVIRTUAL_IS_OVERRIDDEN` (:3874) and the call at :3897 route by **name** alone — a
                //    `_filter_code_completion_candidates(flag: Boolean)` would be asked an `Array[Dictionary]` it cannot
                //    read, and the only thing that would say so is a runtime argument refusal;
                //  * the spelling has to stay on a CodeEdit chain, where that is the caller it was written for.
                // A *renamed* method may carry the shape, and this round needs it to: `kotlin_custom_code_edit_unbound.kt`
                // is the name-negative for all three virtuals, and a negative that changes the signature proves nothing
                // about the name. The type-checking that keeps the spelling honest is the shape itself, required below
                // whichever of the two ways it was reached.
                if (method.name == "_filter_code_completion_candidates" ||
                    method.arguments.any { it.type == "CodeCompletionOptions" } ||
                    method.returnType == "CodeCompletionOptions"
                ) {
                    if (chain.baseType != "CodeEdit" ||
                        method.arguments.size != 1 || method.arguments.single().type != "CodeCompletionOptions" ||
                        method.arguments.single().vararg || method.arguments.single().default != null ||
                        method.returnType != "CodeCompletionOptions" || signaled || rpcAnnotation != null
                    ) {
                        body.failAt(parsed.nameToken, "CodeCompletionOptions is the parameter and the return of " +
                            "CodeEdit._filter_code_completion_candidates(candidates: CodeCompletionOptions), and a " +
                            "method of that name or of that type has to keep that whole shape on a CodeEdit chain")
                        return null
                    }
                }
                if (method.arguments.any { it.type == "GltfExportProperties" }) {
                    body.failAt(parsed.nameToken, "GltfExportProperties is a return type only")
                    return null
                }
                if (method.returnType == "GltfExportProperties" &&
                    (!engineDerives(chain.baseType, "GLTFDocumentExtension") || method.name != "_export_get_property_list" ||
                        method.arguments.singleOrNull()?.type != "Node" || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "GltfExportProperties requires GLTFDocumentExtension._export_get_property_list(root: Node)")
                    return null
                }
                // P5-347a — `AnimationNodeParameters` names the engine's
                // `GDVIRTUAL0RC(Array, _get_parameter_list)` (scene/animation/animation_tree.h:193, bound at
                // scene/animation/animation_tree.cpp:579, asked at :46), and the writer mounted for it builds the
                // six-key records `PropertyInfo::from_dict` reads. One thing has to hold, and it is not the same thing
                // P5-346b needed: this type is **never** an argument, so the only route by which a spelling could reach
                // the engine is a method the hub calls by name, and `_get_parameter_list` is a name **two** engine
                // classes use with two different readers — `AnimationNode` (:43-57, six keys) and `AudioStream`
                // (scene/resources/audio/audio_stream.cpp:319-326, the same six plus `default_value`). The name alone
                // therefore pins nothing; the type does, and the type has exactly one call site:
                //  * the parameter trigger refuses the shape anywhere it is not answered, because a reader was never
                //    mounted for it — a `kotlin_remember(parameters: AnimationNodeParameters)` would publish a method
                //    whose argument cannot be read, which is the same failure P5-346b's third case is;
                //  * the return trigger demands the name, the chain and the arity, because an `AnimationNode` answering
                //    `_get_parameter_list` under another name is a method the hub never calls, and an `AudioStream`
                //    answering it with this type is a script that named six-key records to a reader that requires the
                //    seventh. The AudioStream rule above already refuses that type off its own base; this one refuses
                //    this type off its own call site, which is why both stay.
                // Unlike P5-346b there is no accepted spelling for a renamed carrier: the unbound twin in
                // `kotlin_custom_animation_node_unbound.kt` answers nothing, so it declares no method of this type at
                // all — an argument-less return-only type has no way to carry the shape without claiming the call site.
                if (method.arguments.any { it.type == "AnimationNodeParameters" }) {
                    body.failAt(parsed.nameToken, "AnimationNodeParameters is a return type only")
                    return null
                }
                if (method.returnType == "AnimationNodeParameters" &&
                    (chain.baseType != "AnimationNode" || method.name != "_get_parameter_list" ||
                        method.arguments.isNotEmpty() || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "AnimationNodeParameters requires AnimationNode._get_parameter_list()")
                    return null
                }
                // P5-347b — `AnimationNodeChildren` names the engine's
                // `GDVIRTUAL0RC(Dictionary, _get_child_nodes)` (scene/animation/animation_tree.h:192, bound at
                // scene/animation/animation_tree.cpp:578, asked at :98 from the C++ virtual the hub calls at :857), and
                // the writer mounted for it builds the pairs that reader walks. The rule keeps the two-part shape of the
                // one above, with the opposite reason in each half:
                //  * the argument trigger refuses because no reader is mounted — and here that is the engine's doing, not
                //    this binding's: `AnimationNode::get_child_nodes` is not `bind_method`-ed anywhere, the only
                //    `_get_child_nodes` name in `_bind_methods` is the `GDVIRTUAL_BIND`, and the one child list scripts
                //    can call (`AnimationNodeBlendTree.get_node_list`,
                //    scene/animation/animation_blend_tree.cpp:1958) answers `Array[StringName]` — the names without the
                //    nodes, which is not a value this record can be read back from;
                //  * the return trigger demands name, chain and arity. The name is unambiguous this time: the other
                //    `_get_child_nodes` in the tree is a C++ template over `Node` children
                //    (editor/scene/3d/node_3d_editor_plugin.cpp:2138) with nothing to do with animation. What the chain
                //    test is for is the four classes that **shadow** the virtual in C++ — `AnimationNodeBlendTree`
                //    (:1584), `AnimationNodeStateMachine` (animation_node_state_machine.cpp:1390),
                //    `AnimationNodeBlendSpace1D` (:153) and `AnimationNodeBlendSpace2D` (animation_blend_space_2d.cpp:59)
                //    each override `get_child_nodes` without chaining to the base, so a script hung on one of them
                //    publishes a method the hub can never reach. Requiring `AnimationNode` keeps the spelling to the
                //    class this round actually drove; a subclass that does *not* override (an `AnimationNodeOneShot`
                //    script, say) would be asked by the engine too, and is deliberately not accepted until a driver has
                //    shown it.
                if (method.arguments.any { it.type == "AnimationNodeChildren" }) {
                    body.failAt(parsed.nameToken, "AnimationNodeChildren is a return type only")
                    return null
                }
                if (method.returnType == "AnimationNodeChildren" &&
                    (chain.baseType != "AnimationNode" || method.name != "_get_child_nodes" ||
                        method.arguments.isNotEmpty() || signaled || rpcAnnotation != null)
                ) {
                    body.failAt(parsed.nameToken, "AnimationNodeChildren requires AnimationNode._get_child_nodes()")
                    return null
                }
                annotations.firstOrNull { it.name == "Rpc" }?.let { rpcAnnotation ->
                    method.rpc = readRpc(body, rpcAnnotation, method.name) ?: return null
                }
                // P5-36 — GDScript's `@export_tool_button`: an Inspector button that calls this method. Like GDScript,
                // only on a tool script (the call needs a real instance in the editor) and only a method the button
                // can call with nothing.
                annotations.firstOrNull { it.name == "ExportToolButton" }?.let { button ->
                    val anchor = if (button.at >= 0) body.toks[button.at] else parsed.nameToken
                    val texts = body.annotationArguments(button).filter { it.kind == TokKind.STR }
                    val others = body.annotationArguments(button).filter { it.kind != TokKind.STR && it.text != "," }
                    if (texts.isEmpty() || texts.size > 2 || others.isNotEmpty() || texts.any { !it.plain }) {
                        body.failAt(anchor, "@ExportToolButton on `${method.name}` takes a plain button text and an " +
                            "optional icon name: `@ExportToolButton(\"Reset\")` or `@ExportToolButton(\"Reset\", \"Reload\")`")
                        return null
                    }
                    if (!shape.tool) {
                        body.failAt(anchor, "@ExportToolButton on `${method.name}` needs a `@Tool` script class — the " +
                            "button calls the method in the editor, where only a tool script has a real instance " +
                            "(GDScript's `@export_tool_button` has the same rule)")
                        return null
                    }
                    if (method.arguments.isNotEmpty() || signaled) {
                        body.failAt(anchor, "@ExportToolButton on `${method.name}` needs a method without parameters — " +
                            "the Inspector calls it with none")
                        return null
                    }
                    method.toolButton = texts.joinToString(",") { body.slice(it).removeSurrounding("\"") }
                }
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
                    if (method.isVararg) {
                        body.failAt(
                            parsed.nameToken,
                            "signal `${method.name}` declares a vararg — a signal's published argument list is " +
                                "its whole shape (`ClassDB`/`Script::get_script_signal_list` carry no vararg flag " +
                                "for signals) and `Node.emitSignal` takes the declaration by reference with a fixed " +
                                "KFunction arity, so a vararg signal has no emitter and no listener contract",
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
                        // P5-8 — a wrapped engine class or a script class is an OBJECT argument like `Node`: the
                        // emission writes its instance id, and the published metadata type is OBJECT.
                        // P5-32 — a nullable argument (`target: Node?`, `count: Long?`) emits NIL for Kotlin's null;
                        // the rule is the non-null type's, applied to what is left after the `?`.
                        val baseType = argument.type.removeSuffix("?")
                        val objectArgument = baseType in wrappedClassTypes || baseType in scriptClassIndex
                        if (baseType !in signalArgumentTypes && !objectArgument) {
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
                                "and the table can only run one body for it " +
                                "(${describeSignature(clash.second)} vs ${describeSignature(method)}). " +
                                "Use distinct Godot method names or non-overlapping argument counts"),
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
                if (annotations.any { it.name == "Rpc" }) {
                    body.fail("@Rpc annotates a method, not a property — a peer calls a method by name")
                    return null
                }
                if (export == null) {
                    // A plain field never crosses the boundary, so only `@Export` properties are type-constrained.
                    // Matrix 5.5 — a public scalar one still gets a read-only debugger member row.
                    // P5-114 — a `lateinit` field is left out: reading it before assignment throws.
                    val start = body.pos
                    body.pos++
                    val computed = body.skipMember(plainProperty = true)
                    val next = body.pos
                    body.pos = start
                    val listable = "lateinit" !in modifiers
                    if (engineRead) {
                        val field = readDebugField(body, computed)
                        if (field == null || !field.computed || field.type !in debugFieldConversions || field.type == "ULong") {
                            body.fail("@GodotRead requires a getter with an explicit non-null scalar type representable in Variant")
                            return null
                        }
                        debugFields.add(DebugField(field.name, field.type, field.line, computed = true, engineReadable = true))
                    } else if (!listable) Unit
                    else if (visibility == null) readDebugField(body, computed)?.let { debugFields.add(it) }
                    else if (visibility == "private" || visibility == "protected") readDebugField(body, computed)?.let { field ->
                        // Matrix 5.5 — named after the class too, so a parent's and a child's private `x` stay apart.
                        val accessor = "kotlinDebug_${shape.className}_${field.name}"
                        debugFields.add(DebugField(field.name, field.type, field.line, accessor, field.computed))
                        // A file-private dynamic type cannot appear in the internal bridge signature.
                        val result = if (field.type == DYNAMIC_DEBUG_TYPE) ": Any?" else ""
                        if (field.type != COMPUTED_DEBUG_TYPE) privateDebugEdits.getOrPut(fileName) { mutableListOf() }
                            .add(SourceEdit(file.tokens[shape.bodyEnd].start, 0, "internal fun $accessor()$result = ${field.name}; "))
                    }
                    body.pos = next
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
                        final = "final" in modifiers,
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
            // Matrix 1.12 (P5-100) — a nested `enum class` is a boundary type of its own, read by [indexScriptEnums]
            // (qualified `pkg.Owner.Enum`) and published as one of this script's constants; nothing here mounts it.
            keyword == "class" && "enum" in modifiers && visibility != "private" -> {
                body.pos++
                body.skipMember()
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

    if (shape.globalClass && shape.className in engineClassNames) {
        report.add(
            fileName,
            shape.headerToken.line - 1,
            "@GlobalClass `${shape.className}` would hide the engine class of the same name — global script names " +
                "and ClassDB names share one namespace, which is why GDScript refuses the same `class_name`",
        )
        return null
    }
    val state = methods.firstOrNull { it.name == "kotlin_state" && it.arguments.isEmpty() && it.returnType == "String" }
    return ParsedScript(
        fileName, packageName, shape.className, baseType, methods, properties, state?.name, signals,
        chain.parent, chain.ancestors.map { it.shape.className },
        globalName = shape.className.takeIf { shape.globalClass }, iconPath = shape.iconPath, isTool = shape.tool,
        debugFields = debugFields,
    )
}

/** The declaring class, file and line written onto a member, so a clash message can point at the base too. */
fun ParsedMethod.ownedBy(
    owner: String, fileName: String, line: Int, open: Boolean, overrides: Boolean, final: Boolean,
): ParsedMethod =
    ParsedMethod(name, arguments, returnType, open, overrides, final, owner, fileName, line).also {
        it.rpc = rpc
        it.toolButton = toolButton
    }

/** The same for an exported property. */
fun ParsedProperty.ownedBy(
    owner: String, fileName: String, line: Int, open: Boolean, overrides: Boolean, final: Boolean,
): ParsedProperty =
    ParsedProperty(
        name, type, literal, range, writable, open, overrides, final, owner, fileName, line, declarationEnd,
        customAccessors, elementNullable, setterBody, exactInt64Inspector, valueRowsInspector, customGetter,
    )

/**
 * Whether a subclass may replace this method — Kotlin's rule, not a guess about the class hierarchy.
 *
 * `open` is the spelling an author writes on a *first* declaration. An `override` is open **implicitly**: Kotlin
 * re-opens the member it replaces unless the author writes `final override` to close the chain again, so a
 * three-layer chain (`open fun f` → `override fun f` → `override fun f`) is legal with only one `open` in it, and
 * reading only the `open` modifier would refuse the third layer. `final` on a non-override is a no-op in Kotlin
 * (a plain member is final already), so it decides nothing here.
 */
fun overridable(method: ParsedMethod): Boolean = method.open || (method.overrides && !method.final)

/** The same for an exported property, whose `override` is implicitly open by the identical rule. */
fun overridable(property: ParsedProperty): Boolean = property.open || (property.overrides && !property.final)

/** How a clash message has to name a member [overridable] just said no to. */
fun finalityOf(open: Boolean, overrides: Boolean, final: Boolean): String = when {
    overrides && final -> "is marked `final override`, which closes the chain"
    else -> "is not `open`"
}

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
 *    cannot be replaced ([overridable]: not `open`, and not an `override` Kotlin leaves open implicitly) — the
 *    base cannot be replaced at all, and a table that silently took the leaf's body would be answering a question
 *    the compiler refused to ask;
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
                            "(${describeSignature(overlap)} vs ${describeSignature(candidate)}). " +
                            "Use distinct Godot method names or non-overlapping argument counts",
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
            if (existing.overrides && !overridable(candidate)) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` is marked `override` but " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        "${finalityOf(candidate.open, candidate.overrides, candidate.final)}, so there is nothing " +
                        "to override",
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
                        else if (overridable(candidate)) "the base member is itself an `override`, which Kotlin " +
                            "leaves open, so say `override` to replace it"
                        else "the base member " +
                            "${finalityOf(candidate.open, candidate.overrides, candidate.final)}, so it cannot be " +
                            "replaced; rename one of them"),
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
            if (existing.overrides && !overridable(candidate)) {
                report.add(
                    script.fileName,
                    existing.line - 1,
                    "`${script.className}.${existing.name}` is marked `override` but " +
                        "`${ancestor.className}.${candidate.name}` (declared at ${candidate.fileName}:${candidate.line}) " +
                        finalityOf(candidate.open, candidate.overrides, candidate.final),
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
    // Matrix 5.5 — the leaf's own fields first, then each ancestor's (nearest first), one row per name.
    val debugFields = ArrayList(script.debugFields)
    for (ancestor in ancestors) {
        for (field in ancestor.debugFields) if (debugFields.none { it.name == field.name }) debugFields.add(field)
    }
    return ParsedScript(
        script.fileName, script.packageName, script.className, script.baseType, methods, properties,
        state?.name, signals, script.parent, script.chain, script.globalName, script.iconPath, script.isTool,
        debugFields,
    )
}

/** Two signatures the table cannot serve under one name. Parameter *names* are not compared: Kotlin lets an `override` rename them, and the winner's spelling is the one the table publishes. */
fun signaturesAgree(left: ParsedMethod, right: ParsedMethod): Boolean =
    left.arguments.map { it.type to it.vararg } == right.arguments.map { it.type to it.vararg } &&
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
        if (inherited == null) argument else ParsedArgument(argument.name, argument.type, inherited, argument.vararg)
    }
    return ParsedMethod(
        leaf.name, arguments, leaf.returnType, leaf.open, leaf.overrides, leaf.final, leaf.owner, leaf.fileName,
        leaf.line,
    ).also {
        it.rpc = leaf.rpc
        it.toolButton = leaf.toolButton
    }
}

fun describeSignature(method: ParsedMethod): String =
    "(${method.arguments.joinToString(", ") { (if (it.vararg) "vararg " else "") + "${it.name}: ${it.type}" }})" +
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
    "Node", "Node2D" -> "godot.scripting.$type().also { node -> node.instanceId = $idText }"
    else -> "godot.api.$type().also { node -> node.instanceId = $idText }"
}

/** The element-value class for a container read, or the scalar value class for a scalar element. */
fun elementValueClass(type: String): String = if (isObjectElement(type)) "ObjectValue" else when (type) {
    "Callable" -> "CallableValue"
    "GodotSignal" -> "SignalValue"
    "Long" -> "IntValue"
    "Double" -> "FloatValue"
    "Boolean" -> "BoolValue"
    "StringName" -> "StringNameValue"
    else -> "StringValue"
}

/** Matrix 1.4 — the math structs an exported `List<…>` may hold (the method channel's three math lists). */
fun isMathListElement(type: String): Boolean = type in mathTypes

/** One scalar element as a [PropValue] constructor call; the narrow numerics widen to the engine's INT/FLOAT. */
fun elementValueExpression(type: String, value: String): String = when {
    engineEnumDescriptor(type) != null -> "IntValue($value.value)"
    isMathListElement(type) -> "${type}Value($value)"
    narrowInteger(type) -> "IntValue($value.toLong())"
    type == "Float" -> "FloatValue($value.toDouble())"
    else -> "${elementValueClass(type)}($value)"
}

/** `ArrayValue`'s element accessor name. */
fun arrayAccessor(type: String): String = when (type) {
    "Long", "Int", "Short", "Byte", "UInt", "UShort", "UByte", "ULong" -> "longs()"
    "Double", "Float" -> "doubles()"
    "Boolean" -> "booleans()"
    "String" -> "texts()"
    "StringName" -> "stringNames()"
    else -> "objects()"
}

/** `DictionaryValue`'s value accessor name. */
fun dictionaryAccessor(type: String): String = when (type) {
    "Long", "Int", "Short", "Byte", "UInt", "UShort", "UByte", "ULong" -> "longMap()"
    "Double", "Float" -> "doubleMap()"
    "Boolean" -> "booleanMap()"
    "String" -> "textMap()"
    "StringName" -> "stringNameMap()"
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
    val nullableScalar = nullableScalarElement(property.type)
    val nullableNarrow = nullableNarrowIntegerElement(element)
    val enumRows = engineEnumRowShape(property.type)
    val enumKeyed = engineEnumKeyedMap(property.type)
    val unsignedGroups = unsignedGroupMap(property.type)
    val int32Groups = int32GroupMapValue(property.type, field)
    val resourceMap = resourceMapShape(property.type)
    val resourceGroups = resourceGroupShape(property.type)
    return when {
        resourceGroups != null -> {
            val encode = if (resourceGroups.isRow) "resourceRowIds" else "resourceGroupIds"
            "${resourceGroups.valueClass}($encode($field), ${resourceGroups.nativeShape()})"
        }
        unsignedGroups != null -> "${unsignedGroups.valueClass}(${unsignedGroups.encode(field)})"
        int32Groups != null -> "${engine.propValueClass}($int32Groups)"
        enumRows != null -> "${enumRows.valueClass}(${enumRows.encode(field)})"
        enumKeyed != null ->
            "IntKeyIntegerDictionaryValue(${enumKeyed.encode(field)}, nullableValues = ${enumKeyed.nullable})"
        resourceMap != null -> {
            val id = if (property.elementNullable) "it.value?.instanceId ?: 0L" else "it.value.instanceId"
            "${resourceMap.valueClass}($field.mapValues { $id }, \"${resourceMap.className}\", nullable = ${property.elementNullable})"
        }
        engine.propValueClass != null -> "${engine.propValueClass}($field)"
        isScriptEnum(property.type) -> "IntValue($field.ordinal.toLong())"
        property.type in scriptEngineEnums -> "IntValue($field.value)"
        narrowInteger(property.type) -> "IntValue($field.toLong())"
        property.type == "Float" -> "FloatValue($field.toDouble())"
        property.type == "Callable" -> "CallableValue($field)"
        property.type == "GodotSignal" -> "SignalValue($field)"
        isObjectExport(property.type) -> "ObjectValue($field?.instanceId ?: 0L)"
        nullableScalar != null -> when {
            property.type.startsWith("List<") -> "nullable${nullableScalar}ArrayValue($field)"
            hasIntegerDictionaryKeys(property.type) -> "IntKey${nullableScalar}DictionaryValue($field)"
            else -> "nullableString${nullableScalar}DictionaryValue($field)"
        }
        element == "ULong?" -> when {
            property.type.startsWith("List<") -> "nullableULongListForVariant($field)?.let(::nullableIntegerArrayValue)"
            hasIntegerDictionaryKeys(property.type) ->
                "nullableULongMapForVariant($field)?.let { IntKeyIntegerDictionaryValue(it, nullableValues = true) }"
            else -> "nullableULongMapForVariant($field)?.let(::nullableStringIntegerDictionaryValue)"
        }
        isNullableIntegerList(property.type) ->
            "nullableIntegerArrayValue(${when {
                element == "Long?" -> field
                nullableNarrow != null -> "$field.map { it?.toLong() }"
                else -> "$field.map { it?.value }"
            }})"
        property.type.startsWith("List<") -> {
            val reader = if (property.elementNullable) "ObjectValue(it?.instanceId ?: 0L)"
                else if (isObjectElement(element)) "ObjectValue(it.instanceId)" else elementValueExpression(element, "it")
            "ArrayValue($field.map { $reader }, ${elementBuiltinConstant(element)}.toLong(), \"${if (isObjectElement(element)) exportElementClass(element) else ""}\")"
        }
        isNullableIntegerDictionary(property.type) -> {
            val entries = when {
                element == "Long?" -> field
                nullableNarrow != null -> "$field.mapValues { it.value?.toLong() }"
                else -> "$field.mapValues { it.value?.value }"
            }
            if (hasIntegerDictionaryKeys(property.type)) "IntKeyIntegerDictionaryValue($entries, nullableValues = true)"
            else "nullableStringIntegerDictionaryValue($entries)"
        }
        property.type == "Map<Long, Long>" -> "IntKeyIntegerDictionaryValue($field)"
        hasIntegerDictionaryKeys(property.type) -> "IntKeyIntegerDictionaryValue($field.mapValues { it.value.value })"
        else -> {
            val reader = if (property.elementNullable) "ObjectValue(it.value?.instanceId ?: 0L)"
                else if (isObjectElement(element)) "ObjectValue(it.value.instanceId)" else elementValueExpression(element, "it.value")
            val typedKeys = if (property.exactInt64Inspector) ", typedStringKeys = true" else ""
            "DictionaryValue($field.mapValues { $reader }, ${elementBuiltinConstant(element)}.toLong(), \"${if (isObjectElement(element)) exportElementClass(element) else ""}\"$typedKeys)"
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
    val nullableScalar = nullableScalarElement(property.type)
    val nullableNarrow = nullableNarrowIntegerElement(element)
    val enumRows = engineEnumRowShape(property.type)
    val enumKeyed = engineEnumKeyedMap(property.type)
    val unsignedGroups = unsignedGroupMap(property.type)
    val resourceMap = resourceMapShape(property.type)
    val resourceGroups = resourceGroupShape(property.type)
    return when {
        resourceGroups != null -> {
            val refuse = if (resourceGroups.nullable) "" else " ?: return false"
            listOf(
                "    @Suppress(\"UNCHECKED_CAST\")",
                "    val entries = (value as? ${resourceGroups.valueClass}<${resourceGroups.keyTypes}>)?.entries ?: return false",
                "    val candidate = ${resourceGroups.reader}(entries) { id -> godot.api.${resourceGroups.className}.wrap(id) }$refuse",
                "    $field = candidate",
                "    return $field === candidate",
            )
        }
        isInt32GroupMap(property.type) -> {
            val narrow = if (property.type.endsWith("Int?>>")) "narrowNullableInt32GroupMap" else "narrowInt32GroupMap"
            listOf(
                "    val groups = (value as? ${engine.propValueClass})?.value ?: return false",
                "    $field = $narrow(groups) ?: return false",
                "    return true",
            )
        }
        unsignedGroups != null -> listOf(
            "    val groups = (value as? ${unsignedGroups.valueClass})?.value ?: return false",
            "    $field = ${unsignedGroups.decode("groups")}",
            "    return true",
        )
        enumRows != null -> listOf(
            "    val rows = (value as? ${enumRows.valueClass})?.value ?: return false",
            "    $field = ${enumRows.decode("rows")}${if (enumRows.validatesDecodedRows) " ?: return false" else ""}",
            "    return true",
        )
        enumKeyed != null -> listOf(
            "    val entries = (value as? IntKeyIntegerDictionaryValue)?.entries ?: return false",
            "    $field = ${enumKeyed.decode("entries")}",
            "    return true",
        )
        resourceMap != null -> {
            val references = if (property.elementNullable) "nullableResourceMapReferences" else "resourceMapReferences"
            val refuse = if (property.elementNullable) "" else " ?: return false"
            listOf(
                "    val entries = (value as? ${resourceMap.valueClass})?.entries ?: return false",
                "    $field = $references(entries) { id -> ${referenceConstructor(resourceMap.className, "id")} }$refuse",
                "    return true",
            )
        }
        engine.propValueClass != null -> listOf(
            "    return if (value is ${engine.propValueClass}) {",
            "        $field = value.value",
            "        true",
            "    } else {",
            "        false",
            "    }",
        )
        // P5-30 — an INT outside Int's range is refused (the field keeps its value); a FLOAT is narrowed.
        narrowInteger(property.type) -> listOf(
            "    val raw = (value as? IntValue)?.value ?: return false",
            "    if (raw < ${narrowBounds(property.type).first} || raw > ${narrowBounds(property.type).second}) return false",
            "    $field = raw.to${property.type}()",
            "    return true",
        )
        property.type == "Float" -> listOf(
            "    val raw = (value as? FloatValue)?.value ?: return false",
            "    $field = raw.toFloat()",
            "    return true",
        )
        // P5-92 — the incoming Callable is copied into a slot this instance owns before `siSet` returns, and the
        // retained copy the field held is released; a refused copy leaves the field as it was.
        property.type == "Callable" -> listOf(
            "    val incoming = value as? CallableValue ?: return false",
            "    $field = CallableBridge.exportAssign(incoming.source, state.instanceId, $field).getOrElse { return false }",
            "    return true",
        )
        property.type == "GodotSignal" -> listOf(
            "    val incoming = value as? SignalValue ?: return false",
            "    $field = incoming.value",
            "    return true",
        )
        // P5-14 — an ordinal outside the entries is refused; the field keeps its entry.
        isScriptEnum(property.type) -> listOf(
            "    val raw = (value as? IntValue)?.value ?: return false",
            "    val entries = ${scriptEnumIndex.getValue(property.type).qualified}.entries",
            "    if (raw < 0L || raw >= entries.size.toLong()) return false",
            "    $field = entries[raw.toInt()]",
            "    return true",
        )
        property.type in scriptEngineEnums -> listOf(
            "    val raw = (value as? IntValue)?.value ?: return false",
            "    $field = ${property.type}(raw)",
            "    return true",
        )
        isScriptExport(property.type) -> listOf(
            // P3-2e — the object must carry *this* script class; its script object is what the field holds.
            "    val id = (value as? ObjectValue)?.instanceId ?: return false",
            "    if (id == 0L) { $field = null; return true }",
            "    $field = (KotlinScriptType.instanceState(id) as? ${property.type}State)?.user ?: return false",
            "    return true",
        )
        isObjectExport(property.type) && property.type !in objectExportTypes -> listOf(
            // P3-2d — the engine's `set` is not filtered by the Inspector's class picker, so the class is checked
            // here: a wrong class refuses the write and leaves the field as it was.
            "    val id = (value as? ObjectValue)?.instanceId ?: return false",
            "    if (id != 0L && !NodeAccess.isClassOf(id, \"${property.type}\")) return false",
            "    $field = if (id == 0L) null else godot.api.${property.type}().also { node -> node.instanceId = id }",
            "    return true",
        )
        property.type in objectExportTypes -> listOf(
            "    val id = (value as? ObjectValue)?.instanceId ?: return false",
            "    $field = if (id == 0L) null else ${referenceConstructor(property.type, "id")}",
            "    return true",
        )
        nullableScalar != null -> {
            val reader = when {
                property.type.startsWith("List<") -> "(value as? ArrayValue)?.nullable${nullableScalar}s()"
                hasIntegerDictionaryKeys(property.type) -> "(value as? IntKey${nullableScalar}DictionaryValue)?.entries"
                else -> "(value as? DictionaryValue)?.nullable${nullableScalar}Map()"
            }
            listOf("    $field = $reader ?: return false", "    return true")
        }
        isNullableIntegerList(property.type) -> listOf(
            "    val items = (value as? ArrayValue)?.nullableLongs() ?: return false",
            when {
                element == "Long?" -> "    $field = items"
                nullableNarrow != null -> "    $field = ${narrowNullableIntegerValues("items", nullableNarrow, false)} ?: return false"
                else -> "    $field = items.map { it?.let { raw -> ${element.removeSuffix("?")}(raw) } }"
            },
            "    return true",
        )
        engineEnumDescriptor(element) != null && property.type.startsWith("List<") -> listOf(
            "    val items = (value as? ArrayValue)?.longs() ?: return false",
            "    $field = items.map { $element(it) }",
            "    return true",
        )
        isNullableIntegerDictionary(property.type) -> listOf(
            if (hasIntegerDictionaryKeys(property.type)) "    val entries = (value as? IntKeyIntegerDictionaryValue)?.entries ?: return false"
            else "    val entries = (value as? DictionaryValue)?.nullableLongMap() ?: return false",
            when {
                element == "Long?" -> "    $field = entries"
                nullableNarrow != null -> "    $field = ${narrowNullableIntegerValues("entries", nullableNarrow, true)} ?: return false"
                else -> "    $field = entries.mapValues { it.value?.let { raw -> ${element.removeSuffix("?")}(raw) } }"
            },
            "    return true",
        )
        hasIntegerDictionaryKeys(property.type) -> listOf(
            "    val entries = (value as? IntKeyIntegerDictionaryValue)?.entries ?: return false",
            if (element == "Long") "    $field = entries.mapValues { it.value ?: return false }"
            else "    $field = entries.mapValues { $element(it.value ?: return false) }",
            "    return true",
        )
        engineEnumDescriptor(element) != null -> listOf(
            "    val entries = (value as? DictionaryValue)?.longMap() ?: return false",
            "    $field = entries.mapValues { $element(it.value) }",
            "    return true",
        )
        // P5-96 — Callable elements arrive as borrowed copies (`siSet` ends them after this write); the property retains
        // each one and releases the retained elements it held before. Signal elements are plain values.
        element == "Callable" && property.type.startsWith("List<") -> listOf(
            "    val items = (value as? ArrayValue)?.items ?: return false",
            "    val incoming = items.map { (it as? CallableValue)?.held ?: return false }",
            "    $field = CallableBridge.exportAssignAll(incoming, state.instanceId, $field).getOrElse { return false }",
            "    return true",
        )
        element == "Callable" -> listOf(
            "    val entries = (value as? DictionaryValue)?.entries ?: return false",
            "    val incoming = entries.mapValues { (_, item) -> (item as? CallableValue)?.held ?: return false }",
            "    val kept = CallableBridge.exportAssignAll(incoming.values, state.instanceId, $field.values).getOrElse { return false }",
            "    $field = incoming.keys.zip(kept).toMap()",
            "    return true",
        )
        element == "GodotSignal" && property.type.startsWith("List<") -> listOf(
            "    val items = (value as? ArrayValue)?.items ?: return false",
            "    $field = items.map { (it as? SignalValue)?.value ?: return false }",
            "    return true",
        )
        element == "GodotSignal" -> listOf(
            "    val entries = (value as? DictionaryValue)?.entries ?: return false",
            "    $field = entries.mapValues { (_, item) -> (item as? SignalValue)?.value ?: return false }",
            "    return true",
        )
        // P5-94 — script-class elements: the read already class-checked the engine base; each element must also carry
        // this script, and arrives as the script object itself. An empty slot is null only for `List<S?>`.
        isScriptElement(element) && property.type.startsWith("List<") -> listOf(
            "    val ids = (value as? ArrayValue)?.objects() ?: return false",
            "    val items = ids.map { id -> " + (if (property.elementNullable) "if (id == 0L) null else " else "") +
                "(KotlinScriptType.instanceState(id) as? ${element}State)?.user ?: return false }",
            "    $field = ${owningList(element, "items")}",
            "    return true",
        )
        isScriptElement(element) -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    val items = values.mapValues { (_, id) -> " + (if (property.elementNullable) "if (id == 0L) null else " else "") +
                "(KotlinScriptType.instanceState(id) as? ${element}State)?.user ?: return false }",
            "    $field = ${owningList(element, "items", map = true)}",
            "    return true",
        )
        // P5-23 — nullable node elements: an empty slot (id 0) is a Kotlin null; every live element is class-checked.
        property.elementNullable && property.type.startsWith("List<") -> listOf(
            "    val ids = (value as? ArrayValue)?.objects() ?: return false",
            "    if (ids.any { it != 0L && !NodeAccess.isClassOf(it, \"$element\") }) return false",
            "    $field = ${owningList(element, "ids.map { if (it == 0L) null else ${referenceConstructor(element, "it")} }")}",
            "    return true",
        )
        property.elementNullable -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    if (values.values.any { it != 0L && !NodeAccess.isClassOf(it, \"$element\") }) return false",
            "    $field = ${owningList(element, "values.mapValues { if (it.value == 0L) null else ${referenceConstructor(element, "it.value")} }", map = true)}",
            "    return true",
        )
        property.type.startsWith("List<") && isNodeWrapperElement(element) -> listOf(
            // P5-13 — the engine's `set` is not filtered by the Inspector's picker, so every element's class is
            // checked first; one wrong element refuses the whole write and the field keeps its old list. An empty
            // slot (id 0) is kept, as the Inspector adds new slots empty.
            "    val ids = (value as? ArrayValue)?.objects() ?: return false",
            "    if (ids.any { it != 0L && !NodeAccess.isClassOf(it, \"$element\") }) return false",
            "    $field = ids.map { ${referenceConstructor(element, "it")} }",
            "    return true",
        )
        // P5-93 — a Resource-like element: the read already refused a wrong class or a dead object; the field gets an
        // owning container, so the setter takes one lease per element and gives back the ones it replaces.
        property.type.startsWith("List<") && isResourceWrapperElement(element) -> listOf(
            "    val ids = (value as? ArrayValue)?.objects() ?: return false",
            "    $field = ${owningList(element, "ids.map { ${referenceConstructor(element, "it")} }")}",
            "    return true",
        )
        property.type.startsWith("Map<") && isResourceWrapperElement(element) -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    $field = ${owningList(element, "values.mapValues { ${referenceConstructor(element, "it.value")} }", map = true)}",
            "    return true",
        )
        property.type.startsWith("Map<") && isNodeWrapperElement(element) -> listOf(
            "    val values = (value as? DictionaryValue)?.objectMap() ?: return false",
            "    if (values.values.any { it != 0L && !NodeAccess.isClassOf(it, \"$element\") }) return false",
            "    $field = values.mapValues { ${referenceConstructor(element, "it.value")} }",
            "    return true",
        )
        property.type.startsWith("List<") ->
            if (element in objectExportTypes) listOf(
                "    val ids = (value as? ArrayValue)?.objects() ?: return false",
                "    $field = ${owningList(element, "ids.map { ${referenceConstructor(element, "it")} }")}",
                "    return true",
            ) else if (isMathListElement(element)) listOf(
                // Matrix 1.4 — the read already checked each element is exactly this kind.
                "    val items = (value as? ArrayValue)?.items ?: return false",
                "    $field = items.map { item -> (item as? MathPropValue)?.let { mathValue(it.kind, it.components()) } as? godot.scripting.$element ?: return false }",
                "    return true",
            ) else if (narrowScalar(element)) listOf(
                // Matrix 2.6 — every element is checked against the declared width before the field changes.
                "    val items = (value as? ArrayValue)?.${arrayAccessor(element)} ?: return false",
                *narrowCheck(element, "items"),
                "    $field = items.map { it.to$element() }",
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
        // Matrix 1.4 (P5-85) — the read already checked each value is exactly this math kind.
        isMathListElement(element) -> listOf(
            "    val values = (value as? DictionaryValue)?.entries ?: return false",
            "    $field = values.mapValues { (_, item) -> (item as? MathPropValue)?.let { mathValue(it.kind, it.components()) } as? godot.scripting.$element ?: return false }",
            "    return true",
        )
        narrowScalar(element) -> listOf(
            "    val values = (value as? DictionaryValue)?.${dictionaryAccessor(element)} ?: return false",
            *narrowCheck(element, "values.values"),
            "    $field = values.mapValues { it.value.to$element() }",
            "    return true",
        )
        else -> listOf(
            "    val values = (value as? DictionaryValue)?.${dictionaryAccessor(element)} ?: return false",
            "    $field = values",
            "    return true",
        )
    }
}

/** The range guard a narrow integer container write needs (none for `Float`, which narrows). */
fun narrowCheck(element: String, values: String): Array<String> =
    if (narrowInteger(element)) arrayOf(
        "    if ($values.any { it < ${narrowBounds(element).first} || it > ${narrowBounds(element).second} }) return false",
    ) else emptyArray()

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
    if (!isReferenceElement(element)) {
        expression
    } else if (map) {
        "godot.binding.OwnedContainers.mapOfEntries($expression)"
    } else {
        "godot.binding.OwnedContainers.listOfElements($expression)"
    }

/**
 * The default the generated state constructor seeds a property with: the declared literal, except for a
 * reference-bearing **container**, which is seeded with an owning one.
 *
 * The seeding is an assignment to the user's property, so it runs that property's own accessor — and the accessor is
 * exactly the channel [ExportedRefs.take] now refuses a raw container on. Seeding `listOf()` here would therefore be
 * refused, and the field would keep the value the user class's own initializer gave it; before that refusal existed it
 * was worse than a noise counter, because the seeding *replaced* the initializer's owning container (the source
 * rewrite made it one) with a raw empty `ArrayList`, so a fresh instance's `pack` was a container nothing owned and
 * the first `pack.add(x)` through the property took no credential. Measured, not assumed:
 * `logs/qoder-parity/c3-raw-site-attribution.log` attributes every one of the 24 `prop_container_raw` counts of the
 * green run to this line and nothing else. The refusal alone is not the remedy either: with `listOf()` refused the
 * field keeps the value the user class's initializer assigned **directly to the field**, and that container therefore
 * holds no claim for this property, so a later `add` still takes no credential
 * (`logs/qoder-parity/c3-seed-defence-negative.log`). Both halves are load-bearing.
 *
 * A reference-bearing container default must be empty, so `listOf()` and `mapOf()` need only be replaced
 * by the corresponding owning factory.
 */
fun seedLiteral(property: ParsedProperty): String = when {
    resourceGroupShape(property.type) != null -> property.literal
    !property.holdsReferences() || !property.type.contains("<") -> property.literal
    property.type.startsWith("List<") -> "godot.binding.OwnedContainers.listOf()"
    else -> "godot.binding.OwnedContainers.mapOf()"
}

/**
 * The revert value an export answers, i.e. what `property_get_revert` gives back and what the Inspector's
 * arrow restores.
 *
 * For the three reference shapes the declared Kotlin default *is* the absent value — `null`, `listOf()`,
 * `mapOf()` — because a script source cannot name an object that only exists once a scene runs. That is not a
 * compromise: it is the same reason GDScript's `@export var x: Node2D` reverts to `null`.
 */
fun exportDefaultExpression(property: ParsedProperty, engine: EngineType, shape: ExportShape): String {
    if (containerElementType(property.type) == "ULong?") {
        val encoded = exportReadExpression(property, engine, "defaultValues")
        return "run { val defaultValues: ${property.type} = ${property.literal}; requireNotNull($encoded) }"
    }
    if (unsignedGroupMap(property.type) != null || isInt32GroupMap(property.type)) {
        val encoded = exportReadExpression(property, engine, "defaultValues")
        val declared = property.type.replace("Map<StringName,", "Map<godot.scripting.StringName,")
        return "run { val defaultValues: $declared = ${property.literal}; $encoded }"
    }
    val enumRows = engineEnumRowShape(property.type)
    if (enumRows != null) {
        val map = enumRows.keyType != null
        val emptyLiteral = if (map) "mapOf()" else "listOf()"
        val emptyValue = if (map) "emptyMap()" else "emptyList()"
        if ((enumRows.cellType == "ULong" && enumRows.nullableCells) ||
            (enumRows.unsignedKey && engineEnumDescriptor(enumRows.cellType) != null)
        ) {
            // Empty and all-NIL rows still need the declared cell type before conversion.
            val encoded = exportReadExpression(property, engine, "defaultValues")
            return "run { val defaultValues: ${property.type} = ${property.literal}; $encoded }"
        }
        return if (property.literal == emptyLiteral) "${enumRows.valueClass}($emptyValue)"
        else exportReadExpression(property, engine, property.literal)
    }
    return when {
        resourceGroupShape(property.type) != null -> {
            val shape = requireNotNull(resourceGroupShape(property.type))
            "${shape.valueClass}(emptyMap(), ${shape.nativeShape()})"
        }
        resourceMapShape(property.type) != null -> {
            val resource = requireNotNull(resourceMapShape(property.type))
            "${resource.valueClass}(emptyMap(), \"${resource.className}\", nullable = ${property.elementNullable})"
        }
        engine.propValueClass != null -> "${engine.propValueClass}(${property.literal})"
        isScriptEnum(property.type) -> "IntValue(${property.literal}.ordinal.toLong())"
        property.type in scriptEngineEnums -> "IntValue(${property.literal}.value)"
        narrowInteger(property.type) -> "IntValue(${property.literal}.toLong())"
        property.type == "Float" -> "FloatValue(${property.literal}.toDouble())"
        property.type == "Callable" -> "CallableValue(null)"
        property.type == "GodotSignal" -> "SignalValue(null)"
        isObjectExport(property.type) -> "ObjectValue(0L)"
        property.literal.startsWith("kotlin.collections.") ->
            exportReadExpression(property, engine, property.literal)
        nullableScalarElement(property.type) != null ->
            exportReadExpression(property, engine, if (property.type.startsWith("List<")) "emptyList()" else "emptyMap()")
        isNullableIntegerList(property.type) -> "nullableIntegerArrayValue(emptyList())"
        property.type.startsWith("List<") -> "ArrayValue(emptyList(), ${shape.elementBuiltin}, \"${shape.elementClass}\")"
        hasIntegerDictionaryKeys(property.type) -> "IntKeyIntegerDictionaryValue(emptyMap(), nullableValues = ${property.elementNullable})"
        isNullableIntegerDictionary(property.type) -> "nullableStringIntegerDictionaryValue(emptyMap())"
        else -> {
            val typedKeys = if (property.exactInt64Inspector) ", typedStringKeys = true" else ""
            "DictionaryValue(emptyMap(), ${shape.elementBuiltin}, \"${shape.elementClass}\"$typedKeys)"
        }
    }
}

/**
 * The engine-facing table for one script class. Every entry calls the **user's** class — nothing here
 * re-implements script behaviour (clause ③: the hand-written mirror carried a second copy of
 * `bumps += amount`, and it drifted once).
 */
fun render(script: ParsedScript, knownTypes: Map<String, EngineType>, scriptResRoot: String, sourceDigest: String): String {
    val types = knownTypes.withDefault { type ->
        requireNotNull(resourceMapShape(type, forMethodBoundary = true)?.boundaryType() ?: resourceGroupShape(type)?.boundaryType() ?: generatedKeyDictionaryBoundary(type)) { "missing boundary type for $type" }
    }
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
        // P1-7: an export with its own accessor is not re-seeded — its Kotlin initializer already holds the same
        // literal, and a second assignment would run the author's setter at construction.
        if (property.writable && !property.customAccessors) line("        user.${property.name} = ${seedLiteral(property)}")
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
    line("    return asScriptOrNull<${script.packageName}.${script.className}>()")
    line("}")

    for (method in script.methods) {
        blank()
        line("/** Table entry `${method.name}` — a named function, so a `file:line` breakpoint sits on it (M2-F). */")
        line("private fun ${entryName(method)}(self: ScriptObject, frame: ScriptCallFrame) {")
        // P5-129 — the argument locals are mangled (`kotlinArg_<name>`): a parameter named `state`, `self` or `frame`
        // (the engine's own name for `_integrate_forces`' argument) would otherwise collide with the entry's locals.
        line("    val state = self as $holder")
        for ((index, argument) in method.publishedArguments.withIndex()) {
            val engine = types.getValue(argument.type.removeSuffix("?"))
            val animationKey = index == 2 && argument.type == "Any?" &&
                method.name == "_post_process_key_value" && method.arguments.size == 5 &&
                script.baseType in setOf("AnimationMixer", "AnimationPlayer", "AnimationTree")
            val readArgument = when {
                animationKey -> "animationKeyValueArg($index)"
                index < 2 && isVisualShaderCodeVirtual(script.baseType, method.name) -> "visualShaderNamesArg($index)"
                else -> readerCall(engine, index.toString())
            }
            if (isNullableObject(argument.type) || isNullableValue(argument.type)) {
                // P1-6 — a supplied NIL is the caller's `null` and arrives as Kotlin's; anything else still has to
                // be a live object of the declared class, so a wrong class or a freed object is refused exactly as
                // for the non-null spelling. An omitted argument takes its declared default independently of NIL.
                val omitted = argument.default?.let { "if (!frame.hasArgument($index)) $it else " }.orEmpty()
                val declared = if (isNullableValue(argument.type)) qualifiedValueType(argument.type) else qualifiedObjectType(argument.type)
                line("    val kotlinArg_${argument.name}: $declared = ${omitted}if (frame.isNilArg($index)) null else {")
                line("        val given = frame.$readArgument")
                line("        if (given == null) {")
                if (animationKey) line("            if (frame.returnOriginalAnimationKeyDictionary($index)) return")
                line("            frame.invalidArgument($index, ${engine.variantEnum})")
                line("            return")
                line("        }")
                line("        given")
                line("    }")
            } else if (argument.default == null) {
                line("    val kotlinArg_${argument.name} = frame.$readArgument")
                line("    if (kotlinArg_${argument.name} == null) {")
                when (argument.type) {
                    "MultiplayerRpcPayload" -> line("        frame.rejectMultiplayerRpcPayload()")
                    "EditorDebuggerPayload" -> line("        frame.rejectEditorDebuggerPayload()")
                    "EditorWorkspaceState" -> line("        frame.rejectEditorWorkspaceState()")
                    "EditorDockLayoutDraft", "EditorDockLayoutSnapshot" -> line("        frame.rejectEditorDockLayoutArgument()")
                    "CameraFeedFormatParameters" -> line("        frame.rejectCameraFeedFormatParameters()")
                    "EditorImportValues" -> line("        frame.rejectEditorImportValues(${method.name == "_import"})")
                    else -> line("        frame.invalidArgument($index, ${engine.variantEnum})")
                }
                line("        return")
                line("    }")
            } else {
                // The default is substituted *here*. `ScriptInstanceExtension::callp` forwards the caller's
                // `p_args/p_argcount` unchanged (core/object/script_language_extension.h:950-958), so nothing on
                // the engine side knows this parameter was omitted — the same arithmetic `MethodBind` uses for a
                // native method (`method_bind.h:71`, trailing-only) is this branch.
                line("    val kotlinArg_${argument.name} = if (frame.hasArgument($index)) {")
                line("        val given = frame.$readArgument")
                line("        if (given == null) {")
                line("            frame.invalidArgument($index, ${engine.variantEnum})")
                line("            return")
                line("        }")
                line("        given")
                line("    } else ${argument.default}")
            }
        }
        val rest = method.varargArgument
        if (rest != null) {
            // The collecting loop. Nothing on the engine side knows where the declaration ended — `callp` hands over
            // the caller's whole positional array — so every argument past the declared ones is read here, with the
            // element's own scalar reader, and the first one of the wrong shape refuses the call by its *own* index:
            // the body never runs on a partially collected array.
            val start = method.publishedArguments.size
            val engine = types.getValue(rest.type)
            // P5-98 — a primitive spelling collects into its primitive array; every other element type into `Array<T>`.
            val primitive = rest.type in varargElementTypes && rest.type != "String"
            val elementType = varargElementSpelling(rest.type)
            val arrayType = if (primitive) varargElementTypes.getValue(rest.type) else "Array<$elementType>"
            val text = !primitive
            // Inside `run { }` so the loop's own locals cannot clash with a declared parameter's name: a parameter
            // the author called `count` is merely shadowed in this block, never redeclared. `return` inside the
            // inline lambda leaves the entry, which is exactly the refusal.
            line("    val kotlinArg_${rest.name} = run {")
            line("        val count = " + (if (start == 0) "frame.argumentCount.toInt()"
                else "(frame.argumentCount - $start).toInt().coerceAtLeast(0)"))
            // A single matching packed tail is also the Godot ABI for a C# params array.
            // Keep fixed/default parameters positional and never flatten nested or mixed tails.
            val packedRest = when (rest.type) {
                "Long" -> "packedInt64ArrayArg" to "toLongArray"
                "Int" -> "packedInt32ArrayArg" to "toIntArray"
                "Float" -> "packedFloat32ArrayArg" to "toFloatArray"
                "Double" -> "packedFloat64ArrayArg" to "toDoubleArray"
                "String", "Vector2", "Vector3", "Vector4", "Color" ->
                    "packed${rest.type}ArrayArg" to "toTypedArray"
                else -> null
            }
            if (packedRest != null) {
                val (reader, convert) = packedRest
                line("        if (count == 1) {")
                line("            val packed = frame.$reader($start)")
                line("            if (packed != null) return@run packed.values.$convert()")
                line("        }")
            }
            line("        val collected = " + (if (text) "arrayOfNulls<$elementType>(count)" else "$arrayType(count)"))
            val index = if (start == 0) "slot" else "$start + slot"
            line("        for (slot in 0 until count) {")
            line("            val given = frame.${readerCall(engine, index.toString())}")
            line("            if (given == null) {")
            line("                frame.invalidArgument($index, ${engine.variantEnum})")
            line("                return")
            line("            }")
            line("            collected[slot] = given")
            line("        }")
            if (text) {
                // Every slot was written above or the entry returned, so no null survives to the body.
                line("        @Suppress(\"UNCHECKED_CAST\")")
                line("        collected as Array<$elementType>")
            } else {
                line("        collected")
            }
            line("    }")
        }
        for ((index, argument) in method.publishedArguments.withIndex()) {
            if (hasDebugFixedCollection(script.baseType, method.name, index, argument.type)) {
                line("    frame.bindDebugCollection($index, kotlinArg_${argument.name})")
            }
        }
        val argList = method.arguments.joinToString(", ") { if (it.vararg) "*kotlinArg_${it.name}" else "kotlinArg_${it.name}" }
        val call = "state.user.${method.name}($argList)"
        // The C++ virtual stores the answer in TypedArray<Vector2i>. Its assignment
        // rejects an untyped Array even if every cell happens to be a Vector2i.
        val writer = when {
            typedFontListArgumentTypes(script.baseType, method.name) != null -> "returnTypedVector2iList"
            script.baseType == "EditorExportPlugin" && method.returnType == "ExportPresetOptions" -> "returnExportPluginOptions"
            else -> method.returnType?.let { types.getValue(it.removeSuffix("?")).writer }
        }
        if (method.returnType?.removeSuffix("?") == "EditorHighlighterFactoryResult") {
            line("    frame.returnEditorHighlighterFactoryResult(state.user, $call)")
        } else if (method.returnType?.removeSuffix("?") == "EditorGizmoFactoryResult") {
            line("    frame.returnEditorGizmoFactoryResult(state.user,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType?.removeSuffix("?") == "EditorIconResult") {
            line("    frame.returnEditorIconResult(state.user,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType?.removeSuffix("?") in setOf("AudioPlaybackHandoff", "TextureImageHandoff")) {
            line("    frame.$writer(state.user, $call)")
        } else if (method.returnType?.removeSuffix("?") == "EditorResourceConversionResult") {
            line("    frame.returnEditorResourceConversionResult(state.user,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.arguments.firstOrNull()?.type == "EditorDockLayoutDraft") {
            line("    frame.returnEditorDockLayoutDraft(kotlinArg_${method.arguments.first().name}) { $call }")
        } else if (method.returnType == "EditorImportSchema" && method.arguments.size == 1) {
            line("    frame.publishSceneImportSchema(state.user::addImportOptionAdvanced,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.name == "_import" && method.arguments.getOrNull(3)?.type == "EditorImportOutput") {
            line("    frame.returnEditorImportOutputs(")
            line("        kotlinArg_${method.arguments[3].name}, kotlinArg_${method.arguments[4].name},")
            line("        state.user.instanceId, kotlinArg_${method.arguments[0].name},")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType?.removeSuffix("?") == "TextureVolumeImages") {
            line("    frame.returnTextureVolumeImages(state.user,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType?.removeSuffix("?") == "GltfObjectModelMapping") {
            val importing = method.name == "_import_object_model_property"
            line("    frame.returnGltfObjectModelMapping(state.user, $importing,")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType?.removeSuffix("?") == "PostImportSceneCopy") {
            line("    frame.returnPostImportSceneCopy(kotlinArg_${method.arguments[0].name},")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.name == "_load" && engineDerives(script.baseType, "ResourceFormatLoader") &&
            method.arguments.map { it.type }.let { args ->
                args.dropLast(1) == listOf("String", "String", "Boolean") && args.lastOrNull() in
                    setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte",
                        "godot.api.ResourceFormatLoader.CacheMode", "godot.api.ResourceLoader.CacheMode")
            }
        ) {
            line("    frame.returnResourceLoadResult(state.user, $call)")
        } else if (method.name in setOf("_estimate_cost", "_compute_cost") && method.returnType == "Double" &&
            ((method.arguments.map { it.type } == listOf("Long", "Long") &&
                (engineDerives(script.baseType, "AStar2D") || engineDerives(script.baseType, "AStar3D"))) ||
                (method.arguments.map { it.type } == listOf("Vector2i", "Vector2i") &&
                    engineDerives(script.baseType, "AStarGrid2D")))
        ) {
            line("    frame.returnAStarCost($call)")
        } else if (method.arguments.isEmpty() && method.returnType in setOf("Double", "Float") &&
            when (method.name) {
                "_get_bpm" -> engineDerives(script.baseType, "AudioStream")
                "_get_length" -> engineDerives(script.baseType, "AudioStream") ||
                    engineDerives(script.baseType, "VideoStreamPlayback")
                "_get_playback_position" -> engineDerives(script.baseType, "AudioStreamPlayback") ||
                    engineDerives(script.baseType, "VideoStreamPlayback")
                else -> false
            }
        ) {
            line("    frame.returnDouble($call.toDouble().takeIf { it.isFinite() } ?: 0.0)")
        } else if (method.name == "_customize_strings" && engineDerives(script.baseType, "EditorTranslationParserPlugin") &&
            method.returnType == "List<List<String>>" && method.arguments.singleOrNull()?.type == "List<List<String>>"
        ) {
            line("    frame.returnCustomizedTranslationRows($call)")
        } else if (method.name == "_get_customization_configuration_hash" && method.arguments.isEmpty() &&
            method.returnType == "ULong" && engineDerives(script.baseType, "EditorExportPlugin")
        ) {
            // GDVIRTUAL converts Variant INT to uint64_t here. Carry the full bit pattern
            // without changing the signed Variant boundary for ordinary ULong methods.
            line("    frame.returnLong($call.toLong())")
        } else if (method.name == "_get_priority" && method.arguments.isEmpty() &&
            method.returnType in setOf("Double", "Float") && engineDerives(script.baseType, "EditorImportPlugin")
        ) {
            // The native importer compares float priorities. Use its default when the narrowed value is not finite.
            line("    val nativePriority = $call.toFloat()")
            line("    frame.returnDouble(if (nativePriority.isFinite()) nativePriority.toDouble() else 1.0)")
        } else if (method.name == "_forward_3d_gui_input" && method.arguments.size == 2 &&
            engineDerives(script.baseType, "EditorPlugin") &&
            method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte",
                "godot.api.EditorPlugin.AfterGUIInput")
        ) {
            // The engine narrows directly to int32. Validate before an invalid value can alias STOP or CUSTOM.
            val number = if (method.returnType == "godot.api.EditorPlugin.AfterGUIInput") "$call.value"
                else "$call.toLong()"
            val input = "godot.api.EditorPlugin.AfterGUIInput"
            line("    frame.returnLong($number.takeIf { it == $input.PASS.value ||")
            line("        it == $input.STOP.value || it == $input.CUSTOM.value } ?: $input.PASS.value)")
        } else if (method.name == "_get_minimum_size" && method.arguments.isEmpty() &&
            method.returnType == "Vector2" &&
            (engineDerives(script.baseType, "Control") || engineDerives(script.baseType, "StyleBox"))
        ) {
            // The supported engine ABI narrows Vector2 components to float before layout consumes them.
            line("    val minimumSize = $call")
            line("    frame.returnVector2(minimumSize.takeIf { it.x.toFloat().isFinite() && it.y.toFloat().isFinite() }")
            line("        ?: godot.scripting.Vector2(0.0, 0.0))")
        } else if (method.name == "_get_maximum_size" && method.arguments.isEmpty() &&
            method.returnType == "Vector2" && engineDerives(script.baseType, "Control")
        ) {
            // Control's native default for each unbounded axis is -1.
            line("    val maximumSize = $call")
            line("    frame.returnVector2(godot.scripting.Vector2(")
            line("        maximumSize.x.takeIf { it.toFloat().isFinite() } ?: -1.0,")
            line("        maximumSize.y.takeIf { it.toFloat().isFinite() } ?: -1.0,")
            line("    ))")
        } else if (usesPackedVirtualStringResult(script, method)) {
            val names = if (method.returnType == "List<StringName>") "$call.map { it.text }" else call
            line("    frame.returnPackedStringArray(godot.scripting.PackedStringArray($names))")
        } else if (method.name == "_get_resource_uid" && engineDerives(script.baseType, "ResourceFormatLoader") &&
            method.arguments.singleOrNull()?.type == "String" &&
            method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // Godot only continues querying other loaders for its exact invalid UID sentinel.
            line("    frame.returnLong($call.toLong().coerceAtLeast(-1L))")
        } else if (method.name == "_export_node" && method.arguments.getOrNull(2)?.type == "GltfNodeExport") {
            line("    frame.returnGltfNodeExport(2, kotlinArg_${method.arguments[2].name}) { $call }")
        } else if (method.arguments.getOrNull(2)?.type == "GltfImageExport") {
            line("    frame.returnGltfImageExport(2, kotlinArg_${method.arguments[2].name}) { $call }")
        } else if (method.arguments.getOrNull(1)?.type == "GltfTextureExport") {
            line("    frame.returnGltfTextureExport(1, kotlinArg_${method.arguments[1].name}, kotlinArg_${method.arguments[2].name}.srcImage) { $call }")
        } else if (method.arguments.getOrNull(2)?.type == "PreviewMetadata") {
            line("    frame.returnPreviewMetadata(2, kotlinArg_${method.arguments[2].name}) { $call }")
        } else if (isTextServerStructuredParser(script.baseType, method.name) ||
            (method.name == "_structured_text_parser" && engineDerives(script.baseType, "Control") &&
                method.returnType == "List<Vector3i>" && method.arguments.size == 2 && method.arguments[1].type == "String")
        ) {
            line("    frame.returnStructuredTextRanges(kotlinArg_${method.arguments.last().name}, $call)")
        } else if (method.name == "_get_tooltip_auto_translate_mode_at" &&
            engineDerives(script.baseType, "Control") && method.arguments.singleOrNull()?.type == "Vector2" &&
            method.returnType?.removeSuffix("?") in setOf("godot.api.NodeAutoTranslateMode",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // The viewport uses a native unsigned enum. An invalid override falls back to the
            // control's configured mode, as it would if the override were absent.
            val nullable = if (method.returnType?.endsWith("?") == true) "?" else ""
            val bits = if (method.returnType?.removeSuffix("?") == "godot.api.NodeAutoTranslateMode")
                "value" else "toLong()"
            val mode = "godot.api.NodeAutoTranslateMode"
            line("    val answer = $call$nullable.$bits")
            line("    frame.returnLong(answer$nullable.takeIf { it in $mode.INHERIT.value..$mode.DISABLED.value }" +
                " ?: state.user.getTooltipAutoTranslateMode().value)")
        } else if (engineDerives(script.baseType, "WebRTCDataChannelExtension") &&
            method.arguments.isEmpty() && method.name in setOf("_get_write_mode", "_get_ready_state") &&
            method.returnType in setOf("godot.api.WebRTCDataChannel.WriteMode", "godot.api.WebRTCDataChannel.ChannelState",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // The engine narrows the Variant before interpreting the enum. In particular, a
            // large invalid state must never turn into the valid OPEN state.
            val enumType = if (method.name == "_get_write_mode") "WriteMode" else "ChannelState"
            val endpoint = if (enumType == "WriteMode") "BINARY" else "CLOSED"
            val number = if (method.returnType in scriptEngineEnums) "$call.value" else "$call.toLong()"
            val maximum = "godot.api.WebRTCDataChannel.$enumType.$endpoint.value"
            line("    frame.returnLong($number.takeIf { it in 0L..$maximum } ?: 0L)")
        } else if (engineDerives(script.baseType, "MultiplayerPeerExtension") &&
            method.arguments.isEmpty() && method.name in setOf("_get_packet_mode", "_get_transfer_mode", "_get_connection_status") &&
            method.returnType in setOf("godot.api.MultiplayerPeer.TransferMode", "godot.api.MultiplayerPeer.ConnectionStatus",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // Keep invalid native status from masquerading as a connection or a transfer mode.
            // These engine virtuals initialize an unanswered enum to zero.
            val endpoint = if (method.name == "_get_connection_status") "ConnectionStatus.CONNECTED" else "TransferMode.RELIABLE"
            val number = if (method.returnType in scriptEngineEnums) "$call.value" else "$call.toLong()"
            line("    frame.returnLong($number.takeIf { it in 0L..godot.api.MultiplayerPeer.$endpoint.value } ?: 0L)")
        } else if (engineDerives(script.baseType, "WebRTCPeerConnectionExtension") && method.arguments.isEmpty() &&
            method.name in setOf("_get_connection_state", "_get_gathering_state", "_get_signaling_state") &&
            method.returnType in setOf("godot.api.WebRTCPeerConnection.ConnectionState",
                "godot.api.WebRTCPeerConnection.GatheringState", "godot.api.WebRTCPeerConnection.SignalingState",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            val endpoint = when (method.name) {
                "_get_connection_state" -> "ConnectionState.CLOSED"
                "_get_gathering_state" -> "GatheringState.COMPLETE"
                else -> "SignalingState.CLOSED"
            }
            // The native unanswered state starts at zero, never a wrapped connected or negotiating state.
            val number = if (method.returnType in scriptEngineEnums) "$call.value" else "$call.toLong()"
            line("    frame.returnLong($number.takeIf { it in 0L..godot.api.WebRTCPeerConnection.$endpoint.value } ?: 0L)")
        } else if (engineDerives(script.baseType, "XRInterfaceExtension") && method.arguments.isEmpty() &&
            method.name in setOf("_get_tracking_status", "_get_play_area_mode") &&
            method.returnType in setOf("godot.api.XRInterface.TrackingStatus", "godot.api.XRInterface.PlayAreaMode",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            val number = if (method.returnType in scriptEngineEnums) "$call.value" else "$call.toLong()"
            // XRInterfaceExtension uses UNKNOWN_TRACKING and UNKNOWN when the callback is absent.
            if (method.name == "_get_tracking_status") {
                line("    frame.returnLong($number.takeIf { it in 0L..godot.api.XRInterface.TrackingStatus.NOT_TRACKING.value } ?: godot.api.XRInterface.TrackingStatus.UNKNOWN_TRACKING.value)")
            } else {
                line("    frame.returnLong($number.takeIf { it in 0L..godot.api.XRInterface.PlayAreaMode.STAGE.value || it == godot.api.XRInterface.PlayAreaMode.CUSTOM.value } ?: godot.api.XRInterface.PlayAreaMode.UNKNOWN.value)")
            }
        } else if (script.baseType == "TextServerExtension" && method.name == "_shaped_text_get_selection" &&
            method.returnType == "PackedVector2Array" && method.arguments.map { it.type } == listOf("RID", "Long", "Long")
        ) {
            line("    frame.returnShapedTextSelection($call)")
        } else if (engineDerives(script.baseType, "XRInterfaceExtension") &&
            method.name == "_get_camera_offsets" && method.returnType == "List<Transform3D>"
        ) {
            line("    frame.returnMathList($call, MathKind.TRANSFORM3D)")
        } else if (engineDerives(script.baseType, "XRInterfaceExtension") &&
            method.name == "_get_camera_projections" && method.returnType == "List<Projection>"
        ) {
            line("    frame.returnMathList($call, MathKind.PROJECTION)")
        } else if (method.returnType in setOf("godot.api.GodotError", "Long", "Int", "Short", "Byte",
                "ULong", "UInt", "UShort", "UByte") &&
            when (method.name) {
                "_create_offer" -> engineDerives(script.baseType, "WebRTCPeerConnectionExtension") &&
                    method.arguments.isEmpty()
                "_poll" -> method.arguments.isEmpty() &&
                    (engineDerives(script.baseType, "WebRTCPeerConnectionExtension") ||
                        engineDerives(script.baseType, "MultiplayerAPIExtension"))
                "_rpc" -> engineDerives(script.baseType, "MultiplayerAPIExtension") &&
                    method.arguments.map { it.type }.let { args ->
                        args.size == 4 && args[0] in setOf("Int", "Long") &&
                            args[1] in setOf("GodotObject", "GodotObject?") && args[2] == "StringName" &&
                            args[3] in setOf("Any", "Any?", "MultiplayerRpcPayload")
                    }
                "_object_configuration_add", "_object_configuration_remove" ->
                    engineDerives(script.baseType, "MultiplayerAPIExtension") &&
                        method.arguments.map { it.type }.let { args ->
                            args.size == 2 && args[0] in setOf("GodotObject", "GodotObject?") && args[1] in setOf("Any", "Any?")
                        }
                "_set_remote_description", "_set_local_description" ->
                    engineDerives(script.baseType, "WebRTCPeerConnectionExtension") &&
                        method.arguments.map { it.type } == listOf("String", "String")
                "_add_ice_candidate" -> engineDerives(script.baseType, "WebRTCPeerConnectionExtension") &&
                    method.arguments.map { it.type } in
                        listOf(listOf("String", "Int", "String"), listOf("String", "Long", "String"))
                "_save" -> engineDerives(script.baseType, "ResourceFormatSaver") &&
                    method.arguments.map { it.type } in listOf(listOf("Resource", "String", "Int"),
                        listOf("Resource", "String", "UInt"), listOf("Resource", "String", "Long"))
                "_rename_dependencies" -> engineDerives(script.baseType, "ResourceFormatLoader") &&
                    method.arguments.map { it.type } == listOf("String", "Map<String, String>")
                "_set_uid" -> engineDerives(script.baseType, "ResourceFormatSaver") &&
                    method.arguments.map { it.type } == listOf("String", "Long")
                "_load_image" -> engineDerives(script.baseType, "ImageFormatLoaderExtension") &&
                    method.arguments.map { it.type } ==
                        listOf("Image", "FileAccess", "godot.api.ImageFormatLoader.LoaderFlags", "Double")
                "_put_packet_script" -> engineDerives(script.baseType, "MultiplayerPeerExtension") &&
                    method.arguments.singleOrNull()?.type == "PackedByteArray"
                "_import_post_parse", "_import_pre_generate", "_export_preserialize", "_export_post" ->
                    engineDerives(script.baseType, "GLTFDocumentExtension") &&
                        method.returnType == "godot.api.GodotError" && method.arguments.singleOrNull()?.type == "GLTFState"
                "_import_post", "_export_preflight", "_export_post_convert" ->
                    engineDerives(script.baseType, "GLTFDocumentExtension") &&
                        method.returnType == "godot.api.GodotError" &&
                        method.arguments.map { it.type } in listOf(listOf("GLTFState", "Node"), listOf("GLTFState", "Node?"))
                "_import_preflight", "_parse_image_data", "_parse_node_extensions", "_parse_texture_json",
                "_import_node", "_save_image_at_path" ->
                    engineDerives(script.baseType, "GLTFDocumentExtension") && method.returnType == "godot.api.GodotError" &&
                        method.arguments.map { it.type } == when (method.name) {
                            "_import_preflight" -> listOf("GLTFState", "PackedStringArray")
                            "_parse_image_data" -> listOf("GLTFState", "PackedByteArray", "String", "Image")
                            "_parse_node_extensions" -> listOf("GLTFState", "GLTFNode", "GltfNodeJson")
                            "_parse_texture_json" -> listOf("GLTFState", "GltfNodeJson", "GLTFTexture")
                            "_import_node" -> listOf("GLTFState", "GLTFNode", "GltfNodeJson", "Node")
                            else -> listOf("GLTFState", "Image", "String", "String", "Float")
                        }
                "_run" -> engineDerives(script.baseType, "EditorExportPlatformExtension") &&
                    method.arguments.map { it.type }.let { args ->
                        args.size == 3 && args[0] == "EditorExportPreset" && args[1] in setOf("Int", "Long") &&
                            args[2] in setOf("Long", "Int", "UInt", "ULong", "godot.api.EditorExportPlatform.DebugFlags")
                    }
                "_export_project", "_export_pack", "_export_zip", "_export_pack_patch", "_export_zip_patch" ->
                    engineDerives(script.baseType, "EditorExportPlatformExtension") &&
                        method.arguments.map { it.type }.let { args ->
                            val expected = if (method.name.endsWith("_patch"))
                                listOf("EditorExportPreset", "Boolean", "String", "PackedStringArray")
                            else listOf("EditorExportPreset", "Boolean", "String")
                            args.dropLast(1) == expected && args.lastOrNull() in
                                setOf("Long", "Int", "UInt", "ULong", "godot.api.EditorExportPlatform.DebugFlags")
                        }
                else -> false
            }
        ) {
            val number = if (method.returnType == "godot.api.GodotError") "$call.value" else "$call.toLong()"
            // An out-of-domain command result must never wrap to OK.
            line("    frame.returnLong($number.takeIf { it in 0L..godot.api.GodotError.ERR_PRINTER_ON_FIRE.value } ?: godot.api.GodotError.FAILED.value)")
        } else if (engineDerives(script.baseType, "VisualShaderNodeCustom") &&
            method.name in setOf("_get_input_port_type", "_get_output_port_type") &&
            method.arguments.singleOrNull()?.type in setOf("Long", "Int") &&
            method.returnType in setOf("godot.api.VisualShaderNode.PortType", "Long", "Int", "Short", "Byte",
                "ULong", "UInt", "UShort", "UByte")
        ) {
            val number = if (method.returnType == "godot.api.VisualShaderNode.PortType") "$call.value" else "$call.toLong()"
            // Godot stores types from script overrides as int. PORT_TYPE_MAX is only a bound.
            line("    frame.returnLong($number.takeIf { it in 0L..godot.api.VisualShaderNode.PortType.SAMPLER.value } ?: 0L)")
        } else if (engineDerives(script.baseType, "TextServerExtension") &&
            textServerEnumReturns[method.name]?.let { enumReturn ->
                method.arguments.map { it.type } == enumReturn.arguments &&
                    method.returnType in setOf(enumReturn.enumType, "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
            } == true
        ) {
            val enumReturn = textServerEnumReturns.getValue(method.name)
            val number = if (method.returnType == enumReturn.enumType) "$call.value" else "$call.toLong()"
            val max = "${enumReturn.enumType}.${enumReturn.maxMode}.value"
            line("    frame.returnLong($number.takeIf { it in 0L..$max } ?: ${enumReturn.fallback}L)")
        } else if (method.name == "_get_shader_mode" && method.arguments.isEmpty() &&
            engineDerives(script.baseType, "Material") &&
            method.returnType in setOf("godot.api.Shader.Mode", "Long", "Int", "Short", "Byte",
                "ULong", "UInt", "UShort", "UByte")
        ) {
            val number = if (method.returnType == "godot.api.Shader.Mode") "$call.value" else "$call.toLong()"
            val maximum = "godot.api.Shader.Mode.TEXTURE_BLIT.value"
            // Preserve the native MODE_MAX fallback, even when a wide value would truncate to TEXTURE_BLIT.
            line("    frame.returnLong($number.takeIf { it in 0L..$maximum } ?: ($maximum + 1L))")
        } else if (method.name == "_get_format" && method.arguments.isEmpty() &&
            method.returnType in setOf("godot.api.Image.Format", "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte") &&
            (engineDerives(script.baseType, "Texture2D") || engineDerives(script.baseType, "Texture3D") ||
                engineDerives(script.baseType, "TextureLayered"))
        ) {
            val number = if (method.returnType == "godot.api.Image.Format") "$call.value" else "$call.toLong()"
            // FORMAT_MAX is also the engine's unavailable-format sentinel.
            line("    frame.returnLong($number.takeIf { it in 0L..godot.api.Image.Format.MAX.value } ?: godot.api.Image.Format.MAX.value)")
        } else if (method.name == "_get_layered_type" && engineDerives(script.baseType, "TextureLayered") &&
            method.arguments.isEmpty() && method.returnType in setOf("godot.api.TextureLayered.LayeredType",
                "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            val number = if (method.returnType == "godot.api.TextureLayered.LayeredType") "$call.value" else "$call.toLong()"
            val min = "godot.api.TextureLayered.LayeredType.LAYERED_TYPE_2D_ARRAY.value"
            val max = "godot.api.TextureLayered.LayeredType.CUBEMAP_ARRAY.value"
            line("    frame.returnLong($number.takeIf { it in $min..$max } ?: $min)")
        } else if (method.name == "_get_cursor_shape" && engineDerives(script.baseType, "Control") &&
            method.arguments.singleOrNull()?.type == "Vector2" &&
            method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            val min = "godot.api.Control.CursorShape.ARROW.value"
            val max = "godot.api.Control.CursorShape.HELP.value"
            line("    frame.returnLong($call.toLong().takeIf { it in $min..$max } ?: state.user.getDefaultCursorShape().value)")
        } else if (method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte") &&
            ((method.arguments.isEmpty() &&
                ((method.name in setOf("_get_capabilities", "_get_view_count", "_get_camera_feed_id") &&
                    engineDerives(script.baseType, "XRInterfaceExtension")) ||
                    (method.name == "_get_view_count" && engineDerives(script.baseType, "RenderSceneDataExtension")))) ||
                (((method.arguments.isEmpty() &&
                    method.name in setOf("_get_collision_layer", "_get_collision_mask", "_get_contact_count")) ||
                    (method.arguments.singleOrNull()?.type in setOf("Long", "Int") &&
                        method.name in setOf("_get_contact_local_shape", "_get_contact_collider_shape"))) &&
                    (engineDerives(script.baseType, "PhysicsDirectBodyState2DExtension") ||
                        engineDerives(script.baseType, "PhysicsDirectBodyState3DExtension"))))
        ) {
            // Match each receiver's native return width and no-override value.
            val signed = method.name in setOf("_get_camera_feed_id", "_get_contact_count",
                "_get_contact_local_shape", "_get_contact_collider_shape")
            val maximum = if (signed) "Int.MAX_VALUE" else "UInt.MAX_VALUE"
            val fallback = when {
                method.name == "_get_view_count" && engineDerives(script.baseType, "XRInterfaceExtension") -> "1L"
                else -> "0L"
            }
            if (method.returnType == "ULong") {
                line("    frame.returnLong($call.takeIf { it <= $maximum.toULong() }?.toLong() ?: $fallback)")
            } else {
                val minimum = if (signed) "Int.MIN_VALUE.toLong()" else "0L"
                line("    frame.returnLong($call.toLong().takeIf { it in $minimum..$maximum.toLong() } ?: $fallback)")
            }
        } else if (method.name == "_get_mix_rate" && method.arguments.isEmpty() &&
            engineDerives(script.baseType, "VideoStreamPlayback") &&
            method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // The enabled video resampler needs a positive source rate. Match its output rate
            // when an override cannot fit the signed engine slot.
            val result = if (method.returnType == "ULong") "$call.takeIf { it <= Int.MAX_VALUE.toULong() }?.toLong()"
                else "$call.toLong().takeIf { it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }"
            line("    frame.returnLong($result ?: godot.api.AudioServer.getMixRate().toLong())")
        } else if (engineDerives(script.baseType, "Mesh") && method.arguments.singleOrNull()?.type in setOf("Long", "Int") &&
            method.name in setOf("_surface_get_array_len", "_surface_get_array_index_len",
                "_surface_get_format", "_surface_get_primitive_type") &&
            method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")
        ) {
            // Mesh narrows these Variants to int or uint32_t before selecting and reading geometry.
            val signed = method.name == "_surface_get_array_len" || method.name == "_surface_get_array_index_len"
            val minimum = if (signed) "Int.MIN_VALUE.toLong()" else "0L"
            val maximum = if (signed) "Int.MAX_VALUE" else "UInt.MAX_VALUE"
            val fallback = if (method.name == "_surface_get_primitive_type") "(godot.api.Mesh.PrimitiveType.TRIANGLE_STRIP.value + 1L)" else "0L"
            val result = if (method.returnType == "ULong") "$call.takeIf { it <= $maximum.toULong() }?.toLong()"
                else "$call.toLong().takeIf { it in $minimum..$maximum.toLong() }"
            line("    frame.returnLong($result ?: $fallback)")
        } else if (method.returnType in setOf("Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte") &&
            ((engineDerives(script.baseType, "VisualShaderNodeCustom") &&
                ((method.arguments.isEmpty() &&
                    method.name in setOf("_get_input_port_count", "_get_output_port_count", "_get_property_count")) ||
                    (method.name == "_get_default_input_port" &&
                        method.arguments.singleOrNull()?.type == "godot.api.VisualShaderNode.PortType") ||
                    (method.name == "_get_property_default_index" &&
                        method.arguments.singleOrNull()?.type in setOf(
                            "Long", "Int", "Short", "Byte", "ULong", "UInt", "UShort", "UByte")))) ||
                (method.name == "_shaped_get_run_font_size" &&
                    method.arguments.map { it.type } in listOf(listOf("RID", "Long"), listOf("RID", "Int")) &&
                    engineDerives(script.baseType, "TextServerExtension")) ||
                (method.arguments.isEmpty() &&
                    ((method.name == "_get_channels" && engineDerives(script.baseType, "VideoStreamPlayback")) ||
                        (method.name == "_get_loop_count" && engineDerives(script.baseType, "AudioStreamPlayback")) ||
                        (method.name in setOf("_get_beat_count", "_get_bar_beats") &&
                            engineDerives(script.baseType, "AudioStream")) ||
                        (method.name == "_get_priority" && engineDerives(script.baseType, "EditorNode3DGizmoPlugin")) ||
                        (method.name == "_get_options_count" && engineDerives(script.baseType, "EditorExportPlatformExtension")) ||
                        (method.name in setOf("_get_format_version", "_get_import_order", "_get_preset_count") &&
                            engineDerives(script.baseType, "EditorImportPlugin")) ||
                        (method.name in setOf("_get_surface_count", "_get_blend_shape_count") &&
                            engineDerives(script.baseType, "Mesh")) ||
                        (method.name in setOf("_get_unique_id", "_get_remote_sender_id") &&
                            engineDerives(script.baseType, "MultiplayerAPIExtension")) ||
                        (method.name in setOf("_get_available_packet_count", "_get_packet_channel",
                            "_get_packet_peer", "_get_transfer_channel", "_get_unique_id") &&
                            engineDerives(script.baseType, "MultiplayerPeerExtension")) ||
                        (method.name in setOf("_get_available_packet_count", "_get_id", "_get_max_packet_life_time",
                            "_get_max_retransmits", "_get_buffered_amount") &&
                            engineDerives(script.baseType, "WebRTCDataChannelExtension")) ||
                        (method.name == "_get_available_packet_count" &&
                            engineDerives(script.baseType, "PacketPeerExtension")) ||
                        (method.name == "_get_available_bytes" &&
                            engineDerives(script.baseType, "StreamPeerExtension")) ||
                        (method.name in setOf("_get_width", "_get_height", "_get_mipmap_count") &&
                            engineDerives(script.baseType, "Texture2D")) ||
                        (method.name in setOf("_get_width", "_get_height", "_get_layers") &&
                            engineDerives(script.baseType, "TextureLayered")) ||
                        (method.name in setOf("_get_width", "_get_height", "_get_depth") &&
                            engineDerives(script.baseType, "Texture3D")))))
        ) {
            // These engine receivers narrow the Variant directly to signed int32. A video
            // channel count that truncates to a positive value also installs the audio callback.
            // A multiplayer ID that truncates to another valid ID names the wrong peer.
            // Use the native no-override default when the value cannot fit the slot.
            val inRange = if (method.returnType == "ULong") "it <= Int.MAX_VALUE.toULong()"
                else "it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()"
            val result = if (method.returnType == "ULong") "$call.takeIf { $inRange }?.toLong()"
                else "$call.toLong().takeIf { $inRange }"
            val fallback = if (method.name == "_get_unique_id" &&
                engineDerives(script.baseType, "MultiplayerAPIExtension")) "1L" else "0L"
            line("    frame.returnLong($result ?: $fallback)")
        } else if (method.returnType?.removeSuffix("?") in setOf("ExportResourceCopy", "ExportSceneCopy")) {
            val owner = if (method.returnType?.removeSuffix("?") == "ExportResourceCopy") "state.user, " else ""
            line("    frame.$writer(${owner}kotlinArg_${method.arguments.first().name},")
            line("        \"${script.className}.${method.name}\", \"$scriptResRoot${method.fileName}\", ${method.line},")
            line("    ) { $call }")
        } else if (method.returnType == "PrimitiveMeshArrays") {
            line("    frame.returnPrimitiveMeshArrays(state.user, $call)")
        } else if (writer == null) {
            line("    $call")
            line("    frame.returnVoid()")
        } else if (method.name == script.stateMethod) {
            // The read-back channel: the registry path and the dispatched path call this one method, so the
            // driver's equality assertion measures instance lookup rather than two string builders.
            line("    frame.returnString(state.snapshot())")
        } else if (method.returnType != null && isNullableValue(method.returnType)) {
            // P5-10 — `null` answers NIL; a value is written exactly as the non-null type would be.
            line("    val result = $call")
            val value = methodBoundaryWriteValue(method.returnType.removeSuffix("?"), "result")
            line("    if (result == null) frame.returnVoid() else frame.$writer($value)")
        } else {
            line("    frame.$writer(${methodBoundaryWriteValue(method.returnType, call)})")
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

    for (field in script.debugFields) {
        val accessor = field.name.replaceFirstChar { it.uppercase() }
        val read = "(state as $holder).user." + (field.accessor?.let { "$it()" } ?: field.name)
        blank()
        line("/** Debugger member `${field.name}` (matrix 5.5) — a plain field, read only, never written. */")
        line("private fun ${instance}Field${accessor}Read(state: ScriptObject): PropValue? =")
        val exportType = debugExportShape(field.type)
        if (field.type == DELEGATED_DEBUG_TYPE) {
            // P5-338 — the delegate's own `getValue` is user code; a breakpoint must not run it to name a field.
            line("    DynamicDebugValue(\"<delegated value>\")")
        } else if (field.type == LAZY_DEBUG_TYPE) {
            line("    DynamicDebugValue(godot.binding.DebugLazy.peek((state as $holder).user, \"${field.name}\"))")
        } else if (field.type == COMPUTED_DEBUG_TYPE) {
            line("    DynamicDebugValue(\"<computed property>\")")
        } else if (field.type == DYNAMIC_DEBUG_TYPE) {
            // P5-114 — read at run time; a read that throws becomes the exception's name, never a crash in a break.
            line("    DynamicDebugValue(runCatching<Any?> { $read }.getOrElse { \"<\" + (it::class.simpleName ?: \"error\") + \">\" })")
        } else if (exportType != null) {
            // P5-67 — the export channel's own read expression for this type.
            val engine = if (isObjectExport(exportType)) boundaryType(exportType)
                else types[exportType] ?: engineTypes[exportType] ?: wrappedEngineTypes[exportType] ?: scriptEnumType(exportType)
                    ?: resourceMapShape(exportType)?.boundaryType()
            val property = ParsedProperty(field.name, exportType, "", null, false,
                elementNullable = resourceMapShape(exportType)?.nullable == true)
            line("    ${exportReadExpression(property, requireNotNull(engine) { "no engine type for $exportType" }, read)}")
        } else {
            val conversion = debugFieldConversions.getValue(field.type.removeSuffix("?"))
            if (field.type.endsWith("?")) line("    $read?.let { ${conversion.format("it")} }")
            else line("    ${conversion.format(read)}")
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
    // P1-8 — only a class that asked for them carries these, so every other table is byte-identical.
    script.globalName?.let { line("    globalName = \"$it\",") }
    if (script.iconPath.isNotEmpty()) line("    iconPath = \"${script.iconPath}\",")
    if (script.isTool) line("    isTool = true,")
    // P5-41 — the parent *script* (not the engine base), which `_get_base_script` answers with.
    script.parent?.let { parent -> scriptFileByClass[parent] }?.let { line("    parentPath = \"$scriptResRoot$it\",") }
    // Matrix 5.7 — the class's own file, the source an exception in its constructor or one of its closures names.
    line("    sourcePath = \"$scriptResRoot${script.fileName}\",")
    line("    sourceDigest = \"$sourceDigest\",")
    line("    qualifiedName = \"${script.packageName}.${script.className}\",")
    // Matrix 1.12 (P5-99) — the enums declared in this script's file are its constants.
    scriptEnumIndex.values.distinct().filter { it.fileName == script.fileName }.takeIf { it.isNotEmpty() }?.let { enums ->
        line("    constants = mapOf(" + enums.joinToString(", ") { ref ->
            "\"${ref.name}\" to listOf(" + ref.entries.joinToString(", ") { "\"$it\"" } + ")"
        } + "),")
    }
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
        if (method.publishedArguments.isEmpty()) {
            line("            arguments = emptyList(),")
        } else {
            line("            arguments = listOf(")
            for ((index, argument) in method.publishedArguments.withIndex()) {
                val type = argument.type.removeSuffix("?")
                val engine = types.getValue(type)
                val published = if (isNullableValue(argument.type)) "GDEXTENSION_VARIANT_TYPE_NIL" else engine.variantEnum
                // Read only resolved scalar arguments without an engine-object lifetime. The same
                // reader supplies the generated dispatch body, including its range and coercion rules.
                val debugValue = when {
                    narrowInteger(type) -> "CValue.Number(it.toLong())"
                    type == "Float" || type == "Double" -> "CValue.Decimal(it.toDouble())"
                    type == "String" -> "CValue.Text(it)"
                    type == "StringName" -> "CValue.Name(it.text)"
                    else -> null
                }
                val read = readerCall(engine, "index")
                val valueRowsReader = debugValueRowsReader(argument.type)
                val debugger = when {
                    hasDebugFixedCollection(script.baseType, method.name, index, argument.type) ->
                        if (valueRowsReader != null) {
                            val nullableCells = "?>" in argument.type
                            val snapshot = if (valueRowsReader == "readDebugUnsignedKeyRows") ", ::snapshotDebugUnsignedKeyRows" else ""
                            ", debugRead = { frame, index -> frame.debugValueRowsArgument(index, ${engine.variantEnum}, $nullableCells, ::$valueRowsReader$snapshot) }"
                        } else {
                            ", debugRead = { frame, index -> frame.debugCollectionArgument(index, ${engine.variantEnum}) { frame.$read } }"
                        }
                    debugValue != null -> ", debugRead = { frame, index -> frame.$read?.let { $debugValue } }"
                    else -> ""
                }
                line("                ScriptArg(\"${argument.name}\", $published${enumClassArgument(argument.type)}$debugger),")
            }
            line("            ),")
        }
        val returnType = when {
            method.returnType == "EditorImportSchema" && method.arguments.size == 1 -> null
            usesPackedVirtualStringResult(script, method) -> "GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY"
            else -> method.returnType?.let {
                if (isNullableValue(it)) "GDEXTENSION_VARIANT_TYPE_NIL" else types.getValue(it.removeSuffix("?")).variantEnum
            }
        }
        line("            returnType = ${returnType ?: "null"},")
        method.returnType?.let { line("            completionType = \"${completionType(it)}\",") }
        method.returnType?.takeIf { isScriptEnum(it) }?.let { line("            returnEnumClass = \"${enumClassName(it)}\",") }
        if (method.returnType?.let(::isNullableEngineEnumValue) == true) line("            returnIsVariant = true,")
        method.returnType?.let(scriptEngineEnums::get)?.let { (engineName, bitfield) ->
            line("            returnEnumClass = \"$engineName\",")
            if (bitfield) line("            returnEnumIsBitfield = true,")
        }
        method.varargArgument?.let { rest ->
            // Published as a flag, not as one more argument — GDScript's own shape for a rest parameter.
            val element = types.getValue(rest.type)
            line("            varargType = ${element.variantEnum},")
            val collection = hasDetachedDebugCollection(rest.type)
            if (hasDebugRestValue(rest.type) || collection) {
                val read = readerCall(element, "index")
                val container = if (collection) ", ${element.variantEnum}" else ""
                line("            debugRest = ScriptDebugRest(\"${rest.name}\"$container) { frame, index -> frame.$read },")
            }
        }
        if (method.requiredCount != method.publishedArguments.size) {
            // Only an entry with a default carries these two, so every table written before #52 is unchanged.
            // `defaults` is the metadata half — the same values the call site above substitutes, published so the
            // Inspector, the docs and `Object.get_method_list()` see one declaration and not two.
            val defaulted = method.arguments.filter { it.default != null }
            line("            requiredCount = ${method.requiredCount},")
            line("            defaults = listOf(")
            for (argument in defaulted) {
                if (argument.default == "null") {
                    // Id 0 is the binding's "no object", and `ObjectValue.writeInto` writes it as NIL — the published
                    // `null` of a nullable object or (matrix 2.6) a nullable value alike.
                    line("                ObjectValue(0L),")
                    continue
                }
                if (isScriptEnum(argument.type)) {
                    line("                IntValue(${argument.default}.ordinal.toLong()),")
                    continue
                }
                if (argument.type.removeSuffix("?") in scriptEngineEnums) {
                    line("                IntValue(${argument.default}.value),")
                    continue
                }
                if (narrowInteger(argument.type)) {
                    line("                IntValue(${argument.default}.toLong()),")
                    continue
                }
                if (argument.type == "Float") {
                    line("                FloatValue(${argument.default}.toDouble()),")
                    continue
                }
                val valueClass = requireNotNull(types.getValue(argument.type).propValueClass) {
                    "${argument.type} has no PropValue writer, so its default cannot be published"
                }
                line("                $valueClass(${argument.default}),")
            }
            line("            ),")
        }
        method.rpc?.let { rpc ->
            line("            rpc = ScriptRpc(mode = ${rpc.mode}, transferMode = ${rpc.transfer}, callLocal = ${rpc.callLocal}, " +
                "channel = ${rpc.channel}),")
        }
        line("            invoke = ::${entryName(method)},")
        line("        ),")
    }
    line("    ),")
    line("    properties = listOf(")
    // P5-36 — one editor-only CALLABLE property per `@ExportToolButton` method: the Inspector draws a button for it
    // (`EditorInspectorToolButtonPlugin` matches CALLABLE + PROPERTY_HINT_TOOL_BUTTON + EDITOR) and calls the value,
    // a method Callable on the owner. Not stored, never written.
    for (method in script.methods.filter { it.toolButton != null }) {
        line("        ScriptProperty(")
        line("            name = \"${method.name}\",")
        line("            type = GDEXTENSION_VARIANT_TYPE_CALLABLE,")
        line("            hint = PROPERTY_HINT_TOOL_BUTTON,")
        line("            hintString = \"${method.toolButton}\",")
        line("            usage = PROPERTY_USAGE_EDITOR,")
        line("            read = { state -> MethodCallableValue(state.instanceId, \"${method.name}\") },")
        line("            write = { _, _ -> false },")
        line("            default = MethodCallableValue(0L, \"${method.name}\"),")
        line("        ),")
    }
    for (property in script.properties) {
        val engine = types.getValue(property.type)
        val shape = requireNotNull(exportShape(property.type)) { "no export metadata for ${property.type}" }
        val accessor = property.name.replaceFirstChar { it.uppercase() }
        line("        ScriptProperty(")
        line("            name = \"${property.name}\",")
        line("            type = ${engine.variantEnum},")
        if (property.customGetter) line("            customGetter = true,")
        line("            completionType = \"${completionType(property.type)}\",")
        if (narrowInteger(property.type)) {
            val (low, high) = narrowBounds(property.type)
            line("            integerDomain = $low..$high,")
        } else if (isScriptEnum(property.type)) {
            val enumType = scriptEnumIndex.getValue(property.type).qualified
            line("            integerDomain = 0L until $enumType.entries.size.toLong(),")
        }
        if (property.range != null) {
            line("            hint = PROPERTY_HINT_RANGE,")
            line("            hintString = \"${property.range}\",")
        } else if (property.exactInt64Inspector) {
            val hint = requireNotNull(exactInt64InspectorHint(property.type))
            line("            hintString = \"godot_kotlin:$hint\",")
        } else if (property.valueRowsInspector) {
            val kind = requireNotNull(valueRowsInspectorKind(property.type))
            line("            hintString = \"godot_kotlin:$kind\",")
        } else if (shape.hint.isNotEmpty()) {
            line("            hint = ${shape.hint},")
            line("            hintString = \"${shape.hintString}\",")
        }
        // A script variable is not a C++ property, and `PROPERTY_USAGE_SCRIPT_VARIABLE` is what tells the
        // Inspector it still belongs to a real, saveable declaration — GDScript sets it on every `@export`,
        // which is where the measured `usage=4102` comes from.
        val engineEnum = scriptEngineEnums[property.type]
        // The Inspector's numeric widgets cannot preserve all 64 bits of flags or integer dictionary keys.
        val bitfield = engineEnum?.second == true || engineEnumDescriptor(containerElementType(property.type))?.second == true
        val intDictionaryKeys = hasIntegerDictionaryKeys(property.type)
        val baseUsage = if (property.exactInt64Inspector || isInt32Rows(property.type) || isDoubleRows(property.type) || isValueRowMap(property.type) || property.type == "List<List<Boolean>>" || property.type == "List<List<String>>" || engineEnumRowShape(property.type) != null || bitfield || intDictionaryKeys || isNullableIntegerDictionary(property.type) ||
            isNullableIntegerList(property.type) || nullableScalarElement(property.type) != null ||
            property.type == "List<List<Long>>" || property.type == "List<List<Long?>>" || property.type == "List<List<String?>>" ||
            property.type == "List<List<Boolean?>>" || property.type == "Map<String, List<Long>>" || property.type == "Map<String, List<Long?>>" ||
            isNumericGroupMap(property.type))
            "PROPERTY_USAGE_STORAGE" else "PROPERTY_USAGE_DEFAULT"
        val enumUsage = when {
            engineEnum?.second == true -> " or PROPERTY_USAGE_CLASS_IS_BITFIELD"
            engineEnum != null || isScriptEnum(property.type) -> " or PROPERTY_USAGE_CLASS_IS_ENUM"
            else -> ""
        }
        line("            usage = $baseUsage or PROPERTY_USAGE_SCRIPT_VARIABLE$enumUsage,")
        // Matrix 2.4 — the declaring file, for the Inspector's per-script section (an inherited export names its own).
        if (property.fileName.isNotEmpty()) line("            ownerPath = \"$scriptResRoot${property.fileName}\",")
        line("            read = ::${instance}Prop${accessor}Read,")
        line("            write = ::${instance}Prop${accessor}Write,")
        line("            default = ${exportDefaultExpression(property, engine, shape)},")
        if (shape.className.isNotEmpty()) {
            line("            className = \"${shape.className}\",")
        }
        if (isScriptExport(property.type)) {
            line("            checkClass = \"${exportEngineBase(property.type)}\",")
        }
        if (property.holdsReferences() && property.type != "RefCounted" && containerElementType(property.type) != "RefCounted") {
            line("            refBearing = true,")
        }
        if (shape.elementBuiltin.isNotEmpty()) {
            line("            elementBuiltin = ${shape.elementBuiltin},")
        }
        if (intDictionaryKeys) {
            line("            intDictionaryKeys = true,")
        }
        if (property.elementNullable) {
            line("            elementNullable = true,")
        }
        if (property.line > 0) {
            line("            line = ${property.line},")
        }
        if (shape.elementClass.isNotEmpty()) {
            line("            elementClass = \"${shape.elementClass}\",")
        }
        line("        ),")
    }
    line("    ),")
    line("    signals = listOf(")
    for (signal in script.signals) {
        // P5-32 — a nullable value argument is published as Variant (NIL), as a nullable value parameter is; a
        // nullable object keeps its OBJECT type, whose value may already be null.
        val args = signal.arguments.joinToString(", ") {
            val base = it.type.removeSuffix("?")
            val published = if (it.type.endsWith("?") && !isNullableObject(it.type)) "GDEXTENSION_VARIANT_TYPE_NIL"
                else types.getValue(base).variantEnum
            "ScriptArg(\"${it.name}\", $published${enumClassArgument(it.type)})"
        }
        line("        ScriptSignal(\"${signal.name}\", listOf($args), line = ${signal.line}),")
    }
    line("    ),")
    // Only a class with plain public scalar fields carries the list, so every other table is byte-identical.
    if (script.debugFields.isNotEmpty()) {
        line("    debugFields = listOf(")
        for (field in script.debugFields) {
            val accessor = field.name.replaceFirstChar { it.uppercase() }
            val computed = when {
                field.engineReadable -> ", computed = true, engineReadable = true"
                field.computed -> ", computed = true"
                else -> ""
            }
            line("        ScriptDebugField(\"${field.name}\", ${field.line}, ::${instance}Field${accessor}Read$computed),")
        }
        line("    ),")
    }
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
