private fun operand(tag: String): Any = tag

fun closing(): String {
    val safe = ((
        operand("s")
    )) as? String
    val positive = ((
        operand("i")
    )) is String
    val negative = ((
        operand("n")
    )) !is String
    val hard = ((
        operand("h")
    )) as String
    val ordinary = operand("o") is String
    return "$safe:$positive:$negative:$hard:$ordinary"
}
