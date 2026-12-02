private class LexicalItem
private fun LexicalItem.ambiguousBranch(value: Comparable<*>): Int = 1
private fun LexicalItem.ambiguousBranch(value: Number): Int = 2
private fun select(item: Any): Int = when (item) {
    is LexicalItem -> item.ambiguousBranch(3)
    else -> 0
}
