package test.project

import godot.api.TextServer
import godot.scripting.FontFeatureOverrides
import godot.scripting.Node
import godot.scripting.RID

private const val LIGA = 0x6c696761L
private const val TEXT = "affix office"

class KotlinTextSpanFeatures : Node() {
    fun add_span(server: TextServer, shaped: RID, font: RID): Boolean {
        val mutableTags = mutableMapOf(LIGA to 0L)
        val features = FontFeatureOverrides(tags = mutableTags)
        mutableTags[LIGA] = 1L
        return server.shapedTextAddStringWithFeatures(shaped, TEXT, listOf(font), 24L, features, "en", "span")
    }

    fun update_span(server: TextServer, shaped: RID, font: RID) {
        server.shapedSetSpanUpdateFontWithFeatures(
            shaped, 0L, listOf(font), 24L, FontFeatureOverrides(tags = mapOf(LIGA to 1L)),
        )
    }

    fun add_named_span(server: TextServer, shaped: RID, font: RID, name: String): Boolean =
        server.shapedTextAddStringWithFeatures(
            shaped, TEXT, listOf(font), 24L, FontFeatureOverrides(names = mapOf(name to 0L)),
        )

    fun add_legacy_span(server: TextServer, shaped: RID, font: RID, name: String): Boolean =
        server.shapedTextAddString(shaped, TEXT, listOf(font), 24L, mapOf(name to 0L))

    fun reject_invalid(server: TextServer, shaped: RID, font: RID): Boolean {
        val malformed = listOf(
            FontFeatureOverrides(tags = mapOf(LIGA to 1L, -1L to 1L)),
            FontFeatureOverrides(tags = mapOf(LIGA to 1L, UInt.MAX_VALUE.toLong() + 1L to 1L)),
            FontFeatureOverrides(tags = mapOf(LIGA to Int.MAX_VALUE.toLong() + 1L)),
            FontFeatureOverrides(names = mapOf("liga" to Int.MIN_VALUE.toLong() - 1L)),
            FontFeatureOverrides(tags = mapOf(LIGA to 1L), names = mapOf("bad\u0000name" to 1L)),
        )
        return malformed.all { features ->
            val add = runCatching {
                server.shapedTextAddStringWithFeatures(shaped, TEXT, listOf(font), 24L, features)
            }
            val update = runCatching {
                server.shapedSetSpanUpdateFontWithFeatures(shaped, 0L, listOf(font), 24L, features)
            }
            add.exceptionOrNull() is IllegalArgumentException && update.exceptionOrNull() is IllegalArgumentException
        }
    }

}
