package godot.scripting

/**
 * Snapshot returned by a custom `TextServerExtension._font_get_size_cache_info(font)`.
 *
 * Sizes and counters are nonnegative. A viewport oversampling factor, when present, must
 * be positive and finite. The binding returns an empty typed array for an invalid snapshot
 * or for more than 256 entries. Multiple caches may report the same integer pixel size.
 */
class FontSizeCacheInfo(entries: List<Entry>) {
    val entries: List<Entry> = entries.toList()

    data class Entry(
        val sizePx: Vector2i,
        val glyphs: Long,
        val textures: Long,
        val texturesSize: Long,
        val viewportOversampling: Double? = null,
    )
}
