"""Check typed expression getters, member extensions and observable export reads."""
from debugger_scalar_assignments import debugger, run


def generate():
    lines = ["package test.project", "import godot.scripting.Export", "import godot.scripting.GodotScript",
             "class BreakStore : GodotScript() {", '    @Export var continuationTrace: String = ""',
             "    private fun mark(n: Long): Long {", '        continuationTrace += "g"', "        return n", "    }"]
    cases = {}
    for tag, prefix, access in (
        ("ordinary", "private val ", ""),
        ("inlineMember", "private inline val ", ""),
        ("extension", "private val Packet.", "box."),
        ("inlineExtension", "private inline val Packet.", "box."),
        ("published", "@Export val ", ""),
    ):
        name = tag + "Value"
        function = "kotlin_" + tag.lower()
        argument = "amount" if access else "12L"
        default = " = 12L" if tag == "published" else ""
        if default:
            argument = "field"
        lines += [f"    {prefix}{name}: Long{default}", f"        get(): Long = mark({argument})"]
        getter = len(lines)
        lines += [f"    fun {function}(): String {{", '        continuationTrace = ""',
                  "        val box = Packet(12L)", f"        val answer = {access}{name}",
                  '        return "$answer:$continuationTrace"', "    }"]
        caller = len(lines) - 1
        frame = [debugger.STORE, getter, "get " + name]
        end = [debugger.STORE, caller, function]
        values = {"continuationTrace": "", "ordinaryValue": "<computed property>",
                  "inlineMemberValue": "<computed property>"}
        values["publishedValue"] = "<active getter>" if default else "<computed property>"
        if access:
            values["this"] = "<Packet>"
        after = {"answer": 12, "continuationTrace": "g", "publishedValue": "<computed property>"}
        cases[tag] = ({"anchors": [getter, caller], "calls": [[function]], "results": ["12:g"],
                       "record_full_stack": True, "expected_full_stacks": [
                           [6, *frame, debugger.STORE, caller - 1, function], [3, *end]],
                       "per_stop_locals": True}, [(frame, values), (end, after)])
    return "\n".join(lines + ["}", "private class Packet(val amount: Long)", ""]), cases


if __name__ == "__main__":
    run(generate)
