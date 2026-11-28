package test.project

import godot.api.Label
import godot.api.TextServer
import godot.scripting.Vector3i

class KotlinLabelBidiParser : Label() {
    private var calls = 0L
    private var received = ""
    private var invalidMode = 0

    fun _structured_text_parser(args: Any?, text: String): List<Vector3i> {
        calls++
        val reorder = (args as? List<*>)?.singleOrNull() == 1L
        received = "$text:$reorder"
        val leftToRight = TextServer.Direction.LTR.value.toInt()
        val rightToLeft = TextServer.Direction.RTL.value.toInt()
        val end = text.count { !it.isLowSurrogate() }
        if (reorder && text == "abc 😀 אבג\u200B") {
            return when (invalidMode) {
                1 -> listOf(Vector3i(1, end, rightToLeft))
                2 -> listOf(Vector3i(0, end, rightToLeft), Vector3i(end - 1, end, rightToLeft))
                3 -> listOf(Vector3i(0, end + 1, rightToLeft))
                4 -> listOf(Vector3i(0, end, 4))
                5 -> listOf(Vector3i(0, end - 1, rightToLeft))
                6 -> listOf(Vector3i(0, 2, rightToLeft), Vector3i(3, end, rightToLeft))
                7 -> emptyList()
                else -> listOf(Vector3i(0, end, rightToLeft))
            }
        }
        return if (reorder && text == "ABC DEF\u200B") {
            listOf(Vector3i(4, end, leftToRight), Vector3i(0, 4, leftToRight))
        } else if (end == 0) {
            emptyList()
        } else {
            listOf(Vector3i(0, end, leftToRight))
        }
    }

    fun kotlin_set_bidi_invalid(value: Int) {
        invalidMode = value
    }

    fun kotlin_state(): String = "script=KotlinLabelBidiParser"

    fun kotlin_calls(): Long = calls

    fun kotlin_received(): String = received
}
