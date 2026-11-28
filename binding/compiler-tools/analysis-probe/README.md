# Standalone Kotlin/Native Analysis API probe

This opt-in development probe uses Kotlin PSI and K2 Analysis API 2.4.21 on macOS Apple Silicon. A fresh standalone session reads an unpacked Native stdlib, POSIX library, Godot binding KLIB and its cinterop KLIB. It checks the actual overload and inferred expression type for `maxOf(Int, Int)` in the saved file and `maxOf(Double, Double)` in an in-memory contextual `KtFile`. Both resolve `godot.scripting.Vector2.length(): Double` from the binding module. The second fresh process omits the binding and cinterop KLIBs and requires the Godot call to stay unresolved while stdlib overloads still resolve. Both checks compare the file on disk with its original contents.

The probe reports KLIB source filenames separately from symbol resolution. The tested Godot member returned no source filename. Session setup, first saved analysis and subsequent in-memory analysis are measured separately. Each lane disposes its project and exits its own headless JVM. The normal editor, build and export paths have no dependency on this probe or its JVM classpath.

## Run locally

Provide Python 3.11 or later, JDK 17, an installed Kotlin/Native 2.4.21 distribution, a macOS arm64 binding build, and the exact JARs in [the dependency lock](dependencies.sha256). Place the JARs in a separate directory under the listed filenames. The runner checks SHA-256 before launching Java and uses temporary files for the source and classes. It runs offline and requires no Gradle project setup.

```sh
python3 binding/compiler-tools/analysis-probe/run.py \
  --dependencies /absolute/path/to/pinned-analysis-jars \
  --jdk /absolute/path/to/jdk-17 \
  --konan-home /absolute/path/to/kotlin-native-prebuilt-macos-aarch64-2.4.21 \
  --binding-build /absolute/path/to/godot-kotlin/binding/build
```

