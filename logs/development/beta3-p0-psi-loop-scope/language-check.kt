private class LoopRange
private class Iter {
    operator fun hasNext(): Boolean = false
    operator fun next(): String = ""
}
private operator fun LoopRange.iterator(): Iter = Iter()
private fun typed(source: LoopRange): String {
    for (item: String in source) return item
    return ""
}
private fun trailing(): Unit {
    do {
        val cycle: String = "fixture"
    } while (cycle == "")
}
