// RefCounted ownership driver for scene/refcount_probe.gd (M2-C: references, ownership and cycles).
// Every case runs through the public script API — Godot.instantiateRef, retainFor, release and the
// borrowed wrapper a `RefCounted` parameter hands over — so the acceptance measures what a game script
// can actually call, not a binding-internal helper.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.RefCounted

class RefStore : GodotScript() {
    @Export var label: String = "refstore"

    var owned: RefCounted? = null
    var borrowed: RefCounted? = null
    var edges = mutableListOf<RefCounted>()

    fun kotlin_create(): String {
        owned = Godot.instantiateRef("LabelSettings", this)
        val created = owned
        if (created == null) {
            return "created=null"
        }
        return "class=" + created.className + " count=" + created.referenceCount + " owns=" + created.ownsReference
    }

    fun kotlin_hold(target: RefCounted): String {
        val kept = target.retainFor(this)
        owned = kept
        return "count=" + kept.referenceCount + " owns=" + kept.ownsReference + " alive=" + kept.isAlive
    }

    fun kotlin_release(): String {
        val current = owned
        if (current == null) {
            return "released=none"
        }
        owned = null
        val died = current.release()
        return "released=true died=" + died + " alive=" + current.isAlive
    }

    fun kotlin_owned_state(): String {
        val current = owned
        if (current == null) {
            return "owned=none"
        }
        if (!current.isAlive) {
            return "owned=dead"
        }
        return "owned_alive=true count=" + current.referenceCount
    }

    fun kotlin_alive(id: Long): Boolean {
        return Godot.isAlive(id)
    }

    fun kotlin_borrow(target: RefCounted): String {
        borrowed = target
        return "count=" + target.referenceCount + " owns=" + target.ownsReference + " alive=" + target.isAlive
    }

    fun kotlin_borrow_state(): String {
        val witness = borrowed
        if (witness == null) {
            return "borrowed=none"
        }
        return "borrowed_alive=" + witness.isAlive
    }

    fun kotlin_link(target: RefCounted): Long {
        edges.add(target.retainFor(this))
        return edges.size.toLong()
    }

    fun kotlin_unlink(): String {
        var died = 0
        for (edge in edges) {
            if (edge.release()) {
                died++
            }
        }
        edges.clear()
        return "edges_released=" + died + " left=" + edges.size
    }

    fun kotlin_count(target: RefCounted): Long {
        return target.referenceCount
    }

    fun kotlin_class_name(target: RefCounted): String {
        return target.className
    }

    // Declared `Node`, so a reference counted resource handed to it has to be refused at the boundary.
    fun kotlin_take_node(value: Node): Long {
        return value.instanceId
    }

    fun kotlin_state(): String {
        val current = owned
        val witness = borrowed
        var ownedMark = 0
        if (current != null) {
            ownedMark = 1
        }
        var borrowMark = 0
        if (witness != null) {
            borrowMark = 1
        }
        // `script=` is the field phase1l L-c reads to prove the path→class registry, so every deployed
        // `.kt` has to carry it, not only the game scripts.
        return "id=$instanceId script=$scriptName label=$label owned=$ownedMark " +
            "borrowed=$borrowMark edges=${edges.size}"
    }
}
