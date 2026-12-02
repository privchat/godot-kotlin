private fun exact(item: Any, enabled: Boolean): Int = when (val selected: Any = item) {
    is String if enabled -> selected.length
    !is Number -> 0
    else -> selected.toInt()
}
