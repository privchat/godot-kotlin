package test.project

import godot.api.Label
import godot.api.TextServer
import godot.scripting.Vector3i

class KotlinLabelBidiParser : Label() {
    private var calls = 0L
    private var received = ""

    fun _structured_text_parser(args: Any?, text: String): List<Vector3i> {
        calls++
        val reorder = (args as? List<*>)?.singleOrNull() == 1L
        received = "$text:$reorder"
        val leftToRight = TextServer.Direction.LTR.value.toInt()
        return if (reorder && text == "ABC DEF\u200B") {
            listOf(Vector3i(4, text.length, leftToRight), Vector3i(0, 4, leftToRight))
        } else {
            listOf(Vector3i(0, text.length, leftToRight))
        }
    }

    fun kotlin_state(): String = "script=KotlinLabelBidiParser"

    fun kotlin_calls(): Long = calls

    fun kotlin_received(): String = received
}
