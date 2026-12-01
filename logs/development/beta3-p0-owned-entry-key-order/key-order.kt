fun main() {
    for (mode in 22..28) {
        val map = linkedMapOf("a" to 1L, "b" to 1L, "c" to 2L)
        if (mode == 25) map.clear()
        var keyReads = 0
        var valueReads = 0
        var property = map
        val entry = object : MutableMap.MutableEntry<String, Long> {
            override val key: String get() {
                keyReads++
                return when (mode) {
                    22 -> if (keyReads == 1) "b" else "c"
                    23 -> "c"
                    24 -> if (keyReads == 1) "missing" else "b"
                    25 -> "a"
                    26 -> { map["d"] = 2L; "b" }
                    27 -> { map.remove("a"); "b" }
                    28 -> { property = linkedMapOf("a" to 1L); "b" }
                    else -> error("unexpected mode")
                }
            }
            override val value: Long get() {
                valueReads++
                check(mode != 24 && mode != 25)
                return if (mode == 23) 2L else 1L
            }
            override fun setValue(newValue: Long): Long = error("unused")
        }
        val removed = map.entries.remove(entry)
        check(keyReads == 1 && valueReads == if (mode == 24 || mode == 25) 0 else 1)
        check(removed == (mode != 24 && mode != 25))
        val keys = map.keys.joinToString("")
        check(keys == when (mode) {
            23 -> "ab"
            24 -> "abc"
            25 -> ""
            26 -> "acd"
            27 -> "c"
            else -> "ac"
        })
        check(mode != 28 || property.keys.toList() == listOf("a"))
        println("NATIVE_ENTRY_KEY_ORDER mode=$mode key_reads=$keyReads value_reads=$valueReads removed=$removed keys=$keys")
    }
}
