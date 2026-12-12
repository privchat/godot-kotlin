package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.Vector3i

class KotlinStructuredTextServer : TextServerExtension() {
    private var calls = 0L

    fun _parse_structured_text(parser: TextServer.StructuredTextParser, args: Any?, text: String): List<Vector3i> {
        calls++
        if (parser != TextServer.StructuredTextParser.CUSTOM || text != "A😀אב") return emptyList()
        val rtl = TextServer.Direction.RTL.value.toInt()
        val ltr = TextServer.Direction.LTR.value.toInt()
        return when ((args as? List<*>)?.singleOrNull()) {
            7L -> listOf(Vector3i(2, 4, rtl), Vector3i(0, 2, ltr))
            8L -> listOf(Vector3i(1, 4, rtl))
            else -> emptyList()
        }
    }

    fun authored_calls(): Long = calls

    fun through_public(): List<Vector3i> =
        parseStructuredText(TextServer.StructuredTextParser.CUSTOM, listOf(7L), "A😀אב")
}
