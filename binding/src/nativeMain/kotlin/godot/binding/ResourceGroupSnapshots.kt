package godot.binding

import godot.scripting.GodotScript
import godot.scripting.RefCounted

/** Both levels are read-only snapshots; property ownership follows each resource occurrence. */
private class ResourceGroupSnapshot<K, V>(source: Map<K, V>) : AbstractMap<K, V>() {
    private val backing = LinkedHashMap(source)

    private class Entry<K, V>(override val key: K, override val value: V) : Map.Entry<K, V> {
        override fun equals(other: Any?): Boolean = other is Map.Entry<*, *> && key == other.key && value == other.value
        override fun hashCode(): Int = (key?.hashCode() ?: 0) xor (value?.hashCode() ?: 0)
        override fun toString(): String = "$key=$value"
    }

    override val entries: Set<Map.Entry<K, V>> = object : AbstractSet<Map.Entry<K, V>>() {
        override val size: Int get() = backing.size

        override fun iterator(): Iterator<Map.Entry<K, V>> {
            val source = backing.entries.iterator()
            return object : Iterator<Map.Entry<K, V>> {
                override fun hasNext(): Boolean = source.hasNext()
                override fun next(): Map.Entry<K, V> = source.next().let { Entry(it.key, it.value) }
            }
        }
    }

    override fun containsKey(key: K): Boolean = backing.containsKey(key)
    override fun get(key: K): V? = backing[key]
}

internal fun <K, L> resourceGroupIds(groups: Map<K, Map<L, RefCounted?>>): Map<K, Map<L, Long>> =
    groups.mapValues { (_, row) -> row.mapValues { (_, reference) -> reference?.instanceId ?: 0L } }

internal fun <K, L, T : RefCounted> requiredResourceGroups(
    entries: Map<K, Map<L, Long>>, wrap: (Long) -> T,
): Map<K, Map<L, T>>? =
    ResourceGroupSnapshot(entries.mapValues { (_, row) ->
        ResourceGroupSnapshot(row.mapValues { (_, id) -> if (id == 0L) return null else wrap(id) })
    })

internal fun <K, L, T : RefCounted> nullableResourceGroups(
    entries: Map<K, Map<L, Long>>, wrap: (Long) -> T,
): Map<K, Map<L, T?>> =
    ResourceGroupSnapshot(entries.mapValues { (_, row) ->
        ResourceGroupSnapshot(row.mapValues { (_, id) -> if (id == 0L) null else wrap(id) })
    })

internal class PreparedResourceGroups<K, L, T>(
    val groups: Map<K, Map<L, T>>, val tickets: List<Long>,
)

internal fun <K : Any, L : Any, T : RefCounted?> prepareResourceGroups(
    owner: GodotScript, groups: Map<K, Map<L, T>>, shape: ResourceGroupShape<K, L>,
): PreparedResourceGroups<K, L, T>? {
    if (!shape.bounded(groups)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val snapshot = if (groups is ResourceGroupSnapshot && groups.values.all { it is ResourceGroupSnapshot }) groups
        else ResourceGroupSnapshot(groups.mapValues { (_, row) -> ResourceGroupSnapshot(row) })
    val ids = ArrayList<Long>()
    for (row in snapshot.values) {
        for (reference in row.values) {
            if (reference == null && shape.nullable) continue
            val id = reference?.instanceId ?: 0L
            if (id == 0L) {
                KotlinScriptType.count("container_fail")
                return null
            }
            ids.add(id)
        }
    }
    val tickets = ExportedRefs.takeResourceGroups(owner, shape.className, ids) ?: return null
    return PreparedResourceGroups(snapshot, tickets)
}
