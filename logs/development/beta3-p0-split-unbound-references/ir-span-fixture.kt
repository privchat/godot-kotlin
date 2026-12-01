private fun debugReferenceTop(value: Long): Long = value * 2L

private class DebugReferenceSample(val amount: Long) {
    fun add(delta: Long): Long = amount + delta
}

internal fun demo(): String {
    val top = ::
        /* split top-level function name */ debugReferenceTop
    val method = DebugReferenceSample::
        /* split unbound method name */ add
    val property = DebugReferenceSample::
        /* split unbound property name */ amount
    val factory = ::
        /* split constructor reference name */ DebugReferenceSample
    val klass = kotlin.String::
        /* split unbound class name */ class
    val bound = factory(8L)::
        /* split bound method control */ add
    return "${top(3L)}:${method(factory(4L), 2L)}:${property(factory(5L))}:${klass == String::class}:${bound(2L)}"
}
