package proof.loop
fun verify(range: LoopRange): Item {
    for (value in range) return value
    return Item()
}
