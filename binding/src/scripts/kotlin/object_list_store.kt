// Container-of-objects driver for scene/object_list_probe.gd (A3 #44 — the six object element spellings).
//
// Every case crosses through a signature the generator turned into a table entry (`List<Node>`, `List<Node2D>`,
// `List<RefCounted>` and the same three as `Map<String, …>` values), so the acceptance measures the generated
// readers and writers plus the element walk, not a binding-internal helper. What the methods below exist to make
// reachable, in the order the driver asks:
//  * **identity** — an element's wrapper names the object GDScript put in the array, in the array's own order;
//  * **snapshot** — the walk happens at call time, so a `clear()` or `append()` afterwards cannot move what the
//    script already recorded (the same rule the scalar containers measure);
//  * **all-or-nothing** — one wrong-class element, one scalar among nodes, one non-text map key refuses the whole
//    container, and `calls` proves the method body never ran;
//  * **the dead element** — an array that still holds a freed node is refused (`obj_gone`), not dereferenced: the
//    pointer inside that Variant outlived its object, which is the whole reason this boundary reads ids;
//  * **the handover** — a returned `List<RefCounted>` gives the engine's array exactly one reference per element,
//    so GDScript can read the count, drop the array, and see it back where it started.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted

class ObjectListStore : GodotScript() {
    @Export var label: String = "objliststore"

    var calls = 0L
    var lastSize = -1L
    var lastIds = ""
    var lastNames = ""
    var refInside = ""
    var keptA: Node2D? = null
    var keptB: Node2D? = null
    var keptC: Node? = null
    var owned = mutableListOf<RefCounted>()

    // --- the three list spellings, read ---------------------------------------------------------

    /** A `List<Node>` argument: every element's instance id, in the array's own order. */
    fun kotlin_ids(items: List<Node>): String {
        calls = calls + 1L
        lastSize = items.size.toLong()
        var ids = ""
        for (item in items) {
            if (!ids.isEmpty()) {
                ids = ids + ","
            }
            ids = ids + item.instanceId
        }
        lastIds = ids
        return "size=" + items.size + " ids=" + ids
    }

    /** A `List<Node2D>` argument, read by *name* — an answer only a real Node2D can give. */
    fun kotlin_names(items: List<Node2D>): String {
        calls = calls + 1L
        lastSize = items.size.toLong()
        var names = ""
        for (item in items) {
            if (!names.isEmpty()) {
                names = names + ","
            }
            names = names + item.name
        }
        lastNames = names
        return "size=" + items.size + " names=" + names
    }

    /**
     * A `List<RefCounted>` argument: class and engine reference count per element, read while the caller's array
     * is alive. The wrappers borrow, so this line is the count *before* any Kotlin reference — the number that
     * says the walk took none.
     */
    fun kotlin_refs(items: List<RefCounted>): String {
        calls = calls + 1L
        lastSize = items.size.toLong()
        var text = ""
        for (item in items) {
            if (!text.isEmpty()) {
                text = text + ","
            }
            text = text + item.className + ":" + item.referenceCount
        }
        refInside = text
        return "size=" + items.size + " refs=" + text
    }

    // --- the three map spellings, read ----------------------------------------------------------

    /** A `Map<String, Node>` argument. Keys come out sorted because the engine's own dictionary order is its own. */
    fun kotlin_node_map(values: Map<String, Node>): String {
        calls = calls + 1L
        lastSize = values.size.toLong()
        val keys = ArrayList<String>(values.size)
        for (entry in values) {
            keys.add(entry.key)
        }
        keys.sort()
        var names = ""
        var ids = ""
        for (key in keys) {
            val node = values[key]
            if (node != null) {
                if (!names.isEmpty()) {
                    names = names + ","
                    ids = ids + ","
                }
                names = names + key
                ids = ids + node.instanceId
            }
        }
        return "size=" + values.size + " keys=" + names + " ids=" + ids
    }

    /** A `Map<String, Node2D>` argument, read by name and by tree path. */
    fun kotlin_node2d_map(values: Map<String, Node2D>): String {
        calls = calls + 1L
        lastSize = values.size.toLong()
        val keys = ArrayList<String>(values.size)
        for (entry in values) {
            keys.add(entry.key)
        }
        keys.sort()
        var names = ""
        var paths = ""
        for (key in keys) {
            val node = values[key]
            if (node != null) {
                if (!names.isEmpty()) {
                    names = names + ","
                    paths = paths + ","
                }
                names = names + key + "=" + node.name
                paths = paths + node.path
            }
        }
        return "size=" + values.size + " keys=" + names + " paths=" + paths
    }

