"""Inspect ordinary script values in inline property and member-extension frames."""
from debugger_scalar_assignments import debugger, run


def generate():
    lines = ["package test.project", "import godot.scripting.Export", "import godot.scripting.GodotScript",
             "class BreakStore : GodotScript() {", '    @Export var continuationTrace: String = ""']
    cases = {}
    for inline in (True, False):
        for extension in (False, True):
            tag = ("inline" if inline else "ordinary") + ("Extension" if extension else "Member")
            name = tag + "Slot"
            function = "kotlin_" + tag.lower()
            target = ("box." if extension else "") + name
            modifier = "inline " if inline else ""
            receiver = "Packet<Long>." if extension else ""
            lines += [f"    private {modifier}var {receiver}{name}: Packet<Long>?",
                      "        get() {", "            val before = saved?.amount ?: -1L",
                      '            continuationTrace += "g"', "            return saved", "        }",
                      "        set(incoming) {", "            val accepted = incoming?.amount ?: -1L",
                      '            continuationTrace += "s"', "            saved = incoming", "        }"]
            getter, setter = len(lines) - 7, len(lines) - 2
            lines += [f"    fun {function}(): String {{", '        continuationTrace = ""',
                      "        val box = Packet(12L)", f"        {target} = box", f"        val first = {target}",
                      f"        {target} = null", f"        val last = {target}",
                      '        return "${first?.amount}:${last == null}:$continuationTrace"', "    }"]
            caller = len(lines) - 1
            stacks, stops = [], []
            for offset, (line, kind, values) in enumerate([
                (setter, "set", {"incoming": "<Packet>", "accepted": 12}),
                (getter, "get", {"before": 12}),
                (setter, "set", {"incoming": None, "accepted": -1}),
                (getter, "get", {"before": -1}),
            ]):
                if extension:
                    values["this"] = "<Packet>"
                for at in (line, line + 1):
                    frame = [debugger.STORE, at, kind + " " + name]
                    stacks.append([6, *frame, debugger.STORE, caller - 4 + offset, function])
                    trace = "sgsg"[:offset + at - line]
                    stops.append((frame, {**values, "continuationTrace": trace,
                                          "inlineMemberSlot": "<computed property>",
                                          "ordinaryMemberSlot": "<computed property>"}))
            stacks.append([3, debugger.STORE, caller, function])
            stops.append(([debugger.STORE, caller, function], {"continuationTrace": "sgsg"}))
            cases[tag] = ({"anchors": [getter, setter, caller], "step_after": [getter, setter],
                           "calls": [[function]], "results": ["12:true:sgsg"], "record_full_stack": True,
                           "expected_full_stacks": stacks, "per_stop_locals": True}, stops)
    lines += ["    private var saved: Packet<Long>? = null", "}", "private class Packet<T>(val amount: T) {",
              '    override fun toString(): String = error("unexpected formatter")',
              '    override fun hashCode(): Int = error("unexpected hash")',
              '    override fun equals(other: Any?): Boolean = error("unexpected equals")', "}", ""]
    return "\n".join(lines), cases


if __name__ == "__main__":
    run(generate)
