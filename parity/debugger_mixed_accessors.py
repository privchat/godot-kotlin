"""Exercise annotated exports and generic/nullable expression getters at real breakpoints."""
from debugger_expression_accessors import generate as base, run
from debugger_scalar_assignments import debugger


def generate():
    script, cases = base()
    script = script.replace("private class Packet(val amount: Long)", "private class Packet<T>(val amount: T)")
    script = script.replace("val Packet.", "val Packet<Long>.")
    script = script.replace("get(): Long = mark(field)", '@Suppress("unused") get(): Long = mark(field)')
    for tag in ("ordinary", "inlineMember", "extension", "inlineExtension"):
        name = tag + "Value"
        generic = "xtension" in tag
        arg = "amount" if generic else "12L"
        result = "Packet<Long>?" if generic else "Long?"
        body = f"Packet(mark({arg}))" if generic else f"mark({arg})"
        script = script.replace(f"{name}: Long\n        get(): Long = mark({arg})",
                                f"{name}: {result}\n        get(): {result} = {body}")
        target = ("box." if generic else "") + name
        script = script.replace("val answer = " + target, "val answer = " + target +
                                ("?.amount" if generic else "") + " ?: -1L")
    lines = script.splitlines()[:-2]
    lines += ["    @Export var setterOnly: Long = 9L", '        @Suppress("unused") set(value) { field = value }',
              "    @Export val plain: Long = 41L",
              "    private fun missing(): Long? {", '        continuationTrace += "n"', "        return null", "    }"]
    for tag, receiver, result, expression in (
        ("emptyScalar", "", "Long?", "missing()"),
        ("emptyGeneric", "Packet<Long>.", "Packet<Long>?", "missing()?.let { Packet(it) }"),
    ):
        function = "kotlin_" + tag.lower()
        target = f"box.{tag}?.amount" if receiver else tag
        lines += [f"    private inline val {receiver}{tag}: {result}", f"        get(): {result} = {expression}"]
        getter = len(lines)
        lines += [f"    fun {function}(): String {{", '        continuationTrace = ""',
                  "        val box = Packet(12L)", f"        val answer = {target} ?: -1L",
                  '        return "$answer:$continuationTrace"', "    }"]
        caller = len(lines) - 1
        frame = [debugger.STORE, getter, "get " + tag]
        end = [debugger.STORE, caller, function]
        values = {"continuationTrace": "", "emptyScalar": "<computed property>",
                  "publishedValue": "<computed property>", "setterOnly": 9, "plain": 41}
        if receiver:
            values["this"] = "<Packet>"
        cases[tag] = ({"anchors": [getter, caller], "calls": [[function]], "results": ["-1:n"],
                       "record_full_stack": True, "expected_full_stacks": [
                           [6, *frame, debugger.STORE, caller - 1, function], [3, *end]],
                       "per_stop_locals": True}, [(frame, values), (end, {"answer": -1, "continuationTrace": "n"})])
    return "\n".join(lines + ["}", "private class Packet<T>(val amount: T)", ""]), cases


if __name__ == "__main__":
    run(generate)
