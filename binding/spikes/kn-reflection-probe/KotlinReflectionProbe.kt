package godot.binding

import kotlin.reflect.KMutableProperty1
import kotlin.reflect.KProperty1

/**
 * Spike 6 probe: can the method/property/signal table come **from a compiled Kotlin class** instead of from
 * the hand-written `playerScriptClass`?
 *
 * That is M2-A's last open criterion, and it is a Kotlin/Native question (§6.4 class ②), not a Godot ABI
 * question — so it is measurable without the engine at all.
 *
 * HOW TO RUN (this file deliberately sits outside every source set, so it never reaches the shipped library):
 *   1. copy it to `src/nativeMain/kotlin/godot/binding/`;
 *   2. inside `macosArm64 { binaries { … } }` in `build.gradle.kts` add
 *      `executable("ktProbe") { entryPoint = "godot.binding.probeMain" }`;
 *   3. `./gradlew linkKtProbeDebugExecutableMacosArm64`
 *      then `./build/bin/macosArm64/ktProbeDebugExecutable/ktProbe.kexe`.
 * Step 2 puts the probe in the **main** compilation, and that is exactly why it is not kept there: the
 * references pin reflection metadata into the dylib, measured at **+151,952 bytes** on the debug library
 * (2,377,968 → 2,529,920; both numbers are in `logs/spike6-ktprobe-reflection.log`, the baseline was
 * re-confirmed byte-identical after reverting). A `KotlinNativeBinariesDsl` overload that binds an executable
 * to a *separate* compilation does not exist in KMP 2.4.21 (`executable(compilation, name)` fails
 * configuration with "actual type is 'KotlinNativeCompilation', but 'String' was expected"), so the harness
 * stays manual.
 *
 * FIRST RESULT, before this file ever ran: `KClass.members/functions/properties/constructors/supertypes/
 * declaredMembers`, `KCallable.call`, `KFunction.parameters/kind/visibility`, `KClass.annotations` and
 * `KClass.cast` are **unresolved references** in the native stdlib — the reflective *enumeration* API is not
 * compiled in for K/N at all (`kotlin.reflect.full` and the `kotlin-reflect` artifact are JVM-only). That is
 * re-runnable as its own measurement: the deliberately non-compiling sibling
 * `KotlinReflectionProbeEnumerating.kt` in this directory produces the 46 lines kept in
 * `logs/spike6-ktprobe-compile-errors.log`, and it rules out "walk the class and build the table at runtime".
 * What the cases below measure is the *non-enumerating* half: whether a callable reference written once per
 * declaration carries enough metadata (name, return type) and is invocable through a value — which decides
 * whether a build-time generator can emit a table whose names cannot drift from the methods they call.
 * Results: `logs/spike6-ktprobe-reflection.log`.
 */

@Target(AnnotationTarget.CLASS, AnnotationTarget.PROPERTY)
@Retention(AnnotationRetention.RUNTIME)
internal annotation class Export

@Export
internal class ProbePlayer {
    var speed: Float = 1.0f
    var lives: Int = 3
    var readyTag: String = "none"
    var bumps: Long = 0L

    fun _ready() {
        readyTag = "probe-ready"
    }

    fun bump(amount: Int): String {
        bumps += amount
        return "bumps=$bumps"
    }

    fun state(): String = "speed=$speed lives=$lives bumps=$bumps"

    fun withDefault(a: Int, b: Int = 2): Int = a + b
}

private fun line(label: String, block: () -> Any?) {
    val result = runCatching(block)
    if (result.isSuccess) {
        println("KT_PROBE $label = ${result.getOrNull()}")
    } else {
        val error = result.exceptionOrNull()!!
        println("KT_PROBE $label THROW ${error::class.simpleName}: ${error.message?.take(90)}")
    }
}