| Maven coordinates | Repository and declared license |
| --- | --- |
| `org.jetbrains.kotlin:swift-export-embeddable:2.4.21`, `org.jetbrains.kotlin:kotlin-compiler-embeddable:2.4.21`, `org.jetbrains.kotlin:kotlin-stdlib:2.4.21` | [Maven Central](https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/), Apache-2.0 |
| `com.intellij.platform:kotlinx-coroutines-core-jvm:1.8.0-intellij-13` | [JetBrains IntelliJ Dependencies](https://packages.jetbrains.team/maven/p/ij/intellij-dependencies/com/intellij/platform/kotlinx-coroutines-core-jvm/1.8.0-intellij-13/), Apache-2.0 |
| `org.jetbrains.kotlinx:kotlinx-serialization-core-jvm:1.7.3` | [Maven Central](https://repo.maven.apache.org/maven2/org/jetbrains/kotlinx/kotlinx-serialization-core-jvm/1.7.3/), Apache-2.0 |
| `com.github.ben-manes.caffeine:caffeine:2.9.3` | [Maven Central](https://repo.maven.apache.org/maven2/com/github/ben-manes/caffeine/caffeine/2.9.3/), Apache-2.0 |
| `io.opentelemetry:opentelemetry-api:1.41.0`, `io.opentelemetry:opentelemetry-context:1.41.0` | [Maven Central](https://repo.maven.apache.org/maven2/io/opentelemetry/), Apache-2.0 |
| `org.checkerframework:checker-qual:3.43.0` | [Maven Central](https://repo.maven.apache.org/maven2/org/checkerframework/checker-qual/3.43.0/), MIT |
| `com.google.errorprone:error_prone_annotations:2.28.0` | [Maven Central](https://repo.maven.apache.org/maven2/com/google/errorprone/error_prone_annotations/2.28.0/), Apache-2.0 |

JetBrains' Swift Export JAR packages the relocated Standalone Analysis API and its Native support. Use it with the same-version embeddable compiler on this isolated classpath. Kotlin 2.4.21's Analysis API version catalog identifies the patched IntelliJ coroutines variant. The ordinary coroutines artifact causes background executor failures in this embedding. [Swift Export 2.4.21 POM](https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/swift-export-embeddable/2.4.21/swift-export-embeddable-2.4.21.pom), [Kotlin 2.4.21 dependency catalog](https://github.com/JetBrains/kotlin/blob/v2.4.21/gradle/libs.versions.toml), [JetBrains KT-84410](https://youtrack.jetbrains.com/issue/KT-84410).

## Opt-in editor lookup

Set `GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR` to the absolute JAR directory when launching the editor with the existing compiler host configured. The host verifies and copies the pinned JARs into the request's temporary directory before launching Java. The Analysis API resolves bare calls to exact local named functions in the active buffer, with the scalar and array argument proofs described below. The selected local declaration and its lexical scope are in the buffer itself, so the host can attempt this path without a complete cross-file index. Cross-file answers still require a complete supplied candidate snapshot. The declaration has at most sixteen value parameters with at most one vararg slot, every omitted ordinary parameter must have a declared default according to K2, and it has no type or context parameters, receiver, or suspend modifier.

Cross-file lookup accepts an explicit import of a top-level function, including an ordinary alias for a backtick-escaped declaration. It also accepts compact package-qualified calls when a candidate snapshot has that package and K2 resolves a unique top-level declaration in it. The worker checks the PSI qualifier against the declaration package. Member calls, safe calls, extension receivers, and qualifiers with whitespace inside the package path or before its final dot use the existing FIR path. The worker checks the compiler's canonical declaration name and returns the name visible at the call. If multiple explicit imports expose the same alias, FIR handles the request. It accepts a zero-argument call under the same signature restrictions, or up to sixteen supported scalar or vararg arguments. K2 must map every argument to a declared parameter. The worker accepts non-interpolated strings, Boolean and Char literals, finite Float and Double literals, and integral constants of type Int, Long, Byte or Short. It accepts a single unary sign on numeric constants where Kotlin can prove the resulting value and type. K2 must resolve the call and map each argument to its parameter. A null literal may fill a nullable String, Boolean, Char or signed numeric parameter when strict K2 subtyping confirms the mapping. A same-buffer immutable local initialized to null also needs an explicit supported nullable type. Null arguments with ambiguous overloads, nonnullable slots or unsupported types use FIR. Ordinary parameters require distinct mappings. Positional vararg elements may map to the same parameter when each has the exact supported element type. Named arguments may appear in a different order from their declaration. A bare reference can supply a scalar argument when K2 resolves it to an immutable local `val` in the same buffer, initialized directly from one of the supported literals. For scalar arguments, the resolved argument and any local declaration agree with the exact nonnullable built-in type of the ordinary parameter or vararg element. The declaration and supplied argument list are each capped at sixteen entries, with at most one vararg parameter. An ordinary parameter after a non-tail vararg can be supplied by name or omitted when it declares a default. One spread or named vararg array can use an initialized immutable local `val` in the same buffer when K2 confirms the exact primitive array type for its declaration, reference, and initializer. Supported array types are `BooleanArray`, `CharArray`, `ByteArray`, `ShortArray`, `IntArray`, `LongArray`, `FloatArray`, `DoubleArray`, and `Array<String>`. A single spread or named array can accompany the other arguments within the same ceiling. For a direct array argument, the worker accepts only the corresponding standard library array factory with zero to sixteen supported literals of the exact element type. For String it also accepts the standard library's emptyArray<String>() and arrayOf<String>() when K2 proves the exact invariant result. The invariant Array<String> result may satisfy a projected Array<out String> slot. Star projections and projected caller arrays use FIR. A named spread uses the same proof. K2 must resolve the factory to the standard library symbol and verify the exact resulting array type. Calls to project-defined factories and nested or computed elements use FIR. Mutable locals, mismatched initializers, mixed array and element arguments, and unproved array shapes use FIR. A vararg the call omits entirely has no element left to map, so K2's empty array is accepted once every other omitted ordinary parameter declares a default. K2 must establish that every omitted ordinary parameter has a declared default. This covers omitted trailing positional arguments, named arguments that omit an earlier parameter, and calls that omit all defaults. The worker does not evaluate omitted default expressions. Missing required arguments and unsupported mappings fall through to FIR. For contextual integral constants, K2 must evaluate the expression and agree with the mapped parameter's type. FIR handles unsupported shapes and the minimum Long literal. The host supplies the existing dirty editor overlays and verified project index snapshots only for a complete scan of the single in-project `scripts` root, with no additional roots or attached libraries, and at most 64 files and 384 KiB in total. The worker declines cross-file lookup when a supplied snapshot contains syntax errors. Results use the existing line-based navigation protocol. Overlay identity and text are checked before navigation, and indexed locations retain their resource path, snapshot and disk digest.

Member property reads with an explicit typed receiver now support ordinary and null-safe access to an authored property, including a stored `var`, a primary-constructor property, an override, or a uniquely inherited getter. The standalone worker requires a complete source snapshot and checks the exact dispatch receiver, source owner and property spelling. It declines intersection overrides with multiple origins, type-parameter receivers without a concrete dispatch type, and property mutations. With the pinned JAR directory configured, run `python3 parity/editor_async_navigation.py --case member-property-lookup` for the real CodeEdit cases. The Analysis API editor matrix also runs that probe.

The worker gets up to six seconds for the verified dependency snapshot, javac, JVM startup and lookup. Before launching it, the host reserves eight seconds for Native FIR within the existing compiler deadline. Unavailable dependencies, worker failure, unsupported syntax, and declined lookups fall through to the existing FIR resolver. Unset `GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR` to use the default FIR path throughout. Optional `GODOT_KOTLIN_COMPLETION_ANALYSIS_API_TRACE=1` reports the selected branch and elapsed time, including how an unavailable worker ended. The worker classpath lives in the developer's separate dependency directory and temporary request directory.

The headless editor fixture is selected with `GODOT_KOTLIN_EDITOR_PROBE=kanalysislookup`. It drives CodeEdit's symbol lookup with an unsaved buffer, verifies a local jump and a top-level fallback, and checks that an ambiguous call keeps the caret and disk source unchanged.


Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysiscrosslookup` to exercise cross-file lookup. For a positive sidecar trace, create an isolated test project with the built `addons/godot-kotlin` and `addons/kotlin-editor-probe` directories, the extension list and the two registered scripts `scripts/debug_store.kt` and `scripts/chain_middle.kt`. Enable the probe addon and use the official Godot headless editor. The fixture creates and removes its own indexed source and checks both live overlay coordinates, read-only indexed coordinates, stale digest refusal, and ambiguous-import refusal. A project over the sidecar limit exercises FIR fallback through the same fixture.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisargumentlookup` for the same cross-file fixture with competing literal overloads. It checks that an integer selects the later overlay declaration, a string selects the later indexed declaration, and a string argument to an integer-only function leaves navigation unchanged.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisnamedlookup` to exercise two arguments. The fixture puts competing signatures first, then checks positional selection in the unsaved overlay, reordered named selection in the indexed file, and refusal of an unknown parameter name.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysislocallookup` to verify literal-initialized local `val` arguments in positional overlay and reordered indexed lookups. Replacing the local `val` with a `var` exercises the FIR fallback.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisaliaslookup` to check aliased calls to escaped overlay and indexed declarations, reordered named arguments, and FIR fallback when two explicit imports share the alias.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisprimitivelookup` to check positional and reordered `Long`/`Boolean` arguments, literal-initialized local variables, and lookup for an unsuffixed integer passed to a `Long` parameter. Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisintegrallookup` to check contextual Long, Byte and Short arguments and FIR fallback.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisdefaultlookup` to check omitted trailing and earlier named defaults, literal-initialized local arguments, all-default zero-argument calls, and computed-argument and wrong-name fallback.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisqualifiedlookup` to exercise package-qualified calls against dirty overlays and indexed declarations, including overloads, local literal values, and omitted defaults.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvararglookup` to exercise Int positional varargs with competing String overloads, a named argument after a non-tail vararg, and spread and computed-argument fallback. Separate direct compiler comparisons exercise the String target and an omitted declared default tail.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvarargarraylookup` for local `IntArray` navigation or `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvararglongarraylookup` for the same overlay, indexed and refusal checks with `LongArray`. Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvarargstringarraylookup` for the element type beyond the primitive arrays, where the target is `Array<String>` and the competing declaration keeps the `IntArray` shape. Check empty spreads in the primitive and String lanes, the named empty String array, and refusal with an explicitly wrong element type.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvarargwidelookup` for positional varargs beyond the accepted pair: five elements in the unsaved overlay, three plus a named tail in the indexed source, and fallbacks for a local `val` element, a computed element, a spread of a literal array, and a call past the sixteen-argument ceiling.

The same-buffer CodeEdit lane also checks local functions shadowing outer declarations with named default parameters, null arguments and an array spread.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisnullablelookup` for null literals, typed immutable null locals, named reordered nullable parameters and wrong-type refusal.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysismanylookup` for three ordinary parameters, competing overloads, named reordering with contextual Short/Byte literals, an omitted Boolean default, local values, computed fallback and wrong-type refusal.

Use `GODOT_KOTLIN_EDITOR_PROBE=kanalysisvarargemptylookup` for a call that omits the vararg entirely, with the overlay and indexed checks both selecting the declaration whose vararg is empty, plus a named array literal, an element-plus-default call and the unknown-name refusal.


Run the five current Analysis API CodeEdit lanes together with the local build using:

```
python3 parity/editor_tooling.py --analysis-api-dir /absolute/path/to/pinned-analysis-jars
```

The same option on the root CI command runs these lanes after the normal acceptance. With CI's preflight-only option, it verifies the JAR digests without launching the editor.
