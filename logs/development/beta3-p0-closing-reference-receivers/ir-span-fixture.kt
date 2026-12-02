class ReferenceTarget(val count: Long) {
    fun eval(value: Long): Long = count + value
}
fun make(mark: String) = ReferenceTarget(mark.length.toLong())
fun shapes() {
    val method = make(
        "m"
    )::eval
    val property = (make(
        "p"
    ))::count
    val dynamic = make(
        "c"
    )::class
    val control = make("s")::count
    println(listOf(method, property, dynamic, control))
}
