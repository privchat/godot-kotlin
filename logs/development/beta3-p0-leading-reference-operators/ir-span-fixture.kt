class ReferenceTarget(val count: Long) {
    fun eval(): Long = count
}
fun make() = ReferenceTarget(1L)
fun shapes() {
    val unbound = (ReferenceTarget
        ::count)
    val method = (ReferenceTarget
        ::eval)
    val statik = (String
        ::class)
    val bound = (((make()))
        ::eval)
    val dynamic = ((make())
        ::class)
    val closure = ((make())
        ::
        count)
    val pre = (
        ::make
    )
    println(listOf(unbound, method, statik, bound, dynamic, closure, pre))
}