@Suppress("unused")
fun probeMain() {
    println("KT_PROBE_BEGIN")
    val instance = ProbePlayer()

    // ---- 1. identity -----------------------------------------------------------------------
    line("simpleName") { ProbePlayer::class.simpleName }
    line("qualifiedName") { ProbePlayer::class.qualifiedName }
    line("classToString") { ProbePlayer::class.toString() }
    line("isInstance") { ProbePlayer::class.isInstance(instance) }
    line("instanceClass") { instance::class.simpleName }
    line("cast_is_unavailable") {
        // `KClass.cast` does not resolve on K/N either; the engine-facing route uses `unsafeCast`/`as`, so
        // the only measured reflection here is `isInstance` above.
        "KClass.cast unavailable"
    }

    // ---- 2. enumeration (expected unavailable; kept so the absence is measured, not assumed) --
    // `ProbePlayer::class.members` does not compile on K/N, so this block is the compile-time evidence.

    // ---- 3. callable references: metadata available without a parser ------------------------
    line("ref_name_bump") { ProbePlayer::bump.name }
    line("ref_name_ready") { ProbePlayer::_ready.name }
    line("ref_name_state") { ProbePlayer::state.name }
    line("ref_returnType_bump") { ProbePlayer::bump.returnType.toString() }
    line("ref_returnType_ready") { ProbePlayer::_ready.returnType.toString() }
    line("ref_returnType_speed") { ProbePlayer::speed.returnType.toString() }
    line("ref_propertyName") { ProbePlayer::speed.name }

    // ---- 4. invocation through the reference value ------------------------------------------
    line("invoke_paren") { (ProbePlayer::bump)(instance, 5) }
    line("invoke_stored") {
        val reference = ProbePlayer::state
        reference(instance)
    }
    line("invoke_default_args") { (ProbePlayer::withDefault)(instance, 1, 40) }
    line("name_keyed_dispatch") {
        // The shape the binding would need: engine hands us a name, we hand back a value. The map is what a
        // generator would emit — the names come from the references, not from typed string literals.
        val table: Map<String, (ProbePlayer, Any?) -> Any?> =
            mapOf("bump" to { self, arg -> (ProbePlayer::bump)(self, arg as Int) })
        val hit = table["bump"] ?: error("miss")
        hit(instance, 11)?.toString()
    }
    line("generic_table_miss") {
        val table: Map<String, (ProbePlayer) -> Any?> = mapOf("state" to { self -> self.state() })
        table["nope"] == null
    }

    // ---- 5. properties ------------------------------------------------------------------------
    line("prop_bound_get") { ProbePlayer::speed.get(instance) }
    line("prop_bound_set") {
        ProbePlayer::lives.set(instance, 9)
        ProbePlayer::lives.get(instance)
    }
    line("prop_via_cast") {
        val property = ProbePlayer::speed
        property.set(instance, 8.5f)
        "${property.get(instance)} / ${property.name}"
    }
    line("prop_as_interface") {
        @Suppress("UNCHECKED_CAST")
        val property = ProbePlayer::bump as KProperty1<ProbePlayer, *>
        "${property.name}:${property.returnType}"
    }
    line("prop_mutable_interface") {
        @Suppress("UNCHECKED_CAST")
        val property = ProbePlayer::lives as KMutableProperty1<ProbePlayer, Int>
        property.set(instance, 4)
        property.get(instance)
    }

    // ---- 6. annotations (the runtime retention question) --------------------------------------
    line("annotation_absence_is_compile_time") {
        // `KClass.annotations` does not resolve on K/N, so `@Export` cannot be read at runtime; the
        // generator has to see the source text instead. Recorded here as a value, not a probe.
        "KClass.annotations unavailable"
    }

    // ---- 7. instantiation ---------------------------------------------------------------------
    line("constructor_ref") {
        // `createInstance` is kotlin-reflect (JVM) only; the native route is an explicit `::Player` callable
        // reference, which is exactly what a generator can emit per script class.
        val factory = ::ProbePlayer
        factory().state()
    }

    // ---- 8. state actually moved, so the invocations are not silent no-ops --------------------
    line("final_state") { instance.state() }
    println("KT_PROBE_END")
    probeHierarchyMain()
}

/** Does a subclass reference see the base's members — i.e. can a script class inherit table entries? */
internal open class ProbeBase {
    open fun _ready() {}

    open fun process(delta: Double): Double = delta
}

internal class ProbeDerived : ProbeBase() {
    override fun _ready() {}

    fun onlyHere(): String = "only"
}

@Suppress("unused")
fun probeHierarchyMain() {
    println("KT_HIER_BEGIN")
    line("derived_ref_from_base") {
        // A base-declared reference used with a derived receiver: the `_ready` the engine calls by name.
        val reference = ProbeBase::_ready
        val derived: ProbeBase = ProbeDerived()
        reference(derived)
        "called ${reference.name} on ${derived::class.simpleName}"
    }
    line("derived_base_process") { (ProbeBase::process)(ProbeDerived(), 1.5) }
    line("derived_own") {
        val derived = ProbeDerived()
        val reference = derived::onlyHere
        reference()
    }
    line("derived_simpleName") { ProbeDerived()::class.simpleName }
    println("KT_HIER_END")
}
