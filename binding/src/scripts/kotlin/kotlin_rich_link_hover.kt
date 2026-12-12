package test.project

import godot.api.RichTextLabel
import godot.scripting.GodotSignal
import godot.scripting.Node

class KotlinRichLinkHover : Node() {
    private val trace = mutableListOf<String>()

    fun add_link(label: RichTextLabel, key: String) {
        label.pushMeta(key, RichTextLabel.MetaUnderline.ON_HOVER, key)
        label.addText("Mission details")
        label.pop()
    }

    fun watch_links(label: RichTextLabel, clearOnExit: Boolean) {
        check(GodotSignal.of(label, "meta_hover_started").connect(this) { args ->
            trace.add("start:" + args.string(0))
        } != 0L)
        check(GodotSignal.of(label, "meta_hover_ended").connect(this) { args ->
            trace.add("end:" + args.string(0))
            if (clearOnExit) label.clear()
        } != 0L)
    }

    fun events(): List<String> = trace.toList()
}
