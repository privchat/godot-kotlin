fun shortTemplate(first: String, second: Long, suffix: String): String {
    val joined = """
        |short-first=$first
        |short-second=$second:${suffix}
    """.trimMargin()
    return "$joined:same:$suffix"
}
