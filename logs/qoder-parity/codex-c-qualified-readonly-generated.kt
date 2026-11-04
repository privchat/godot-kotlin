package review
import godot.scripting.*
fun <T> rawFactory(): MutableList<T> = mutableListOf<T>()
fun <T> appendRaw(xs: List<T>, value: T) { (xs as MutableList<T>).add(value) }
object Fake { fun listOf(): List<RefCounted> = rawFactory<RefCounted>() }
class ReviewStore : Node2D() {
    @Export var pack: List<RefCounted> = listOf(); get() = godot.binding.ExportedRefs.settle(this, "pack", field); set(value) { val leases = godot.binding.ExportedRefs.take(this, "pack", value) ?: return; godot.binding.ExportedRefs.reattach(this, "pack", field, value); field = value; godot.binding.ExportedRefs.install(this, "pack", leases) }
    fun kotlin_state(): String = "ok"
    fun run(): Boolean {
        pack = Fake.listOf()
        val fresh = Godot.instantiateRef("Gradient", this)
        appendRaw(pack, fresh)
        fresh.release()
        return fresh.isAlive
    }
}
