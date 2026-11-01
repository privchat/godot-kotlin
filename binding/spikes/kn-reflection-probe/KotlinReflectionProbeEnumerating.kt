// Spike 6, the negative half: this file is **expected not to compile**, and that is the measurement.
//
// It is the second of two harnesses in this directory. `KotlinReflectionProbe.kt` is the compilable one and
// records what Kotlin/Native reflection *can* do; this one asks only whether the binding could enumerate a
// compiled class at runtime — `KClass.members`, `functions`, `properties`, `declaredMembers`, `constructors`,
// `supertypes`, `annotations`, `cast`, `KCallable.call`, `KFunction.parameters/kind/visibility` — i.e. the
// `kotlin.reflect.full` surface a table generator would need if the table were built by walking the class
// instead of by generating it at build time.
//
// The answer is no: every one of those is an unresolved reference in the native stdlib (`kotlin.reflect.full`
// and the `kotlin-reflect` artifact are JVM-only). The whole point of keeping this file is that the finding is
// re-runnable rather than a claim in a doc; the output is `logs/spike6-ktprobe-compile-errors.log`.
//
// HOW TO REPRODUCE (never leave this file inside a source set — it blocks every other compilation):
//   cp binding/spikes/kn-reflection-probe/KotlinReflectionProbeEnumerating.kt \
//      binding/src/nativeMain/kotlin/godot/binding/
//   export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer \
//          JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
//   (cd binding && ./gradlew compileKotlinMacosArm64 2>&1 | tee /tmp/spike6-errors.txt)
//   rm binding/src/nativeMain/kotlin/godot/binding/KotlinReflectionProbeEnumerating.kt
//
// Every `line(...)` call below is the evidence line; the labels name the API whose absence is being probed.

package godot.binding.probe

import kotlin.reflect.KClass
import kotlin.reflect.KFunction2
import kotlin.reflect.full.declaredMembers
import kotlin.reflect.full.functions
import kotlin.reflect.full.members
import kotlin.reflect.full.properties
import kotlin.reflect.full.supertypes

class EnumProbe {
    var speed: Float = 1.0f
    var lives: Int = 3

    fun _ready() {}

    fun bump(amount: Int): String = "bumps=$amount"

    fun withDefault(a: Int, b: Int = 2): Int = a + b
}

@Suppress("unused")
fun enumeratingProbeMain() {
    val klass: KClass<EnumProbe> = EnumProbe::class
    val instance = EnumProbe()

    // --- KClass enumeration surface -------------------------------------------------------------
    klass.supertypes.forEach { it.toString() }
    klass.members.forEach { it.name }
    klass.functions.filter { it.name == "bump" }.forEach { it.returnType }
    klass.properties.filter { it.name == "speed" }.forEach { it.returnType }
    klass.constructors.forEach { it.parameters.forEach { p -> p.name } }
    klass.declaredMembers.forEach { it.name }
    klass.annotations.filter { it.annotationClass.simpleName == "Export" }.forEach { it.toString() }
    klass.cast(instance)

    // --- KCallable / KFunction invocation surface -----------------------------------------------
    val bumpRef: KFunction2<EnumProbe, Int, String> = EnumProbe::bump
    bumpRef.parameters.forEach { p -> "${p.name} ${p.type} ${p.isOptional}" }
    bumpRef.kind.toString()
    bumpRef.visibility.toString()
    bumpRef.call(instance, 5)
    EnumProbe::bump.call(instance, 5)
    val anyFn = klass.functions.firstOrNull { it.name == "bump" }
    anyFn?.call(instance, 5)
    anyFn?.parameters?.size

    // --- KProperty enumeration + default-argument reflection ------------------------------------
    klass.properties.filter { p -> p.name.startsWith("sp") }.forEach { it.name }
    klass.members.filter { it.length > 1 }.forEach { it.name }

    // --- kotlin.version is not a native property -------------------------------------------------
    val v = kotlin.version
    println(v)
}
