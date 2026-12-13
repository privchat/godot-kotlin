package test.project

import godot.api.GraphEdit
import godot.scripting.GodotSignal
import godot.scripting.Node

class KotlinGraphDragTargets : Node() {
    private val trace = mutableListOf<String>()

    fun watch_drag(graph: GraphEdit) {
        check(GodotSignal.of(graph, "connection_drag_started").connect(this) { args ->
            trace.add("start:${args.stringName(0).text}:${args.long(1)}:${args.boolean(2)}")
        } != 0L)
        check(GodotSignal.of(graph, "connection_request").connect(this) { args ->
            trace.add("connect:${args.stringName(0).text}:${args.long(1)}→${args.stringName(2).text}:${args.long(3)}")
        } != 0L)
        check(GodotSignal.of(graph, "connection_to_empty").connect(this) { args ->
            trace.add("empty:from:${args.stringName(0).text}:${args.long(1)}")
        } != 0L)
        check(GodotSignal.of(graph, "connection_from_empty").connect(this) { args ->
            trace.add("empty:to:${args.stringName(0).text}:${args.long(1)}")
        } != 0L)
        check(GodotSignal.of(graph, "connection_drag_ended").connect(this) { trace.add("end") } != 0L)
    }

    fun events(): List<String> = trace.toList()

    fun reset_events() = trace.clear()
}
