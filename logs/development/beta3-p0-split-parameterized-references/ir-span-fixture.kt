private class DebugParameterizedReference<T>(private val payload: T) {
    fun read(): T = payload
}

fun parameterized(): Long {
    val nested = List<List<String?>>::
        /* split parameterized method name */ isEmpty
    val projected = List<*>::
        /* split projected property name */ size
    val callback = DebugParameterizedReference<(Long) -> Long>::
        /* split functional type argument name */ read
    val control = List<String>::size
    return (if (nested(emptyList())) 2 else 0) + projected(listOf(1L, 2L)) +
        callback(DebugParameterizedReference { it + 1L })(5L) + control(listOf("x"))
}
