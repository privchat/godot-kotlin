class Fixture {
    private var value = 2L
        set(incoming) {
            field =
                call(incoming)
            field = // owner line
                if (incoming > 0L) call(field) else incoming
            field =
                try { call(field + 1L) } finally { call(0L) }
            field +=
                call(3L)
            field = 0L
        }
    private fun call(v: Long): Long = v + 1L
}
