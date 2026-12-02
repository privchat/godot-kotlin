fun rawLineTemplate(text: (String) -> String): String {
    val joined = """
        |first=${text("a")}
        |second=${(/* trivia */ text("b"))}
        |branch=${(if (text("c") == "yes") text("d") else text("n"))}
    """.trimMargin()
    val compact = "same:${text("e")}"
    return joined + compact
}
