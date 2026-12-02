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

private class ResourceRowSnapshot<V>(source: List<V>) : AbstractList<V>() {
    private val backing = ArrayList(source)
    override val size: Int get() = backing.size
    override fun get(index: Int): V = backing[index]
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
    val tickets = takeResourceLeaves(owner, shape.className, shape.nullable,
        snapshot.values.asSequence().flatMap { it.values.asSequence() }) ?: return null
    return PreparedResourceGroups(snapshot, tickets)
}

internal fun <K> resourceRowIds(rows: Map<K, List<RefCounted?>>): Map<K, List<Long>> =
    rows.mapValues { (_, row) -> row.map { reference -> reference?.instanceId ?: 0L } }

internal fun <K, T : RefCounted> requiredResourceRows(
    entries: Map<K, List<Long>>, wrap: (Long) -> T,
): Map<K, List<T>>? =
    ResourceGroupSnapshot(entries.mapValues { (_, row) ->
        ResourceRowSnapshot(row.map { id -> if (id == 0L) return null else wrap(id) })
    })

internal fun <K, T : RefCounted> nullableResourceRows(
    entries: Map<K, List<Long>>, wrap: (Long) -> T,
): Map<K, List<T?>> =
    ResourceGroupSnapshot(entries.mapValues { (_, row) ->
        ResourceRowSnapshot(row.map { id -> if (id == 0L) null else wrap(id) })
    })

internal class PreparedResourceRows<K, T>(val groups: Map<K, List<T>>, val tickets: List<Long>)

internal fun <K : Any, T : RefCounted?> prepareResourceRows(
    owner: GodotScript, rows: Map<K, List<T>>, shape: ResourceRowShape<K>,
): PreparedResourceRows<K, T>? {
    if (!shape.bounded(rows)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val snapshot = if (rows is ResourceGroupSnapshot && rows.values.all { it is ResourceRowSnapshot }) rows
        else ResourceGroupSnapshot(rows.mapValues { (_, row) -> ResourceRowSnapshot(row) })
    val tickets = takeResourceLeaves(owner, shape.className, shape.nullable,
        snapshot.values.asSequence().flatMap { it.asSequence() }) ?: return null
    return PreparedResourceRows(snapshot, tickets)
}

private fun takeResourceLeaves(
    owner: GodotScript, className: String, nullable: Boolean, leaves: Sequence<RefCounted?>,
): List<Long>? {
    val ids = ArrayList<Long>()
    for (reference in leaves) {
        if (reference == null && nullable) continue
        val id = reference?.instanceId ?: 0L
        if (id == 0L) {
            KotlinScriptType.count("container_fail")
            return null
        }
        ids.add(id)
    }
    return ExportedRefs.takeResourceGroups(owner, className, ids)
}