    /** A `Map<String, RefCounted>` argument. */
    fun kotlin_ref_map(values: Map<String, RefCounted>): String {
        calls = calls + 1L
        lastSize = values.size.toLong()
        val keys = ArrayList<String>(values.size)
        for (entry in values) {
            keys.add(entry.key)
        }
        keys.sort()
        var text = ""
        for (key in keys) {
            val resource = values[key]
            if (resource != null) {
                if (!text.isEmpty()) {
                    text = text + ","
                }
                text = text + key + ":" + resource.className + ":" + resource.referenceCount
            }
        }
        return "size=" + values.size + " values=" + text
    }

    // --- keeping objects on the Kotlin side ------------------------------------------------------

    /** Remembers a borrowed `Node2D` wrapper so a later call can hand the same two objects back. */
    fun kotlin_keep(node: Node2D, slot: Long): String {
        if (slot == 1L) {
            keptA = node
        } else {
            keptB = node
        }
        return "kept=" + node.instanceId + " alive=" + node.isAlive
    }

    /** Remembers a borrowed `Node` wrapper that GDScript is about to free — the dead-element return case. */
    fun kotlin_keep_gone(node: Node): String {
        keptC = node
        return "kept=" + node.instanceId
    }

    /** Takes an owned reference on a fresh `RefCounted` and keeps it in the list the return cases read. */
    fun kotlin_own(class_name: String): String {
        val created = Godot.instantiateRef(class_name, this)
        owned.add(created)
        return "class=" + created.className + " id=" + created.instanceId + " count=" + created.referenceCount
    }

    /** The engine's count for each owned object, read from inside Kotlin — what a returned array left behind. */
    fun kotlin_ref_counts(): String {
        var text = ""
        for (item in owned) {
            if (!text.isEmpty()) {
                text = text + ","
            }
            text = text + item.className + ":" + item.referenceCount + ":" + item.isAlive
        }
        return "count=" + owned.size + " refs=" + text
    }

    /** Gives every owned reference back, so the exit ledger can close. */
    fun kotlin_release_owned(): String {
        var released = 0L
        for (item in owned) {
            if (item.release()) {
                released = released + 1L
            }
        }
        owned.clear()
        return "released=" + released + " left=" + owned.size
    }

    // --- the three list spellings, written -------------------------------------------------------

    /** A `List<Node>` return value: the two kept nodes, in order. */
    fun kotlin_nodes(): List<Node> {
        val a = keptA ?: return listOf()
        val b = keptB ?: return listOf()
        calls = calls + 1L
        return listOf(a, b)
    }

    /** A `List<Node2D>` return value. */
    fun kotlin_pair(): List<Node2D> {
        val a = keptA ?: return listOf()
        val b = keptB ?: return listOf()
        calls = calls + 1L
        return listOf(a, b)
    }

    /**
     * A `List<RefCounted>` return value — the handover this task exists to define. Each element is written through
     * `Variant(Object *)`, which `init_ref()`s, so the array GDScript receives owns one reference per element and
     * the wrapper in [owned] keeps the other.
     */
    fun kotlin_refs_out(): List<RefCounted> {
        calls = calls + 1L
        return owned.toList()
    }

    // --- the three map spellings, written --------------------------------------------------------

    /** A `Map<String, Node>` return value. */
    fun kotlin_map_nodes(): Map<String, Node> {
        val a = keptA ?: return mapOf()
        val b = keptB ?: return mapOf()
        calls = calls + 1L
        return mapOf("a" to a, "b" to b)
    }

    /** A `Map<String, Node2D>` return value. */
    fun kotlin_map_node2d(): Map<String, Node2D> {
        val a = keptA ?: return mapOf()
        val b = keptB ?: return mapOf()
        calls = calls + 1L
        return mapOf("a" to a, "b" to b)
    }

    /** A `Map<String, RefCounted>` return value — same one-reference-per-value handover as [kotlin_refs_out]. */
    fun kotlin_map_refs(): Map<String, RefCounted> {
        calls = calls + 1L
        val out = mutableMapOf<String, RefCounted>()
        for (index in 0 until owned.size) {
            out["k" + index] = owned[index]
        }
        return out
    }

    /**
     * A `List<Node>` whose only element is the node GDScript already freed.
     *
     * The write cannot produce that element — 4.8 keeps no list of the Variants pointing at a dead object, so the
     * pointer in its Variant outlived it — and half an array is not a value, so the whole answer is refused and
     * GDScript reads null. This method exists to be called once, and to be refused once.
     */
    fun kotlin_gone(): List<Node> {
        val c = keptC ?: return listOf()
        calls = calls + 1L
        return listOf(c)
    }

    fun kotlin_state(): String {
        // `script=` is the field phase1l L-c reads to prove the path→class registry, so every deployed
        // `.kt` has to carry it, not only the game scripts.
        return "id=$instanceId script=$scriptName label=$label calls=$calls last_size=$lastSize last_ids=$lastIds"
    }
}
