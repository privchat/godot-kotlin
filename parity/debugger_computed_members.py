"""Verify debugger enumeration does not execute authored computed members."""
from debugger_scalar_assignments import debugger, run


def generate():
    source = '''package test.project
import godot.scripting.Export
import godot.scripting.GodotScript
class BreakStore : GodotScript() {
    @Export var continuationTrace: String = ""
    private val initialized: Packet = Packet(8L)
        get() {
            continuationTrace += "i"
            return field
        }
    private val annotated: Packet
        @Suppress("unused")
        get() {
            continuationTrace += "a"
            return initialized
        }
    private val inferred = Packet(9L)
        get() {
            continuationTrace += "f"
            return field
        }
    private inline val inner: Long
        get() {
            val value = annotated.amount
            continuationTrace += "g"
            return value
        }
    private inline val outer: Long
        get() {
            val nested = inner
            continuationTrace += "o"
            return nested + inferred.amount
        }
    private val regular = listOf(Packet(4L)).get(0)
    private val untouched = run { val get = Packet(7L); get }
    fun kotlin_computed(): String {
        continuationTrace = ""
        val answer = outer
        return "$answer:$continuationTrace"
    }
}
private class Packet(val amount: Long)
'''
    lines = source.splitlines()
    def at(token):
        return next(i for i, line in enumerate(lines, 1) if token in line)
    caller = [debugger.STORE, at("val answer"), "kotlin_computed"]
    outer = [debugger.STORE, at("val nested"), "get outer"]
    frames, stacks, stops = [], [], []
    for token, label, trace, values, parents in (
            ('+= "g"', "get inner", "ai", {"value": 8}, outer + caller),
            ('+= "o"', "get outer", "aig", {"nested": 8}, caller),
            ('return "$answer', "kotlin_computed", "aigof", {"answer": 17}, [])):
        line = at(token)
        frame = [debugger.STORE, line, label]
        frames.append(line)
        stacks.append([3 + len(parents), *frame, *parents])
        values.update(continuationTrace=trace, regular="<Packet>", untouched="<Packet>")
        for key in ("initialized", "annotated", "inferred", "inner", "outer"):
            values[key] = "<computed property>"
        stops.append((frame, values))
    return source, {"nested": ({"anchors": frames, "calls": [["kotlin_computed"]],
                                "results": ["17:aigof"], "record_full_stack": True,
                                "expected_full_stacks": stacks, "per_stop_locals": True}, stops)}


if __name__ == "__main__":
    run(generate)
