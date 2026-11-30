package godot.scripting

/** OpenType feature overrides keyed by integer tags or textual feature names. */
class FontFeatureOverrides(tags: Map<Long, Long> = emptyMap(), names: Map<String, Long> = emptyMap()) {
    val tags: Map<Long, Long> = tags.toMap()
    val names: Map<String, Long> = names.toMap()
}
