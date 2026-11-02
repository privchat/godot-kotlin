package defect_probe

import godot.scripting.Godot
import godot.scripting.Callable
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.binding.asDefectProbeStore

class DefectProbeStore : Node2D() {
    var owned: RefCounted? = null
    var escaped: RefCounted? = null
    var oldOwner: GodotScript? = null

    fun kotlin_state(): String = "script=DefectProbeStore"

    fun hold(target: RefCounted): Long {
        owned = target.retainFor(this)
        return target.referenceCount
    }

    fun capture(other: Node) {
        val source = other.asDefectProbeStore()!!
        escaped = source.owned
        oldOwner = source
    }

    fun release_escaped(): Boolean {
        return escaped!!.release()
    }

    fun escaped_owns(): Boolean {
        return escaped!!.ownsReference
    }

    fun release_owned(): Boolean {
        return owned!!.release()
    }

    fun try_retain_stale(target: RefCounted): String {
        return try {
            val unexpected = target.retainFor(oldOwner!!)
            unexpected.release()
            "UNEXPECTED"
        } catch (failure: IllegalStateException) {
            "ERROR: " + failure.message
        }
    }

    fun try_create_stale(): String {
        return try {
            val unexpected = Godot.instantiateRef("Resource", oldOwner!!)
            unexpected.release()
            "UNEXPECTED"
        } catch (failure: IllegalStateException) {
            "ERROR: " + failure.message
        }
    }

    fun try_callable_stale(): String {
        return try {
            val unexpected = Godot.makeCallable(oldOwner!!) { value ->
                value.toString()
            }
            unexpected.release()
            "UNEXPECTED"
        } catch (failure: IllegalStateException) {
            "ERROR: " + failure.message
        }
    }

    fun try_callable_retain_stale(callback: Callable): String {
        return try {
            val unexpected = callback.retainFor(oldOwner!!)
            unexpected.release()
            "UNEXPECTED"
        } catch (failure: IllegalStateException) {
            "ERROR: " + failure.message
        }
    }

    fun try_unbound(target: RefCounted): String {
        oldOwner = Node2D()
        return try_retain_stale(target)
    }

    fun try_wrong_factory(kind: Long): String {
        return try {
            if (kind == 0L) {
                Godot.instantiateRef("Node2D", this)
            } else if (kind == 1L) {
                Godot.instantiate("Resource")
            } else if (kind == 2L) {
                Godot.instantiate("RefCounted")
            } else {
                Godot.instantiateRef("Node", this)
            }
            "UNEXPECTED"
        } catch (failure: IllegalStateException) {
            "ERROR: " + failure.message
        }
    }
}
